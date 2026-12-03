# WARP3/projects/behemoth_eye/eye/tests/test_token_trials_stay_inside_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_token_trials_stay_inside_the_turn.py
#  Used by   : pytest.
#  Uses      : eye/token_concepts.py, eye/token_collision.py, eye/turn_clock.py
#              (through Eye.within), eye/growth/cycle.py, eye/warp_eye.py (WEB).
#  Description:
#    The tokens of a look are gone through inside the turn: when the turn's
#    clock has ended, no token is made a concept and no collision is tried,
#    and everything is as it was for the next look. A token MEASURED to be a
#    different concept from the pair of its name is kept with the Eye, so a
#    new turn does not measure it again; one left apart only because nothing
#    was held back is not kept.
#  User intention (Andrew, 2026-11-12): "get the warp running again" and
#    "keep an eye out for things that can be refined or improved". Two
#    train_eye turns ran 2-3 hours inside one look. BUILD_LOG 1595c.
# ============================================================================
"""Intention: token work stops at the turn's end, and a measured answer is not measured again next turn."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.growth import cycle  # noqa: E402
from behemoth_eye.eye.token_concepts import TokenConcepts  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402


def _piece(eye, tags):
    """Intention: a web piece as the Eye's own head reads it."""
    data, meta = eye.heads.readers[WEB].read(tags)
    return eye.heads.take(WEB, data, meta)


def _eye_with_the_collision():
    """Intention: an old numbered holder holds 's5' (seen twice) and a pair is already named 's5'."""
    eye = Eye(slots=2, device="cpu")
    holder = eye.concepts.add_holder(["s5", "q7"], "an Eye saved before 1508")
    holder.holds.update({"s5": 2, "q7": 2})
    eye.concept_activation.join(holder.name)
    named = eye.concepts.add_synthetic("s5", "another maker")
    eye.concept_activation.join(named.name)
    return eye, holder


def _collisions(eye):
    """Intention: the growth receipts of collision trials."""
    return [r for r in eye.growth.receipts if r["role"] == "token collision"]


def test_at_the_turns_end_no_token_is_tried_and_the_next_look_meets_them():
    """Intention: the same call that tries a collision outside a turn does nothing once the turn has ended."""
    eye, holder = _eye_with_the_collision()
    real, caught = eye.token_concepts.spawn, {}

    def held_back(*given):
        """Intention: keep what the look hands to the token work, and do none of it yet."""
        caught["given"] = given
        return []

    eye.token_concepts.spawn = held_back
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    eye.token_concepts.spawn = real
    with eye.within(1e-6):
        time.sleep(0.01)
        assert real(*caught["given"]) == []
    assert _collisions(eye) == [] and "s5" in holder.holds, "nothing tried, nothing let go"
    assert "s5" not in eye.token_concepts.collision.apart
    real(*caught["given"])
    assert [r["name"] for r in _collisions(eye)] == ["s5"], "outside a turn it is tried, as before"


def test_a_measured_different_concept_is_kept_with_the_eye(monkeypatch):
    """Intention: a score that dropped is evidence; the answer comes back with the Eye and is not tried again."""
    scores = iter([(0.9, 4), (0.4, 4)])
    monkeypatch.setattr(cycle, "score", lambda eye: next(scores))
    eye, holder = _eye_with_the_collision()
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    assert _collisions(eye)[0]["decision"] == "undone: did worse on held-back pieces"
    kept = eye.token_concepts.kept()
    assert kept["apart"] == ["s5"]
    back = TokenConcepts.restore(kept)
    assert "s5" in back.collision.apart and "s5" in back.collision.measured
    eye.token_concepts = back
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    assert len(_collisions(eye)) == 1, "the next turn does not measure it again"


def test_apart_for_want_of_held_back_pieces_is_not_kept():
    """Intention: with nothing held back nothing was measured, so a later turn that can measure tries it."""
    eye, holder = _eye_with_the_collision()
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    assert _collisions(eye)[0]["decision"].startswith("undone") and "s5" in eye.token_concepts.collision.apart
    kept = eye.token_concepts.kept()
    assert kept["apart"] == []
    assert "s5" not in TokenConcepts.restore(kept).collision.apart
    assert TokenConcepts.restore({"pace": kept["pace"], "each": 0.0, "spawned": 0}).collision.apart == set(), "an Eye kept before 1595c"
