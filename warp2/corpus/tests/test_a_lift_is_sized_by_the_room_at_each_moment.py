# WARP3/warp2/corpus/tests/test_a_lift_is_sized_by_the_room_at_each_moment.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/
#              test_a_lift_is_sized_by_the_room_at_each_moment.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/corpus/convert/memory.py; warp2/corpus/convert/
#              state_text.py; warp2/room/side_step_jobs.py.
#  Description:
#    THE WARP CANNOT TAKE THE MACHINE LOW BY AIMING AT ROOM IT NO LONGER HAS.
#      * One lift of a part is sized by the ROOM SYSTEM's own reading - the
#        memory free less the room owed to the rest of the machine - not by
#        free memory alone.
#      * What fits is asked again for every thing a part takes in, so a lift
#        that opened while the machine was roomy closes as soon as what is
#        free now says it should.
#      * A side step whose work sizes itself that way needs no lump of memory
#        spare before it may start.
#  User intention (Andrew, 2026-11-29 15:19): "The warp should not be able to
#    run low on RAM because of the moment to moment adaptation." 2026-11-09
#    18:37: "it needs to do checks, and if it doesn't have enough, it needs to
#    adjust ... adaptive all the way down to the hardware." BUILD_LOG 2426.
# ============================================================================
"""A lift of a part is sized by the room at each moment, and a job that sizes itself needs no lump spare."""
from pathlib import Path

from warp2.corpus.convert import memory as room
from warp2.corpus.convert import state_text
from warp2.corpus.convert.memory import BYTES_A_TAG, room_for_a_lift, tags_that_fit
from warp2.room.side_step_jobs import SIZE_THEMSELVES, SideStepJob


class _Budget:
    """Intention: the room system said out loud - what a new piece of work may take, and whether free was read."""

    def __init__(self, new: int, known: bool = True) -> None:
        self.new, self.known = int(new), bool(known)

    def reading(self, held: bool = True) -> dict:
        return {"new": self.new, "free_known": self.known, "free": self.new, "owed": 0, "held": 0}


def test_a_lift_takes_half_of_what_a_new_piece_of_work_may_take(monkeypatch):
    # Intention: the room owed to the rest of the machine is already out of `new`, so half of it is the lift's.
    monkeypatch.setattr("warp2.room.budget.Budget", lambda *a, **k: _Budget(8 * 2**30))
    assert room_for_a_lift() == 4 * 2**30
    assert tags_that_fit() == 4 * 2**30 // BYTES_A_TAG


def test_a_lift_falls_with_the_room_and_rises_again_with_it(monkeypatch):
    # Intention: moment to moment - the same question asked twice gives two different answers when the machine
    # changed in between. This is what the corpus asks for every thing it takes in.
    room_now = {"new": 8 * 2**30}
    monkeypatch.setattr("warp2.room.budget.Budget", lambda *a, **k: _Budget(room_now["new"]))
    was = tags_that_fit()
    room_now["new"] = 1 * 2**30
    tight = tags_that_fit()
    room_now["new"] = 12 * 2**30
    roomy = tags_that_fit()
    assert tight < was < roomy


def test_free_memory_alone_is_the_fallback_when_the_room_cannot_be_read(monkeypatch):
    # Intention: nothing is guessed - when the room system cannot read free memory, the lift falls back to half of
    # free memory, as it was before, rather than to nought (which would stop the warp keeping anything small).
    monkeypatch.setattr("warp2.room.budget.Budget", lambda *a, **k: _Budget(0, known=False))
    monkeypatch.setattr(room, "free_bytes", lambda: 6 * 2**30)
    assert room_for_a_lift() == 3 * 2**30


def test_a_part_closes_the_moment_the_room_tightens(tmp_path, monkeypatch):
    # Intention: the defect this closes. A turn opened its group while the machine was roomy, and every piece after
    # that was added against the old target even as the room fell away. Here the room falls after the first piece
    # and the part is put in at once, instead of growing to a size the machine no longer has.
    state = tmp_path / "state"
    (state / "text").mkdir(parents=True)
    put_in = []
    turn = state_text.TextTurn(state, say=lambda _line: None)
    monkeypatch.setattr(type(turn), "_put_in", lambda _self, collection, g: put_in.append(g["held"]) or
                        g.update(group=[], held=0, waiting=[], stamps=[], worth=0))
    room_now = {"fits": 10 ** 9}
    monkeypatch.setattr(state_text, "tags_that_fit", lambda: room_now["fits"])
    group = turn._group("text", False)
    group["fits"] = room_now["fits"] // turn.of
    for at in range(3):
        path = state / "text" / f"a{at}.txt"
        path.write_bytes(b"a line of text, said over and over\n" * 200)
        turn._one("text", path, path.stat().st_mtime_ns, path.stat().st_size, handed=[])
        room_now["fits"] = 1          # the machine tightens right after the first file
    assert put_in, "the part was never put in, so the lift never noticed the room falling away"


def test_a_side_step_that_sizes_itself_needs_no_lump_spare():
    # Intention: dehydrate_what_is_not peaked at 7.3 GB once and could never be started again on a 16 GB machine
    # shared with other programs. A job that sizes itself takes whatever is spare, so it cannot be shut out.
    assert "dehydrate_what_is_not" in SIZE_THEMSELVES
    for verb in SIZE_THEMSELVES:
        assert SideStepJob(verb).adapts is True
    assert SideStepJob("keep_in_the_pieces_book").adapts is False
