# WARP3/projects/behemoth_eye/eye/tests/test_two_pairs_claiming_one_token.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_two_pairs_claiming_one_token.py
#  Used by   : pytest.
#  Uses      : eye/token_collision.py, eye/token_concepts.py, eye/growth/cycle.py.
#  Description:
#    A numbered holder made before BUILD_LOG 1508 holds a token another pair
#    is already named for (the state train_eye died in, 2026-11-11 11:16).
#    Seeing the token again never raises; the two are tried as one concept on
#    held-back pieces; kept when the score does not drop, left apart when it
#    does or when nothing is held back to measure on; each decision is a
#    growth receipt.
#  User intention (Andrew, 2026-11-11 15:31): "Never crash on a name
#    collision ... Decide by evidence ... Gate every merge on held-out pieces
#    and keep it only if the held-out score doesn't drop. Log each decision".
#    BUILD_LOG 1531.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.growth import cycle  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402


def _piece(eye, tags):
    data, meta = eye.heads.readers[WEB].read(tags)
    return eye.heads.take(WEB, data, meta)


def _eye_with_the_collision():
    """The state on the PC: an old numbered holder holds 's5' (seen twice) and a pair is already named 's5'."""
    eye = Eye(slots=2, device="cpu")
    holder = eye.concepts.add_holder(["s5", "q7"], "an Eye saved before 1508")
    holder.holds.update({"s5": 2, "q7": 2})
    eye.concept_activation.join(holder.name)
    named = eye.concepts.add_synthetic("s5", "another maker")
    eye.concept_activation.join(named.name)
    return eye, holder


def test_seeing_the_token_again_never_raises_and_with_nothing_held_back_they_stay_apart():
    eye, holder = _eye_with_the_collision()
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    receipts = [r for r in eye.growth.receipts if r["role"] == "token collision"]
    assert len(receipts) == 1 and receipts[0]["name"] == "s5"
    assert receipts[0]["decision"].startswith("undone"), "nothing held back to measure on: not merged on faith"
    assert eye.concepts.pairs[holder.name].holds.get("s5") == 2, "undone exactly: the holder still holds it"
    assert "s5" in eye.token_concepts.collision.apart
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    assert len([r for r in eye.growth.receipts if r["role"] == "token collision"]) == 1, "not tried again this run"


def test_they_become_one_concept_only_when_the_held_back_score_does_not_drop(monkeypatch):
    scores = iter([(0.5, 4), (0.5, 4)])
    monkeypatch.setattr(cycle, "score", lambda eye: next(scores))
    eye, holder = _eye_with_the_collision()
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    receipt = [r for r in eye.growth.receipts if r["role"] == "token collision"][0]
    assert receipt["decision"] == "kept" and receipt["before"] == receipt["after"] == 0.5 and receipt["held"] == 4
    assert "s5" not in eye.concepts.pairs[holder.name].holds, "the holder let the token go"
    assert "s5" in eye.concepts.pairs and "s5" not in eye.token_concepts.collision.apart


def test_a_drop_on_held_back_pieces_undoes_it_and_leaves_both_as_they_were(monkeypatch):
    scores = iter([(0.9, 4), (0.4, 4)])
    monkeypatch.setattr(cycle, "score", lambda eye: next(scores))
    eye, holder = _eye_with_the_collision()
    eye.see(_piece(eye, {"s5": 1.0, "q7": 1.0}))
    receipt = [r for r in eye.growth.receipts if r["role"] == "token collision"][0]
    assert receipt["decision"] == "undone: did worse on held-back pieces"
    assert eye.concepts.pairs[holder.name].holds.get("s5") == 2, "undone exactly: the holder still holds it"
