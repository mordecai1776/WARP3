# WARP2/projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_keeps_a_row_per_step.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_keeps_a_row_per_step.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/picture_head/routed.py (RoutedCheck, RoutedTrail),
#              eye/picture_head/through.py (MADE_TRUE).
#  Description:
#    The routed check keeps one row per through-step: every kind ranked by
#    its share, with the share, whether the layer gave it back, whether it
#    can run, and the even share; the step the head kept is joined on; a
#    step that kept nothing says so; the layer is put back as it was.
#  User intention: Muse-1036/1039, Claude-256 (2026-11-01): "one row per
#    through-step inside a picture", with rank, kind, share, returned and the
#    even line. BUILD_LOG 1060.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.picture_head.routed import RoutedCheck, RoutedTrail
from projects.behemoth_eye.eye.picture_head.through import MADE_TRUE

REST = "(rest)"


class FakeActivation:
    """Intention: a layer whose shares change after each call, as the real one's do after each accepted kind."""

    def __init__(self, rounds: list) -> None:
        self.rounds, self.calls = rounds, 0
        self.layer = SimpleNamespace(pair=object(), shares=lambda state: dict(self.rounds[min(state, len(self.rounds) - 1)]))
        self.state = SimpleNamespace(of=lambda picture: self.calls - 1)

    def kinds(self) -> list:
        return [k for k in self.rounds[0] if k != REST]

    def activates(self, picture, fired=()):
        self.calls += 1
        given = self.rounds[min(self.calls - 1, len(self.rounds) - 1)]
        even = 1.0 / len(given)
        return [k for k, s in given.items() if k != REST and k not in fired and s >= even]


class FakeHead:
    """Intention: a head whose `through` asks its layer twice and keeps one step, as through.py's loop does."""

    def __init__(self, activation) -> None:
        self.activation, self.passed = activation, {"lens", "noise"}
        self.parts, self.book = {"lens": 1, "noise": 1}, SimpleNamespace(pairs={"lens": 1, "noise": 1})

    def through(self, eye, taken, reality=False, quiet=True):
        self.activation.activates("picture", set())
        self.activation.activates("picture", {"lens"})
        meta = SimpleNamespace(origin=SimpleNamespace(extra={MADE_TRUE: [
            {"kind": "lens", "away before": 0.9, "away after": 0.4, "tried": {"lens": 0.4, "noise": 0.7}}]}))
        return SimpleNamespace(metadata=meta)


def _head():
    return FakeHead(FakeActivation([{REST: 0.1, "lens": 0.5, "noise": 0.3, "blur": 0.1},
                                    {REST: 0.4, "lens": 0.1, "noise": 0.2, "blur": 0.3}]))


def test_one_row_per_through_step_ranked_with_share_returned_and_even():
    """Intention: two layer calls give two rows; ranks follow shares; even = 1/number of shares; returned is the
    layer's own answer; rest is ranked but marked."""
    out = RoutedCheck().of(None, _head(), SimpleNamespace(), frame="sphere")
    first, second = out["rows"]
    assert [r["kind"] for r in first["kinds"]] == ["lens", "noise", REST, "blur"]
    assert [r["rank"] for r in first["kinds"]] == [1, 2, 3, 4]
    assert first["even"] == 0.25
    assert {r["kind"]: r["returned"] for r in first["kinds"]} == {"lens": True, "noise": True, REST: False, "blur": False}
    assert {r["kind"]: r["rest"] for r in first["kinds"]}[REST] is True
    assert {r["kind"]: r["can_run"] for r in first["kinds"]} == {"lens": True, "noise": True, REST: False, "blur": False}
    assert first["kinds"][0]["share"] == 0.5
    # the shares moved after the kept kind: the second row ranks them again
    assert second["kinds"][0]["kind"] == REST and second["already_fired"] == ["lens"]
    assert {r["kind"]: r["returned"] for r in second["kinds"]}["blur"] is True


def test_the_kept_step_is_joined_and_a_step_that_kept_nothing_says_so():
    """Intention: the head's own record gives the first row its kept kind; the last row (the loop stopped) keeps None."""
    out = RoutedCheck().of(None, _head(), SimpleNamespace())
    assert out["rows"][0]["kept"] == {"kind": "lens", "away before": 0.9, "away after": 0.4,
                                      "tried": {"lens": 0.4, "noise": 0.7}}
    assert out["rows"][1]["kept"] is None
    assert out["steps_kept"] == 1 and out["changed"] is True


def test_the_layer_is_put_back_as_it_was():
    """Intention: after the trail closes, the layer's activates is its own method again, and nothing is recorded."""
    head = _head()
    with RoutedTrail(head) as trail:
        head.activation.activates("picture", set())
    assert len(trail.rows) == 1
    assert "activates" not in head.activation.__dict__
    head.activation.activates("picture", set())
    assert len(trail.rows) == 1


def test_a_head_never_asked_says_so():
    """Intention: when nothing could run, the check says the layer was never asked, with no rows."""
    head = _head()
    head.through = lambda eye, taken, reality=False, quiet=True: taken
    taken = SimpleNamespace()
    out = RoutedCheck().of(None, head, taken)
    assert out["rows"] == [] and out["changed"] is False and "never asked" in out["said"]
