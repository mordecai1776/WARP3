# WARP3/warp2/progress/tests/test_progress_readings.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/tests/test_progress_readings.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/progress/* (every reader, the trend, the verdict, the gather).
#  Description:
#    Each reading is built only from what the files say: a number nobody
#    measured stays None, the old made-up gains are never read, and the
#    verdict never calls a sign good when nothing is behind it.
#  User intention (Andrew, 2026-10-02): "the GUI must not show things the
#    system does not actually do"; 2026-10-16: is the system improving.
# ============================================================================
from __future__ import annotations

import json

from warp2.progress.changes import Changes
from warp2.progress.decisions import DecisionPoints
from warp2.progress.disagreement import JudgeDisagreement, c_bound
from warp2.progress.gather import Progress
from warp2.progress.graded import GradedByDay
from warp2.progress.health import Health
from warp2.progress.session import ThisSession
from warp2.progress.steps import StepProgress
from warp2.progress.training import TrainingRounds
from warp2.progress.trend import heat
from warp2.progress.verdict import verdict


def _lines(path, rows) -> None:
    """Intention: a JSON-lines file written the way the warp writes them."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_heat_says_how_firmly_numbers_move():
    """Intention: a steady climb is near 1, a steady fall near -1, too few points is None."""
    assert heat([0.1, 0.2, 0.3, 0.4, 0.5]) > 0.9
    assert heat([0.5, 0.4, 0.3, 0.2, 0.1]) < -0.9
    assert heat([0.3, 0.3]) is None


def test_a_round_with_no_measure_is_counted_but_not_measured(tmp_path):
    """Intention: rounds that ended without a check stay None, never 0."""
    _lines(tmp_path / "training" / "round_ledger.jsonl", [
        {"event": "started", "round": 1},
        {"event": "ended", "skill": "s", "round": 1, "promotion": "not_promoted",
         "checked": {"pass_rate": None, "against": None}, "at": "2026-10-01T00:00:00"},
        {"event": "ended", "skill": "s", "round": 2, "promotion": "promoted",
         "checked": {"pass_rate": 0.7, "against": 0.5}, "at": "2026-10-02T00:00:00"}])
    got = TrainingRounds(tmp_path).read()
    assert got["total"] == 2 and got["measured"] == 1 and got["promoted"] == 1
    assert got["rounds"][0]["margin"] is None and got["rounds"][1]["margin"] == 0.2


def test_graded_answers_are_counted_by_day(tmp_path):
    """Intention: one line per day — count, passed share, mean of the scores that were given."""
    _lines(tmp_path / "training" / "outputs.jsonl", [
        {"e": "kept", "at": "2026-10-01T01:00:00"},
        {"e": "graded", "passed": True, "score": 0.8, "at": "2026-10-01T01:00:00"},
        {"e": "graded", "passed": False, "score": None, "at": "2026-10-01T02:00:00"},
        {"e": "graded", "passed": True, "score": 0.6, "at": "2026-10-02T01:00:00"}])
    days = GradedByDay(tmp_path).read()["days"]
    assert days[0] == {"day": "2026-10-01", "n": 2, "passed_share": 0.5, "mean_score": 0.8}
    assert days[1]["n"] == 1 and days[1]["passed_share"] == 1.0


def test_only_measured_step_progress_is_read(tmp_path):
    """Intention: side_progress.json is read; the old side_gains.json (made-up gains) never is."""
    work = tmp_path / "work"
    work.mkdir()
    (work / "side_gains.json").write_text(json.dumps({"fake": {"score": 2.0, "observations": {"count": 99}}}))
    (work / "side_progress.json").write_text(json.dumps(
        {"real": {"score": 0.16, "rate": 0.001, "observations": {"count": 5, "mean": 0.19, "variance": 0.04}}}))
    steps = StepProgress(tmp_path).read()["steps"]
    assert [s["step"] for s in steps] == ["real"]
    assert steps[0]["measured"] == 5 and abs(steps[0]["spread"] - 0.2) < 1e-9


def test_a_decision_point_scores_rule_and_model_against_what_happened(tmp_path):
    """Intention: each settled case scores the rule's pick and the model's pick against the real outcome."""
    rows = []
    for i, outcome in enumerate(["refuse", "refuse", "accept"]):
        rows.append({"event": "asked", "id": str(i), "rule": {"accept": 1.0, "refuse": 0.0},
                     "model": {"calibrated": {"accept": 0.2, "refuse": 0.8}}})
        rows.append({"event": "settled", "id": str(i), "outcome": outcome, "at": f"2026-10-0{i + 1}"})
    _lines(tmp_path / "decisions" / "gate_accepts.jsonl", rows)
    point = DecisionPoints(tmp_path).read()["points"][0]
    assert point["point"] == "gate_accepts" and point["settled"] == 3
    assert abs(point["rule_right"] - 1 / 3) < 1e-3 and abs(point["model_right"] - 2 / 3) < 1e-3


def test_health_reads_beats_restart_and_memory(tmp_path):
    """Intention: fresh beats are alive; the runner's last memory line and the watcher's last measure are both shown."""
    control, lanes = tmp_path / "control", tmp_path / "lanes"
    control.mkdir()
    lanes.mkdir()
    (control / "watcher.beat").write_text("4100 1792199322.4 watching")
    (lanes / "card.beat").write_text("x")
    (lanes / "web.log").write_text("[WARP3] Low free RAM (381 MB); waiting\n[WARP3] RAM recovered (1700 MB free); resuming.\n")
    (control / "restart.last.json").write_text(json.dumps({"when": "t", "why": "w", "outcome": "restarted"}))
    got = Health(tmp_path).read()
    assert got["runner_alive"] and got["watcher"]["state"] == "watching" and got["watcher"]["alive"]
    assert got["memory_said"] == {"waits": 1, "lowest_mb": 381,
                                  "last": {"free_mb": 1700, "waiting": False, "tight": False}}
    assert got["restart"]["why"] == "w" and got["memory_measured"]["free_mb"] is None


def test_this_session_starts_at_the_newest_open(tmp_path):
    """Intention: only entries after the last open_session count; errors keep where they broke."""
    _lines(tmp_path / "journals" / "continuous.jsonl", [
        {"verb": "open_session", "ts": "2026-10-16T00:00:00+00:00"},
        {"verb": "old_step", "outcome": "error", "ts": "2026-10-16T00:01:00+00:00"},
        {"verb": "open_session", "ts": "2026-10-17T00:00:00+00:00"},
        {"verb": "make_asked_image", "outcome": "error", "error": "TypeError", "dump": "d.txt",
         "ts": "2026-10-17T00:01:00+00:00"},
        {"verb": "index_tree", "outcome": "ok", "stepped_past": {"a.py:f: KeyError": 2},
         "ts": "2026-10-17T00:02:00+00:00"}])
    got = ThisSession(tmp_path, clock=lambda: 0.0).read()
    assert got["opened"] == "2026-10-17T00:00:00+00:00" and got["steps"] == 2 and got["ok"] == 1
    assert got["errors"][0]["step"] == "make_asked_image" and got["errors"][0]["dump"] == "d.txt"
    assert got["stepped_past"] == {"a.py:f: KeyError": 2}


def test_changes_are_the_newest_build_log_entries(tmp_path):
    """Intention: numbered headings, newest first; other lines ignored."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "BUILD_LOG.md").write_text(
        "## 290. Phase 7 — 2026-10-15/16\ntext\n## 291. Leaks — 2026-10-16\n### not this\n",
        encoding="utf-8")
    got = Changes(tmp_path).read()["entries"]
    assert [c["number"] for c in got] == [291, 290] and got[1]["day"] == "2026-10-15/16"


def test_the_verdict_never_counts_nothing_as_good():
    """Intention: with no readings at all, every sign is quiet and the answer is Not yet."""
    said = verdict({})
    assert said["answer"] == "Not yet" and {s["tone"] for s in said["signs"]} == {"quiet"}


def test_the_verdict_says_yes_only_when_training_promotes_and_more_is_good():
    """Intention: a promoted round alone is not enough; with a second good sign it is Yes."""
    promoted = {"training": {"total": 3, "promoted": 1}}
    assert verdict(promoted)["answer"] == "Starting to"
    both = dict(promoted, steps={"steps": [{"step": "s", "measured": 3, "progress": 0.2}]})
    assert verdict(both)["answer"] == "Yes"


def test_one_broken_reading_does_not_blank_the_rest(tmp_path, monkeypatch):
    """Intention: a reader that throws is named under failed; the others still come."""
    from warp2.progress import training
    monkeypatch.setattr(training.TrainingRounds, "read", lambda self: 1 / 0)
    got = Progress(tmp_path, tmp_path).gather()
    assert "training" in got["failed"] and "verdict" in got and got["graded"]["days"] == []


def test_judges_disagreement_is_measured_pair_by_pair(tmp_path):
    """Intention (muse-40 #4, Andrew 2026-10-18): how often two judges voted apart, how often each went
    against the verdict, and the C-bound — and a judge with no number cast no vote.
    """
    _lines(tmp_path / "training" / "outputs.jsonl", [
        {"e": "graded", "kind": "judged:wiring", "passed": True, "at": "2026-10-01T01:00:00",
         "by": {"a": 0.9, "b": 0.8, "c": 0.2}},
        {"e": "graded", "kind": "judged:wiring", "passed": False, "at": "2026-10-02T01:00:00",
         "by": {"a": 0.1, "b": 0.7, "c": None}},
        {"e": "graded", "kind": "judge:wiring", "passed": True, "score": 0.9, "at": "2026-10-02T01:00:00"},
        {"e": "graded", "kind": "judged:wiring", "passed": True, "at": "2026-10-02T02:00:00",
         "by": {"a": 0.9}}])
    got = JudgeDisagreement(tmp_path).read()
    assert got["answers"] == 2
    pairs = {(p["a"], p["b"]): p for p in got["pairs"]}
    assert pairs[("a", "b")] == {"a": "a", "b": "b", "n": 2, "disagree": 0.5}
    assert pairs[("a", "c")]["n"] == 1 and pairs[("a", "c")]["disagree"] == 1.0
    judges = {j["model"]: j for j in got["judges"]}
    assert judges["c"] == {"model": "c", "n": 1, "off_verdict": 1.0}
    assert judges["b"]["off_verdict"] == 0.5
    # first answer: 2 of 3 pairs apart over 3*3 draws -> 4/9; second: 1 pair apart over 2*2 -> 2/4
    assert got["mean_disagreement"] == round((4 / 9 + 0.5) / 2, 4)
    assert got["mean_off_verdict"] == round((1 / 3 + 1 / 2) / 2, 4)
    assert got["c_bound"] == c_bound(got["mean_off_verdict"], got["mean_disagreement"])
    assert [d["day"] for d in got["days"]] == ["2026-10-01", "2026-10-02"]


def test_the_c_bound_says_nothing_where_it_is_not_defined():
    """Intention: no number where the bound is undefined — never a made-up one."""
    assert c_bound(None, 0.2) is None and c_bound(0.5, 0.2) is None and c_bound(0.2, 0.5) is None
    assert c_bound(0.0, 0.0) == 0.0
    assert 0.0 < c_bound(0.2, 0.3) < 1.0


def test_the_gather_carries_the_disagreement(tmp_path):
    """Intention: the disagreement sits beside the other readings in the one gather the window draws from."""
    got = Progress(tmp_path, tmp_path).gather()
    assert "disagreement" in got and got["disagreement"]["answers"] == 0
    assert "disagreement" not in got["failed"]


def test_judged_votes_pair_with_gate_reality_and_keep_unpaired_share(tmp_path):
    """Intention (claude-31..33 / muse-53..55): Book 2 joins panel votes to later gate/test reality on the same
    target (or path in about), measures reality error and reality C-bound, and keeps unpaired votes visible.
    """
    _lines(tmp_path / "training" / "outputs.jsonl", [
        {"e": "graded", "kind": "judged:whole", "passed": True, "target": "projects/x/a.py",
         "at": "2026-10-01T01:00:00", "by": {"a": 0.9, "b": 0.8, "c": 0.2}},
        {"e": "graded", "kind": "build", "how": "gate", "passed": False, "about": "projects/x/a.py",
         "at": "2026-10-01T01:05:00"},
        {"e": "graded", "kind": "judged:task:research", "passed": False,
         "about": "the research agent's work on projects/x/b.py",
         "at": "2026-10-02T01:00:00", "by": {"a": 0.1, "b": 0.2, "c": 0.9}},
        {"e": "graded", "kind": "test", "how": "check", "passed": False, "about": "projects/x/b.py",
         "at": "2026-10-02T01:10:00"},
        {"e": "graded", "kind": "judged:proposal:socratic", "passed": True,
         "about": "an unpaired proposal that never met a gate",
         "at": "2026-10-02T02:00:00", "by": {"a": 0.9, "b": 0.8}},
    ])
    got = JudgeDisagreement(tmp_path).read()
    assert got["answers"] == 3
    assert got["paired"] == 2 and got["unpaired"] == 1
    assert got["unpaired_share"] == round(1 / 3, 4)
    # Answer 1: verdict True vs gate False (wrong); a & b wrong, c right -> 2/3 off reality.
    # Answer 2: verdict False vs check False (right); a & b right, c wrong -> 1/3 off reality.
    assert got["verdict_off_reality"] == 0.5
    assert got["mean_off_reality"] == 0.5
    r_judges = {j["model"]: j for j in got["reality_judges"]}
    assert r_judges["a"] == {"model": "a", "paired": 2, "unpaired": 1, "off_reality": 0.5}
    assert r_judges["c"] == {"model": "c", "paired": 2, "unpaired": 0, "off_reality": 0.5}


def test_judges_write_target_into_graded_lines_for_reality_pairing(tmp_path):
    """Intention: Judges.judge(..., target=...) writes target on the judged line so a later gate grade pairs."""
    from warp2.make.judges import Judges
    from warp2.make.ledger import make_ledger
    from warp2.train.outputs import Outputs

    class _Panel:
        def __init__(self, state_dir):
            self.outputs = Outputs(state_dir)

        def names(self, kind=""):
            return ["a", "b", "c"]

        def ask(self, model, prompt):
            score = 0.9 if model != "c" else 0.2
            return f'{{"score": {score}, "right": {str(score > 0.5).lower()}, "why": "ok", "tags": []}}'

    panel = _Panel(tmp_path)
    Judges(panel, make_ledger(tmp_path)).judge(
        "part", "the helper part", "def f(): return 1\n", [], target="projects/x/mod.py"
    )
    panel.outputs.graded_answer("maker", "def f(): return 1\n", passed=True, how="gate",
                                kind="build", about="projects/x/mod.py")
    got = JudgeDisagreement(tmp_path).read()
    assert got["answers"] == 1 and got["paired"] == 1 and got["unpaired"] == 0
    assert got["verdict_off_reality"] == 0.0
    assert got["mean_off_reality"] == round(1 / 3, 4)
    assert got["c_bound_reality"] == c_bound(round(1 / 3, 4), round(4 / 9, 4))


def test_training_rounds_track_continuous_temperature_deltas_and_slopes_across_history(tmp_path):
    """Intention (muse-83): even when old rounds say not_promoted, TrainingRounds reports score, previous_score, delta, and slope."""
    _lines(tmp_path / "training" / "round_ledger.jsonl", [
        {"event": "ended", "skill": "s", "round": 1, "promotion": "not_promoted",
         "checked": {"pass_rate": 0.40, "against": 0.50}, "at": "2026-10-01T00:00:00"},
        {"event": "ended", "skill": "s", "round": 2, "promotion": "not_promoted",
         "checked": {"pass_rate": 0.55, "against": 0.60}, "at": "2026-10-02T00:00:00"},
        {"event": "ended", "skill": "s", "round": 3, "promotion": "not_promoted",
         "checked": {"pass_rate": 0.68, "against": 0.70}, "at": "2026-10-03T00:00:00"},
    ])
    got = TrainingRounds(tmp_path).read()
    assert got["promoted"] == 0
    assert got["improved"] == 2
    assert got["score"] == 0.68
    assert got["previous_score"] == 0.55
    assert got["delta"] == 0.13
    assert got["slope"] is not None and got["slope"] > 0.9


def test_boundary_confidence_and_multi_party_grading_mark_near_misses_and_karma(tmp_path):
    """Intention (muse-82): mid-confidence or high-spread items are flagged as near_misses, and multi-party judge faults record peer negative marks."""
    from warp2.make.judges import Judges
    from warp2.make.ledger import make_ledger
    from warp2.store.karma import KarmaWeb
    from warp2.store.store import Store, store_home
    from warp2.train.outputs import Outputs

    class _SplitPanel:
        def __init__(self, state_dir):
            self.outputs = Outputs(state_dir)

        def names(self, kind=""):
            return ["j1", "j2", "j3"]

        def ask(self, model, prompt):
            if model == "j1":
                return '{"score": 0.85, "right": true, "why": "fine", "tags": ["clean"]}'
            return '{"score": 0.20, "right": false, "why": "missing edge guard", "tags": ["bug"]}'

    panel = _SplitPanel(tmp_path)
    res = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge(
        "part", "boundary part", "def f(x): return x\n", [], maker="worker_a", target="projects/x/edge.py"
    )
    assert res["passed"] is False
    near = panel.outputs.near_misses()
    assert len(near) >= 1
    assert near[0]["near_miss"] is True
    assert near[0]["spread"] == 0.65

    store = Store(store_home(tmp_path))
    try:
        kw = KarmaWeb(store=store)
        tensions = {t.source: t for t in kw.active_tensions()}
        assert "projects/x/edge.py" in tensions
        assert "missing edge guard" in tensions["projects/x/edge.py"].counter_force
    finally:
        store.close()
