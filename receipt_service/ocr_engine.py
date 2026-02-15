"""DocTR (Mindee) engine with lazy singleton initialization."""

import logging
from functools import lru_cache

import cv2
import numpy as np
import requests
# DocTR imports
from doctr.models import ocr_predictor

from .config import settings
from .preprocessing import preprocess_receipt

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_ocr_model():
    """Load DocTR model once and cache it."""
    logger.info("Loading DocTR model (det=db_resnet50, reco=crnn_vgg16_bn, pretrained=True)...")
    # Initialize with strict specifications
    model = ocr_predictor(
        det_arch='db_resnet50',
        reco_arch='crnn_vgg16_bn',
        pretrained=True
    )
    return model


def run_ocr(image: np.ndarray) -> list[dict]:
    """
    Run OCR on a BGR numpy array using DocTR.
    Returns list of dicts: {"text": str, "confidence": float, "bbox": [y_min, x_min, y_max, x_max]}
    Sorted top-to-bottom.
    """
    # Preprocess image
    processed_image = preprocess_receipt(image)

    # Convert BGR to RGB for DocTR
    rgb_image = cv2.cvtColor(processed_image, cv2.COLOR_BGR2RGB)

    model = get_ocr_model()
    # Run inference
    result = model([rgb_image])

    lines_out = []

    # Flatten DocTR structure: Pages -> Blocks -> Lines
    for page in result.pages:
        for block in page.blocks:
            for line in block.lines:
                # Reconstruct text from words
                text = " ".join([w.value for w in line.words]).strip()
                if not text:
                    continue
                
                # Extract Geometry / BBox
                # DocTR geometry is ((xmin, ymin), (xmax, ymax)) relative coordinates [0, 1]
                (x_min, y_min), (x_max, y_max) = line.geometry
                
                # Calculate confidence (average of word confidences)
                if line.words:
                    confidence = sum(w.confidence for w in line.words) / len(line.words)
                else:
                    confidence = 0.0

                # Output format: [y_min, x_min, y_max, x_max]
                lines_out.append({
                    "text": text,
                    "confidence": round(confidence, 4),
                    "bbox": [y_min, x_min, y_max, x_max]
                })

    # Sort top-to-bottom by y_min (index 0 of bbox)
    lines_out.sort(key=lambda x: x["bbox"][0])

    return lines_out


def image_from_path(file_path: str) -> np.ndarray:
    """Read an image from disk using OpenCV."""
    image = cv2.imread(file_path)
    if image is None:
        raise ValueError(f"Cannot read image at: {file_path}")
    return image


def image_from_url(url: str) -> np.ndarray:
    """
    Download an image from a URL with security checks.
    - Uses User-Agent to avoid 403s.
    - Validates Content-Type.
    - Enforces max size (10MB) and timeout.
    """
    MAX_SIZE = 10 * 1024 * 1024  # 10MB
    # Mimic a real browser to avoid 403 Forbidden from strict CDNs
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        # Stream=True is critical to enforce max size before downloading everything
        with requests.get(url, headers=HEADERS, stream=True, timeout=10) as response:
            response.raise_for_status()
            
            # 1. Check Content-Type
            content_type = response.headers.get("Content-Type", "")
            if not content_type.startswith("image/"):
                # Be more lenient with query params in content-type or slight variations, 
                # but basically must be image/*
                pass 
                # Strict check requested in previous turn, keeping it safe but if fails often consider relaxing.
                # For now, sticking to "image/" start check.
                if not content_type.startswith("image/"):
                     raise ValueError(f"URL does not point to an image (Content-Type: {content_type})")

            # 2. Check Content-Length (if present)
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_SIZE:
                 raise ValueError("Image too large (exceeds 10MB limit)")

            # 3. Stream download to enforce max size on the fly
            content = bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                content.extend(chunk)
                if len(content) > MAX_SIZE:
                    raise ValueError("Image too large (exceeds 10MB limit)")
            
            return image_from_bytes(bytes(content))

    except requests.Timeout:
        raise ValueError("Image download timed out (limit: 10s)")
    except requests.RequestException as e:
        raise ValueError(f"Failed to fetch image from URL: {e}")


def image_from_bytes(data: bytes) -> np.ndarray:
    """Decode an in-memory image buffer."""
    arr = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Failed to decode uploaded image.")
    return image
