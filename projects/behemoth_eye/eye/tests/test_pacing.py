# WARP2/projects/behemoth_eye/eye/tests/test_pacing.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_pacing.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/pace.py (Pace),
#              projects/behemoth_eye/eye/made.py (Made, LADDER),
#              projects/behemoth_eye/eye/eye.py (Eye), eye/heads (WEB),
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook, WarpEye),
#              projects/behemoth_eye/pairs/fronts.py (VECTOR); torch.
#  Description:
#    #121 — the Eye's training turn takes only the time it has, and gives it
#    where the learning is: an unmeasured part is always tried, a part
#    measured to be learning nothing is passed over, a big set is taken a
#    portion at a turn and picks up where it left off, and a turn always
#    teaches at least one part. The same for the synthetic holders inside
#    growth, and how much made data to make per example is measured on the
#    ladder rather than set.
#  User intention (Andrew, 2026-09-20): "Then the training was worth it in
#    most cases we just need to have it go on for less time."
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye import Eye
from projects.behemoth_eye.eye.heads import WEB
from projects.behemoth_eye.eye.made import LADDER, Made
from projects.behemoth_eye.eye.pace import Pace
from projects.behemoth_eye.eye.warp_eye import EyeBook, WarpEye
from projects.behemoth_eye.pairs.fronts import VECTOR


def test_an_unmeasured_part_is_always_tried_and_takes_the_root_of_its_set():
    """Intention: nothing is shut out before it has been seen, and a big set is tasted first."""
    fresh = Pace()
    assert fresh.worth()
    assert fresh.first() == float("inf")
    assert fresh.portion(100, 0.0) == 10
    assert fresh.portion(3, 0.0) == 2


def test_a_part_that_learns_nothing_is_passed_over_and_one_that_learns_is_not():
    """Intention: the bar is the mean gain a second, less one standard error, above nothing."""
    still = Pace()
    for _ in range(4):
        still.add(0.0, 1.0, 10)
    assert not still.worth()
    moving = Pace()
    for _ in range(4):
        moving.add(0.5, 1.0, 10)
    assert moving.worth()
    assert moving.first() > still.first()


def test_the_portion_is_what_fits_the_time_there_is():
    """Intention: measured, the time left divided by what one example costs."""
    pace = Pace()
    pace.add(0.5, 4.0, 4)        # one second an example
    assert pace.portion(100, 10.0) == 10
    assert pace.portion(100, 1000.0) == 100
    assert pace.portion(100, 0.0) == 2


def test_a_big_set_is_taken_a_portion_at_a_turn_and_picks_up_where_it_left_off(tmp_path):
    """Intention: the turn ends with the time, and the rest of the set is first in line next turn."""
    state = tmp_path / "state"
    book = EyeBook(state)
    g = torch.Generator().manual_seed(0)
    rows, labels = torch.randn(40, 256, generator=g), ["yes", "no"] * 20
    book.learn("decide: test", rows, labels, ["yes", "no"], VECTOR)
    warp = book.warp
    done = warp.train_pending(made=1, limit=1, seconds=0.001)
    taken = {d["trained"] for d in done if d.get("part") == "decide: test"}
    assert taken and max(taken) < 40
    known = warp.parts["decide: test"]
    assert 0 < known["from"] < 40
    assert known["pace"]["rounds"] == 1
    # Intention: a turn always teaches something, even with no time at all.
    assert any(d.get("part") == "decide: test" for d in done)
    WarpEye.forget(state)


def test_every_amount_of_made_data_is_tried_before_one_is_trusted():
    """Intention: the curve is seen before it is trusted — nothing untried is skipped."""
    record = Made()
    assert record.next(1) == 1
    tried = set()
    for _ in range(len(LADDER)):
        amount = record.next(1)
        assert amount not in tried
        tried.add(amount)
        record.add(amount, 0.1, 1.0)
    assert tried == set(LADDER)
    assert record.best()["amount"] in LADDER


def test_the_amount_that_is_certainly_best_is_the_one_used():
    """Intention: the choice is at a known point of certainty, not at the highest mean."""
    record = Made()
    for amount in LADDER:
        for _ in range(4):
            record.add(amount, 1.0 if amount == 2 else 0.05, 1.0)
    assert record.next(1) == 2
    assert record.best() == {"amount": 2, "mean": 1.0, "settled": True}


def _web(eye, tags):
    """Intention: one web piece, the way the Eye takes tags."""
    data, meta = eye.heads.readers[WEB].read(tags)
    return eye.heads.take(WEB, data, meta)


def test_a_holder_takes_a_portion_of_its_tokens_and_records_what_the_time_bought():
    """Intention: the holders are paced the same way the parts are (#121)."""
    eye = Eye(slots=2, device="cpu")
    eye.define("bear", "a big animal", "Andrew")
    eye.see(_web(eye, {"bear": 1.0, "fur": 1.0, "cave": 0.5, "den": 0.25, "moss": 0.75}))
    holder = [p for p in eye.concepts.pairs.values() if p.kind == "synthetic"][0]
    done = eye.train_held(made=1, limit=1, seconds=0.001)
    assert done and done[0]["synthetic"] == holder.name
    assert done[0]["tokens"] < done[0]["of"]
    known = eye.paces[holder.name]
    assert known["pace"]["rounds"] == 1 and known["from"] > 0
    assert str(done[0]["made"]) in known["made"]
    # Intention: part-way through, it is still untrained, so it carries on next round.
    assert holder.name in eye.untrained
