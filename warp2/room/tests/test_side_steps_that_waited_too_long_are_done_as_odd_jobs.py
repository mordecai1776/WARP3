# WARP3/warp2/room/tests/test_side_steps_that_waited_too_long_are_done_as_odd_jobs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_side_steps_that_waited_too_long_are_done_as_odd_jobs.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/side_step_jobs.py, warp2/room/odd_jobs.py, warp2/room/budget.py.
#  Description:
#    A side step whose body needs only the state has work as an odd job when it has waited longer than the side
#    steps wait on the whole, and not while the runner is doing it; one turn of its body is run, and when is kept;
#    while it runs the runner is told; a job higher on the list with work makes the running one stop.
#  User intention (Andrew, 2026-11-26 23:26): "do odd jobs that would be done other places". BUILD_LOG 2311.
# ============================================================================
"""Starved side steps get their turn in spare memory; the list stays in order while a job runs."""
from __future__ import annotations

import time

import json
import os

from warp2.room import side_step_jobs
from warp2.room.budget import Budget
from warp2.room.odd_job import OddJob, room_folder
from warp2.room.odd_jobs import JOBS, Slot, look
from warp2.room.side_step_jobs import BODIES, SideStepJob, running_as_odd_job


def _book(state, turns: dict) -> None:
    """Intention: the runner's book of turns, made up for the test."""
    (state / "work").mkdir(parents=True, exist_ok=True)
    (state / "work" / "side_turns.json").write_text(json.dumps(turns), encoding="utf-8")


def test_the_side_steps_are_on_the_list_between_the_transfer_and_the_mines():
    names = [job.name for job in JOBS]
    # BUILD_LOG 2391: the take-out of old evidence stands between the side steps and the old vault.
    # BUILD_LOG 2427: the three mines go last, after everything that can be finished - the lab's, the
    # compression mine's, then the vault's. They always have more to dig, so they take what is left.
    assert names[0] == "transfer"
    assert names[-5:] == ["take_out_old_evidence", "the_old_vault", "dig_the_lab", "dig_the_compression",
                          "dig_the_mine"]
    # BUILD_LOG 2591: the owed read-back of the Eye's book stands right after the side steps.
    assert names[-6] == "eye_book_readback"
    assert set(names[1:-6]) == set(BODIES)


def test_a_step_has_work_only_when_it_has_waited_longer_than_the_others_do(tmp_path):
    job = SideStepJob("find_what_needs_tags", clock=lambda: 1000.0)
    _book(tmp_path, {"a": 900.0, "b": 950.0, "find_what_needs_tags": 100.0, "phase:wiring": 1.0})
    assert job.waits(tmp_path)                                    # waited 900; the mean wait is about 350
    _book(tmp_path, {"a": 900.0, "b": 950.0, "find_what_needs_tags": 990.0})
    assert not job.waits(tmp_path)                                # it just had a turn
    _book(tmp_path, {"a": 900.0, "b": 950.0, "find_what_needs_tags": 100.0})
    (tmp_path / "lanes").mkdir()
    (tmp_path / "lanes" / "continuous.now.json").write_text(json.dumps({"doing": "find_what_needs_tags"}), encoding="utf-8")
    assert not job.waits(tmp_path)                                # the runner is doing it now


def test_one_turn_of_the_body_is_run_and_the_runner_is_told_while_it_runs(tmp_path, monkeypatch):
    seen = {}

    def body_of(state):
        def body():
            seen["told"] = running_as_odd_job(state, "find_what_needs_tags")
            return {"did": "looked"}
        return body
    monkeypatch.setitem(side_step_jobs.BODIES, "find_what_needs_tags", body_of)
    job, said = SideStepJob("find_what_needs_tags", clock=lambda: 1000.0), []
    _book(tmp_path, {"a": 900.0, "find_what_needs_tags": 100.0})
    job.work(tmp_path, lambda: False, said.append)
    assert seen["told"] is True and not running_as_odd_job(tmp_path, "find_what_needs_tags")
    assert "looked" in said[0] and job.last(tmp_path) == 1000.0 and not job.waits(tmp_path)
    assert json.loads((room_folder(tmp_path) / "side_step.now.json").read_text(encoding="utf-8")) == {}


def test_a_job_higher_on_the_list_with_work_makes_the_running_one_stop(tmp_path):
    class _Job(OddJob):
        def __init__(self, name, has_work):
            self.name, self.has_work = name, has_work

        def waits(self, state):
            return self.has_work
    top, low = _Job("top", False), _Job("low", True)
    room = Budget(free=lambda: 8 * 2 ** 30, owed=lambda: 2 ** 30, held=lambda: 0)
    how = dict(jobs=(top, low), start=lambda state, job: os.getpid(), alive=lambda pid: True, taken=lambda pid: 0)
    assert look(tmp_path, room, **how)["job"] == "low"
    assert look(tmp_path, room, **how)["did"] == "running"
    top.has_work = True
    # (BUILD_LOG 2585) and the running job is past starting: it has said a line of its own since it took the slot
    with (room_folder(tmp_path) / "odd_job_low.log").open("a", encoding="utf-8") as log:
        log.write("odd job low: started in spare memory\nkept a piece\n")
    assert look(tmp_path, room, **how)["did"] == "asked to stop" and Slot(tmp_path).stop_asked()


def _said(state, said: dict) -> None:
    """Intention: what the side steps last answered when done as odd jobs, made up for the test."""
    from warp2.record.kept_file import write_kept
    write_kept(room_folder(state) / side_step_jobs.SAID, said)


def _here(state, turns: dict) -> None:
    """Intention: when each side step was last done as an odd job, made up for the test."""
    from warp2.record.kept_file import write_kept
    write_kept(room_folder(state) / "side_step_turns.json", turns)


# Intention (BUILD_LOG 2538): the steps that need only the state folder - what these two tests are about - and the
# store steps added beside them, here just done and with nothing left, so they stand aside.
STATE_ONLY = ("dehydrate_what_is_not", "find_what_needs_tags", "keep_in_the_pieces_book")
# (2026-12-03) and the Eye's book kept compressed: just done, and nothing left - no tensor made smaller, no room
# given back, less room than tensors.
STORE_STEPS_JUST_DONE = {"write_the_warps_own_notes": 995.0, "combine_the_layers": 995.0, "keep_papers_whole": 995.0,
                         "keep_eye_book_small": 995.0, "check_the_inference_web": 995.0, "repair_the_tags": 995.0}
STORE_STEPS_NOTHING_LEFT = {"write_the_warps_own_notes": {"still_unread": 0},
                            "combine_the_layers": {"groups_still_waiting": 0}, "keep_papers_whole": {"wrote": 0},
                            "keep_eye_book_small": {"made_smaller": 0, "room_given_back": 0, "room_after": 1,
                                                    "tensor_bytes": 2},
                            # (BUILD_LOG 2603) and the passes over the inference web: no note left waiting.
                            "check_the_inference_web": {"waiting": 0},
                            # (BUILD_LOG 2613) and the deep tag repair: its round done.
                            "repair_the_tags": {"left_in_round": 0}}


def test_a_step_that_said_more_is_left_has_work_when_it_has_gone_longest_without_a_turn(tmp_path):
    """BUILD_LOG 2382: with 41,822 files not dehydrated the dehydrate job had no turn in spare memory - it had not
    waited longer than the mean of every step, so the jobs below it took the slot."""
    clock = lambda: 1000.0
    _book(tmp_path, {"a": 100.0, "b": 100.0})                                     # the mean wait is 900: by the old rule nobody has waited
    _here(tmp_path, {"dehydrate_what_is_not": 700.0, "find_what_needs_tags": 800.0, "keep_in_the_pieces_book": 900.0, **STORE_STEPS_JUST_DONE})
    _said(tmp_path, {"dehydrate_what_is_not": {"walk_pass_ended": False}, "find_what_needs_tags": {"finished": False},
                     "keep_in_the_pieces_book": {"waiting": 295}, **STORE_STEPS_NOTHING_LEFT})
    waits = {verb: SideStepJob(verb, clock).waits(tmp_path) for verb in STATE_ONLY}
    assert waits == {"dehydrate_what_is_not": True, "find_what_needs_tags": False, "keep_in_the_pieces_book": False}
    _here(tmp_path, {"dehydrate_what_is_not": 990.0, "find_what_needs_tags": 800.0, "keep_in_the_pieces_book": 900.0, **STORE_STEPS_JUST_DONE})
    waits = {verb: SideStepJob(verb, clock).waits(tmp_path) for verb in STATE_ONLY}   # it had its turn: the next one
    assert waits == {"dehydrate_what_is_not": False, "find_what_needs_tags": True, "keep_in_the_pieces_book": False}


def test_a_step_that_said_nothing_is_left_stands_aside_and_one_with_no_answer_yet_is_given_its_turn(tmp_path):
    clock = lambda: 1000.0
    _book(tmp_path, {"a": 100.0})
    _here(tmp_path, {"dehydrate_what_is_not": 700.0, "find_what_needs_tags": 800.0, "keep_in_the_pieces_book": 900.0, **STORE_STEPS_JUST_DONE})
    _said(tmp_path, {"dehydrate_what_is_not": {"walk_pass_ended": True, "kinds_waiting": 0, "text_files_not_looked_at": 0},
                     "find_what_needs_tags": {"finished": True}, "keep_in_the_pieces_book": {"waiting": 0},
                     **STORE_STEPS_NOTHING_LEFT})
    assert not any(SideStepJob(verb, clock).waits(tmp_path) for verb in BODIES)   # all done: the jobs below go
    _said(tmp_path, {"find_what_needs_tags": {"finished": True}, "keep_in_the_pieces_book": {"waiting": 0},
                     **STORE_STEPS_NOTHING_LEFT})
    assert SideStepJob("dehydrate_what_is_not", clock).waits(tmp_path)            # no answer yet: not known, so a turn
    assert side_step_jobs.more_left("dehydrate_what_is_not", {"walk_pass_ended": True, "kinds_waiting": 3})
    assert not side_step_jobs.more_left("some_other_step", {"anything": 1})


def test_what_a_step_said_is_kept_after_its_turn(tmp_path, monkeypatch):
    from warp2.record.kept_file import read_kept
    monkeypatch.setitem(side_step_jobs.BODIES, "keep_in_the_pieces_book", lambda state: (lambda: {"did": "kept", "waiting": 7}))
    job = SideStepJob("keep_in_the_pieces_book", clock=lambda: 1000.0)
    job.work(tmp_path, lambda: False, lambda line: None)
    assert read_kept(room_folder(tmp_path) / side_step_jobs.SAID, dict)["keep_in_the_pieces_book"] == {"did": "kept", "waiting": 7}
    assert side_step_jobs.more_left("keep_in_the_pieces_book", {"did": "kept", "waiting": 7})



def test_a_store_step_runs_its_own_body_with_a_store_opened_and_closed_for_the_turn(tmp_path):
    """BUILD_LOG 2538: a step that needs the store is handed one for the turn, runs as it does in the runner, and
    the store is closed after - also when the body breaks."""
    from warp2.room.store_step_jobs import StoreStepBody
    from warp2.work.side.step import Step
    seen = {"closed": 0, "told": []}

    class _Store:
        def close(self):
            seen["closed"] += 1

    class _Reads(Step):
        verb = "reads_the_store"

        def body(self):
            seen["store"], seen["state"] = self.shared.loop.store, self.shared.state
            self.shared.tell("a line")
            return {"did": "read"}

    class _Breaks(Step):
        verb = "breaks"

        def body(self):
            raise RuntimeError("broke")

    one = _Store()
    assert StoreStepBody(_Reads, tmp_path, say=seen["told"].append, open_store=lambda state: one)() == {"did": "read"}
    # BUILD_LOG 2543: the step is handed the store behind the one that keeps when its first write landed.
    assert seen["store"]._store is one and seen["state"] == tmp_path and seen["told"] == ["a line"]
    assert seen["closed"] == 1
    try:
        StoreStepBody(_Breaks, tmp_path, open_store=lambda state: one)()
    except RuntimeError:
        pass
    else:
        raise AssertionError("the body's own error must come out")
    assert seen["closed"] == 2


def test_the_store_steps_say_what_is_left_and_a_step_never_measured_takes_the_middle_turn(tmp_path):
    """BUILD_LOG 2538."""
    assert {"write_the_warps_own_notes", "combine_the_layers", "keep_papers_whole"} <= set(BODIES)
    assert side_step_jobs.more_left("write_the_warps_own_notes", {"still_unread": 9})
    assert not side_step_jobs.more_left("write_the_warps_own_notes", {"still_unread": 0})
    assert side_step_jobs.more_left("combine_the_layers", {"groups_still_waiting": 2})
    assert not side_step_jobs.more_left("combine_the_layers", {"groups_still_waiting": 0})
    assert side_step_jobs.more_left("keep_papers_whole", {"wrote": 4})
    assert not side_step_jobs.more_left("keep_papers_whole", {"wrote": 0})
    (tmp_path / "deadlines.json").write_text(json.dumps(
        {"a": {"mean": 10.0}, "b": {"mean": 30.0}, "c": {"mean": 5000.0}, "keep_papers_whole": {"mean": 7.0}}),
        encoding="utf-8")
    assert SideStepJob("keep_papers_whole").usual(tmp_path) == 7.0          # its own measure, when it has one
    assert SideStepJob("combine_the_layers").usual(tmp_path) == 30.0        # never measured: the middle of the others
    (tmp_path / "deadlines.json").write_text("{}", encoding="utf-8")
    assert SideStepJob("combine_the_layers").usual(tmp_path) is None        # nothing measured at all: no end, as before


def test_a_store_steps_turn_is_counted_from_its_first_write_and_ended_by_the_stop():
    """BUILD_LOG 2543: measured on the live store, a fresh process pays 72 to 120 s for its first write; a 66 s
    turn counted from the start wrote one note of 14,776."""
    from warp2.room.store_step_jobs import FirstWriteSeen, WarmTurn

    class _Store:
        wrote = 0

        def assert_fact(self, *args, **more):
            self.wrote += 1
            return "key"

        def other(self):
            return "the store's own"

    at = {"now": 100.0}
    seen = FirstWriteSeen(_Store(), clock=lambda: at["now"])
    assert seen.other() == "the store's own" and seen.landed is None
    stop = {"asked": False}
    clock = WarmTurn(seen, 0.05, stop=lambda: stop["asked"])
    assert not clock.over() and clock.left() == 0.05                      # not warm: no end of its own
    time.sleep(0.1)
    assert not clock.over()                                               # however long the first write takes
    assert seen.assert_fact("a", "has") == "key" and seen.landed == 100.0
    assert not clock.over()                                               # warm now: its seconds begin
    time.sleep(0.1)
    assert clock.over()                                                   # and run out
    waiting = WarmTurn(FirstWriteSeen(_Store()), 60.0, stop=lambda: stop["asked"])
    assert not waiting.over()
    stop["asked"] = True
    assert waiting.over()                                                 # the keeper's stop ends it at once


def test_the_odd_job_hands_a_store_step_its_seconds_and_its_stop(tmp_path, monkeypatch):
    seen = {}

    class _Body:
        keeps_its_own_turn = True

        def __call__(self, seconds=None, stop=None):
            from projects.behemoth_eye.eye.turn_clock import current
            seen.update(seconds=seconds, stop=stop, turn_open=current() is not None)
            return {"wrote": 3}

    monkeypatch.setitem(side_step_jobs.BODIES, "keep_papers_whole", lambda state: _Body())
    (tmp_path / "deadlines.json").write_text(json.dumps({"keep_papers_whole": {"mean": 7.0}}), encoding="utf-8")
    stop = lambda: False
    SideStepJob("keep_papers_whole").work(tmp_path, stop, lambda line: None)
    assert seen == {"seconds": 7.0, "stop": stop, "turn_open": False}


def test_the_work_is_given_at_least_as_long_as_getting_ready_took():
    """BUILD_LOG 2543: a 9 s turn after 90 s of getting ready kept one paper every 99 s."""
    from warp2.room.store_step_jobs import FirstWriteSeen, WarmTurn

    class _Store:
        def assert_fact(self, *args, **more):
            return "key"

    seen = FirstWriteSeen(_Store())
    clock = WarmTurn(seen, 0.01)
    time.sleep(0.2)                                   # getting ready: far longer than the turn it was given
    seen.assert_fact("a", "has")
    assert not clock.over()
    time.sleep(0.05)
    assert not clock.over()                           # past the 0.01 s it was given, inside the 0.2 s it earned
    time.sleep(0.25)
    assert clock.over()


def test_a_step_with_more_left_is_not_held_back_by_an_older_one_with_nothing_left(tmp_path):
    """BUILD_LOG 2546: the step gone longest said nothing was left, and for twelve hours no side step had work."""
    clock = lambda: 1000.0
    _book(tmp_path, {"a": 100.0})                                          # the mean wait is 900: nobody has waited that
    _here(tmp_path, {"keep_in_the_pieces_book": 700.0, "dehydrate_what_is_not": 800.0, "find_what_needs_tags": 900.0,
                     **STORE_STEPS_JUST_DONE})
    _said(tmp_path, {"keep_in_the_pieces_book": {"waiting": 0}, "dehydrate_what_is_not": {"walk_pass_ended": False},
                     "find_what_needs_tags": {"finished": False}, **STORE_STEPS_NOTHING_LEFT})
    waits = {verb: SideStepJob(verb, clock).waits(tmp_path) for verb in STATE_ONLY}
    assert waits == {"dehydrate_what_is_not": True, "find_what_needs_tags": False, "keep_in_the_pieces_book": False}


def test_the_eyes_book_is_kept_compressed_as_an_odd_job_while_it_has_more_to_do():
    """2026-12-03: the book the Eye runs from stood uncompressed because its step had 23 turns in ten days."""
    from warp2.room.side_step_jobs import more_left
    assert "keep_eye_book_small" in BODIES
    assert more_left("keep_eye_book_small", {"made_smaller": 3, "room_after": 1, "tensor_bytes": 2})
    assert more_left("keep_eye_book_small", {"made_smaller": 0, "room_given_back": 5, "room_after": 1, "tensor_bytes": 2})
    assert more_left("keep_eye_book_small", {"made_smaller": 0, "room_given_back": 0, "room_after": 9, "tensor_bytes": 2})
    assert not more_left("keep_eye_book_small", {"made_smaller": 0, "room_given_back": 0, "room_after": 1, "tensor_bytes": 2})
    assert more_left("keep_eye_book_small", None), "no answer yet: it is given its turn to find out"
