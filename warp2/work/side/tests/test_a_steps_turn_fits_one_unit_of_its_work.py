# WARP3/warp2/work/side/tests/test_a_steps_turn_fits_one_unit_of_its_work.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_steps_turn_fits_one_unit_of_its_work.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/own_turn.py (turn_for, usual_seconds, as_before), warp2/work/side/turns.py
#              (SideTurns._turn_seconds), warp2/work/side/{dehydrate_rest,needs_tags,pieces_book}.py,
#              warp2/corpus/convert/webs.py (stood in for), warp2/record/kept_file.py.
#  Description:
#    A step's turn is the longest of its usual turn and its biggest single unit of work, and never shorter than
#    the turn it had before. The three steps that dehydrate, count and keep in the pieces book say their own turn,
#    so the side steps' door no longer gives them 30 s.
#  User intention (Andrew, 2026-11-28 18:58): "6 do it". BUILD_LOG 2390.
# ============================================================================
"""The dehydrate steps' turns are long enough for one whole unit of their work."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.record.kept_file import write_kept
from warp2.work.side import own_turn
from warp2.work.side.dehydrate_rest import DehydrateRestStep
from warp2.work.side.needs_tags import NeedsTagsStep
from warp2.work.side.pieces_book import PiecesBookStep
from warp2.work.side.turns import SideTurns


def _state(tmp_path, means: dict):
    """Intention: a state whose measured costs are these means."""
    state = tmp_path / "state"
    state.mkdir()
    write_kept(state / "deadlines.json", {verb: {"mean": mean, "n": 3} for verb, mean in means.items()})
    return state


def test_a_turn_is_the_longest_of_the_usual_turn_and_the_biggest_unit_and_never_shorter_than_before(tmp_path):
    state = _state(tmp_path, {"a_step": 163.0})
    before = own_turn.as_before()
    assert own_turn.usual_seconds(state, "a_step") == 163.0 and own_turn.usual_seconds(state, "never_run") == 0.0
    assert own_turn.turn_for(state, "a_step") == max(163.0, before)
    assert own_turn.turn_for(state, "a_step", 310.5) == max(310.5, before)        # the unit is the longer
    assert own_turn.turn_for(state, "never_run") == before                        # nothing measured: as before
    assert own_turn.turn_for(tmp_path / "no_state", "a_step") == before           # no record of costs at all


def test_the_three_steps_say_their_own_turn_to_the_side_steps_door(tmp_path, monkeypatch):
    from warp2.corpus.convert import webs
    state = _state(tmp_path, {"dehydrate_what_is_not": 163.0, "find_what_needs_tags": 86.0, "keep_in_the_pieces_book": 344.0})
    monkeypatch.setattr(webs, "kept_now", lambda _state: {"seconds": 310.5})
    shared = SimpleNamespace(state=state, root=tmp_path)
    before = own_turn.as_before()
    for kind, wanted in ((DehydrateRestStep, 310.5), (NeedsTagsStep, 86.0), (PiecesBookStep, 344.0)):
        step = kind(shared)
        step.share = 0.05
        assert SideTurns._turn_seconds(step) == max(wanted, before) > before
    monkeypatch.setattr(webs, "kept_now", lambda _state: {})                      # no picture kept yet
    assert DehydrateRestStep(shared).turn_seconds() == max(163.0, before)


def test_a_picture_that_goes_on_block_by_block_has_its_longest_block_as_the_unit(tmp_path, monkeypatch):
    # BUILD_LOG 2820: the 12-09 picture took 11848 s whole but its longest block 2663 s; the step's turn was the
    # whole picture (3.6 h holding the runner). A picture goes on from where it stopped, so a block is the unit.
    from warp2.corpus.convert import webs
    state = _state(tmp_path, {"dehydrate_what_is_not": 2950.5})
    shared = SimpleNamespace(state=state, root=tmp_path)
    before = own_turn.as_before()
    monkeypatch.setattr(webs, "kept_now", lambda _state: {"seconds": 11848.1, "longest_block_seconds": 2663.0})
    assert DehydrateRestStep(shared).turn_seconds() == max(2950.5, 2663.0, before)
    monkeypatch.setattr(webs, "kept_now", lambda _state: {"seconds": 11848.1, "longest_block_seconds": 4000.0})
    assert DehydrateRestStep(shared).turn_seconds() == max(4000.0, before)       # a longer block still fits whole
