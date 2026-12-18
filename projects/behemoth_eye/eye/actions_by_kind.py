# WARP3/projects/behemoth_eye/eye/actions_by_kind.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/actions_by_kind.py
#  Used by   : eye/warp_eye.py (WarpEye.answer_with_actions counts each answer here; save_actions and the whole save
#              write answers_by_kind.json beside answers.json), eye/tests/test_actions_are_counted_by_kind.py.
#  Uses      : eye/activation.py (REST).
#  Description:
#    For each of the Eye's actions, by the kind of piece it was looking at (picture, text, sound ... - the piece's
#    modality as the Eye saw it): how many pieces the WARP did NOT do the action on ("rest pieces"), and on how many of
#    those the Eye still picked the action ("rest picks"); and how many it did do, with how many the Eye got right.
#    So a rate per kind can be read off the face: "300 picks out of 400 picture pieces, 137 out of 787 others".
#    answers.json keeps its whole counts unchanged; this is a second, separate file (answers_by_kind.json).
#  User intention (Andrew, 2026-11-30 16:25, BUILD_LOG 2464): the two sides are counted apart. Muse 3938 (her
#    suggestion, taken on its merits): "carry the count of rest pieces of each kind beside the picks of that kind ...
#    Rate per kind, both numbers on the face."
# ============================================================================
"""The Eye's action answers, counted by the kind of piece."""
from __future__ import annotations

from .activation import REST

KIND_FILE = "answers_by_kind.json"


class ActionsByKind:
    """Intention (BUILD_LOG 3041): per action, per kind of piece - rest pieces, rest picks, did, did_same."""

    def __init__(self, rows: dict = None):
        """Intention: start from the kept counts (answers_by_kind.json), or none."""
        self.rows = rows if isinstance(rows, dict) else {}

    def count(self, action: str, kind: str, done: bool, mine, wanted) -> dict:
        """Intention: one answer of one action on one piece of this kind - counted on the side it fell on. A rest
        pick is the Eye choosing anything but rest where the WARP did not do the action. The row is returned."""
        row = self.rows.setdefault(str(action), {}).setdefault(str(kind or "unknown"), {})
        if done:
            row["did"] = row.get("did", 0) + 1
            row["did_same"] = row.get("did_same", 0) + int(mine == wanted)
        else:
            row["rest_pieces"] = row.get("rest_pieces", 0) + 1
            row["rest_picks"] = row.get("rest_picks", 0) + int(mine != REST)
        return row

    def line(self, action: str) -> str:
        """Intention: the one readable line for an action - each kind's rest picks out of its rest pieces."""
        kinds = self.rows.get(str(action), {})
        parts = [f"{k}: {r.get('rest_picks', 0)} picks of {r.get('rest_pieces', 0)} rest pieces"
                 + (f", did {r.get('did', 0)} (right {r.get('did_same', 0)})" if r.get("did") else "")
                 for k, r in sorted(kinds.items())]
        return f"{action} - " + ("; ".join(parts) if parts else "nothing counted yet")
