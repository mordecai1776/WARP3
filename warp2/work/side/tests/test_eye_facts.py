# WARP3/warp2/work/side/tests/test_eye_facts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_eye_facts.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye_facts.py; warp2/store (a real store in a
#              temporary folder).
#  Description:
#    The true-image results become "has" facts in a real warp store — each
#    error kind, each passed step with its held-apart word, the activation's
#    rates — written through the store's own writer; writing again changes
#    nothing; no store, no harm.
#  User intention (Andrew, 2026-10-27): "go on and do both as long as you can do
#    so without altering its form or function". BUILD_LOG 794.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from warp2.work.side.eye_facts import TrueImageFacts  # noqa: E402

PROGRESS = {
    "lessons": 12,
    "steps_passed": [{"kind": "lens bending", "strength": -0.35, "smaller_by": 1, "at": 1793000000.0,
                      "held_apart": {"off_shown": 0.0727, "off_corrected": 0.0637}}],
    "results": [{"why": "lesson", "kind": "lens bending", "strength": 0.35, "smaller_by": 1, "size": "1/4",
                 "activation": {"right_shown": True, "right_truth": False}},
                {"why": "lesson", "kind": "lens bending", "strength": 0.35, "smaller_by": 1, "size": "1/4",
                 "activation": {"right_shown": True, "right_truth": True}}],
}


def test_the_results_are_plain_has_facts():
    """Intention: each kind, each passed step and the activation's rates, as (subject, attr, value)."""
    facts = {(s, a): v for s, a, v in TrueImageFacts().facts(PROGRESS)}
    assert facts[("eye:error:lens bending", "steps_passed")] == 1
    step = "eye:error:lens bending:step:-0.35@1/1"
    assert facts[(step, "of_kind")] == "lens bending" and facts[(step, "held_apart")] == "shown 0.0727, corrected 0.0637"
    assert facts[(step, "passed_at")].startswith("2026-")
    assert facts[("eye:activation:true image", "right_on_bent")] == 1.0
    assert facts[("eye:activation:true image", "right_on_clean")] == 0.5


def test_they_are_written_through_the_stores_own_writer_and_once(tmp_path):
    """Intention: a real store takes them as they are; writing again adds nothing; no store writes nothing."""
    from warp2.store.store import Store
    store = Store(tmp_path / "store")
    assert TrueImageFacts().write(store, PROGRESS) == len(TrueImageFacts().facts(PROGRESS))
    got = {e["key"]: e for e in store.current(subject="eye:error:lens bending")}
    assert len(got) >= 3
    before = len(list(store.current()))
    TrueImageFacts().write(store, PROGRESS)
    assert len(list(store.current())) == before
    assert TrueImageFacts().write(None, PROGRESS) == 0
