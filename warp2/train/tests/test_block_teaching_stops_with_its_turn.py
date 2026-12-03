# WARP3/warp2/train/tests/test_block_teaching_stops_with_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_block_teaching_stops_with_its_turn.py
#  Used by   : pytest (run_tests.py).
#  Uses      : warp2/train/block_pairs.py (BlockPairs.teach, note),
#              projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    The block teaching does not start another domain once its turn is over,
#    and a domain the turn did not reach is not marked as taught.
#  User intention (Andrew):
#    2026-11-09 22:53: "All work on the warp should use a set amount of
#    compute and be built to do so."
#    2026-11-10 17:10: "Put it in everywhere"
# ============================================================================
"""The block teaching ends with its turn (BUILD_LOG 1500)."""
from __future__ import annotations

import time
from types import SimpleNamespace

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.train.block_pairs import BlockPairs


class _Pair:
    """Intention: a stand-in pair whose held-back check says it was asked."""

    def check(self) -> dict:
        """Intention: a fixed held-back answer."""
        return {"normal": {"accuracy": 1.0}, "inverse": {"accuracy": 1.0}}


class _Book:
    """Intention: a stand-in Eye whose lesson takes a known time."""

    def __init__(self, seconds: float) -> None:
        """Intention: keep how long one lesson takes and which domains were taught."""
        self.seconds, self.taught, self.saves = float(seconds), [], 0

    def learn(self, name, *_args, **_kwargs) -> None:
        """Intention: note the domain and take the lesson's time."""
        self.taught.append(name)
        time.sleep(self.seconds)

    def save(self) -> None:
        """Intention: count the saves."""
        self.saves += 1

    def pair(self, *_args):
        """Intention: the stand-in pair."""
        return _Pair()


ROWS = {name: ([["a"]], ["right"], [1.0]) for name in ("a", "b", "c", "d")}


def test_no_domain_is_started_once_the_turn_is_over(tmp_path, monkeypatch):
    """Intention: with the turn spent by the first domain, the others wait and are not checked."""
    book = _Book(0.3)
    monkeypatch.setattr(BlockPairs, "book", property(lambda self: book))
    with turn(0.2):
        checked = BlockPairs(tmp_path, None).teach(dict(ROWS))
    assert book.taught == ["blocks: a"]
    assert sorted(checked) == ["a"]
    assert book.saves == 1


def test_with_time_left_every_domain_is_taught(tmp_path, monkeypatch):
    """Intention: a turn with room teaches all of them, as before."""
    book = _Book(0.0)
    monkeypatch.setattr(BlockPairs, "book", property(lambda self: book))
    with turn(60.0):
        checked = BlockPairs(tmp_path, None).teach(dict(ROWS))
    assert sorted(checked) == ["a", "b", "c", "d"]


def test_with_no_turn_open_every_domain_is_taught(tmp_path, monkeypatch):
    """Intention: outside a turn nothing changes."""
    book = _Book(0.0)
    monkeypatch.setattr(BlockPairs, "book", property(lambda self: book))
    assert sorted(BlockPairs(tmp_path, None).teach(dict(ROWS))) == ["a", "b", "c", "d"]


def test_a_domain_not_reached_is_not_marked_taught(tmp_path, monkeypatch):
    """Intention: only the blocks of a taught domain get their history moved; the receipt names what was reached."""
    marked = []
    pairs = BlockPairs(tmp_path, None)
    pairs.sampler = SimpleNamespace(update_block_history=lambda **said: marked.append(said["block"].domain))
    blocks = [SimpleNamespace(domain=d, weight=1.0, subject=None, modalities=[]) for d in ("a", "b")]
    got = pairs.note(blocks, {"a": ROWS["a"], "b": ROWS["b"]},
                     {"a": {"normal": {"accuracy": 1.0}}}, 2, 2)
    assert marked == ["a"]
    assert got.domains == ["a"]


def test_each_domain_s_check_says_what_its_lesson_did(tmp_path, monkeypatch):
    """Intention (2026-11-22): beside each domain's held-back check, what its lesson did - so a part that answers one
    class because it gets one step a turn shows it."""
    book = _Book(0.0)
    book.learn = lambda name, *_a, **_k: {"task": {"taught": 1, "steps": 3, "fit_seconds": 0.5, "fit_rows": 4}}
    monkeypatch.setattr(BlockPairs, "book", property(lambda self: book))
    checked = BlockPairs(tmp_path, None).teach({"a": ROWS["a"]})
    assert checked["a"]["normal"] == {"accuracy": 1.0}
    assert checked["a"]["lesson"] == {"taught": 1, "steps": 3, "fit_seconds": 0.5, "fit_rows": 4}
