# WARP3/projects/centering_image/visual_operations.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/visual_operations.py
#  Used by   : projects/centering_image/readers.py, trainer.py, curriculum.py,
#              warp2/ask/picture_round.py, warp2/ask/visual.py.
#  Uses      : PIL (Image, ImageFilter, ImageStat), numpy, math, pathlib.
#  Description:
#    Unified visual operations engine extracting what visual models and
#    image-processing pipelines do to images, turning every operation into
#    training signals:
#      1. Spatial Centering & Bounding:
#         - Centroid (cx, cy), bounding box [ymin, xmin, ymax, xmax],
#           offset from center (dx, dy), and framing coverage.
#      2. Contours & High-Frequency Edges:
#         - Sobel/Laplacian gradient energy, edge density, contour sharpness,
#           separating blurry noise from crisp geometric forms.
#      3. Figure-Ground Segmentation:
#         - Silhouette extraction, foreground/background contrast, mask compactness.
#      4. Multi-Scale Frequency Decomposition:
#         - Low-frequency (color tones & mass), mid-frequency (shape outlines),
#           high-frequency (fine details, fur, whiskers).
#      5. Anatomical Part Alignment:
#         - Spatial vertical/horizontal distribution matching domain anatomy.
#      6. Training Feedback & Corrective Guidance:
#         - Produces actionable correction vectors (e.g. shift_x, shift_y,
#           sharpen_factor, contrast_boost) to guide generator training.
#  User intention (Andrew, 2026-10-05):
#    "Lets get some some system to learn all of the other things that visual models
#     do to images to have all of that act as training through centering training
#     or what ever is best to have the systems improve."
# ============================================================================
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Mapping, Sequence
import numpy as np
from PIL import Image, ImageFilter, ImageStat


class VisualOperationsAnalyzer:
    """Extracts spatial, edge, segmentation, and frequency operations from an image for training."""

    @staticmethod
    def analyze(image_path: Path | str | Image.Image, subject: str = "") -> dict[str, Any]:
        """Run all visual operations on the image, returning structured training features."""
        if isinstance(image_path, Image.Image):
            rgb_img = image_path.convert("RGB")
            gray_img = image_path.convert("L")
            w, h = rgb_img.size
            arr_gray = np.array(gray_img, dtype=np.float32) / 255.0
            arr_rgb = np.array(rgb_img, dtype=np.float32) / 255.0
        else:
            p = Path(image_path)
            if not _is_there(p):
                return {
                    "centering": {"score": 0.0, "offset": [0.0, 0.0], "bbox": [0.0, 0.0, 1.0, 1.0]},
                    "contours": {"score": 0.0, "edge_density": 0.0, "gradient_energy": 0.0},
                    "segmentation": {"score": 0.0, "fg_bg_contrast": 0.0, "coverage": 0.0},
                    "frequency": {"low": 1.0, "mid": 0.0, "high": 0.0, "high_ratio": 0.0},
                    "parts_spatial": {"score": 0.5, "vertical_balance": 0.5},
                    "temporal": {"score": 0.5, "trajectory_velocity": [0.0, 0.0, 0.0], "temporal_persistence": 0.5},
                    "guidance": {"shift_x": 0.0, "shift_y": 0.0, "sharpen_factor": 1.0, "contrast_boost": 1.0},
                    "composite_score": 0.0,
                }

            try:
                with _open_picture(p) as img:
                    rgb_img = img.convert("RGB")
                    gray_img = img.convert("L")
                    w, h = rgb_img.size
                    arr_gray = np.array(gray_img, dtype=np.float32) / 255.0
                    arr_rgb = np.array(rgb_img, dtype=np.float32) / 255.0
            except Exception:
                return {
                    "centering": {"score": 0.0, "offset": [0.0, 0.0], "bbox": [0.0, 0.0, 1.0, 1.0]},
                    "contours": {"score": 0.0, "edge_density": 0.0, "gradient_energy": 0.0},
                    "segmentation": {"score": 0.0, "fg_bg_contrast": 0.0, "coverage": 0.0},
                    "frequency": {"low": 1.0, "mid": 0.0, "high": 0.0, "high_ratio": 0.0},
                    "parts_spatial": {"score": 0.5, "vertical_balance": 0.5},
                    "temporal": {"score": 0.5, "trajectory_velocity": [0.0, 0.0, 0.0], "temporal_persistence": 0.5},
                    "guidance": {"shift_x": 0.0, "shift_y": 0.0, "sharpen_factor": 1.0, "contrast_boost": 1.0},
                    "composite_score": 0.0,
                }

        try:

            # 1. Spatial Centering & Bounding Box
            centering_data = VisualOperationsAnalyzer._compute_centering(arr_gray)

            # 2. Contours, Edges, & High-Frequency Sharpness
            contour_data = VisualOperationsAnalyzer._compute_contours(gray_img, arr_gray)

            # 3. Figure-Ground Segmentation & Silhouette
            segmentation_data = VisualOperationsAnalyzer._compute_segmentation(arr_gray, arr_rgb)

            # 4. Multi-Scale Frequency Decomposition
            frequency_data = VisualOperationsAnalyzer._compute_frequency(arr_gray)

            # 5. Anatomical Part Spatial Alignment
            parts_spatial_data = VisualOperationsAnalyzer._compute_parts_spatial(arr_gray, subject)

            # 6. Pose Analysis & Orientation
            pose_data = VisualOperationsAnalyzer._compute_pose(arr_gray, subject)

            # 7. Photographic Sharpening & Acutance
            sharpening_data = VisualOperationsAnalyzer._compute_sharpening(gray_img, arr_gray)

            # 8. Monocular Depth Estimation & Layering
            depth_data = VisualOperationsAnalyzer._compute_depth(arr_gray, arr_rgb, segmentation_data)

            # 9. 4D Spatio-Temporal Motion & Dynamics
            temporal_data = VisualOperationsAnalyzer._compute_temporal(arr_gray, centering_data, depth_data)

            # 10. Corrective Guidance for Training
            guidance = VisualOperationsAnalyzer._compute_guidance(
                centering_data, contour_data, segmentation_data, frequency_data, pose_data, sharpening_data, depth_data
            )

            # Composite Visual Operations Score
            c_score = centering_data["score"]
            edge_score = contour_data["score"]
            seg_score = segmentation_data["score"]
            high_ratio = frequency_data["high_ratio"]
            pose_score = pose_data["score"]
            sharp_score = sharpening_data["score"]
            depth_score = depth_data["score"]

            composite_score = float(np.clip(
                0.20 * c_score + 0.20 * edge_score + 0.15 * seg_score + 0.15 * min(1.0, high_ratio * 4.0)
                + 0.10 * pose_score + 0.10 * sharp_score + 0.10 * depth_score,
                0.0, 1.0
            ))

            return {
                "centering": centering_data,
                "contours": contour_data,
                "segmentation": segmentation_data,
                "frequency": frequency_data,
                "parts_spatial": parts_spatial_data,
                "pose": pose_data,
                "sharpening": sharpening_data,
                "depth": depth_data,
                "temporal": temporal_data,
                "guidance": guidance,
                "composite_score": round(composite_score, 4),
            }
        except Exception as exc:
            return {
                "error": str(exc),
                "centering": {"score": 0.0, "offset": [0.0, 0.0], "bbox": [0.0, 0.0, 1.0, 1.0]},
                "contours": {"score": 0.0, "edge_density": 0.0, "gradient_energy": 0.0},
                "segmentation": {"score": 0.0, "fg_bg_contrast": 0.0, "coverage": 0.0},
                "frequency": {"low": 1.0, "mid": 0.0, "high": 0.0, "high_ratio": 0.0},
                "temporal": {"score": 0.5, "trajectory_velocity": [0.0, 0.0, 0.0], "temporal_persistence": 0.5},
                "parts_spatial": {"score": 0.5, "vertical_balance": 0.5},
                "pose": {"pose_type": "neutral", "orientation_degrees": 0.0, "symmetry": 0.5, "score": 0.5},
                "sharpening": {"acutance": 0.0, "is_sharp": False, "classification": "blurry image", "score": 0.0},
                "depth": {"depth_layer": "flat depth", "mean_depth": 0.5, "depth_range": 0.0, "foreground_depth": 0.5, "background_depth": 0.5, "score": 0.0},
                "guidance": {"shift_x": 0.0, "shift_y": 0.0, "sharpen_factor": 1.0, "contrast_boost": 1.0, "depth_need": 0.5},
                "composite_score": 0.0,
            }

    @staticmethod
    def _compute_centering(gray: np.ndarray) -> dict[str, Any]:
        """Compute center of mass, bounding box, and offset from (0.5, 0.5)."""
        h, w = gray.shape
        # Weight by deviation from border average (assumed background)
        border_val = float(np.mean([
            gray[0, :].mean(), gray[-1, :].mean(), gray[:, 0].mean(), gray[:, -1].mean()
        ]))
        diff = np.abs(gray - border_val)
        total_mass = float(np.sum(diff))

        if total_mass < 1e-4:
            return {
                "score": 0.5,
                "center": [0.5, 0.5],
                "offset": [0.0, 0.0],
                "bbox": [0.0, 0.0, 1.0, 1.0],
                "coverage": 1.0,
            }

        # Calculate centroid (cy, cx)
        y_indices, x_indices = np.indices((h, w))
        cy = float(np.sum(y_indices * diff) / (total_mass * h))
        cx = float(np.sum(x_indices * diff) / (total_mass * w))

        # Centering offset from ideal center (0.5, 0.5)
        offset_y = cy - 0.5
        offset_x = cx - 0.5
        dist = math.sqrt(offset_x ** 2 + offset_y ** 2)

        # Centering score: 1.0 at center, falling off as subject drifts to border
        c_score = float(np.clip(1.0 - (dist * 2.5), 0.0, 1.0))

        # Approximate bounding box where significant mass is located (> 15% max diff)
        thresh = 0.15 * float(np.max(diff))
        active_y, active_x = np.where(diff > thresh)
        if len(active_y) > 0 and len(active_x) > 0:
            ymin = float(np.min(active_y) / h)
            ymax = float(np.max(active_y) / h)
            xmin = float(np.min(active_x) / w)
            xmax = float(np.max(active_x) / w)
            coverage = float((ymax - ymin) * (xmax - xmin))
        else:
            ymin, ymax, xmin, xmax = 0.0, 1.0, 0.0, 1.0
            coverage = 1.0

        return {
            "score": round(c_score, 4),
            "center": [round(cx, 4), round(cy, 4)],
            "offset": [round(offset_x, 4), round(offset_y, 4)],
            "bbox": [round(ymin, 4), round(xmin, 4), round(ymax, 4), round(xmax, 4)],
            "coverage": round(coverage, 4),
        }

    @staticmethod
    def _compute_contours(pil_gray: Image.Image, gray: np.ndarray) -> dict[str, Any]:
        """Compute edge clarity, gradient magnitude, and contour density."""
        # Compute 2D gradient via numpy (immune to convolution border padding artifacts)
        gy, gx = np.gradient(gray)
        grad_mag = np.sqrt(gx ** 2 + gy ** 2)

        gradient_energy = float(np.mean(grad_mag ** 2))
        edge_density = float(np.mean(grad_mag > 0.10))
        grad_std = float(np.std(grad_mag))

        # Variance of Laplacian for second-order curvature / focus
        # Exclude 1-pixel border to avoid boundary padding edge effects
        if gray.shape[0] > 4 and gray.shape[1] > 4:
            interior = gray[1:-1, 1:-1]
            lap = (
                gray[0:-2, 1:-1] + gray[2:, 1:-1] +
                gray[1:-1, 0:-2] + gray[1:-1, 2:] - 4.0 * interior
            )
            lap_var = float(np.var(lap))
        else:
            lap_var = 0.0

        # Score between 0 (completely blurred/flat) and 1 (sharp contours)
        # Normalized so sharp contours score high, flat or blurry fields score near 0
        edge_score = float(np.clip(math.tanh(grad_std * 15.0 + edge_density * 8.0 + lap_var * 40.0), 0.0, 1.0))

        return {
            "score": round(edge_score, 4),
            "edge_density": round(edge_density, 4),
            "gradient_energy": round(gradient_energy, 4),
            "laplacian_variance": round(lap_var, 6),
        }

    @staticmethod
    def _compute_segmentation(gray: np.ndarray, rgb: np.ndarray) -> dict[str, Any]:
        """Compute figure-ground separation and silhouette compactness."""
        # Simple adaptive separation using mean split
        mean_val = float(np.mean(gray))
        fg_mask = gray > mean_val
        bg_mask = ~fg_mask

        fg_mean = float(np.mean(gray[fg_mask])) if np.any(fg_mask) else 0.0
        bg_mean = float(np.mean(gray[bg_mask])) if np.any(bg_mask) else 0.0
        contrast = abs(fg_mean - bg_mean)

        # Silhouette coverage
        coverage = float(np.mean(fg_mask))

        # Segmentation score favors clear distinction between subject and background
        seg_score = float(np.clip(contrast * 2.5, 0.0, 1.0))

        return {
            "score": round(seg_score, 4),
            "fg_bg_contrast": round(contrast, 4),
            "coverage": round(coverage, 4),
        }

    @staticmethod
    def _compute_frequency(gray: np.ndarray) -> dict[str, Any]:
        """Decompose spatial frequency into low, mid, and high bands."""
        # 2D Fast Fourier Transform
        f = np.fft.fft2(gray)
        fshift = np.fft.fftshift(f)
        magnitude = np.abs(fshift)

        h, w = gray.shape
        cy, cx = h // 2, w // 2
        y, x = np.ogrid[:h, :w]
        r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        max_r = math.sqrt(cx ** 2 + cy ** 2)

        # Three frequency bands
        low_band = r < (0.15 * max_r)
        mid_band = (r >= (0.15 * max_r)) & (r < (0.45 * max_r))
        high_band = r >= (0.45 * max_r)

        total_mag = float(np.sum(magnitude)) + 1e-8
        low_energy = float(np.sum(magnitude[low_band])) / total_mag
        mid_energy = float(np.sum(magnitude[mid_band])) / total_mag
        high_energy = float(np.sum(magnitude[high_band])) / total_mag

        high_ratio = high_energy / max(1e-4, low_energy)

        return {
            "low": round(low_energy, 4),
            "mid": round(mid_energy, 4),
            "high": round(high_energy, 4),
            "high_ratio": round(high_ratio, 4),
        }

    @staticmethod
    def _compute_parts_spatial(gray: np.ndarray, subject: str) -> dict[str, Any]:
        """Evaluate vertical and horizontal distribution against anatomical expectations."""
        h, w = gray.shape
        # Top third (ears/head in four-legged animals), middle third (face/torso), bottom third (paws/limbs)
        top_third = float(np.var(gray[: h // 3, :]))
        mid_third = float(np.var(gray[h // 3 : 2 * h // 3, :]))
        bot_third = float(np.var(gray[2 * h // 3 :, :]))

        total_var = top_third + mid_third + bot_third + 1e-8
        top_share = top_third / total_var
        bot_share = bot_third / total_var

        # Natural animals and objects have structured variations across upper/middle/lower sectors
        balance_score = float(np.clip(1.0 - abs(top_share - 0.33) - abs(bot_share - 0.33), 0.0, 1.0))

        return {
            "score": round(balance_score, 4),
            "vertical_balance": round(top_share, 4),
            "top_activity": round(top_third, 4),
            "mid_activity": round(mid_third, 4),
            "bottom_activity": round(bot_third, 4),
        }

    @staticmethod
    def _compute_pose(gray: np.ndarray, subject: str = "") -> dict[str, Any]:
        """Analyzes spatial orientation, aspect ratio, symmetry, and classifies pose."""
        h, w = gray.shape
        border_val = float(np.mean([
            gray[0, :].mean(), gray[-1, :].mean(), gray[:, 0].mean(), gray[:, -1].mean()
        ]))
        diff = np.abs(gray - border_val)
        total_mass = float(np.sum(diff))

        if total_mass < 1e-4:
            return {
                "pose_type": "neutral",
                "aspect_ratio": 1.0,
                "orientation_degrees": 0.0,
                "symmetry": 0.5,
                "score": 0.5,
            }

        y_indices, x_indices = np.indices((h, w))
        cy = float(np.sum(y_indices * diff) / total_mass)
        cx = float(np.sum(x_indices * diff) / total_mass)

        # Second-order central moments
        mu20 = float(np.sum((x_indices - cx) ** 2 * diff) / total_mass)
        mu02 = float(np.sum((y_indices - cy) ** 2 * diff) / total_mass)
        mu11 = float(np.sum((x_indices - cx) * (y_indices - cy) * diff) / total_mass)

        # Orientation angle in degrees (-90 to +90)
        theta_rad = 0.5 * math.atan2(2.0 * mu11, (mu20 - mu02) + 1e-8)
        theta_deg = math.degrees(theta_rad)

        # Bounding box aspect ratio (w / h)
        thresh = 0.15 * float(np.max(diff))
        active_y, active_x = np.where(diff > thresh)
        if len(active_y) > 0 and len(active_x) > 0:
            box_h = max(1, np.max(active_y) - np.min(active_y))
            box_w = max(1, np.max(active_x) - np.min(active_x))
            aspect = float(box_w / box_h)
        else:
            aspect = 1.0

        # Bilateral symmetry around vertical centroid
        int_cx = int(round(cx))
        span = min(int_cx, w - int_cx)
        if span > 2:
            left_half = diff[:, int_cx - span : int_cx]
            right_half = np.fliplr(diff[:, int_cx : int_cx + span])
            denom = float(np.sum(left_half) + np.sum(right_half)) + 1e-8
            sym_diff = float(np.sum(np.abs(left_half - right_half)))
            symmetry = float(np.clip(1.0 - (sym_diff / denom), 0.0, 1.0))
        else:
            symmetry = 0.5

        top_half = float(np.sum(diff[: h // 2, :]))
        bot_half = float(np.sum(diff[h // 2 :, :])) + 1e-8
        vertical_ratio = top_half / bot_half

        if aspect > 1.45:
            pose_type = "lying pose"
        elif aspect < 0.85:
            pose_type = "standing pose"
        elif vertical_ratio < 0.85:
            pose_type = "sitting pose"
        elif symmetry > 0.70:
            pose_type = "front view"
        else:
            pose_type = "profile view"

        return {
            "pose_type": pose_type,
            "aspect_ratio": round(aspect, 4),
            "orientation_degrees": round(theta_deg, 2),
            "symmetry": round(symmetry, 4),
            "score": round(0.5 + 0.5 * symmetry, 4),
        }

    @staticmethod
    def _compute_sharpening(pil_gray: Image.Image, gray: np.ndarray) -> dict[str, Any]:
        """Measures photographic acutance, unsharp mask response, and sharpness classification."""
        gy, gx = np.gradient(gray)
        grad_mag = np.sqrt(gx ** 2 + gy ** 2)
        mean_edge_grad = float(np.mean(grad_mag[grad_mag > 0.05])) if np.any(grad_mag > 0.05) else 0.0
        acutance = float(np.clip(mean_edge_grad * 4.0, 0.0, 1.0))

        unsharp = pil_gray.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))
        arr_unsharp = np.array(unsharp, dtype=np.float32) / 255.0
        diff_unsharp = float(np.mean(np.abs(arr_unsharp - gray)))
        sharpening_potential = float(np.clip(diff_unsharp * 20.0, 0.0, 1.0))

        if acutance >= 0.60:
            classification = "sharp image"
            is_sharp = True
        elif acutance >= 0.30:
            classification = "soft focus"
            is_sharp = False
        else:
            classification = "blurry image"
            is_sharp = False

        return {
            "acutance": round(acutance, 4),
            "is_sharp": is_sharp,
            "classification": classification,
            "sharpening_potential": round(sharpening_potential, 4),
            "score": round(acutance, 4),
        }

    @staticmethod
    def _compute_depth(
        gray: np.ndarray,
        rgb: np.ndarray,
        segmentation: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Monocular depth estimation via perspective gradient, contrast attenuation, and edge sharpness."""
        h, w = gray.shape
        y_coords = np.linspace(0.0, 1.0, h)[:, None]  # 0 at top (horizon/far), 1 at bottom (ground/near)

        # 1. Perspective vertical cue (higher in image = farther, so depth inverted: 1 - y)
        perspective_depth = 1.0 - y_coords

        # 2. Local edge sharpness cue (sharper regions are typically in-focus foreground)
        gy, gx = np.gradient(gray)
        local_grad = np.sqrt(gx ** 2 + gy ** 2)
        grad_norm = np.clip(local_grad * 5.0, 0.0, 1.0)
        focus_depth = 1.0 - grad_norm

        # 3. Figure-ground mask cue
        mean_val = float(np.mean(gray))
        fg_mask = gray > mean_val
        if np.mean(fg_mask) > 0.85 or np.mean(fg_mask) < 0.15:
            border_val = float(np.mean([gray[0, :].mean(), gray[-1, :].mean(), gray[:, 0].mean(), gray[:, -1].mean()]))
            fg_mask = np.abs(gray - border_val) > 0.10

        # Combine into synthesized depth map (0.0 = near, 1.0 = far)
        depth_map = 0.50 * perspective_depth + 0.30 * focus_depth + 0.20 * (~fg_mask).astype(np.float32)
        depth_map = np.clip(depth_map, 0.0, 1.0)

        fg_depth = float(np.mean(depth_map[fg_mask])) if np.any(fg_mask) else 0.35
        bg_depth = float(np.mean(depth_map[~fg_mask])) if np.any(~fg_mask) else 0.75
        depth_range = float(abs(bg_depth - fg_depth))
        mean_depth = float(np.mean(depth_map))

        # Depth layer classification
        if depth_range > 0.35:
            depth_layer = "shallow depth of field"
        elif depth_range > 0.18:
            depth_layer = "layered depth"
        elif np.std(depth_map) > 0.15:
            depth_layer = "deep focus"
        else:
            depth_layer = "flat depth"

        depth_score = float(np.clip(depth_range * 2.5 + np.std(depth_map) * 2.0, 0.0, 1.0))

        return {
            "depth_layer": depth_layer,
            "mean_depth": round(mean_depth, 4),
            "depth_range": round(depth_range, 4),
            "foreground_depth": round(fg_depth, 4),
            "background_depth": round(bg_depth, 4),
            "score": round(depth_score, 4),
        }

    @staticmethod
    def _compute_temporal(
        gray: np.ndarray,
        centering: dict[str, Any],
        depth: dict[str, Any],
    ) -> dict[str, Any]:
        """Estimate 4D spatio-temporal dynamics, motion vector, and temporal stability cues."""
        offset = centering.get("offset", [0.0, 0.0])
        dx, dy = float(offset[0]), float(offset[1])
        gy, gx = np.gradient(gray)
        flow_x = float(np.mean(gx))
        flow_y = float(np.mean(gy))
        motion_magnitude = float(math.sqrt(flow_x ** 2 + flow_y ** 2))
        depth_val = float(depth.get("mean_depth", 0.5))

        trajectory_velocity = [round(dx * 2.0, 4), round(dy * 2.0, 4), round((0.5 - depth_val) * 1.5, 4)]
        persistence_score = float(np.clip(1.0 - (math.sqrt(dx ** 2 + dy ** 2) * 1.5), 0.0, 1.0))

        return {
            "motion_magnitude": round(motion_magnitude, 4),
            "trajectory_velocity": trajectory_velocity,
            "temporal_persistence": round(persistence_score, 4),
            "flow_direction": [round(flow_x, 4), round(flow_y, 4)],
            "score": round(persistence_score, 4),
        }

    @staticmethod
    def _compute_guidance(
        centering: dict[str, Any],
        contours: dict[str, Any],
        segmentation: dict[str, Any],
        frequency: dict[str, Any],
        pose: dict[str, Any] | None = None,
        sharpening: dict[str, Any] | None = None,
        depth: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Compute corrective guidance vectors to steer generator training."""
        offset = centering.get("offset", [0.0, 0.0])
        shift_x = -float(offset[0])
        shift_y = -float(offset[1])

        edge_deficiency = max(0.0, 0.60 - contours.get("score", 0.0))
        sharpen_factor = 1.0 + (edge_deficiency * 2.0)

        contrast_deficiency = max(0.0, 0.50 - segmentation.get("fg_bg_contrast", 0.0))
        contrast_boost = 1.0 + (contrast_deficiency * 1.5)

        unsharp_need = (sharpening or {}).get("sharpening_potential", 0.0)
        pose_align_need = 1.0 - (pose or {}).get("symmetry", 0.5)
        depth_need = 1.0 - (depth or {}).get("score", 0.5)

        return {
            "shift_x": round(shift_x, 4),
            "shift_y": round(shift_y, 4),
            "sharpen_factor": round(sharpen_factor, 3),
            "contrast_boost": round(contrast_boost, 3),
            "unsharp_need": round(unsharp_need, 4),
            "pose_align_need": round(pose_align_need, 4),
            "depth_need": round(depth_need, 4),
        }


def _is_there(path) -> bool:
    """Intention (BUILD_LOG 1601c): whether there is such a picture - asked of the small form when the warp is beside
    this code (its file, or what is kept small after its original went to deep storage); the project on its own
    asks its file as before."""
    try:
        from warp2.tags.media.pictures import is_there
    except ImportError:  # fault: ok - the project alone, with no warp beside it, has only its file to ask
        return Path(path).is_file()
    return is_there(path)


def _open_picture(source):
    """Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1592c): a picture is
    opened from its small form first when the warp is beside this code (warp2/tags/media/pictures.py); the project on
    its own, with no warp beside it, opens the file as before. Looked up at each call, so the order things are loaded
    in cannot leave this reading files for good."""
    try:
        from warp2.tags.media.pictures import open_picture
    except ImportError:  # fault: ok - the project alone, with no warp beside it, opens the file itself
        from PIL import Image
        return Image.open(source)
    return open_picture(source)
