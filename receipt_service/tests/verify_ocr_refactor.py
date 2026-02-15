"""
Verification script for OCR Engine Refactor.
Run this script to verify that ocr_engine.py correctly integrates with DocTR 
and outputs the expected format.
"""
import sys
import unittest
from unittest.mock import MagicMock, patch
import numpy as np

# Mock doctr before importing ocr_engine to avoid loading actual models
sys.modules["doctr"] = MagicMock()
sys.modules["doctr.models"] = MagicMock()
sys.modules["doctr.io"] = MagicMock()

from receipt_service.ocr_engine import run_ocr

class TestOCREngine(unittest.TestCase):
    @patch("receipt_service.ocr_engine.get_ocr_model")
    def test_run_ocr_format(self, mock_get_model):
        # 1. Setup Mock Result from DocTR
        # Structure: Result -> Pages -> Blocks -> Lines -> Words
        mock_word = MagicMock()
        mock_word.value = "TestWord"
        mock_word.confidence = 0.99

        mock_line = MagicMock()
        mock_line.words = [mock_word]
        # Geometry: ((xmin, ymin), (xmax, ymax))
        mock_line.geometry = ((0.1, 0.2), (0.5, 0.6)) 
        # Expected bbox: [ymin, xmin, ymax, xmax] -> [0.2, 0.1, 0.6, 0.5]

        mock_block = MagicMock()
        mock_block.lines = [mock_line]

        mock_page = MagicMock()
        mock_page.blocks = [mock_block]

        mock_result = MagicMock()
        mock_result.pages = [mock_page]

        # Mock model inference
        mock_model_instance = MagicMock()
        mock_model_instance.return_value = mock_result
        mock_get_model.return_value = mock_model_instance

        # 2. Run OCR
        # Create dummy image (100x100 BGR)
        dummy_image = np.zeros((100, 100, 3), dtype=np.uint8)
        results = run_ocr(dummy_image)

        # 3. Verify Output
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 1)
        
        item = results[0]
        self.assertIn("text", item)
        self.assertIn("confidence", item)
        self.assertIn("bbox", item)

        self.assertEqual(item["text"], "TestWord")
        self.assertEqual(item["confidence"], 0.99)
        # Verify BBox [y_min, x_min, y_max, x_max]
        # Input geometry: ((0.1, 0.2), (0.5, 0.6)) -> (xmin, ymin), (xmax, ymax)
        self.assertEqual(item["bbox"], [0.2, 0.1, 0.6, 0.5])

        print("\n✅ OCR Engine verification passed!")
        print(f"Output: {item}")

if __name__ == "__main__":
    unittest.main()
