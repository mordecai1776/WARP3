# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_books_use_the_warps_own_compression.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_books_use_the_warps_own_compression.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/forms.py (Own, Lanes), eye/held_small/book.py (TensorBook), eye/held_small/epochs.py
#              (ModelSeparationEpochs), eye/held_small/own_tries.py (FormMine, BaseChoice, OwnSpeed),
#              eye/held_small/upkeep.py (_round); warp2/corpus/kinds/pieces.py (the warp's own compression); numpy.
#  Description:
#    The tensor books keep tensors by the warp's own compression (form 7): a tensor's byte lanes through the pieces
#    book, read back the same, alone or as its difference from a base (another version of the same weights) - which
#    is far smaller for a version saved again; no new lane is coded by the zip coder. A tensor in form 5 (zip-style) is moved to form 7. The epochs try the
#    forms in the order mined for each kind of tensor, never-tried first, and count every try. A tensor the epoch has
#    not the time (or room) for is owed a try of the warp's own form, taken by a later epoch that has it. Every kind of upkeep work gets its go each round.
#  User intention (Andrew, 2026-11-24 12:52: "It should be useing the warps internal form of compression and it should
#    be mining better forms for things. It should be an entire system"). BUILD_LOG 2234.
# ============================================================================
"""The tensor books use the warp's own compression and mine which form suits what."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.forms import Lanes, Own
from behemoth_eye.eye.held_small.own_tries import BaseChoice, FormMine, OwnSpeed


def _weights(seed: int, rows: int = 64) -> np.ndarray:
    """Intention: trained-like weights - few distinct values."""
    levels = np.linspace(-1, 1, 7).astype(np.float32)
    return levels[np.random.default_rng(seed).integers(0, 7, (rows, 32))]


def _next_version(values: np.ndarray, seed: int) -> np.ndarray:
    """Intention: the same weights saved again after a small lesson - a few values moved."""
    again = values.copy()
    rng = np.random.default_rng(seed)
    at = rng.integers(0, again.size, max(1, again.size // 50))
    again.flat[at] += np.float32(0.001)
    return again


def test_form_seven_reads_back_the_same_alone_and_from_a_base_and_the_base_makes_it_smaller():
    old = _weights(1)
    new = _next_version(old, 2)
    alone = Own().pack(new, [])
    based = Own().pack(new, [old])
    assert np.array_equal(Own().unpack(alone, new.dtype.str, new.shape, []), new)
    assert np.array_equal(Own().unpack(based, new.dtype.str, new.shape, [old]), new)
    assert len(based) < len(alone) < new.nbytes


def test_an_epoch_keeps_versions_by_the_warps_own_compression_and_mines_the_order(tmp_path):
    from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
    book = TensorBook(tmp_path / "book")
    first = _weights(3, rows=128)
    versions = [first, _next_version(first, 4), _next_version(first, 5)]
    tags = []
    for values in versions:
        place = book.place(values)
        book.hold([place[0]])
        tags.append(place[0])
    for _ in range(4):
        ModelSeparationEpochs(book, max_tensors=8, time_budget_s=120.0, room=lambda: 1 << 33).run_epoch()
    rows = [book.where(t) for t in tags]
    assert {int(r[6]) for r in rows} <= {1, Own.number}                  # each kept as a difference or by the warp's own
    assert all(int(r[3]) < v.nbytes for r, v in zip(rows, versions))
    for tag, values in zip(tags, versions):
        assert np.array_equal(book.get(tag), values)
    book.close()


def test_a_lone_tensor_is_kept_by_the_warps_own_compression_and_the_mine_counts_it(tmp_path):
    from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
    book = TensorBook(tmp_path / "book")
    values = _weights(10, rows=256)
    place = book.place(values)
    book.hold([place[0]])
    ModelSeparationEpochs(book, max_tensors=8, time_budget_s=120.0, room=lambda: 1 << 33).run_epoch()
    assert int(book.where(place[0])[6]) == Own.number and np.array_equal(book.get(place[0]), values)
    assert any(kind == "<f4:2" and form == Own.number and won for kind, form, _t, won, _g, _s in FormMine(book).table())
    assert OwnSpeed(book.home).rate() is not None
    book.close()


def test_new_lanes_use_no_zip_coder():
    from behemoth_eye.eye.held_small.forms import LANE_DEFLATE, LANE_HUFFMAN, _lane_ways
    lane = np.repeat(np.arange(4, dtype=np.uint8), 5000)
    assert not {how for _size, how in _lane_ways(lane)} & {LANE_HUFFMAN, LANE_DEFLATE}


def test_a_tensor_in_the_zip_form_is_moved_to_the_warps_own(tmp_path):
    from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
    book = TensorBook(tmp_path / "book")
    values = _weights(6, rows=256)
    place = book.place(values)
    book.hold([place[0]])
    # Intention (BUILD_LOG 2252): a form-5 tensor as kept before 2234 - its lanes by the zip coder - made by hand,
    # since new packs never use it (a lane is kept as it is, by its set group, or against Zipf).
    from behemoth_eye.eye.held_small.forms import LANE_HEAD, LANE_HUFFMAN, _huffman
    lanes = np.ascontiguousarray(values).view(np.uint8).reshape(-1, values.dtype.itemsize)
    zipped = LANE_HEAD.pack(values.dtype.itemsize, lanes.shape[0]) + b"".join(
        LANE_HEAD.pack(LANE_HUFFMAN, len(body)) + body
        for body in (_huffman(np.ascontiguousarray(lanes[:, i])) for i in range(lanes.shape[1])))
    assert book.upgrade_with(tuple(book.where(place[0])), Lanes.number, (), zipped) is not None
    ModelSeparationEpochs(book, max_tensors=8, time_budget_s=120.0, room=lambda: 1 << 33).run_epoch()
    assert int(book.where(place[0])[6]) == Own.number and np.array_equal(book.get(place[0]), values)
    book.close()


def test_a_tensor_kept_against_zipf_in_the_lane_form_stays_as_it_is(tmp_path):
    """Intention (BUILD_LOG 2252): form 5 with no zip-coded lane is already the warp's own - not moved to form 7."""
    from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
    book = TensorBook(tmp_path / "book")
    values = _weights(7, rows=256)
    place = book.place(values)
    book.hold([place[0]])
    assert book.upgrade(place[0], Lanes.number, ()) is not None
    ModelSeparationEpochs(book, max_tensors=8, time_budget_s=120.0, room=lambda: 1 << 33).run_epoch()
    assert int(book.where(place[0])[6]) == Lanes.number and np.array_equal(book.get(place[0]), values)
    book.close()


def test_the_base_chosen_is_the_version_that_leaves_least():
    class _Book:
        def __init__(self, kept):
            self.kept = kept

        def where(self, tag):
            values = self.kept[tag]
            return (tag, "p", 0, values.nbytes, values.dtype.str, ",".join(map(str, values.shape)), 0, b"")

        def at(self, row):
            return self.kept[row[0]]

    old = _weights(7)
    near, far = _next_version(old, 8), _weights(9)
    book = _Book({b"near": near, b"far": far, b"me": old})
    rows = [book.where(b"far"), book.where(b"near"), book.where(b"me")]
    assert BaseChoice(book).of(b"me", old, rows)[0] == b"near"


def test_the_mine_tries_a_form_never_tried_first_then_the_best_a_second(tmp_path):
    book = TensorBook(tmp_path / "book")
    mine = FormMine(book)
    mine.counted("<f4:2", 3, 100, 1.0)
    mine.counted("<f4:2", 7, 900, 1.0)
    assert mine.order("<f4:2", [3, 4, 7]) == [4, 7, 3]
    book.close()


def test_a_tensor_the_epoch_has_not_the_time_for_is_owed_and_taken_when_there_is_time(tmp_path):
    from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
    book = TensorBook(tmp_path / "book")
    speed = OwnSpeed(book.home)
    speed.measured(1, 1000.0)                          # measured as very slow: nothing fits a short epoch
    values = _weights(11, rows=64)
    place = book.place(values)
    book.hold([place[0]])
    ModelSeparationEpochs(book, max_tensors=8, time_budget_s=1.0, room=lambda: 1 << 33).run_epoch()
    with book.one_at_a_time:
        assert book.index.execute("SELECT COUNT(*) FROM own_owed WHERE tag = ?", (place[0],)).fetchone()[0] == 1
    speed.kept.update(n=0, s=0.0, t=0.0, ss=0.0, st=0.0, largest=0.0)
    speed.measured(10**12, 1.0)                         # now fast enough: the owed try is taken
    ModelSeparationEpochs(book, max_tensors=8, time_budget_s=120.0, room=lambda: 1 << 33).run_epoch()
    with book.one_at_a_time:
        assert book.index.execute("SELECT COUNT(*) FROM own_owed").fetchone()[0] == 0
    assert np.array_equal(book.get(place[0]), values)
    book.close()



def test_an_unmeasured_book_measures_on_a_part_and_never_tries_a_tensor_it_has_not_the_time_for(tmp_path):
    """Intention (BUILD_LOG 2235): before, nothing measured meant any tensor was tried whole - the live turn sat 20
    minutes in one try; and a speed read off small tensors left big ones owed for ever. Now what is known grows a
    doubling at a time on the tensor's own leading bytes, and seconds are fitted as a cost per keeping plus a speed."""
    import time
    speed = OwnSpeed(tmp_path)
    big = np.random.default_rng(5).standard_normal(1 << 20).astype(np.float32)   # 4 MB of noise
    began = time.perf_counter()
    assert speed.fits(big.nbytes, 1.0, big) is False    # not the time: not tried whole, one part measured
    assert time.perf_counter() - began < 60.0           # the first use builds the coder's tables (about 25 s cold)
    first = speed.kept["largest"]
    assert 0 < first < big.nbytes and speed.kept["n"] >= 1
    assert speed.seconds_for(big.nbytes) > 1.0          # owed, by what was measured
    assert OwnSpeed(tmp_path).kept == speed.kept        # kept beside the book
    speed.fits(big.nbytes, 1.0, big)
    assert speed.kept["largest"] >= first               # sizes once measured are not measured again
    old = OwnSpeed(tmp_path / "old")                     # a slow small reading does not leave big tensors unreachable
    old.measured(8, 0.01)
    old.measured(1 << 16, 4.0)
    assert old.seconds_for(1 << 20) < 0.01 * (1 << 20) / 8

def test_every_kind_of_upkeep_work_gets_its_go_each_round():
    from behemoth_eye.eye.held_small.upkeep import _round

    class _Measures:
        def __init__(self, worth):
            self.w = worth

        def worth(self, name):
            return self.w.get(name)

    class _Work:
        def __init__(self, name, measures, ready=True):
            self.name, self.measures, self.ready = name, measures, ready

        def next(self, left):
            return True if self.ready else None

    m = _Measures({"compact": 100.0, "separate": 1.0})
    goes = _round([_Work("compact", m), _Work("separate", m), _Work("kept", m), _Work("idle", m, ready=False)], 60.0)
    assert [work.name for work, _task in goes] == ["kept", "compact", "separate"]
