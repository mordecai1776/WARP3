# WARP2/projects/behemoth_eye/eye/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/__init__.py
#  Used by   : whatever uses the Eye (the WARP, when it is wired in); eye/tests.
#  Uses      : eye/eye.py, heads/.
#  Description:
#    The Eye, rebuilt from claude/eye_build_plan.md and eye_design_rules.md:
#    modality heads, the ladder, adapters, the continual activation loop
#    with concept and hidden pairs tagging smaller parts into the
#    competitive prime space, the master pair, and the action system that
#    mirrors it. Every network is a pair of pop networks.
#  User intention (Andrew, 2026-09-19):
#    "build out the eye ... We will start with the modality heads." "ok I
#    think we can get the main thing built."
#    2026-11-09 (BUILD_LOG 1480): "look for more things to make the warp run
#    leaner". Measured that day: a part that only needs a small piece of the
#    Eye (save_pace, asked for by the window's memory floor) loaded all of
#    it and torch - 8 s and a few hundred MB, in every process that asked.
#    The Eye's names are now loaded when first used, not when any part of
#    the package is.
# ============================================================================
"""The Eye. Its names load when first used, so a small part of the package does not load all of it."""
from __future__ import annotations

import importlib

# Intention: which module holds each name the package offers.
_WHERE = {"Eye": ".eye", "Seen": ".eye", "Heads": ".heads", "Metadata": ".heads", "Origin": ".heads",
          "Shape": ".heads", "Taken": ".heads"}

__all__ = ["Eye", "Heads", "Metadata", "Origin", "Seen", "Shape", "Taken"]


def __getattr__(name: str):
    """Intention: a name the package offers, loaded from its module the first time it is asked for."""
    where = _WHERE.get(name)
    if where is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(where, __name__), name)
    globals()[name] = value
    return value
