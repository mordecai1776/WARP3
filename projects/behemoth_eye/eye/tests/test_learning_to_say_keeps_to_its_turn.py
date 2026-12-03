# WARP3/projects/behemoth_eye/eye/tests/test_learning_to_say_keeps_to_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_learning_to_say_keeps_to_its_turn.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye: learn_to_say,
#              _within_turn, _recheck), eye/eye.py (Eye.within — the turn's
#              clock), eye/heads (WEB); torch.
#  Description:
#    Teaching the Eye to say an answer works out a quiet look per word of
#    every answer it still cannot say. Inside a turn whose time has run out,
#    only the shortest answer it cannot say is worked out and taught
#    (BUILD_LOG 2470: shortest first, not newest first); the rest keep their
#    lessons and wait their turn. With no turn, every answer is taught.
#  2026-12-02 (BUILD_LOG 2533): the first test brought into line with 2470.
#  User intention (Andrew, 2026-10-02): "long waits for a possible failure
#    are not acceptable — split work into more small directed parts".
#    Measured 2026-11-02: one train_chat turn ran past two hours inside
#    learn_to_say (15 kept answers, 3320 looks a lesson). BUILD_LOG 1090.
# ============================================================================
from __future__ import annotations

import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class _Speaker:
    """Intention: a stand-in say action that learns nothing and says nothing right, so every answer stays in the set."""

    def learn(self, rows, wanted, holdable=None) -> None:
        """Intention: the rows it was taught, kept for the test to count."""
        self.taught = list(wanted)

    def read(self, rows, aside=True):
        """Intention: always a word no answer has (`aside` as the real say pair takes it, BUILD_LOG 1102)."""
        return [{"x": 1.0} for _ in range(len(rows))]


def _warp():
    """Intention: an Eye with no folder, whose rows are counted and cost nothing, and three kept answers."""
    warp = WarpEye(None)
    warp.built = []

    def rows(entry, prompt, tags):
        """Intention: one small row per word and rest, with the answer it was built for written down."""
        warp.built.append(tuple(entry["words"]))
        return torch.zeros(len(entry["words"]) + 1, 3)

    warp._say_rows = rows
    speaker = _Speaker()
    warp._speaker = lambda words, width: speaker
    warp.to_say = [{"prompt": ["a"], "words": ["one"], "lessons": 4},
                   {"prompt": ["b"], "words": ["two", "words"], "lessons": 3},
                   {"prompt": ["c"], "words": ["three"], "lessons": 2}]
    return warp, speaker


def _prompt(warp):
    """Intention: a real prompt piece, as the chat's learning hands it."""
    return warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)


def test_a_turn_that_has_ended_teaches_only_the_shortest_answer():
    # Intention (BUILD_LOG 2470, then 2533): the shortest answer it still cannot say goes first, not the newest.
    # Inside a turn that has ended, only that one is worked out and taught; the rest, the new answer among them,
    # keep their lessons and wait their turn. Nothing is thrown away.
    warp, speaker = _warp()
    prompt = _prompt(warp)
    with warp.eye.within(1e-6):
        time.sleep(0.1)  # Intention: past the clock on any machine (Windows reads time.monotonic in ~16 ms ticks).
        warp.learn_to_say(prompt, ["hello", "friend"])
    assert warp.built == [("one",)]
    assert speaker.taught[:1] == ["one"] and "hello" not in speaker.taught
    kept = {tuple(e["words"]): e["lessons"] for e in warp.to_say}
    assert kept == {("one",): 5, ("two", "words"): 3, ("three",): 2, ("hello", "friend"): 0}


def test_with_no_turn_every_answer_is_taught_as_before():
    warp, speaker = _warp()
    warp.learn_to_say(_prompt(warp), ["hello", "friend"])
    assert sorted(warp.built) == sorted([("hello", "friend"), ("one",), ("two", "words"), ("three",)])
    kept = {tuple(e["words"]): e["lessons"] for e in warp.to_say}
    assert kept == {("one",): 5, ("two", "words"): 4, ("three",): 3, ("hello", "friend"): 1}


def test_a_watched_answer_not_read_before_the_turn_ends_stays_watched():
    warp, _ = _warp()
    warp.to_say = []
    warp.watched = [{"prompt": ["w"], "words": ["kept"], "lessons": 3, "right": 1}]
    with warp.eye.within(1e-6):
        time.sleep(0.1)  # Intention: past the clock on any machine (Windows reads time.monotonic in ~16 ms ticks).
        warp._recheck(_Speaker(), [], None, None, [])
    assert warp.watched == [{"prompt": ["w"], "words": ["kept"], "lessons": 3, "right": 1}]
    assert warp.built == []
