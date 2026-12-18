# WARP3/warp2/work/side/tests/test_the_shelf_reread_is_its_own_side_step.py
# Pathway   : WARP3 / work / side / the shelf re-read as the warp's own step.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : warp2/work/side/shelf_reread.py, warp2/work/side/turns.py (ORDER), warp2/pieces_book/reread.py.
# Description: the re-read of the pieces book's shelves runs as its own side step (not inside the book's turn), a
#   turn as long as the longest file measured; done, it rests as long as the re-read took, and reads again at once
#   when it found a file not the same (BUILD_LOG 3005; Muse 3855).
# User intention: Andrew's protocol - keep everything, measure it, show it; temperatures, not bars.
import json


# Intention: a made-up shelf holding the named files, small and different in size.
def _shelf(tmp_path, names):
    from warp2.pieces_book.shelf import Shelf
    shelf = tmp_path / "store" / "pieces_book" / "bytes" / "edition-0001"
    for i, name in enumerate(names):
        Shelf(shelf).add(name, b"x" * (i + 1), 1, [], b"", b"")


# Intention: checks that: the step is in the warps order.
def test_the_step_is_in_the_warps_order():
    from warp2.work.side import turns
    from warp2.work.side.shelf_reread import ShelfRereadStep
    from warp2.work.side.pieces_book import PiecesBookStep
    assert ShelfRereadStep in turns.ORDER and PiecesBookStep in turns.ORDER
    assert ShelfRereadStep.verb == "reread_the_shelves"


# Intention: checks that: a turn reads and finishes and each answer is timed.
def test_a_turn_reads_and_finishes_and_each_answer_is_timed(tmp_path, monkeypatch):
    from warp2.pieces_book import reread, run
    from warp2.work.side.shelf_reread import ShelfRereadTurn
    _shelf(tmp_path, ("a.bin", "b.bin"))
    monkeypatch.setattr(run, "give_back", lambda folder, name, say=print: b"")
    said = ShelfRereadTurn(tmp_path)()
    assert said["did"] == "re-read finished" and said["checked"] == 2 and said["not_matching"] == 0
    record = json.loads((tmp_path / "store" / "pieces_book" / "reread.json").read_text())
    assert isinstance(record["began_at"], float) and record["ended_at"] >= record["began_at"]
    rows = [json.loads(l) for l in (tmp_path / "store" / "pieces_book" / record["answers"]).read_text().splitlines()]
    assert all(isinstance(r["seconds"], float) and isinstance(r["at"], float) for r in rows)
    assert reread.longest_file(tmp_path) == max(r["seconds"] for r in rows)


# Intention: checks that: done it rests as long as it took then reads again.
def test_done_it_rests_as_long_as_it_took_then_reads_again(tmp_path, monkeypatch):
    from warp2.pieces_book import reread
    home = tmp_path / "store" / "pieces_book"
    home.mkdir(parents=True)
    (home / "reread.json").write_text(json.dumps({"checked": 3, "not_matching": 0, "began_at": 1000.0,
                                                  "ended_at": 4600.0}))
    assert reread.due(tmp_path, now=5000.0)[0] is False
    assert reread.due(tmp_path, now=8200.0)[0] is True
    from warp2.work.side.shelf_reread import reread_turn
    monkeypatch.setattr(reread, "_wall", lambda: 5000.0)
    assert reread_turn(tmp_path)["did"] == "resting"


# Intention: checks that: a file not the same bumps the next reread.
def test_a_file_not_the_same_bumps_the_next_reread(tmp_path):
    from warp2.pieces_book import reread
    home = tmp_path / "store" / "pieces_book"
    home.mkdir(parents=True)
    (home / "reread.json").write_text(json.dumps({"checked": 3, "not_matching": 1, "began_at": 1000.0,
                                                  "ended_at": 4600.0}))
    now, why = reread.due(tmp_path, now=4601.0)
    assert now is True and "not the same" in why


# Intention: checks that: a reread going is carried on and none yet starts one.
def test_a_reread_going_is_carried_on_and_none_yet_starts_one(tmp_path):
    from warp2.pieces_book import reread
    assert reread.due(tmp_path)[0] is True
    home = tmp_path / "store" / "pieces_book"
    home.mkdir(parents=True)
    (home / "reread.json").write_text(json.dumps({"checked": 3, "not_matching": 0, "began_at": 1.0, "ended_at": 9e12}))
    (home / "reread.going.jsonl").write_text(json.dumps({"cut": "bytes", "edition": "edition-0001", "name": "a"}) + "\n")
    assert reread.due(tmp_path) == (True, "a re-read is going")
