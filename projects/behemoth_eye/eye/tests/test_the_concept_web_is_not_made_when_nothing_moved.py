# WARP3/projects/behemoth_eye/eye/tests/test_the_concept_web_is_not_made_when_nothing_moved.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_concept_web_is_not_made_when_nothing_moved.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/concept_web_key.py (WebKey, KeptWeb), eye/concept_web_parts.py
#              (WebParts), eye/piece_json.py (PieceJson); numpy.
#  Description:
#    BUILD_LOG 2212. The concept web's key moves whenever anything the
#    written file is made from moves - each node field, a group, a task, a
#    reading, the load order, the counts, the least weight (Codex 578: a
#    node, group or task change with every edge the same must still be
#    caught). Whenever the key is the same, the written bytes are the same.
#    The kept key leaves the web alone only while the file is the one
#    written with it; the save (warp_eye.py) uses it.
#    BUILD_LOG 2213 (Grok 735): any two inputs moved together move the key
#    too, apart from each alone; a save after its earned gap on the same key
#    makes the web in full, and a full make that comes out different under
#    the same key is said and kept as a miss.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time."
# ============================================================================
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.concept_web_key import KeptWeb, WebKey
from projects.behemoth_eye.eye.concept_web_parts import WebParts
from projects.behemoth_eye.eye.piece_json import PieceJson


class _Book:
    """Intention: a small relation book whose readings a test may move."""

    def __init__(self) -> None:
        """Intention: three names, a load order, readings drawing a-b and b-c."""
        self.train = SimpleNamespace(names=["a", "b", "c"])
        self.order_table = np.arange(9.0).reshape(3, 3) / 10
        self.order = SimpleNamespace(of=lambda: self.order_table, index={"a": 0, "b": 1})
        self.sets, self.gaps = 4, {"mean": 0.25}
        self.readings = {k: np.zeros((3, 3)) for k in ("value", "synonym", "opposite", "broader", "shared")}
        self.readings["value"][0, 1] = 0.5
        self.readings["stands"] = np.zeros((3, 3), dtype=bool)
        self.readings["stands"][1, 2] = True

    def table(self) -> dict:
        """Intention: the readings as held."""
        return self.readings


class _Node:
    """Intention: a tree group, as hierarchy.tree.walk gives one."""

    def __init__(self, uid: str, members: list) -> None:
        """Intention: a group with all the fields the web writes."""
        self.uid, self.members, self.depth, self.pair = uid, members, 1, "a|b"
        self.cut, self.between, self.gain, self.combined = "", 0.5, 0.1, 0.2


class _Tree:
    """Intention: a one-group tree."""

    def __init__(self) -> None:
        """Intention: one group holding a and b."""
        self.node = _Node("g1", ["a", "b"])

    def walk(self):
        """Intention: the groups, in order."""
        return [self.node]


def _eye():
    """Intention: an Eye's web-facing parts, small, with a tree and a task."""
    pairs = {"a": SimpleNamespace(kind="concept", definition="an a", defined_by="a person"),
             "b": SimpleNamespace(kind="synthetic", defined_by="held", holds={"t": 1}),
             "c": SimpleNamespace(kind="hidden", pattern=[1, 2], signature="s")}
    tree = _Tree()
    hierarchy = SimpleNamespace(tree=tree, group_of=lambda names: tree.node if names[0] in tree.node.members else None)
    return SimpleNamespace(concepts=SimpleNamespace(pairs=pairs), actions=SimpleNamespace(pairs={}),
                           concept_hierarchy=hierarchy, action_hierarchy=SimpleNamespace(tree=None),
                           tasks=SimpleNamespace(tasks={"make": SimpleNamespace(used=["a"], proven=True)}),
                           concept_relations=_Book(), action_relations=SimpleNamespace(train=SimpleNamespace(names=[])))


def _key(eye, min_weight: float = 0.0) -> str:
    """Intention: the key of this Eye's web."""
    return WebKey(WebParts(eye, min_weight=min_weight)).digest()


def _bytes(eye, min_weight: float = 0.0) -> bytes:
    """Intention: the very bytes the save writes."""
    return b"".join(PieceJson(WebParts(eye, min_weight=min_weight).sections()).pieces())


def _moves():
    """Intention: each input moved alone - nodes, groups, tasks, readings, order, counts."""
    def node_definition(e): e.concepts.pairs["a"].definition = "another a"
    def node_kind(e): e.concepts.pairs["a"].kind = "defined"
    def node_holds(e): e.concepts.pairs["b"].holds = {"t": 1, "u": 2}
    def node_pattern(e): e.concepts.pairs["c"].pattern = [1, 3]
    def new_node(e): e.concepts.pairs["d"] = SimpleNamespace(kind="concept", definition="d", defined_by="x")
    def group_gain(e): e.concept_hierarchy.tree.node.gain = 0.3
    def group_members(e): e.concept_hierarchy.tree.node.members = ["a", "b", "c"]
    def task_proven(e): e.tasks.tasks["make"].proven = False
    def task_uses(e): e.tasks.tasks["make"].used = ["a", "b"]
    def reading_value(e): e.concept_relations.readings["value"][0, 2] = 0.7
    def reading_synonym(e): e.concept_relations.readings["synonym"][0, 1] = 0.2
    def reading_stands(e): e.concept_relations.readings["stands"][0, 2] = True
    def order(e): e.concept_relations.order_table = e.concept_relations.order_table + 1.0
    def order_index(e): e.concept_relations.order.index["c"] = 2
    def sets(e): e.concept_relations.sets = 5
    def mean_gap(e): e.concept_relations.gaps = {"mean": 0.5}
    def names(e): e.concept_relations.train.names = ["a", "b", "z"]
    return [node_definition, node_kind, node_holds, node_pattern, new_node, group_gain, group_members, task_proven,
            task_uses, reading_value, reading_synonym, reading_stands, order, order_index, sets, mean_gap, names]


def test_the_same_inputs_give_the_same_key_and_the_same_bytes():
    """Intention: nothing moved - same key, and the file would come out byte for byte the same."""
    one, two = _eye(), _eye()
    assert _key(one) == _key(two)
    assert _bytes(one) == _bytes(two)


def test_every_input_moved_alone_moves_the_key():
    """Intention (Codex 578): a node, group, task, reading, order or count moved alone - edges the same or not -
    moves the key, so the web is made again; and each of these does change the written bytes."""
    base_key, base_bytes = _key(_eye()), _bytes(_eye())
    for move in _moves():
        eye = _eye()
        move(eye)
        assert _key(eye) != base_key, move.__name__
        assert _bytes(eye) != base_bytes, move.__name__


def test_the_least_weight_is_in_the_key():
    """Intention: a web drawn at another least weight is another web."""
    assert _key(_eye(), 0.0) != _key(_eye(), 0.6)


def test_the_kept_key_holds_only_while_the_file_is_the_one_written(tmp_path: Path):
    """Intention: same key and same file - left alone; no key kept, another key, the file changed or gone -
    made again."""
    web = tmp_path / "concept_web.json"
    kept = KeptWeb(web)
    assert not kept.still("k")
    web.write_bytes(b"{}")
    assert not kept.still("k")
    kept.mark("k")
    assert kept.still("k")
    assert not kept.still("other")
    web.write_bytes(b"{} ")
    assert not kept.still("k")
    kept.mark("k")
    os.utime(web, ns=(1, 1))
    assert not kept.still("k")
    kept.mark("k")
    web.unlink()
    assert not kept.still("k")


def test_any_two_inputs_moved_together_move_the_key():
    """Intention (Grok 735): every two inputs moved together - the key moves from the base, and wherever the bytes
    differ from either input moved alone, the key differs from that one too (same key always means same bytes).
    The key may move where the bytes do not (order_index with names: the moved index names a gone name); that
    only costs a make."""
    moves = _moves()
    base_key, base_bytes = _key(_eye()), _bytes(_eye())
    alone = {}
    for move in moves:
        eye = _eye()
        move(eye)
        alone[move.__name__] = (_key(eye), _bytes(eye))
    for i, one in enumerate(moves):
        for two in moves[i + 1:]:
            eye = _eye()
            one(eye)
            two(eye)
            both_key, both_bytes = _key(eye), _bytes(eye)
            assert both_key != base_key and both_bytes != base_bytes, (one.__name__, two.__name__)
            for single in (one, two):
                single_key, single_bytes = alone[single.__name__]
                if both_bytes != single_bytes:
                    assert both_key != single_key, (one.__name__, two.__name__, single.__name__)


def test_a_save_on_the_same_key_is_made_in_full_after_its_earned_gap(tmp_path: Path):
    """Intention (Grok 735; BUILD_LOG 2215): after its earned gap of saves left alone the next is a full make - 1
    save with no clean check behind it, doubled by each clean check; mark sets the count back to nought."""
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    kept.mark("k")
    for earned in (1, 2, 4):
        for _ in range(earned):
            assert kept.still("k") and not kept.check_due()
            kept.left_alone()
        assert kept.still("k") and kept.check_due()
        kept.mark("k", checked=True, moved=False)
        assert not kept.check_due()
    assert not (tmp_path / "concept_web.json.key_misses.jsonl").exists()


def test_a_full_make_that_differs_under_the_same_key_is_kept_as_a_miss(tmp_path: Path):
    """Intention: the cross-check's finding is said and kept, one line each, never hidden."""
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    kept.mark("k", checked=True, moved=True)
    misses = (tmp_path / "concept_web.json.key_misses.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(misses) == 1 and '"key": "k"' in misses[0]
    kept.mark("k", checked=False, moved=True)
    assert len((tmp_path / "concept_web.json.key_misses.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_the_save_makes_the_web_only_when_its_key_moved_or_a_check_is_due():
    """Intention: the save's own code asks the kept key and the cross-check before it makes the web, and tells
    mark whether this was the check and whether the bytes moved."""
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    at = source.index('kept = KeptWeb(self.home / "concept_web.json")')
    # Intention (BUILD_LOG 2446, Codex 709): the window is the save's web block, up to its receipt line - not a
    # fixed 1200 characters, which a timing line added in 2444 pushed kept.mark past.
    below = source[at:source.index("kept.receipt(", at) + len("kept.receipt(key, action, reason, moved)")]
    # BUILD_LOG 2215: decide() asks the kept key and the earned cross-check; the receipt names what was done.
    assert "action, reason = kept.decide(key)" in below
    assert 'if action == "kept":' in below
    assert "kept.left_alone()" in below
    assert below.index('if action == "kept":') < below.index('self._json_if_changed("concept_web.json"')
    assert 'kept.mark(key, checked=action == "checked", moved=moved)' in below
    assert "kept.receipt(key, action, reason, moved)" in below
