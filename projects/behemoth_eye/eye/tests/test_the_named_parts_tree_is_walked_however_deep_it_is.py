# WARP3/projects/behemoth_eye/eye/tests/test_the_named_parts_tree_is_walked_however_deep_it_is.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_named_parts_tree_is_walked_however_deep_it_is.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/prerequisites.py (PrerequisiteBook.tree).
#  Description:
#    BUILD_LOG 2962: the named-parts tree was walked by a function calling itself once a layer, the same shape that
#    ended a lesson in RecursionError in chain_below (2961). It is walked by that one walk now. Fails on the old
#    code at the deep tree; the order is the same as before.
#  User intention (Andrew, 2026-11-05 17:37): "We have to build from the bottom up."
# ============================================================================
from __future__ import annotations

import sys

from behemoth_eye.eye.prerequisites import PrerequisiteBook


def test_a_tree_deeper_than_the_interpreter_allows_is_walked_deepest_first():
    """Intention: a tree many times deeper than a function may call itself comes back whole, deepest first."""
    deep = sys.getrecursionlimit() * 5
    book = PrerequisiteBook()
    for i in range(deep):
        book.link(f"c{i}", [f"c{i + 1}"])
    assert book.tree("c0") == [f"c{i}" for i in range(deep, 0, -1)]


def test_the_order_is_parts_before_what_holds_them_each_once():
    """Intention: each part lands after its own parts, once; a loop is not followed; the whole is not in its tree."""
    book = PrerequisiteBook()
    book.link("dress", ["fabric", "collar"])
    book.link("fabric", ["thread"])
    book.link("collar", ["thread", "button", "dress"])
    assert book.tree("dress") == ["thread", "fabric", "button", "collar"]
