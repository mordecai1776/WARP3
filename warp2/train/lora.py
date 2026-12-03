# WARP3/warp2/train/lora.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/lora.py
#  Used by   : warp2/train/runner.py, warp2/train/__init__.py, callers.
#  Uses      : (stdlib) json, pathlib, re; warp2.util.
#  Description:
#    LoRA adapter management, checkpoint persistence, and trajectory management.
#    Handles loading, saving, injecting adapters on frozen base parameters, and
#    tracking checkpoint iterations.
#  User intention (Andrew):
#    LoRA adapters are equipped from disk by a single naming contract, so a
#    trained skill actually loads.
#    2026-11-09 21:46 (BUILD_LOG 1488): a new adapter is put on every linear
#    layer.
# ============================================================================
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from warp2.util import atomic_write_bytes, canonical, now_iso


def _safe_name(name: str) -> str:
    """Sanitize string to be valid as directory or file name."""
    return re.sub(r'[<>:"/\\|?*]', "_", str(name)).strip("_") or "unknown"


class CheckpointManager:
    """Structured checkpoint trajectory manager with capacity rotation."""

    def __init__(self, base_dir: Path | str, max_checkpoints: int = 5) -> None:
        """Intention: keep the checkpoint folder and how many checkpoints may be kept (at least one)."""
        self.base_dir = Path(base_dir)
        self.max_checkpoints = max(1, int(max_checkpoints))

    def save_checkpoint(
        self,
        epoch: int,
        metrics: dict[str, Any],
        weights: dict[str, Any] | None = None,
    ) -> Path:
        """Save an epoch checkpoint and rotate older checkpoints beyond max."""
        ckpt_dir = self.base_dir / f"checkpoint-{epoch:04d}"
        ckpt_dir.mkdir(parents=True, exist_ok=True)

        meta = {
            "epoch": epoch,
            "metrics": metrics,
            "saved_at": now_iso(),
        }
        atomic_write_bytes(ckpt_dir / "checkpoint.json", canonical(meta).encode("utf-8"))
        self._rotate()
        return ckpt_dir

    def list_checkpoints(self) -> list[Path]:
        """List all valid checkpoint directories sorted by epoch."""
        if not self.base_dir.is_dir():
            return []
        found = []
        for d in sorted(self.base_dir.glob("checkpoint-*")):
            if d.is_dir() and (d / "checkpoint.json").is_file():
                found.append(d)
        return found

    def _rotate(self) -> None:
        """Intention: delete the oldest checkpoints until no more than the allowed number are left."""
        ckpts = self.list_checkpoints()
        while len(ckpts) > self.max_checkpoints:
            oldest = ckpts.pop(0)
            for f in oldest.glob("*"):
                f.unlink(missing_ok=True)
            oldest.rmdir()


def inject_lora(
    model: Any,
    r: int = 8,
    lora_alpha: float = 16.0,
    lora_dropout: float = 0.05,
) -> dict[str, Any]:
    """Attach real trainable adapters and report their measured parameter share."""
    if model is None:
        return {"status": "unavailable", "rank": r, "reason": "no base model supplied"}
    from peft import LoraConfig, TaskType, get_peft_model
    # Intention (BUILD_LOG 1488): ADAPTERS ON EVERY LINEAR LAYER. With none named, PEFT put them on two of each
    # block's layers; a 2026 comparison of LoRA and its variants found adapters on all linear layers beat adapters
    # on some, and no variant beat plain LoRA (Which LoRA?, arXiv 2606.10428). An adapter carried from before keeps
    # the layers it was made with.
    adapted = get_peft_model(model, LoraConfig(task_type=TaskType.CAUSAL_LM, target_modules="all-linear",
        r=r, lora_alpha=lora_alpha, lora_dropout=lora_dropout, bias="none"))
    total = sum(p.numel() for p in adapted.parameters())
    trainable = sum(p.numel() for p in adapted.parameters() if p.requires_grad)
    return {
        "status": "injected",
        "model": adapted,
        "rank": r,
        "lora_alpha": lora_alpha,
        "lora_dropout": lora_dropout,
        "trainable_params_share": trainable / max(1, total),
    }


def carry_lora(model: Any, adapter_path: str, r: int = 8,
               lora_alpha: float = 16.0, lora_dropout: float = 0.05,
               small_home: Any = None) -> dict[str, Any]:
    """Continue a proved adapter instead of starting a new one.

    Intention: Andrew, 2026-09-12 — "we need to get this cycle continual." A
    fresh adapter every round is a round that starts from nothing, and five of
    those in a row on 2026-09-12 produced the same loss five times.

    ONLY EVER CALLED WITH AN ADAPTER THE BENCHMARK PASSED. Think-Prune-Train
    (arXiv 2504.18116) fine-tunes the previous round's model rather than the
    base and climbs 41.9 -> 52.5 -> 56.0 -> 57.6 on Gemma-2B, but it prunes
    every round against an external correctness signal. Carried without one,
    STaR (arXiv 2203.14465) and ReST-EM (arXiv 2312.06585) both say start over
    from the base instead, and both do. warp2/train/cycle.py holds that rule;
    this function only does what it is told.

    AND IT FALLS BACK RATHER THAN FAILING. A checkpoint that has been rotated
    away, or was written by an older adapter shape, must not take down a round
    that a fresh adapter could have run perfectly well.
    """
    if model is None:
        return {"status": "unavailable", "rank": r, "reason": "no base model supplied"}
    if not adapter_path or not Path(adapter_path).is_dir():
        fresh = inject_lora(model, r=r, lora_alpha=lora_alpha, lora_dropout=lora_dropout)
        return {**fresh, "carried": False,
                "reason": f"no adapter at {adapter_path!r}; started a new one"}
    try:
        from peft import PeftModel
        from warp2.house.held_small.adapter_on import adapter_from_book
        adapted = (adapter_from_book(model, adapter_path, small_home, is_trainable=True)
                   if small_home is not None else None)
        if adapted is None:
            adapted = PeftModel.from_pretrained(model, str(adapter_path), is_trainable=True)
    except Exception as why:  # noqa: BLE001 - any load failure means start fresh
        fresh = inject_lora(model, r=r, lora_alpha=lora_alpha, lora_dropout=lora_dropout)
        return {**fresh, "carried": False,
                "reason": f"could not carry {adapter_path!r} ({why}); started a new one"}
    total = sum(p.numel() for p in adapted.parameters())
    trainable = sum(p.numel() for p in adapted.parameters() if p.requires_grad)
    if not trainable:
        fresh = inject_lora(model, r=r, lora_alpha=lora_alpha, lora_dropout=lora_dropout)
        return {**fresh, "carried": False,
                "reason": f"{adapter_path!r} loaded with nothing trainable; started a new one"}
    return {
        "status": "carried",
        "model": adapted,
        "carried": True,
        "carried_from": str(adapter_path),
        "rank": r,
        "lora_alpha": lora_alpha,
        "lora_dropout": lora_dropout,
        "trainable_params_share": trainable / max(1, total),
    }
