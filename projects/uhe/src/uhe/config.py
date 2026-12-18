# Path: APEX/UHE/src/uhe/config.py
#
# Used by: encoder/pipeline.py, encoder/tori_pipeline.py, decoder/model.py,
#          data/dataset.py, loss.py, trainer.py, trainer_alternating.py,
#          cli.py, primitives/noise.py
# Uses:    primitives/adaptive_best.py
#
# Description:
#   All configuration dataclasses for the UHE project. Loaded from TOML
#   and validated before any training or inference begins.
#
# User intention:
#   CLEAN: one config object is the single source of truth for all
#     hyperparameters. Nothing is hardcoded in training or model code.
#   ADAPTIVE: all capacity limits (max_content_size, holographic_dim) are
#     config values, not code constants. Changing them reshapes the model.
#   SMOOTH: no discrete mode switches â€” the composite loss weights are
#     continuous values that slide from content-heavy to metadata-heavy
#     without requiring code changes.

from __future__ import annotations

import sys
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore[no-reattr]


# â”€â”€ Modality registry â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Canonical list of supported modalities. Each entry is the modality name
# as it appears in TOML configs and in the binary frame header.
# Intention: single place to add a new modality. The modality_id is the
# index into this list â€” do not reorder without retraining.
MODALITIES: list[str] = ["image", "file"]  # audio, text, ... added as generators are built


# â”€â”€ Sub-configs â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@dataclass(slots=True)
class EncoderConfig:
    # Holographic vector dimension. Larger = more capacity, more VRAM.
    # Intention: the encoder compresses any input to this fixed size.
    # All downstream components (decoder, loss) depend only on this value.
    # 2026-05-31: raised 2048 -> 4096 as the main reconstruction-capacity lever
    # (the whole image is squeezed through this width). Changing it invalidates
    # prior checkpoints; level_zero rebuilds to match. tori encoder dim follows
    # this value (build_tori_uhe_model overrides tori dim = encoder.dim).
    dim: int = 4096
    # Seed for the random codebook. Fixed across runs for reproducibility.
    codebook_seed: int = 42
    # Attention MLP hidden dimension. Controls how many features the
    # attention can learn to distinguish within a single input position.
    attention_hidden: int = 64
    # Dropout on the attention MLP. Prevents single-position over-reliance.
    attention_dropout: float = 0.1
    # Number of positions processed per HDC accumulation step.
    # Memory management only â€” mathematically identical to all-at-once.
    # Intention: chunk_size is NOT a hard limit on input size. It is a
    # VRAM budget knob. The output is the same regardless of chunk_size.
    chunk_size: int = 512


@dataclass(slots=True)
class ToriEncoderConfig:
    # Number of tori (circles). This is the CAPACITY of the tori system â€” the
    # maximum number of circles the encoder can use. The unified tori meta
    # network decides how many of these to actually use (the active count) and
    # the encoder consumes that count via a smooth per-torus mask.
    # Each torus encodes every input position at its own learned frequency,
    # producing a 2-dimensional (cos, sin) encoding. The full encoding per
    # position is (num_tori * 2)-dimensional, then projected to dim.
    # Intention: ADAPTIVE â€” num_tori is a ceiling, not a hard choice. The meta
    # network learns both the frequencies AND how many tori to use within that
    # ceiling, so the user never has to pick an exact count. The sweep explores
    # different ceilings; the meta adapts the effective count inside each.
    num_tori: int = 16
    # Output dimension â€” must match EncoderConfig.dim so the shared decoder
    # sees the same vector shape regardless of which encoder is in use.
    dim: int = 2048
    # Seed for reproducibility (not used for a codebook here, but kept
    # consistent with EncoderConfig for config symmetry).
    seed: int = 42
    # Scalar attention MLP hidden dimension. Matches EncoderConfig for a
    # fair architectural comparison between holo and tori encoders.
    attention_hidden: int = 64
    attention_dropout: float = 0.1
    # Memory management: positions processed per forward step.
    # Same semantic as EncoderConfig.chunk_size â€” math is identical to
    # all-at-once, just bounds peak VRAM usage.
    chunk_size: int = 512
    # MetaPatternNetwork hyperparameters.
    # min_freq_delta: minimum gap between consecutive frequencies.
    #   Intention: prevents frequency collapse early in training. The design
    #   (cumsum of softplus + min_delta) guarantees this unconditionally.
    # init_freq: target frequency for the first torus at initialisation.
    #   Subsequent tori start at approximately init_freq + i * 1.0.
    min_freq_delta: float = 0.5
    init_freq: float = 1.0
    # count_smoothing: temperature of the smooth active-count mask.
    #   The unified meta network predicts a continuous active count k in
    #   [1, num_tori]; the encoder masks torus i with sigmoid((k - i) / temp).
    #   Intention: SMOOTH â€” the count is never a hard integer cutoff. A larger
    #   temperature spreads the on/off boundary over more tori (gentler ramp);
    #   a smaller one sharpens it toward a step. The count is fully
    #   differentiable, so reconstruction gradients teach the meta how many
    #   tori to use.
    count_smoothing: float = 1.0


@dataclass(slots=True)
class ToriSweepConfig:
    # List of num_tori values to evaluate in the sweep.
    # Intention: powers of 2 give a logarithmically-spaced exploration of
    # the frequency-count axis. Add or remove values to narrow/widen the search.
    num_tori_values: list[int] = field(default_factory=lambda: [4, 8, 16, 32, 64, 128, 256, 512])
    # Total training epochs for each (tori, holo) alternating pair.
    # Each value is one tori epoch + one holo epoch, so total wall time
    # is roughly 2x a single-model run of the same epoch count.
    total_epochs: int = 50
    # Directory to write per-config run results.
    output_root: str = "runs/tori_sweep"


@dataclass(slots=True)
class DecoderConfig:
    # Maximum number of content values the decoder reconstructs.
    # Inputs larger than this are encoded in full but only the most
    # attention-weighted positions are decoded back.
    # Intention: the capacity constraint forces the attention to learn
    # which positions carry the most information â€” the encoder earns
    # its reconstruction budget through the attention weights.
    max_content_size: int = 36864
    # Maximum number of metadata values per modality.
    # Padded/truncated to this size for all modalities.
    max_metadata_size: int = 32
    # Number of modality classes to classify.
    # Derived from len(MODALITIES) at validation time.
    num_modalities: int = 1
    # PopUpGraph backbone settings.
    # node_bank_size raised 256 -> 384 (2026-05-31) to widen the decoder
    # bottleneck (graph_out = node_bank_size * max_levels feeds the content
    # head): 384*4 = 1536, up from 1024. Capacity knob (width), not topology.
    # Changing it invalidates prior checkpoints -> fresh run.
    node_bank_size: int = 384
    initial_active_nodes: int = 64
    max_nodes: int = 2048
    max_levels: int = 4
    stage_widths: list[int] = field(default_factory=lambda: [1024])
    dropout: float = 0.0
    # Recurrent refinement (2026-06-01, Stage 1a). The decoder re-fires the
    # PopUpGraph this many passes, each conditioned on its previous
    # reconstruction (graph re-fire), trained pass-by-pass (deep supervision).
    # 1 = single pass (original behaviour). Stage 2 will make this an adaptive
    # ceiling that stops early once passes stop improving.
    refine_passes: int = 3


@dataclass(slots=True)
class DataConfig:
    # Root directory where generated training data is cached.
    root: str = "../data/uhe"
    # Total number of training samples to generate per epoch.
    epoch_samples: int = 10_000
    # Fraction held out for validation.
    val_split: float = 0.1
    # Batch size for training.
    batch_size: int = 32
    # DataLoader workers.
    num_workers: int = 0
    # Seed for reproducible data generation.
    seed: int = 7
    # Custom image folders added by the user via the GUI or CLI.
    # Intention: ADAPTIVE â€” any folder of images (PNG/JPG/WEBP) can be
    # added at any time and will be mixed into the training data as real
    # images alongside the built-in CIFAR/STL-10 downloads.
    # Each element is an absolute or relative path to a folder of images.
    custom_image_dirs: list[str] = field(default_factory=list)
    # Resolution curriculum (2026-05-31). Difficulty axis is IMAGE RESOLUTION:
    # training starts at curriculum_start_image_size and grows each image toward
    # native as content accuracy rises, so the decoded-image target gets finer
    # over time. The old byte-length levers (curriculum_start_content_size,
    # curriculum_complexity_pressure) were removed with the byte target.
    curriculum_enabled: bool = True
    curriculum_start_image_size: int = 32
    curriculum_compressed_format_start: float = 0.70
    curriculum_accuracy_floor: float = 0.08
    curriculum_accuracy_ceiling: float = 0.65
    # Curriculum difficulty signal (2026-05-31). "psnr" advances image resolution
    # off the smooth PSNR (dB) of the best model so far; "content_pct" uses the
    # blunt ±0.05 hit-rate. PSNR moves continuously, so the curriculum paces on
    # real quality gains rather than a threshold that can stall.
    curriculum_metric: str = "psnr"
    curriculum_psnr_floor: float = 10.0    # progress 0 at/below this PSNR (dB)
    curriculum_psnr_ceiling: float = 28.0  # progress 1 at/above this PSNR (dB)


@dataclass(slots=True)
class LossConfig:
    # Weight on content reconstruction. Primary training signal.
    # Intention: content is the main body â€” it should dominate the loss.
    content_weight: float = 1.0
    # Relative weight of an L1 term blended into the content loss alongside MSE
    # (2026-05-31). content_loss = MSE + content_l1_weight * L1. Pure MSE mean-
    # seeks and blurs; the L1 term penalises errors linearly, pulling toward
    # sharper reconstructions. SMOOTH: both terms are continuous. Set 0 to
    # recover MSE-only behaviour.
    content_l1_weight: float = 0.5
    # Weight on modality classification (cross-entropy, pass/fail).
    modality_weight: float = 0.5
    # Weight on metadata reconstruction (BCE per field, pass/fail).
    metadata_weight: float = 0.3
    # NOTE (2026-05-31): the content target is now the DECODED IMAGE (pixels),
    # not compressed file bytes, so every reconstruction is already a renderable
    # image. The old safe_image header-byte loss term lost its meaning and was
    # removed — "safe, valid image" is now intrinsic to the content objective.
    # Tolerance for metadata field pass/fail evaluation.
    # A metadata field is "correct" if |pred - true| <= metadata_tolerance.
    metadata_tolerance: float = 0.05


@dataclass(slots=True)
class TrainConfig:
    epochs: int = 50
    # â”€â”€ Optimizer / scheduler â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # These values are NOT user-tunable. They are set from the best completed
    # PopUpGraph trial in the Adaptive Layers sweep (all-analysis-v2 trial #47,
    # score=0.8096). default_config() reads them dynamically via
    # primitives/adaptive_best.py so they stay in sync as the AL sweep improves.
    # Intention: ADAPTIVE â€” the backbone training settings come from the project
    # whose sole purpose is to find them. UHE does not re-search the same space.
    optimizer: str = "adamw"
    # Stability override (2026-05-31): the AL values were tuned for the adaptive-
    # layers CLASSIFIER task. For UHE reconstruction (encoder -> 2048 vector ->
    # image) they ran hot and unscheduled, so training jumped at low levels.
    # Lowered LR + enabled cosine decay + warmup + grad clipping for steady
    # descent. Structure unchanged — these are optimiser knobs only.
    learning_rate: float = 0.001                   # was 0.00322 (AL trial #47)
    min_learning_rate: float = 9.272982254970103e-05  # AL trial #47
    weight_decay: float = 1.3784494125033315e-05  # AL trial #47
    scheduler: str = "cosine"                      # was "none"; enable decay
    # Linear warmup over this many epochs before cosine decay begins. Keeps the
    # first updates small so the big content head + sparse graph settle.
    warmup_epochs: int = 2
    # Gradient-norm clip. 0/None disables. Caps update spikes under fp16/AMP.
    grad_clip_norm: float = 1.0
    amp: bool = True
    compile: bool = False
    # Path to a prior checkpoint to warm-start from (empty = fresh).
    warm_start_checkpoint: str = ""
    # Adaptive noise schedule for denoising training.
    # noise_ceiling: max noise std (fraction of [0,1] range) applied to
    #   samples whose differentiation equals or exceeds the reference std
    #   (U[0,1] std â‰ˆ 0.2887). Set to ~20% â€” enough to force robust encoding
    #   of most file types without destroying low-entropy inputs.
    # noise_floor: min noise std applied even to fully uniform inputs.
    #   Keeps the reconstruction task non-trivial on flat data (e.g. zero-
    #   padded frames, solid-colour images) where ceiling noise is not earned.
    # Intention: the noise schedule is the only augmentation in the encoder
    #   pipeline. It is continuous and adaptive â€” no modality-specific knobs.
    noise_ceiling: float = 0.20
    noise_floor: float = 0.05


@dataclass(slots=True)
class OutputConfig:
    root: str = "runs"
    save_every: int = 1
    # Test-time reconstruction ensemble (2026-06-01). When > 1, the viz path
    # reconstructs each sample this many times with small input-noise jitter and
    # averages the pixels. No retraining, eval-only: marginalises the denoiser's
    # input noise for a cleaner image, and the single-vs-ensemble gap is a read
    # on model uncertainty (large gap = still under-trained). 1 = single pass.
    eval_ensemble_passes: int = 1


@dataclass(slots=True)
class OverseerConfig:
    hidden_dim: int = 16
    node_bank_size: int = 64
    initial_active_nodes: int = 32
    max_nodes: int = 128
    max_levels: int = 2
    training_runs: int = 5
    training_epochs: int = 200
    live_training_epochs: int = 10
    learning_rate: float = 0.001
    target_content_pct: float = 0.85
    target_metadata_acc: float = 0.95
    min_lr_scale: float = 0.50
    max_lr_scale: float = 1.25
    min_batch_size: int = 1
    max_batch_size: int = 32
    min_epoch_samples: int = 2_000
    max_epoch_samples: int = 40_000
    min_noise_ceiling: float = 0.05
    max_noise_ceiling: float = 0.30


@dataclass(slots=True)
class ToriCountConfig:
    # Current behavior: the live training path reads these settings to update
    # the persistent global count network from TORI batch signals.
    hidden_dim: int = 16
    node_bank_size: int = 64
    initial_active_nodes: int = 32
    max_nodes: int = 128
    max_levels: int = 2
    training_runs: int = 5
    training_epochs: int = 200
    live_training_epochs: int = 10
    learning_rate: float = 0.001
    min_count: int = 1
    max_count: int = 2048


@dataclass(slots=True)
class UHEConfig:
    experiment_name: str = "uhe-image-v1"
    seed: int = 7
    device: str = "auto"
    encoder: EncoderConfig = field(default_factory=EncoderConfig)
    tori_encoder: ToriEncoderConfig = field(default_factory=ToriEncoderConfig)
    tori_sweep: ToriSweepConfig = field(default_factory=ToriSweepConfig)
    decoder: DecoderConfig = field(default_factory=DecoderConfig)
    data: DataConfig = field(default_factory=DataConfig)
    loss: LossConfig = field(default_factory=LossConfig)
    train: TrainConfig = field(default_factory=TrainConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    overseer: OverseerConfig = field(default_factory=OverseerConfig)
    tori_count: ToriCountConfig = field(default_factory=ToriCountConfig)


# â”€â”€ Helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _filtered_dataclass_kwargs(cls: type, raw: dict[str, Any]) -> dict[str, Any]:
    # Drop keys not in the dataclass to allow forward-compatible TOML files.
    known = {f.name for f in fields(cls)}
    return {k: v for k, v in raw.items() if k in known}


def default_config() -> UHEConfig:
    """Return a fresh UHEConfig with training params from the Adaptive Layers best trial.

    Training hyperparameters (LR, weight decay, optimizer, scheduler) are read
    dynamically from the Adaptive Layers sweep so UHE always uses the best
    proven configuration for the PopUpGraph backbone.
    Intention: ADAPTIVE â€” if the AL sweep finds a better trial, the next launch
    of UHE automatically inherits those settings without any manual update.
    """
    from uhe.primitives.adaptive_best import get_best_params
    bp = get_best_params()
    print(
        f"[config] training params from AL trial #{bp.source_trial_id}"
        f"  score={bp.source_score:.4f}"
        f"  lr={bp.learning_rate:.6f}"
        f"  wd={bp.weight_decay:.2e}",
        flush=True,
    )
    from dataclasses import replace
    cfg = UHEConfig()
    # AL provides the backbone-proven optimiser/weight-decay/min-LR. But
    # learning_rate and scheduler are intentionally NOT taken from the AL trial:
    # those were tuned for the AL CLASSIFIER task and ran hot/unscheduled for UHE
    # reconstruction (training jumped at low levels). UHE keeps its own stability
    # values from TrainConfig defaults (lr + cosine + warmup + grad clip).
    cfg = replace(cfg, train=replace(
        cfg.train,
        min_learning_rate = bp.min_learning_rate,
        weight_decay      = bp.weight_decay,
        optimizer         = bp.optimizer,
    ))
    return cfg


def load_config(path: str | Path) -> UHEConfig:
    """Load a UHEConfig from a TOML file.

    Unknown keys are silently ignored so old TOMLs survive new config fields.
    Intention: configs are append-only â€” adding a new field never breaks a
    config file written against an older version of the code.
    """
    with open(path, "rb") as fh:
        raw = tomllib.load(fh)

    cfg = UHEConfig()
    top_kwargs = _filtered_dataclass_kwargs(UHEConfig, raw)

    # Nested sections override defaults.
    sub_map = {
        "encoder": EncoderConfig,
        "tori_encoder": ToriEncoderConfig,
        "tori_sweep": ToriSweepConfig,
        "decoder": DecoderConfig,
        "data": DataConfig,
        "loss": LossConfig,
        "train": TrainConfig,
        "output": OutputConfig,
        "overseer": OverseerConfig,
        "tori_count": ToriCountConfig,
    }
    for key, cls in sub_map.items():
        if key in raw and isinstance(raw[key], dict):
            top_kwargs[key] = cls(**_filtered_dataclass_kwargs(cls, raw[key]))

    for k, v in top_kwargs.items():
        object.__setattr__(cfg, k, v) if hasattr(cfg, "__slots__") else setattr(cfg, k, v)

    validate_config(cfg)
    return cfg


def save_config(cfg: UHEConfig, path: str | Path) -> None:
    """Write a UHEConfig to a TOML file (for bootstrapping default configs)."""
    import dataclasses as dc

    def _to_dict(obj: Any) -> Any:
        if dc.is_dataclass(obj):
            return {f.name: _to_dict(getattr(obj, f.name)) for f in dc.fields(obj)}
        if isinstance(obj, list):
            return [_to_dict(v) for v in obj]
        return obj

    try:
        import tomli_w  # type: ignore[import]
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            tomli_w.dump(_to_dict(cfg), fh)
    except ImportError:
        # Fallback: write a simple TOML manually.
        lines: list[str] = []
        raw = _to_dict(cfg)
        for k, v in raw.items():
            if isinstance(v, dict):
                lines.append(f"\n[{k}]")
                for sk, sv in v.items():
                    lines.append(f"{sk} = {_toml_value(sv)}")
            else:
                lines.append(f"{k} = {_toml_value(v)}")
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, list):
        return "[" + ", ".join(_toml_value(i) for i in v) + "]"
    return str(v)


def validate_config(cfg: UHEConfig) -> None:
    """Raise ValueError for any invalid config combination.

    Intention: all cross-field constraints live here, not scattered across
    model/trainer code. Validation happens once at load time.
    """
    cfg.decoder.num_modalities = len(MODALITIES)

    if cfg.encoder.dim < 64:
        raise ValueError("encoder.dim must be at least 64.")
    if cfg.encoder.chunk_size < 1:
        raise ValueError("encoder.chunk_size must be at least 1.")
    if cfg.decoder.max_content_size < 1:
        raise ValueError("decoder.max_content_size must be at least 1.")
    if cfg.decoder.max_metadata_size < 1:
        raise ValueError("decoder.max_metadata_size must be at least 1.")
    if not (0.0 < cfg.data.val_split < 1.0):
        raise ValueError("data.val_split must be in (0, 1).")
    total_output = (
        cfg.decoder.num_modalities
        + cfg.decoder.max_metadata_size
        + cfg.decoder.max_content_size
    )
    if total_output < 2:
        raise ValueError("Total decoder output size must be at least 2.")
