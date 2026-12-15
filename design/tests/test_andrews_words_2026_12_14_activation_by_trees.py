# WARP3/design/tests/test_andrews_words_2026_12_14_activation_by_trees.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_12_14_activation_by_trees.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md.
#  Description:
#    His words on finding a better way than the activation nodes to activate the concept pairs are in his design,
#    with the time he said them, and so is his choice of the first of three ways (17:59). Built as BUILD_LOG 2950
#    (projects/behemoth_eye/eye/tree_wake.py); the build's own checks are in
#    projects/behemoth_eye/eye/tests/test_a_concept_wakes_by_its_own_tree.py.
#  User intention (Andrew, 2026-12-14 17:49): "We should also sit there and figure out a better system than the
#    node activation system for actually activating the concept pairs, since we're doing it in trees."
# ============================================================================
"""His words on activating the concept pairs by the trees are kept in his design."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_his_words_are_written_in_his_design():
    """Intention: his exact words are in ANDREW_DESIGN.md, with the time he said them."""
    text = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8")
    assert "figure out a better system than the node activation system for actually activating the concept pairs" in text
    assert "since we're doing it in trees" in text and "(17:49)" in text


def test_his_choice_is_written_in_his_design():
    """Intention: the way he chose, in the words it was put to him in, and his answer."""
    text = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8")
    assert "The tree is the activation. A concept wakes by how much of its own tree has fired" in text
    assert "lets go with one" in text and "(17:59" in text
