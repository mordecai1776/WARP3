# WARP3/projects/behemoth_eye/eye/made_of/tests/test_an_arrays_layers_are_formed_tags_that_hold_two_parts_and_read_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_an_arrays_layers_are_formed_tags_that_hold_two_parts_and_read_back.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : eye/made_of/layer_tags.py; eye/heads/tag_tokens.py (the web head's own reading of a formed tag - no
#              torch); numpy.
#  Description:
#    Any array made into layer tags comes back from the tags alone exactly. No tag is long: a value holds
#    nothing, a pair holds two parts by name, and only the whole holds its layers. Every part is in the order
#    before what holds it. The same piece is the same tag across two different arrays (the same shape under
#    different noise shares its coarse tags, and not its fine ones). Every tag is read by the web head's reader.
#  User intention (Andrew, 2026-12-03 17:29): "We need to make structures like that for the other modalities."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import layer_tags  # noqa: E402

KINDS = (np.int8, np.uint8, np.int16, np.int64, np.uint64, np.float32, np.float64)
SHAPES = ((200,), (2, 90), (3, 8, 8))


def _shape_under_noise(seed: int) -> np.ndarray:
    """Intention: the same slow wave in big steps every time, under fine noise that differs by seed."""
    rng = np.random.default_rng(seed)
    steps = np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 300) * 256
    noise = rng.integers(0, 256, steps.size)
    noise[0] = 0   # Intention: both arrays start from the same floor, so their layers sit at the same places.
    return (steps + noise).astype(np.int16)


def test_every_kind_of_number_and_shape_comes_back_from_its_tags_exactly():
    """Intention: nothing is lost in the tag form."""
    for kind in KINDS:
        for shape in SHAPES:
            data = np.random.default_rng(len(shape)).normal(0.0, 40.0, shape).astype(kind)
            back = layer_tags.back(layer_tags.tag_tree(data))
            assert back.dtype == data.dtype and back.shape == data.shape and back.tobytes() == data.tobytes(), (kind, shape)


def test_no_tag_is_long_and_every_part_comes_before_what_holds_it():
    """Intention: a value holds nothing, a pair holds two, only the whole holds its layers; and the order to teach
    in never names a part that was not taught."""
    tree = layer_tags.tag_tree(_shape_under_noise(0))
    seen = set()
    for tag in layer_tags.lessons(tree):
        wanted = {"value": 0, "pair": 2}.get(tag["made_of"])
        if wanted is not None:
            assert len(tag["holds"]) == wanted, tag
        for held in tag["holds"]:
            assert held["name"] in seen, "a part is taught before what holds it"
        seen.add(tag["name"])
    assert tree["order"][-1] == tree["top"] and tree["tags"][tree["top"]]["made_of"] == "layers"


def test_the_same_piece_is_the_same_tag_in_two_different_arrays():
    """Intention: as a word is one tag in every text - the shape two arrays share is the same tags in both, and
    the noise they do not share is not."""
    first = layer_tags.tag_tree(_shape_under_noise(1))
    second = layer_tags.tag_tree(_shape_under_noise(2))
    assert first["top"] != second["top"]
    tops = [tree["tags"][tree["top"]]["holds"] for tree in (first, second)]
    assert tops[0][0]["name"] == tops[1][0]["name"], "the coarse layer - the shared shape - is one tag in both"
    assert tops[0][-1]["name"] != tops[1][-1]["name"], "the fine layer - each one's own noise - is not"
    shared = [name for name in first["tags"] if name in second["tags"] and first["tags"][name]["made_of"] == "pair"]
    assert shared, "pieces that come back in both are kept once for both"


def test_a_piece_that_comes_back_is_kept_once():
    """Intention: the tags are far fewer than the values when the array repeats."""
    wave = np.tile(np.array([0, 5, 9, 5], dtype=np.int16), 500)
    said = layer_tags.told(layer_tags.tag_tree(wave))
    assert said["values"] == 2000 and said["tags"] < 60, said   # fault: ok 4 values 500 times is a few values and a short ladder of pairs


def test_every_tag_is_read_by_the_web_heads_own_reader():
    """Intention: the form goes through the warp's door as tags - the reader takes each as a token with its parts."""
    from projects.behemoth_eye.eye.heads.tag_tokens import token_of
    tree = layer_tags.tag_tree(_shape_under_noise(3))
    for tag in layer_tags.lessons(tree):
        token = token_of(tag)
        assert token.name == tag["name"] and len(token.holds) == len(tag["holds"])
        assert token.formed()["made_of"] == tag["made_of"], "what else the tag carries is kept"
