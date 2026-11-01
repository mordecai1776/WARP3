# Path: APEX/Holographic Input/src/holographic_input/utils.py
#
# Used by: trainer.py, reports.py, analysis.py
# Uses:    (none — stdlib only)
#
# Description:
#   Shared utilities for the holographic input project. Mirrors the sibling
#   adaptive-layers-attention utils.py exactly with one change: datetime.UTC
#   is imported via the timezone.utc alias for Python 3.10 compatibility.
#
# User intention:
#   Provides the small set of helpers (JSONL I/O, directory creation, timestamps,
#   parameter counting, device resolution, seeding) that training infrastructure
#   modules depend on. Keeping these in one place means changes propagate cleanly.

from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch

# Python 3.10 compatibility: datetime.UTC was added in 3.11.
UTC = timezone.utc


def now_iso() -> str:
    # Return the current UTC time as an ISO 8601 string.
    return datetime.now(UTC).isoformat(timespec="seconds")


def now_stamp() -> str:
    # Return a compact UTC timestamp suitable for use in file/directory names.
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S")


def ensure_dir(path: str | Path) -> Path:
    # Create a directory and all parents, returning the Path object.
    target = Path(path)
    target.mkdir(parents=True, exist_ok=True)
    return target


def write_json(path: str | Path, payload: Any) -> None:
    # Write a Python object to a JSON file with pretty-printing.
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def append_jsonl(path: str | Path, payload: dict[str, Any]) -> None:
    # Append one JSON object to a JSONL file as a single line.
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8", newline="") as handle:
        handle.write(json.dumps(payload) + "\n")


def append_jsonl_many(path: str | Path, payloads: list[dict[str, Any]]) -> None:
    # Append multiple JSON objects to a JSONL file in a single open/write/close cycle.
    if not payloads:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8", newline="") as handle:
        for payload in payloads:
            handle.write(json.dumps(payload) + "\n")


def count_parameters(model: torch.nn.Module) -> int:
    # Count total trainable parameters in a model.
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def resolve_device(requested: str = "auto") -> torch.device:
    # Resolve a device string to a torch.device.
    # "auto" picks CUDA if available, else MPS (Apple Silicon), else CPU.
    if requested == "auto":
        if torch.cuda.is_available():
            return torch.device("cuda")
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")
    return torch.device(requested)


def seed_everything(seed: int) -> None:
    # Set all relevant random seeds for reproducibility.
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
