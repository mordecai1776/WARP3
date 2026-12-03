# WARP3/warp2/capability/sample_digest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/sample_digest.py
#  Used by   : warp2/capability/trial.py (a try's note keeps the digest of
#              the examples it was scored on); warp2/capability/standing.py
#              (a line says whether two measures were on the same sample);
#              warp2/capability/tests/.
#  Uses      : stdlib hashlib, json.
#  Description:
#    THE SAMPLE A SCORE WAS TAKEN ON, AS ONE SHORT NAME. A standing task row
#    is measured again at the same size, but the unseen examples can differ
#    from one measure to the next (Codex 729, 2026-12-02: SNLI 99 examples and
#    19 unseen now, 97 then and unseen unknown). The digest of the unseen
#    examples, in order, with their answers, tells a changed score from a
#    changed sample without keeping the examples themselves. Older rows are
#    never rewritten; they simply have no digest.
#  User intention (Andrew, 2026-11-17 09:24): he wants what is covered,
#    measured, not projections. 2026-11-30 16:25: "get it all done".
# ============================================================================
"""One short digest of the examples a score was taken on."""
from __future__ import annotations

import hashlib
import json


def _bytes_of(value) -> bytes:
    """Intention: one example's value as the same bytes every time it is read - bytes as they are, text as UTF-8,
    anything else as sorted JSON (a hub row's value is JSON-shaped; what is not is written as its text)."""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if isinstance(value, str):
        return value.encode("utf-8")
    return json.dumps(value, sort_keys=True, default=str).encode("utf-8")


def sample_digest(values: list, labels: list) -> str:
    """Intention: the unseen examples and their answers, in the order they were asked, as 16 hex letters. The same
    examples in the same order give the same digest; one changed example or answer gives another."""
    if len(values) != len(labels):
        raise ValueError(f"{len(values)} examples but {len(labels)} answers")
    whole = hashlib.sha256()
    for value, label in zip(values, labels):
        for piece in (_bytes_of(value), _bytes_of(label)):
            whole.update(len(piece).to_bytes(8, "big"))
            whole.update(piece)
    return whole.hexdigest()[:16]


def same_sample(first: dict, last: dict) -> str:
    """Intention: in words, whether two measures were scored on the same unseen examples - "same unseen sample",
    "unseen sample changed", or "sample unknown" when either measure was made before the digest was kept."""
    a, b = first.get("digest"), last.get("digest")
    if not a or not b:
        return "sample unknown"
    return "same unseen sample" if a == b else "unseen sample changed"
