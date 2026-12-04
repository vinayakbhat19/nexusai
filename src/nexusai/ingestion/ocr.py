"""Lightweight OCR and Vision routing engine for scanned documents, images, and diagrams."""

from __future__ import annotations

import io
import logging
from typing import Any, List, Optional

import numpy as np
from PIL import Image

from nexusai.config import get_settings

logger = logging.getLogger(__name__)


class OCRResult:
    """Encapsulates extracted text, confidence, and engine metadata."""

    def __init__(
        self,
        text: str,
        confidence: float = 1.0,
        is_diagram: bool = False,
        engine: str = "rapidocr",
    ) -> None:
        self.text = text.strip()
        self.confidence = confidence
        self.is_diagram = is_diagram
        self.engine = engine


class OCREngine:
    """Multimodal text extractor utilizing RapidOCR (PP-OCRv4 ONNX) with Vision fallback."""

    _instance: Optional[OCREngine] = None
    _rapidocr: Optional[Any] = None

    def __init__(self) -> None:
        self.settings = get_settings()

    @classmethod
    def get_instance(cls) -> OCREngine:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _get_rapidocr(self) -> Any:
        if self._rapidocr is None:
            try:
                from rapidocr_onnxruntime import RapidOCR

                self._rapidocr = RapidOCR()
            except Exception as e:
                logger.warning(f"Failed to initialize RapidOCR: {e}")
                self._rapidocr = None
        return self._rapidocr

    def extract_from_image(self, image_input: Image.Image | bytes | np.ndarray) -> OCRResult:
        """Run OCR on image, falling back to vision models on low confidence or diagrams."""
        if isinstance(image_input, bytes):
            image = Image.open(io.BytesIO(image_input)).convert("RGB")
            img_np = np.array(image)
        elif isinstance(image_input, Image.Image):
            image = image_input.convert("RGB")
            img_np = np.array(image)
        elif isinstance(image_input, np.ndarray):
            img_np = image_input
            image = Image.fromarray(img_np)
        else:
            raise ValueError(f"Unsupported image input type: {type(image_input)}")

        # 1. Primary: RapidOCR (ONNX runtime)
        ocr = self._get_rapidocr()
        if ocr is not None:
            try:
                res, elapse = ocr(img_np)
                if res:
                    texts: List[str] = []
                    confidences: List[float] = []
                    for item in res:
                        # item format: [box, text, score]
                        if len(item) >= 3:
                            texts.append(str(item[1]))
                            try:
                                confidences.append(float(item[2]))
                            except (ValueError, TypeError):
                                pass

                    avg_conf = (sum(confidences) / len(confidences)) if confidences else 1.0
                    full_text = "\n".join(texts).strip()

                    # If text extracted with reasonable confidence, return
                    if full_text and avg_conf >= 0.5:
                        return OCRResult(text=full_text, confidence=avg_conf, engine="rapidocr")

                    # If confidence is low or text empty, try vision fallback
                    if avg_conf < 0.5 and self.settings.gemini_api_key:
                        vision_res = self._try_gemini_vision(image)
                        if vision_res:
                            return OCRResult(text=vision_res, confidence=0.9, engine="gemini_vision")

                    return OCRResult(text=full_text, confidence=avg_conf, engine="rapidocr")
            except Exception as e:
                logger.warning(f"RapidOCR execution encountered error: {e}")

        # 2. Vision Fallback (Gemini Flash or local Ollama Vision)
        if self.settings.gemini_api_key:
            vision_res = self._try_gemini_vision(image)
            if vision_res:
                return OCRResult(text=vision_res, confidence=0.9, engine="gemini_vision")

        return OCRResult(text="", confidence=0.0, engine="none")

    def _try_gemini_vision(self, image: Image.Image) -> Optional[str]:
        """Fallback to Gemini Vision for complex diagram/handwritten analysis."""
        if not self.settings.gemini_api_key:
            return None

        target_model = self.settings.default_gemini_model or "gemini-3.1-flash-lite"
        prompt = (
            "Extract all text, diagrams, tables, and notes from this document image verbatim. "
            "For diagrams or flowcharts, describe their components and data relationships accurately."
        )
        try:
            import google.generativeai as genai

            genai.configure(api_key=self.settings.gemini_api_key)
            model = genai.GenerativeModel(target_model)
            response = model.generate_content([prompt, image])
            return response.text if response and response.text else None
        except ImportError:
            try:
                import base64
                import json
                import urllib.request

                buf = io.BytesIO()
                image.save(buf, format="PNG")
                img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                endpoint = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{target_model}:generateContent?key={self.settings.gemini_api_key}"
                )
                payload = json.dumps(
                    {
                        "contents": [
                            {
                                "parts": [
                                    {"text": prompt},
                                    {"inline_data": {"mime_type": "image/png", "data": img_b64}},
                                ]
                            }
                        ]
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    endpoint,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(p.get("text", "") for p in parts).strip()
                    return text or None
                return None
            except Exception as e:
                logger.warning(f"Gemini vision REST fallback failed: {e}")
                return None
        except Exception as e:
            logger.warning(f"Gemini vision fallback failed: {e}")
            return None
