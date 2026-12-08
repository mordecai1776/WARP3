# WARP3/projects/behemoth_eye/eye/used_by_master.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/used_by_master.py
#  Used by   : eye/warp_eye.py (WarpEye.train_pending).
#  Uses      : (stdlib) json, time, pathlib.
#  Description:
#    Which networks the master has used. A concept pair that fired in a
#    cascade whose conclusion the master was then taught on was USED by the
#    master. Each one used is owed a retrain on its own kept examples: the
#    next training turn trains it even when its pace says it is not due yet,
#    and then the debt is paid. How many times each was used, and how many
#    retrains it got, is kept so it can be read. Each retrain given is also
#    written as its own line (retrain_payments.jsonl): which concept, by
#    which path, how long it took, and how many were owed after it, so a
#    turn's payments can be read one by one, not only as a total.
#    (muse-2549 / Codex 646, 2026-11-27: the 12 payments of train_eye 21774
#    could not be joined to their categories or times; BUILD_LOG 2325.)
#    Each line also says the debt before and after it, the one paid, and,
#    when the caller knows them, how many examples the retrain used and how
#    many of those were kept before it - so a retrain on nothing new is
#    proved by its own receipt (Codex 795 via muse-3148; BUILD_LOG 2668).
#  User intention (Andrew, muse-468, 2026-10-23 ~23:02 CDT): "when the master
#    uses the subnetwork, of any kind it should retrain that network. That way
#    it doesn't it doesn't do weird shit". BUILD_LOG 590.
# ============================================================================
"""The networks the master used, and the retrain each is owed."""
from __future__ import annotations

import json
import time
from pathlib import Path

PAYMENTS_FILE = "retrain_payments.jsonl"


class UsedByMaster:
    """Per concept: times used by the master, retrains owed, retrains given."""

    def __init__(self, kept: dict | None = None, ledger: Path | str | None = None) -> None:
        """Intention: brought back as saved; nothing saved is an empty record. `ledger`, when given, is the file
        each retrain given is written to as its own line (BUILD_LOG 2325)."""
        self.rows: dict = {str(k): dict(v) for k, v in (kept or {}).items()}
        self.ledger = Path(ledger) if ledger else None
        self._paying: tuple | None = None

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

    def rename(self, old: str, new: str) -> None:
        """Intention (BUILD_LOG 2806): a pair that is renamed (a hidden pair named) keeps its use and its debt under
        its new name, so an owed retrain is not left on a name no pair has. Two rows that meet are added together;
        owed if either was."""
        row = self.rows.pop(str(old), None)
        if row is None or str(old) == str(new):
            if row is not None:
                self.rows[str(old)] = row
            return
        have = self.rows.setdefault(str(new), {"used": 0, "owed": 0, "retrained": 0})
        have["used"] = int(have.get("used", 0)) + int(row.get("used", 0))
        have["retrained"] = int(have.get("retrained", 0)) + int(row.get("retrained", 0))
        have["owed"] = 1 if (have.get("owed") or row.get("owed")) else 0

    def owed(self, names) -> list:
        """Intention: which of `names` are owed a retrain."""
        return [n for n in names if self.rows.get(str(n), {}).get("owed")]

    def paid(self, name: str, path: str = "", seconds: float | None = None,
             inputs: int | None = None, kept_before: int | None = None) -> bool:
        """Intention: the retrain was given; nothing more is owed until it is used again. Says whether a debt was
        paid; a paid one is written to the ledger with the path that paid it and the seconds it took (given here,
        or by the `paying` block around the call). `inputs` is how many examples the retrain used and `kept_before`
        how many of them the part had kept before this turn (BUILD_LOG 2668); unknown ones are written as null."""
        if self._paying is not None and not path:
            path, seconds = self._paying[0], time.monotonic() - self._paying[1]
        if self._paying is not None and len(self._paying) > 2:
            # Intention (BUILD_LOG 2673): the block may carry the receipt's counts, so the call itself stays
            # `paid(concept)` as Andrew's design test reads it; counts given to the call win.
            inputs = self._paying[2] if inputs is None else inputs
            kept_before = self._paying[3] if kept_before is None else kept_before
        row = self.rows.get(str(name))
        if row is None or not row.get("owed"):
            return False
        owed_before = self._owed_count()
        row["owed"] = 0
        row["retrained"] = int(row.get("retrained", 0)) + 1
        self._write_payment(str(name), row, path, seconds, owed_before, inputs, kept_before)
        return True

    def _owed_count(self) -> int:
        """Intention: how many concepts owe a retrain right now."""
        return sum(1 for r in self.rows.values() if r.get("owed"))

    def paying(self, path: str, began: float, inputs: int | None = None,
               kept_before: int | None = None) -> "_Paying":
        """Intention (BUILD_LOG 2325): a block whose `paid` calls are written as paid by `path`, timed from `began`
        (a time.monotonic() reading). (BUILD_LOG 2673): it may also carry the retrain's examples used and kept
        before, which its `paid` calls write when they give none themselves."""
        return _Paying(self, str(path), float(began), inputs, kept_before)

    def _write_payment(self, name: str, row: dict, path: str, seconds: float | None, owed_before: int | None = None,
                       inputs: int | None = None, kept_before: int | None = None) -> None:
        """Intention (Codex 646, 2026-11-27): one line per payment - concept, path, seconds, its counts, and the
        owed total after it (the net debt kept apart from the payments). A write that fails is said, never raised:
        the retrain itself already happened. (Codex 795, BUILD_LOG 2668): also the owed total before it, the debt
        paid (1), the examples used and how many were kept before, and how many were new (null when unknown)."""
        if self.ledger is None:
            return
        line = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "concept": name, "path": str(path or ""),
                "seconds": None if seconds is None else round(float(seconds), 3),
                "used": int(row.get("used", 0)), "retrained": int(row.get("retrained", 0)),
                "owed_after": self._owed_count(), "owed_before": owed_before, "paid": 1,
                "inputs": None if inputs is None else int(inputs),
                "inputs_kept_before": None if kept_before is None else int(kept_before),
                "inputs_new": None if inputs is None or kept_before is None else max(0, int(inputs) - int(kept_before))}
        try:
            self.ledger.parent.mkdir(parents=True, exist_ok=True)
            with self.ledger.open("a", encoding="utf-8") as out:
                out.write(json.dumps(line, sort_keys=True) + "\n")
        except OSError as exc:
            from warp2.record.swallowed import noted
            noted("behemoth_eye/eye/used_by_master.py:UsedByMaster._write_payment", exc)

    def kept(self) -> dict:
        """Intention: plain values to save."""
        return {k: dict(v) for k, v in self.rows.items()}


class _Paying:
    """Intention (BUILD_LOG 2325): while open, the book's payments name this path and time; closed, they do not."""

    def __init__(self, book: UsedByMaster, path: str, began: float,
                 inputs: int | None = None, kept_before: int | None = None) -> None:
        """Intention: which book, which path, from when, and (BUILD_LOG 2673) the receipt's counts if known."""
        self.book, self.path, self.began = book, path, began
        self.inputs, self.kept_before = inputs, kept_before

    def __enter__(self) -> "_Paying":
        """Intention: the payments inside are this path's."""
        self.book._paying = (self.path, self.began, self.inputs, self.kept_before)
        return self

    def __exit__(self, *exc) -> None:
        """Intention: and only those; nothing else is held back by it."""
        self.book._paying = None
