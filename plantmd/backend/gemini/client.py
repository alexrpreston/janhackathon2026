"""
Gemini 3 client for plant health analysis (google-genai SDK).
"""
import io
import json
import os
import re
from typing import Optional
from PIL import Image
from google import genai
from google.genai import types

from .prompts import (
    ANALYSIS_PROMPT,
    SEGMENTATION_PROMPT,
    CHAT_SYSTEM_PROMPT,
)

# gemini-2.0-flash was shut down in June 2026. Override with GEMINI_MODEL if needed.
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


class GeminiAnalyzer:
    """Gemini 3 powered plant health analyzer."""

    def __init__(self, api_key: str, model_name: str = DEFAULT_MODEL):
        """Initialize Gemini client."""
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name
        # Gemini 3 ignores temperature (deprecated); reasoning depth is set per call
        # with thinking_level instead.

    def _config(self, thinking_level: str = "medium", **kwargs) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            max_output_tokens=8192,
            thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
            **kwargs,
        )

    def _image_part(self, image: Image.Image) -> types.Part:
        """Convert PIL Image to a Gemini image part."""
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=90)
        return types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/jpeg")

    async def _generate(self, contents: list, config: types.GenerateContentConfig) -> str:
        response = await self.client.aio.models.generate_content(
            model=self.model_name,
            contents=contents,
            config=config,
        )
        return response.text or ""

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
        prompt = ANALYSIS_PROMPT.format(
            classification=classification,
            confidence=confidence
        )

        try:
            text = await self._generate([self._image_part(image), prompt], self._config("medium"))
            result = self._parse_analysis_response(text)

            # Get stress areas if plant is stressed
            if classification == "stressed":
                result["stress_areas"] = await self.segment_stress_areas(image)

            return result

        except Exception as e:
            print(f"Gemini analysis error: {e}")
            return self._default_analysis_result()

    async def segment_stress_areas(self, image: Image.Image) -> list[dict]:
        """
        Detect stressed areas in the plant image.

        Returns list of bounding boxes for stressed regions.
        """
        try:
            text = await self._generate(
                [self._image_part(image), SEGMENTATION_PROMPT],
                self._config("medium", response_mime_type="application/json"),
            )
            return self._parse_segmentation_response(text, image.size)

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
            if context:
                content.append(f"Previous analysis context: {json.dumps(context)}\n\n")
            if image:
                content.append(self._image_part(image))
            content.append(message)

            return await self._generate(
                content,
                self._config("low", system_instruction=CHAT_SYSTEM_PROMPT),
            )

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

            # Parse text format - match markdown headers and capture until next header
            sections = {
                "observations": r"##\s*Visual Observations?\s*\n(.*?)(?=\n##|\Z)",
                "indicators": r"##\s*Stress Indicators?\s*\n(.*?)(?=\n##|\Z)",
                "causes": r"##\s*(?:How This Condition Spreads|Possible Causes?)\s*\n(.*?)(?=\n##|\Z)",
                "severity": r"Severity:\s*(\d+)",
                "treatment": r"##\s*Treatment Plan?\s*\n(.*?)(?=\n##|\Z)",
                "diagnosis": r"Primary Diagnosis:\s*(.+?)(?:\n|$)",
                "diagnosis_category": r"Diagnosis Category:\s*(.+?)(?:\n|$)",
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
            # Try JSON format first (fenced, or raw when response_mime_type is JSON)
            json_match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
            raw = json_match.group(1) if json_match else text.strip()
            if raw.startswith("["):
                data = json.loads(raw)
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
