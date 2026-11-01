# WARP2/projects/behemoth_eye/eye/readings/tests/test_readings.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/tests/test_readings.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/readings/ (shelf, use, aid); numpy, torch.
#  Description:
#    The shared readings (BUILD_LOG 882): each runs once per picture, keeps
#    its places in the row, says unknown when it cannot be read; the
#    activation layer gives a network the readings that helped it and
#    nothing untaught; a network's aid learns from a reading that carries
#    what it lacks, is used only once it helps, and says which reading helped.
#  User intention (Andrew, 2026-10-28): "a general data system where all the
#    networks can feed off of it ... can be trained to use if helpful
#    through an activation system". These fail on the old code (no shelf).
# ============================================================================
"""Tests for the shared readings: the shelf, the layer that chooses them, and a network's aid."""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.readings import WIDTH, Producer, ReadingAid, ReadingSet, ReadingShelf, ReadingsUse  # noqa: E402
from behemoth_eye.eye.readings.aid import AID_FROM  # noqa: E402


def _one(value):
    """Intention: one known value as the head says it."""
    return {"known": True, "sure": 1.0, "value": float(value)}


def test_a_reading_runs_once_per_picture_and_keeps_its_places():
    """Intention: asked twice for one picture, a reading runs once; its places come back after a restart."""
    runs = []
    shelf = ReadingShelf()
    shelf.offer(Producer("mean", ("mean",), lambda p, told=None: (runs.append(1), {"mean": _one(p.mean())})[1]))
    shelf.offer(Producer("broken", ("x", "y"), lambda p, told=None: 1 / 0))
    picture = np.full((3, 8, 8), 0.25)
    first = shelf.run(picture)
    shelf.run(picture)
    assert len(runs) == 1
    assert first.said["mean"]["mean"]["value"] == 0.25
    assert not first.known("broken") and "could not be read" in first.said["broken"]["x"]["why"]
    again = ReadingShelf(shelf.kept())
    assert again.places == shelf.places == {"mean": [0, 2], "broken": [2, 4]}


def test_a_reading_not_given_looks_like_one_not_known():
    """Intention: in the row, only given readings are filled in; a reading not given is all nought."""
    got = ReadingSet({"a": {"v": _one(0.5)}, "b": {"v": _one(-0.5)}}, {"a": [0, 2], "b": [2, 2]})
    row = got.row(["a"])
    assert row.shape == (WIDTH,)
    assert row[:4].tolist() == [0.5, 1.0, 0.0, 0.0]
    assert got.row()[:4].tolist() == [0.5, 1.0, -0.5, 1.0]


def test_the_layer_gives_nothing_untaught_and_then_what_helped():
    """Intention: untaught, a network is given no reading; taught that "a" helped it, it is given "a" and not "b"."""
    torch.manual_seed(0)
    use = ReadingsUse()
    state, names = torch.rand(42), ["a", "b"]
    assert use.given("lens", state, names) == []
    for _ in range(40):
        use.teach("lens", state, names, {"a": True, "b": False})
    assert use.given("lens", state, names) == ["a"]
    assert ReadingsUse(kept=use.kept()).given("lens", state, names) == ["a"]
    assert use.tally["lens"]["a"] == [40, 40] and use.tally["lens"]["b"] == [0, 40]


def test_every_reading_is_tried_in_turn():
    """Intention: what is tried is what is given and one more, in turn, so each reading is measured."""
    use = ReadingsUse()
    state = torch.rand(42)
    assert [use.to_try("lens", state, ["a", "b", "c"]) for _ in range(3)] == [["a"], ["b"], ["c"]]


def test_an_aid_learns_from_the_reading_that_carries_what_was_lacking():
    """Intention: born adding nothing and unused; after lessons where reading "a" carries exactly what the numbers
    lacked (and "b" is noise), it is used, it brings the numbers nearer, and it says "a" helped."""
    torch.manual_seed(1)
    rng = np.random.default_rng(1)
    aid = ReadingAid("lens", ("k1",))
    places = {"a": [0, 2], "b": [2, 2]}
    assert np.allclose(aid.adds(torch.zeros(WIDTH)), 0.0) and not aid.helps()
    for _ in range(AID_FROM + 60):
        v = rng.uniform(-0.6, 0.6)
        got = ReadingSet({"a": {"v": _one(v)}, "b": {"v": _one(rng.uniform(-1, 1))}}, places)
        aid.teach(got.row(["a", "b"]), [v])
    assert aid.helps()
    v = 0.4
    got = ReadingSet({"a": {"v": _one(v)}, "b": {"v": _one(-0.3)}}, places)
    assert abs(v - aid.adds(got.row(["a", "b"]))[0]) < abs(v)
    assert aid.helped(got, ["a", "b"], [v])["a"] is True
    back = ReadingAid("lens", ("k1",), kept=aid.kept())
    assert back.helps() and np.allclose(back.adds(got.row(["a", "b"])), aid.adds(got.row(["a", "b"])))
