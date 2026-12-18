# WARP3/warp2/nexus/coins.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/coins.py
#  Used by   : warp2/nexus/tests/; the work lane between machines (asking
#              another machine for work) is its coming caller — receipt and
#              sign_as, and the balances internal, external and between, are
#              declared doors until it is built.
#  Uses      : warp2/nexus/family.py (standing_of, signed_bytes, verified),
#              warp2/nexus/control.py (serves), warp2/util.py; stdlib json.
#  Description:
#    The coin record (state/nexus/coins.jsonl, append only). Every piece of
#    work one machine did for another is written down with both certificates,
#    the seconds it took and the score the asker gave it on its own data,
#    signed by the doer (I did this) and by the asker (I graded it). Its
#    coins are the graded seconds: seconds taken times the score given, both
#    measured, nothing set. Two kinds, never mixed:
#    - internal coins, for work inside one family: the doer machine is owed
#      them by the asking machine, within the family only — its track record
#      of what it did for the family. They never leave the family and never
#      count as external coins, so the family never pays itself.
#    - external coins, for work between families: the doer's family is owed
#      them by the asker's family. They are a debt between those two families
#      only and are never handed on: the only way to be paid back is work the
#      debtor family does for you. So a family that bills a second family of
#      its own gets coins nobody else will ever honour — useless by design;
#      the only external coins worth having are owed by a real other family
#      for work it asked for and graded on its own data. Every external coin
#      is one family's credit and another's debt, so they always add up to
#      nothing: no coin is made without work done for someone else.
#    Balances are read from the record: what one family and another owe each
#    other (between), a family's whole external standing, and a machine's
#    internal balance inside its family.
#  User intention (Andrew, 2026-11-04 00:01): "we don't have the system pay
#    itself for what it has done for itself ... all within the same family it
#    dose not produce coins and just dose so between nexus families." 00:03:
#    "Basically we need internal coins and external coins". 00:31: "It should
#    be useless be design and incentives to where if they did they would get
#    nothing from it without the work."
# ============================================================================
"""Work done between machines, recorded; internal coins inside a family, external coins between families."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.nexus.control import serves
from warp2.nexus.family import signed_bytes, standing_of, verified

# Intention: the label a work receipt's signatures begin with.
LABEL = b"warp-work-receipt-v1\n"
# Intention: the two kinds of coin, which are never added together.
INTERNAL, EXTERNAL = "internal", "external"


def receipt(job: str, asker_certificate: dict, doer_certificate: dict, seconds: float, score: float) -> dict:
    """Intention: the words of one piece of work — what, for whom, by whom, how long, how good — before anyone signs."""
    return {"job": str(job), "asker": asker_certificate, "doer": doer_certificate,
            "seconds": round(float(seconds), 3), "score": round(min(1.0, max(0.0, float(score))), 6)}


def sign_as(note: dict, private_key, field: str) -> dict:
    """Intention: the receipt with one more signature on it — "sig_doer" or "sig_asker"."""
    return dict(note, **{field: private_key.sign(signed_bytes(LABEL, note)).hex()})


class CoinRecord:
    """The append-only record of work between machines: internal coins inside a family, external coins between families."""

    def __init__(self, state) -> None:
        """Intention: the record in state/nexus/coins.jsonl."""
        self.path = Path(state) / "nexus" / "coins.jsonl"

    def settle(self, signed: dict) -> dict:
        """One signed receipt checked and written down; what it made.

        Intention: both certificates must be their families' own, the doer
        must have signed with its key and the asker with its, and the doer
        must be one that serves the asker; then the graded seconds are
        internal coins between two machines of one family, or external coins
        between two families.
        """
        asker, doer = standing_of(signed.get("asker")), standing_of(signed.get("doer"))
        if asker is None or doer is None:
            return {"settled": False, "why": "a certificate is not its family's"}
        if not verified(doer.key, LABEL, signed, "sig_doer") or not verified(asker.key, LABEL, signed, "sig_asker"):
            return {"settled": False, "why": "not signed by both machines"}
        if not serves(doer, asker):
            return {"settled": False, "why": "this machine does not serve that one at these levels"}
        if any(row.get("job") == signed.get("job") for row in self.rows()):
            return {"settled": False, "why": "this job is already written down"}
        same = asker.family == doer.family
        coins = round(float(signed["seconds"]) * float(signed["score"]), 6)
        kind = INTERNAL if same else EXTERNAL
        row = dict(signed, coins=coins, kind=kind, family=doer.family if same else None,
                   owed_to=doer.machine if same else doer.family, owed_by=asker.machine if same else asker.family)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, sort_keys=True) + "\n")
        return {"settled": True, "coins": coins, "kind": kind}

    def rows(self) -> list:
        """Intention: every piece of work written down, oldest first."""
        try:
            return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError):
            return []

    def _balance(self, kind: str, who: str, family: str | None) -> float:
        """Intention: what one party is owed less what it owes, in one kind of coin only."""
        total = 0.0
        for row in self.rows():
            if row.get("kind") != kind or (family is not None and row.get("family") != family):
                continue
            if row.get("owed_to") == who:
                total += float(row.get("coins", 0))
            if row.get("owed_by") == who:
                total -= float(row.get("coins", 0))
        return round(total, 6)

    def external(self, family: str) -> float:
        """Intention: a family's whole external standing, read only — the coins themselves are only ever between two families."""
        return self._balance(EXTERNAL, family, None)

    def between(self, family: str, other: str) -> float:
        """What the other family owes this one, less what this one owes it — the only place external coins can be paid back.

        Intention: an external coin is never handed on, so work the other
        family does for this one pays it down and nothing else does; coins a
        family is owed by a family of its own buy nothing from anyone else.
        """
        total = 0.0
        for row in self.rows():
            if row.get("kind") != EXTERNAL:
                continue
            if row.get("owed_to") == family and row.get("owed_by") == other:
                total += float(row.get("coins", 0))
            if row.get("owed_to") == other and row.get("owed_by") == family:
                total -= float(row.get("coins", 0))
        return round(total, 6)

    def internal(self, family: str, machine: str) -> float:
        """Intention: one machine's internal coins inside its family — never counted outside it."""
        return self._balance(INTERNAL, machine, family)
