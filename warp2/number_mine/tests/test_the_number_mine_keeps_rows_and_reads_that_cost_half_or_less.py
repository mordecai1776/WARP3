# WARP3/warp2/number_mine/tests/test_the_number_mine_keeps_rows_and_reads_that_cost_half_or_less.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/tests/test_the_number_mine_keeps_rows_and_reads_that_cost_half_or_less.py
#  Used by   : the test suite.
#  Uses      : warp2/number_mine/{settings,generation,ways,known,kept,mine,run,biggest}.py; numpy.
#  Description:
#    A small mine is run (one-digit seeds, a short block). No box is ever wrapped round, and
#    a full run carries on until its block is as long as asked and no further. The sizes kept
#    for a run are the sizes of its rows made again from the seed. A row counted as paying
#    costs half its size or less. Every row is kept with the number it makes: its mark, and
#    the whole number while it is small, are those of the row made again from its starter.
#    The list of whole numbers written out for a part is exactly what its starters make, and
#    a part kept before that list existed gets it without being mined again. The shortest paying read kept for a start row and pick of
#    boxes is right when worked out the long way. A seed an earlier run already made is
#    skipped and the place kept for it makes it again. Every seed is run or skipped exactly
#    once, and a finished part is not mined a second time. The biggest file is found.
#  User intention (Andrew, 2026-11-17 16:51): "It should check every combination of seed
#    starters ... treat all the rows as a possible starter ... save those results so it
#    doesn't double its work."
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.number_mine import kept, mine, run
from warp2.number_mine.biggest import biggest_file, digits_of
from warp2.number_mine.generation import length, number_mark, profile
from warp2.number_mine.generation import run as grown
from warp2.number_mine.known import Known
from warp2.number_mine.settings import COUNT, NAME_DIGITS, named
from warp2.number_mine.ways import WAY_DIGITS, pay_stops

BLOCK = 900
KEEP = 300                                                 # bytes of whole numbers written out for a seed


def _mined(tmp_path, setting):
    """Intention: one combination mined over every one-digit seed in a folder of its own, parts run one after another."""
    return run.main(1, setting, setting, BLOCK, KEEP, tmp_path, map)


def test_no_box_is_wrapped_and_a_full_run_ends_when_its_block_is_long_enough():
    for setting in range(COUNT):
        _, rule, hold, _ = named(setting)
        sizes, _, crashed = profile((3, 8, 5), rule, hold, BLOCK)
        a, b, c = 3, 8, 5
        for r in range(1, sizes.shape[0]):
            a, b, c = (hold(v) for v in rule(a, b, c, r))
            assert sizes[r].tolist() == [length(a), length(b), length(c)]
        assert not crashed and sizes[1:].sum() >= BLOCK > sizes[1:-1].sum()


def test_a_huge_box_is_sized_right_without_writing_it_out():
    for box in (10 ** 400, 10 ** 400 - 1, 7 * 10 ** 2000 + 3, -(10 ** 77)):
        assert length(box) == len(str(abs(box)))


def test_a_row_counted_as_paying_costs_half_its_size_or_less(tmp_path):
    _mined(tmp_path, 0)
    part = kept.part(tmp_path, 0, 1, 40)
    at = 0
    for a, b, c, rows, crashed, paying, _ in part["seeds"].tolist():
        sizes = part["sizes"][at: at + rows + 1].astype(np.int64)
        at += rows + 1
        want = sum(2 * (3 + NAME_DIGITS + len(str(r))) <= int(sizes[r].sum()) for r in range(1, rows + 1))
        assert paying == (0 if crashed else want) and (crashed or paying > 0)
        assert mine.rows_that_pay(sizes, 1).sum() == want


def test_the_shortest_paying_read_is_right_worked_out_the_long_way():
    sizes, _, _ = profile((2, 7, 4), *named(0)[1:3], 2000)
    stops = pay_stops(sizes, 1, 2).reshape(sizes.shape[0], 9, 16)
    for start in (0, 3, 9, 40, sizes.shape[0] - 1):
        made, found = 0, 0                                 # pick 6 is all three columns, pattern 14 is every row
        for span in range(1, sizes.shape[0] - start + 1):
            made += int(sizes[start + span - 1].sum())
            if made >= 2 * (3 + NAME_DIGITS + (len(str(start)) if start else 0) + WAY_DIGITS + len(str(span))):
                found = span
                break
        assert int(stops[start, 6, 14]) == found


def test_every_row_is_kept_with_the_number_it_makes(tmp_path):
    for setting in (0, 1, 6):
        _mined(tmp_path, setting)
        _, rule, hold, _ = named(setting)
        part = kept.part(tmp_path, setting, 1, 33)
        at = small_at = 0
        for a, b, c, rows, crashed, _, small in part["seeds"].tolist():
            box, marks = (a, b, c), part["marks"][at: at + rows + 1]
            for r in range(rows + 1):                      # the starter is the seed and the row number; made again it is the number kept
                if r:
                    box = tuple(hold(v) for v in rule(*box, r))
                assert marks[r].tobytes() == number_mark(box)
                if r < small:
                    assert tuple(part["small_rows"][small_at + r].tolist()) == box
            assert len(set(m.tobytes() for m in marks)) == rows + 1
            at, small_at = at + rows + 1, small_at + small


def test_the_whole_numbers_kept_are_what_the_starters_make(tmp_path):
    for setting in (0, 1, 5):
        _mined(tmp_path, setting)
        _, rule, hold, _ = named(setting)
        with np.load(tmp_path / ("setting_%02d" % setting) / "seed_digits_1" / "numbers_000033.npz") as held:
            seeds, rows, sizes, raw = held["seeds"].tolist(), held["rows"].tolist(), held["box_bytes"].tolist(), held["boxes"].tobytes()
        at = box_at = 0
        for seed, count in zip(seeds, rows):
            box = tuple(seed)
            for r in range(count):                         # the starter is the seed and the row number; the number kept is what it makes
                if r:
                    box = tuple(hold(v) for v in rule(*box, r))
                kept_row = []
                for _ in range(3):
                    kept_row.append(int.from_bytes(raw[at: at + sizes[box_at]], "little", signed=True))
                    at, box_at = at + sizes[box_at], box_at + 1
                assert tuple(kept_row) == box
            assert count >= 1
        assert at == len(raw) and sum(rows) * 3 == len(sizes)


def test_whole_numbers_owed_by_parts_kept_before_are_written_without_mining_again(tmp_path):
    first = _mined(tmp_path, 4)
    folder = tmp_path / "setting_04" / "seed_digits_1"
    (folder / "summary.json").unlink()
    (folder / "numbers_000007.npz").unlink()
    stamp = (folder / "part_000007.npz").stat().st_mtime_ns
    again = _mined(tmp_path, 4)
    assert (folder / "numbers_000007.npz").is_file() and (folder / "part_000007.npz").stat().st_mtime_ns == stamp
    assert again[0]["rows_made"] == first[0]["rows_made"]


def test_a_seed_an_earlier_run_made_is_skipped_and_its_place_makes_it_again(tmp_path):
    _mined(tmp_path, 2)
    _, rule, hold, _ = named(2)
    skipped = kept.skipped(tmp_path, 2, 1)
    assert skipped.shape[0] > 0
    for seed_a, seed_b, seed_c, from_a, from_b, from_c, r in skipped[::9].tolist():
        assert grown((from_a, from_b, from_c), rule, hold, 18)[0][r] == (seed_a, seed_b, seed_c)


def test_every_seed_is_run_or_skipped_once_and_a_kept_part_is_not_mined_again(tmp_path):
    first = _mined(tmp_path, 3)
    assert first[0]["seeds_run"] + first[0]["seeds_skipped_as_known"] == 1000
    file = tmp_path / "setting_03" / "seed_digits_1" / "part_000005.npz"
    stamp = file.stat().st_mtime_ns
    again = mine.mine_size(3, 1, BLOCK, KEEP, tmp_path, Known(10, False), lambda line: None, lambda: False, map)
    assert file.stat().st_mtime_ns == stamp and again["rows_made"] == first[0]["rows_made"]


def test_the_biggest_file_is_found_and_sized_in_digits(tmp_path):
    (tmp_path / "small.bin").write_bytes(b"x" * 10)
    (tmp_path / "deep").mkdir()
    (tmp_path / "deep" / "big.bin").write_bytes(b"x" * 1000)
    size, where = biggest_file(tmp_path)
    assert size == 1000 and where.endswith("big.bin") and digits_of(size) == len(str(2 ** 8000 - 1))
