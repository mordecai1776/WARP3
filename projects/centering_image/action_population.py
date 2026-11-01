# WARP2/projects/centering_image/action_population.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/action_population.py
#  Used by   : projects/centering_image/generator.py, experiment.py,
#              projects/centering_image/visual_operations.py.
#  Uses      : projects/behemoth_eye/eye/action_cycle.py,
#              projects/behemoth_eye/eye/actions.py,
#              projects/behemoth_eye/eye/activation.py (REST);
#              PIL (Image, ImageFilter, ImageOps), numpy, torch.
#  Description:
#    The action population: gives the action side dedicated action networks
#    for fundamental visual operations:
#      1. action:bounding_box  - spatial framing, box positioning, expansion/crop.
#      2. action:masking       - foreground/background isolation, part masks, feathering.
#      3. action:image_fill    - background leveling, contrast fill, flood interior.
#      4. action:contour_trace - perimeter outline drawing, Laplacian sharpening.
#      5. action:centering     - centroid translation, margin rebalancing.
#    Each action network is an ActionPair with an executable image effect.
#  User intention (Andrew, 2026-09-07, 2026-10-05):
#    "what about simple operations like masking and bounding boxs image fill
#     things like that. With new action networks"
# ============================================================================
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Mapping, Sequence
import numpy as np
import torch
from PIL import Image, ImageFilter, ImageOps

# Intention (2026-10-17): the Eye is found under either of its two names. The
# picture side runs with projects/ on the search path (`behemoth_eye`); the
# warp, and every restart the watcher makes, runs from the tree's root
# (`projects.behemoth_eye`). With only the first name, the sharpening pass
# after each picture (eye/warp_pictures.py) failed on every picture the warp
# made, quietly ("No module named 'behemoth_eye'").
try:
    from behemoth_eye.eye.action_cycle import ActionCycle, names_vector
    from behemoth_eye.eye.actions import ActionBook, ActionPair
    from behemoth_eye.eye.activation import REST
except ModuleNotFoundError as missing:
    if missing.name != "behemoth_eye":
        raise
    from projects.behemoth_eye.eye.action_cycle import ActionCycle, names_vector
    from projects.behemoth_eye.eye.actions import ActionBook, ActionPair
    from projects.behemoth_eye.eye.activation import REST

__all__ = [
    "ActionPopulation",
    "ActionCycle",
    "ActionBook",
    "ActionPair",
    "names_vector",
    "VISUAL_ACTIONS",
    "effect_bounding_box",
    "effect_masking",
    "effect_image_fill",
    "effect_contour_trace",
    "effect_spatial_centering",
    "effect_pose_align",
    "effect_sharpen",
    "effect_depth_estimate",
]

# The visual action networks and their discrete choices
VISUAL_ACTIONS: dict[str, list[str]] = {
    "action:bounding_box": [
        "frame_center", "shift_up", "shift_down", "shift_left", "shift_right",
        "expand_box", "shrink_box", "tight_crop"
    ],
    "action:masking": [
        "mask_foreground", "mask_background", "mask_upper_third", "mask_lower_third",
        "feather_mask", "invert_mask", "contour_mask"
    ],
    "action:image_fill": [
        "fill_background", "fill_ambient_contrast", "fill_solid", "flood_interior",
        "clear_border", "texture_wash"
    ],
    "action:contour_trace": [
        "sharpen_laplacian", "trace_outer_edge", "reinforce_silhouette", "soften_edges"
    ],
    "action:centering": [
        "center_align", "rebalance_mass", "normalize_margins"
    ],
    "action:pose_align": [
        "orient_upright", "flip_horizontal", "tilt_clockwise", "tilt_counter_clockwise",
        "align_front", "align_profile"
    ],
    "action:sharpen": [
        "unsharp_mask_gentle", "unsharp_mask_strong", "high_frequency_boost",
        "edge_crisp", "smooth_denoise", "descreen_smooth"
    ],
    "action:depth_estimate": [
        "focus_foreground", "isolate_depth_layer", "apply_depth_blur",
        "boost_depth_contrast", "depth_parallax_shift", "flatten_depth"
    ],
}


# ============================================================================
# Executable Action Effects
# ============================================================================

def effect_bounding_box(img: Image.Image, choice: str, params: dict | None = None) -> Image.Image:
    """Carries out bounding box and spatial framing choices on an image."""
    if choice == REST or choice == "frame_center":
        return img
    w, h = img.size
    shift_step = max(2, int(min(w, h) * 0.05))
    arr = np.array(img)

    if choice == "shift_up":
        arr = np.roll(arr, -shift_step, axis=0)
    elif choice == "shift_down":
        arr = np.roll(arr, shift_step, axis=0)
    elif choice == "shift_left":
        arr = np.roll(arr, -shift_step, axis=1)
    elif choice == "shift_right":
        arr = np.roll(arr, shift_step, axis=1)
    elif choice == "tight_crop":
        bbox = (params or {}).get("bbox", [0.1, 0.1, 0.9, 0.9])
        ymin, xmin, ymax, xmax = bbox
        crop_box = (int(xmin * w), int(ymin * h), int(xmax * w), int(ymax * h))
        if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
            cropped = img.crop(crop_box)
            return cropped.resize((w, h), Image.Resampling.BILINEAR)
    elif choice == "expand_box":
        margin = max(2, int(min(w, h) * 0.05))
        padded = ImageOps.expand(img, border=margin, fill=0)
        return padded.resize((w, h), Image.Resampling.BILINEAR)

    return Image.fromarray(arr)


def effect_masking(img: Image.Image, choice: str, mask: np.ndarray | None = None) -> tuple[Image.Image, np.ndarray]:
    """Generates or applies segmentation masks (returns masked image and binary mask)."""
    gray = np.array(img.convert("L"), dtype=np.float32) / 255.0
    h, w = gray.shape

    if mask is None:
        mean_v = float(np.mean(gray))
        fg_mask = gray > mean_v
    else:
        fg_mask = mask.astype(bool)

    if choice == "mask_background":
        active_mask = ~fg_mask
    elif choice == "mask_upper_third":
        active_mask = np.zeros_like(fg_mask)
        active_mask[: h // 3, :] = fg_mask[: h // 3, :]
    elif choice == "mask_lower_third":
        active_mask = np.zeros_like(fg_mask)
        active_mask[2 * h // 3 :, :] = fg_mask[2 * h // 3 :, :]
    elif choice == "invert_mask":
        active_mask = ~fg_mask
    else:  # mask_foreground or default
        active_mask = fg_mask

    # Apply mask onto RGBA image
    rgba = img.convert("RGBA")
    arr_rgba = np.array(rgba)
    alpha = (active_mask.astype(np.uint8) * 255)
    if choice == "feather_mask":
        alpha_img = Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(radius=2))
        alpha = np.array(alpha_img)

    arr_rgba[:, :, 3] = alpha
    return Image.fromarray(arr_rgba), active_mask.astype(np.float32)


def effect_image_fill(img: Image.Image, choice: str, fill_color: tuple = (128, 128, 128),
                      mask: np.ndarray | None = None) -> Image.Image:
    """Carries out regional color fill, background leveling, and contrast enhancement."""
    if choice == REST:
        return img
    rgb = img.convert("RGB")
    arr = np.array(rgb, dtype=np.float32)
    h, w, _ = arr.shape

    if mask is None:
        gray = np.array(img.convert("L"), dtype=np.float32) / 255.0
        mask = (gray > float(np.mean(gray))).astype(np.float32)

    bg_mask = (mask < 0.5)

    if choice == "fill_background":
        # Fill background with target fill_color
        arr[bg_mask] = np.array(fill_color, dtype=np.float32)
    elif choice == "fill_ambient_contrast":
        # Darken background and brighten foreground to boost contrast
        arr[bg_mask] = np.clip(arr[bg_mask] * 0.70, 0, 255)
        arr[~bg_mask] = np.clip(arr[~bg_mask] * 1.20, 0, 255)
    elif choice == "clear_border":
        # Clear 3-pixel border
        arr[:3, :, :] = np.array(fill_color, dtype=np.float32)
        arr[-3:, :, :] = np.array(fill_color, dtype=np.float32)
        arr[:, :3, :] = np.array(fill_color, dtype=np.float32)
        arr[:, -3:, :] = np.array(fill_color, dtype=np.float32)

    return Image.fromarray(arr.astype(np.uint8))


def effect_contour_trace(img: Image.Image, choice: str, strength: float = 1.0) -> Image.Image:
    """Carries out perimeter tracing and Laplacian boundary sharpening."""
    if choice == REST:
        return img

    if choice == "sharpen_laplacian":
        # Apply 3x3 Laplacian sharpening filter
        sharpened = img.filter(ImageFilter.SHARPEN)
        if strength > 1.0:
            sharpened = sharpened.filter(ImageFilter.SHARPEN)
        return sharpened
    elif choice == "trace_outer_edge":
        edges = img.convert("L").filter(ImageFilter.FIND_EDGES)
        arr_img = np.array(img.convert("RGB"), dtype=np.float32)
        arr_edges = np.array(edges, dtype=np.float32) / 255.0
        # Darken edge pixels to make boundary crisp
        for c in range(3):
            arr_img[:, :, c] = np.clip(arr_img[:, :, c] - (arr_edges * 80.0 * strength), 0, 255)
        return Image.fromarray(arr_img.astype(np.uint8))
    elif choice == "reinforce_silhouette":
        # Enhance edge contrast
        return ImageOps.autocontrast(img, cutoff=2)

    return img


def effect_spatial_centering(img: Image.Image, choice: str, offset: Sequence[float] | None = None) -> Image.Image:
    """Translates image pixels to cancel centering offset."""
    if choice == REST or offset is None:
        return img
    dx, dy = offset[0], offset[1]
    w, h = img.size
    px = -int(round(dx * w))
    py = -int(round(dy * h))
    if px == 0 and py == 0:
        return img

    arr = np.array(img)
    arr = np.roll(arr, py, axis=0)
    arr = np.roll(arr, px, axis=1)
    return Image.fromarray(arr)


def effect_pose_align(img: Image.Image, choice: str, params: dict | None = None) -> Image.Image:
    """Carries out orientation correction, symmetry alignment, and pose adjustments."""
    if choice == REST:
        return img

    if choice == "orient_upright":
        angle = (params or {}).get("angle", 0.0)
        if abs(angle) > 2.0:
            return img.rotate(-angle, resample=Image.Resampling.BILINEAR, expand=False)
        return img
    elif choice == "tilt_clockwise":
        step = (params or {}).get("tilt_step", 5.0)
        return img.rotate(-step, resample=Image.Resampling.BILINEAR, expand=False)
    elif choice == "tilt_counter_clockwise":
        step = (params or {}).get("tilt_step", 5.0)
        return img.rotate(step, resample=Image.Resampling.BILINEAR, expand=False)
    elif choice == "flip_horizontal":
        return ImageOps.mirror(img)
    elif choice == "align_profile":
        return img
    elif choice == "align_front":
        return img

    return img


def effect_sharpen(img: Image.Image, choice: str, params: dict | None = None) -> Image.Image:
    """Enhances or regulates edge definition and photographic acutance."""
    if choice == REST:
        return img

    if choice == "unsharp_mask_gentle":
        return img.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=3))
    elif choice == "unsharp_mask_strong":
        # Descreen periodic grid harmonics before unsharp mask to prevent amplifying checkerboard noise
        base = img.filter(ImageFilter.MedianFilter(size=3))
        return base.filter(ImageFilter.UnsharpMask(radius=2, percent=180, threshold=2))
    elif choice == "high_frequency_boost":
        # Descreen periodic grid harmonics before high-frequency boosting
        base = img.filter(ImageFilter.MedianFilter(size=3))
        sharpened = base.filter(ImageFilter.SHARPEN)
        return ImageOps.autocontrast(sharpened, cutoff=1)
    elif choice == "edge_crisp":
        return img.filter(ImageFilter.EDGE_ENHANCE_MORE)
    elif choice == "smooth_denoise":
        return img.filter(ImageFilter.SMOOTH)
    elif choice == "descreen_smooth":
        return img.filter(ImageFilter.MedianFilter(size=3))

    return img


def effect_depth_estimate(img: Image.Image, choice: str, params: dict | None = None) -> Image.Image:
    """Executes depth-plane filtering, depth-of-field defocus, and layer contrast adjustments."""
    if choice == REST:
        return img

    w, h = img.size
    rgb = img.convert("RGB")
    gray = np.array(img.convert("L"), dtype=np.float32) / 255.0

    mean_v = float(np.mean(gray))
    fg_mask = (gray > mean_v).astype(np.float32)

    if choice == "focus_foreground":
        fg_sharp = img.filter(ImageFilter.SHARPEN)
        bg_blur = img.filter(ImageFilter.GaussianBlur(radius=2))
        arr_sharp = np.array(fg_sharp, dtype=np.float32)
        arr_blur = np.array(bg_blur, dtype=np.float32)
        mask_3d = fg_mask[:, :, None]
        blended = mask_3d * arr_sharp + (1.0 - mask_3d) * arr_blur
        return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8))

    elif choice == "apply_depth_blur":
        bg_blur = img.filter(ImageFilter.GaussianBlur(radius=3))
        arr_img = np.array(rgb, dtype=np.float32)
        arr_blur = np.array(bg_blur, dtype=np.float32)
        mask_3d = fg_mask[:, :, None]
        blended = mask_3d * arr_img + (1.0 - mask_3d) * arr_blur
        return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8))

    elif choice == "boost_depth_contrast":
        arr_img = np.array(rgb, dtype=np.float32)
        mask_3d = fg_mask[:, :, None]
        arr_img = mask_3d * np.clip(arr_img * 1.15, 0, 255) + (1.0 - mask_3d) * np.clip(arr_img * 0.85, 0, 255)
        return Image.fromarray(arr_img.astype(np.uint8))

    elif choice == "depth_parallax_shift":
        shift = max(1, int(w * 0.02))
        arr_fg = np.roll(np.array(rgb), shift, axis=1)
        mask_3d = fg_mask[:, :, None]
        blended = mask_3d * arr_fg + (1.0 - mask_3d) * np.array(rgb)
        return Image.fromarray(blended.astype(np.uint8))

    elif choice == "isolate_depth_layer":
        arr_img = np.array(rgb, dtype=np.float32)
        mask_3d = fg_mask[:, :, None]
        blended = mask_3d * arr_img + (1.0 - mask_3d) * (arr_img * 0.40)
        return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8))

    return img


# ============================================================================
# Action Population
# ============================================================================

class ActionPopulation:
    """Population of action models bridging to native Behemoth Eye ActionBook."""

    def __init__(self, book: ActionBook | None = None) -> None:
        self.book = book or ActionBook()
        self.register_visual_actions()

    def register_visual_actions(self, eye=None) -> list[ActionPair]:
        """Register all 8 visual action networks with their choices and executable effects."""
        registered = []
        effects_map = {
            "action:bounding_box": effect_bounding_box,
            "action:masking": effect_masking,
            "action:image_fill": effect_image_fill,
            "action:contour_trace": effect_contour_trace,
            "action:centering": effect_spatial_centering,
            "action:pose_align": effect_pose_align,
            "action:sharpen": effect_sharpen,
            "action:depth_estimate": effect_depth_estimate,
        }

        for name, choices in VISUAL_ACTIONS.items():
            effect_fn = effects_map.get(name)
            action, made = self.book.need(name, choices, effect=effect_fn)
            registered.append(action)
            if eye is not None and hasattr(eye, "action_activation"):
                eye.action_activation.join(action.name)
                if hasattr(eye, "actions") and name not in eye.actions.pairs:
                    eye.actions.pairs[name] = action

        return registered

    def determine_action_targets(self, visual_ops: dict[str, Any]) -> dict[str, str]:
        """Translates computed visual operations into optimal ground-truth action targets."""
        targets = {}

        # 1. Bounding box & framing
        c_data = visual_ops.get("centering", {})
        offset = c_data.get("offset", [0.0, 0.0])
        dx, dy = offset[0], offset[1]

        if dx > 0.06:
            targets["action:bounding_box"] = "shift_left"
        elif dx < -0.06:
            targets["action:bounding_box"] = "shift_right"
        elif dy > 0.06:
            targets["action:bounding_box"] = "shift_up"
        elif dy < -0.06:
            targets["action:bounding_box"] = "shift_down"
        elif c_data.get("coverage", 1.0) < 0.25:
            targets["action:bounding_box"] = "tight_crop"
        else:
            targets["action:bounding_box"] = "frame_center"

        # 2. Masking
        seg = visual_ops.get("segmentation", {})
        cov = seg.get("coverage", 0.5)
        parts = visual_ops.get("parts_spatial", {})
        if parts.get("vertical_balance", 0.33) > 0.45:
            targets["action:masking"] = "mask_upper_third"
        elif cov > 0.60:
            targets["action:masking"] = "mask_foreground"
        else:
            targets["action:masking"] = "feather_mask"

        # 3. Image fill
        contrast = seg.get("fg_bg_contrast", 0.5)
        if contrast < 0.15:
            targets["action:image_fill"] = "fill_ambient_contrast"
        else:
            targets["action:image_fill"] = "fill_background"

        # 4. Contour trace
        contours = visual_ops.get("contours", {})
        c_score = contours.get("score", 0.5)
        if c_score < 0.25:
            targets["action:contour_trace"] = "sharpen_laplacian"
        elif c_score < 0.60:
            targets["action:contour_trace"] = "trace_outer_edge"
        else:
            targets["action:contour_trace"] = "reinforce_silhouette"

        # 5. Centering
        if abs(dx) > 0.04 or abs(dy) > 0.04:
            targets["action:centering"] = "center_align"
        else:
            targets["action:centering"] = "rebalance_mass"

        # 6. Pose alignment & matching
        pose_data = visual_ops.get("pose", {})
        angle = float(pose_data.get("orientation_degrees", 0.0))
        symmetry = float(pose_data.get("symmetry", 0.5))
        pose_type = str(pose_data.get("pose_type", ""))

        if abs(angle) > 12.0:
            if angle > 0:
                targets["action:pose_align"] = "tilt_counter_clockwise"
            else:
                targets["action:pose_align"] = "tilt_clockwise"
        elif symmetry < 0.35 or "profile" in pose_type:
            targets["action:pose_align"] = "align_profile"
        elif "front" in pose_type or symmetry > 0.65:
            targets["action:pose_align"] = "align_front"
        else:
            targets["action:pose_align"] = "orient_upright"

        # 7. Image sharpening
        sharp_data = visual_ops.get("sharpening", {})
        acutance = float(sharp_data.get("acutance", 0.5))
        classification = str(sharp_data.get("classification", ""))

        if classification == "blurry image" or acutance < 0.30:
            targets["action:sharpen"] = "unsharp_mask_strong"
        elif classification == "soft focus" or acutance < 0.60:
            targets["action:sharpen"] = "unsharp_mask_gentle"
        elif acutance >= 0.85:
            targets["action:sharpen"] = "smooth_denoise"
        elif acutance >= 0.70:
            targets["action:sharpen"] = "edge_crisp"
        else:
            targets["action:sharpen"] = "high_frequency_boost"

        # 8. Depth estimation
        depth_data = visual_ops.get("depth", {})
        depth_range = float(depth_data.get("depth_range", 0.0))
        depth_layer = str(depth_data.get("depth_layer", "flat depth"))

        if depth_layer == "flat depth" or depth_range < 0.15:
            targets["action:depth_estimate"] = "boost_depth_contrast"
        elif depth_layer == "deep focus":
            targets["action:depth_estimate"] = "apply_depth_blur"
        elif depth_range > 0.35:
            targets["action:depth_estimate"] = "focus_foreground"
        else:
            targets["action:depth_estimate"] = "isolate_depth_layer"

        return targets

    def execute_visual_actions(
        self,
        img: Image.Image,
        action_steps: Sequence[dict[str, Any]],
        visual_ops: dict[str, Any] | None = None,
    ) -> Image.Image:
        """Applies a sequence of chosen visual actions to an image."""
        result = img.copy()
        current_mask = None

        for step in action_steps:
            name = str(step.get("action", ""))
            choice = str(step.get("choice", REST))
            if choice == REST:
                continue

            if name == "action:bounding_box":
                bbox = (visual_ops or {}).get("centering", {}).get("bbox")
                result = effect_bounding_box(result, choice, {"bbox": bbox})
            elif name == "action:masking":
                result, current_mask = effect_masking(result, choice, mask=current_mask)
            elif name == "action:image_fill":
                result = effect_image_fill(result, choice, mask=current_mask)
            elif name == "action:contour_trace":
                strength = float(step.get("strength", 1.0))
                result = effect_contour_trace(result, choice, strength=max(0.5, strength))
            elif name == "action:centering":
                offset = (visual_ops or {}).get("centering", {}).get("offset", [0.0, 0.0])
                result = effect_spatial_centering(result, choice, offset=offset)
            elif name == "action:pose_align":
                angle = (visual_ops or {}).get("pose", {}).get("orientation_degrees", 0.0)
                result = effect_pose_align(result, choice, {"angle": angle})
            elif name == "action:sharpen":
                result = effect_sharpen(result, choice)
            elif name == "action:depth_estimate":
                result = effect_depth_estimate(result, choice)

        return result

    def train_visual_actions(
        self,
        eye,
        visual_ops: dict[str, Any],
        master_tensor: torch.Tensor | None = None,
    ) -> dict[str, Any]:
        """Teaches each visual action network its optimal operation for the given image state."""
        from behemoth_eye.eye.actions import ACTION_INPUT

        targets = self.determine_action_targets(visual_ops)
        receipts = {}

        if master_tensor is None:
            master_tensor = torch.zeros(1, ACTION_INPUT)
        elif master_tensor.shape[-1] != ACTION_INPUT:
            if master_tensor.shape[-1] < ACTION_INPUT:
                padded = torch.zeros(master_tensor.shape[0], ACTION_INPUT, device=master_tensor.device)
                padded[:, : master_tensor.shape[-1]] = master_tensor
                master_tensor = padded
            else:
                master_tensor = master_tensor[:, :ACTION_INPUT]

        for action_name, target_choice in targets.items():
            if action_name in self.book.pairs:
                action_pair = self.book.pairs[action_name]
                try:
                    if hasattr(eye, "teach_action_on") and hasattr(eye, "actions") and action_name in eye.actions.pairs:
                        receipt = eye.teach_action_on(action_name, master_tensor.squeeze(0), target_choice)
                    else:
                        receipt = action_pair.learn(master_tensor.float().reshape(1, -1), [target_choice])
                    receipts[action_name] = {"choice": target_choice, "receipt": receipt}
                except Exception as exc:
                    receipts[action_name] = {"choice": target_choice, "error": str(exc)}

        return receipts
