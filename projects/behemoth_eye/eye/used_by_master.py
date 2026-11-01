# WARP2/projects/behemoth_eye/eye/used_by_master.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/used_by_master.py
#  Used by   : eye/warp_eye.py (WarpEye.train_pending).
#  Uses      : (stdlib) nothing beyond builtins.
#  Description:
#    Which networks the master has used. A concept pair that fired in a
#    cascade whose conclusion the master was then taught on was USED by the
#    master. Each one used is owed a retrain on its own kept examples: the
#    next training turn trains it even when its pace says it is not due yet,
#    and then the debt is paid. How many times each was used, and how many
#    retrains it got, is kept so it can be read.
#  User intention (Andrew, muse-468, 2026-10-23 ~23:02 CDT): "when the master
#    uses the subnetwork, of any kind it should retrain that network. That way
#    it doesn't it doesn't do weird shit". BUILD_LOG 590.
# ============================================================================
"""The networks the master used, and the retrain each is owed."""
from __future__ import annotations


class UsedByMaster:
    """Per concept: times used by the master, retrains owed, retrains given."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: brought back as saved; nothing saved is an empty record."""
        self.rows: dict = {str(k): dict(v) for k, v in (kept or {}).items()}

    def saw(self, seen) -> list:
        """Intention: every pair that fired in `seen`'s cascade is used once more and owed a retrain."""
        fired = []
        for cycle in getattr(seen, "cycles", None) or ():
            names = cycle.get("fired", ()) if isinstance(cycle, dict) else (cycle[1] if len(cycle) > 1 else ())
            for name in names:
                if name not in fired:
                    fired.append(str(name))
        for name in fired:
            row = self.rows.setdefault(name, {"used": 0, "owed": 0, "retrained": 0})
            row["used"] += 1
            row["owed"] = 1
        return fired

    def owed(self, names) -> list:
        """Intention: which of `names` are owed a retrain."""
        return [n for n in names if self.rows.get(str(n), {}).get("owed")]

    def paid(self, name: str) -> None:
        """Intention: the retrain was given; nothing more is owed until it is used again."""
        row = self.rows.get(str(name))
        if row is not None and row.get("owed"):
            row["owed"] = 0
            row["retrained"] = int(row.get("retrained", 0)) + 1

    def kept(self) -> dict:
        """Intention: plain values to save."""
        return {k: dict(v) for k, v in self.rows.items()}
