# WARP3/warp2/app/parts/model_rows.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/parts/model_rows.py
#  Used by   : warp2/app/pages/improving.py (the "Each model on its own" table);
#              warp2/app/tests/test_each_model_has_its_own_line.py.
#  Uses      : warp2/app/parts/tone.py (pct, number, age), warp2/app/theme.py (the colours).
#  Description:
#    EVERY MODEL ON ITS OWN LINE. The reading the page already has holds four kinds of model, each measured its
#    own way; here each one is one row - what it is, how it is measured, where it stands now, which way it went,
#    and on how much that rests. Nothing is worked out again and nothing is guessed: a model nobody measured
#    shows "—".
#      * the Eye's lesson kinds, the master and the pairs - each learning step's own measured progress
#        (progress["steps"], side_progress.json): its level now where the step says one, its mean progress a turn;
#      * the action models - each decision point's model against its rule (progress["decisions"]);
#      * the trained skill models - each skill of the round ledger: its newest pass rate against its first
#        (progress["training"]["rounds"]).
#    Which step is which kind of model is told by the step's own name, listed here once.
#  User intention (Andrew, 2026-12-15 12:25): "on the gui the did it improve tab lets have it seprate out all the
#    modles and get rid of the passed boundry one" (asked which: the action models, the Eye's lesson kinds, the
#    trained skill models, the master and the pairs - each on its own).
# ============================================================================
"""Each model's own row for the "Is it improving?" page."""
from __future__ import annotations

from warp2.app import theme
from warp2.app.parts import tone

HEADERS = ["Model", "Kind", "Measured by", "Now", "Change", "Rests on", "Last"]
# Intention: the learning steps that are a model's lessons, and what kind of model each teaches - names, not numbers.
MASTER = ("train_eye", "train_eye_blender")
PAIRS = ("train_pairs",)
EYE_LESSONS = ("learn_sounds", "learn_pictures", "learn_videos", "learn_volumes", "learn_depth", "learn_true_image",
               "learn_the_dehydrated_form", "learn_from_the_mines", "train_chat", "teach_eye_what_was_made",
               "teach_eye_what_models_did", "try_eye_on_tasks", "practice_centering", "practice_what_is_weakest")


def _kind(step: str):
    """Intention: what kind of model a learning step teaches; None for a step that teaches no model."""
    if step in MASTER:
        return "the Eye's master"
    if step in PAIRS:
        return "the Eye's pairs"
    return "an Eye lesson kind" if step in EYE_LESSONS else None


def _when(at, clock: bool = False) -> str:
    """Intention: a kept time as its day, and with `clock` its time of day too - cut at the stamp's own marks (the
    T between day and time, the dot or plus after the seconds), never at a counted place."""
    day, _, rest = str(at or "").partition("T")
    time = rest.partition(".")[0].partition("+")[0]
    return f"{day} {time}".strip() if clock else day


def _way(change):
    """Intention: +1, -1 or 0 for a change, None when nobody measured it."""
    if type(change) not in (int, float):
        return None
    return 1 if change > 0 else -1 if change < 0 else 0


def step_models(steps: dict) -> list:
    """Intention: the Eye's lesson kinds, its master and its pairs - one row a step, the master and pairs first."""
    out = []
    for s in steps.get("steps") or []:
        kind = _kind(str(s.get("step")))
        if kind is None:
            continue
        measured = int(s.get("measured") or 0)
        out.append({"model": s["step"], "kind": kind, "by": "its own held-apart score, a turn at a time",
                    "now": tone.pct(s.get("level")) if type(s.get("level")) in (int, float) else "—",
                    "change": tone.number(s.get("mean"), 3) if measured else "—",
                    "way": _way(s.get("mean")) if measured else None,
                    "rests": f"{measured} measured turns", "last": tone.age(s.get("seconds")) + " a turn"})
    order = {"the Eye's master": 0, "the Eye's pairs": 1, "an Eye lesson kind": 2}
    return sorted(out, key=lambda r: (order[r["kind"]], r["model"]))


def action_models(decisions: dict) -> list:
    """Intention: each decision point's action model - how often it was right, and its lead over its rule."""
    out = []
    for p in decisions.get("points") or []:
        model, rule = p.get("model_right"), p.get("rule_right")
        lead = (model - rule) if type(model) in (int, float) and type(rule) in (int, float) else None
        out.append({"model": p["point"], "kind": "an action model", "by": "right against what happened, beside its rule",
                    "now": tone.pct(model), "change": "—" if lead is None else f"{lead:+.0%} on its rule",
                    "way": _way(lead), "rests": f"{p.get('settled', 0)} settled of {p.get('asked', 0)} asked",
                    "last": _when(p.get("last_at"), clock=True)})
    return out


def skill_models(training: dict) -> list:
    """Intention: each trained skill model of the round ledger - its newest measured pass rate against its first."""
    by_skill: dict = {}
    for r in training.get("rounds") or []:
        by_skill.setdefault(str(r.get("skill") or "—"), []).append(r)
    out = []
    for skill, rounds in by_skill.items():
        scores = [r["score"] for r in rounds if type(r.get("score")) in (int, float)]
        change = (scores[-1] - scores[0]) if len(scores) > 1 else None
        out.append({"model": skill, "kind": "a trained skill model", "by": "held-out pass rate, a round at a time",
                    "now": tone.pct(scores[-1]) if scores else "—",
                    "change": "—" if change is None else f"{change:+.0%} since its first round",
                    "way": _way(change),
                    "rests": f"{len(scores)} measured of {len(rounds)} rounds, {sum(1 for r in rounds if r.get('promoted'))} promoted",
                    "last": _when(rounds[-1].get("at"))})
    return sorted(out, key=lambda r: r["model"])


def model_rows(progress: dict) -> tuple:
    """Intention: (rows, colours) for the table - every model once, its change coloured by which way it went."""
    models = (step_models(progress.get("steps") or {}) + action_models(progress.get("decisions") or {})
              + skill_models(progress.get("training") or {}))
    rows = [[m["model"], m["kind"], m["by"], m["now"], m["change"], m["rests"], m["last"]] for m in models]
    colours = {(i, 4): (theme.GOOD if m["way"] > 0 else theme.BAD if m["way"] < 0 else theme.QUIET)
               for i, m in enumerate(models) if m["way"] is not None}
    return rows, colours
