# WARP3/projects/pop_growth_lab/lab/rules/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/rules/__init__.py
#  Used by   : lab/long_run.py, tests.
#  Uses      : lab/rules/base.py (Rule); stdlib importlib, pkgutil.
#  Description:
#    EVERY RULE, FOUND BY ITSELF: each class of Rule with a name in this folder; a new file is all it takes.
#  User intention (Andrew, 2026-11-27 13:11): "all of it".
# ============================================================================
"""Every rule in this folder, by name."""
from __future__ import annotations

import importlib
import pkgutil

from .base import Rule


def every_rule() -> dict:
    """Intention: {name: a rule class} - the line to beat first, then today's, then the rest by name."""
    found = {}
    for module in pkgutil.iter_modules(__path__):
        loaded = importlib.import_module(f"{__name__}.{module.name}")
        for thing in vars(loaded).values():
            if isinstance(thing, type) and issubclass(thing, Rule) and thing.name and thing.__module__ == loaded.__name__:
                found[thing.name] = thing
    first = ("nothing_changed", "the_eyes_own")
    return dict(sorted(found.items(), key=lambda kv: (first.index(kv[0]) if kv[0] in first else len(first), kv[0])))
