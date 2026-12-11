# Pathway: projects/behemoth_eye/eye/tests/test_hierarchy_relations_are_kept_when_nothing_moved.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/hierarchy/kept_relations.py, eye/hierarchy/summary.py, eye/piece_json.py, eye/save_pace.py; json, torch.
# Description: hierarchy.json's relations are copied from the last write when their key is the same, made again
#   when anything they are made from moved or the file is not the one written, and cross-checked after an earned gap (2215).
# User intention: Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment and that can cost so
#   much over time." (BUILD_LOG 1574, 2214)
"""Intention: the same bytes as before, with the rows made again only when they could come out different."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import torch

from projects.behemoth_eye.eye.piece_json import PieceJson, Raw, Sections

kept_mod = importlib.import_module("projects.behemoth_eye.eye.hierarchy.kept_relations")
summary_mod = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")


class Book:
    """Intention: a relation book with only what each_standing and the key read; it counts each_standing's reads."""

    def __init__(self, n: int = 6, seed: int = 0) -> None:
        g = torch.Generator().manual_seed(seed)
        value = torch.rand((n, n), generator=g) * 2 - 1
        self.t = {"stands": (value.abs() > 0.3), "value": value, "shared": torch.rand((n, n), generator=g) * 9}
        self.train = SimpleNamespace(names=[f"n{i}" for i in range(n)])
        self.reads = 0

    def table(self):
        self.reads += 1
        return self.t


def write(home: Path, book: Book, actions: Book = None, stamp: float = 1.0):
    """Intention: one save of a hierarchy.json as warp_eye writes it - Sections, a volatile stamp, then settle()."""
    from projects.behemoth_eye.eye.save_pace import ChangedFiles
    from projects.behemoth_eye.eye.warp_eye import _atomic
    kept = kept_mod.KeptRelations(home)
    actions = actions or Book(3, seed=9)
    value = {"written": stamp, "concepts": {"tree": None, "relations": kept.of("concepts", book), "sets": 4},
             "actions": {"relations": kept.of("actions", actions)}}
    ChangedFiles().write_pieces(home / "hierarchy.json",
                                PieceJson(Sections([(k, lambda v=v: v) for k, v in value.items()])), _atomic)
    kept.settle()
    return kept


def expected(book: Book, actions: Book = None, stamp: float = 1.0) -> bytes:
    """Intention: the bytes the old code wrote - every standing row, as json.dumps gives them."""
    actions = actions or Book(3, seed=9)
    return json.dumps({"written": stamp, "concepts": {"tree": None, "relations": summary_mod.standing(book), "sets": 4},
                       "actions": {"relations": summary_mod.standing(actions)}}, ensure_ascii=False).encode()


def test_a_raw_member_is_given_out_as_is_and_told_where_it_began():
    told = []
    value = Sections([("a", lambda: 1), ("b", lambda: Raw([b"[1, ", b"2]"], lambda s, n: told.append((s, n))))])
    out = b"".join(PieceJson(value).pieces())
    assert out == b'{"a": 1, "b": [1, 2]}'
    start, length = told[0]
    assert out[start:start + length] == b"[1, 2]"


def test_made_rows_are_the_old_bytes_and_unchanged_rows_are_copied(tmp_path):
    book = Book()
    first = write(tmp_path, book, stamp=1.0)
    assert first.how == {"concepts": "made", "actions": "made"}
    assert (tmp_path / "hierarchy.json").read_bytes() == expected(book, stamp=1.0)
    reads = book.reads
    second = write(tmp_path, book, stamp=2.0)
    assert second.how == {"concepts": "kept", "actions": "kept"}
    # Only the key read the table; no row was made.
    assert book.reads - reads == 1
    assert (tmp_path / "hierarchy.json").read_bytes() == expected(book, stamp=2.0)
    record = json.loads((tmp_path / "hierarchy_relations.key.json").read_text())
    assert record["concepts"]["skipped"] == 1


def test_anything_the_rows_are_made_from_moving_makes_them_again(tmp_path):
    for change in ("value", "stands", "shared", "names", "dtype"):
        home = tmp_path / change
        home.mkdir()
        book = Book()
        write(home, book)
        if change == "names":
            book.train.names = list(reversed(book.train.names))
        elif change == "dtype":
            book.t["shared"] = book.t["shared"].double()
        elif change == "stands":
            book.t["stands"] = ~book.t["stands"]
        else:
            book.t[change] = book.t[change] * 0.5
        again = write(home, book, stamp=3.0)
        assert again.how["concepts"] == "made", change
        assert (home / "hierarchy.json").read_bytes() == expected(book, stamp=3.0), change


def test_a_file_not_the_one_written_is_never_copied_from(tmp_path):
    book = Book()
    write(tmp_path, book)
    path = tmp_path / "hierarchy.json"
    text = path.read_bytes()
    # Another writer's file of the same size, its rows changed: the size and time no longer match the record.
    path.write_bytes(text.replace(b'"n1"', b'"m1"'))
    again = write(tmp_path, book, stamp=5.0)
    assert again.how["concepts"] == "made"
    assert path.read_bytes() == expected(book, stamp=5.0)


def test_a_stretch_that_no_longer_reads_the_same_is_made_again(tmp_path):
    import os
    book = Book()
    write(tmp_path, book)
    path = tmp_path / "hierarchy.json"
    before = path.stat()
    path.write_bytes(path.read_bytes().replace(b'"n1"', b'"m1"'))
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    again = write(tmp_path, book, stamp=6.0)
    assert again.how["concepts"] == "made"
    assert path.read_bytes() == expected(book, stamp=6.0)


def test_a_save_after_the_earned_gap_makes_the_rows_and_a_difference_is_kept_as_a_miss(tmp_path):
    book = Book()
    write(tmp_path, book)
    hows = [write(tmp_path, book, stamp=float(i)).how["concepts"] for i in range(2, 12)]
    # BUILD_LOG 2215: gap 1, then 2, then 4 after each clean check.
    assert hows == ["kept", "checked", "kept", "kept", "checked", "kept", "kept", "kept", "kept", "checked"]
    assert not (tmp_path / "hierarchy_relations.key_misses.jsonl").exists()
    # A record whose sha disagrees with the rows under the same key: the next full make says it and keeps it.
    record = json.loads((tmp_path / "hierarchy_relations.key.json").read_text())
    record["concepts"]["skipped"] = 99
    record["concepts"]["sha256"] = "0" * 64
    (tmp_path / "hierarchy_relations.key.json").write_text(json.dumps(record))
    write(tmp_path, book, stamp=99.0)
    lines = (tmp_path / "hierarchy_relations.key_misses.jsonl").read_text().splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["side"] == "concepts"


def test_an_empty_book_and_the_unkept_summary_are_as_before(tmp_path):
    empty = Book(0)
    write(tmp_path, empty)
    assert (tmp_path / "hierarchy.json").read_bytes() == expected(empty)
    write(tmp_path, empty, stamp=2.0)
    assert (tmp_path / "hierarchy.json").read_bytes() == expected(empty, stamp=2.0)
    hierarchy = SimpleNamespace(tree=None, rebuild=SimpleNamespace(builds=0, moved=0))
    book = Book()
    book.sets, book.gaps = 4, {"mean": 0.0}
    plain = summary_mod.side(book, hierarchy, None, streamed=True, work=False)
    assert list(plain["relations"]) == summary_mod.standing(book)


def test_the_save_hands_the_kept_record_to_summary_and_settles_it_after_the_write():
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    at = source.index("kept_relations = RelationsFile(self.home)")  # BUILD_LOG 2862: the arrays beside it
    assert at < source.index("kept=kept_relations)", at) < source.index('self._json_if_changed("hierarchy.json"', at) \
        < source.index("kept_relations.settle()", at)
