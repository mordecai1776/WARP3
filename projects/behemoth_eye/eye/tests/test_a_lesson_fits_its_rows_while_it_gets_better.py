# WARP2/projects/behemoth_eye/eye/tests/test_a_lesson_fits_its_rows_while_it_gets_better.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_a_lesson_fits_its_rows_while_it_gets_better.py
#  Used by   : pytest; WARP2/CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye: learn_to_say, _fit, _say_rows), eye/eye.py (Eye.within — the turn's
#              clock), eye/heads (WEB), pairs/pop_pair.py; torch; (stdlib) tempfile, time.
#  Description:
#    One lesson of learn_to_say works out its rows once (the costly part).
#    Inside a turn it then teaches the say pair those rows step after step
#    until every word is picked right or the turn ends. With the real say
#    pair one lesson inside a turn now says "hello , friend !" right; before,
#    one lesson was one step and got 4 of 5 words wrong. A pair that never
#    gets there stops when the turn ends. With no turn, or a turn that has
#    ended, it is one step, as before. The lesson count is unchanged; the
#    steps are counted beside it.
#  User intention (Andrew, 2026-10-16): "get everything in working order".
#    Measured 2026-11-02: the live say pair took one step a train_chat turn
#    (about 2.5 h) and needed 134 steps to say one answer. BUILD_LOG 1102.
# ============================================================================
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class _Gets:
    """Intention: a stand-in say pair whose wrong picks follow a list a test chose, one entry a step."""

    def __init__(self, wrong_after: list) -> None:
        """Intention: `wrong_after[k]` is how many rows it gets wrong after k steps (the last one holds after)."""
        self.wrong_after, self.steps, self.asides = wrong_after, 0, []

    def learn(self, rows, wanted, holdable=None) -> None:
        """Intention: one step."""
        self.steps += 1

    def read(self, rows, aside=True):
        """Intention: the first rows wrong ("x"), the rest right (rest, the word every row here wants)."""
        self.asides.append(aside)
        bad = self.wrong_after[min(self.steps, len(self.wrong_after) - 1)]
        return [{"x": 1.0} if i < bad else {REST: 1.0} for i in range(len(rows))]


def test_inside_a_turn_a_pair_is_taught_until_it_is_right():
    warp = WarpEye(None)
    pair = _Gets([5, 4, 3, 3, 3, 3, 2, 1, 0])
    with warp.eye.within(60.0):
        assert warp._fit(pair, torch.zeros(5, 2), [REST] * 5) == 8
    assert set(pair.asides) == {False}


def test_a_pair_that_never_gets_there_stops_when_the_turn_ends():
    warp = WarpEye(None)
    pair = _Gets([5, 4, 3])
    started = time.monotonic()
    with warp.eye.within(0.5):
        steps = warp._fit(pair, torch.zeros(5, 2), [REST] * 5)
    assert steps > 1 and time.monotonic() - started < 5.0


def test_with_no_turn_or_an_ended_one_it_is_one_step_as_before():
    warp = WarpEye(None)
    assert warp._fit(_Gets([5, 4, 3, 2, 1, 0]), torch.zeros(5, 2), [REST] * 5) == 1
    with warp.eye.within(1e-6):
        time.sleep(0.1)  # Intention: past the clock on any machine (Windows reads time.monotonic in ~16 ms ticks).
        assert warp._fit(_Gets([5, 4, 3, 2, 1, 0]), torch.zeros(5, 2), [REST] * 5) == 1


def test_one_lesson_inside_a_turn_teaches_the_real_say_pair_its_answer():
    """Intention: before BUILD_LOG 1102 one lesson was one step and 4 of 5 words were wrong; now it says them all."""
    torch.manual_seed(0)
    warp = WarpEye.for_state(Path(tempfile.mkdtemp()))
    hi = warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)
    words = ["hello", ",", "friend", "!"]
    with warp.eye.within(600.0):
        warp.learn_to_say(hi, words)
    entry = next(e for e in warp.to_say + warp.watched if e["words"] == words)
    assert entry["lessons"] == 1 and entry["steps"] > 1
    rows = warp._say_rows(entry, hi, entry["prompt"])
    wrong = sum(max(d, key=d.get) != w for d, w in zip(warp.speaker.read(rows, aside=False), words + [REST]))
    assert wrong == 0, f"{wrong} of 5 still wrong after {entry['steps']} steps"
    assert warp.watched and warp.watched[0]["words"] == words
    WarpEye.forget(warp.home)
