# WARP2/warp2/work/tests/test_sore_point.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_sore_point.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (sore_point), warp2/train/mistakes.py.
#  Description:
#    That the thing a code training round is aimed at is a piece of code.
#  User intention (Andrew, 2026-09-12):
#    Watching a live run, the worst mistake was a picture of a cat that the
#    readers kept turning away, and it became the `task` of two thirty-two
#    minute rounds of CODE training.
# ============================================================================
from __future__ import annotations

from warp2.work.loop import Loop


class Seen:
    """A mistake record that answers with what the test says was refused."""

    def __init__(self, worst) -> None:
        self._worst = list(worst)

    def worst(self, limit: int = 0):
        return self._worst[:limit] if limit else list(self._worst)


def _sore(tmp_path, worst):
    """Ask `sore_point` its question with nothing else built."""
    machine = object.__new__(Loop)
    machine.root = tmp_path
    machine.mistakes = Seen(worst)
    return Loop.sore_point(machine)


def one(target, repeats=3, said="no"):
    return {"target": target, "said": said, "repeats": repeats, "total": repeats}


def test_a_picture_is_never_the_task_of_a_code_round(tmp_path):
    """MEASURED ON THE LIVE RUN, 2026-09-12.

    Intention: `image:cat` was the worst mistake in the record and it became
    the task of two code training rounds. The task reading compares the task
    against each example's files, so an image subject matches nothing and the
    reading is dead weight — and the signature that decides whether a round is
    worth running counts how often the sore point was refused, so a failing
    picture bought round after round of identical training on a corpus that had
    not changed by one byte.
    """
    assert _sore(tmp_path, [one("image:cat", repeats=6)])["target"] == ""


def test_a_work_item_is_not_a_file_either(tmp_path):
    """Intention: `put_down` records the complaint against the work item as
    well as the path, so the record holds both. Only one of them is a thing the
    corpus can be about."""
    assert _sore(tmp_path, [one("work:build:project:thing")])["target"] == ""


def test_the_worst_real_file_is_the_one_taken(tmp_path):
    """Intention: skipping what cannot be a task must not mean skipping the
    question. The worst refused FILE is still the answer."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "thing.py").write_text("x = 1\n", encoding="utf-8")
    got = _sore(tmp_path, [one("image:cat", repeats=9),
                           one("src/thing.py", repeats=4, said="never used")])
    assert got["target"] == "src/thing.py"
    assert got["repeats"] == 4
    assert got["said"] == "never used"


def test_one_refusal_is_not_a_sore_point(tmp_path):
    """Intention: refused once is a mistake; refused twice for one reason is a
    lesson that is not landing, and only the second is worth bending a whole
    training round towards."""
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    assert _sore(tmp_path, [one("a.py", repeats=1)])["target"] == ""
    assert _sore(tmp_path, [one("a.py", repeats=2)])["target"] == "a.py"


def test_refused_twice_counts_however_it_was_worded(tmp_path):
    """ANDREW, 2026-09-12: "there should be a process that trains the system it
    is using to compliance just as I have already described."

    There is one, and all of it — the weighting, the repair rounds, changing
    models at the cap — was gated behind this method. It asked only `repeats`,
    which counts the MOST RECENT COMPLAINT'S exact wording, so a file refused
    eleven times for eleven slightly different lists of obligations read as
    eleven separate single mistakes and the process never engaged.

    MEASURED on the live run: `firing_rule.py` refused for the eleventh time
    at 19:52:03, and eight seconds later the readiness line said
    `sore: {"repeats": 0, "target": "", "total": 0}`.
    """
    (tmp_path / "firing_rule.py").write_text("x = 1\n", encoding="utf-8")
    eleven = {"target": "firing_rule.py", "said": "empty function bodies",
              "repeats": 1, "total": 11}
    got = _sore(tmp_path, [eleven])
    assert got["target"] == "firing_rule.py"
    assert got["total"] == 11


def test_one_reason_repeating_still_outranks_many_different_ones(tmp_path):
    """A lesson that is not landing is worse than a file being worked on, and
    the sort is what says so. Both are sore points now; the order decides."""
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("x = 1\n", encoding="utf-8")
    landing = {"target": "a.py", "said": "one reason", "repeats": 4, "total": 4}
    scattered = {"target": "b.py", "said": "many reasons", "repeats": 1, "total": 20}
    assert _sore(tmp_path, [landing, scattered])["target"] == "a.py"


def test_a_fresh_single_refusal_no_longer_hides_the_rest(tmp_path):
    """This stopped at the top of the list, so one new mistake could bury an
    eleven-time offender underneath it. It walks the list now."""
    (tmp_path / "old.py").write_text("x = 1\n", encoding="utf-8")
    fresh = {"target": "new.py", "said": "first time", "repeats": 1, "total": 1}
    standing = {"target": "old.py", "said": "again", "repeats": 1, "total": 11}
    assert _sore(tmp_path, [fresh, standing])["target"] == "old.py"


def test_a_file_that_has_since_gone_is_not_the_task(tmp_path):
    """Intention: the record outlives the tree. A file that was refused and has
    since been deleted cannot be what the next round is about."""
    assert _sore(tmp_path, [one("src/removed.py", repeats=5)])["target"] == ""


def test_nothing_refused_is_no_sore_point(tmp_path):
    assert _sore(tmp_path, [])["target"] == ""


class Fleet:
    """A fleet that remembers what it was told about a model."""

    def __init__(self, broken=False) -> None:
        self.told = []
        self.broken = broken

    def record(self, name, kind, answered, accepted, seconds=0.0):
        if self.broken:
            raise RuntimeError("the scoreboard is unwritable")
        self.told.append({"name": name, "kind": kind, "answered": answered,
                          "accepted": accepted, "seconds": seconds})
        return {}


def _proving(tmp_path, card, fleet):
    """Ask `prove_model` its question with a stand-in evaluator."""
    import warp2.train.evaluator as evaluator
    machine = object.__new__(Loop)
    machine.fleet = fleet
    machine.gate = None

    class Journal:
        path = tmp_path / "state" / "journals" / "run.jsonl"

    class Pathway:
        journal = Journal()

    machine.pathway = Pathway()
    real = evaluator.BenchmarkEvaluator

    class Stand:
        def __init__(self, **rest): pass
        def evaluate_model(self, name): return card

    evaluator.BenchmarkEvaluator = Stand
    try:
        return Loop.prove_model(machine, "qwen3-1.7b")
    finally:
        evaluator.BenchmarkEvaluator = real


def test_what_the_benchmark_saw_reaches_the_fleet(tmp_path):
    """ANDREW, 2026-09-12: "if it promotes something it should use it."

    Intention: graduating says the model can do the work, and the thing that
    HANDS OUT the work never heard about it. The benchmark's attempts went
    through the real worker prompt and the real gate, were written to a
    scorecard file, and were dropped — so the model stood in the roster with no
    standing at all, which `Fleet.eligible` reads as an unproven learner and
    gives one turn in five, behind models never trained on anything.
    """
    fleet = Fleet()
    card = {"pass_rate": 1.0, "results": [
        {"kind": "test", "files_extracted": 1, "gate_passed": True, "seconds": 4.0},
        {"kind": "build", "files_extracted": 1, "gate_passed": True, "seconds": 6.0},
        {"kind": "test", "files_extracted": 1, "gate_passed": True, "seconds": 5.0}]}
    got = _proving(tmp_path, card, fleet)
    assert got is card
    assert len(fleet.told) == 3
    assert [one["kind"] for one in fleet.told] == ["test", "build", "test"]
    assert all(one["accepted"] for one in fleet.told)
    assert all(one["name"] == "qwen3-1.7b" for one in fleet.told)


def test_the_failures_are_folded_in_too(tmp_path):
    """Intention: a model that passed two of three should stand as a model that
    passed two of three. Recording only the wins would make every graduate look
    perfect and the standing meaningless."""
    fleet = Fleet()
    card = {"pass_rate": 0.667, "results": [
        {"kind": "test", "files_extracted": 1, "gate_passed": True, "seconds": 4.0},
        {"kind": "build", "files_extracted": 0, "gate_passed": False, "seconds": 9.0}]}
    _proving(tmp_path, card, fleet)
    assert [one["accepted"] for one in fleet.told] == [True, False]
    assert [one["answered"] for one in fleet.told] == [True, False]


def test_a_scoreboard_that_throws_does_not_undo_the_run(tmp_path):
    """Intention: this runs at the end of a thirty-two minute training round.
    A bookkeeping failure must not be what decides the round was wasted."""
    card = {"pass_rate": 1.0, "results": [
        {"kind": "test", "files_extracted": 1, "gate_passed": True, "seconds": 4.0}]}
    assert _proving(tmp_path, card, Fleet(broken=True)) is card


def test_no_fleet_is_not_an_error(tmp_path):
    """Intention: a tree with no models still trains and still benchmarks;
    there is simply nobody to tell."""
    card = {"pass_rate": 0.0, "results": [
        {"kind": "test", "files_extracted": 0, "gate_passed": False, "seconds": 1.0}]}
    assert _proving(tmp_path, card, None) is card


def test_considering_training_does_not_spend_its_wait():
    """MEASURED ON THE LIVE RUN, 2026-09-12.

    The clock was marked on merely CONSIDERING the step. The wait is what
    training costs divided by its share, so at a share of 0.8 that is about
    twenty-nine minutes — and the first consideration ran no round, marked the
    clock anyway, and the machine would not look at training again for
    twenty-nine minutes while its competence reading sat at zero.
    """
    import inspect
    from warp2.work.loop import Loop

    # Intention: the turn itself was lifted out of Loop.run into
    # Loop._training_turn (2026-09-24, the action cycle) unchanged; the
    # caller holds the `cadence.due("train")` check.
    assert 'cadence.due("train")' in inspect.getsource(Loop.run)
    entered = inspect.getsource(Loop._training_turn)
    before = entered.split('result["training_run"] = self.pathway.act', 1)[0]

    assert before.count('cadence.took_its_turn("train")') == 1
    # marked after the decision to run, not on entering the step
    decided = before.split("if (readiness[", 1)
    assert len(decided) == 2, "the guard that decides whether a round runs moved"
    assert 'cadence.took_its_turn("train")' not in decided[0]
    assert 'cadence.took_its_turn("train")' in decided[1]


def test_only_a_turn_that_ran_is_measured():
    """A step that decided there was nothing to do measures nothing — feeding
    a zero-second skip into the timing record would tell it training is free."""
    import inspect
    from warp2.work.loop import Loop

    said = inspect.getsource(Loop._training_turn)
    tail = said.split('cadence.that_took("train")', 1)[0]
    assert 'if "training_run" in result:' in tail[-200:]
