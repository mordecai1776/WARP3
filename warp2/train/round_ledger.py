# WARP3/warp2/train/round_ledger.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/round_ledger.py
#  Used by   : warp2/train/runner.py (writes each round and its outcome),
#              warp2/train/learned_weight.py (reads them back to teach),
#              warp2/train/lost_rounds.py (finds rounds that started and never
#              ended, and writes how each was finished).
#  Uses      : warp2/util.py; stdlib json.
#  Description:
#    For every training round: what each example looked like to the weigher,
#    the weight it was given, which arm the round was in, and later whether
#    the round graduated the model. The weigher is taught from this.
#  User intention (Andrew, 2026-09-13):
#    "it would have been trained on all of the times that anything has tried
#    to create an image and what it scored" — the same, for code rounds.
#    Kept as a file under state/, not as store facts: dozens of example rows a
#    round at about 51 ms per store append would be seconds of writing for a
#    record only the weigher reads.
#    2026-09-25: "change it make it right". A round the warp stopped in the
#    middle of is found again and finished, or written down as lost.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.util import now_iso


class RoundLedger:
    """One line per round started, one per round ended.

    Intention: append only. A round that crashes has a start and no end, and
    teaches nothing, because nothing is known about how it went.
    """

    def __init__(self, state_dir) -> None:
        """Intention: one ledger per state folder."""
        self.path = Path(state_dir) / "training" / "round_ledger.jsonl"

    def started(self, skill: str, round_no: int, model: str, arm: str,
                items: list, weights: list) -> None:
        """Intention: the items and weights exactly as the round used them."""
        self._add({"event": "started", "skill": skill, "round": int(round_no),
                   "model": model, "arm": arm, "items": items,
                   "weights": [round(float(w), 4) for w in weights]})

    def ended(self, skill: str, round_no: int, promotion: str, checked: dict | None = None,
              started_at: str = "", said: str = "") -> None:
        """Intention: graduation is the outcome — "only when it can do the work" —
        and `checked` is how far it got: its pass rate against where it started.
        `started_at` names the one start this ends, when it is not the latest
        (a round finished after the warp stopped); `said` is how it was ended."""
        row = {"event": "ended", "skill": skill, "round": int(round_no), "promotion": str(promotion)}
        if checked:
            row["checked"] = checked
        if started_at:
            row["started_at"] = str(started_at)
        if said:
            row["said"] = str(said)
        self._add(row)

    def lost(self, skill: str, round_no: int, started_at: str, why: str) -> None:
        """Intention: A ROUND THAT LEFT NOTHING IS WRITTEN DOWN AS LOST, never
        dropped in silence. It teaches nothing — nothing is known about how it
        would have gone — so `lessons` does not read it."""
        self._add({"event": "lost", "skill": skill, "round": int(round_no),
                   "started_at": str(started_at), "why": str(why)})

    def unfinished(self, skill: str) -> list:
        """The starts of this skill that nothing ended, oldest first.

        Intention: ONLY SINCE THE LAST ROUND THAT ENDED ON ITS OWN. That round
        decided where training stood; a start before it is not comparable to
        anything now. An ended row without `started_at` ends the latest start
        of its round; one with `started_at`, or a lost row, ends that start.
        """
        open_ = []
        for row in self._rows():
            if row.get("skill") != skill:
                continue
            event = row.get("event")
            if event == "started":
                open_.append(row)
            elif event == "ended" and not row.get("started_at"):
                open_ = []
            elif event in ("ended", "lost"):
                open_ = [one for one in open_ if one.get("at") != row.get("started_at")]
        return open_

    def lessons(self) -> list:
        """Every (item, worth) pair a finished round can teach.

        Intention: worth is 1 for a round that graduated and 0 for one that
        did not, and ONLY THE ITEMS THE ROUND LEANED ON ARE CREDITED — those
        given at least the average weight. An item the round barely counted
        did not decide how it went. Both arms teach: in a placebo round the
        weights were moved off their own items, so the items leaned on are
        chance, and that contrast is what lets the weigher tell weight that
        helped from weight that just came along.
        """
        return [(item, worth, model) for _, item, worth, model in self.lessons_keyed()]

    def lessons_keyed(self) -> list:
        """The same lessons, each with a key naming where it came from ("skill|round|place").

        Intention (2026-10-02): the key lets the weigher tell which lessons it
        was already taught, so it is taught only the new ones.
        """
        started, ended = {}, {}
        for row in self._rows():
            key = (row.get("skill"), row.get("round"))
            (started if row.get("event") == "started" else ended)[key] = row
        out = []
        for key, row in started.items():
            if key not in ended:
                continue
            worth = self.worth(ended[key])
            weights = row.get("weights") or []
            for at, item in enumerate(row.get("items") or ()):
                if at < len(weights) and float(weights[at]) >= 1.0:
                    out.append((f"{key[0]}|{key[1]}|{at}", item, worth, row.get("model") or ""))
        return out

    @staticmethod
    def worth(ended: dict) -> float:
        """What one finished round is worth as a lesson, 0..1.

        Intention: MEASURED 2026-09-23 — no round had ever graduated, so every
        lesson was worth 0 and the weigher learned nothing from 26 rounds. A
        round the check measured is worth how far it moved past where it
        started (its pass rate less the one it started from), which is smooth
        and is the signal the method comparison needs. Graduation is still 1.
        """
        if ended.get("promotion") == "promoted":
            return 1.0
        checked = ended.get("checked") or {}
        try:
            return max(0.0, min(1.0, float(checked.get("pass_rate")) - float(checked.get("against") or 0.0)))
        except (TypeError, ValueError):
            return 0.0

    def _add(self, row: dict) -> None:
        """Intention: one line, appended."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({**row, "at": now_iso()}, default=str) + "\n")

    def _rows(self) -> list:
        """Intention: a torn last line is skipped, not fatal."""
        if not self.path.is_file():
            return []
        rows = []
        for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
        return rows
