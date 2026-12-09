# WARP3/projects/behemoth_eye/eye/use_looks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/use_looks.py
#  Used by   : eye/eye.py (Eye.use_looks - Eye.see holds the look's candidates, Eye._renamed renames);
#              eye/lesson_look.py (MasterTaught.teach - keeps them when the master is taught on the look);
#              eye/keeping.py (kept saves it, restored gives it back);
#              warp2/work/side/eye.py (EyeStep._retrain_owed_held pays OwedLooked; _birth_rows_said counts it);
#              eye/tests/test_looks_kept_at_master_use.py.
#  Uses      : torch; eye/hidden_birth.py (_compact); eye/subnetwork_hold.py (SubnetworkHold);
#              (stdlib) time.
#  Description:
#    THE LOOKS A PAIR FIRED ON ARE KEPT WHEN THE MASTER USES IT, AND IT IS RETRAINED FROM THEM. Read on 2026-12-08
#    (BUILD_LOG 2812, Muse 3373/3375): used_by_master.json keeps only counts, so a hidden pair the master used, born
#    before its birth rows were kept (2799), had nothing to be retrained on - 11 owed hidden pairs no path reached.
#    Here, for a pair with no birth rows (hidden or synthetic), each look's cascade hands over the pair's OWN inputs
#    (the rows it read and fired on: what it is) and rows from the same cascade it did not fire on (what it is
#    not, as many as it fired on). They are kept only when the master is then taught on that look, compact; every
#    used look is kept, none replaced (everything is kept), and no count is set by hand. The owed pair is retrained
#    from all its kept looks of the width it reads now (OwedLooked), in a share of the turn, and its debt paid.
#    The pair's own inputs, not the master's row: a pair can only learn from what it read (Muse 3375).
#  User intention (Andrew, muse-468, 2026-10-23): "when the master uses the subnetwork, of any kind it should
#    retrain that network. That way it doesn't do weird shit."; (muse-503) everything is kept; (muse-510) a compact
#    record satisfies that.
# ============================================================================
"""A pair's own looks, kept when the master uses it, and the owed retrain paid from them."""
from __future__ import annotations

import time

import torch

from .hidden_birth import _compact

# Intention: the kinds whose only record can be this book - a named concept has its raw retrain, a held pair its
# token pieces.
KINDS = ("hidden", "synthetic")


class UseLooks:
    """Intention: per pair, the rows of every look the master used it on (is, and as many is not), in order."""

    def __init__(self) -> None:
        """Intention: none kept and none waiting yet."""
        self.rows: dict = {}
        self.waiting: tuple = ("", {})

    @staticmethod
    def wanted(eye, name: str) -> bool:
        """Intention: a pair of a kept kind that no birth-row book has rows for."""
        pair = eye.concepts.pairs.get(name)
        if pair is None or getattr(pair, "kind", None) not in KINDS:
            return False
        return not any(name in (getattr(getattr(eye, book, None), "rows", None) or {})
                       for book in ("hidden_birth", "synthetic_birth"))

    def hold(self, eye, piece: str, run) -> None:
        """Intention: the look's candidates, held until the master is taught on it (or the next look replaces them):
        for each wanted pair that fired, its own rows (fired on) and as many of the cascade's other kept rows (not
        fired on) - balanced, so neither answer outweighs the other when it is taught again (BUILD_LOG 2813)."""
        rows = getattr(run, "rows", None) or {}
        held = {}
        for name, keys in (getattr(run, "fired_on", None) or {}).items():
            if not self.wanted(eye, name):
                continue
            mine = [rows[k] for k in sorted(keys) if k in rows]
            others = [rows[k] for k in sorted(rows) if k not in keys][:len(mine)]
            if mine:
                held[name] = (_compact(torch.stack(mine)),
                              _compact(torch.stack(others)) if others else torch.empty(0))
        self.waiting = (str(piece), held)

    def keep_used(self, piece: str, fired) -> list:
        """Intention: the master was taught on `piece`; each pair that fired there adds its held looks to the ones
        it keeps. Which pairs kept looks."""
        at, held = self.waiting
        self.waiting = ("", {})
        if at != str(piece):
            return []
        kept = []
        for name in fired:
            if name not in held:
                continue
            mine, others = held[name]
            self.rows.setdefault(name, []).append({"is": mine, "is_not": others})
            kept.append(name)
        return kept

    def rename(self, old: str, new: str) -> None:
        """Intention: a pair that is named keeps its looks under its new name."""
        if old in self.rows and old != new:
            self.rows.setdefault(new, []).extend(self.rows.pop(old))

    def teaching(self, name: str):
        """Intention: (inputs, labels) to teach `name` again from its kept looks, as float - every look as wide as the
        newest (an older width is kept, not taught); None when none."""
        looks = [k for k in self.rows.get(name) or [] if len(k["is"])]
        if not looks:
            return None
        width = looks[-1]["is"].shape[1:]
        parts, labels = [], []
        for look in looks:
            for key, label in (("is", True), ("is_not", False)):
                if len(look[key]) and look[key].shape[1:] == width:
                    parts.append(look[key].float())
                    labels += [label] * len(look[key])
        return torch.cat(parts), labels

    def count(self) -> dict:
        """Intention: how much is kept - pairs and rows - for the train_eye receipt."""
        return {"pairs": len(self.rows), "looks": sum(len(k) for k in self.rows.values()),
                "rows": sum(len(r["is"]) + len(r["is_not"]) for k in self.rows.values() for r in k)}

    def kept(self) -> dict:
        """Intention: the rows for the Eye's save (the waiting look is the moment, not kept)."""
        return {n: [dict(r) for r in k] for n, k in self.rows.items()}

    def restore(self, saved) -> None:
        """Intention: the rows back from a save; a save from before this kept none."""
        self.rows = {n: [{"is": r.get("is", torch.empty(0)), "is_not": r.get("is_not", torch.empty(0))} for r in k]
                     for n, k in (saved or {}).items()}


class OwedLooked:
    """Intention: the owed pairs with kept looks, retrained from them and paid, as many as the seconds hold."""

    def __init__(self, eye) -> None:
        """Intention: the Eye whose pairs are owed."""
        self.eye = eye

    def pay(self, seconds: float) -> list:
        """Intention: least retrained first (most used among equals, as OwedHeld); the first always, then one more
        only while what is left holds the longest one so far. Each taught until it answers its looks (Eye._settle,
        which stops at the turn's end). What each said, in order."""
        from .owed_held import OwedHeld
        from .subnetwork_hold import SubnetworkHold
        used = getattr(self.eye, "used_by_master", None)
        book = getattr(self.eye, "use_looks", None)
        if used is None or book is None:
            return []
        names = [n for n in used.owed(list(book.rows)) if n in self.eye.concepts.pairs]
        began, longest, paid = time.monotonic(), 0.0, []
        for name in OwedHeld.waiting_longest(used, names):
            left = float(seconds) - (time.monotonic() - began)
            if paid and left < max(longest, 1e-6):
                break
            taught = book.teaching(name)
            if taught is None:
                continue
            inputs, labels = taught
            pair = self.eye.concepts.pairs[name]
            # Intention: the rows go where the pair's weights are (kept on the CPU, compact).
            weights = next(iter(getattr(pair.pair, "parameters", lambda: iter(()))()), None)
            inputs = inputs.to(weights.device) if weights is not None else inputs
            start = time.monotonic()
            with SubnetworkHold(self.eye, name):
                steps = self.eye._settle(pair, inputs, labels)
            spent = time.monotonic() - start
            longest = max(longest, spent)
            used.paid(name, path="looked", seconds=spent, inputs=len(labels))
            paid.append({"concept": name, "rows": len(labels), "steps": int(steps), "seconds_used": round(spent, 3)})
        return paid
