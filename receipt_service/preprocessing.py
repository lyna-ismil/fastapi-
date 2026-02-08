"""preprocessing.py — Image enhancement pipeline for receipt photos."""

import cv2
import numpy as np

def preprocess_receipt(image: np.ndarray) -> np.ndarray:
    """Enhance a receipt image before OCR."""
    # 1. Convert to grayscale
    if len(image.shape) == 3 and image.shape[2] == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    # 2. Denoise
    # h=10 is a good starting point for strength
    denoised = cv2.fastNlMeansDenoising(gray, h=10)

    # 3. Adaptive thresholding to handle uneven lighting/shadows
    # binary thresholding might lose details in shadows, adaptive is better
    thresh = cv2.adaptiveThreshold(
        denoised, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=15,
        C=8,
    )

    # 4. Slight dilation to connect broken characters (common in dot-matrix prints)
    kernel = np.ones((1, 1), np.uint8)
    processed = cv2.dilate(thresh, kernel, iterations=1)

    # 5. Convert back to BGR (PaddleOCR expects 3 channels usually, though it can handle gray)
    # Converting to BGR ensures compatibility with standard downstream flows
    return cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR)
