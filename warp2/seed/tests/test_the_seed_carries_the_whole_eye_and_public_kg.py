# WARP3/warp2/seed/tests/test_the_seed_carries_the_whole_eye_and_public_kg.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/tests/test_the_seed_carries_the_whole_eye_and_public_kg.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/seed/{grow,carried,start}.py, warp2/share/{home,trust,feed}.py, warp2/store/store.py;
#              (stdlib) json, os, sqlite3, zipfile.
#  Description:
#    BUILD_LOG 2243. The seed folder carries every file of the Eye (nothing left
#    out) and the whole public feed, signed by the maker; a second carry copies
#    only what moved and puts aside, never deletes, what is gone; a tensor book
#    is copied while its write lock is held; a start puts the Eye and the
#    public KG in the new warp and refuses a file its maker did not sign; a
#    seed's public KG is read up to its last chunk and no further.
#  User intention (Andrew, 2026-11-25): "It should have the current eye and the
#    public kg"; "I have never said to limit the eye nor not the kg on the
#    public side."
# ============================================================================
from __future__ import annotations

import gzip
import json
import sqlite3

import pytest

from warp2.seed import carried as carried_module
from warp2.seed.carried import Carried, Carrier
from warp2.seed.grow import SeedGrower
from warp2.seed.start import Refused, Start
from warp2.share import FeedReader, FeedWriter
from warp2.share.home import ShareHome
from warp2.share.trust import TRUSTED, MachineKey, Peers
from warp2.store.store import Store

TIME = 3600.0
EYE_FILES = {"concept_web.json": b'{"web": 1}', "hierarchy.json": b'{"h": 2}', "parts.json": b"{}",
             "concept_web.json.1-2.pieces": b'{"half', "errors/e.txt": b"err",
             "pairs_retired/old.pt.tags": b"old", "pairs_small/cat.tags": b"cat-tags",
             "pairs_small/book/page-00.g3.bin": b"\x01\x02\x03" * 100, "pairs_small/book/upkeep.json": b"{}",
             "pairs_small/book_kept_back/page-01.bin": b"kept", "pairs_small/pages_retired/page-02.bin": b"ret"}
# Intention (BUILD_LOG 2244): beside the Eye, not of it - not carried: a cut-off save's temporary file, retired pages.
NOT_CARRIED = ("concept_web.json.1-2.pieces", "pairs_small/pages_retired/page-02.bin")


def _index(path, row):
    """Intention: a tensor book's index with one row, as the book keeps it (its own transactions)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    index = sqlite3.connect(path, isolation_level=None)
    index.execute("CREATE TABLE IF NOT EXISTS tensor (tag BLOB PRIMARY KEY, page TEXT)")
    index.execute("INSERT OR REPLACE INTO tensor VALUES (?, ?)", row)
    index.close()


def _feed(home):
    """Intention: this machine's public feed - its key and one chunk with its note."""
    MachineKey(home).publish()
    feed = home.feed_of(home.machine)
    (feed / "000000000.jsonl.gz").write_bytes(gzip.compress(b'{"fact": "assert"}\n'))
    (feed / "000000000.note.json").write_text(json.dumps({"chunk": 0, "machine": home.machine}), encoding="utf-8")


@pytest.fixture
def maker(tmp_path, monkeypatch):
    """Intention: a maker warp with a whole Eye (books, small forms, retired pages, leftovers) and a public feed."""
    monkeypatch.delenv("WARP3_SHARE_DIR", raising=False)
    monkeypatch.delenv("WARP3_SEED_DIR", raising=False)
    root = tmp_path / "maker" / "WARP3"
    for rel, text in {"warp2/__init__.py": "", "warp2/main.py": "X = 1\n", "pyproject.toml": "[project]\n"}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    state = root / "state"
    eye = state / "models" / "eye"
    for rel, data in EYE_FILES.items():
        (eye / rel).parent.mkdir(parents=True, exist_ok=True)
        (eye / rel).write_bytes(data)
    _index(eye / "pairs_small" / "book" / "index.sqlite3", (b"cat", "page-00.g3.bin"))
    _index(eye / "pairs_small" / "book_kept_back" / "index.sqlite3", (b"old", "page-01.bin"))
    _feed(ShareHome(root, state))
    said = SeedGrower(root, state, slicer=lambda e, out: {"exported": False, "why": "no eye"}).turn()
    return {"root": root, "state": state, "eye": eye, "said": said, "seed": tmp_path / "maker" / "WARP3_SEED"}


def test_every_file_of_the_eye_and_the_whole_public_feed_is_carried_and_signed(maker):
    """Intention: nothing of the current Eye is left out - books, small forms, all of it; not what lies beside it
    unused (retired pages, a cut-off save's temporary file - BUILD_LOG 2244); the feed whole; the list signed by the
    key the seed's card names."""
    seed = maker["seed"]
    for rel, data in EYE_FILES.items():
        if rel in NOT_CARRIED:
            assert not (seed / "eye" / rel).exists(), rel
        else:
            assert (seed / "eye" / rel).read_bytes() == data, rel
    copied = sqlite3.connect(seed / "eye" / "pairs_small" / "book" / "index.sqlite3")
    assert copied.execute("SELECT page FROM tensor WHERE tag = ?", (b"cat",)).fetchone() == ("page-00.g3.bin",)
    copied.close()
    home = ShareHome(maker["root"], maker["state"])
    feed = seed / "public_kg" / "feeds" / home.machine
    assert (feed / "000000000.jsonl.gz").is_file() and (feed / "key.pub").is_file()
    carried = maker["said"]["carried"]
    assert carried["did"] == "carried" and carried["eye"]["whole"] and carried["public_kg"]["chunks"] == 1
    assert carried["eye"]["files"] == len(EYE_FILES) - len(NOT_CARRIED) + 2
    key = MachineKey(home).public_hex
    assert Carried(seed).check({"machine": home.machine, "key": key}) == ""
    assert "the whole Eye" in (seed / "SEED_NOTES.txt").read_text(encoding="utf-8")
    assert "Code only" not in (seed / "SEED_NOTES.txt").read_text(encoding="utf-8")


def test_a_second_carry_copies_only_what_moved_and_lets_go_of_a_copy_whose_file_is_gone(maker):
    """Intention: an unchanged Eye copies nothing again; a changed file is copied; the copy of a file gone from the
    Eye is let go - the seed is a copy (BUILD_LOG 2244; before, it was moved into _not_current/)."""
    seed = maker["seed"]
    again = Carrier(maker["root"], maker["state"], seed).turn()
    assert again["eye"]["copied"] == 0
    (maker["eye"] / "concept_web.json").write_bytes(b'{"web": 2, "grown": true}')
    (maker["eye"] / "errors" / "e.txt").unlink()
    moved = Carrier(maker["root"], maker["state"], seed).turn()
    assert moved["eye"]["copied"] == 1 and moved["eye"]["let_go"] == 1
    assert (seed / "eye" / "concept_web.json").read_bytes() == b'{"web": 2, "grown": true}'
    assert not (seed / "eye" / "errors" / "e.txt").exists() and not (seed / "_not_current").exists()


def test_a_book_is_copied_while_its_write_lock_is_held(maker, monkeypatch):
    """Intention: while the seed copies a book's index, no other writer can take the book's write lock."""
    seen = []
    copy_index = carried_module.BookHold.copy_index

    def watched(hold, target):
        other = sqlite3.connect(hold.folder / "index.sqlite3", isolation_level=None, timeout=0.1)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.execute("ROLLBACK")
            seen.append("taken")
        except sqlite3.OperationalError:
            seen.append("held")
        finally:
            other.close()
        return copy_index(hold, target)

    monkeypatch.setattr(carried_module.BookHold, "copy_index", watched)
    Carrier(maker["root"], maker["state"], maker["seed"]).turn()
    assert seen == ["held", "held"]


def test_a_start_plants_the_eye_and_public_kg_and_refuses_a_file_not_signed(maker, tmp_path):
    """Intention: a new warp started from the seed folder has the whole Eye and the maker's public feed, the maker
    pinned only up to the seed's last chunk; a carried file changed after signing refuses the start."""
    seed = maker["seed"]
    new = tmp_path / "new" / "WARP3"
    said = Start(seed / "warp_seed.zip", new, "own").run()
    assert said["planted"]["planted"] and said["planted"]["eye"]["put"] == len(EYE_FILES) - len(NOT_CARRIED) + 2
    for rel, data in EYE_FILES.items():
        if rel not in NOT_CARRIED:
            assert (new / "state" / "models" / "eye" / rel).read_bytes() == data, rel
    machine = ShareHome(maker["root"], maker["state"]).machine
    home = ShareHome(new, new / "state")
    assert (home.feed_of(machine) / "000000000.jsonl.gz").is_file()
    pin = Peers(home).known[machine]
    assert pin["state"] == TRUSTED and pin["until_chunk"] == 1
    (seed / "eye" / "concept_web.json").write_bytes(b'{"web": "changed"}')
    with pytest.raises(Refused, match="not the file its maker signed"):
        Start(seed / "warp_seed.zip", tmp_path / "other" / "WARP3", "own").run()


def test_a_seeds_public_kg_is_read_up_to_its_last_chunk_and_no_further(tmp_path):
    """Intention: a machine pinned with until_chunk is read to that chunk only - the seed's public KG, no tie back."""
    state_a, state_b = tmp_path / "a" / "state", tmp_path / "b" / "state"
    a = Store(state_a, view_path=tmp_path / "a" / "view.sqlite3")
    b = Store(state_b, view_path=tmp_path / "b" / "view.sqlite3")
    home_a = ShareHome(tmp_path / "a" / "WARP3", state_a, machine="a", share_dir=tmp_path / "share")
    home_b = ShareHome(tmp_path / "b" / "WARP3", state_b, machine="b", share_dir=tmp_path / "share")
    MachineKey(home_a).publish()
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    a.assert_fact("concept:dog", "supports", "finding:dogs_bark")
    FeedWriter(a, home_a).write(TIME)
    peers = Peers(home_b)
    peers.known["a"] = {"state": TRUSTED, "key": MachineKey(home_a).public_hex, "fingerprint": "", "until_chunk": 1}
    peers.keep()
    got = FeedReader(b, home_b).read(TIME)["a"]
    assert got["chunks"] == 1 and got["stated"] == 1
