# WARP3/warp2/mines/compression/tests/
#   test_the_compression_mine_reads_a_knob_and_moves_the_best.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/tests/
#              test_the_compression_mine_reads_a_knob_and_moves_the_best.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/mines/compression/{dig,best,knobs,samples,space,home}.py;
#              warp2/equation_book/kept_files.py.
#  Description:
#    THE COMPRESSION MINE. A reading is taken on the warp's own files, against
#    the best, and kept for ever; a value that wins moves the best and the live
#    code starts writing that way; a value that loses is kept too, so it is
#    never read twice; a value whose form does not give the very bytes back is
#    said and never made the best. The ladder is relative to the best, so the
#    walk goes on wherever the best has got to, and it never leaves what the
#    written form can say.
#    THE PERMUTATION SPACE (BUILD_LOG 2436): a reading is of one form at one
#    point of its own knobs. One knob moved first; several moved together once
#    each of them has won on its own; a knob that means nothing at a point is
#    not in it; a point is read once and never again.
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." 2026-11-29 18:06: "is the compression mine
#    looking with all permutations that have been said before about it."
#    BUILD_LOG 2427, 2436.
# ============================================================================
"""The compression mine: readings on real files, a best that moves, and nothing read twice."""
import json
from pathlib import Path

from warp2.equation_book import kept_files
from warp2.mines.compression import best as best_file
from warp2.mines.compression import dig
from warp2.mines.compression.home import BEST, READINGS, mine_home
from warp2.mines.compression import space
from warp2.mines.compression.knobs import FORMS, KNOBS, as_written, ladder, means_anything


def _state(tmp_path: Path) -> Path:
    """Intention: a state folder with real-looking writings of the warp in the places the mine looks."""
    state = tmp_path / "state"
    (state / "control").mkdir(parents=True)
    (state / "journals").mkdir(parents=True)
    (state / "work").mkdir(parents=True)
    (state / "journals" / "continuous.jsonl").write_bytes(
        b'{"act":"stated","seq":1,"ts":"2026-11-29T00:00:00+00:00"}\n' * 400)
    (state / "work" / "side_turns.json").write_bytes(b'{"a_step": 1795900000.0, "another": 1795900001.0}\n' * 40)
    return state


def test_a_knobs_ladder_is_relative_to_the_best_and_stays_inside_what_the_form_can_say():
    # Intention: no value is set anywhere - the walk is the best halved and the best doubled, inside the form's own
    # edges, so it goes on wherever the best has got to.
    assert ladder("chunk_bytes", 65536) == [32768, 131072]
    least, most = KNOBS["chunk_bytes"]["at_least"], KNOBS["chunk_bytes"]["at_most"]
    assert ladder("chunk_bytes", least) == [least * 2]              # it cannot go under what the form can say
    assert ladder("chunk_bytes", most) == [most // 2]               # nor over it
    assert set(as_written()) == set(KNOBS)                          # every knob says where its walk starts


def test_one_reading_is_taken_on_the_warps_own_files_and_kept_for_ever(tmp_path):
    state = _state(tmp_path)
    got = dig.one_reading(state, say=lambda _line: None, ceiling=10 ** 7)
    assert got["kind"] in ("read", "moved")
    rows = dig.rows(mine_home(state))
    assert len(rows) == 1 and rows[0]["knob"] in KNOBS
    assert rows[0]["samples"] >= 1 and rows[0]["bytes_at_best"] > 0 and rows[0]["bytes_at_value"] > 0
    assert rows[0]["kind"] in ("won", "lost")
    # the same reading is never taken twice: the next one is a different knob or a different value
    again = dig.one_reading(state, say=lambda _line: None, ceiling=10 ** 7)
    second = dig.rows(mine_home(state))[-1]
    assert (second["form"], second["point"]) != (rows[0]["form"], rows[0]["point"]) or again["kind"] == "nothing left"


def test_a_value_that_wins_moves_the_best_and_the_live_code_reads_it(tmp_path):
    state = _state(tmp_path)
    # Intention: a knob read at a value that is proven smaller moves the best, and the code that keeps files by
    # function asks for that best - a finding is USED, not filed.
    assert kept_files.chunk_now(state) == as_written()["chunk_bytes"]
    best_file.moved(state, "chunk_bytes", 4096, {"kind": "won", "bytes_at_best": 10, "bytes_at_value": 9})
    assert best_file.read(state)["chunk_bytes"] == 4096
    assert kept_files.chunk_now(state) == 4096
    assert len(kept_files.chunks_of(b"x" * 10000, kept_files.chunk_now(state))) == 3
    assert (mine_home(state) / BEST).is_file()


def test_a_form_that_does_not_give_the_very_bytes_back_is_said_and_never_made_best(tmp_path, monkeypatch):
    state = _state(tmp_path)
    monkeypatch.setitem(FORMS["function_book"], "reading",
                        lambda point, raw: {"bytes": 1, "seconds": 0.0, "same": False, "pieces": 1})
    said = []
    got = dig.one_reading(state, say=said.append, ceiling=10 ** 7)
    row = dig.rows(mine_home(state))[-1]
    assert row["kind"] == "not the same bytes back" and got["kind"] == "read"
    assert got["result"] == "not the same bytes back"
    assert best_file.read(state)["chunk_bytes"] == as_written()["chunk_bytes"]   # the best did not move
    assert said and "the same" in said[-1]


def test_the_mine_says_when_there_is_nothing_left_to_read(tmp_path):
    state = _state(tmp_path)
    for _each in range(len(KNOBS) * 2 + 2):
        got = dig.one_reading(state, say=lambda _line: None, ceiling=10 ** 7)
        if got["kind"] == "nothing left":
            break
    assert got["kind"] == "nothing left" and "read" in got["why"]


def test_how_much_is_read_comes_from_the_mines_own_measured_pace(tmp_path):
    # Intention (BUILD_LOG 2432): the samples of one reading are as big as the mine's OWN measured pace can read
    # in the seconds a reading may take. Before, they were sized by the room - a tenth of what a lift may take,
    # about 100 MB - and the first reading on the live warp was still running after six minutes, because the
    # function book tries every digit width on every piece.
    state = _state(tmp_path)
    home = mine_home(state)
    assert dig.rate_now(home) == 0.0                                  # nothing read yet, so no pace known
    assert dig.ceiling_now(state, home) == dig.FIRST_BYTES            # a small sample measures the pace
    with (home / READINGS).open("a", encoding="utf-8") as out:
        out.write(json.dumps({"kind": "lost", "knob": "chunk_bytes", "best": 65536, "value": 32768, "on": "a@1",
                              "sample_bytes": 300000, "seconds_at_best": 1.0, "seconds_at_value": 2.0}) + "\n")
    assert dig.rate_now(home) == 100000.0                             # 300,000 bytes in 3 seconds
    # what that pace can read in the seconds a reading may take, unless the room says less
    assert dig.ceiling_now(state, home) == min(int(100000.0 * dig.SECONDS_A_READING),
                                               dig.ceiling_now(state, home))
    assert dig.ceiling_now(state, home) > dig.FIRST_BYTES             # it grows as the pace is measured


def test_a_sample_bigger_than_the_ceiling_is_read_only_that_far(tmp_path):
    # Intention (BUILD_LOG 2432): a big file is a good sample, not an impossible one - the first part of it is as
    # real as the whole for measuring how a knob writes, and it keeps a reading inside its seconds.
    state = _state(tmp_path)
    big = state / "journals" / "continuous.jsonl"
    assert big.stat().st_size > 1024
    got = dig.one_reading(state, say=lambda _line: None, ceiling=1024)
    row = dig.rows(mine_home(state))[-1]
    assert got["kind"] in ("read", "moved") and row["sample_bytes"] <= 1024 * row["samples"]
    assert "+1024" in row["on"] or "+" in row["on"]                   # the reading says how much it read


def test_a_knob_that_means_nothing_at_a_point_is_not_in_it():
    # Intention: the bands of a set kept as varints are neither written nor read, so a point that moved them
    # would be the same bytes under another name. The walk leaves them out until the way is the one that uses them.
    varint = {"set_form": "varint", "zipf_bands": 8, "zipf_step": 16}
    moved = [point for point, _moved in space.singles("number_set", varint)]
    assert all("zipf_bands" not in point or point.get("set_form") == "ratio" for point in moved)
    assert all("book_thousandths" not in point or point.get("set_form") == "book" for point in moved)
    assert [point["set_form"] for point, _m in space.singles("number_set", varint)] == ["ratio", "book"]
    ratio = {"set_form": "ratio", "zipf_bands": 8, "zipf_step": 16}
    turned = {name for _point, moved_names in space.singles("number_set", ratio) for name in moved_names}
    assert turned == {"set_form", "zipf_bands", "zipf_step"}      # every knob of the form is walked where it counts


def test_two_knobs_are_read_together_only_once_each_has_won_on_its_own():
    # Intention (Andrew, 2026-11-18 02:41: cover as much of the permutation space as we can): two things that each
    # helped may help more together, or less - which is only known by reading it. Two that each lost are two losses,
    # so the space opens where the record has earned it.
    best = {"set_form": "ratio", "zipf_bands": 8, "zipf_step": 16}
    assert space.togethers("number_set", best, space.won_values([])) == []
    lost = [{"kind": "lost", "moved": [{"setting": "zipf_bands", "from": 8, "to": 4}]}]
    assert space.togethers("number_set", best, space.won_values(lost)) == []
    won = [{"kind": "won", "moved": [{"setting": "zipf_bands", "from": 8, "to": 4}]},
           {"kind": "won", "moved": [{"setting": "zipf_step", "from": 16, "to": 32}]}]
    together = space.togethers("number_set", best, space.won_values(won))
    assert [(point["zipf_bands"], point["zipf_step"], sorted(moved)) for point, moved in together] == [
        (4, 32, ["zipf_bands", "zipf_step"])]


def test_a_point_is_offered_once_and_read_once(tmp_path):
    state = _state(tmp_path)
    best = {"chunk_bytes": 65536}
    offered = [space.words(point) for point, _moved in space.to_read("function_book", best, [])]
    assert offered == sorted(set(offered)) or len(offered) == len(set(offered))
    # a reading already in the record is not offered again, however it was written down
    seen = [{"kind": "lost", "form": "function_book", "point": "chunk_bytes=32768", "on": "a@1+2"},
            {"kind": "lost", "knob": "chunk_bytes", "value": 131072, "on": "a@1+2"}]
    assert dig._read_already(seen) == {("function_book", "chunk_bytes=32768", "a@1+2"),
                                       ("function_book", "chunk_bytes=131072", "a@1+2")}


def test_a_reading_that_moves_two_knobs_at_once_moves_both_bests(tmp_path, monkeypatch):
    state = _state(tmp_path)
    # Intention: the whole point of a permutation - the pair is read as ONE reading, and when the pair wins both
    # of its knobs are what the warp writes with from then on. One knob at a time is read first (it is the cheaper
    # information), so the pair is taken from the walk here rather than waited for.
    best_file.moved(state, "set_form", "ratio", {"kind": "won"})
    for row in ({"kind": "won", "moved": [{"setting": "zipf_bands", "from": 8, "to": 4}]},
                {"kind": "won", "moved": [{"setting": "zipf_step", "from": 16, "to": 32}]}):
        dig._write(mine_home(state), row)
    best = space.best_point(best_file.read(state), "number_set")
    offered = space.to_read("number_set", best, dig.rows(mine_home(state)))
    pairs = [(point, moved) for point, moved in offered if len(moved) == 2]
    assert len(offered[0][1]) == 1 and pairs                      # one knob first, the pair further down the walk
    point, moved = pairs[0]
    smaller = space.words(point)
    monkeypatch.setitem(FORMS["number_set"], "reading",
                        lambda at, raw: {"bytes": 10 if space.words(at) == smaller else 20,
                                         "seconds": 0.0, "same": True, "pieces": 1})
    chosen = [("made_up", tmp_path / "a_file", 8, 1)]
    (tmp_path / "a_file").write_bytes(b"12345678")
    got = dig._read(state, mine_home(state), "number_set", point, best, moved, chosen, "a@1+8",
                    say=lambda _line: None)
    assert got["kind"] == "moved" and len(got["moved"]) == 2
    held = best_file.read(state)
    assert (held["zipf_bands"], held["zipf_step"], held["set_form"]) == (4, 32, "ratio")
    # the reading is kept as the point it was, so it is never read again
    assert dig.rows(mine_home(state))[-1]["point"] == smaller


def test_a_way_knob_is_kept_as_its_word_and_read_back_as_one(tmp_path):
    state = _state(tmp_path)
    # Intention: "which way" is not a number - it is kept and read as the word the form itself says.
    assert best_file.read(state)["set_form"] == as_written()["set_form"]
    best_file.moved(state, "set_form", "ratio", {"kind": "won", "bytes_at_best": 10, "bytes_at_value": 9})
    assert best_file.read(state)["set_form"] == "ratio"
    assert best_file.value(state, "set_form") == "ratio"
    best_file.moved(state, "set_form", "not a way of this form", {"kind": "won"})
    best_file.forget()
    assert best_file.read(state)["set_form"] == as_written()["set_form"]   # only its own ways are read back
    assert ladder("set_form", "ratio") == ["varint", "book"]      # every other way it has


def test_every_way_a_set_of_numbers_can_be_kept_reads_back_the_very_same_numbers():
    # Intention (BUILD_LOG 2466): the mine may only ever turn a way whose form reads back on its own. All three
    # ways of keeping a set of whole numbers are read here on the same bytes: the lane's own varints, the ratio of
    # the set's offset from Zipf's law, and the number book (each different number at its least form, with one
    # place a number in order). Which is smallest is for the mine to find on real files, not for anyone to say.
    raw = bytes(range(256)) * 4
    sizes = {}
    for way in KNOBS["set_form"]["ways"]:
        got = FORMS["number_set"]["reading"](dict(as_written(), set_form=way), raw)
        assert got["same"] is True, way
        sizes[way] = got["bytes"]
    assert set(sizes) == {"ratio", "varint", "book"} and all(size > 0 for size in sizes.values())


def test_the_books_own_search_time_is_a_knob_of_the_book_way_alone():
    # Intention: how long the book's search for one number's least form may take changes only how deep it looked,
    # never what an old set means - every form it writes says for itself what it is. It means nothing when the
    # way is not the book, so the walk leaves it out there.
    assert KNOBS["book_thousandths"]["only_when"] == ("set_form", "book")
    assert means_anything("book_thousandths", {"set_form": "book"}) is True
    assert means_anything("book_thousandths", {"set_form": "ratio"}) is False
    at_the_book = dict(as_written(), set_form="book")
    walked = space.singles("number_set", at_the_book)
    turned = {name for _point, moved in walked for name in moved}
    assert turned == {"set_form", "book_thousandths"}               # the ratio's knobs are not turned here
    # and the ratio's knobs come back by themselves at a point that uses them
    at_ratio = [point for point, moved in walked if point.get("set_form") == "ratio"]
    assert at_ratio and "zipf_bands" in at_ratio[0]
    assert all("book_thousandths" not in point for point in at_ratio)
