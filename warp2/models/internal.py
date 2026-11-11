# WARP2/warp2/models/internal.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/internal.py
#  Used by   : warp2/models/roster.py (Ollama entries are not enlisted),
#              warp2/models/lifecycle/tend.py (nothing is pulled into Ollama),
#              warp2/ask/subconcepts.py (the guesses are asked of internal
#              models), warp2/ask/visual.py (no Ollama picture readers).
#  Uses      : models.json ("internal_only" at its top), warp2/record/kept_file.py;
#              stdlib pathlib.
#  Description:
#    ONLY THE WARP'S OWN MODELS. With "internal_only": true in models.json,
#    every model runs inside the WARP's own processes, from its own files
#    (Hugging Face folders loaded by warp2/models/inference.py through
#    warp2/room/split_load.py), where its memory is measured, fenced and
#    given back. Nothing asks an outside model server (Ollama), whose memory
#    the WARP can neither see as its own nor bound. A missing or unreadable
#    roster is not internal-only, as before.
#  User intention (Andrew, 2026-11-09 18:49): "we should not use ollama we need
#    to use only internal models from this point that way we have better
#    control of the ram use of the program." (BUILD_LOG 1483.)
# ============================================================================
"""Whether the WARP uses only its own models, as models.json says."""
from __future__ import annotations

from pathlib import Path

# Intention: the roster's file, at the WARP2 root.
ROSTER = "models.json"

# Intention: the ways of reaching a model that run outside the WARP's own processes.
OUTSIDE = frozenset({"ollama"})


def internal_only(root) -> bool:
    """Intention: true when models.json says "internal_only": true; false when it says nothing or cannot be read."""
    from warp2.record.kept_file import UnreadableKept, read_kept
    try:
        written = read_kept(Path(root) / ROSTER, {})
    except UnreadableKept:  # fault: ok - a roster that cannot be read is not a setting; the roster reader says why
        return False
    return isinstance(written, dict) and written.get("internal_only") is True


def outside(entry: dict) -> bool:
    """Intention: a roster entry reached through a server outside the WARP."""
    return str((entry or {}).get("how") or "").strip().lower() in OUTSIDE
