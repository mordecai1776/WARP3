# WARP3/warp2/refine/rows.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/rows.py
#  Used by   : warp2/refine/sources.py (every row found becomes one of these),
#              warp2/refine/merge.py.
#  Uses      : warp2/chat_learning/datasets.py (conversation_of — the shapes
#              chat datasets come in), warp2/refine/modality.py (media_of,
#              numbers_of); stdlib hashlib, json, re.
#  Description:
#    One training row in one shape, whatever it came as: an input, its
#    targets (more than one when datasets disagree or a row teaches more than
#    one thing), the sources it came from, and an id made from its input.
#  User intention (Andrew, 2026-09-23): datasets from anywhere, "combine them
#    without repeats all into the training web".
# ============================================================================
from __future__ import annotations

import hashlib
import json
import re

# Intention: the names datasets use for what is asked and what is answered,
# in the order they are tried. A row with none of them is kept whole as text.
INPUTS = ("instruction", "prompt", "question", "input", "query", "context", "sentence", "text", "source")
TARGETS = ("output", "response", "answer", "completion", "target", "label", "summary", "chosen")
_SPACE = re.compile(r"\s+")


def plain(text) -> str:
    """Intention: text with its spacing made one way, so a repeat is seen as a repeat."""
    return _SPACE.sub(" ", str(text or "")).strip()


def row_id(text: str) -> str:
    """Intention: a row is its input — the same input from two datasets is one row."""
    return hashlib.sha256(plain(text).lower().encode("utf-8")).hexdigest()[:20]


def row_of(raw, source: str) -> dict | None:
    """One raw row as {id, input, targets, sources}; None when there is nothing in it."""
    if isinstance(raw, str):
        raw = {"text": raw}
    if not isinstance(raw, dict):
        return None
    from warp2.chat_learning.datasets import conversation_of
    turns = conversation_of(raw) or []
    if len(turns) >= 2 and turns[-1].get("role") == "assistant":
        asked = "\n".join(f"{t.get('role')}: {t.get('content')}" for t in turns[:-1])
        told = str(turns[-1].get("content") or "")
    else:
        asked = next((raw[k] for k in INPUTS if raw.get(k) not in (None, "")), None)
        told = next((raw[k] for k in TARGETS if raw.get(k) not in (None, "")), None)
        if asked is None and told is None:
            from warp2.refine.modality import media_of as _media
            # Intention: a row that is only media is read by its media, not
            # by its addresses written out as text.
            asked = "" if _media(raw) else json.dumps(raw, sort_keys=True, default=str)
    asked, told = plain(asked if not isinstance(asked, (dict, list)) else json.dumps(asked, default=str)), \
        plain(told if not isinstance(told, (dict, list)) else json.dumps(told, default=str))
    # Intention: AND WHAT IT CARRIES BESIDES TEXT (warp2/refine/modality.py) —
    # its pictures, sounds and videos, and its numbers. A row of media is
    # identified by its media too, so a thousand pictures labelled "cat" are
    # a thousand rows, not one.
    from warp2.refine.modality import media_of, numbers_of
    media, numbers = media_of(raw), numbers_of(raw)
    if not asked and not told and not media:
        return None
    from warp2.refine.modality import plain_src
    key = " ".join([asked or told] + [plain_src(m["src"]) for m in media])
    return {"id": row_id(key), "input": asked, "targets": [told] if told else [],
            "sources": [str(source)], "media": media, "numbers": numbers}


def text_of(row: dict) -> str:
    """Intention: everything a row teaches, as one text — its input, every target, and the features of its media and numbers."""
    return " ".join([row.get("input", "")] + list(row.get("targets") or []) + [row.get("features", "")]).strip()
