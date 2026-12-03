# WARP3/projects/behemoth_eye/eye/picture_head/tests/test_a_pooled_pass_fixes_only_its_own_sizes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/tests/test_a_pooled_pass_fixes_only_its_own_sizes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : picture_head/size_scope.py (SizeScope), picture_head/
#              through.py (HeadThrough), picture_head/routed.py (Runnable);
#              numpy.
#  Description:
#    A kind passed on pooled lessons fixes a picture only at a size it has
#    earned its own beats at. A picture that does not say its size is taken
#    at its own full size ("1/1"); a kind with no sizes filed (the real
#    head's) fixes at every size. Through the head, a full-size picture is
#    left as it is when its only passed kind covers 1/8 alone; the routed
#    check's "can run" counts the same way.
#  User intention: Andrew, 2026-10-28: "shovel it to an alternate version
#    of the head that can handle that with its own concepts, its own
#    errors, and its own functions." Muse-1052. BUILD_LOG 1070.
# ============================================================================
from __future__ import annotations

import numpy as np

from projects.behemoth_eye.eye.picture_head.routed import Runnable
from projects.behemoth_eye.eye.picture_head.size_scope import SizeScope
from projects.behemoth_eye.eye.picture_head.through import HeadThrough


class _Record:
    """Intention: a stand-in record — `extra` on its origin, as a piece's metadata has."""

    def __init__(self, extra: dict | None = None) -> None:
        """Intention: the origin's extra (the size, when said)."""
        self.origin = type("Origin", (), {"extra": dict(extra or {}), "source": "test"})()
        self.extra = {}


class _Piece:
    """Intention: a stand-in picture piece."""

    def __init__(self, extra: dict | None = None) -> None:
        """Intention: a small grey picture with a record."""
        self.modality, self.data, self.metadata = "picture", np.full((3, 16, 16), 0.5, np.float32), _Record(extra)


class _Head:
    """Intention: a stand-in not-real head with one kind passed pooled at 1/8 only."""

    def __init__(self) -> None:
        """Intention: vignetting passed, with its parts and pair, covered at 1/8."""
        self.real, self.passed, self.parts = False, {"vignetting"}, {"vignetting": object()}
        self.book = type("Book", (), {"pairs": {"vignetting": object()}})()
        self.sizes = {"vignetting": ["1/8"]}


class _NeverAsked:
    """Intention: a firing that fails the test if the head tries to judge the picture at all."""

    def state(self, *_):
        """Intention: asked means a kind was let run at a size it never earned."""
        raise AssertionError("a pooled pass ran at a size it has no beats at")


def test_a_kind_runs_only_at_the_sizes_it_covers():
    """Intention: covered at 1/8 and 1/2 — runs there, not at full size; a kind with no sizes filed runs everywhere."""
    sizes = {"vignetting": ["1/2", "1/8"]}
    assert SizeScope().runs(["vignetting", "lens bending"], sizes, "1/1") == ["lens bending"]
    assert SizeScope().runs(["vignetting", "lens bending"], sizes, "1/8") == ["vignetting", "lens bending"]


def test_a_picture_that_does_not_say_its_size_is_at_full_size():
    """Intention: the record's size when it says one; else its own full size."""
    assert SizeScope().size_of(_Record({"size": "1/8"})) == "1/8"
    assert SizeScope().size_of(_Record()) == "1/1"
    assert SizeScope().size_of(None) == "1/1"


def test_a_full_size_picture_is_left_as_it_is():
    """Intention: through the head, a full-size picture whose only passed kind covers 1/8 alone is not touched."""
    taken = _Piece()
    assert HeadThrough(firing=_NeverAsked()).of(None, _Head(), taken) is taken


def test_can_run_is_counted_at_the_pictures_size():
    """Intention: the routed check's runnable kinds follow the same rule."""
    assert Runnable().of(_Head(), "1/1") == [] and Runnable().of(_Head(), "1/8") == ["vignetting"]
