"""Tests for ActionPopulation and visual action networks."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageDraw

from projects.centering_image.action_population import (
    ActionPopulation, VISUAL_ACTIONS, effect_bounding_box, effect_masking,
    effect_image_fill, effect_contour_trace, effect_spatial_centering,
    effect_pose_align, effect_sharpen, effect_depth_estimate
)
from projects.centering_image.visual_operations import VisualOperationsAnalyzer


class TestActionPopulation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

        # Create a test circle image
        self.img = Image.new("RGB", (64, 64), color=(0, 0, 0))
        draw = ImageDraw.Draw(self.img)
        draw.ellipse([20, 20, 44, 44], fill=(200, 200, 200))
        self.img_path = self.tmp_path / "test.png"
        self.img.save(self.img_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_visual_actions_registered(self):
        pop = ActionPopulation()
        for name in VISUAL_ACTIONS:
            self.assertIn(name, pop.book.pairs)
            action = pop.book.pairs[name]
            self.assertEqual(action.name, name)
            self.assertTrue(callable(action.effect))

    def test_effect_bounding_box(self):
        shifted = effect_bounding_box(self.img, "shift_up")
        self.assertEqual(shifted.size, (64, 64))
        cropped = effect_bounding_box(self.img, "tight_crop", {"bbox": [0.2, 0.2, 0.8, 0.8]})
        self.assertEqual(cropped.size, (64, 64))

    def test_effect_masking(self):
        masked_fg, mask = effect_masking(self.img, "mask_foreground")
        self.assertEqual(masked_fg.size, (64, 64))
        self.assertEqual(mask.shape, (64, 64))
        self.assertTrue(np.any(mask > 0))

        masked_up, _ = effect_masking(self.img, "mask_upper_third")
        self.assertEqual(masked_up.size, (64, 64))

    def test_effect_image_fill(self):
        filled = effect_image_fill(self.img, "fill_background", fill_color=(50, 50, 50))
        self.assertEqual(filled.size, (64, 64))
        contrast_boost = effect_image_fill(self.img, "fill_ambient_contrast")
        self.assertEqual(contrast_boost.size, (64, 64))

    def test_effect_contour_trace(self):
        sharpened = effect_contour_trace(self.img, "sharpen_laplacian")
        self.assertEqual(sharpened.size, (64, 64))
        traced = effect_contour_trace(self.img, "trace_outer_edge")
        self.assertEqual(traced.size, (64, 64))

    def test_effect_spatial_centering(self):
        centered = effect_spatial_centering(self.img, "center_align", offset=[0.1, -0.1])
        self.assertEqual(centered.size, (64, 64))

    def test_effect_pose_align(self):
        tilted = effect_pose_align(self.img, "tilt_clockwise")
        self.assertEqual(tilted.size, (64, 64))
        upright = effect_pose_align(self.img, "orient_upright", {"angle": 15.0})
        self.assertEqual(upright.size, (64, 64))
        flipped = effect_pose_align(self.img, "flip_horizontal")
        self.assertEqual(flipped.size, (64, 64))

    def test_effect_sharpen(self):
        sharpened = effect_sharpen(self.img, "unsharp_mask_gentle")
        self.assertEqual(sharpened.size, (64, 64))
        boosted = effect_sharpen(self.img, "high_frequency_boost")
        self.assertEqual(boosted.size, (64, 64))
        crisp = effect_sharpen(self.img, "edge_crisp")
        self.assertEqual(crisp.size, (64, 64))

    def test_effect_depth_estimate(self):
        focused = effect_depth_estimate(self.img, "focus_foreground")
        self.assertEqual(focused.size, (64, 64))
        blurred = effect_depth_estimate(self.img, "apply_depth_blur")
        self.assertEqual(blurred.size, (64, 64))
        boosted = effect_depth_estimate(self.img, "boost_depth_contrast")
        self.assertEqual(boosted.size, (64, 64))
        shifted = effect_depth_estimate(self.img, "depth_parallax_shift")
        self.assertEqual(shifted.size, (64, 64))

    def test_determine_action_targets(self):
        pop = ActionPopulation()
        v_ops = VisualOperationsAnalyzer.analyze(self.img_path, "circle")
        targets = pop.determine_action_targets(v_ops)

        self.assertIn("action:bounding_box", targets)
        self.assertIn("action:masking", targets)
        self.assertIn("action:image_fill", targets)
        self.assertIn("action:contour_trace", targets)
        self.assertIn("action:centering", targets)
        self.assertIn("action:pose_align", targets)
        self.assertIn("action:sharpen", targets)
        self.assertIn("action:depth_estimate", targets)

    def test_execute_visual_actions(self):
        pop = ActionPopulation()
        steps = [
            {"action": "action:bounding_box", "choice": "frame_center"},
            {"action": "action:contour_trace", "choice": "sharpen_laplacian"},
            {"action": "action:image_fill", "choice": "fill_background"},
        ]
        res = pop.execute_visual_actions(self.img, steps)
        self.assertEqual(res.size, (64, 64))

    def test_train_visual_actions(self):
        pop = ActionPopulation()
        v_ops = VisualOperationsAnalyzer.analyze(self.img_path, "circle")
        dummy_state = torch.randn(1, 128)

        # Mock eye
        class MockEye:
            def __init__(self):
                self.actions = pop.book

        receipts = pop.train_visual_actions(MockEye(), v_ops, master_tensor=dummy_state)
        self.assertEqual(len(receipts), len(VISUAL_ACTIONS))
        for act_name, data in receipts.items():
            self.assertIn("choice", data)
            self.assertIn("receipt", data)


if __name__ == "__main__":
    unittest.main()
