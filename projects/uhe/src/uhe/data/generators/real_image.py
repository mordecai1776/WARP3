# Path: APEX/UHE/src/uhe/data/generators/real_image.py
#
# Used by: data/dataset.py
# Uses:    data/generators/base.py, data/modalities.py,
#          data/generators/image.py
#
# Description:
#   Three generators backed by real image data:
#     - RealImageGenerator:      raw real images at their native resolution.
#     - RealFeatureMapGenerator: Sobel edge maps extracted from real images.
#     - CustomFolderGenerator:   user-supplied folder of images.
#
#   All generators apply format-aware pixel processing (via image.py helpers)
#   so that format_id, channels, and bit_depth in metadata are consistent with
#   the actual pixel content -- the encoder can learn that correlation.
#
#   Dataset priority (tried in order, first that succeeds wins):
#     1. STL-10 unlabeled  -- 100K images at 96x96 RGB  (auto-downloaded, ~2.6 GB)
#     2. CIFAR-100         -- 50K images at 32x32 RGB   (auto-downloaded, ~163 MB)
#     3. CIFAR-10          -- 50K images at 32x32 RGB   (auto-downloaded, ~163 MB)
#
# User intention:
#   REAL IMAGES: real photos have structure the synthetic noise generator
#     cannot capture -- textures, gradients, correlations between adjacent
#     pixels. Training on real images forces the encoder to learn
#     representations that generalise to natural statistics, not just uniform
#     random fields.
#
#   REAL FEATURE MAPS: Sobel edge detection on real images produces far richer
#     feature maps than hand-crafted line generators. The edges are geometrically
#     consistent, have varying thickness, and come from natural boundaries.
#     This trains the attention to handle real-world sparsity patterns.
#
#   FORMAT-AWARE PROCESSING: same _apply_format_characteristics and
#     _pick_format_and_channels used by synthetic generators are applied to
#     real image pixels so the decoder sees consistent format/pixel correlations
#     across both real and synthetic training data.

from __future__ import annotations

import random
from io import BytesIO
from pathlib import Path
from typing import Any

import torch
from torch import Tensor

from uhe.data.generators.base import SampleGenerator
from uhe.data.modalities import BinaryFrame, build_binary_frame
from uhe.data.generators.image import (
    _format_aware_metadata,
    _pick_format_and_channels,
    _apply_format_characteristics,
    _make_alpha_channel,
    FORMAT_IDS,
    FORMAT_NAMES,
    _RGBA_FORMATS,
    _encode_pixels_to_binary,
)

# ── Shared dataset cache ─────────────────────────────────────────────────────
# Loaded once per process, shared between RealImageGenerator and
# RealFeatureMapGenerator. Intention: avoid re-loading a multi-GB dataset
# for every generator instance.
_IMAGE_CACHE: list[Tensor] | None = None   # list of (C, H, W) tensors in [0,1]
_CACHE_SOURCE: str = "none"
_HIGHRES_CACHE: dict[str, list[Path]] = {}


# Maximum images held in RAM at once.
# Intention: SMOOTH -- the cache grows up to this cap, not to the full dataset
# size. Loading all 100K STL-10 images as float32 tensors takes ~11 GB of RAM
# and causes the training process to hang or OOM. 10K images gives enough
# variety for the encoder to learn natural image statistics while staying well
# under 1 GB of RAM for any dataset.
_MAX_CACHE_IMAGES: int = 12_000
_HIGHRES_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}


def _resolution_bucket(width: int, height: int) -> int:
    """Return a coarse bucket id for the native image size."""
    longest = max(width, height)
    if longest <= 32:
        return 0
    if longest <= 64:
        return 1
    if longest <= 96:
        return 2
    if longest <= 256:
        return 3
    if longest <= 512:
        return 4
    if longest <= 1024:
        return 5
    if longest <= 2048:
        return 6
    if longest <= 4096:
        return 7
    return 8


def _with_source_metadata(
    metadata: dict[str, object],
    source_width: int,
    source_height: int,
    row_start: int = 0,
    row_count: int | None = None,
) -> dict[str, object]:
    """Annotate image metadata with native source-resolution fields."""
    metadata.update({
        "source_width": float(source_width),
        "source_height": float(source_height),
        "row_start": float(row_start),
        "row_count": float(row_count if row_count is not None else source_height),
        "resolution_bucket": float(_resolution_bucket(source_width, source_height)),
    })
    return metadata


def _bytes_to_binary(data: bytes) -> Tensor:
    if not data:
        return torch.empty(0, dtype=torch.float32)
    return torch.frombuffer(bytearray(data), dtype=torch.uint8).to(torch.float32) / 255.0


def _raw_file_binary(path: Path, max_content_size: int | None = None) -> Tensor:
    """Read an image's raw file bytes as the full binary input signal."""
    return _bytes_to_binary(path.read_bytes())


def _curriculum_max_dim(
    width: int,
    height: int,
    *,
    progress: float,
    start_image_size: int,
) -> int:
    longest = max(1, int(max(width, height)))
    start = max(1, min(longest, int(start_image_size)))
    progress = max(0.0, min(1.0, float(progress)))
    eased = progress * progress
    return max(1, min(longest, int(round(start + (longest - start) * eased))))


def _resize_pil_for_curriculum(pil: Any, *, progress: float, start_image_size: int) -> Any:
    """Return a downscaled PIL image for the current curriculum progress."""
    w, h = pil.size
    max_dim = _curriculum_max_dim(w, h, progress=progress, start_image_size=start_image_size)
    if max_dim >= max(w, h):
        return pil
    scale = max_dim / float(max(w, h))
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return pil.resize((new_w, new_h))


def _pil_png_binary(pil: Any) -> Tensor:
    return _pil_image_binary(pil, "PNG")


def _pil_image_binary(pil: Any, fmt: str) -> Tensor:
    buffer = BytesIO()
    pil.save(buffer, format=fmt)
    return _bytes_to_binary(buffer.getvalue())


def _curriculum_encoded_image(pil: Any, *, progress: float, compressed_start: float) -> tuple[Tensor, int, str]:
    """Encode curriculum PIL image as uncompressed early, compressed later."""
    if progress < compressed_start:
        return _pil_image_binary(pil, "BMP"), FORMAT_IDS["bmp"], "bmp"
    return _pil_image_binary(pil, "PNG"), FORMAT_IDS["png"], "png"


def _apex_data_roots(data_root: str | Path) -> list[Path]:
    """Candidate local data roots, including the workspace-level data folder."""
    roots: list[Path] = []
    for p in (
        Path(data_root),
        Path(__file__).resolve().parents[4] / "data" / "uhe",
        Path(__file__).resolve().parents[5] / "data",
    ):
        try:
            rp = p.resolve()
        except OSError:
            continue
        if rp not in roots:
            roots.append(rp)
    return roots


def _load_tiny_imagenet(root: Path, cap: int) -> list[Tensor]:
    """Load native 64x64 TinyImageNet images from an existing local checkout."""
    try:
        from PIL import Image as PILImage
        import torchvision.transforms.functional as TF
    except Exception:
        return []

    base = root / "tiny-imagenet-200"
    if not base.exists():
        return []

    paths = []
    for rel in ("train", "val", "test"):
        sub = base / rel
        if sub.exists():
            paths.extend(
                p for p in sub.rglob("*")
                if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
            )
    images: list[Tensor] = []
    for p in sorted(paths)[:cap]:
        try:
            images.append(TF.to_tensor(PILImage.open(p).convert("RGB")))
        except Exception:
            continue
    return images


def _load_image_dataset(data_root: str | Path) -> tuple[list[Tensor], str]:
    """Load a real image dataset, returning (images, source_name).

    Priority order (first that succeeds wins):
      1. STL-10 unlabeled -- 96×96 RGB, 100 K images, ~2.6 GB download.
                             Auto-downloaded. Best resolution + most diversity.
      2. CIFAR-100        -- 32×32 RGB, 50 K images, ~163 MB. Fast fallback.
      3. CIFAR-10         -- 32×32 RGB, 50 K images, ~163 MB. Last resort.

    All sources are capped at _MAX_CACHE_IMAGES to keep peak RAM bounded.
    Intention: STL-10 provides the richest training signal -- 96×96 natural
    photos with highly diverse content (animals, vehicles, objects, scenes).
    Downloading once costs ~2.6 GB; every subsequent run loads from disk in
    seconds. CIFAR-100/10 remain as automatic fallbacks if the download fails.
    """
    import torchvision.transforms as T
    from torchvision import datasets

    root = Path(data_root)
    root.mkdir(parents=True, exist_ok=True)
    # Resize everything to a common 96×96 target so cached tensors are uniform.
    # Intention: mixing 32×32 CIFAR with 96×96 STL-10 in the same cache would
    # give the real-image generator inconsistent spatial resolution. Upscaling
    # CIFAR to 96 is slightly lossy but keeps the cache homogeneous.
    target = 96
    to_tensor = T.Compose([T.Resize((target, target)), T.ToTensor()])
    cap = _MAX_CACHE_IMAGES

    def _load_n(ds, n: int) -> list[Tensor]:
        """Load up to n samples from a torchvision dataset as (C, H, W) tensors."""
        return [ds[i][0] for i in range(min(len(ds), n))]

    # ── STL-10 unlabeled (96×96, auto-download) ──────────────────────────
    # Intention: best resolution and most diversity of any torchvision dataset
    # that auto-downloads cleanly. Download is ~2.6 GB; only happens once.
    try:
        print("[uhe] Trying STL-10 unlabeled (96×96, ~2.6 GB on first download)...",
              flush=True)
        ds = datasets.STL10(
            root=str(root), split="unlabeled", download=True, transform=to_tensor
        )
        images = _load_n(ds, cap)
        if images:
            print(f"[uhe] STL-10 ready: {len(images)} images", flush=True)
            return images, f"stl10-unlabeled({len(images)})"
    except Exception as e:
        print(f"[uhe] STL-10 unavailable ({e}), trying CIFAR-100...", flush=True)

    # ── CIFAR-100 (32×32 → resized to 96×96, ~163 MB download) ──────────
    try:
        imgs_c100: list[Tensor] = []
        for train_split in [True, False]:
            if len(imgs_c100) >= cap:
                break
            ds = datasets.CIFAR100(
                root=str(root), train=train_split, download=True, transform=to_tensor
            )
            imgs_c100.extend(_load_n(ds, cap - len(imgs_c100)))
        if imgs_c100:
            return imgs_c100[:cap], f"cifar100({len(imgs_c100[:cap])})"
    except Exception as e:
        print(f"[uhe] CIFAR-100 unavailable ({e}), trying CIFAR-10...", flush=True)

    # ── CIFAR-10 last resort ─────────────────────────────────────────────
    imgs_c10: list[Tensor] = []
    for train_split in [True, False]:
        if len(imgs_c10) >= cap:
            break
        ds = datasets.CIFAR10(
            root=str(root), train=train_split, download=True, transform=to_tensor
        )
        imgs_c10.extend(_load_n(ds, cap - len(imgs_c10)))
    return imgs_c10[:cap], f"cifar10({len(imgs_c10[:cap])})"


def _load_native_image_dataset(data_root: str | Path) -> tuple[list[Tensor], str]:
    """Load real images as native-resolution binary pixel sequences."""
    from torchvision import datasets
    import torchvision.transforms as T

    root = Path(data_root)
    root.mkdir(parents=True, exist_ok=True)
    to_tensor = T.ToTensor()
    cap = _MAX_CACHE_IMAGES
    images: list[Tensor] = []
    sources: list[str] = []

    def _load_n(ds, n: int) -> list[Tensor]:
        return [ds[i][0] for i in range(min(len(ds), n))]

    per_source_cap = max(1, cap // 3)

    for local_root in _apex_data_roots(data_root):
        tiny = _load_tiny_imagenet(local_root, min(per_source_cap, max(0, cap - len(images))))
        if tiny:
            images.extend(tiny)
            sources.append(f"tiny-imagenet({len(tiny)})")
            break

    try:
        print("[uhe] Trying STL-10 unlabeled (native 96x96, ~2.6 GB on first download)...",
              flush=True)
        ds = datasets.STL10(
            root=str(root), split="unlabeled", download=True, transform=to_tensor
        )
        stl = _load_n(ds, min(per_source_cap, max(0, cap - len(images))))
        if stl:
            images.extend(stl)
            sources.append(f"stl10-unlabeled({len(stl)})")
    except Exception as e:
        print(f"[uhe] STL-10 unavailable ({e}), trying CIFAR-100...", flush=True)

    try:
        imgs_c100: list[Tensor] = []
        for train_split in [True, False]:
            remaining = max(0, cap - len(images) - len(imgs_c100))
            if remaining <= 0:
                break
            ds = datasets.CIFAR100(
                root=str(root), train=train_split, download=True, transform=to_tensor
            )
            imgs_c100.extend(_load_n(ds, remaining))
        if imgs_c100:
            images.extend(imgs_c100)
            sources.append(f"cifar100({len(imgs_c100)})")
    except Exception as e:
        print(f"[uhe] CIFAR-100 unavailable ({e}), trying CIFAR-10...", flush=True)

    if len(images) < cap:
        imgs_c10: list[Tensor] = []
        for train_split in [True, False]:
            remaining = max(0, cap - len(images) - len(imgs_c10))
            if remaining <= 0:
                break
            ds = datasets.CIFAR10(
                root=str(root), train=train_split, download=True, transform=to_tensor
            )
            imgs_c10.extend(_load_n(ds, remaining))
        if imgs_c10:
            images.extend(imgs_c10)
            sources.append(f"cifar10({len(imgs_c10)})")

    if not images:
        raise RuntimeError("No real image datasets were available.")
    return images[:cap], "+".join(sources)


def get_image_cache(data_root: str | Path) -> tuple[list[Tensor], str]:
    """Return the global image cache, loading it on first call."""
    global _IMAGE_CACHE, _CACHE_SOURCE
    if _IMAGE_CACHE is None:
        print(
            f"[uhe] Loading image dataset from {data_root} "
            "(first run downloads STL-10 ~2.6 GB -- will take a few minutes once)...",
            flush=True,
        )
        _IMAGE_CACHE, _CACHE_SOURCE = _load_native_image_dataset(data_root)
        print(
            f"[uhe] Image dataset ready: {len(_IMAGE_CACHE)} images ({_CACHE_SOURCE})",
            flush=True,
        )
    return _IMAGE_CACHE, _CACHE_SOURCE


# ── Sobel edge detection ─────────────────────────────────────────────────────

def _sobel_edges(img: Tensor) -> Tensor:
    """Apply Sobel edge detection to a (C, H, W) image tensor.

    Returns an edge-strength map of shape (1, H, W) normalised to [0, 1].
    Edges are bright; flat regions are dark.

    Intention: produces sparse, structured activation maps from real images.
    The sparsity pattern is natural (follows object boundaries and textures)
    rather than synthetic -- this gives the attention richer training signal
    for learning to identify structurally important positions.
    """
    grey = img.mean(dim=0, keepdim=True)  # (1, H, W)

    kx = torch.tensor(
        [[[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]], dtype=torch.float32
    )
    ky = torch.tensor(
        [[[-1, -2, -1], [0, 0, 0], [1, 2, 1]]], dtype=torch.float32
    )

    grey_4d = grey.unsqueeze(0)  # (1, 1, H, W)
    gx = torch.nn.functional.conv2d(grey_4d, kx.unsqueeze(0), padding=1)
    gy = torch.nn.functional.conv2d(grey_4d, ky.unsqueeze(0), padding=1)
    magnitude = (gx**2 + gy**2).sqrt().squeeze(0)  # (1, H, W)

    mag_max = magnitude.max().clamp(min=1e-8)
    return (magnitude / mag_max).clamp(0.0, 1.0)


# ── Format-aware channel promotion ──────────────────────────────────────────

def _promote_channels(img: Tensor, target_channels: int, format_id: int,
                      rng: random.Random, torch_rng: torch.Generator | None) -> Tensor:
    """Resize channel dimension of a real image tensor to target_channels.

    Handles:
      1 -> 3: replicate greyscale across RGB channels
      3 -> 1: average to greyscale
      3 -> 4: add generated alpha channel
      1 -> 4: replicate to RGB then add alpha
      (same-dim: no-op)

    Intention: real images in the cache are always RGB (3 channels). When
    _pick_format_and_channels selects greyscale or RGBA, we must
    convert the cached tensor to match -- so metadata channels matches content.
    """
    c, h, w = img.shape

    # Step 1: normalise cached image to target spatial channels (1 or 3).
    rgb_channels = min(target_channels, 3)
    if c == rgb_channels:
        rgb = img
    elif c == 1 and rgb_channels == 3:
        rgb = img.expand(3, h, w)
    elif c == 3 and rgb_channels == 1:
        rgb = img.mean(dim=0, keepdim=True)
    elif c == 3 and rgb_channels == 3:
        rgb = img
    else:
        rgb = img[:rgb_channels]  # fallback trim

    # Step 2: if RGBA, append a generated alpha channel.
    if target_channels == 4:
        alpha = _make_alpha_channel(h, w, rng, torch_rng)
        return torch.cat([rgb, alpha], dim=0)  # (4, H, W)

    return rgb  # (1 or 3, H, W)


class RealImageGenerator(SampleGenerator):
    """Generate training samples from real images with format-aware processing.

    Loads images from the best available dataset (STL-10 > CIFAR-100 > CIFAR-10)
    and serves them as BinaryFrames at their native resolution.

    Each sample gets a format_id chosen uniformly over all 8 formats, with
    compatible channel count. Format-specific pixel processing (JPEG artifacts,
    GIF palette quantisation, RAW response curve, etc.) is applied to the real
    image pixels so the decoder sees correlated format+pixel data.

    Args:
        data_root: Path to the shared APEX data directory.
        seed:      RNG seed for reproducible sampling.
    """

    def __init__(
        self,
        data_root: str | Path = "../data",
        seed: int | None = None,
        curriculum_progress: float = 1.0,
        curriculum_start_image_size: int = 32,
        curriculum_compressed_format_start: float = 0.70,
    ) -> None:
        self._data_root = data_root
        self._curriculum_progress = curriculum_progress
        self._curriculum_start_image_size = curriculum_start_image_size
        self._curriculum_compressed_format_start = curriculum_compressed_format_start
        self._rng = random.Random(seed)
        self._th_rng = torch.Generator()
        self._th_rng.manual_seed(seed if seed is not None else 0)
        self._images: list[Tensor] | None = None

    @property
    def modality(self) -> str:
        return "image"

    def _ensure_loaded(self) -> list[Tensor]:
        if self._images is None:
            self._images, _ = get_image_cache(self._data_root)
        return self._images

    def generate(self, rng: torch.Generator | None = None) -> BinaryFrame:
        torch_rng = rng if rng is not None else self._th_rng
        images = self._ensure_loaded()
        img = images[self._rng.randint(0, len(images) - 1)]  # (C, H, W) in [0,1]
        _, h, w = img.shape
        max_dim = _curriculum_max_dim(
            w,
            h,
            progress=self._curriculum_progress,
            start_image_size=self._curriculum_start_image_size,
        )
        if max_dim < max(w, h):
            scale = max_dim / float(max(w, h))
            new_h = max(1, int(round(h * scale)))
            new_w = max(1, int(round(w * scale)))
            img = torch.nn.functional.interpolate(
                img.unsqueeze(0),
                size=(new_h, new_w),
                mode="bilinear",
                align_corners=False,
            ).squeeze(0).clamp(0.0, 1.0)
        _, h, w = img.shape

        # Start the curriculum with uncompressed BMP bytes, then widen formats.
        if self._curriculum_progress < self._curriculum_compressed_format_start:
            format_id, channels = FORMAT_IDS["bmp"], 3
        else:
            format_id, channels = _pick_format_and_channels(self._rng)

        # Promote/demote channels from cached image to target.
        img_ch = _promote_channels(img, channels, format_id, self._rng, torch_rng)

        # Apply format-specific pixel processing to the real image pixels.
        # Intention: real photos post-processed with JPEG artifacts, GIF palette
        # quantisation, RAW linearisation etc. teach the decoder that format_id
        # predicts pixel statistics even when the content is a real photograph.
        img_proc = _apply_format_characteristics(img_ch, format_id, self._rng, torch_rng)

        # Real images already arrive as decoded pixels in the cache; re-encode
        # them to real image-file bytes so the encoder input is uniformly binary.
        content, format_id = _encode_pixels_to_binary(img_proc, format_id)
        metadata = _with_source_metadata(
            _format_aware_metadata(w, h, channels, format_id, self._rng),
            source_width=w,
            source_height=h,
        )
        metadata["raw_file_size"] = float(content.numel())
        return build_binary_frame(
            modality_name="image",
            metadata_raw=metadata,
            content=content,
            content_shape=(content.numel(),),
        )


class RealFeatureMapGenerator(SampleGenerator):
    """Generate feature-map samples via Sobel edge detection on real images.

    Applies Sobel edge detection to real images, producing sparse activation
    maps where edges are bright and flat regions are near-zero. Format-aware
    processing is applied to the edge map pixels so format_id remains
    meaningful even for single-channel edge data.

    The edge map is single-channel (greyscale) -- formats that require RGB
    are excluded in favour of formats compatible with 1-channel output.

    Args:
        data_root: Path to the shared APEX data directory.
        seed:      RNG seed for reproducible sampling.
    """

    def __init__(
        self,
        data_root: str | Path = "../data",
        seed: int | None = None,
        curriculum_progress: float = 1.0,
        curriculum_start_image_size: int = 32,
        curriculum_compressed_format_start: float = 0.70,
    ) -> None:
        self._data_root = data_root
        self._curriculum_progress = curriculum_progress
        self._curriculum_start_image_size = curriculum_start_image_size
        self._curriculum_compressed_format_start = curriculum_compressed_format_start
        self._rng = random.Random(seed)
        self._th_rng = torch.Generator()
        self._th_rng.manual_seed(seed if seed is not None else 0)
        self._images: list[Tensor] | None = None

    @property
    def modality(self) -> str:
        return "image"

    def _ensure_loaded(self) -> list[Tensor]:
        if self._images is None:
            self._images, _ = get_image_cache(self._data_root)
        return self._images

    def generate(self, rng: torch.Generator | None = None) -> BinaryFrame:
        torch_rng = rng if rng is not None else self._th_rng
        images = self._ensure_loaded()
        img = images[self._rng.randint(0, len(images) - 1)]  # (C, H, W)
        _, h, w = img.shape
        max_dim = _curriculum_max_dim(
            w,
            h,
            progress=self._curriculum_progress,
            start_image_size=self._curriculum_start_image_size,
        )
        if max_dim < max(w, h):
            scale = max_dim / float(max(w, h))
            new_h = max(1, int(round(h * scale)))
            new_w = max(1, int(round(w * scale)))
            img = torch.nn.functional.interpolate(
                img.unsqueeze(0),
                size=(new_h, new_w),
                mode="bilinear",
                align_corners=False,
            ).squeeze(0).clamp(0.0, 1.0)
        _, h, w = img.shape

        # Produce greyscale edge map (1, H, W).
        edge_map = _sobel_edges(img)

        # Add slight noise to prevent trivially zero outputs.
        noise = torch.rand(1, h, w, generator=torch_rng) * 0.05
        edge_map = (edge_map + noise).clamp(0.0, 1.0)

        # Pick a format with greyscale support.
        # Intention: edge maps are single-channel; RGBA is not generated here
        # (an alpha channel on a sparse edge map would be unusual). We pick any
        # format uniformly; format characteristics are applied to the edge pixels.
        if self._curriculum_progress < self._curriculum_compressed_format_start:
            format_id = FORMAT_IDS["bmp"]
        else:
            format_id, _ = _pick_format_and_channels(self._rng)
        channels = 1

        img_proc = _apply_format_characteristics(edge_map, format_id, self._rng, torch_rng)

        # Serialise the feature map to real image-file bytes so it enters the
        # encoder as a binary byte stream, exactly like an on-disk image — the
        # encoder input is uniformly binary, never raw pixel floats.
        # (User intention: the only thing going into the encoder is a binary.)
        content, format_id = _encode_pixels_to_binary(img_proc, format_id)

        # Metadata: single-channel edge map; preserve source dimensions and the
        # true encoded byte size, matching the file-based image generators.
        metadata = _with_source_metadata(
            _format_aware_metadata(w, h, channels, format_id, self._rng),
            source_width=w,
            source_height=h,
        )
        metadata["raw_file_size"] = float(content.numel())
        return build_binary_frame(
            modality_name="image",
            metadata_raw=metadata,
            content=content,
            content_shape=(content.numel(),),
        )


def _highres_roots(data_root: str | Path) -> list[Path]:
    roots = []
    for base in _apex_data_roots(data_root):
        for rel in (
            "highres",
            "highres/div2k",
            "highres/flickr2k",
            "highres/uhd_iqa",
            "highres/liu4k",
            "highres/unsplash",
        ):
            candidate = base / rel
            if candidate.exists():
                roots.append(candidate)
    seen: set[Path] = set()
    unique: list[Path] = []
    for root in roots:
        resolved = root.resolve()
        if resolved not in seen:
            unique.append(resolved)
            seen.add(resolved)
    return unique


def get_highres_image_paths(data_root: str | Path) -> list[Path]:
    """Return native high-resolution image paths from known dataset roots."""
    key = str(Path(data_root).resolve())
    if key in _HIGHRES_CACHE:
        return _HIGHRES_CACHE[key]

    paths: list[Path] = []
    for root in _highres_roots(data_root):
        paths.extend(
            p for p in root.rglob("*")
            if p.is_file() and p.suffix.lower() in _HIGHRES_EXTENSIONS
        )
    paths = sorted(set(paths))
    _HIGHRES_CACHE[key] = paths
    if paths:
        print(f"[uhe] High-resolution image paths ready: {len(paths)}", flush=True)
    else:
        print("[uhe] No high-resolution dataset images found yet.", flush=True)
    return paths


class HighResolutionGlobalImageGenerator(SampleGenerator):
    """Generate high-resolution image binaries from the whole native frame.

    Large images are never cropped into local tiles or decoded into resized
    pixels. The generator emits raw file bytes; the dataset turns oversized
    binaries into smooth interleaved passes that span the whole file.
    Metadata keeps the native source size and file size so the model learns
    which full resolution the signal came from.
    """

    def __init__(
        self,
        data_root: str | Path = "../data",
        seed: int | None = None,
        max_content_size: int = 36864,
        curriculum_progress: float = 1.0,
        curriculum_start_image_size: int = 32,
        curriculum_compressed_format_start: float = 0.70,
    ) -> None:
        self._data_root = data_root
        self._max_content_size = max_content_size
        self._curriculum_progress = curriculum_progress
        self._curriculum_start_image_size = curriculum_start_image_size
        self._curriculum_compressed_format_start = curriculum_compressed_format_start
        self._rng = random.Random(seed)
        self._th_rng = torch.Generator()
        self._th_rng.manual_seed(seed if seed is not None else 0)
        self._paths: list[Path] | None = None

    @property
    def modality(self) -> str:
        return "image"

    def _ensure_loaded(self) -> list[Path]:
        if self._paths is None:
            self._paths = get_highres_image_paths(self._data_root)
        return self._paths

    def generate(self, rng: torch.Generator | None = None) -> BinaryFrame | None:
        from PIL import Image as PILImage
        import torchvision.transforms.functional as TF

        paths = self._ensure_loaded()
        if not paths:
            return None

        torch_rng = rng if rng is not None else self._th_rng
        for _ in range(8):
            path = paths[self._rng.randint(0, len(paths) - 1)]
            try:
                pil = PILImage.open(path).convert("RGB")
            except Exception:
                continue

            source_w, source_h = pil.size
            resized = _curriculum_max_dim(
                source_w,
                source_h,
                progress=self._curriculum_progress,
                start_image_size=self._curriculum_start_image_size,
            ) < max(source_w, source_h)
            pil_train = _resize_pil_for_curriculum(
                pil,
                progress=self._curriculum_progress,
                start_image_size=self._curriculum_start_image_size,
            )
            train_w, train_h = pil_train.size
            suffix = path.suffix.lower().lstrip(".")
            format_id = FORMAT_NAMES.index("png") if resized else (
                FORMAT_NAMES.index(suffix) if suffix in FORMAT_NAMES else FORMAT_NAMES.index("other")
            )
            channels = 3
            encoded_format = suffix
            if resized:
                content, format_id, encoded_format = _curriculum_encoded_image(
                    pil_train,
                    progress=self._curriculum_progress,
                    compressed_start=self._curriculum_compressed_format_start,
                )
            else:
                content = _raw_file_binary(path)
            metadata = _with_source_metadata(
                _format_aware_metadata(train_w, train_h, channels, format_id, self._rng),
                source_width=source_w,
                source_height=source_h,
            )
            metadata["raw_file_size"] = float(content.numel())
            metadata["curriculum_encoded_format"] = encoded_format
            return build_binary_frame(
                modality_name="image",
                metadata_raw=metadata,
                content=content,
                content_shape=(content.numel(),),
            )
        return None


# ── Custom folder generator ────────────────────────────────────────────────

_CUSTOM_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}

# Per-folder item cache -- loaded once per process per folder path.
_CUSTOM_CACHE: dict[str, list[dict[str, Any]]] = {}


def _load_custom_folder(folder: str, max_content_size: int = 4096) -> list[dict[str, Any]]:
    """Load image files from a folder as raw file-binary samples."""
    from PIL import Image as PILImage

    folder_path = Path(folder)
    if not folder_path.exists():
        return []

    items: list[dict[str, Any]] = []
    for p in sorted(folder_path.iterdir()):
        if p.is_dir():
            continue
        suffix = p.suffix.lower()
        if suffix in _CUSTOM_EXTENSIONS:
            try:
                with PILImage.open(p) as img:
                    width, height = img.size
                items.append({
                    "type": "image",
                    "path": p,
                    "width": width,
                    "height": height,
                    "file_size": p.stat().st_size,
                })
            except Exception:
                pass  # skip unreadable files silently
    return items


def get_custom_image_cache(folder: str, max_content_size: int = 4096) -> list[dict[str, Any]]:
    """Return cached items for a custom folder, loading if necessary."""
    if folder not in _CUSTOM_CACHE:
        items = _load_custom_folder(folder, max_content_size)
        _CUSTOM_CACHE[folder] = items
        n_images = sum(1 for x in items if x["type"] == "image")
        n_files = sum(1 for x in items if x["type"] == "file")
        print(f"[custom_folder] Loaded {len(items)} items ({n_images} images, {n_files} files) from {folder!r}", flush=True)
    return _CUSTOM_CACHE[folder]


def clear_custom_cache() -> None:
    """Evict all custom folder caches (call when the folder list changes)."""
    _CUSTOM_CACHE.clear()


class CustomFolderGenerator:
    """Generates BinaryFrames from a user-supplied folder of native real images.

    Images are served as raw file-byte BinaryFrames with source metadata.
    """

    def __init__(
        self,
        folder: str,
        seed: int = 0,
        max_content_size: int = 4096,
        curriculum_progress: float = 1.0,
        curriculum_start_image_size: int = 32,
        curriculum_compressed_format_start: float = 0.70,
    ):
        self._folder = str(Path(folder).resolve())
        self._max_content_size = max_content_size
        self._curriculum_progress = curriculum_progress
        self._curriculum_start_image_size = curriculum_start_image_size
        self._curriculum_compressed_format_start = curriculum_compressed_format_start
        self._py_rng = random.Random(seed)
        self._th_rng = torch.Generator()
        self._th_rng.manual_seed(seed)
        self._items: list[dict[str, Any]] | None = None

    @property
    def modality(self) -> str:
        return "image"

    def _ensure_loaded(self) -> list[dict[str, Any]]:
        if self._items is None:
            self._items = get_custom_image_cache(self._folder, self._max_content_size)
        return self._items

    def generate(self, rng: torch.Generator | None = None) -> BinaryFrame | None:
        """Return a BinaryFrame from a random item in the folder."""
        items = self._ensure_loaded()
        if not items:
            return None

        torch_rng = rng if rng is not None else self._th_rng

        idx = int(torch.randint(len(items), (1,), generator=self._th_rng).item())
        item = items[idx]

        if item["type"] == "image":
            from PIL import Image as PILImage

            source_w = int(item["width"])
            source_h = int(item["height"])
            try:
                pil = PILImage.open(item["path"]).convert("RGB")
            except Exception:
                return None
            resized = _curriculum_max_dim(
                source_w,
                source_h,
                progress=self._curriculum_progress,
                start_image_size=self._curriculum_start_image_size,
            ) < max(source_w, source_h)
            pil_train = _resize_pil_for_curriculum(
                pil,
                progress=self._curriculum_progress,
                start_image_size=self._curriculum_start_image_size,
            )
            w, h = pil_train.size
            suffix = Path(item["path"]).suffix.lower().lstrip(".")
            format_id = FORMAT_NAMES.index("png") if resized else (
                FORMAT_NAMES.index(suffix) if suffix in FORMAT_NAMES else FORMAT_NAMES.index("other")
            )
            channels = 3
            encoded_format = suffix
            if resized:
                content, format_id, encoded_format = _curriculum_encoded_image(
                    pil_train,
                    progress=self._curriculum_progress,
                    compressed_start=self._curriculum_compressed_format_start,
                )
            else:
                content = _raw_file_binary(item["path"])
            metadata = _with_source_metadata(
                _format_aware_metadata(w, h, channels, format_id, self._py_rng),
                source_width=source_w,
                source_height=source_h,
            )
            metadata["raw_file_size"] = float(content.numel())
            metadata["curriculum_encoded_format"] = encoded_format
            return build_binary_frame(
                modality_name="image",
                metadata_raw=metadata,
                content=content,
                content_shape=(content.numel(),),
            )
        else:
            content = item["content"]
            file_size = item["file_size"]
            suffix = item["extension"]

            # Compute simple deterministic hash for extension modulo 1000
            h_val = 0
            for char in suffix.lower():
                h_val = (h_val * 31 + ord(char)) % 1000
            ext_hash = float(h_val)

            metadata = {
                "file_size": file_size,
                "extension_hash": ext_hash,
            }
            return build_binary_frame(
                modality_name="file",
                metadata_raw=metadata,
                content=content,
                content_shape=(content.shape[0],),
            )
