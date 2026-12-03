# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_try_is_measured_before_it_is_made.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_try_is_measured_before_it_is_made.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{book,epochs,forms}.py; numpy.
#  Description:
#    Proves:
#      - `set_group_size` says the bytes the set-group form would take
#        EXACTLY - the same number as packing it - for every width of value,
#        every way a lane is packed, and a lane counted over many pieces;
#      - a tensor the set-group form cannot make smaller is never packed: it
#        is measured, noted as tried, and nothing else is made of it;
#      - a tensor none of whose rows repeat is told so by its rows' marks,
#        without every row being named; one whose rows do repeat is still
#        measured exactly;
#      - a tensor none of whose chunks repeat is told so by hashes, and no
#        copy of its chunks is made; one whose chunks repeat is still kept
#        as chunks;
#      - the keeping takes half of the machine's room for new work, so as
#        much is left for the rest of the warp as it takes;
#      - (BUILD_LOG 1608c) `base_diff_size` says the bytes the
#        base-and-difference form would take EXACTLY; a cohort's base made a
#        piece at a time is the base it always was; a cohort with nothing to
#        gain is measured and no form is made of it; a cohort that gains is
#        still kept as base and difference and reads back the same;
#      - (BUILD_LOG 1609c) a cohort is as many members as the epoch's time
#        allows, by how fast the machine compares and measures; the members
#        left out are not tried on their own - they come up in the next epoch
#        and are tried together, and the epochs still come to an end.
#  User intention (Andrew, 2026-11-08 15:39): the program must not take the
#    machine's memory. 2026-11-09 17:45: "get it to be adaptive to what it
#    has access to." Project rule: the design itself is the limit. Measured
#    2026-11-13 (state/control/commands/out/ep_1206.txt): with 1604c in, one
#    epoch on the live model book still took the machine from 4.6 GB free to
#    1.5 GB in 7 s. BUILD_LOG 1607c.
# ============================================================================
"""Intention: what a form would take is measured cheaply first; the form is made only when it gains."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small import epochs as epochs_file  # noqa: E402
from behemoth_eye.eye.held_small import forms as forms_file  # noqa: E402
from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs, make_group_base, room_now  # noqa: E402
from behemoth_eye.eye.held_small.forms import BaseDiff, Chunked, SetGroup, base_diff_size, set_group_size  # noqa: E402


def _kinds(seed: int = 5) -> list:
    """Intention: tensors that pack every way a lane can be packed - all one byte, a few outliers (places listed),
    many outliers (a mark for each place), too many to gain (kept as it is) - in every width of value."""
    rng = np.random.default_rng(seed)
    made = [np.zeros((3, 40), dtype=np.uint8), np.full(70000, 9, dtype=np.uint8), np.empty((0, 4), dtype=np.float32)]
    for kind in ("|u1", "<i2", "<f2", "<f4", "<i8", "<f8"):
        for count in (1, 7, 300, 70000):
            dense = rng.integers(0, 256, size=count * np.dtype(kind).itemsize, dtype=np.uint8).view(kind)
            made.append(dense.copy())
            small = (rng.integers(0, 3, size=count) * 5).astype(kind)   # high bytes all nought, low byte of few values
            made.append(small)
            sparse = np.zeros(count, dtype=kind)
            sparse[rng.integers(0, count, size=max(1, count // 50))] = 1
            made.append(sparse)
            half = np.where(rng.random(count) < 0.5, 0, rng.integers(1, 100, size=count)).astype(kind)
            made.append(half)
    return made


def test_the_set_group_measure_is_exactly_what_packing_gives():
    """Intention: the measure is the number packing would give, to the byte - or it could not be the judge."""
    for values in _kinds():
        assert set_group_size(values) == len(SetGroup().pack(values, [])), (values.dtype, values.shape)


def test_a_lane_counted_over_many_pieces_measures_the_same(monkeypatch):
    """Intention: a lane is counted a piece at a time (the working stays small however large the tensor is); the
    count is the same whatever the piece."""
    whole = [set_group_size(values) for values in _kinds(seed=8)]
    monkeypatch.setattr(forms_file, "COUNTED_AT_ONCE", 7)
    assert [set_group_size(values) for values in _kinds(seed=8)] == whole


def test_what_cannot_be_made_smaller_is_measured_and_never_packed(tmp_path, monkeypatch):
    """Intention: values that do not repeat gain nothing in any form. Before this they were packed, read back and
    compared to find that out - several times their size in memory. Now the form is never made: it is measured."""
    book = TensorBook(tmp_path / "book")
    try:
        rng = np.random.default_rng(3)
        dense = rng.integers(0, 256, size=(64, 1024), dtype=np.uint8).view("<f2")
        place = book.place(dense)

        def never(*_args, **_kwargs):
            raise AssertionError("a form was made of a tensor it could not make smaller")

        monkeypatch.setattr(SetGroup, "pack", never)
        monkeypatch.setattr(Chunked, "pack", never)
        said = ModelSeparationEpochs(book, max_tensors=4, time_budget_s=30.0, room=lambda: 10**9).run_epoch()
        assert said["inspected"] == 1 and said["upgraded"] == 0 and said["left_to_try"] == 0
        assert int(book.where(place[0])[6]) == 0 and book.at(place).tobytes() == dense.tobytes()
    finally:
        book.close()


def test_rows_that_do_not_repeat_are_told_by_their_marks(tmp_path, monkeypatch):
    """Intention: every row has a mark made of its bytes; rows with different marks are different rows, so when no two
    marks are the same no row repeats and the rows are not named one by one. Rows that do repeat still are."""
    book = TensorBook(tmp_path / "book")
    try:
        epochs = ModelSeparationEpochs(book, room=lambda: 10**9)
        rng = np.random.default_rng(4)
        dense = rng.integers(0, 256, size=(500, 64), dtype=np.uint8)
        named = []
        real = epochs_file.distinct_rows
        monkeypatch.setattr(epochs_file, "distinct_rows", lambda raw: named.append(raw.shape) or real(raw))
        assert epochs._rows_size(dense) is None and named == [], "no row was named"
        repeating = np.ascontiguousarray(np.tile(dense[:5], (100, 1)))
        size = epochs._rows_size(repeating)
        assert named == [(500, 64)] and size is not None and size < repeating.nbytes
        one_byte_apart = np.zeros((300, 16), dtype=np.uint8)
        one_byte_apart[np.arange(300), np.arange(300) % 16] = 1 + np.arange(300) // 16
        assert epochs._rows_size(one_byte_apart) is None, "rows one byte apart have different marks"
    finally:
        book.close()


def test_chunks_that_do_not_repeat_are_told_by_hashes_and_ones_that_do_are_still_kept_as_chunks(tmp_path):
    """Intention: a tensor's chunks are told apart by a hash of each first; only when two share one are they copied
    and compared. A tensor made of one chunk four times over is kept as chunks as before, and reads back the same."""
    book = TensorBook(tmp_path / "book")
    try:
        rng = np.random.default_rng(6)
        dense = rng.integers(0, 256, size=4096, dtype=np.uint8)
        chunk = rng.integers(0, 256, size=1024, dtype=np.uint8)
        repeating = np.ascontiguousarray(np.tile(chunk, 16))
        at_dense, at_repeating = book.place(dense), book.place(repeating)
        epochs = ModelSeparationEpochs(book, max_tensors=4, time_budget_s=30.0, room=lambda: 10**9)
        assert epochs._try_chunked(at_dense[0], dense, dense.nbytes) is None
        said = epochs.run_epoch()
        assert said["by_form"][Chunked.number] == 1 and int(book.where(at_repeating[0])[6]) == Chunked.number
        assert book.get(at_repeating[0]).tobytes() == repeating.tobytes()
        assert int(book.where(at_dense[0])[6]) == 0 and book.get(at_dense[0]).tobytes() == dense.tobytes()
    finally:
        book.close()


def _pairs(seed: int = 9) -> list:
    """Intention: a tensor and a base it differs from in every way the form can keep - not at all, in a few values
    (listed), in one byte lane of many values, in nearly everything - in every width of value."""
    rng = np.random.default_rng(seed)
    made = [(np.empty((0, 4), dtype=np.float32), np.empty((0, 4), dtype=np.float32))]
    for kind in ("|u1", "<i2", "<f2", "<f4", "<i8", "<c16"):
        wide = np.dtype(kind).itemsize
        for count in (1, 9, 400, 70000):
            base = rng.integers(0, 256, size=count * wide, dtype=np.uint8)
            made.append((base.view(kind).copy(), base.view(kind).copy()))
            few = base.copy()
            few[rng.integers(0, few.size, size=max(1, few.size // 200))] ^= 5
            made.append((few.view(kind).copy(), base.view(kind).copy()))
            lane = base.copy()
            lane[::wide] = rng.integers(0, 256, size=count, dtype=np.uint8)   # one byte lane differs, the rest do not
            made.append((lane.view(kind).copy(), base.view(kind).copy()))
            other = rng.integers(0, 256, size=count * wide, dtype=np.uint8)
            made.append((other.view(kind).copy(), base.view(kind).copy()))
    return made


def test_the_base_and_difference_measure_is_exactly_what_packing_gives(monkeypatch):
    """Intention: the measure is the number packing would give, to the byte - whole, and a piece at a time."""
    whole = []
    for values, base in _pairs():
        whole.append(base_diff_size(values, base))
        assert whole[-1] == len(BaseDiff().pack(values, [base])), (values.dtype, values.shape)
    monkeypatch.setattr(forms_file, "COUNTED_AT_ONCE", 5)
    assert [base_diff_size(values, base) for values, base in _pairs()] == whole


def _base_as_it_was_made(tensors: list) -> np.ndarray:
    """Intention: the cohort's base made all at once, as it was before 1608c - what the new way must still give."""
    first = np.ascontiguousarray(tensors[0])
    stacked = np.stack([np.ascontiguousarray(t).view(np.uint8).ravel() for t in tensors], axis=0)
    rows, cols = stacked.shape
    if rows == 1:
        return first.copy()
    best_vals = stacked[0].copy()
    best_counts = np.ones(cols, dtype=np.int32)
    for r in range(rows):
        cand = stacked[r]
        counts = np.sum(stacked == cand, axis=0)
        better = counts > best_counts
        best_vals[better] = cand[better]
        best_counts[better] = counts[better]
    return np.frombuffer(best_vals.tobytes(), dtype=first.dtype).reshape(first.shape).copy()


def test_a_base_made_a_piece_at_a_time_is_the_base_it_always_was(monkeypatch):
    """Intention: each byte place's value is chosen from that place alone, so the base does not depend on the piece."""
    rng = np.random.default_rng(12)
    monkeypatch.setattr(forms_file, "COUNTED_AT_ONCE", 11)
    for kind, members in (("|u1", 1), ("<f2", 2), ("<f4", 3), ("<i8", 5), ("|u1", 9)):
        shared = rng.integers(0, 256, size=(37, 6 * np.dtype(kind).itemsize), dtype=np.uint8)
        cohort = []
        for _ in range(members):
            one = shared.copy()
            one[rng.random(one.shape) < 0.3] = 7
            cohort.append(one.view(kind).copy())
        made, was = make_group_base(cohort), _base_as_it_was_made(cohort)
        assert made.dtype == was.dtype and made.shape == was.shape and made.tobytes() == was.tobytes()
        assert made.flags.writeable and not any(np.shares_memory(made, one) for one in cohort)


def test_a_cohort_with_nothing_to_gain_is_measured_and_a_cohort_that_gains_is_still_kept(tmp_path, monkeypatch):
    """Intention: members that share nothing gain nothing as differences from a base - they are measured and no form
    is made of them. Members that are one tensor with a few values changed are kept as base and difference, by the
    book's own upgrade (which reads each back and compares), and read back the same."""
    rng = np.random.default_rng(13)
    apart = [rng.integers(0, 256, size=(32, 256), dtype=np.uint8).view("<f2").copy() for _ in range(3)]
    book = TensorBook(tmp_path / "apart")
    try:
        places = [book.place(one) for one in apart]

        def never(*_args, **_kwargs):
            raise AssertionError("a form was made of a tensor it could not make smaller")

        for form in (BaseDiff, SetGroup, Chunked):
            monkeypatch.setattr(form, "pack", never)
        said = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0, room=lambda: 10**9).run_epoch()
        assert said["upgraded"] == 0 and said["left_to_try"] == 0 and book.count() == 3, "and no base was left behind"
        assert [book.at(place).tobytes() for place in places] == [one.tobytes() for one in apart]
    finally:
        book.close()
    monkeypatch.undo()
    shared = rng.integers(0, 256, size=(64, 256), dtype=np.uint8).view("<f2").copy()
    close = []
    for _ in range(4):
        one = shared.copy()
        one[rng.integers(0, 64, size=6), rng.integers(0, 128, size=6)] = 1.5
        close.append(one)
    book = TensorBook(tmp_path / "close")
    try:
        places = [book.place(one) for one in close]
        was = sum(int(place[3]) for place in places)
        said = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0, room=lambda: 10**9).run_epoch()
        assert said["by_form"][BaseDiff.number] >= 3 and said["gain_bytes"] > was // 2
        assert [book.get(place[0]).tobytes() for place in places] == [one.tobytes() for one in close]
    finally:
        book.close()


def test_a_member_that_would_gain_waits_when_there_is_no_room_to_make_it(tmp_path):
    """Intention: a cohort member that would be smaller as a difference from the base is made so only when the machine
    has room for the making. With none it is left whole, NOT noted as tried, said to be waiting, and taken when
    there is room."""
    rng = np.random.default_rng(14)
    shared = rng.integers(0, 256, size=(64, 256), dtype=np.uint8).view("<f2").copy()
    close = []
    for _ in range(3):
        one = shared.copy()
        one[rng.integers(0, 64, size=6), rng.integers(0, 128, size=6)] = 2.5
        close.append(one)
    book = TensorBook(tmp_path / "book")
    try:
        places = [book.place(one) for one in close]
        each = int(places[0][3])
        room = {"asked": 0}

        def tight() -> int:
            # room to take the tensors and to hold the cohort (asked twice); none by the time a member is to be made
            room["asked"] += 1
            return 24 * each if room["asked"] <= 2 else 2 * each

        epochs = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0, room=tight)
        said = epochs.run_epoch()
        assert said["by_form"][BaseDiff.number] == 0 and said["too_large_for_the_room"] >= 1
        assert book.index.execute("SELECT COUNT(*) FROM tried").fetchone()[0] < 3, "the ones that wait are not noted"
        then = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0, room=lambda: 10**9).run_epoch()
        assert then["by_form"][BaseDiff.number] >= 2 and then["too_large_for_the_room"] == 0
        # the base they now lean on is a new tensor in the book: the next epoch tries it, and then nothing is left
        assert ModelSeparationEpochs(book, max_tensors=8, room=lambda: 10**9).run_epoch()["left_to_try"] == 0
        assert [book.get(place[0]).tobytes() for place in places] == [one.tobytes() for one in close]
    finally:
        book.close()


def test_a_cohort_is_as_many_as_the_time_allows(tmp_path):
    """Intention: k members take k*k*each/compared + k*each/measured seconds. With members of 1,000 bytes on a machine
    that compares and measures 1,000 bytes a second that is k*k + k: three fit in 12 seconds, two in 11.9, none in
    no time; with no time said the room alone decides. The machine's own rates are timed, not set."""
    book = TensorBook(tmp_path / "book")
    try:
        group = [(b"t%d" % n, "page", 0, 1000, "|u1", "10,100", 0, b"") for n in range(8)]
        epochs = ModelSeparationEpochs(book, room=lambda: 10**9)
        compared, measured = epochs._rates()
        assert compared > 0 and measured > 0 and epochs._rates() == (compared, measured), "timed once"
        epochs._measured = (1000.0, 1000.0)
        fits = lambda seconds: len(epochs._cohort_that_fits(group, seconds=seconds))
        assert fits(12.0) == 3 and fits(11.9) == 2 and fits(0.0) == 0 and fits(-1.0) == 0 and fits(None) == 8
        assert fits(10**6) == 8, "never more than there are"
    finally:
        book.close()


def test_members_left_out_of_a_cut_cohort_are_tried_together_next_time(tmp_path):
    """Intention: six same-shaped tensors, and time for two together. An epoch tries two as a cohort and then each of
    those on its own; the other four are left untouched - not noted as tried - and are taken two by two by the next
    epochs, until nothing is left."""
    rng = np.random.default_rng(15)
    book = TensorBook(tmp_path / "book")
    try:
        members = [rng.integers(0, 256, size=(64, 256), dtype=np.uint8).view("<f2").copy() for _ in range(6)]
        places = [book.place(one) for one in members]
        each = float(places[0][3])
        tried = lambda: int(book.index.execute("SELECT COUNT(*) FROM tried").fetchone()[0])
        seen = []
        for _ in range(3):
            epochs = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=7.0, room=lambda: 10**9)
            epochs._measured = (each, each)   # two together take 4 + 2 seconds of the 7; three would take 12
            said = epochs.run_epoch()
            seen.append((said["inspected"], tried(), said["left_to_try"]))
        assert seen == [(2, 2, 4), (2, 4, 2), (2, 6, 0)]
        assert [book.at(place).tobytes() for place in places] == [one.tobytes() for one in members]
    finally:
        book.close()


def test_the_keeping_takes_half_of_the_room_for_new_work(monkeypatch):
    """Intention: what the warp says is free for new work is shared - the keeping takes no more than it leaves, so a
    model being loaded or a lesson beginning at the same moment still finds room."""
    import types
    fake = types.ModuleType("warp2.room.budget")

    class Budget:
        def reading(self, held: bool = True) -> dict:
            return {"free": 9000, "owed": 1000, "held": 0, "new": 8001, "may_hold": 8001}

    fake.Budget = Budget
    monkeypatch.setitem(sys.modules, "warp2.room.budget", fake)
    assert room_now() == 4000
