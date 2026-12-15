# WARP3/projects/behemoth_eye/eye/tests/test_a_chain_is_walked_however_deep_it_is.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_chain_is_walked_however_deep_it_is.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/chain_turns.py (chain_below).
#  Description:
#    BUILD_LOG 2961: chain_below called itself once a layer, so a chain deeper than the interpreter's limit ended a
#    lesson in RecursionError - met 2026-12-15 on a sound's web tags, where each web tag holds the one before. It
#    now keeps its own place. Fails on the old code at the deep chain; the order is the same as before.
#  User intention (Andrew, 2026-12-13 11:21): "when it learns something it should learn that concept and its
#    chain and run it a layer at a time."
# ============================================================================
from __future__ import annotations

import sys

from behemoth_eye.eye.chain_turns import chain_below


def test_a_chain_deeper_than_the_interpreter_allows_is_walked_lowest_first():
    """Intention: a chain many times deeper than a function may call itself comes back whole, lowest layer first."""
    deep = sys.getrecursionlimit() * 5
    under = {f"c{i}": [f"c{i + 1}"] for i in range(deep)}
    got = chain_below("c0", lambda name: under.get(name, []))
    assert got == [f"c{i}" for i in range(deep, 0, -1)]


def test_the_order_is_what_is_under_first_each_once_and_a_loop_is_not_followed_twice():
    """Intention: a layer is always after the layer it stands on; a concept two things rest on comes once; a
    loop back to the start is not followed; the concept itself is never in its own chain."""
    under = {"top": ["a", "b"], "a": ["x", "y"], "b": ["y", "top"], "y": ["z"]}
    assert chain_below("top", lambda name: under.get(name, [])) == ["x", "z", "y", "a", "b"]
