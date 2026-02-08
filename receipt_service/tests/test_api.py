"""tests/test_api.py — FastAPI endpoint integration tests."""

import pytest
from fastapi.testclient import TestClient
from receipt_service.main import app
from unittest.mock import patch, MagicMock
import numpy as np


client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

@patch("receipt_service.main.image_from_url")
def test_extract_invalid_url(mock_from_url):
    mock_from_url.side_effect = ValueError("Failed connection")
    response = client.post("/tickets/extract", json={"image_url": "http://invalid.url/img.jpg"})
    assert response.status_code == 400


@patch("receipt_service.main.run_ocr")
@patch("receipt_service.main.image_from_bytes")
def test_upload_mock_ocr(mock_img_from_bytes, mock_run_ocr):
    # Mock return values
    mock_img_from_bytes.return_value = np.zeros((100, 100, 3), dtype=np.uint8)
    mock_run_ocr.return_value = [
        {"text": "Deliveroo", "score": 0.99, "bbox": [[0,0],[100,0],[100,20],[0,20]]}
    ]

    response = client.post(
        "/tickets/upload",
        files={"file": ("test.jpg", b"fake image bytes", "image/jpeg")},
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["ticket"]["platform"] == "Deliveroo"
    assert "processing_time_ms" in data

def test_upload_wrong_type():
    response = client.post(
        "/tickets/upload",
        files={"file": ("test.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400
