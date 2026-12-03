# WARP3/projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_watches_the_not_real_head.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_watches_the_not_real_head.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/picture_head/routed.py (RoutedCheck, RoutedTrail),
#              eye/picture_head/through.py (MADE_TRUE, READ_BY_HEAD).
#  Description:
#    A picture the reality gate calls not real goes to the not-real head.
#    The routed check watches that head's activation layer too: its calls
#    are rows, each row names which head asked, the gate's answer is kept,
#    and both layers are put back after. A not-real head never asked says
#    why (the gate sent it there), not "nothing could run".
#  User intention: Muse-1039/1042/1044, Claude-257/258 (2026-11-01): the five
#    fixed Blender frames routed through the whole head, bent and clean, as a
#    record. BUILD_LOG 1062: the first live check had no rows at all, since
#    every Blender frame went to the not-real head, which was not watched.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.picture_head.routed import RoutedCheck, RoutedTrail
from projects.behemoth_eye.eye.picture_head.through import MADE_TRUE, READ_BY_HEAD


class Layer:
    """Intention: an activation layer with fixed shares that counts its own calls."""

    def __init__(self, shares: dict) -> None:
        self.calls, self.given = 0, dict(shares)
        self.layer = SimpleNamespace(pair=object(), shares=lambda state: dict(self.given))
        self.state = SimpleNamespace(of=lambda picture: 0)

    def kinds(self) -> list:
        return list(self.given)

    def activates(self, picture, fired=()):
        self.calls += 1
        return [k for k in self.given if k not in fired]


class NotRealHead:
    """Intention: the not-real head — its own kinds and layer; through asks its layer once and keeps one step."""

    def __init__(self) -> None:
        self.real, self.activation = False, Layer({"halo": 0.7, "noise": 0.3})
        self.passed, self.parts, self.book = {"halo"}, {"halo": 1}, SimpleNamespace(pairs={"halo": 1})

    def through(self, eye, taken, reality=False, quiet=True):
        self.activation.activates("picture", set())
        meta = SimpleNamespace(origin=SimpleNamespace(extra={MADE_TRUE: [
            {"kind": "halo", "away before": 0.8, "away after": 0.3, "tried": {"halo": 0.3}}]}))
        return SimpleNamespace(metadata=meta)


class RealHead:
    """Intention: the real head; its gate says "not real", so the picture goes whole to the not-real head (through.py)."""

    def __init__(self, other_asks: bool = True) -> None:
        self.real, self.activation, self._other = True, Layer({"lens": 1.0}), NotRealHead()
        self.passed, self.parts, self.book = {"lens"}, {"lens": 1}, SimpleNamespace(pairs={"lens": 1})
        self.other_asks = other_asks

    def through(self, eye, taken, reality=False, quiet=True):
        made = self._other.through(eye, taken) if self.other_asks else SimpleNamespace(
            metadata=SimpleNamespace(origin=SimpleNamespace(extra={})))
        made.metadata.origin.extra[READ_BY_HEAD] = {"reality": {"answer": "not real"}}
        return made


def test_the_not_real_heads_layer_is_watched_and_each_row_names_its_head():
    """Intention: the not-real head's call is a row (old code kept none), labelled, with its kept step joined on."""
    head = RealHead()
    out = RoutedCheck().of(None, head, SimpleNamespace(), frame="sphere")
    assert len(out["rows"]) == 1
    row = out["rows"][0]
    assert row["head"] == "not real"
    assert [k["kind"] for k in row["kinds"]] == ["halo", "noise"]
    assert row["kept"]["kind"] == "halo" and out["steps_kept"] == 1
    assert out["reality"] == {"answer": "not real", "not_real_can_run": 1}


def test_both_layers_are_put_back():
    """Intention: after the check neither layer keeps a wrapper; a later call leaves no row."""
    head = RealHead()
    with RoutedTrail(head) as trail:
        head.through(None, SimpleNamespace())
    assert "activates" not in head.activation.__dict__
    assert "activates" not in head._other.activation.__dict__
    head._other.activation.activates("picture", set())
    assert len(trail.rows) == 1


def test_an_empty_route_through_the_not_real_head_says_the_gate_sent_it():
    """Intention: when the not-real head never asked its layer, the line says the gate sent it there."""
    out = RoutedCheck().of(None, RealHead(other_asks=False), SimpleNamespace())
    assert out["rows"] == []
    assert "reality gate sent it to the not-real head" in out["said"]
    assert out["reality"]["answer"] == "not real"


def test_a_real_picture_row_says_real():
    """Intention: a head with no not-real head made yet is watched alone, its rows labelled real."""
    head = RealHead()
    head._other = None
    head.through = lambda eye, taken, reality=False, quiet=True: (head.activation.activates("p", set()), taken)[1]
    out = RoutedCheck().of(None, head, SimpleNamespace())
    assert [r["head"] for r in out["rows"]] == ["real"]
    assert out["reality"] == {"answer": None, "not_real_can_run": None}
