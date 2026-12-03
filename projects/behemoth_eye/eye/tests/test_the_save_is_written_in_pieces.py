# WARP3/projects/behemoth_eye/eye/tests/test_the_save_is_written_in_pieces.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_save_is_written_in_pieces.py
#  Used by   : pytest.
#  Uses      : eye/piece_json.py (PieceJson, Sections), eye/save_pace.py
#              (ChangedFiles), eye/concept_web_parts.py (WebParts),
#              eye/relations/web_edges.py (each_edge_of, edges_of); numpy.
#  Description:
#    The Eye's save writes each JSON file a piece at a time and the bytes
#    are the ones json.dumps gives; a file that did not change is not
#    written; the concept web a section at a time is the same web.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... We need to work in that direction even if we need
#    to breake things into smaller parts" (BUILD_LOG 1574.)
# ============================================================================
from __future__ import annotations

import json
import os
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.concept_web_parts import WebParts, expand
from projects.behemoth_eye.eye.piece_json import PieceJson, Sections
from projects.behemoth_eye.eye.relations.web_edges import each_edge_of, edges_of
from projects.behemoth_eye.eye.save_pace import ChangedFiles

VALUES = [{}, [], {"a": []}, {"a": {}}, "s", 3, None, [{"a": 1}, {"b": 2}],
          {"a": [1, 2, {"b": [3, "\u00e9 caf\u00e9", None, True, 1.5]}], "b": {"c": {"d": [1, (2, 3)]}, 1: 2, True: 3,
                                                                              None: 4, 1.5: 5}, "z": "s"},
          [1, [2, [3]], {"x": {"y": {"z": 1}}}]]


def _atomic(path, write) -> None:
    """Intention: the save's own way - written under another name, then moved into place."""
    temporary = path.with_name(path.name + ".tmp")
    write(temporary)
    os.replace(temporary, path)


def _joined(value) -> bytes:
    """Intention: the pieces put together."""
    return b"".join(PieceJson(value).pieces())


def test_the_pieces_are_the_bytes_json_gives():
    """Intention: piece by piece, the file is byte for byte what it was when written whole."""
    for value in VALUES:
        assert _joined(value) == json.dumps(value, ensure_ascii=False).encode("utf-8"), value


def test_a_big_file_comes_out_as_many_pieces_not_one():
    """Intention: each member of each section is a piece of its own, so the whole text is never held."""
    value = {"nodes": [{"id": n} for n in range(50)], "edges": [{"source": n, "target": n + 1} for n in range(50)]}
    pieces = list(PieceJson(value).pieces())
    assert len(pieces) > 100 and max(len(p) for p in pieces) < len(b"".join(pieces)) // 10


def test_sections_are_made_one_at_a_time_in_order():
    """Intention: a section is made only when its turn comes, after the one before it was written."""
    made = []

    def section(name, value):
        """Intention: a maker that notes when it was asked."""
        def make():
            made.append(name)
            return value
        return name, make

    sections = Sections([section("nodes", [{"id": 1}, {"id": 2}]), section("edges", iter([{"a": 1}])),
                         section("none", iter([])), section("stats", {"n": 2})])
    seen = []
    for piece in PieceJson(sections).pieces():
        seen.append((len(made), piece))
    assert made == ["nodes", "edges", "none", "stats"]
    assert seen[0] == (0, b"{")  # Intention: nothing made before the file is begun.
    assert b"".join(p for _n, p in seen) == json.dumps(
        {"nodes": [{"id": 1}, {"id": 2}], "edges": [{"a": 1}], "none": [], "stats": {"n": 2}}).encode("utf-8")


def test_a_file_is_written_in_pieces_and_only_when_it_changed(tmp_path):
    """Intention: the same file on disk as before; a second save of the same value writes nothing."""
    changed, path = ChangedFiles(), tmp_path / "maps.json"
    value = {"a": {"b": [1, 2, 3]}, "c": ["x", "y"]}
    assert changed.write_pieces(path, PieceJson(value), _atomic) is True
    assert json.loads(path.read_text(encoding="utf-8")) == value
    assert path.read_bytes() == json.dumps(value, ensure_ascii=False).encode("utf-8")
    stamp = path.stat().st_mtime_ns
    assert changed.write_pieces(path, PieceJson(value), _atomic) is False
    assert ChangedFiles().write_pieces(path, PieceJson(value), _atomic) is False  # a new process: compared on disk
    assert path.stat().st_mtime_ns == stamp
    value["c"].append("z")
    assert changed.write_pieces(path, PieceJson(value), _atomic) is True
    assert json.loads(path.read_text(encoding="utf-8")) == value


def test_a_file_made_as_it_goes_is_written_once_and_leaves_nothing_beside_it(tmp_path):
    """Intention: sections made one at a time are written in the one pass; unchanged, the file stays as it was."""
    def sections():
        """Intention: a new file's sections each time, as each save makes them."""
        return Sections([("nodes", lambda: [{"id": 1}]), ("edges", lambda: iter([{"a": 1}, {"b": 2}]))])

    changed, path = ChangedFiles(), tmp_path / "concept_web.json"
    assert changed.write_pieces(path, PieceJson(sections()), _atomic) is True
    assert json.loads(path.read_text(encoding="utf-8")) == {"nodes": [{"id": 1}], "edges": [{"a": 1}, {"b": 2}]}
    stamp = path.stat().st_mtime_ns
    assert changed.write_pieces(path, PieceJson(sections()), _atomic) is False
    assert ChangedFiles().write_pieces(path, PieceJson(sections()), _atomic) is False
    assert path.stat().st_mtime_ns == stamp
    assert sorted(p.name for p in tmp_path.iterdir()) == ["concept_web.json"]


class _Book:
    """Intention: a small relation book - three names, two drawn twos."""

    def __init__(self) -> None:
        """Intention: names, a load order and readings that draw a-b (by value) and b-c (it stands)."""
        self.train = SimpleNamespace(names=["a", "b", "c"])
        self.order = SimpleNamespace(of=lambda: np.arange(9.0).reshape(3, 3) / 10, index={"a": 0, "b": 1})
        self.sets, self.gaps = 4, {"mean": 0.25}

    def table(self) -> dict:
        """Intention: each reading as a three by three table."""
        zero = np.zeros((3, 3))
        value = zero.copy()
        value[0, 1] = 0.5
        stands = np.zeros((3, 3), dtype=bool)
        stands[1, 2] = True
        return {"value": value, "synonym": zero, "opposite": zero, "broader": zero, "shared": zero, "stands": stands}


def _eye():
    """Intention: an Eye's web-facing parts, small: two concepts, one task, one book, no trees."""
    pairs = {"a": SimpleNamespace(kind="concept", definition="an a", defined_by="a person"),
             "b": SimpleNamespace(kind="synthetic", defined_by="held", holds={"t": 1})}
    no_tree = SimpleNamespace(tree=None)
    return SimpleNamespace(concepts=SimpleNamespace(pairs=pairs), actions=SimpleNamespace(pairs={}),
                           concept_hierarchy=no_tree, action_hierarchy=no_tree,
                           tasks=SimpleNamespace(tasks={"make": SimpleNamespace(used=["a"], proven=True)}),
                           concept_relations=_Book(), action_relations=SimpleNamespace(train=SimpleNamespace(names=[])))


def test_edges_one_at_a_time_are_the_same_edges():
    """Intention: given one by one or all at once, the same edges in the same order."""
    book = _Book()
    assert list(each_edge_of(book, "concepts", 0.1)) == edges_of(book, "concepts", 0.1)
    assert [(e["source"], e["target"]) for e in edges_of(book, "concepts", 0.1)] == [("a", "b"), ("b", "c")]


def test_the_web_a_section_at_a_time_is_the_whole_web():
    """Intention: written in sections, concept_web.json holds exactly what the whole web holds, counts and all."""
    whole = WebParts(_eye(), "concepts", 0.1).whole()
    assert whole["stats"]["nodes"] == 3 and whole["stats"]["edges"] == 3 and whole["stats"]["standing_edges"] == 2
    assert b"".join(PieceJson(WebParts(_eye(), "concepts", 0.1).keyed_sections()).pieces()) == json.dumps(
        whole, ensure_ascii=False).encode("utf-8")
    # Intention (BUILD_LOG 2131r): the save's sections are compact, and read back they are the whole web.
    assert expand(json.loads(b"".join(PieceJson(WebParts(_eye(), "concepts", 0.1).sections()).pieces()))) == whole
