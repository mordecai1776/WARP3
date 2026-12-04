# WARP3/projects/behemoth_eye/eye/tests/test_words_reach_the_eye_as_tag_trees.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_words_reach_the_eye_as_tag_trees.py
#  Used by   : pytest.
#  Uses      : eye/heads/words_as_trees.py, eye/heads/tag_tokens.py,
#              eye/warp_eye.py (WarpEye.piece, WEB), eye (Eye);
#              warp2/tags/dehydrated/text_tree.py.
#  Description:
#    What a formed tag says and why reach the Eye as tag trees: no plain
#    words are left on any tag, each text reads back exactly from its
#    records, what the tag held is still held, and through the warp's door
#    (WarpEye.piece) the Eye's web has no token of kind "word". What carries
#    no words is handed back as the very thing given.
#  User intention (Andrew, 2026-11-13): "do not stop until it all runs through
#    dehydrated tags". BUILD_LOG 1598c.
# ============================================================================
"""Intention: at the warp's door, words become tag trees that read back exactly."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

text_tree = pytest.importorskip("warp2.tags.dehydrated.text_tree")

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads import words_as_trees  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB, WarpEye  # noqa: E402

TURN = [{"name": "assistant", "weight": 1.0, "says": "The tide comes in twice a day, and twice it goes.",
         "why": "said by a model",
         "holds": [{"name": "explains", "weight": 0.7, "holds": []},
                   {"name": "note", "weight": 1.0, "says": "twice a day", "holds": []}]}]


def _plain_words(token) -> list:
    """Intention: every plain `says` or `why` left on this tag or anything it holds."""
    here = [key for key in words_as_trees.WORDS if token.rest.get(key)]
    return here + [found for held in token.holds for found in _plain_words(held)]


def _text(token) -> str:
    """Intention: the text a tree's top token holds, read back from its records."""
    return text_tree.text_of(token.rest["dehydrated_tags"])


def test_what_a_tag_says_and_why_become_trees_that_read_back():
    """Intention: no plain words left; says first, then why, then what it held; each text exactly as it was."""
    (tag,) = words_as_trees.tree_formed(TURN)
    assert _plain_words(tag) == []
    assert tag.name == "assistant" and _text(tag.holds[0]) == TURN[0]["says"]
    why = tag.holds[1]
    assert why.name == "why" and _text(why.holds[0]) == "said by a model"
    assert [held.name for held in tag.holds[2:]] == ["explains", "note"] and tag.holds[2].weight == 0.7
    assert _text(tag.holds[3].holds[0]) == "twice a day"
    one = words_as_trees.tree_formed(TURN[0])
    assert one.name == "assistant" and _plain_words(one) == [], "one tag given is one tag back"


def test_what_carries_no_words_is_handed_back_as_given():
    """Intention: tags without words and named numbers are the very things given."""
    bare = [{"name": "a", "weight": 1.0, "holds": [{"name": "b", "weight": 0.5, "holds": []}]}]
    numbers = {"left": 0.25, "right": 0.75}
    assert words_as_trees.tree_formed(bare) is bare
    assert words_as_trees.tree_formed(numbers) is numbers


def test_through_the_warps_door_the_eye_sees_no_plain_word():
    """Intention: WarpEye.piece gives the Eye a web whose words are tags of the tree, each word still a token."""
    door = SimpleNamespace(eye=Eye(slots=2, device="cpu"))
    taken = WarpEye.piece(door, TURN, WEB)
    nodes = taken.metadata.extra["nodes"]
    assert nodes and all(node["kind"] == "tag" for node in nodes), "no token of kind 'word'"
    names = {node["name"] for node in nodes}
    assert {"assistant", "why", "explains", "tide", "twice", "model"} <= names
    assert all("says" not in node["rest"] and "why" not in node["rest"] for node in nodes)


def test_a_plain_text_is_dehydrated_at_the_door_and_reads_back_exactly():
    """Intention (Andrew, 2026-12-03 17:19: "text of all forms should be dehydrated"): a bare text becomes the tag
    system's records for it, reads back as the text, and through the warp's door the Eye sees no plain word."""
    words = "the tide comes in twice a day, and the tide goes out twice a day"
    records = words_as_trees.tree_formed(words)
    assert records != words and text_tree.text_of(records) == words
    assert words_as_trees.tree_formed("") == ""
    door = SimpleNamespace(eye=Eye(slots=2, device="cpu"))
    taken = WarpEye.piece(door, words, WEB)
    extra = taken.metadata.extra
    assert extra["form"] == "dehydrated tags" and "text" not in extra
    assert extra["nodes"] and all(node["kind"] == "tag" for node in extra["nodes"]), "no token of kind 'word'"
