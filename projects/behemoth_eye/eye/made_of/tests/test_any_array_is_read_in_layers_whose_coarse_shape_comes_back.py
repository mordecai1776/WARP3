# WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_array_is_read_in_layers_whose_coarse_shape_comes_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_any_array_is_read_in_layers_whose_coarse_shape_comes_back.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : eye/made_of/layers.py (layered, Layered, Said); numpy.
#  Description:
#    Any array comes back from its layers exactly, whatever its kind of number and shape; the layers are runs of
#    the value's bits, each bit in one layer and no more; a coarse shape that repeats under fine noise is cut
#    apart from the noise, and the coarse layer's repeats lift into tags; noise alone is not cut; an array of one
#    value has no layers and still comes back.
#  User intention (Andrew, 2026-12-03 17:29): "for text it is easy it does have that structure. We need to make
#    structures like that for the other modalities."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import layers  # noqa: E402

KINDS = (np.int8, np.uint8, np.int16, np.int32, np.int64, np.uint64, np.float32, np.float64, np.bool_)
SHAPES = ((300,), (2, 150), (3, 10, 10), (3, 5, 5, 4))


def _shape_under_noise(kind=np.int16, seed: int = 0) -> np.ndarray:
    """Intention: a coarse shape that comes back again and again (a slow wave in big steps) under fine noise."""
    rng = np.random.default_rng(seed)
    steps = np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 400) * 256
    return (steps + rng.integers(0, 256, steps.size)).astype(kind)


def test_every_kind_of_number_and_shape_comes_back_from_its_layers_exactly():
    """Intention: nothing is lost - the layers add back to the array as given, kind and shape too."""
    for kind in KINDS:
        for shape in SHAPES:
            rng = np.random.default_rng(len(shape))
            data = (rng.normal(0.0, 50.0, shape)).astype(kind)
            back = layers.layered(data).back()
            assert back.dtype == data.dtype and back.shape == data.shape, (kind, shape)
            assert back.tobytes() == data.tobytes(), (kind, shape)


def test_every_bit_of_the_value_is_in_one_layer_and_no_more():
    """Intention: the layers are runs of bits laid end to end, coarsest first, with no gap and no overlap."""
    made = layers.layered(_shape_under_noise())
    at = made.whole.bits
    for layer in made.layers:
        assert layer.shift + layer.width == at, "a layer starts where the one above it ends"
        at = layer.shift
    assert at == 0


def test_a_coarse_shape_under_fine_noise_is_cut_from_the_noise_and_lifts_into_tags():
    """Intention: the cut is found from the data - between the shape that comes back and the noise under it -
    and the coarse layer is what has text's kind of structure."""
    made = layers.layered(_shape_under_noise())
    assert len(made.layers) > 1, "a shape under noise is more than one layer"
    told = made.told()
    coarse = told[0]
    assert coarse["shift"] == 8, f"the cut falls between the steps and the noise: {told}"   # fault: ok the test's own data is steps of 256
    assert coarse["tags"] > 0 and coarse["left_share"] < 0.05, f"the coarse shape lifts into tags: {coarse}"   # fault: ok a wave of 6 steps 400 times lifts to a few tags
    assert told[-1]["left_share"] > coarse["left_share"], "the fine rest does not lift as the shape does"
    assert made.back().tobytes() == _shape_under_noise().tobytes()


def test_noise_alone_is_not_cut():
    """Intention: no cut pays on noise, so it is one layer - nothing is cut for the sake of cutting."""
    noise = np.random.default_rng(1).integers(0, 256, 4000).astype(np.uint8)
    assert len(layers.layered(noise).layers) == 1


def test_one_value_over_and_over_has_no_layers_and_comes_back():
    """Intention: an array of one value has no bits to say; it is its floor alone, and comes back."""
    data = np.full((4, 5), 7, dtype=np.int16)
    made = layers.layered(data)
    assert made.layers == [] and made.back().tobytes() == data.tobytes()
    empty = np.zeros((0,), dtype=np.float32)
    assert layers.layered(empty).back().shape == (0,)
