# Path: APEX/UHE/src/uhe/data/dataset.py
#
# Used by: trainer.py
# Uses:    data/generators/real_image.py, data/modalities.py, uhe/config.py
#
# Description:
#   UHE training dataset. Generates BinaryFrames on-the-fly using the
#   configured generator mix. Returns collatable batches of encoded targets.
#
#   Generator mix:
#     high-resolution roots -> HighResolutionGlobalImageGenerator (raw file bytes)
#     custom_image_dirs     -> CustomFolderGenerator              (raw file bytes)
#
# User intention:
#   UHE is a Universal Holographic Encoder. Training input goes in as raw file
#   binary. Images are read as file bytes, not decoded pixels or feature maps.
#
#   CLEAN: data is generated fresh each epoch -- no stale cached samples.
#     Generator seeds are offset per epoch so each epoch sees new samples.
#   ADAPTIVE: the generator list is built from available binary sources at
#     runtime. Feature maps are encoded to image bytes before training.
#   SMOOTH: content is padded to max_content_size with 0.5 (neutral) and
#     a content_mask is returned so the loss ignores padded positions.

from __future__ import annotations

import math

import torch
from torch import Tensor
from torch.utils.data import Dataset

from uhe.config import DataConfig, DecoderConfig
from uhe.data.generators.real_image import (
    CustomFolderGenerator,
    HighResolutionGlobalImageGenerator,
)
from uhe.data.modalities import (
    BinaryFrame,
    build_binary_frame,
    frame_to_target,
    pixel_target_from_bytes,
)


def curriculum_progress(data_config: DataConfig, signal: float | None) -> float:
    """Map the curriculum quality signal to a smooth 0..1 progress value.

    The signal is whichever metric curriculum_metric selects: "psnr" (dB, the
    default — smooth, paces on real quality) or "content_pct" (the blunt ±0.05
    hit-rate). The trainer passes the best value of that metric seen so far; the
    floor/ceiling for the active metric set where progress hits 0 and 1.
    """
    if not data_config.curriculum_enabled:
        return 1.0
    val = 0.0 if signal is None else float(signal)
    if getattr(data_config, "curriculum_metric", "content_pct") == "psnr":
        lo = float(data_config.curriculum_psnr_floor)
        hi = float(data_config.curriculum_psnr_ceiling)
    else:
        lo = float(data_config.curriculum_accuracy_floor)
        hi = float(data_config.curriculum_accuracy_ceiling)
    hi = max(lo + 1e-6, hi)
    return max(0.0, min(1.0, (val - lo) / (hi - lo)))


# NOTE (2026-05-31): the curriculum's difficulty axis is now IMAGE RESOLUTION,
# not byte-content length. The generators resize each image from
# curriculum_start_image_size up to native as curriculum_progress rises
# (_curriculum_max_dim in real_image.py), and the decoded-image target grows
# with it. The old byte-length curriculum (curriculum_content_size /
# frame_complexity_score / _effective_content_size) was removed: it shrank the
# encoder INPUT bytes by a byte-entropy "difficulty" proxy that belonged to the
# now-defunct byte target. curriculum_progress (above) still gates the
# resolution ramp off the live pixel content_pct.


class UHEDataset(Dataset):
    """On-the-fly generated UHE training dataset.

    Each call to __getitem__ generates a fresh BinaryFrame from one of the
    registered binary generators.
    The frame is returned as a tuple of tensors ready for batched training.

    Returns per sample:
        raw_binary:       FloatTensor (header_size + max_content_size,) -- encoder input.
        modality_target:  LongTensor scalar -- modality class index.
        metadata_target:  FloatTensor (MAX_METADATA,) -- normalised metadata.
        content_target:   FloatTensor (max_content_size,) -- padded content.
        content_mask:     BoolTensor  (max_content_size,) -- True for real positions.
    """

    def __init__(
        self,
        data_config: DataConfig,
        decoder_config: DecoderConfig,
        epoch: int = 0,
        num_samples: int | None = None,
        curriculum_content_accuracy: float | None = None,
    ) -> None:
        self._data_cfg = data_config
        self._decoder_cfg = decoder_config
        self._num_samples = num_samples or data_config.epoch_samples
        self._curriculum_progress = curriculum_progress(data_config, curriculum_content_accuracy)
        start_image_size = int(data_config.curriculum_start_image_size)
        compressed_start = float(data_config.curriculum_compressed_format_start)

        # Seed offset per epoch so each epoch sees different samples.
        epoch_seed = data_config.seed + epoch * 997

        max_cs = decoder_config.max_content_size

        self._highres_gen = HighResolutionGlobalImageGenerator(
            data_root=data_config.root,
            seed=epoch_seed + 2,
            max_content_size=max_cs,
            curriculum_progress=self._curriculum_progress,
            curriculum_start_image_size=start_image_size,
            curriculum_compressed_format_start=compressed_start,
        )
        # RealFeatureMapGenerator (Sobel edge maps) was dropped from the mix
        # (2026-05-31) to focus training on natural-image reconstruction; the
        # edge-map distribution muddied the curve. The class remains in
        # real_image.py for re-use if a feature-map modality is wanted again.
        self._custom_gens = [
            CustomFolderGenerator(
                d,
                seed=epoch_seed + 100 + i,
                max_content_size=max_cs,
                curriculum_progress=self._curriculum_progress,
                curriculum_start_image_size=start_image_size,
                curriculum_compressed_format_start=compressed_start,
            )
            for i, d in enumerate(data_config.custom_image_dirs)
            if d.strip()
        ]

        # Cumulative probability thresholds for generator selection.
        sources: list[object] = [self._highres_gen]
        if self._custom_gens:
            sources.append(self._custom_gens)
        step = 1.0 / len(sources)
        self._thresholds = [
            (min(1.0, (i + 1) * step), gen)
            for i, gen in enumerate(sources)
        ]

        # Pre-generate per-sample generator assignments for reproducibility.
        # Intention: the same epoch seed always produces the same sequence
        # of generator assignments, making the dataset deterministic.
        rng = torch.Generator()
        rng.manual_seed(epoch_seed + 3)
        self._assignments = torch.rand(self._num_samples, generator=rng).tolist()

    def _select_generator(self, roll: float) -> object:
        for threshold, gen in self._thresholds:
            if roll < threshold:
                return gen
        return self._highres_gen

    def __len__(self) -> int:
        return self._num_samples

    def __getitem__(self, idx: int) -> tuple[Tensor, Tensor, Tensor, Tensor, Tensor]:
        roll = self._assignments[idx]
        gen = self._select_generator(roll)
        if isinstance(gen, list):
            frame = None
            if gen:
                start = idx % len(gen)
                for off in range(len(gen)):
                    frame = gen[(start + off) % len(gen)].generate()
                    if frame is not None:
                        break
            if frame is None:
                frame = self._highres_gen.generate()
        else:
            try:
                frame = gen.generate()
            except Exception:
                frame = None
            if frame is None:
                frame = self._first_custom_frame()
            if frame is None and gen is not self._highres_gen:
                frame = self._highres_gen.generate()
        if frame is None:
            raise RuntimeError(
                "No raw file-binary image sources are available. Add image files "
                "to data/highres or configure data.custom_image_dirs."
            )
        frame: BinaryFrame

        # ── Pixel reconstruction target ───────────────────────────────────
        # User decision (2026-05-31): the decoder reconstructs the IMAGE the
        # input bytes represent, not the compressed bytes. Decode the FULL image
        # here, before any input-side striding/curriculum bounding below — those
        # only shape the encoder INPUT (raw_binary), never the target. Returns
        # None for the rare non-image 'file' modality or an undecodable stream.
        pixel_target = pixel_target_from_bytes(
            frame.content_tensor, self._decoder_cfg.max_content_size
        )

        if len(frame.content_tensor) > self._decoder_cfg.max_content_size:
            pass_count = math.ceil(len(frame.content_tensor) / self._decoder_cfg.max_content_size)
            pass_index = idx % pass_count
            pass_content = frame.content_tensor[pass_index::pass_count]
            pass_length = max(1, math.ceil((len(frame.content_tensor) - pass_index) / pass_count))
            metadata = dict(frame.metadata_raw)
            metadata.update({
                "pass_index": float(pass_index),
                "pass_count": float(pass_count),
                "pass_start": float(pass_index),
                "pass_length": float(pass_length),
                "pass_stride": float(pass_count),
            })
            frame = build_binary_frame(
                frame.modality_name,
                metadata,
                pass_content,
                frame.content_shape,
            )

        # Resolution (image size) is the curriculum axis now, applied upstream in
        # the generators; just record progress for logging.
        frame.metadata_raw["curriculum_progress"] = float(self._curriculum_progress)

        # frame_to_target still owns modality + metadata extraction; its byte
        # content output is intentionally discarded — content is now pixels.
        modality_t, metadata_t, _ = frame_to_target(
            frame, self._decoder_cfg.max_content_size
        )
        if pixel_target is not None:
            content_t, c_mask, tgt_shape = pixel_target
            # Record the fitted target shape so viz/logging can reshape the
            # decoder's content output back into a renderable (C, H, W) image.
            frame.metadata_raw.update({
                "target_c": float(tgt_shape["target_c"]),
                "target_h": float(tgt_shape["target_h"]),
                "target_w": float(tgt_shape["target_w"]),
            })
        else:
            # No decodable image (non-image 'file' modality / truncated stream):
            # mask all content off so it contributes nothing to the content loss
            # or metric, rather than training toward a fabricated pixel target.
            content_t = torch.full(
                (self._decoder_cfg.max_content_size,), 0.5, dtype=torch.float32
            )
            c_mask = torch.zeros(self._decoder_cfg.max_content_size, dtype=torch.bool)

        rb = frame.raw_binary

        return rb, modality_t, metadata_t, content_t, c_mask

    def _first_custom_frame(self) -> BinaryFrame | None:
        for gen in self._custom_gens:
            frame = gen.generate()
            if frame is not None:
                return frame
        return None


def _collate_uhe_batch(batch: list[tuple[Tensor, Tensor, Tensor, Tensor, Tensor]]):
    """Pad only the raw encoder input to the largest full binary in the batch."""
    raw, mod, meta, content, masks = zip(*batch)
    max_raw = max(x.shape[0] for x in raw)
    padded_raw = []
    for x in raw:
        if x.shape[0] < max_raw:
            pad = torch.full((max_raw - x.shape[0],), 0.5, dtype=torch.float32)
            x = torch.cat([x, pad], dim=0)
        padded_raw.append(x)
    return (
        torch.stack(padded_raw),
        torch.stack(mod),
        torch.stack(meta),
        torch.stack(content),
        torch.stack(masks),
    )

def build_dataloaders(
    data_config: DataConfig,
    decoder_config: DecoderConfig,
    seed: int,
    pin_memory: bool = False,
    epoch: int = 0,
    curriculum_content_accuracy: float | None = None,
) -> tuple[
    "torch.utils.data.DataLoader",
    "torch.utils.data.DataLoader",
]:
    """Build train and validation DataLoaders for one epoch.

    Args:
        data_config:    Data configuration (fractions, sizes, batch_size).
        decoder_config: Decoder config (max_content_size, max_metadata_size).
        seed:           Global training seed.
        pin_memory:     True when training on CUDA.
        epoch:          Current epoch number (offsets data generator seeds).

    Returns:
        (train_loader, val_loader)
    """
    total = data_config.epoch_samples
    val_n = max(1, int(total * data_config.val_split))
    train_n = total - val_n

    train_ds = UHEDataset(
        data_config,
        decoder_config,
        epoch=epoch,
        num_samples=train_n,
        curriculum_content_accuracy=curriculum_content_accuracy,
    )
    # Fixed validation set (2026-05-31): a CONSTANT epoch seed so the held-out
    # images are identical every epoch. Previously this was `epoch + 5000`, which
    # regenerated different val images each epoch — making the val curve jump from
    # sample churn and hiding real model improvement. The val resolution still
    # follows the curriculum via curriculum_content_accuracy, so it tracks the
    # current training difficulty on a stable image set.
    val_ds = UHEDataset(
        data_config,
        decoder_config,
        epoch=5000,
        num_samples=val_n,
        curriculum_content_accuracy=curriculum_content_accuracy,
    )

    g = torch.Generator()
    g.manual_seed(seed + epoch)
    train_loader = torch.utils.data.DataLoader(
        train_ds,
        batch_size=data_config.batch_size,
        shuffle=True,
        num_workers=data_config.num_workers,
        pin_memory=pin_memory,
        drop_last=False,
        generator=g,
        collate_fn=_collate_uhe_batch,
        persistent_workers=data_config.num_workers > 0,
    )
    val_loader = torch.utils.data.DataLoader(
        val_ds,
        batch_size=data_config.batch_size,
        shuffle=False,
        num_workers=data_config.num_workers,
        pin_memory=pin_memory,
        drop_last=False,
        collate_fn=_collate_uhe_batch,
        persistent_workers=data_config.num_workers > 0,
    )
    return train_loader, val_loader
