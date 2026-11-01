# WARP2/warp2/progress/training.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/training.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/{files,trend}.py; reads
#              state/training/round_ledger.jsonl (warp2/train/runner.py).
#  Description:
#    Every training round that finished: which skill, its held-out pass rate,
#    what it had to beat, whether it was promoted — and, across rounds, how
#    far each round came from what it had to beat, and which way that runs.
#  User intention (Andrew, 2026-10-16): "I want to know if the entire system's
#    improving as a whole." Training that never promotes is the loudest sign.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.progress import files
from warp2.progress.trend import heat


def _round(row: dict, prev_score: float | None = None) -> dict:
    """Intention: one finished round, plainly; a number nobody measured stays None, and deltas track improvement over previous."""
    checked = row.get("checked") or {}
    passed = checked.get("pass_rate")
    against = checked.get("against")
    has_pass = type(passed) in (int, float)
    has_against = type(against) in (int, float)
    measured = has_pass and has_against
    score = round(float(passed), 4) if has_pass else None
    baseline = prev_score if prev_score is not None else (float(against) if has_against else None)
    delta = round(score - float(baseline), 4) if (score is not None and baseline is not None) else None
    return {"at": str(row.get("at") or ""), "skill": str(row.get("skill") or ""),
            "round": row.get("round"), "pass_rate": passed if measured else None,
            "against": against if measured else None,
            "margin": round(float(passed) - float(against), 4) if measured else None,
            "score": score if measured else None,
            "previous_score": round(float(baseline), 4) if (measured and baseline is not None) else None,
            "delta": delta if measured else None,
            "promoted": str(row.get("promotion") or "") == "promoted"}


def finished_rounds(path) -> list:
    """Intention: only the finished rounds of the ledger, each with its score, previous score, and delta."""
    out = []
    last_by_skill: dict[str, float] = {}
    for r in files.each_row(path):
        if r.get("event") != "ended":
            continue
        skill = str(r.get("skill") or "")
        item = _round(r, prev_score=last_by_skill.get(skill))
        if item["score"] is not None:
            last_by_skill[skill] = float(item["score"])
        out.append(item)
    return out


class TrainingRounds:
    """The finished training rounds, their temperature deltas, and which way they are going."""

    def __init__(self, state) -> None:
        """Intention: where the round ledger is."""
        self.path = Path(state) / "training" / "round_ledger.jsonl"

    def read(self) -> dict:
        """Intention: every finished round, the latest score/previous_score/delta, and the temperature slope over the newest twenty."""
        ended = files.derived(self.path, "finished_rounds", finished_rounds) or []
        margins = [r["margin"] for r in ended if r["margin"] is not None]
        measured_rows = [r for r in ended if r.get("score") is not None]
        scores = [float(r["score"]) for r in measured_rows]
        deltas = [float(r["delta"]) for r in measured_rows if r.get("delta") is not None]
        last_measured = measured_rows[-1] if measured_rows else {}
        score_heat = heat(scores[-20:])
        margin_heat = heat(margins[-20:])
        return {"rounds": ended, "total": len(ended),
                "measured": len(margins),
                "promoted": sum(1 for r in ended if r["promoted"]),
                "improved": sum(1 for d in deltas if d > 0.0),
                "score": last_measured.get("score"),
                "previous_score": last_measured.get("previous_score"),
                "delta": last_measured.get("delta"),
                "slope": score_heat if score_heat is not None else margin_heat,
                "last_at": ended[-1]["at"] if ended else "",
                "margin_heat": margin_heat}
