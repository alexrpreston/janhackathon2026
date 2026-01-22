"""
Gemini 3 client for plant health analysis.
"""
import io
import json
import re
from typing import Optional
from PIL import Image
import google.generativeai as genai

from .prompts import (
    ANALYSIS_PROMPT,
    SEGMENTATION_PROMPT,
    CHAT_SYSTEM_PROMPT,
    TREATMENT_PROMPT,
)


class GeminiAnalyzer:
    """Gemini 3 powered plant health analyzer."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash"):
        """Initialize Gemini client."""
        genai.configure(api_key=api_key)

        # Use Gemini 3 Flash for speed (or Pro for quality)
        self.model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=genai.GenerationConfig(
                temperature=0.7,
                max_output_tokens=8192,
            )
        )

        # For chat sessions
        self.chat_model = genai.GenerativeModel(
            model_name=model_name,
            system_instruction=CHAT_SYSTEM_PROMPT,
            generation_config=genai.GenerationConfig(
                temperature=0.7,
                max_output_tokens=8192,
            )
        )

    def _pil_to_genai_image(self, image: Image.Image) -> dict:
        """Convert PIL Image to Gemini-compatible format."""
        # Convert to bytes
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        return {
            "mime_type": "image/png",
            "data": image_bytes
        }

    async def analyze_plant(
        self,
        image: Image.Image,
        classification: str,
        confidence: float
    ) -> dict:
        """
        Analyze plant health using Gemini 3.

        Returns detailed analysis, stress areas, treatment recommendations.
        """
        # Prepare prompt
        prompt = ANALYSIS_PROMPT.format(
            classification=classification,
            confidence=confidence
        )

        # Convert image
        genai_image = self._pil_to_genai_image(image)

        try:
            # Call Gemini
            response = self.model.generate_content([prompt, genai_image])
            text = response.text

            # Parse response
            result = self._parse_analysis_response(text)

            # Get stress areas if plant is stressed
            if classification == "stressed":
                stress_areas = await self.segment_stress_areas(image)
                result["stress_areas"] = stress_areas

            return result

        except Exception as e:
            print(f"Gemini analysis error: {e}")
            return self._default_analysis_result()

    async def segment_stress_areas(self, image: Image.Image) -> list[dict]:
        """
        Detect and segment stressed areas in the plant image.

        Returns list of bounding boxes for stressed regions.
        """
        genai_image = self._pil_to_genai_image(image)

        try:
            response = self.model.generate_content([
                SEGMENTATION_PROMPT,
                genai_image
            ])
            text = response.text

            # Parse bounding boxes from response
            stress_areas = self._parse_segmentation_response(text, image.size)
            return stress_areas

        except Exception as e:
            print(f"Segmentation error: {e}")
            return []

    async def chat(
        self,
        message: str,
        image: Optional[Image.Image] = None,
        context: Optional[dict] = None
    ) -> str:
        """
        Chat with PlantMD about plant health.
        """
        try:
            content = []

            # Add context if provided
            if context:
                context_str = f"Previous analysis context: {json.dumps(context)}\n\n"
                content.append(context_str)

            # Add image if provided
            if image:
                content.append(self._pil_to_genai_image(image))

            # Add user message
            content.append(message)

            response = self.chat_model.generate_content(content)
            return response.text

        except Exception as e:
            print(f"Chat error: {e}")
            return "I'm sorry, I encountered an error processing your request. Please try again."

    def _parse_analysis_response(self, text: str) -> dict:
        """Parse Gemini analysis response into structured format."""
        result = {
            "analysis": {
                "observations": "",
                "indicators": [],
                "causes": []
            },
            "stress_areas": [],
            "treatment": "",
            "severity": 5,
            "severity_description": "Moderate",
            "diagnosis": "",
            "diagnosis_category": ""
        }

        try:
            # Try to parse as JSON first
            if "```json" in text:
                json_match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group(1))
                    return {**result, **data}

            # Parse text format
            sections = {
                "observations": r"(?:Visual Observations?|Observations?):\s*(.*?)(?=\n\n|\n[A-Z#]|$)",
                "indicators": r"(?:Stress Indicators?|Indicators?):\s*(.*?)(?=\n\n|\n[A-Z#]|$)",
                "causes": r"(?:How This Condition Spreads|Possible Causes?|Causes?|Transmission Routes?):\s*(.*?)(?=\n\n|\n[A-Z#]|$)",
                "severity": r"(?:Severity):\s*(\d+)",
                "treatment": r"(?:Treatment Plan?|Treatment|Recommendations?):\s*(.*?)(?=\n\n|\n[A-Z#]|$)",
                "diagnosis": r"(?:Primary Diagnosis):\s*(.+?)(?:\n|$)",
                "diagnosis_category": r"(?:Diagnosis Category):\s*(.+?)(?:\n|$)",
            }

            for key, pattern in sections.items():
                match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
                if match:
                    value = match.group(1).strip()
                    if key == "severity":
                        result["severity"] = min(10, max(1, int(value)))
                    elif key in ["indicators", "causes"]:
                        # Parse as list
                        items = re.findall(r"[-•*]\s*(.+?)(?=\n[-•*]|\n\n|$)", value)
                        result["analysis"][key] = items if items else [value]
                    elif key == "observations":
                        result["analysis"]["observations"] = value
                    elif key == "treatment":
                        result["treatment"] = value
                    elif key == "diagnosis":
                        result["diagnosis"] = value
                    elif key == "diagnosis_category":
                        result["diagnosis_category"] = value

            # Set severity description
            severity = result["severity"]
            if severity <= 2:
                result["severity_description"] = "Healthy"
            elif severity <= 4:
                result["severity_description"] = "Mild stress"
            elif severity <= 6:
                result["severity_description"] = "Moderate stress"
            elif severity <= 8:
                result["severity_description"] = "Significant stress"
            else:
                result["severity_description"] = "Severe stress"

        except Exception as e:
            print(f"Parse error: {e}")

        # Use raw text as fallback
        if not result["analysis"]["observations"]:
            result["analysis"]["observations"] = text[:500]
        if not result["treatment"]:
            result["treatment"] = "Please consult the detailed analysis for treatment recommendations."

        return result

    def _parse_segmentation_response(self, text: str, image_size: tuple) -> list[dict]:
        """Parse segmentation response into bounding boxes."""
        stress_areas = []
        width, height = image_size

        try:
            # Try JSON format first
            if "```json" in text:
                json_match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group(1))
                    if isinstance(data, list):
                        # Transform box format to x,y,width,height format
                        for item in data:
                            if "box" in item and isinstance(item["box"], list) and len(item["box"]) >= 4:
                                # Gemini returns [y1, x1, y2, x2] in 0-1000 scale
                                y1, x1, y2, x2 = item["box"][:4]
                                stress_areas.append({
                                    "x": (x1 / 1000) * 100,
                                    "y": (y1 / 1000) * 100,
                                    "width": ((x2 - x1) / 1000) * 100,
                                    "height": ((y2 - y1) / 1000) * 100,
                                    "confidence": item.get("confidence", 0.8)
                                })
                            elif all(k in item for k in ["x", "y", "width", "height"]):
                                stress_areas.append(item)
                        return stress_areas

            # Parse coordinate patterns like [y1, x1, y2, x2] or {x, y, width, height}
            # Gemini often returns normalized coordinates (0-1000 scale)
            box_patterns = [
                r"\[(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\]",  # [y1, x1, y2, x2]
                r'"box":\s*\[(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\]',
            ]

            for pattern in box_patterns:
                matches = re.findall(pattern, text)
                for match in matches:
                    # Assume normalized coordinates (0-1000)
                    y1, x1, y2, x2 = [int(v) for v in match]

                    # Convert to percentage of image size
                    stress_areas.append({
                        "x": (x1 / 1000) * 100,
                        "y": (y1 / 1000) * 100,
                        "width": ((x2 - x1) / 1000) * 100,
                        "height": ((y2 - y1) / 1000) * 100,
                        "confidence": 0.8  # Default confidence
                    })

        except Exception as e:
            print(f"Segmentation parse error: {e}")

        return stress_areas

    def _default_analysis_result(self) -> dict:
        """Return default analysis result on error."""
        return {
            "analysis": {
                "observations": "Unable to analyze image. Please try again.",
                "indicators": [],
                "causes": []
            },
            "stress_areas": [],
            "treatment": "Please try uploading the image again or contact support.",
            "severity": 0,
            "severity_description": "Unknown",
            "diagnosis": "Unknown",
            "diagnosis_category": "Unknown"
        }
