# WARP3/projects/behemoth_eye/eye/tests/test_a_picture_is_asked_for_by_a_tag_not_a_line_of_text.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_picture_is_asked_for_by_a_tag_not_a_line_of_text.py
#  Used by   : pytest.
#  Uses      : eye/warp_pictures.py (EyePictures._prompt_piece), eye/eye.py
#              (Eye), eye/heads/web.py (WEB); warp2/tags/dehydrated/
#              text_tree.py (the tag system's trees - the test is passed over
#              without it).
#  Description:
#    The words a picture is asked by reach the Eye as a tag: the subject's
#    tag holding its parts as tags, and what is said of it as a tag tree -
#    no token of kind "word" in what the Eye is given. A subject with no
#    parts and no description is the one tag. The origin still says it is a
#    prompt.
#  User intention (Andrew, 2026-11-13): "everything should run from dehydrated
#    forms"; 10:06: "do all of it". BUILD_LOG 1601c.
# ============================================================================
"""Intention: a prompt is handed to the Eye as a tag holding tags and tag trees, never as a line of text."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

pytest.importorskip("warp2.tags.dehydrated.text_tree")

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads.web import WEB  # noqa: E402
from behemoth_eye.eye.warp_pictures import EyePictures  # noqa: E402


def test_the_prompt_is_the_tag_with_its_parts_and_what_is_said_of_it_as_a_tree():
    """Intention: every token the Eye is given is a tag - the subject, its parts, and the pieces of the description."""
    pictures = SimpleNamespace(eye=Eye(slots=2, device="cpu"))
    tag = {"name": "cat", "parts": ["whiskers", "fur", "cat"], "concept_tags": ["animal"],
           "description": "a small animal that purrs"}
    taken = EyePictures._prompt_piece(pictures, tag, "cat")
    assert taken.metadata.modality == WEB and taken.metadata.origin.how == "prompt"
    nodes = taken.metadata.extra["nodes"]
    assert nodes and all(node["kind"] == "tag" for node in nodes), "no token of kind 'word'"
    names = [node["name"] for node in nodes]
    assert names[0] == "cat" and names.count("cat") == 1, "the subject once, first; not again as its own part"
    assert {"whiskers", "fur", "animal", "small", "purrs"} <= set(names)
    assert all("says" not in node["rest"] for node in nodes)
    assert "text" not in taken.metadata.extra, "it was not read as a line of text"


def test_a_subject_with_nothing_else_is_the_one_tag():
    """Intention: a bare subject is one tag, whether it comes as a name or as a tag with only its name."""
    pictures = SimpleNamespace(eye=Eye(slots=2, device="cpu"))
    for tag in ("tree", {"name": "tree"}, None):
        taken = EyePictures._prompt_piece(pictures, tag, "tree")
        nodes = taken.metadata.extra["nodes"]
        assert [(node["name"], node["kind"]) for node in nodes] == [("tree", "tag")]
