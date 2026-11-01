"""Tests for VisualOperationsAnalyzer and operational training feedback."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from projects.centering_image.visual_operations import VisualOperationsAnalyzer
from projects.centering_image.curriculum import Curriculum, judge, DIMENSIONS
from projects.centering_image.trainer import TrainingBlock
from projects.centering_image.generator import form_tag
from projects.behemoth_eye.eye.taxonomy import AbilityBalancer


class TestVisualOperations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

        # Create a synthetic test image with a centered white circle on black background
        self.centered_img_path = self.tmp_path / "centered_circle.png"
        img = Image.new("RGB", (100, 100), color=(0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([30, 30, 70, 70], fill=(255, 255, 255), outline=(255, 255, 255))
        img.save(self.centered_img_path)

        # Create an off-center test image in top-left
        self.offcenter_img_path = self.tmp_path / "offcenter_circle.png"
        img2 = Image.new("RGB", (100, 100), color=(0, 0, 0))
        draw2 = ImageDraw.Draw(img2)
        draw2.ellipse([5, 5, 25, 25], fill=(255, 255, 255))
        img2.save(self.offcenter_img_path)

        # Create a blurry featureless image
        self.blurry_img_path = self.tmp_path / "blurry.png"
        arr = np.full((100, 100, 3), 128, dtype=np.uint8)
        Image.fromarray(arr).save(self.blurry_img_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_centering_detection(self):
        res_centered = VisualOperationsAnalyzer.analyze(self.centered_img_path, "circle")
        c_centered = res_centered["centering"]
        self.assertGreater(c_centered["score"], 0.80)
        self.assertLess(abs(c_centered["offset"][0]), 0.10)
        self.assertLess(abs(c_centered["offset"][1]), 0.10)

        res_offcenter = VisualOperationsAnalyzer.analyze(self.offcenter_img_path, "circle")
        c_offcenter = res_offcenter["centering"]
        self.assertLess(c_offcenter["score"], c_centered["score"])
        self.assertLess(c_offcenter["offset"][0], -0.20)
        self.assertLess(c_offcenter["offset"][1], -0.20)

    def test_contour_and_edge_detection(self):
        res_sharp = VisualOperationsAnalyzer.analyze(self.centered_img_path, "circle")
        res_blurry = VisualOperationsAnalyzer.analyze(self.blurry_img_path, "circle")

        self.assertGreater(res_sharp["contours"]["score"], res_blurry["contours"]["score"])
        self.assertGreater(res_sharp["contours"]["edge_density"], res_blurry["contours"]["edge_density"])
        # Blurry image should trigger sharpening guidance
        self.assertGreater(res_blurry["guidance"]["sharpen_factor"], 1.5)

    def test_curriculum_and_judge_integration(self):
        standard = Curriculum().standard()
        self.assertIn("centering", standard)
        self.assertIn("contour_definition", standard)
        self.assertIn("centering", DIMENSIONS)
        self.assertIn("contour_definition", DIMENSIONS)

        # High quality reader passes
        passing_readers = [
            {"score": 1.0, "quality": {d: 1.0 for d in DIMENSIONS}},
            {"score": 1.0, "quality": {d: 1.0 for d in DIMENSIONS}}
        ]
        verdict = judge(passing_readers, standard, expected=2)
        self.assertTrue(verdict["passed"])

        # Poor centering fails judge
        failing_readers = [
            {"score": 1.0, "quality": {d: 1.0 if d != "centering" else 0.2 for d in DIMENSIONS}},
            {"score": 1.0, "quality": {d: 1.0 if d != "centering" else 0.2 for d in DIMENSIONS}}
        ]
        fail_verdict = judge(failing_readers, standard, expected=2)
        self.assertFalse(fail_verdict["passed"])
        self.assertIn("centering below standard", fail_verdict["failures"])

    def test_ability_balancer_records_visual_operations(self):
        balancer = AbilityBalancer(state_dir=self.tmp_path)
        res = VisualOperationsAnalyzer.analyze(self.centered_img_path, "cat")
        recorded = balancer.record_visual_operations("cat", res)

        self.assertIn("cat centering", balancer.abilities)
        self.assertIn("cat contours", balancer.abilities)
        self.assertIn("cat segmentation", balancer.abilities)
        self.assertIn("cat fine details", balancer.abilities)
        self.assertGreaterEqual(recorded["centering"], 0.0)

    def test_training_block_stores_visual_operations(self):
        block = TrainingBlock("test_model")
        tag = form_tag("cat")
        res = VisualOperationsAnalyzer.analyze(self.centered_img_path, "cat")
        ex = block.add(tag, self.centered_img_path, 0.8, [], visual_operations=res)

        self.assertIn("visual_operations", ex)
        self.assertEqual(ex["visual_operations"]["centering"]["score"], res["centering"]["score"])

    def test_depth_estimation(self):
        res = VisualOperationsAnalyzer.analyze(self.centered_img_path, "circle")
        self.assertIn("depth", res)
        depth = res["depth"]
        self.assertIn("depth_layer", depth)
        self.assertIn("mean_depth", depth)
        self.assertIn("depth_range", depth)
        self.assertIn("score", depth)
        self.assertGreaterEqual(depth["score"], 0.0)
        self.assertIn("depth_need", res["guidance"])


if __name__ == "__main__":
    unittest.main()
