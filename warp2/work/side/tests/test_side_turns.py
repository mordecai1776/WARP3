# WARP3/warp2/work/side/tests/test_side_turns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_side_turns.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step,builds}.py,
#              warp2/work/cadence.py, warp2/ask/waiting.py.
#  Description:
#    The side steps are hooked into Loop.run: each one goes through the
#    pathway, one a pass, in turn, never under a stop or while a person waits,
#    and a pass's gate verdicts become training blocks with the gate's words.
#  User intention (Andrew, 2026-09-18):
#    "First we need to make sure all of the parts are hooked up inside of it."
# ============================================================================
from __future__ import annotations

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.builds import BuildRecord
from warp2.work.side.step import Step
from warp2.work.side.turns import ORDER, SideTurns


def _tree(tmp_path):
    """Intention: the smallest tree a Loop will run on."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")
    return root


# Intention: stand-in steps that only say they ran, so these tests are about the
# hooking and not about images, games or the network.
class _First(Step):
    verb, target, produced = "side_first", "practice:first", ("practice:first",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


# Intention: a second stand-in, so the rotation has two to choose between.
class _Second(_First):
    verb, target, produced = "side_second", "practice:second", ("practice:second",)


def _verbs(machine) -> list:
    """Intention: every verb the journal holds, in order."""
    return [row.get("verb") for row in machine.pathway.entries()]


def _always_due() -> Cadence:
    """Intention: a cadence where every step is due every time."""
    cadence = Cadence(share=1.0)
    cadence.due = lambda verb: True
    return cadence


def test_a_run_gives_a_side_step_its_turn_through_the_pathway(tmp_path, monkeypatch):
    """Intention: the step is in the journal with an outcome, which is what
    being inside the one door means."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="side")
    try:
        machine.run(passes=2)
        rows = [r for r in machine.pathway.entries() if r.get("verb") in ("side_first", "side_second")]
        assert rows, _verbs(machine)
        assert all(r.get("outcome") == "ok" for r in rows)
        assert rows[0]["value"] == {"ran": "side_first"}
    finally:
        machine.close()


def test_one_side_step_a_pass_and_they_take_turns(tmp_path, monkeypatch):
    """Intention: a pass is small. Two due steps are not run in one pass; the
    next pass gets the other one."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="rotate")
    try:
        side = SideTurns(machine, score=200)
        cadence = _always_due()
        said = [side.take(cadence, occurrence=str(n))["value"]["ran"] for n in range(3)]
        assert said == ["side_first", "side_second", "side_first"]
    finally:
        machine.close()


def test_a_raised_stop_runs_no_side_step(tmp_path, monkeypatch):
    """Intention: the stop is the one control that always works."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First,))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="stopped")
    try:
        monkeypatch.setattr(machine.pathway.stop, "raised", lambda: True)
        assert SideTurns(machine, score=200).take(_always_due()) is None
        assert "side_first" not in _verbs(machine)
    finally:
        machine.close()


def test_a_person_waiting_stands_the_side_steps_down(tmp_path, monkeypatch):
    """Intention: Andrew, 2026-09-12 — a user job may take the machine; its own
    work hands control back."""
    from warp2.ask.waiting import Waiting
    monkeypatch.setattr(turns_mod, "ORDER", (_First,))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="waiting")
    try:
        with Waiting(tmp_path / "state") as waiting:
            waiting.begin("a picture of a cat")
            assert SideTurns(machine, score=200).take(_always_due()) is None
    finally:
        machine.close()


def test_the_boundary_ends_a_run_before_a_pass(tmp_path):
    """Intention: a reload is only taken up between whole passes."""
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="boundary")
    try:
        report = machine.run(passes=3, boundary=lambda: "a reload was requested")
        assert report["reason"] == "a reload was requested"
        assert report["passes"] == 0
    finally:
        machine.close()


class _Ingestor:
    """Intention: catches what would have been written as a training block."""

    def __init__(self) -> None:
        self.calls = []

    def ingest_project_build(self, **fields) -> str:
        """Intention: remember the fields."""
        self.calls.append(fields)
        return "block"


class _Shared:
    """Intention: just enough of Shared for BuildRecord."""

    def __init__(self, root) -> None:
        self.root = root
        self.ingestor = _Ingestor()


def test_a_refused_write_keeps_the_gates_words(tmp_path):
    """Intention: the refusal is the mistake the retraining rule is about, so
    its reason must reach the block, and the old file must not pose as the
    refused candidate."""
    root = tmp_path
    (root / "projects" / "game_builder").mkdir(parents=True)
    (root / "projects" / "game_builder" / "rules.py").write_text("OLD = 1\n", encoding="utf-8")
    shared = _Shared(root)
    record = BuildRecord(shared)
    result = {"wrote": [{"outcome": "refused", "path": "projects/game_builder/rules.py",
                         "said": "uses names it never imports or defines: Grid"}]}
    assert record.wanted(result)
    record(result)
    call = shared.ingestor.calls[0]
    assert call["gate_accepted"] is False
    assert call["gate_reasons"] == ["uses names it never imports or defines: Grid"]
    assert call["candidate_code"] == ""
    assert call["project"] == "game_builder" and call["area"] == "rules.py"


def test_an_accepted_write_sends_what_is_on_disk(tmp_path):
    """Intention: an accepted write IS on disk, so that is the candidate."""
    (tmp_path / "projects" / "p").mkdir(parents=True)
    (tmp_path / "projects" / "p" / "a.py").write_text("NEW = 2\n", encoding="utf-8")
    shared = _Shared(tmp_path)
    BuildRecord(shared)({"wrote": [{"outcome": "ok", "path": "projects/p/a.py"}]})
    call = shared.ingestor.calls[0]
    assert call["gate_accepted"] is True and call["candidate_code"] == "NEW = 2\n"


def test_a_pass_that_wrote_nothing_makes_no_block(tmp_path):
    """Intention: nothing tried, nothing to learn."""
    assert not BuildRecord(_Shared(tmp_path)).wanted({"wrote": [], "settled": {}})


def test_every_real_step_is_whole(tmp_path):
    """Intention: every hooked step has a verb, a target and what it makes,
    no two share a verb, and image practice keeps the competence share Loop.run
    already gave `practice_centering`."""
    verbs = [cls.verb for cls in ORDER]
    assert len(set(verbs)) == len(verbs) == 66  # (BUILD_LOG 2613: +1 the deep tag repair) (BUILD_LOG 2609: +1 the judge of everything new) (BUILD_LOG 2607: +1 the notes judged round after round) (BUILD_LOG 2605: +1 the picture lessons in the dehydrated form) (2026-12-03, BUILD_LOG 2597: +1 the Eye taught what the models did) (2026-12-03, BUILD_LOG 2557: +1 the warp sends its own source) (2026-12-01, BUILD_LOG 2499/2500: 60 in ORDER as BUILD_LOG 2500 counts; kept up in BUILD_LOG 2501) (2026-11-29, BUILD_LOG 2428: +1 a part of the Eye learns from both mines) (2026-11-28, BUILD_LOG 2374: +1 the warp mines the lab) (2026-11-26, BUILD_LOG 2257: +1 the folder to the KG) (2026-11-23, BUILD_LOG 2218: +1 keeping the Eye's book small) (2026-11-23: was 40 while 49 steps ran - not kept up; +2 the Eye's sound and video lessons) with the code turn (2026-11-08, BUILD_LOG 1466), with the component search (2026-11-05, BUILD_LOG 1247), with the public side shared (2026-11-03, BUILD_LOG 1155), with the warp growing its own seed (2026-11-02, BUILD_LOG 1073), with the raw capture backlog (2026-11-01, Remy), with the graph playing against itself (2026-10-28, BUILD_LOG 894), with the concept pairs fed datasets (2026-10-28, BUILD_LOG 868), with stage 1, the true image (2026-10-26, BUILD_LOG 708), with the Eye's depth lessons (2026-10-25, BUILD_LOG 659), with 3 wise men and maths learning (2026-10-08), with the picture pulls and the picture-concept measure (2026-10-03), the Eye's make lessons, tag catch-up, practice, the doctor's sweep, assembling the webs, tag types (2026-09-24), keeping every answer (2026-09-25)
    # Intention: the webs take their own turn too (#124).
    assert "keep_webs" in verbs
    assert "learn_depth" in verbs
    assert "learn_true_image" in verbs
    for cls in ORDER:
        assert issubclass(cls, Step) and cls.verb and cls.target and cls.produced
        assert cls.body is not Step.body, f"{cls.__name__} has no body"
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="whole")
    try:
        shares = SideTurns(machine, score=200).shares(0.8)
        assert shares["practice_centering"] == 0.8
        assert "test_the_fleet" not in shares
    finally:
        machine.close()


def test_the_step_that_waited_longest_goes_next_across_restarts(tmp_path):
    """Intention: found 2026-09-24 — the turn order began again at the first
    step on every restart, so the last steps never ran. Never-run goes first;
    the book is kept on disk, so a new sitting carries on where the last left."""
    from warp2.work.side.turn_book import TurnBook
    path = tmp_path / "side_turns.json"
    book = TurnBook(path)
    assert book.longest_waiting(["a", "b", "c"]) == ["a", "b", "c"]
    book.ran("a")
    book.ran("b")
    again = TurnBook(path)
    assert again.longest_waiting(["a", "b", "c"])[0] == "c"
    assert again.longest_waiting(["a", "b"]) == ["a", "b"]


class _Asked(Step):
    """Intention: a stand-in for a person's request, urgent while `open`."""
    verb, target, produced = "side_asked", "asked:stand-in", ("asked:stand-in",)
    open = True

    def urgent(self) -> bool:
        return type(self).open

    def body(self) -> dict:
        return {"ran": self.verb}


def test_fair_turns_the_asked_work_first_then_one_own_step_that_waited_longer_than_its_turn(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-04, "Fair turns"): a request open for days had stopped 19 side steps."""
    monkeypatch.setattr(turns_mod, "ORDER", (_Asked, _First))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="fair")
    try:
        side = SideTurns(machine, score=200)
        cadence = _always_due()
        turn = iter(range(100))
        said = lambda: str(((side.take(cadence, occurrence=str(next(turn))) or {}).get("value") or {}).get("ran") or "")  # noqa: E731
        ran = [said()]
        assert ran == ["side_asked"], "before the asked work has finished a turn, nothing is let in"
        cadence._took["side_asked"] = 0.0  # one turn of the asked work took no time at all
        side.book._at["side_first"] = 0.0  # and the own step has waited since 1970
        ran = [said() for _ in range(3)]
        assert ran == ["side_first", "side_asked", "side_first"], "one each, in turn, while the own step keeps waiting longer than a turn of the asked work"
        cadence._took["side_asked"] = 1e12  # a turn of the asked work longer than anything has waited
        side.book._at["side_first"] = 0.0
        assert said() == "side_asked"
        cadence._took["side_asked"] = 1e12  # (the turn just taken measured itself; the long turn again)
        # Intention (2026-10-08): the phase has waited since 1970, set here,
        # not "just now" — on Windows the clock moves in ~16 ms steps, so a
        # wait of "just now" read exactly 0 and was not longer than a turn of 0.
        side.book._at["phase:research"] = 0.0
        assert side.fair_for("phase:research", cadence) is False
        cadence._took["side_asked"] = 0.0
        assert side.fair_for("phase:research", cadence) is True and side.fair_for("phase:wiring", cadence) is False
    finally:
        machine.close()


def test_the_web_lane_keeps_its_turns_while_a_person_waits_on_the_card_lane(tmp_path, monkeypatch):
    """Intention (2026-10-04, review): the picture downloads stood down exactly while the picture they serve waited."""
    from warp2.ask.waiting import Waiting
    from warp2.work.lanes import Lane
    monkeypatch.setattr(turns_mod, "ORDER", (_First,))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="webwait", lane=Lane("web", tmp_path / "state"))
    monkeypatch.setattr(machine.lane, "takes_step", lambda verb: True)
    try:
        with Waiting(tmp_path / "state") as waiting:
            waiting.begin("a picture of a cat")
            done = SideTurns(machine, score=200).take(_always_due())
            assert (done or {}).get("value") == {"ran": "side_first"}
    finally:
        machine.close()


def test_two_lanes_keep_each_others_measures_and_the_spread_carries_on(tmp_path, monkeypatch):
    """Intention (2026-10-04, review): each lane wrote its whole copy of side_gains.json and wiped the other's.

    Intention (2026-10-09, fix 6.1): the turns now say what they measured
    (`gain`); a bare "ok" is no longer counted as 1.0, so it is not a measure.
    """
    import json as _json
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="gains")
    try:
        card, web = SideTurns(machine, score=200), SideTurns(machine, score=200)
        first, second = card.steps[0], card.steps[1]
        card._record_gain(first, {"outcome": "ok", "seconds": 1.0, "value": {"gain": 1.0}})
        web._record_gain(second, {"outcome": "ok", "seconds": 1.0, "value": {"gain": 1.0}})
        card._record_gain(first, {"outcome": "failed", "seconds": 1.0})
        kept = _json.loads(card._gain_path.read_text(encoding="utf-8"))
        assert set(kept) == {first.verb, second.verb}
        assert kept[first.verb]["observations"]["count"] == 2 and kept[first.verb]["observations"]["m2"] > 0
    finally:
        machine.close()


class _Untrained(_First):
    """Intention: a stand-in learning step, untrained while `still` is set."""
    verb, target, produced = "side_untrained", "eye:stand-in", ("eye:stand-in",)
    learning = True
    still = True

    def untrained(self) -> bool:
        return type(self).still


def test_training_goes_first_while_untrained_and_shares_turns_with_the_rest(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-26: "Set training as priaiorty if things are untrained"; BUILD_LOG 671; and
    2026-10-29, BUILD_LOG 903: trained or not, a training step stays in the pool)."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second, _Untrained))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="untrained")
    try:
        side = SideTurns(machine, score=200)
        cadence = _always_due()
        cadence.due = lambda verb: verb != "side_untrained"  # its spacing says wait
        turn = iter(range(100))
        said = lambda: str(((side.take(cadence, occurrence=str(next(turn))) or {}).get("value") or {}).get("ran") or "")  # noqa: E731
        _Untrained.still = True
        ran = [said() for _ in range(4)]
        assert ran[0] == "side_untrained", "untrained training goes first, whatever its spacing"
        assert ran == ["side_untrained", ran[1], "side_untrained", ran[3]] and {ran[1], ran[3]} == {"side_first", "side_second"}, ran
        _Untrained.still = False
        ran = [said() for _ in range(3)]
        # Intention (Andrew, 2026-10-29; BUILD_LOG 903): "It should constantly train everything" — trained, it is
        # still the training step in the pool, so it keeps every other turn (before 903 it fell back to its spacing).
        assert ran[0] == "side_untrained" and ran[2] == "side_untrained" and ran[1] in ("side_first", "side_second"), ran
    finally:
        _Untrained.still = True
        machine.close()


class _Focus(_Untrained):
    """Intention: a stand-in learning step in Andrew's focus, already past "untrained"."""
    verb, target, produced = "side_focus", "eye:focus-stand-in", ("eye:focus-stand-in",)

    def untrained(self) -> bool:
        return False


def test_a_focus_step_keeps_training_priority_after_it_is_trained(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 753; Andrew 2026-10-26, depth paused "while stage 1 (visual acuity, the true image) is built"):
    a step in FOCUS_FIRST gets every other turn though it no longer says untrained, so the stage being built is not starved."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second, _Focus))
    monkeypatch.setattr(turns_mod, "FOCUS_FIRST", ("side_focus",))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="focus")
    try:
        side = SideTurns(machine, score=200)
        cadence = _always_due()
        cadence.due = lambda verb: verb != "side_focus"  # its spacing says wait
        turn = iter(range(100))
        said = lambda: str(((side.take(cadence, occurrence=str(next(turn))) or {}).get("value") or {}).get("ran") or "")  # noqa: E731
        ran = [said() for _ in range(4)]
        assert ran == ["side_focus", ran[1], "side_focus", ran[3]] and {ran[1], ran[3]} == {"side_first", "side_second"}, ran
    finally:
        machine.close()


def test_the_true_image_lessons_are_in_the_focus():
    """Intention (BUILD_LOG 753): stage 1, the true image, is in Andrew's focus while depth is paused for it."""
    assert "learn_true_image" in turns_mod.FOCUS_FIRST
