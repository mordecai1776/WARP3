# WARP3/warp2/record/kept_file.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/kept_file.py
#  Used by   : warp2/work/side/true_image_lessons.py (WellPlace), warp2/work/side/depth_lessons.py,
#              warp2/work/side/concept_datasets.py, warp2/work/side/eye.py, warp2/work/side/refine.py,
#              warp2/work/side/turns.py, warp2/capability/components.py (ComponentBook).
#  Uses      : (stdlib) json, os, pathlib.
#  Description:
#    One rule for every JSON file a step keeps between turns: ONLY A MISSING FILE IS A FRESH START. An existing
#    file that cannot be read (locked, torn, not JSON) stops the caller with the reason and is never replaced -
#    measured 2026-11-07 (design/plans/AUDIT_2026-11-07.md, group A): about twenty-five places read a kept file,
#    took "unreadable" as "nothing kept", and then wrote the fresh default over the real one, losing every lesson
#    row, place, streak, ledger or ability the file held. Writes go whole under a temporary name and are moved
#    into place, so a cut mid-write never leaves a torn file for the next reader. 2946 - the temporary file's
#    bytes are forced to the disk before the move, so a hard stop of the machine cannot leave a zero-filled file.
#  User intention (Andrew, 2026-11-06 00:06): "Clean is nothing left behind."
# ============================================================================
"""A kept JSON file: missing is fresh, unreadable stops, written atomically."""
from __future__ import annotations

import json
import os
from pathlib import Path


class UnreadableKept(RuntimeError):
    """Intention: a kept file exists and cannot be read; it is left exactly as it is."""


def read_kept(path, fresh):
    """Intention: the file's contents; `fresh` (a value, or a callable making one) only when there is no file at all."""
    file = Path(path)
    if not file.is_file():
        return fresh() if callable(fresh) else fresh
    try:
        from warp2.equation_book import kept_files
        # Intention (BUILD_LOG 1656c): a kept file the function book holds is unfolded first.
        text = kept_files.read(file).decode("utf-8")
    except OSError as exc:
        raise UnreadableKept(f"{file} exists but cannot be read ({exc}); it is left as it is, not replaced") from exc
    try:
        return json.loads(text)
    except ValueError as exc:
        raise UnreadableKept(f"{file} is not JSON ({exc}); it is left as it is, not replaced") from exc


def write_kept(path, value, **dumps) -> None:
    """Intention: written whole under a temporary name and moved into place; never a torn file."""
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_name(file.name + ".tmp")
    # Intention (BUILD_LOG 2946): the bytes are forced onto the disk BEFORE the move. Without it, a machine that
    # stopped hard just after the move (2026-12-14 09:56Z) left vault/mined/frontier.json as 69 zero bytes - the
    # move had reached the disk, the contents had not - and two steps stopped on it for hours.
    with open(temporary, "w", encoding="utf-8") as out:
        out.write(json.dumps(value, **dumps))
        out.flush()
        os.fsync(out.fileno())
    os.replace(temporary, file)
