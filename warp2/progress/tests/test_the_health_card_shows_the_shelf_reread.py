# WARP3/warp2/progress/tests/test_the_health_card_shows_the_shelf_reread.py
# Pathway   : WARP3 / progress / the shelf re-read on the face.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : pieces_book/reread.py, progress/shelf_reread.py, progress/health.py, app/parts/health_card.py.
# Description: every shelf file is read back again and checked; each one that does not come back the same is
#   named in the record, and the count checked / not the same is on the health card (BUILD_LOG 3004).
# User intention: a thing that can go wrong with no sign is counted on a face Andrew reads (Muse 3850/3852).
import json


# Intention: the health record as read, with free RAM and commit held steady so only the shelf line varies.
def _health(tmp_path, monkeypatch):
    from warp2.progress.health import Health
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 6000 * 2**20)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: 900 * 2**20)
    return Health(tmp_path, clock=lambda: 100).read()


# Intention: checks that: no reread reads as not reread yet.
def test_no_reread_reads_as_not_reread_yet(tmp_path, monkeypatch):
    from warp2.progress.shelf_reread import reread_words
    health = _health(tmp_path, monkeypatch)
    assert health["shelf_reread"] is None
    assert reread_words(health["shelf_reread"]) == "not re-read yet"


# Intention: checks that: a bad shelf file is named and counted.
def test_a_bad_shelf_file_is_named_and_counted(tmp_path, monkeypatch):
    from warp2.pieces_book import reread, run
    from warp2.progress.shelf_reread import reread_words
    from warp2.pieces_book.shelf import Shelf
    shelf = tmp_path / "store" / "pieces_book" / "bytes" / "edition-0001"
    for i, name in enumerate(("good.bin", "bad.bin", "also.bin")):
        Shelf(shelf).add(name, b"x" * (i + 1), 1, [], b"", b"")

    # Intention: a stand-in give_back: one named file fails as a bad shelf file would; the rest come back.
    def back(folder, name, say=print):
        if name == "bad.bin":
            raise ValueError("bad.bin read from the shelf is not the file that was kept")
        return b""
    monkeypatch.setattr(run, "give_back", back)
    record = reread.reread_all(tmp_path, say=lambda *a, **k: None)
    assert record["done"] and record["checked"] == 3 and record["not_matching"] == 1
    assert record["named"][0]["name"] == "bad.bin" and record["named"][0]["cut"] == "bytes"
    kept = json.loads((tmp_path / "store" / "pieces_book" / "reread.json").read_text())
    assert kept["named"][0]["why"].startswith("ValueError")
    words = reread_words(_health(tmp_path, monkeypatch)["shelf_reread"])
    assert words.startswith("3 checked, 1 not the same · ")


# Intention: checks that: a clean reread reads zero.
def test_a_clean_reread_reads_zero(tmp_path, monkeypatch):
    from warp2.progress.shelf_reread import reread_words
    home = tmp_path / "store" / "pieces_book"
    home.mkdir(parents=True)
    (home / "reread.json").write_text(json.dumps({"checked": 323, "not_matching": 0, "when": "2026-12-16T10:30:00Z"}))
    assert reread_words(_health(tmp_path, monkeypatch)["shelf_reread"]) == "323 checked, 0 not the same · 2026-12-16T10:30:00Z"


# Intention: checks that: the card carries the line.
def test_the_card_carries_the_line(tmp_path, monkeypatch):
    import pytest
    pytest.importorskip("PySide6")
    from warp2.app.parts.health_card import health_lines
    assert dict(health_lines(_health(tmp_path, monkeypatch), {}))["Shelf re-read"] == "not re-read yet"


# Intention: checks that: a reread goes on across calls and shows so far.
def test_a_reread_goes_on_across_calls_and_shows_so_far(tmp_path, monkeypatch):
    from warp2.pieces_book import reread, run
    from warp2.progress.shelf_reread import reread_words
    from warp2.pieces_book.shelf import Shelf
    shelf = tmp_path / "store" / "pieces_book" / "varint" / "edition-0001"
    for i, name in enumerate(("a.bin", "b.bin", "c.bin")):
        Shelf(shelf).add(name, b"x" * (i + 1), 1, [], b"", b"")
    read = []

    # Intention: a stand-in give_back: one named file fails as a bad shelf file would; the rest come back.
    def back(folder, name, say=print):
        read.append(name)
        if name == "a.bin":
            raise ValueError("not the file that was kept")
        return b""
    monkeypatch.setattr(run, "give_back", back)
    first = reread.reread_all(tmp_path, seconds=0.0, say=lambda *a, **k: None)
    assert first == {"done": False, "had": 0, "of": 3} and read == []
    clock = iter([0.0, 0.0, 5.0])
    monkeypatch.setattr(reread, "_clock", lambda: next(clock))
    second = reread.reread_all(tmp_path, seconds=1.0, say=lambda *a, **k: None)
    assert second["done"] is False and read == ["a.bin"]
    assert reread_words(_health(tmp_path, monkeypatch)["shelf_reread"]) == "going: 1 so far, 1 not the same"
    monkeypatch.setattr(reread, "_clock", lambda: 0.0)
    third = reread.reread_all(tmp_path, say=lambda *a, **k: None)
    assert third["done"] and read == ["a.bin", "b.bin", "c.bin"] and third["checked"] == 3 and third["not_matching"] == 1
    home = tmp_path / "store" / "pieces_book"
    assert not (home / "reread.going.jsonl").exists() and (home / third["answers"]).is_file()
