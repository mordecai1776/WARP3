# WARP3/projects/centering_image/tests/test_readers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_readers.py
#  Used by   : nothing yet; written for its work unit
#  Uses      : json
#              tempfile
#              pathlib
#              unittest
#              PIL
#              readers
#  Description:
#    bring a test up to a rule it was made before
#  User intention:
#    bring a test up to a rule it was made before (from: practice)
# ============================================================================
import json
import tempfile
from pathlib import Path
from unittest import TestCase
from PIL import Image

from readers import (
    OllamaReader,
    test_searched_image,
    combine,
    available_readers,
    fully_recognised,
)


class ReadersTestCase(TestCase):
    """Tests for the centering_image readers artifact."""

    def setUp(self):
        """Prepare a temporary image file for all tests."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.image_path = self.temp_dir / "test_image.png"
        # Create a simple 64x64 RGB image using PIL
        from PIL import Image
        self.pil_img = Image.new("RGB", (64, 64), color="blue")
        self.pil_img.save(self.image_path)

    def tearDown(self):
        """Clean up temporary files."""
        try:
            self.pil_img.close()
            self.pil_img = None
        except Exception:
            pass

    def test_combine_aggregates_scores(self):
        """Assert that combine correctly averages scores from a list of reader dicts."""
        evidence_list = [
            {"name": "reader_a", "score": 0.8, "observation": "good"},
            {"name": "reader_b", "score": 0.9, "observation": "better"},
            {"name": "reader_c", "score": 0.7, "observation": "okay"},
        ]
        
        result = combine(evidence_list, expected=3)
        
        self.assertEqual(result["score"], 0.8)  # (0.8+0.9+0.7)/3
        self.assertEqual(result["minimum"], 0.7)
        self.assertTrue(result["complete"])

    def test_combine_handles_mixed_scores(self):
        """Assert that combine handles a mix of explicit and derived scores."""
        evidence_list = [
            {"name": "reader_a", "score": 0.8, "score_kind": "explicit"},
            {"name": "reader_b", "score": 0.75, "score_kind": "derived"},
        ]
        
        result = combine(evidence_list, expected=2)
        
        self.assertEqual(result["score"], 0.775)
        self.assertFalse(result["explicit"])

    def test_combine_handles_single_reader(self):
        """Assert that combine works with a single reader in the list."""
        evidence_list = [{"name": "solo", "score": 0.9, "observation": "solo"}]
        result = combine(evidence_list, expected=1)
        
        self.assertEqual(result["score"], 0.9)
        self.assertTrue(result["complete"])

    def test_combine_handles_empty_list(self):
        """Assert that combine returns a valid dict even with an empty list."""
        result = combine([], expected=0)
        
        self.assertEqual(result["score"], None)
        self.assertFalse(result["complete"])

    def test_fully_recognised_identifies_perfect_score(self):
        """Assert that fully_recognised correctly identifies a 'perfect' evidence dict."""
        evidence = {
            "name": "perfect_reader",
            "score": 1.0,
            "minimum": 1.0,
            "complete": True,
            "explicit": True,
        }
        
        self.assertTrue(fully_recognised(evidence))

    def test_fully_recognised_fails_on_partial_score(self):
        """Assert that fully_recognised fails when minimum is not 1.0."""
        evidence = {
            "name": "partial_reader",
            "score": 0.9,
            "minimum": 0.9,
            "complete": True,
            "explicit": True,
        }
        
        self.assertFalse(fully_recognised(evidence))

    def test_test_searched_image_with_ollama_reader(self):
        """Assert that test_searched_image handles an OllamaReader instance."""
        mock_ollama = OllamaReader(name="mock_ollama", endpoint="http://127.0.0.1:11434")
        mock_ollama.read = lambda p, t: {
            "name": "mock_ollama",
            "score": 0.9,
            "observation": "clear match",
            "quality": {"clarity": 0.9, "shape_accuracy": 0.9, "detail": 0.9, "artifact_free": 0.9}
        }
        result = test_searched_image(self.image_path, {"name": "blue_square"}, readers=[mock_ollama])
        self.assertTrue(result["passed"])
        self.assertEqual(result["score"], 0.9)
        self.assertEqual(len(result["readers"]), 1)

    def test_is_reasonable_degree_with_visual_operations(self):
        """Assert that is_reasonable_degree approves an image when readers and visual ops agree."""
        from readers import is_reasonable_degree
        evidence = {"score": 0.58, "minimum": 0.50, "complete": True, "explicit": True}
        v_ops = {
            "centering": {"score": 0.85, "offset": [0.02, -0.01]},
            "contours": {"score": 0.70},
            "segmentation": {"fg_bg_contrast": 0.40},
        }
        progress = {"round": 2}
        self.assertTrue(is_reasonable_degree(evidence, visual_ops=v_ops, progress=progress))

    def test_is_reasonable_degree_fails_on_poor_structure(self):
        """Assert that is_reasonable_degree does not pass an image with wild offset and no contrast."""
        from readers import is_reasonable_degree
        evidence = {"score": 0.45, "minimum": 0.35, "complete": True, "explicit": True}
        v_ops = {
            "centering": {"score": 0.20, "offset": [0.45, 0.40]},
            "contours": {"score": 0.10},
            "segmentation": {"fg_bg_contrast": 0.01},
        }
        self.assertFalse(is_reasonable_degree(evidence, visual_ops=v_ops, progress={"round": 1}))

    def test_is_reasonable_degree_rejects_blurry_blob_at_high_rounds(self):
        """Assert that an unformed blurry blob is never approved even at round 11."""
        from readers import is_reasonable_degree, is_competent
        flawed_evidence = {"score": 0.15, "minimum": 0.0, "complete": True, "explicit": False}
        progress = {"round": 11}
        flawed_v_ops = {
            "centering": {"score": 0.96, "offset": [0.007, 0.013]},
            "contours": {"score": 0.09, "edge_density": 0.0},
            "segmentation": {"fg_bg_contrast": 0.071},
            "sharpening": {"acutance": 0.21, "classification": "blurry image"},
        }
        self.assertFalse(is_competent(flawed_evidence, progress=progress))
        self.assertFalse(is_reasonable_degree(flawed_evidence, visual_ops=flawed_v_ops, progress=progress))


