# WARP2/projects/behemoth_eye/eye/picture_head/tests/test_reality_gate.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/tests/test_reality_gate.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye), eye/picture_head (PictureHead, reality_gate,
#              through); numpy.
#  Description:
#    Reality first: the sources say which lessons are real; the "real"
#    concept is a concept of the head's book, unknown until taught, and learns
#    to tell photographs from renders; a picture it knows is not real goes to
#    the not-real head — its own book, kinds and pairs, empty to start — and
#    the real world's readings are unknown there; both heads are kept.
#  User intention (Andrew, 2026-10-28): "it needs to be able to determine
#    whether it's actually looking at something real or whether it's looking at
#    something else, and then shovel it to an alternate version of the head
#    that can handle that with its own concepts, its own errors, and its own
#    functions." BUILD_LOG 878.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads import Metadata, Origin  # noqa: E402
from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402
from behemoth_eye.eye.picture_head.reality_gate import REAL, source_reality  # noqa: E402
from behemoth_eye.eye.picture_head.through import READ_BY_HEAD  # noqa: E402


def _photo(seed, high=48, wide=64):
    """Intention: a stand-in photograph — fine grain everywhere, as a camera's picture has."""
    rng = np.random.default_rng(seed)
    base = rng.random((3, 1, 1)) * 0.6 + 0.2
    return np.clip(base + rng.normal(0, 0.08, (3, high, wide)), 0, 1)


def _render(seed, high=48, wide=64):
    """Intention: a stand-in render — smooth flat areas with clean edges."""
    rng = np.random.default_rng(seed)
    out = np.ones((3, high, wide)) * rng.random((3, 1, 1))
    y, x = rng.integers(8, high - 8), rng.integers(8, wide - 8)
    out[:, y - 6:y + 6, x - 6:x + 6] = rng.random((3, 1, 1))
    return out


def _taken(eye, picture, source="camera/p.png"):
    """Intention: a picture as the Eye's picture head takes it in."""
    return eye.heads.take("picture", np.asarray(picture, dtype=np.float32),
                          Metadata("picture", origin=Origin(source=source, how="captured")))


def test_the_sources_say_which_lessons_are_real_and_others_are_not_said():
    """Intention: real — DIV2K, Flickr2K, Urban100, NYU; not real — Blender and Hypersim renders; others unknown."""
    assert source_reality("div2k 0001.png") is True and source_reality("urban100 img_001.png") is True
    assert source_reality("blender set/b0.png") is False and source_reality("ai_001_002 frame 0003") is False
    assert source_reality("pulled abc.png") is None and source_reality("references x.png") is None


def test_the_real_concept_is_unknown_until_taught_then_tells_photographs_from_renders():
    """Intention: a concept of the head's book; never taught it says unknown and sends nothing away; taught, it is
    right on most new photographs and renders."""
    head = PictureHead("cpu")
    assert head.gate.read(_photo(0))["known"] is False and not head.gate.taught()
    for i in range(80):
        head.gate.teach(_photo(i), True)
        head.gate.teach(_render(i), False)
    assert head.book.pairs[REAL].kind == "concept"
    right = sum(head.firing.strength(head.gate.concept(), head.firing.state(_photo(900 + i))) > 0 for i in range(10))
    right += sum(head.firing.strength(head.gate.concept(), head.firing.state(_render(900 + i))) <= 0 for i in range(10))
    assert right >= 17


def test_a_picture_known_not_real_goes_to_the_not_real_head_with_its_own_kinds(monkeypatch):
    """Intention: the not-real head has its own book and kinds, empty to start; a picture the gate knows is not real
    goes there whole, its record saying what the gate read; the real world's readings are unknown there."""
    eye = Eye(device="cpu")
    head = eye.picture_head
    other = head.other
    assert other is head.other and not other.real and other.parts == {} and other.book is not head.book
    from behemoth_eye.eye.picture_head.reality_gate import RealityGate
    monkeypatch.setattr(RealityGate, "taught", lambda self: True)
    monkeypatch.setattr(RealityGate, "read", lambda self, picture, told=None:
                        {"answer": "not real", "known": True, "sure": 0.9, "value": -0.6, "strength": -0.6})
    gone = []
    original = PictureHead.through
    monkeypatch.setattr(PictureHead, "through", lambda self, eye, taken, reality=False, quiet=True:
                        gone.append(self.real) or original(self, eye, taken, reality, quiet))
    made = eye._through_head(_taken(eye, _render(1)), reality=True, quiet=True)
    assert gone == [True, False], "the real head, then the not-real head"
    read = made.metadata.origin.extra[READ_BY_HEAD]
    assert read["reality"]["answer"] == "not real"
    assert read["depth"]["why"] == "not a real picture" and read["temperature"]["why"] == "not a real picture"


def test_both_heads_are_kept_and_come_back():
    """Intention: the not-real head and the gate's concept are kept with the head."""
    head = PictureHead("cpu")
    head.gate.teach(_photo(1), True)
    head.other.join("lens bending")
    again = PictureHead.restore(head.kept(), "cpu")
    assert again.gate.taught() and "lens bending" in again.other.parts and not again.other.real
    assert again.changed is False and (head.changed is True)
