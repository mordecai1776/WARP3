# WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_input_is_a_tag_tree_the_network_can_read_and_reads_back_exactly.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_input_is_a_tag_tree_the_network_can_read_and_reads_back_exactly.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/made_of/{tags,cut}.py, eye/heads/shapes.py; eye/heads/tag_tokens.py (the web head's own reading
#              of a formed tag - no torch); numpy.
#  Description:
#    For every one of the seven shapes and several kinds of number, the input made into tags comes back from the
#    tags alone exactly. The smallest pieces hold their values, a token each; a larger piece holds its halves by
#    name and none of their values. The same piece is the same tag: a sound of one repeated stretch keeps that
#    stretch once, and the same piece in two different inputs has one name. The order to teach in is smallest
#    first with the whole last, and no tag names a half that was not already taught. And every tag is a formed
#    tag the web head's own reader takes as a token with what it holds.
#  User intention (Andrew, 2026-12-03 17:13): "ARE ALL OF THE MODALITIES BEING DEHYDRATED IN A CORRECT WHY WHERE
#    THEY CAN BE UNDERSTOOD BY THE NETWORK".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from projects.behemoth_eye.eye.made_of import tags  # noqa: E402


def _data(shape: Shape, kind, seed: int = 0, glimpses: int = 3) -> np.ndarray:
    """Intention: data of a shape and a kind of number, each axis a few glimpses long and one point more."""
    size = (2,) + tuple(glimpse * glimpses + 1 for glimpse in shape.retina)
    made = np.random.default_rng(seed).normal(0.0, 1000.0, size)
    return made.astype(kind)


def test_every_shape_and_kind_of_number_comes_back_from_its_tags_exactly():
    for shape in Shape.all():
        for kind in (np.uint8, np.int16, np.float32, np.float64):
            data = _data(shape, kind)
            again = tags.back(tags.tag_tree(data, shape))
            assert again.dtype == data.dtype and again.shape == data.shape, (shape.name(), kind)
            assert again.tobytes() == data.tobytes(), (shape.name(), kind)


def test_the_smallest_hold_their_values_and_the_larger_hold_their_halves_by_name():
    sound = Shape(0, True)
    glimpse = sound.retina[0]
    data = np.arange(glimpse * 4, dtype=np.int16).reshape(1, -1)
    tree = tags.tag_tree(data, sound)
    leaves = [tag for tag in tree["tags"].values() if tag["made_of"] == "values"]
    wholes = [tag for tag in tree["tags"].values() if tag["made_of"] == "halves"]
    assert len(leaves) == 4 and len(wholes) == 3
    first = next(tag for tag in leaves if tag["holds"][0]["weight"] == 0.0)
    assert [held["name"] for held in first["holds"]][:3] == ["0.0", "0.1", "0.2"]
    assert [held["weight"] for held in first["holds"]] == [float(n) for n in range(glimpse)]
    top = tree["tags"][tree["top"]]
    assert [held["where"] for held in top["holds"]] == [[[0, glimpse * 2]], [[glimpse * 2, glimpse * 4]]]
    assert all(held["holds"] == [] and held["name"] in tree["tags"] for held in top["holds"])


def test_the_same_piece_is_the_same_tag_kept_once_in_one_input_and_across_inputs():
    sound = Shape(0, True)
    glimpse = sound.retina[0]
    stretch = np.arange(glimpse, dtype=np.int16)
    repeated = np.tile(stretch, 8).reshape(1, -1)
    tree = tags.tag_tree(repeated, sound)
    said = tags.kept_once(tree)
    assert said["pieces"] == 15 and said["distinct"] == 4 and said["kept_once_saved"] == 11
    assert tags.back(tree).tobytes() == repeated.tobytes()
    other = np.concatenate([stretch, stretch + 1]).reshape(1, -1)
    shared = set(tree["tags"]) & set(tags.tag_tree(other, sound)["tags"])
    assert len(shared) == 1, "the stretch both inputs hold has one name"


def test_the_order_to_teach_is_smallest_first_and_no_tag_names_a_half_not_yet_taught():
    picture = Shape(2, False)
    data = _data(picture, np.uint8, seed=3, glimpses=4)
    tree = tags.tag_tree(data, picture)
    taught = set()
    for tag in tags.lessons(tree):
        if tag["made_of"] == "halves":
            assert all(held["name"] in taught for held in tag["holds"])
        taught.add(tag["name"])
    assert tags.lessons(tree)[-1]["name"] == tree["top"] and len(taught) == len(tree["tags"])


def test_every_tag_is_a_formed_tag_the_web_heads_own_reader_takes():
    from projects.behemoth_eye.eye.heads.tag_tokens import token_of
    sound = Shape(0, True)
    data = _data(sound, np.int16, seed=5)
    tree = tags.tag_tree(data, sound)
    for tag in tags.lessons(tree):
        token = token_of(tag)
        assert token.name == tag["name"] and len(token.holds) == len(tag["holds"])
        assert token.formed()["made_of"] == tag["made_of"], "what else the tag carries is kept"
