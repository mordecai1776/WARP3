# WARP3/projects/pop_growth_lab/lab/ways/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/__init__.py
#  Used by   : lab/run.py, tests.
#  Uses      : lab/ways/base.py (Way); stdlib importlib, pkgutil.
#  Description:
#    EVERY WAY, FOUND BY ITSELF. Each file in this folder that holds a class of Way with a name is an idea to
#    try; putting a new file here is all it takes to add one.
#  User intention (Andrew, 2026-11-27 00:50): "test as many ideas as we can".
# ============================================================================
"""Every idea in this folder, by name."""
from __future__ import annotations

import importlib
import pkgutil

from .base import Way


def every_way() -> dict:
    """Intention: {name: a way} for every Way with a name in this folder; today's way first."""
    found = {}
    for module in pkgutil.iter_modules(__path__):
        loaded = importlib.import_module(f"{__name__}.{module.name}")
        for thing in vars(loaded).values():
            if isinstance(thing, type) and issubclass(thing, Way) and thing.name and thing.__module__ == loaded.__name__:
                found[thing.name] = thing()
    return dict(sorted(found.items(), key=lambda kv: (kv[0] != "as_now", kv[0])))
