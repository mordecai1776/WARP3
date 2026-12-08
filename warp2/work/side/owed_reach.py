# WARP3/warp2/work/side/owed_reach.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/owed_reach.py
#  Used by   : warp2/work/side/eye.py (EyeStep._owed_said - the Eye turn's line);
#              warp2/work/side/tests/test_the_owed_debt_says_which_path_reaches_it.py.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye: used_by_master, parts, eye.concepts.pairs,
#              eye.token_pieces - read only), warp2/ask/visual.py (VisualLearning's ledger of confirmed pictures -
#              read only, no picture is hashed); (stdlib) none.
#  Description:
#    WHICH PAY PATH REACHES EACH OWED RETRAIN. The master-use debt grew from 15 (2026-12-06) to 330 (2026-12-08)
#    while each Eye turn paid 0 to 3. There are three ways a debt is paid: a part's class (train_pending), a held
#    token with a kept piece (Eye.train_held), and a raw concept's confirmed picture (EyeStep._retrain_owed_raw).
#    This counts, for every owed network, the first of those that can reach it - or "none" - so the turn's line
#    shows how much of the debt can never be paid by the paths there are, and which networks they are:
#      reach = {"parts": n, "held": n, "raw_picture": n, "none": n, "gone": n,
#               "none_kinds": {kind: n}, "none_most_used": [names]}
#    "gone" is owed but no longer a pair of the Eye. Nothing is changed or paid here.
#  User intention (Andrew, muse-468, 2026-10-23): "when the master uses the subnetwork, of any kind it should
#    retrain that network. That way it doesn't do weird shit."
# ============================================================================
"""Which pay path can reach each network the master used and is owed a retrain."""
from __future__ import annotations

# Intention: how many of the unreachable networks are named on the line - the count beside them is the whole.
NAMED = 12


class OwedReach:
    """Intention: the owed networks of one WARP Eye, sorted by the first pay path that can reach each."""

    def __init__(self, warp, confirmed_subjects) -> None:
        """Intention: the WARP's Eye, and the lower-case subjects that have a confirmed picture in the ledger."""
        self.warp = warp
        self.confirmed = {str(s).lower() for s in confirmed_subjects}

    def _in_parts(self) -> set:
        """Intention: the names a part's class trains - named as WarpEye.owed_raw names them."""
        parts = getattr(self.warp, "parts", None) or {}
        return {c if part == "pictures" else f"{part}: {c}"
                for part, known in parts.items() for c in (known or {}).get("classes", [])}

    def path_of(self, name: str, pairs: dict, pieces, in_parts: set) -> str:
        """Intention: the first pay path that reaches one owed network, in the order the turn tries them."""
        if name not in pairs:
            return "gone"
        if name in in_parts:
            return "parts"
        if any(t in pieces for t in (getattr(pairs[name], "holds", None) or {})):
            return "held"
        if str(name).lower() in self.confirmed:
            return "raw_picture"
        return "none"

    def count(self) -> dict:
        """Intention: the reach of the whole debt, and the most used networks no path reaches."""
        used = self.warp.used_by_master
        eye = self.warp.eye
        pairs = eye.concepts.pairs
        pieces = getattr(eye, "token_pieces", None) or {}
        in_parts = self._in_parts()
        said = {"parts": 0, "held": 0, "raw_picture": 0, "none": 0, "gone": 0, "none_kinds": {}}
        unreached = []
        for name, row in used.rows.items():
            if not row.get("owed"):
                continue
            path = self.path_of(name, pairs, pieces, in_parts)
            said[path] += 1
            if path == "none":
                kind = str(getattr(pairs[name], "kind", "") or "unknown")
                said["none_kinds"][kind] = said["none_kinds"].get(kind, 0) + 1
                unreached.append((-int(row.get("used", 0)), name))
        said["none_most_used"] = [n for _, n in sorted(unreached)[:NAMED]]
        return said


def confirmed_subjects(root, state) -> set:
    """Intention: the subjects a person confirmed a picture of, from the ledger as it is - no picture is hashed
    here (a hash check is made by the raw path when it takes one)."""
    from warp2.ask.visual import VisualLearning
    rows = VisualLearning(root, state)._load().get("references", {}).values()   # fault: ok - read only, the
    # ledger's own reader; `references` hashes every picture (minutes), which this count does not need
    return {str(r.get("subject")).lower() for r in rows if r.get("status") == "confirmed" and r.get("subject")}
