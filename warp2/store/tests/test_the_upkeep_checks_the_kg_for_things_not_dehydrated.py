# WARP3/warp2/store/tests/test_the_upkeep_checks_the_kg_for_things_not_dehydrated.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_upkeep_checks_the_kg_for_things_not_dehydrated.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/not_dehydrated.py (look, words, Held, in_a_dehydrated_home, KEPT),
#              warp2/work/side/keep_kg_small.py (KeepKgSmallStep - the upkeep step that makes the look),
#              warp2/corpus/convert/state_text.py (keep_state_text - a file really held small),
#              warp2/tags/lane.py (TagLane), warp2/record/journal.py, warp2/record/kept_file.py,
#              projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    The warp's upkeep of its KG looks through the KG's home for files not dehydrated. A file in a dehydrated home
#    or held by the KG's corpus is not counted; a plain file is, the lane's live segment too, by folder, with its
#    bytes and an example. The look changes nothing, goes on from where the last one stopped without listing a
#    folder twice, always does at least one folder, and the upkeep step says what a whole sweep found.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able
#    to go into it unless it is dehydrated and there should be a check for nondehydrated things in the upkeep
#    step of the warp". BUILD_LOG 2379.
# ============================================================================
"""The upkeep step's check finds what in the KG is not dehydrated, and only that."""
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.corpus.convert.state_text import keep_state_text
from warp2.record import journal
from warp2.record.kept_file import read_kept
from warp2.store import not_dehydrated
from warp2.store.not_dehydrated import KEPT, in_a_dehydrated_home, look, words
from warp2.tags.lane import TagLane
from warp2.work.side.keep_kg_small import KeepKgSmallStep


def _kg(tmp_path):
    """Intention: a KG's home with plain files (evidence, the live lane), small forms in their homes, and a file
    with nothing in it."""
    store = tmp_path / "state" / "store"
    for folder in ("evidence/00", "evidence/01", "tags/dehydrated", "pieces_book/bytes", "media_small/book", "chat_learning"):
        (store / folder).mkdir(parents=True)
    (store / "evidence" / "00" / "aa.z").write_bytes(b"a payload kept the old way" * 4)
    (store / "evidence" / "01" / "bb.z").write_bytes(b"another payload kept the old way" * 4)
    (store / "tags" / "tags.jsonl").write_bytes(b'{"fact": "assert"}\n' * 9)
    (store / "tags" / "dehydrated" / "entries-0001.bin").write_bytes(b"small")
    (store / "pieces_book" / "bytes" / "kept-0001.bin").write_bytes(b"small")
    (store / "media_small" / "book" / "page.bin").write_bytes(b"small")
    (store / "view.sqlite3").write_bytes(b"")
    return tmp_path / "state", store


def test_plain_files_are_found_and_small_forms_are_not(tmp_path):
    state, store = _kg(tmp_path)
    before = {path: path.read_bytes() for path in store.rglob("*") if path.is_file()}
    said = look(state)
    assert said["finished"] and said["not_dehydrated"] == 3                       # two payloads and the live lane
    whole = read_kept(state.joinpath(*KEPT), None)["last_whole"]
    assert whole["found"]["evidence"]["count"] == 2 and whole["found"]["evidence"]["example"] == "evidence/00/aa.z"
    assert whole["found"]["tags"] == {"count": 1, "bytes": 9 * 19, "example": "tags/tags.jsonl"}
    assert said["bytes"] == sum(row["bytes"] for row in whole["found"].values())
    assert "pieces_book" not in whole["found"] and "media_small" not in whole["found"] and "." not in whole["found"]
    assert {path: path.read_bytes() for path in store.rglob("*") if path.is_file()} == before   # nothing changed
    assert in_a_dehydrated_home(("tags", "dehydrated", "x")) and not in_a_dehydrated_home(("tags", "archive"))
    assert "3 of" in words(said) and "evidence" in words(said)


def test_a_file_the_kgs_corpus_holds_small_is_not_counted(tmp_path):
    state, store = _kg(tmp_path)
    (store / "chat_learning" / "kept.log").write_bytes(b"a line that is kept small\n" * 3000)
    keep_state_text(state, say=lambda *_a, **_k: None)
    (store / "chat_learning" / "new.log").write_bytes(b"a line written after the keeping\n" * 3000)
    look(state)
    found = read_kept(state.joinpath(*KEPT), None)["last_whole"]["found"]
    assert found["chat_learning"]["count"] == 1 and found["chat_learning"]["example"] == "chat_learning/new.log"


def test_a_segment_written_small_with_its_original_still_beside_it_is_counted_apart(tmp_path, monkeypatch):
    state, store = _kg(tmp_path)
    (store / "tags" / "archive").mkdir()
    (store / "tags" / "archive" / "tags-0001.jsonl").write_bytes(b'{"fact": "assert"}\n' * 5)
    (store / "tags" / "archive" / "tags-0002.jsonl").write_bytes(b'{"fact": "assert"}\n' * 5)
    monkeypatch.setattr(not_dehydrated.Held, "small_segment", lambda self, name: name == "tags-0001.jsonl")
    said = look(state)
    assert said["originals_beside"] == {"count": 1, "bytes": 5 * 19}             # written small, original still there
    found = read_kept(state.joinpath(*KEPT), None)["last_whole"]["found"]
    assert found["tags"]["count"] == 2                                            # the live lane and segment 2


def test_a_look_goes_on_from_the_last_and_lists_no_folder_twice(tmp_path, monkeypatch):
    state, _store = _kg(tmp_path)
    whole = look(tmp_path / "state")
    listed, listing = [], not_dehydrated._listing
    monkeypatch.setattr(not_dehydrated, "_listing", lambda folder: listed.append(folder) or listing(folder))
    first = look(state, 0.0)                                                      # no time: still one folder
    assert not first["finished"] and len(listed) == 1 and first["last_whole"]["not_dehydrated"] == 3
    looks = 1
    while not look(state, 0.0)["finished"]:
        looks += 1
    assert len(listed) == len(set(listed)) and looks > 1                          # carried on; no folder twice
    again = read_kept(state.joinpath(*KEPT), None)["last_whole"]
    assert (again["seen"], again["not_dehydrated"], again["bytes"]) == (whole["seen"], 3, whole["bytes"])


def test_a_kg_with_nothing_plain_says_so(tmp_path):
    state = tmp_path / "state"
    (state / "store" / "tags" / "dehydrated").mkdir(parents=True)
    (state / "store" / "tags" / "dehydrated" / "entries-0001.bin").write_bytes(b"small")
    said = look(state)
    assert said["finished"] and said["not_dehydrated"] == 0 and said["worst"] is None
    assert "are dehydrated" in words({**said, "seen": 1})


def _shared(tmp_path, monkeypatch) -> SimpleNamespace:
    """Intention: a state whose tag lane has closed segments, and what the upkeep step reads of `shared`."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "state" / "store" / "tags" / "tags.jsonl")
    for number in range(300):
        lane.append({"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "",
                                               "attr": "status", "value": "built", "confidence": 900,
                                               "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                               "stamp": "6cfebf804e787d7f", "proof": 4}})
    said = []
    return SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=lambda text, **_: said.append(text), said=said,
                           loop=SimpleNamespace(store=None))


def test_the_upkeep_step_makes_the_check_and_says_what_a_whole_sweep_found(tmp_path, monkeypatch):
    shared = _shared(tmp_path, monkeypatch)
    payload = shared.state / "store" / "evidence" / "00" / "aa.z"
    payload.parent.mkdir(parents=True)
    payload.write_bytes(b"a payload kept the old way" * 4)
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    assert done["kg_check_finished"] and not done["kg_check_error"]
    assert done["kg_not_dehydrated"] >= 2                                         # the payload and the live lane
    assert any(line.startswith("Knowledge graph check:") and "not dehydrated" in line for line in shared.said)


def test_a_check_that_fails_is_said_and_the_turns_keeping_stays(tmp_path, monkeypatch):
    shared = _shared(tmp_path, monkeypatch)

    def broken(state, seconds=None):
        raise OSError("the KG's home could not be read")
    monkeypatch.setattr(not_dehydrated, "look", broken)
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    assert done["done"] >= 2 and "OSError" in done["kg_check_error"] and done["kg_not_dehydrated"] is None


def test_a_file_in_a_kept_form_and_the_pictures_second_book_are_not_counted(tmp_path):
    """BUILD_LOG 2389: a file kept by the function book (what write_kept writes) and a payload the evidence door
    wrote are dehydrated by themselves; the pictures' book_kept_back/book holds the same pages as their book."""
    from warp2.equation_book import kept_files
    from warp2.record.evidence_small import kept
    state, store = _kg(tmp_path)
    (store / "media_small" / "book_kept_back" / "book").mkdir(parents=True)
    (store / "media_small" / "book_kept_back" / "book" / "page-2d.bin").write_bytes(b"a page of the book" * 9)
    (store / "media_small" / "book_kept_back" / "kept.sqlite3").write_bytes(b"a plain file beside the book")
    (store / "tags" / "done.json").write_bytes(kept_files.MAGIC + b"what the function book kept")
    (store / "evidence" / "00" / "cc.part").write_bytes(kept("cc", b"a payload the door wrote " * 40))
    look(state)
    found = read_kept(state.joinpath(*KEPT), None)["last_whole"]["found"]
    assert found["media_small"] == {"count": 1, "bytes": 28, "example": "media_small/book_kept_back/kept.sqlite3"}
    assert found["tags"]["count"] == 1 and found["evidence"]["count"] == 2    # only the live lane; only the two old payloads

