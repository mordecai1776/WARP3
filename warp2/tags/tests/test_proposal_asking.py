# WARP3/warp2/tags/tests/test_proposal_asking.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_proposal_asking.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/proposals.py (ask_text), warp2/tags/rules.py.
#  Description:
#    The proposing model is told the names already taken, the five `when`
#    words and nothing else, the allowed values, and an example to fill in
#    rather than a name to copy; what code accepts is unchanged.
#  User intention (Andrew, 2026-10-27): "go on and do both as long as you can do
#    so without altering its form or function". BUILD_LOG 794.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from warp2.tags import proposals, rules  # noqa: E402


def test_the_model_is_told_the_taken_names_the_exact_words_and_no_name_to_copy():
    """Intention: taken names listed as not to use; every `when` word code accepts named; no example name to copy."""
    book = SimpleNamespace(types={"tested_part": {"name": "tested_part", "family": "check"},
                                  "grouped_by": {"name": "grouped_by", "family": "use"}})
    said = proposals.ask_text(book, [("status", 12), ("supports", 3)])
    assert "Names already taken (do not propose any of these again): grouped_by, tested_part" in said
    for word in rules.WHEN_KEYS:
        assert word in said
    for value in rules.VALUES:
        assert value in said
    assert '"name": "<a new name>"' in said and '"name": "tested_part"' not in said
    assert "status: 12" in said


def test_what_code_accepts_is_unchanged():
    """Intention: the `when` words and values code accepts; an invented word is still refused, a right rule still taken."""
    # Intention (2026-11-21): the words as build 1580 widened them (the specialty tag mechanisms).
    assert rules.WHEN_KEYS == ("attr", "relation", "value", "subject_prefix", "kind", "passed", "operation", "has_tag",
                               "lacks_tag", "after", "before")
    assert rules.VALUES == ("$value", "$object", "$attr", "$kind", "$operation", "$after", "$before", "$at")
    bad = {"when": {"kind": "work", "related": True}, "gives": {"attr": "x_y", "value": "$kind"}}
    good = {"when": {"kind": "work"}, "gives": {"attr": "x_y", "value": "$kind"}}
    family = next(iter(proposals.FAMILIES))
    assert rules.check(family, bad, "x_y") and rules.check(family, good, "x_y") == ""
