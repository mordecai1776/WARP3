# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_every_module_imports.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_every_module_imports.py
#  Used by   : pytest.
#  Uses      : importlib, pkgutil; every module in spot/.
#  Description:
#    THE ROT TRIPWIRE. A module that nothing imports can go broken and stay
#    broken silently — its names never resolve, so the undefined-name tripwire
#    (which only reads syntax) passes and the test suite passes, while the file
#    sits in spot/ looking live.
#
#    This is not hypothetical: spot/search.py imported `model_config` from
#    spot.battery long after battery.py stopped exporting it. Fifteen tests
#    passed the whole time. It was retired to _retired_code/ on 2026-07-25.
#
#    So: EVERY module under spot/ must import. A module too broken to import
#    is either fixed or moved to _retired_code/ — it does not get to sit in the
#    live package. torch-dependent modules are exempt only where torch is
#    genuinely absent (the sandbox), never where it is installed.
#  User intention (Andrew): clean — nothing dead left lying in the live tree.
# ============================================================================
from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULES = sorted(m.name for m in pkgutil.iter_modules([str(ROOT / "spot")]))


def test_there_are_modules_to_check():
    """Guard the guard: an empty list would make this test vacuously pass."""
    assert len(MODULES) > 5, MODULES


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    try:
        importlib.import_module(f"spot.{name}")
    except ImportError as exc:
        # torch is a real dependency of the run; absent only in the sandbox.
        if "torch" in repr(exc):
            pytest.skip(f"spot.{name} needs torch, which is not installed here")
        raise
