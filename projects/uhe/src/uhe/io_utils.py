from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import torch


def atomic_write_text(path: Path, text: str, *, encoding: str = "utf-8") -> None:
    """Write text through a same-directory temp file, then replace atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = _temp_path(path)
    try:
        tmp.write_text(text, encoding=encoding)
        _replace_with_retry(tmp, path)
    finally:
        _cleanup_tmp(tmp)


def atomic_write_json(path: Path, data: Any, *, indent: int | None = None) -> None:
    atomic_write_text(path, json.dumps(data, indent=indent), encoding="utf-8")


def atomic_torch_save(obj: Any, path: Path) -> None:
    """Save a torch artifact through a temp file, then replace atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = _temp_path(path)
    try:
        torch.save(obj, tmp)
        _replace_with_retry(tmp, path)
    finally:
        _cleanup_tmp(tmp)


def _temp_path(path: Path) -> Path:
    return path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.{time.time_ns()}.tmp")


def _replace_with_retry(tmp: Path, path: Path, *, attempts: int = 12) -> None:
    """Replace path, retrying transient Windows/OneDrive access-denied locks."""
    delay = 0.02
    for attempt in range(attempts):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 1.5, 0.25)


def _cleanup_tmp(tmp: Path) -> None:
    try:
        if tmp.exists():
            tmp.unlink()
    except OSError:
        pass
