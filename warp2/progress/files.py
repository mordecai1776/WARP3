# WARP3/warp2/progress/files.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/files.py
#  Used by   : every reader in warp2/progress/.
#  Uses      : stdlib json, os.
#  Description:
#    How the readers open files: a JSON file whole, a JSON-lines file
#    streamed row by row into a small result, or only the end of a large one.
#    Each is worked out again only when the file changed (its size or time
#    moved), so a window that asks every few seconds costs nothing while
#    nothing happens, and only the small results are kept.
#  User intention (Andrew): the window never freezes the thing it watches.
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path

# Intention: what was read last, by file, with the size and time it had then.
_READ: dict = {}


def _stamp(path: Path):
    """Intention: a file's size and change time, or None when it is not there."""
    try:
        info = os.stat(path)
    except OSError:
        return None
    return (info.st_size, info.st_mtime_ns)


def _remembered(path: Path, how: str, read):
    """Intention: the last reading of this file this way, unless the file changed since."""
    key = (str(path), how)
    stamp = _stamp(path)
    if stamp is None:
        _READ.pop(key, None)
        return None
    held = _READ.get(key)
    if held is not None and held[0] == stamp:
        return held[1]
    value = read(path)
    _READ[key] = (stamp, value)
    return value


def _parse_rows(text: str) -> list:
    """Intention: every JSON object line in the text; a torn or broken line is passed over."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def json_file(path) -> dict | None:
    """The JSON object in a file, or None when it is missing or unreadable.

    Intention: a missing reading is said as missing, never filled in.
    """
    def read(p):
        """Intention: the file parsed once; anything but a JSON object is no reading."""
        try:
            value = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return value if isinstance(value, dict) else None
    return _remembered(Path(path), "json", read)


def each_row(path):
    """Every JSON object line of a file, one at a time; nothing when it is missing.

    Intention: a large ledger is streamed, never held — only what a reader
    keeps from it stays in memory.
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def derived(path, how: str, compute):
    """What `compute(path)` makes of a file, worked out again only when the file changed; None when it is missing.

    Intention: a reader keeps its small result, not the file's rows — the
    training ledger alone is several megabytes.
    """
    return _remembered(Path(path), how, compute)


def tail_rows(path, most_bytes: int) -> list:
    """The rows in the last `most_bytes` of a JSON-lines file.

    Intention: the journal is tens of megabytes; what this session did is at
    its end. The first, probably cut, line of the slice is passed over. Not
    kept: a reader works it into a small result (see `derived`).
    """
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - int(most_bytes)))
            text = handle.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    if size > most_bytes:
        text = text.split("\n", 1)[1] if "\n" in text else ""
    return _parse_rows(text)


def text(path) -> str:
    """Intention: a text file's words, "" when it is not there."""
    def read(p):
        """Intention: the file's words, a broken character replaced rather than failing."""
        try:
            return Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
    return _remembered(Path(path), "text", read) or ""


def age_seconds(path, now: float) -> float | None:
    """Intention: how long ago a file last changed, or None when it is not there."""
    stamp = _stamp(Path(path))
    return None if stamp is None else max(0.0, now - stamp[1] / 1e9)
