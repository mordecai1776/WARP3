# WARP3/projects/behemoth_eye/eye/hidden_birth.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hidden_birth.py
#  Used by   : eye/eye.py (Eye.hidden_birth - Eye._new_hidden records, Eye._renamed renames);
#              eye/keeping.py (kept saves it, restored gives it back);
#              eye/tests/test_hidden_birth_rows_are_kept.py.
#  Uses      : torch.
#  Description:
#    THE ROWS A HIDDEN CONCEPT WAS BORN FROM ARE KEPT. Read on 2026-12-08 (Claude 987, Muse 3351): a hidden pair
#    is taught at birth on the unexplained rows of its group (what it is) and the turn's other unexplained rows
#    (what it is not), and then both were let go with the turn. So a hidden pair the master used could never be
#    retrained from what it was found in: 11 of the 33 owed networks no pay path reaches are hidden ones. Here
#    each new hidden pair's birth rows are kept, compact (half precision on the CPU; a number too big for half is
#    kept at full precision), under the pair's name, saved with the Eye and given back on load. Nothing is
#    trained by this; it only keeps what was thrown away.
#  User intention (Andrew, muse-503, 2026-10-24): everything is kept, even from a failed run; (muse-510) a
#    compact record satisfies that.
# ============================================================================
"""Each hidden pair's birth rows (what it is, what it is not), kept compact."""
from __future__ import annotations

import torch

# Intention: the largest number half precision holds; a row with a bigger one is kept whole (as kept_rows.py does).
HALF_MAX = float(torch.finfo(torch.float16).max)


def _compact(rows) -> torch.Tensor:
    """Intention: rows on the CPU, in half precision when every number fits, otherwise as they are (float)."""
    if rows is None or len(rows) == 0:
        return torch.empty(0)
    rows = rows.detach().float().cpu()
    return rows.half() if float(rows.abs().max()) <= HALF_MAX else rows.clone()


class HiddenBirth:
    """Intention: each hidden pair's birth rows, by the pair's name."""

    def __init__(self) -> None:
        """Intention: none kept yet."""
        self.rows: dict = {}

    def record(self, name: str, members, others) -> None:
        """Intention: the rows `name` was born from - its group's rows (it is) and the rest (it is not)."""
        self.rows[name] = {"is": _compact(members), "is_not": _compact(others)}

    def rename(self, old: str, new: str) -> None:
        """Intention: a pair that is named keeps its birth rows under its new name."""
        if old in self.rows and old != new:
            self.rows[new] = self.rows.pop(old)

    def teaching(self, name: str):
        """Intention: (inputs, labels) to teach `name` again from its birth rows, as float; None when none are kept."""
        kept = self.rows.get(name)
        if not kept or len(kept["is"]) == 0:
            return None
        parts = [kept["is"].float()] + ([kept["is_not"].float()] if len(kept["is_not"]) else [])
        labels = [True] * len(kept["is"]) + [False] * len(kept["is_not"])
        return torch.cat(parts), labels

    def kept(self) -> dict:
        """Intention: the rows as plain data and tensors, for the Eye's save."""
        return {n: {"is": r["is"], "is_not": r["is_not"]} for n, r in self.rows.items()}

    def restore(self, saved) -> None:
        """Intention: the rows back from a save; a save from before this kept none."""
        self.rows = {n: {"is": r.get("is", torch.empty(0)), "is_not": r.get("is_not", torch.empty(0))}
                     for n, r in (saved or {}).items()}
