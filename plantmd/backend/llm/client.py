"""
Claude client for plant health analysis.
"""
import base64
import io
import json
import math
import re
from typing import Optional

import anthropic
from PIL import Image

from .prompts import (
    ANALYSIS_PROMPT,
    SEGMENTATION_PROMPT,
    CHAT_SYSTEM_PROMPT,
)

MODEL = "claude-opus-5-5"

# Claude 4.7+ processes images up to a 2576 px long edge and 4784 visual
# tokens (one token per 28x28 tile). Larger images are downscaled server-side,
# which would shift the pixel coordinates we ask for, so resize here first.
MAX_EDGE = 2576
MAX_TOKENS_VISUAL = 4784


def _resized_size(width: int, height: int) -> tuple[int, int]:
    """The size Claude would resize an image to (computed so we can do it first)."""
    def fits(w, h):
        return (math.ceil(w / 28) * 28 <= MAX_EDGE and math.ceil(h / 28) * 28 <= MAX_EDGE
                and math.ceil(w / 28) * math.ceil(h / 28) <= MAX_TOKENS_VISUAL)
    if fits(width, height):
        return width, height
    if height > width:
        h, w = _resized_size(height, width)
        return w, h
    aspect = width / height
    lo, hi = 1, width
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / aspect), 1)):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / aspect), 1)


def _prepare_image(image: Image.Image) -> tuple[dict, tuple[int, int]]:
    """Resize to fit Claude's limits and return (image block, (width, height))."""
    image = image.convert("RGB")
    size = _resized_size(*image.size)
    if size != image.size:
        image = image.resize(size, Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    block = {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.standard_b64encode(buffer.getvalue()).decode("utf-8"),
        },
    }
    return block, size


class ClaudeAnalyzer:
    """Claude-powered plant health analyzer."""

    def __init__(self, api_key: Optional[str] = None, model: str = MODEL):
        # Falls back to ANTHROPIC_API_KEY from the environment when api_key is None.
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model

    async def _ask(self, content: list, system: Optional[str] = None,
                   effort: str = "medium", max_tokens: int = 16000) -> str:
        """Send one request and return the text of the reply."""
        kwargs = {"system": system} if system else {}
        response = await self.client.beta.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            output_config={"effort": effort},
            # If a safety classifier declines, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": content}],
            **kwargs,
        )
        if response.stop_reason == "refusal":
            raise RuntimeError(f"Claude declined the request: {response.stop_details}")
        return "".join(b.text for b in response.content if b.type == "text")

    async def analyze_plant(
        self,
        image: Image.Image,
        classification: str,
        confidence: float
    ) -> dict:
        """
        Analyze plant health with Claude.

        Returns detailed analysis, stress areas, treatment recommendations.
        """
        prompt = ANALYSIS_PROMPT.format(
            classification=classification,
            confidence=confidence
        )
        image_block, _ = _prepare_image(image)

        try:
            text = await self._ask([image_block, {"type": "text", "text": prompt}])
            result = self._parse_analysis_response(text)

            if classification == "stressed":
                result["stress_areas"] = await self.segment_stress_areas(image)

            return result

        except Exception as e:
            print(f"Claude analysis error: {e}")
            return self._default_analysis_result()

    async def segment_stress_areas(self, image: Image.Image) -> list[dict]:
        """
        Detect stressed areas in the plant image.

        Returns bounding boxes as percentages of the image size.
        """
        image_block, (width, height) = _prepare_image(image)
        prompt = SEGMENTATION_PROMPT.format(width=width, height=height)

        try:
            text = await self._ask([image_block, {"type": "text", "text": prompt}])
            return self._parse_segmentation_response(text, (width, height))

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
            if image:
                content.append(_prepare_image(image)[0])
            if context:
                content.append({"type": "text", "text": f"Previous analysis context: {json.dumps(context)}"})
            content.append({"type": "text", "text": message})

            return await self._ask(content, system=CHAT_SYSTEM_PROMPT, effort="low")

        except Exception as e:
            print(f"Chat error: {e}")
            return "I'm sorry, I encountered an error processing your request. Please try again."

    def _parse_analysis_response(self, text: str) -> dict:
        """Parse Claude analysis response into structured format."""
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
        """Parse [x_min, y_min, x_max, y_max] pixel boxes into percentage boxes."""
        width, height = image_size
        stress_areas = []

        match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
        raw = match.group(1) if match else text[text.find("["):text.rfind("]") + 1]
        try:
            data = json.loads(raw) if raw else []
        except json.JSONDecodeError as e:
            print(f"Segmentation parse error: {e}")
            return []

        for item in data if isinstance(data, list) else []:
            box = item.get("box") if isinstance(item, dict) else None
            if not (isinstance(box, list) and len(box) >= 4):
                continue
            x1, y1, x2, y2 = (float(v) for v in box[:4])
            x1, x2 = sorted((min(max(x1, 0), width), min(max(x2, 0), width)))
            y1, y2 = sorted((min(max(y1, 0), height), min(max(y2, 0), height)))
            stress_areas.append({
                "x": x1 / width * 100,
                "y": y1 / height * 100,
                "width": (x2 - x1) / width * 100,
                "height": (y2 - y1) / height * 100,
                "confidence": item.get("confidence", 0.8),
            })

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
