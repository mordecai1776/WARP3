# WARP2/warp2/progress/decisions.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/decisions.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/files.py; reads state/decisions/<point>.jsonl
#              (warp2/decide/ledger.py — every question a decision point was
#              asked, and what really happened).
#  Description:
#    Every decision point (the action models that never read text): how often
#    it was asked, how often what really happened came back, and — over the
#    newest settled cases — how often the fixed rule's pick and the action
#    model's pick were right. When the model is right more often than the
#    rule, it is on its way to taking over (warp2/decide/standing.py decides).
#  User intention (Andrew, 2026-09-18): "a system to make and use action
#    models that never use text"; 2026-10-16: self-improvement should improve
#    those systems — this is where a person sees whether they are.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.progress import files

# Intention: how many of the newest settled cases are scored — recent enough
# to show where a point stands now, many enough not to swing on one case.
NEWEST = 200


def _pick(choices) -> str | None:
    """Intention: the choice given the most weight, or None when nothing was given."""
    if not isinstance(choices, dict) or not choices:
        return None
    best = max(choices.items(), key=lambda kv: float(kv[1]) if type(kv[1]) in (int, float) else -1.0)
    return str(best[0])


def _model_pick(row: dict) -> str | None:
    """Intention: the action model's pick, calibrated when it was calibrated."""
    model = row.get("model") or {}
    return _pick(model.get("calibrated") or model.get("raw"))


class DecisionPoint:
    """One decision point's record."""

    def __init__(self, path: Path) -> None:
        """Intention: the point's ledger; its name is the file's."""
        self.path = Path(path)
        self.name = self.path.stem

    def read(self) -> dict:
        """Intention: asked, settled, and the rule's and the model's right share over the newest settled cases."""
        return files.derived(self.path, "decision_point", scored) or scored(self.path)


def scored(path) -> dict:
    """Intention: one decision ledger streamed and scored — only the questions and outcomes needed are kept."""
    asked, settled = {}, []
    for row in files.each_row(path):
        if row.get("event") == "asked" and row.get("id"):
            asked[str(row["id"])] = row
        elif row.get("event") == "settled" and row.get("id"):
            settled.append(row)
    recent = [s for s in settled if str(s["id"]) in asked][-NEWEST:]
    rule_right = model_right = model_seen = 0
    for s in recent:
        question, outcome = asked[str(s["id"])], str(s.get("outcome"))
        rule_right += 1 if _pick(question.get("rule")) == outcome else 0
        pick = _model_pick(question)
        if pick is not None:
            model_seen += 1
            model_right += 1 if pick == outcome else 0
    return {"point": Path(path).stem, "asked": len(asked), "settled": len(settled),
            "scored": len(recent),
            "rule_right": round(rule_right / len(recent), 4) if recent else None,
            "model_right": round(model_right / model_seen, 4) if model_seen else None,
            "last_at": str((settled[-1] if settled else {}).get("at") or "")}


class DecisionPoints:
    """Every decision point there is."""

    def __init__(self, state) -> None:
        """Intention: the folder the decision ledgers live in."""
        self.folder = Path(state) / "decisions"

    def read(self) -> dict:
        """Intention: one line per point, the most asked first."""
        points = [DecisionPoint(p).read() for p in sorted(self.folder.glob("*.jsonl"))] if self.folder.is_dir() else []
        points.sort(key=lambda p: (-p["asked"], p["point"]))
        return {"points": points}
