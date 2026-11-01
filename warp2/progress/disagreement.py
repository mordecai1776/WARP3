# WARP2/warp2/progress/disagreement.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/disagreement.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/{files,trend}.py; reads state/training/outputs.jsonl
#              (the "judged:<level>" lines warp2/make/judges.py writes, whose
#              "by" holds every judge's own score on that answer).
#  Description:
#    How much the judges disagree with each other, measured next to the
#    temperatures. For every judged answer with two or more judge scores,
#    each judge's vote is "right" when its score is above one half (the
#    judges' own PASS). For each pair of judges: how often they voted
#    differently. For each judge: how often its vote went against the
#    panel's weighted verdict. And the C-bound of Germain et al. (2015,
#    "Risk bounds for the majority vote", arXiv:1503.08329):
#      1 - (1 - 2*e)^2 / (1 - 2*d)
#    with e the mean vote error and d the disagreement of two judges drawn
#    at random (a judge drawn twice agrees with itself). Here e is read
#    against the panel's own verdict, not against the truth, which nobody
#    knows yet — so it is a reading of how the panel hangs together, not a
#    proven bound. MEASUREMENT ONLY: nothing steers on it.
#  User intention (Andrew, 2026-10-18, approving muse-40 #4): pairwise
#    disagreement next to the temperatures, as measurement only — "let's
#    just get something in there to begin with".
# ============================================================================
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import re

from warp2.progress import files
from warp2.progress.trend import heat

# Intention: the judges' own line between a "right" and a "wrong" vote (warp2/make/judges.py PASS).
PASS = 0.5
# Intention: the most pairs and judges shown; the rest are still counted in the panel means.
MOST_SHOWN = 30
# Intention: when an older judged line has no explicit `target`, a repo path inside `about` is the join key.
_PATH_RE = re.compile(r"((?:projects|warp2|state)/[A-Za-z0-9_./-]+)")


class JudgeDisagreement:
    """How far the make-cycle judges disagree, pair by pair, as a panel, and against later gate/test reality."""

    def __init__(self, state) -> None:
        """Intention: where the judged answers are."""
        self.path = Path(state) / "training" / "outputs.jsonl"

    def read(self) -> dict:
        """Intention: the counts worked out once per change of the file, and the heat of the daily disagreement."""
        held = files.derived(self.path, "judge_disagreement", tally)
        if not held:
            return {"answers": 0, "pairs": [], "judges": [], "mean_disagreement": None,
                    "mean_off_verdict": None, "c_bound": None, "days": [], "disagreement_heat": None,
                    "paired": 0, "unpaired": 0, "unpaired_share": None,
                    "verdict_off_reality": None, "mean_off_reality": None,
                    "c_bound_reality": None, "reality_judges": []}
        return {**held, "disagreement_heat": heat([d["disagreement"] for d in held["days"][-10:]])}


def target_of(row: dict) -> str:
    """The file or item id this row is about, so a vote can be joined to a gate or test outcome."""
    target = str(row.get("target") or "").strip()
    if target:
        return target
    about = str(row.get("about") or "").strip()
    match = _PATH_RE.search(about)
    return match.group(1).rstrip(".,:;)") if match else about


def _is_reality(row: dict) -> bool:
    """Whether a graded row is an independent code-run reality outcome (gate, test or check), not a judge vote."""
    if row.get("e") != "graded" or not isinstance(row.get("passed"), bool):
        return False
    kind = str(row.get("kind") or "")
    how = str(row.get("how") or "")
    if kind.startswith(("judged:", "judge:")) or how == "judges" or how.startswith("judge"):
        return False
    return bool(target_of(row))


def votes_of(row: dict) -> dict:
    """Each judge's vote on one judged answer: True for right, False for wrong.

    Intention: a score that is not a number was not a vote, so it is left out
    rather than counted as wrong.
    """
    out = {}
    for model, score in (row.get("by") or {}).items():
        if type(score) in (int, float):
            out[str(model)] = float(score) > PASS
    return out


def c_bound(error: float | None, disagreement: float | None) -> float | None:
    """The C-bound on the majority vote's error, or None where it says nothing.

    Intention: Germain et al. (2015) — the vote is safe when the judges are
    each decent AND disagree. It is only defined while the mean error is
    below one half and the disagreement below one half.
    """
    if error is None or disagreement is None or error >= 0.5 or disagreement >= 0.5:
        return None
    return round(1.0 - (1.0 - 2.0 * error) ** 2 / (1.0 - 2.0 * disagreement), 4)


class _Tally:
    """The running counts while the file is streamed."""

    def __init__(self) -> None:
        """Intention: nothing counted yet."""
        self.pairs: dict = {}
        self.judges: dict = {}
        self.days: dict = {}
        self.answers = 0
        self.panel_disagreement = 0.0
        self.panel_error = 0.0
        self.judged_rows: list = []
        self.reality_by_target: dict = {}

    def add(self, row: dict, index: int = 0) -> None:
        """Intention: one judged answer with at least two votes counted into every pair, judge and day."""
        votes = votes_of(row)
        if len(votes) < 2:
            return
        verdict = bool(row.get("passed"))
        m = len(votes)
        differ = 0
        for a, b in combinations(sorted(votes), 2):
            held = self.pairs.setdefault((a, b), [0, 0])
            held[0] += 1
            apart = votes[a] != votes[b]
            held[1] += 1 if apart else 0
            differ += 1 if apart else 0
        wrong = 0
        for model, vote in votes.items():
            held = self.judges.setdefault(model, [0, 0])
            held[0] += 1
            held[1] += 1 if vote != verdict else 0
            wrong += 1 if vote != verdict else 0
        # Intention: two judges drawn at random, with a judge drawn twice agreeing with itself.
        drawn = 2.0 * differ / float(m * m)
        self.answers += 1
        self.panel_disagreement += drawn
        self.panel_error += wrong / float(m)
        self.judged_rows.append((index, target_of(row), verdict, votes, drawn))
        day = str(row.get("at") or "")[:10]
        if day:
            held = self.days.setdefault(day, [0, 0.0])
            held[0] += 1
            held[1] += drawn

    def add_reality(self, row: dict, index: int = 0) -> None:
        """Intention: a gate, test or check outcome kept by its target so judged votes on it can be paired."""
        target = target_of(row)
        if target:
            self.reality_by_target.setdefault(target, []).append((index, bool(row.get("passed"))))

    def _pair_reality(self) -> dict:
        """Intention: Book 2 (relay claude-31..33 / muse-53..55) — join each panel vote to the first reality
        outcome on its target after it (or the latest before it when a sweep judged an already-gated file),
        leaving unpaired votes visible as their own share.
        """
        paired = 0
        verdict_wrong = 0
        reality_error = 0.0
        reality_disagreement = 0.0
        by_judge: dict = {model: [0, 0, 0] for model in self.judges}
        for idx, target, verdict, votes, drawn in self.judged_rows:
            outcomes = self.reality_by_target.get(target) if target else None
            if not outcomes:
                for model in votes:
                    by_judge.setdefault(model, [0, 0, 0])[2] += 1
                continue
            after = [passed for r_idx, passed in outcomes if r_idx > idx]
            truth = after[0] if after else outcomes[-1][1]
            paired += 1
            if verdict != truth:
                verdict_wrong += 1
            wrong = 0
            for model, vote in votes.items():
                slot = by_judge.setdefault(model, [0, 0, 0])
                slot[0] += 1
                if vote != truth:
                    slot[1] += 1
                    wrong += 1
            reality_error += wrong / float(len(votes))
            reality_disagreement += drawn
        unpaired = self.answers - paired
        r_err = round(reality_error / paired, 4) if paired else None
        r_dis = round(reality_disagreement / paired, 4) if paired else None
        reality_judges = sorted(
            ({"model": model, "paired": p_n, "unpaired": u_n,
              "off_reality": round(p_err / p_n, 4) if p_n else None}
             for model, (p_n, p_err, u_n) in by_judge.items()),
            key=lambda j: (-j["paired"], -j["unpaired"], j["model"]),
        )
        return {
            "paired": paired,
            "unpaired": unpaired,
            "unpaired_share": round(unpaired / self.answers, 4) if self.answers else None,
            "verdict_off_reality": round(verdict_wrong / paired, 4) if paired else None,
            "mean_off_reality": r_err,
            "c_bound_reality": c_bound(r_err, r_dis),
            "reality_judges": reality_judges[:MOST_SHOWN],
        }

    def result(self) -> dict:
        """Intention: the small result kept — busiest pairs and judges first, means over every answer."""
        pairs = sorted(({"a": a, "b": b, "n": n, "disagree": round(k / n, 4)}
                        for (a, b), (n, k) in self.pairs.items()), key=lambda p: (-p["n"], p["a"], p["b"]))
        judges = sorted(({"model": model, "n": n, "off_verdict": round(k / n, 4)}
                         for model, (n, k) in self.judges.items()), key=lambda j: (-j["n"], j["model"]))
        d = round(self.panel_disagreement / self.answers, 4) if self.answers else None
        e = round(self.panel_error / self.answers, 4) if self.answers else None
        days = [{"day": day, "n": n, "disagreement": round(s / n, 4)}
                for day, (n, s) in sorted(self.days.items())]
        return {"answers": self.answers, "pairs": pairs[:MOST_SHOWN], "judges": judges[:MOST_SHOWN],
                "mean_disagreement": d, "mean_off_verdict": e, "c_bound": c_bound(e, d), "days": days,
                **self._pair_reality()}


def tally(path) -> dict:
    """Intention: every judged answer and reality outcome in the file counted as it is streamed."""
    counts = _Tally()
    for index, row in enumerate(files.each_row(path)):
        if row.get("e") == "graded" and str(row.get("kind", "")).startswith("judged:"):
            counts.add(row, index=index)
        elif _is_reality(row):
            counts.add_reality(row, index=index)
    return counts.result()
