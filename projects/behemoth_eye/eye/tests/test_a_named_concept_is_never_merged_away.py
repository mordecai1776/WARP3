# WARP3/projects/behemoth_eye/eye/tests/test_a_named_concept_is_never_merged_away.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_named_concept_is_never_merged_away.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye, growth/gaps.py find_gaps).
#  Description:
#    A concept with a name — "cat", learned from one confirmed picture — is
#    never merged or retired away by growth on a guess; only into a pair it
#    has always fired together with (a synonym). Pairs with no name yet
#    ("synthetic 3", "hidden 2") may still be merged into the named ones.
#  User intention (Andrew, 2026-09-27): "always keep networks for each
#    concept". 2026-10-09, "ok lets get it done" — fix 4.1 of
#    claude/warp2_fix_plan_2026_10_09.md (check C1: learn_raw("cat") then
#    grow left no "cat", and teaching "cat" trained "dark").
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.growth.gaps import find_gaps  # noqa: E402


def test_named_pairs_are_never_the_one_that_goes():
    """Intention: every gap's first name is the pair that would go; a named one never is."""
    eye = Eye(slots=4, device="cpu")
    for name in ("cat", "dark"):
        eye.concept_activation.join(eye.concepts.add_synthetic(name, "warp").name)
    holder = eye.concepts.add_holder(["fur"], "warp")
    eye.concept_activation.join(holder.name)
    hidden = eye.concepts.add_hidden(["picture"])
    eye.concept_activation.join(hidden.name)
    eye.stats.update({n: {"activated": 5, "fired": 0} for n in eye.concepts.pairs})
    goes = [g["names"][0] for g in find_gaps(eye)]
    assert "cat" not in goes and "dark" not in goes
    assert holder.name in goes or hidden.name in goes, "unnamed pairs still merge into one"
