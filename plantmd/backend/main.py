"""
PlantMD Backend API - FastAPI server for plant health analysis.
"""
import os
import io
import base64
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from PIL import Image
from dotenv import load_dotenv

from classifier.model import PlantMDClassifier
from gemini.client import GeminiAnalyzer

# Load environment variables
load_dotenv()

# Global instances
classifier: Optional[PlantMDClassifier] = None
gemini: Optional[GeminiAnalyzer] = None


def load_classifier():
    """Lazy load classifier on first use."""
    global classifier
    if classifier is None:
        model_path = os.getenv("MODEL_PATH", "best_model.pth")
        if Path(model_path).exists():
            print(f"Loading classifier from {model_path}...")
            classifier = PlantMDClassifier(model_path)
            print("Classifier loaded successfully!")
    return classifier


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize models on startup."""
    global gemini

    # Initialize Gemini (lightweight, load at startup)
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        print("Initializing Gemini 3...")
        gemini = GeminiAnalyzer(api_key)
        print("Gemini initialized!")
    else:
        print("Warning: GEMINI_API_KEY not set. Gemini analysis disabled.")

    # Classifier will be lazy-loaded on first request
    print("Classifier will be loaded on first request...")

    yield

    # Cleanup
    print("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="PlantMD API",
    description="AI-powered plant health diagnostic system",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Response models
class HealthStatus(BaseModel):
    status: str
    message: str


class ClassificationResult(BaseModel):
    label: str
    confidence: float
    probabilities: dict


class StressArea(BaseModel):
    x: float
    y: float
    width: float
    height: float
    confidence: float


class AnalysisResult(BaseModel):
    classification: ClassificationResult
    analysis: dict
    stress_areas: list[StressArea]
    treatment: str
    severity: int
    severity_description: str
    diagnosis: str
    diagnosis_category: str


class ChatMessage(BaseModel):
    message: str
    image_base64: Optional[str] = None
    context: Optional[dict] = None


class ChatResponse(BaseModel):
    response: str


# Routes
@app.get("/", response_model=HealthStatus)
async def root():
    """Health check endpoint."""
    return HealthStatus(
        status="healthy",
        message="PlantMD API is running"
    )


@app.get("/health", response_model=HealthStatus)
async def health_check():
    """Detailed health check."""
    classifier_status = "loaded" if classifier else "pending (lazy load)"
    gemini_status = "initialized" if gemini else "not initialized"

    return HealthStatus(
        status="healthy",
        message=f"Classifier: {classifier_status}, Gemini: {gemini_status}"
    )


@app.post("/analyze", response_model=AnalysisResult)
async def analyze_plant(file: UploadFile = File(...)):
    """
    Analyze a plant image for health status.

    Returns classification, detailed analysis, stress areas, and treatment recommendations.
    """
    # Validate file type
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    try:
        # Read and process image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")

        # Classify image (lazy load)
        clf = load_classifier()
        if clf:
            classification = clf.predict_from_pil(image)
            print(f"[Classification] Label: {classification['label']}, Confidence: {classification['confidence']}%")
            print(f"[Classification] Probabilities: {classification['probabilities']}")
        else:
            # Fallback if classifier not loaded
            classification = {
                "label": "unknown",
                "confidence": 0.0,
                "probabilities": {"healthy": 50.0, "stressed": 50.0}
            }
            print("[Classification] Classifier not loaded, using fallback")

        # Get Gemini analysis
        if gemini:
            print(f"[Gemini] Analyzing plant with label={classification['label']}...")
            gemini_result = await gemini.analyze_plant(
                image,
                classification["label"],
                classification["confidence"]
            )
            print(f"[Gemini] Diagnosis: {gemini_result.get('diagnosis', 'N/A')} ({gemini_result.get('diagnosis_category', 'N/A')})")
            print(f"[Gemini] Severity: {gemini_result.get('severity')}/10 - {gemini_result.get('severity_description')}")
            print(f"[Gemini] Treatment: {gemini_result.get('treatment', 'N/A')[:100]}...")
        else:
            gemini_result = {
                "analysis": {
                    "observations": "Gemini analysis not available",
                    "indicators": [],
                    "causes": []
                },
                "stress_areas": [],
                "treatment": "Please configure Gemini API for detailed analysis",
                "severity": 0,
                "severity_description": "Unknown",
                "diagnosis": "Unknown",
                "diagnosis_category": "Unknown"
            }

        stress_areas = gemini_result.get("stress_areas", [])
        print(f"[Response] Stress areas detected: {len(stress_areas)}")
        print(f"[Response] Analysis observations: {gemini_result['analysis'].get('observations', 'N/A')[:100]}...")

        return AnalysisResult(
            classification=ClassificationResult(**classification),
            analysis=gemini_result["analysis"],
            stress_areas=[StressArea(**area) for area in stress_areas],
            treatment=gemini_result["treatment"],
            severity=gemini_result["severity"],
            severity_description=gemini_result["severity_description"],
            diagnosis=gemini_result.get("diagnosis", "Unknown"),
            diagnosis_category=gemini_result.get("diagnosis_category", "Unknown")
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/classify")
async def classify_only(file: UploadFile = File(...)):
    """
    Quick classification without Gemini analysis.
    Faster but less detailed.
    """
    clf = load_classifier()
    if not clf:
        raise HTTPException(status_code=503, detail="Classifier not loaded")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    try:
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
        result = clf.predict_from_pil(image)
        return ClassificationResult(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage):
    """
    Chat with PlantMD about plant health.
    Optionally include an image for context.
    """
    if not gemini:
        raise HTTPException(status_code=503, detail="Gemini not initialized")

    try:
        image = None
        if message.image_base64:
            image_data = base64.b64decode(message.image_base64)
            image = Image.open(io.BytesIO(image_data)).convert("RGB")

        response = await gemini.chat(
            message.message,
            image=image,
            context=message.context
        )
        return ChatResponse(response=response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/segment")
async def segment_stress(file: UploadFile = File(...)):
    """
    Segment stressed areas in the plant image.
    Returns bounding boxes for visualization.
    """
    if not gemini:
        raise HTTPException(status_code=503, detail="Gemini not initialized")

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    try:
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
        stress_areas = await gemini.segment_stress_areas(image)
        return {"stress_areas": stress_areas}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
