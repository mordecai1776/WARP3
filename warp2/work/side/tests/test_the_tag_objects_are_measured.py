# WARP3/warp2/work/side/tests/test_the_tag_objects_are_measured.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_tag_objects_are_measured.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_device.py (TagObjectMeasure,
#              object_bytes, cascade_size); stdlib dataclasses, sys, types.
#  Description:
#    A picture child's size line says at most how much memory the cascade's
#    kept tags take as Python objects — the per-list measure counts tensors
#    only and sees millions of tags as nothing. A field every tag shares
#    counts once; a field each tag owns counts per tag. Runs without torch.
#  User intention (Andrew, 2026-10-16: "get everything in working order";
#    open item d, picture-maker memory). BUILD_LOG 485.
# ============================================================================
from __future__ import annotations

import sys
import types
from dataclasses import dataclass

from warp2.work.side import picture_device
from warp2.work.side.picture_device import TagObjectMeasure, object_bytes


@dataclass(slots=True)
class Tag:
    """Intention: a stand-in for the Eye's Tag, with the same kind of fields."""

    name: str
    side: str
    center: tuple
    span: tuple
    strength: float
    by: str
    hidden: bool
    cycle: int
    look: str
    node: bool = False


def _tags(count: int, span: tuple) -> list:
    """Intention: `count` tags, each with its own center and strength, all sharing one span and labels."""
    return [Tag("cat", "data", (float(i), float(i) + 0.5), span, i + 0.25, "pair", False, 1, "look")
            for i in range(count)]


def test_owned_fields_count_per_tag_and_shared_ones_once():
    """Intention: every tag has its own center (share 1.0); the one shared span shows a tiny share."""
    span = (1.0, 2.0)
    tags = _tags(20000, span)
    out = TagObjectMeasure(sample=100).of(tags)
    assert out["n"] == 20000 and out["sample"] == 100
    assert out["object_bytes"] == sys.getsizeof(tags[0])
    assert out["fields"]["center"]["distinct_share"] == 1.0
    assert out["fields"]["center"]["bytes"] == object_bytes(tags[0].center)
    assert out["fields"]["span"]["distinct_share"] == 0.01
    owned = sys.getsizeof(tags[0]) + 8 + object_bytes(tags[0].center) + sys.getsizeof(0.25)
    assert 0.98 < out["at_most_mb"] * 2**20 / (owned * 20000) < 1.05


def test_an_empty_list_and_a_tuple_size():
    """Intention: no tags is zero, and a tuple's size includes its items."""
    assert TagObjectMeasure().of([])["at_most_mb"] == 0.0
    pair = (1.5, 2.5)
    assert object_bytes(pair) == sys.getsizeof(pair) + 2 * sys.getsizeof(1.5)


def test_the_sample_stays_small_on_a_long_list():
    """Intention: a long list is sampled, not walked whole, and the estimate scales to all of it."""
    tags = _tags(50000, (1.0, 1.0))
    out = TagObjectMeasure(sample=50).of(tags)
    assert out["sample"] == 50 and out["n"] == 50000
    small = TagObjectMeasure(sample=50).of(tags[:5000])
    assert 9.0 < out["at_most_mb"] / small["at_most_mb"] < 11.0


def test_a_size_line_inside_a_cascade_carries_the_tag_objects(monkeypatch):
    """Intention: called from inside a running cascade, the size line has cascade_tag_objects and the old counts."""
    tags = types.SimpleNamespace(tags=_tags(10, (1.0, 1.0)), _seen={"data": [1]})
    frame = types.SimpleNamespace(f_globals={"__name__": "x.eye.concept_cycle"},
                                  f_code=types.SimpleNamespace(co_name="run"),
                                  f_locals={"tags": tags, "looks": [1], "cycle": 3}, f_back=None)
    import threading
    monkeypatch.setattr(sys, "_current_frames", lambda: {threading.main_thread().ident: frame})
    sizes = picture_device.cascade_size()
    assert sizes["cascade_tags"] == 10 and sizes["cascade_cycle"] == 3
    assert sizes["cascade_tag_objects"]["n"] == 10
    assert sizes["cascade_tag_objects"]["fields"]["center"]["distinct_share"] == 1.0
