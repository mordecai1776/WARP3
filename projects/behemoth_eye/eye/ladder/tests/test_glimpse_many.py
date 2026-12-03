# WARP3/projects/behemoth_eye/eye/ladder/tests/test_glimpse_many.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_glimpse_many.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/ladder/glimpse.py, eye/concept_cycle.py, eye/eye.py; numpy.
#  Description:
#    Reading many looks at once (`glimpse_many`, `lines_of`) gives every
#    look exactly the numbers reading it alone gives — bit for bit, in the
#    same order — for picture (flower) and non-picture sides, rung 0 looks
#    between levels and deeper rungs, and looks hanging off the data's edge.
#  User intention (Andrew, 2026-10-24): keep the Eye's findings the same;
#    a how-change must not change what it sees (muse-565: same fires, same
#    order, or it stops).
# ============================================================================
"""Batched look reading equals one-at-a-time reading, exactly."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.concept_cycle import first_looks, line_of, lines_of, sides_of  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import glimpse, glimpse_many  # noqa: E402
from behemoth_eye.eye.ladder.looks import Look, children  # noqa: E402


def _sides(seed: int):
    """Intention: a random picture's sides, with every look down to a few thousand, plus odd looks off the edge."""
    eye = Eye(slots=4, device="cpu")
    rng = np.random.default_rng(seed)
    taken = eye.heads.take("picture", rng.integers(0, 255, (3, 24, 20), dtype=np.uint8), Metadata("picture"))
    sides = sides_of(taken)
    looks, every = first_looks(sides), []
    while looks and len(every) < 3000:
        every += looks
        nxt = []
        for look in looks:
            side = sides[look.side]
            nxt += children(look, side.shape, side.ladder.most_rungs(look.channel))
        looks = nxt
    data = sides["data"]
    for k in range(40):
        every.append(Look("data", k % data.channels, (float(rng.uniform(-6, 30)), float(rng.uniform(-6, 26))),
                          (float(rng.uniform(0.3, 9.0)), float(rng.uniform(0.3, 9.0))), int(k % 3)))
    rng.shuffle(every)
    return sides, every


def test_glimpse_many_is_glimpse_for_every_look():
    sides, every = _sides(1)
    seen_rungs = set()
    for name, side in sides.items():
        mine = [look for look in every if look.side == name]
        flower = side.modality == "picture"
        many = glimpse_many(side.levels, side.ladder.rung, mine, side.shape, flower=flower)
        for k, look in enumerate(mine):
            one = glimpse(side.levels, side.ladder.rung, look, side.shape, flower=flower)
            assert np.array_equal(many[k], one), (name, look)
            seen_rungs.add(look.rung)
    assert {0, 1} <= seen_rungs


def test_lines_of_is_line_of_in_order():
    sides, every = _sides(2)
    for name, side in sides.items():
        mine = [look for look in every if look.side == name]
        many = lines_of(side, mine)
        assert len(many) == len(mine)
        for line, look in zip(many, mine):
            assert np.array_equal(line, line_of(side, look))


def test_a_whole_cascade_fires_the_same_either_way():
    """Intention: the cycle reads its looks through lines_of; its fires match reading them one by one."""
    import torch
    from behemoth_eye.eye import concept_cycle as cc

    def run(batched: bool):
        eye = Eye(slots=4, device="cpu")
        eye.define("first_tag", "fires on bright places", "Andrew")
        eye.concepts.pairs["first_tag"].strength = lambda inputs: inputs[:, 0].float() * 4.0
        order = iter([["first_tag"]])
        eye.concept_activation.pick = lambda given, fired, point=1.0: [n for n in next(order, []) if n not in fired]
        runs, real = [], eye.concept_cycle.run
        eye.concept_cycle.run = lambda s, t: runs.append(real(s, t)) or runs[-1]
        saved = cc.lines_of
        if not batched:
            cc.lines_of = lambda side, looks: [cc.line_of(side, look) for look in looks]
        try:
            rng = np.random.default_rng(5)
            eye.see(eye.heads.take("picture", rng.integers(0, 255, (3, 16, 16), dtype=np.uint8),
                                   Metadata("picture")), quiet=True)
        finally:
            cc.lines_of = saved
        return runs[0]

    a, b = run(True), run(False)
    assert a.cycles == b.cycles and a.looks == b.looks
    assert a.fired_on == b.fired_on
    assert len(a.unexplained) == len(b.unexplained)
    assert all(torch.equal(x, y) for x, y in zip(a.unexplained, b.unexplained))
