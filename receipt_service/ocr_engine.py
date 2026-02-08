"""PaddleOCR engine with lazy singleton initialization."""

import logging
from functools import lru_cache

import cv2
import numpy as np
import requests
from paddleocr import PaddleOCR

from .config import settings
from .preprocessing import preprocess_receipt

logger = logging.getLogger(__name__)



@lru_cache(maxsize=1)
def get_ocr_model() -> PaddleOCR:
    """Load PaddleOCR once and cache it for all subsequent requests."""
    logger.info("Loading PaddleOCR model (lang=%s use_angle_cls=%s)…", 
                settings.ocr_lang, settings.ocr_use_angle_cls)
    return PaddleOCR(
        use_angle_cls=settings.ocr_use_angle_cls,
        lang=settings.ocr_lang,
        device="cpu",
    )


def run_ocr(image: np.ndarray) -> list[dict]:
    """Run OCR on a BGR numpy array. Returns sorted text lines."""
    # Enhance image before OCR
    processed_image = preprocess_receipt(image)

    ocr = get_ocr_model()
    results = ocr.ocr(processed_image)

    if not results or results[0] is None:
        return []

    lines = []
    for line in results[0]:
        bbox, (text, score) = line[0], line[1]
        lines.append({
            "text": text.strip(),
            "score": round(score, 4),
            "bbox": bbox,
        })

    # Sort top-to-bottom by average Y coordinate
    lines.sort(key=lambda l: sum(pt[1] for pt in l["bbox"]) / 4)
    return lines


def image_from_path(file_path: str) -> np.ndarray:
    """Read an image from disk using OpenCV."""
    image = cv2.imread(file_path)
    if image is None:
        raise ValueError(f"Cannot read image at: {file_path}")
    return image


def image_from_url(url: str) -> np.ndarray:
    """Download an image from a URL and decode it."""
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return image_from_bytes(response.content)
    except requests.RequestException as e:
        raise ValueError(f"Failed to fetch image from URL: {e}")

def image_from_bytes(data: bytes) -> np.ndarray:

    """Decode an in-memory image buffer."""
    arr = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Failed to decode uploaded image.")
    return image
