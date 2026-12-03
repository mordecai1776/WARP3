# WARP3/warp2/vault/mined/tests/test_every_save_and_bringing_back_adds_to_the_vault.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/tests/test_every_save_and_bringing_back_adds_to_the_vault.py
#  Used by   : pytest.
#  Uses      : warp2/vault/mined/{depth,dig,frontier,home,permutations,points,reads,rule,shifts,small,touch}.py; warp2/pieces_book/{vault_way,named,cuts,run,cut,
#              warp_turn,ledger}.py; warp2/corpus/kinds/keep.py; warp2/store/store.py; numpy.
#  Description:
#    The mine's store in the vault: a dig adds points and moves on from where
#    the last one stopped, and every point's place makes its number again; the
#    parts are joined and a number keeps its cheapest place; a second digger
#    is turned away; a save and a bringing back each add to the vault and
#    write a line in its ledger; a file with numbers the vault holds is kept
#    by their places and read back with no vault at hand; the warp's turn of
#    the pieces book adds to the vault. 0445x: the mine's first combinations
#    are as they were and every permutation after them is a rule of its own;
#    the mining goes through the permutations before a seed size deeper, and
#    no deeper than twice the length of the longest file. 0600z: a part's
#    record is the runs that pay and its look-up is made again from it; every
#    read of a row is a place; a field made from a vault number by a shift
#    and adjustments is kept by that and read back.
#  User intention (Andrew, 2026-11-20 03:35): "It should be using the vault as storage for the
#    mine and each time something is saved or brought back it should be adding
#    a bit more to the vault." BUILD_LOG 0345v.
# ============================================================================
"""The vault holds what the mine finds, grows at every save and bringing back, and the keeper uses it."""
from __future__ import annotations

import numpy as np

from warp2.pieces_book import vault_way
from warp2.pieces_book.cut import bytes_of
from warp2.pieces_book.ledger import Ledger
from warp2.record.locks import Lock
from warp2.vault.mined import depth, frontier, permutations, points, rule, touch
from warp2.vault.mined.dig import dig
from warp2.vault.mined.home import mined_home

QUIET = lambda *said, **how: None


def test_a_dig_adds_points_that_their_places_make_again_and_the_next_dig_goes_on(tmp_path):
    home = mined_home(tmp_path / "state")
    first = dig(home, 0.0)
    assert first["starters"] == 1 and frontier.read(home) == first["at"] == {"level": 0, "digits": 1, "setting": 0, "starter": 1, "row": 0}
    second = dig(home, 0.5)
    assert second["starters"] > 1 and second["points"] > 0 and points.count(home) > 0
    assert frontier.read(home) == second["at"] != first["at"]
    for index in points.indexes(home):
        numbers, places = points._open(home, index)
        assert np.all(np.diff(np.asarray(numbers)) > 0)
        some = np.linspace(0, numbers.shape[0] - 1, 50).astype(int)
        for number, place in zip(np.asarray(numbers[some]).tolist(), np.asarray(places[some]).tolist()):
            assert rule.made(*place) == number and number.bit_length() > rule.size(place)
    held = np.asarray(points._open(home, points.indexes(home)[0])[0][:20])
    found = points.find(home, np.concatenate((held, [987654321987654321])))
    assert sorted(found) == held.tolist() and all(rule.made(*place) == number for number, place in found.items())


def test_parts_are_joined_and_a_number_keeps_its_cheapest_place(tmp_path):
    home = tmp_path / "mined"
    dear = np.array([(7, 3, 123456789, 40, 2)], dtype=points.PLACE)
    cheap = np.array([(0, 1, 5, 9, 1)], dtype=points.PLACE)
    assert points.add(home, [1000], dear) == 1 and points.add(home, [1000, 2000], np.concatenate((cheap, dear))) == 2
    assert len(points.indexes(home)) == 1 and points.count(home) == 2
    assert points.find(home, [1000, 2000, 3000]) == {1000: (0, 1, 5, 9, 1), 2000: (7, 3, 123456789, 40, 2)}


def test_a_place_has_room_for_any_permutation_and_a_part_in_the_first_form_is_still_read_and_joined(tmp_path):
    home = tmp_path / "mined"
    first_form = np.dtype([("setting", "u1"), ("digits", "u1"), ("starter", "<u8"), ("row", "<u4"), ("box", "u1")])
    home.mkdir()
    np.save(home / (points.NUMBERS % 1), np.array([500, 600], dtype=np.int64))
    np.save(home / (points.PLACES % 1), np.array([(3, 1, 7, 9, 0), (4, 1, 8, 9, 1)], dtype=first_form))
    assert points.find(home, [600]) == {600: (4, 1, 8, 9, 1)}
    far = (permutations.COUNT - 1, 2, 999999, 5000000000, 2)
    assert points.add(home, [500, 700], np.array([far, far], dtype=points.PLACE)) == 2
    assert len(points.indexes(home)) == 1 and points.find(home, [500, 600, 700]) == {500: (3, 1, 7, 9, 0), 600: (4, 1, 8, 9, 1), 700: far}
    assert points.holds(rule.starters(6)) and not points.holds(rule.starters(7))
    assert not list(home.glob("*.npy")) and sorted(path.name[:4] for path in home.iterdir()) == ["bloc", "look", "runs"]


def test_the_record_is_the_runs_that_pay_and_the_look_up_is_made_again_from_it(tmp_path):
    from warp2.vault.mined import small
    from warp2.vault.mined.dig import dig
    home = mined_home(tmp_path / "state")
    dig(home, 1.0)
    index = points.indexes(home)[-1]
    numbers, places = points._open(home, index)
    table = small.runs(home, index)
    assert 0 < len(table) < numbers.size and len({tuple(row[:3]) for row in table.tolist()}) == len(table)
    plain = numbers.size * (points.PLACE.itemsize + 8)
    assert points.room(home) * 4 < plain
    some = numbers[::max(numbers.size // 200, 1)]
    before = points.find(home, some)
    assert sorted(before) == some.tolist() and all(rule.made(*place) == number for number, place in before.items())
    (home / (small.LOOK % index)).unlink()
    (home / (small.BLOCKS % index)).unlink()
    assert points.find(home, some) == before and points.count(home) == numbers.size
    again = points._open(home, index)
    assert np.array_equal(again[0], numbers) and np.array_equal(again[1], places)


def test_a_starter_that_fits_a_smaller_seed_size_is_not_run_again():
    assert rule.boxes(2, 10203) == (1, 2, 3) and rule.done_smaller(2, 10203) and not rule.done_smaller(2, 100203)
    assert not rule.done_smaller(1, 0) and rule.starters(2) == 10 ** 6
    assert frontier.after({"level": 0, "digits": 1, "setting": 7, "starter": 999}) == {"level": 0, "digits": 1, "setting": 8, "starter": 0, "row": 0}
    last = {"level": 0, "digits": 1, "setting": permutations.COUNT - 1, "starter": 999}
    deeper = frontier.after(last)
    assert deeper == {"level": 1, "digits": 1, "setting": 0, "starter": 0, "row": 0} and frontier.pass_of(deeper) == 1
    assert frontier.next_group(deeper) == {"level": 1, "digits": 2, "setting": 0, "starter": 0, "row": 0}
    assert frontier.pass_of(frontier.next_group(deeper)) == 0 and frontier.next_group(frontier.next_group(deeper))["level"] == 2


def test_the_first_combinations_are_as_they_were_and_each_permutation_is_a_rule_of_its_own():
    from warp2.number_mine import settings
    assert permutations.FIRST == settings.COUNT and permutations.COUNT == settings.COUNT + 2 * 3 ** 12
    assert all(permutations.named(k)[0] == settings.named(k)[0] for k in range(settings.COUNT))
    seen = set()
    for index in range(permutations.FIRST, permutations.FIRST + 2000):
        name, made_rule, hold, uses_row = permutations.named(index)
        which, chosen = permutations.parts(index)
        seen.add((which, chosen))
        a, b, d = made_rule(5, 7, 11, 3)
        assert a == chosen[0] * 5 + chosen[1] * 7 + chosen[2] * 11 + chosen[3] * 3 and uses_row == any(chosen[3::4])
    assert len(seen) == 2000
    place = (permutations.FIRST + 12345, 1, 357, 6, 2)
    assert rule.made(*place) == list(rule.rows(place[0], 1, 357))[6][2]


def test_the_mine_goes_no_deeper_than_twice_the_longest_file(tmp_path):
    from warp2.number_mine.biggest import digits_of
    from warp2.vault.mined.dig import dig
    warp = tmp_path / "warp"
    home = mined_home(warp / "state")
    home.mkdir(parents=True)
    (warp / "one.bin").write_bytes(b"x" * 1000)
    limit = depth.kept(home, warp)
    assert limit["limit_digits"] == 2 * digits_of(1000) and limit["longest_file"].endswith("one.bin")
    assert depth.allows(limit, limit["limit_digits"] // 3) and not depth.allows(limit, limit["limit_digits"] // 3 + 1)
    first = depth.FIRST_ROWS
    assert depth.rows_from_to(0) == (0, first) and depth.rows_from_to(1) == (first, 2 * first) and depth.rows_from_to(2) == (2 * first, 4 * first)
    assert depth.allows(limit, 1, 5) and not depth.allows(limit, 1, 6)
    from warp2.vault.mined.dig import paying
    slow = permutations.FIRST + 2 * 3 ** 3          # the first box is the row number, the others nought: it never ends by itself
    assert permutations.parts(slow) == (0, (0, 0, 0, 1) + (0,) * 8)
    kept_rows = [place[3] for _, place in paying(2, 1, 123, (20, 30))]
    assert min(kept_rows) == 20 and max(kept_rows) == 29
    whole, bounded = list(paying(2, 1, 123)), list(paying(2, 1, 123, (0, None), 1000.0))
    assert 0 < len(bounded) < len(whole) and bounded == whole[:len(bounded)]
    assert len(list(paying(slow, 1, 0, (0, None), 300.0))) < 300
    # with this limit a run may go to its sixth pass and a place has room for six-digit seeds: level 11 has no group left
    deep = {"level": 11, "digits": 1, "setting": 0, "starter": 0}
    frontier.write(home, deep)
    got = dig(home, 0.0)
    assert got["starters"] == 0 and "limit" in got["stopped"] and points.count(home) == 0
    (warp / "longer.bin").write_bytes(b"x" * 10 ** 6)
    assert "time" in dig(home, 0.0)["stopped"] and depth.kept(home, warp)["longest_bytes"] == 10 ** 6


def test_a_second_digger_is_turned_away(tmp_path):
    home = mined_home(tmp_path / "state")
    home.mkdir(parents=True)
    import threading
    got = {}
    with Lock(home / "digging", seconds=0):
        worker = threading.Thread(target=lambda: got.update(dig(home, 0.0)))
        worker.start()
        worker.join()
    assert got["starters"] == 0 and "another digger" in got["stopped"] and points.count(home) == 0


def test_a_save_and_a_bringing_back_each_run_a_few_rows_and_go_on_from_where_the_last_left(tmp_path):
    state = tmp_path / "state"
    home = mined_home(state)
    (tmp_path / "long.bin").write_bytes(b"x" * 10 ** 6)   # the longest file: long enough that the limit ends no run here
    frontier.write(home, {"level": 0, "digits": 1, "setting": 2, "starter": 123, "row": 0})
    whole = list(rule.paying(2, 1, 123, depth.rows_from_to(0)))
    first = touch.touched(state, 0.05, True)
    assert first["why"] == touch.SAVED and first["rows"] == touch.FEW == 3 and first["at"]["row"] == 3 and first["at"]["starter"] == 123
    second = touch.touched(state, 0.05, False)
    assert second["why"] == touch.BACK and second["ran"]["row"] == 3 and second["at"]["row"] == 6
    touches = 2
    while frontier.read(home)["starter"] == 123:
        touch.touched(state, 0.0, touches % 2 == 0)
        touches += 1
    assert frontier.read(home) == {"level": 0, "digits": 1, "setting": 2, "starter": 124, "row": 0}
    rows_of_the_run = sum(1 for _ in rule.rows(2, 1, 123))
    assert touches == -(-rows_of_the_run // touch.FEW)
    assert points.find(home, [number for number, _ in whole]).keys() == {number for number, _ in whole}
    frontier.write(home, {"level": 0, "digits": 1, "setting": 2, "starter": 999, "row": 0})
    while frontier.read(home)["setting"] == 2:
        touch.touched(state, 0.0, True)
    slow = permutations.FIRST + 2 * 3 ** 3      # the first box is the row number: this run does not end by itself
    frontier.write(home, {"level": 0, "digits": 1, "setting": slow, "starter": 5, "row": 0})
    touches = 0
    while frontier.read(home)["starter"] == 5:
        assert touch.touched(state, 0.0, True)["rows"] == touch.FEW
        touches += 1
    assert touches == depth.FIRST_ROWS // touch.FEW
    lines = Ledger(home).lines()
    assert len(lines) == 1 and lines[0]["mining_at"]["setting"] == 3 and lines[0]["points_in_all"] == points.count(home)


def test_a_file_with_numbers_the_vault_holds_is_kept_by_their_places_and_read_back_without_it(tmp_path):
    from warp2.pieces_book.cuts import named_of
    from warp2.pieces_book.named import NAMES, VAULT
    from warp2.pieces_book.run import give_back, keep_folder
    home = tmp_path / "mined"
    big = [(number, place) for number, place in ((rule.made(2, 2, 314159, row, 0), (2, 2, 314159, row, 0)) for row in range(20, 50))
           if number > 1 << 40]
    points.add(home, [number for number, _ in big], np.array([place for _, place in big], dtype=points.PLACE))
    rng = np.random.default_rng(3)
    fields = np.array([x for number, _ in big * 3 for x in (int(rng.integers(1 << 30, 1 << 31)), number)], dtype=np.int64)
    path = tmp_path / "held.bin"
    path.write_bytes(bytes_of(fields))
    vault_way.use(home)
    try:
        rows = keep_folder(tmp_path / "with", [path], QUIET, None, (), "varint", True)
    finally:
        vault_way.use(None)
    plain = keep_folder(tmp_path / "without", [path], QUIET, None, (), "varint", True)
    assert VAULT in named_of(tmp_path / "with") and rows[0]["by_ways"].get(NAMES[VAULT], 0) > 0
    assert rows[0]["kept"] < plain[0]["kept"] and NAMES[VAULT] not in plain[0]["by_ways"]
    assert give_back(tmp_path / "with", "held.bin", QUIET) == path.read_bytes()


def test_a_reader_whose_part_is_joined_away_under_it_reads_again(tmp_path, monkeypatch):
    home = tmp_path / "mined"
    place = np.array([(0, 1, 5, 9, 1)], dtype=points.PLACE)
    points.add(home, [1000, 1001, 1002, 1003], np.repeat(place, 4))
    stale, real = [points.indexes(home)[0], 999], points.indexes
    listed = []
    monkeypatch.setattr(points, "indexes", lambda where: stale if not listed.append(1) and len(listed) == 1 else real(where))
    assert points.find(home, [1002]) == {1002: (0, 1, 5, 9, 1)} and len(listed) > 1
    assert points.count(home) == 4 and points.everything(home)[0].tolist() == [1000, 1001, 1002, 1003]


def test_every_read_of_a_row_is_a_place_and_is_made_again():
    from warp2.vault.mined import reads
    row, after = (12, 5, 300), (7, 40, 9)
    assert [reads.of(k, row, after) for k in range(3)] == [12, 5, 300] and reads.COUNT == 70
    got = {reads.of(k, row, after) for k in range(reads.COUNT)}
    assert {12 - 5, 5 - 12, 12 + 5, 12 + 5 + 300, 125, 512, 125300, 300512, 12 + 40, 7 - 300, 300 - 7, 1240, 4012} <= got
    assert reads.of(reads.COUNT - 1, row, None) is None and reads.of(9, (-1, 2, 3), None) == 1
    seen = {place[4] for _, place in rule.paying(2, 1, 123)}
    assert len(seen) > 30 and all(rule.made(*place) == number for number, place in list(rule.paying(2, 1, 123))[::7])


def test_a_field_made_from_a_number_in_the_vault_by_a_shift_and_adjustments_is_kept_and_read_back(tmp_path):
    from warp2.pieces_book.named import NAMES, VAULT_NEAR
    from warp2.pieces_book.run import give_back, keep_folder
    from warp2.vault.mined import shifts
    assert all(shifts.shifted(kind, far, int(u)) == v for kind, far in shifts.every()
               for u, ok, v in zip(*shifts.undone(kind, far, np.array([1234567890123, 987654321000, 5 << 40])), (1234567890123, 987654321000, 5 << 40)) if ok)
    assert [vault_way.unzig(vault_way.zig(k)) for k in (-5, 0, 7)] == [-5, 0, 7]
    home = tmp_path / "mined"
    base = [(number, place) for number, place in rule.paying(2, 2, 314159) if place[4] == 0 and 1 << 50 < number < 1 << 57]
    assert len(base) > 3
    points.add(home, [number for number, _ in base], np.array([place for _, place in base], dtype=points.PLACE))
    wanted = [shifts.shifted(shifts.BACK, 0, number + 3) - 2 for number, _ in base if (number + 3) % 10]
    wanted += [number - 6 for number, _ in base] + [(number + 1) << 3 for number, _ in base]
    rng = np.random.default_rng(5)
    fields = np.array([x for v in wanted * 2 for x in (int(rng.integers(1 << 30, 1 << 31)), v)], dtype=np.int64)
    path = tmp_path / "near.bin"
    path.write_bytes(bytes_of(fields))
    vault_way.use(home)
    try:
        rows = keep_folder(tmp_path / "with", [path], QUIET, None, (), "varint", True)
        assert all(vault_way.made_near(*vault_way.near(v)) == v for v in wanted)
    finally:
        vault_way.use(None)
    plain = keep_folder(tmp_path / "without", [path], QUIET, None, (), "varint", True)
    assert rows[0]["by_ways"].get(NAMES[VAULT_NEAR], 0) > 0 and rows[0]["kept"] < plain[0]["kept"]
    assert give_back(tmp_path / "with", "near.bin", QUIET) == path.read_bytes()


def test_a_field_that_is_a_part_of_a_number_in_the_vault_is_kept_as_that_and_read_back(tmp_path):
    from warp2.pieces_book.named import NAMES, VAULT_PART
    from warp2.pieces_book.run import give_back, keep_folder
    home = tmp_path / "mined"
    base = [(number, place) for number, place in rule.paying(2, 2, 314159) if place[4] == 0 and 10 ** 16 < number < 10 ** 18]
    assert len(base) >= 2
    points.add(home, [number for number, _ in base], np.array([place for _, place in base], dtype=points.PLACE))
    texts = [str(number) for number, _ in base]
    wanted = [int(text[1:17]) for text in texts if text[1] != "0"]                        # the middle of a number
    wanted += [int(text[1:17][::-1]) for text in texts if text[16] != "0" and text[1] != "0"]   # a part, backwards
    wanted += [int(text[:16]) + 4 for text in texts] + [int(text[-16:]) - 7 for text in texts if text[-16] != "0"]
    rng = np.random.default_rng(9)
    fields = np.array([x for v in wanted * 2 for x in (int(rng.integers(1 << 30, 1 << 31)), v)], dtype=np.int64)
    path = tmp_path / "parts.bin"
    path.write_bytes(bytes_of(fields))
    vault_way.use(home)
    try:
        rows = keep_folder(tmp_path / "with", [path], QUIET, None, (), "varint", True)
        assert all(vault_way.made_part(*vault_way.part(v)) == v for v in wanted)
    finally:
        vault_way.use(None)
    plain = keep_folder(tmp_path / "without", [path], QUIET, None, (), "varint", True)
    assert rows[0]["by_ways"].get(NAMES[VAULT_PART], 0) > 0 and rows[0]["kept"] < plain[0]["kept"]
    assert give_back(tmp_path / "with", "parts.bin", QUIET) == path.read_bytes()


def test_the_warp_s_turn_of_the_pieces_book_adds_to_the_vault(tmp_path):
    from warp2.pieces_book.warp_turn import SOURCE, one_turn
    from warp2.store.store import store_home
    state = tmp_path / "state"
    folder = store_home(state).joinpath(*SOURCE)
    folder.mkdir(parents=True)
    rows = [[7, 1000 + k, 3, k % 5] for k in range(600)]
    (folder / "entries-0001.bin").write_bytes(bytes_of(np.array(rows, dtype=np.int64).reshape(-1)))
    try:
        did = one_turn(state)
    finally:
        vault_way.use(None)
    assert did["did"] == "kept" and did["vault"]["why"] == touch.SAVED and did["vault"]["rows"] >= 1
    assert frontier.read(mined_home(state)) == did["vault"]["at"] != did["vault"]["ran"]


def test_a_quiet_pass_runs_the_same_few_rows_as_a_save(tmp_path):
    """Intention (Andrew 2026-11-21 18:24, "do it all" - "the mine moves in quiet stretches too"): a pass of the loop
    that closed nothing runs the next few rows of the mine, like a save - never a long dig."""
    state = tmp_path / "state"
    home = mined_home(state)
    (tmp_path / "long.bin").write_bytes(b"x" * 10 ** 6)
    frontier.write(home, {"level": 0, "digits": 1, "setting": 2, "starter": 123, "row": 0})
    got = touch.quiet(state)
    assert got["why"] == touch.QUIET and got["rows"] == touch.FEW and frontier.read(home)["row"] == touch.FEW
