# WARP3/warp2/work/side/tests/test_a_turn_is_not_a_chunk.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_turn_is_not_a_chunk.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/pace.py (Pace); warp2/work/side/asked.py
#              (AskedImageStep - its loop bounded by the pace);
#              projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    THE SHARED PACE, AND THE TURN THAT IS NOT A CHUNK. A step that does the
#    same small thing over and over does as many as its turn has time for and
#    leaves the rest where the next turn picks it up. Measured 2026-12-01:
#    make_asked_image averaged 8,008 s a turn over 73 turns against the ~900 s
#    it was given, because its loop ran until the picture was finished; the
#    side lane's 55 steps took 65 hours to come round, so the steps at the
#    back of it had a turn once in two or three days.
#  User intention (Andrew, project rules): "smooth. This is where nothing is
#    done in chunks." BUILD_LOG 2472, 2479.
# ============================================================================
"""The shared pace, and the picture turn it bounds."""
from pathlib import Path

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.work.side.pace import Pace


def test_the_warm_up_is_measured_apart_and_this_turn_is_the_pace():
    """Intention: the first piece of a turn pays for getting ready and is not what a piece costs."""
    kept = {}
    pace = Pace(kept, "seconds_a_part")
    pace.measured(184.6, warming=True)
    pace.measured(17.8)
    pace.measured(18.2)
    assert kept["seconds_a_part_warming"] == {"n": 1, "mean": 184.6}
    assert kept["seconds_a_part"]["n"] == 2 and round(pace.pace(), 1) == 18.0
    assert pace.said() == {"seconds_a_piece": 18.0, "pieces_this_turn": 2, "seconds_warming": 184.6}


def test_the_kept_mean_stands_in_until_this_turn_has_measured_one():
    kept = {"seconds_a_part": {"n": 9, "mean": 740.0}}
    pace = Pace(kept, "seconds_a_part")
    assert round(pace.pace(), 1) == 740.0
    pace.measured(60.0)
    assert round(pace.pace(), 1) == 60.0


def test_with_no_turn_open_there_is_no_one_more():
    pace = Pace({"seconds_a_part": {"n": 1, "mean": 1.0}}, "seconds_a_part")
    assert pace.one_more() is False


def test_a_turn_stops_when_what_is_left_is_less_than_a_piece():
    """Intention: the whole point - the loop ends on the turn, not on the work being finished."""
    with turn(30.0):
        pace = Pace({"seconds_a_part": {"n": 1, "mean": 100.0}}, "seconds_a_part")
        assert pace.one_more() is False                     # a piece costs more than the turn has
        quick = Pace({"seconds_a_part": {"n": 1, "mean": 0.0}}, "seconds_a_part")
        assert quick.one_more() is True                     # a piece that costs nothing fits


def test_the_picture_step_stops_on_its_turn_and_says_its_pace(tmp_path, monkeypatch):
    """Intention: the picture loop runs part after part while the turn lasts, and no further. A stand-in part
    takes a tenth of a second, so a tenth-of-a-second turn gets one or two and not the hundreds it would run to
    if nothing bounded it."""
    import time as _time

    from warp2.work.side import asked as asked_module

    class _Shared:
        """Intention: the little of the lane a turn needs here."""

        def __init__(self, state) -> None:
            self.state = Path(state)
            self.root = Path(state).parent
            self.loop = None
            self.said = []

        def tell(self, *args, **kinds) -> None:
            self.said.append(args)

    step = object.__new__(asked_module.AskedImageStep)
    step.shared = _Shared(tmp_path / "state")
    monkeypatch.setattr(asked_module, "_requests", lambda _shared: None)
    done = {"at": 0}

    def one_part():
        """Intention: a part that always leaves more to do, so only the turn can end the loop."""
        done["at"] += 1
        _time.sleep(0.1)
        return {"part": "a part", "done": False}

    step._one_turn = one_part
    with turn(0.35):
        said = step.body()
    assert 1 <= said["parts_this_turn"] <= 4                # the turn ended it, not the work
    assert said["pieces_this_turn"] == said["parts_this_turn"] - 1   # the first was the warm-up
    assert said["seconds_a_piece"] >= 0.0
    assert (step._pace_file()).is_file()                    # and the pace is kept for the next turn


# Intention (BUILD_LOG 2480, measured 2026-12-01): nine side steps are also odd jobs, done in spare memory by
# another process, and an odd job's turn was never written in the lane's own book. So the lane read
# keep_in_the_pieces_book as having waited 3,924 minutes when state/room/side_step_turns.json showed it had run
# twelve minutes before, and "who waited longest goes next" was being decided on half the record.

def test_an_odd_jobs_turn_counts_as_a_turn_in_the_lanes_book(tmp_path):
    import json
    import time

    from warp2.work.side.turn_book import TurnBook
    state = tmp_path / "state"
    (state / "work").mkdir(parents=True)
    (state / "room").mkdir(parents=True)
    now = time.time()
    (state / "work" / "side_turns.json").write_text(
        json.dumps({"keep_in_the_pieces_book": now - 60 * 60 * 65, "keep_papers_whole": now - 60 * 60 * 65,
                    "train_eye": now - 60}), encoding="utf-8")
    book = TurnBook(state / "work" / "side_turns.json")
    assert book.waited("keep_in_the_pieces_book") > 60 * 60 * 60    # with no odd-job book, as it was
    (state / "room" / "side_step_turns.json").write_text(
        json.dumps({"keep_in_the_pieces_book": now - 12 * 60}), encoding="utf-8")
    assert book.waited("keep_in_the_pieces_book") < 60 * 60         # the odd job's turn is a turn
    assert book.waited("keep_papers_whole") > 60 * 60 * 60          # the one really waiting is untouched
    # and the one really waiting now goes first
    assert book.longest_waiting(["train_eye", "keep_in_the_pieces_book", "keep_papers_whole"])[0] \
        == "keep_papers_whole"


def test_a_step_never_run_anywhere_still_waits_longest(tmp_path):
    import json
    import time

    from warp2.work.side.turn_book import TurnBook
    state = tmp_path / "state"
    (state / "work").mkdir(parents=True)
    (state / "room").mkdir(parents=True)
    (state / "work" / "side_turns.json").write_text(json.dumps({"train_eye": time.time() - 60}), encoding="utf-8")
    (state / "room" / "side_step_turns.json").write_text(json.dumps({"dig_the_mine": time.time()}), encoding="utf-8")
    book = TurnBook(state / "work" / "side_turns.json")
    assert book.waited("never_run_at_all") == float("inf")
    assert book.longest_waiting(["train_eye", "dig_the_mine", "never_run_at_all"])[0] == "never_run_at_all"


def test_an_unreadable_odd_job_book_leaves_the_lane_as_it_was(tmp_path):
    import json
    import time

    from warp2.work.side.turn_book import TurnBook
    state = tmp_path / "state"
    (state / "work").mkdir(parents=True)
    (state / "room").mkdir(parents=True)
    now = time.time()
    (state / "work" / "side_turns.json").write_text(json.dumps({"train_eye": now - 300}), encoding="utf-8")
    (state / "room" / "side_step_turns.json").write_text("not json at all", encoding="utf-8")
    book = TurnBook(state / "work" / "side_turns.json")
    assert 299 <= book.waited("train_eye") <= 400
