# WARP2/warp2/tests/test_every_runtime_module_imports.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tests/test_every_runtime_module_imports.py
#  Used by   : pytest, the full WARP2 suite.
#  Uses      : every non-test module under warp2; stdlib importlib and pkgutil.
#  Description:
#    The component tree is wired at its first boundary when every runtime
#    module can be imported. This catches stale paths, missing dependencies,
#    circular imports and renamed entry points before a live lane reaches them.
#  User intention (Andrew): "make sure all of the parts of the warp are
#    working" — a part that cannot load cannot be working.
# ============================================================================
"""Import smoke coverage for every WARP2 runtime component."""
from __future__ import annotations

import importlib
import pkgutil

import warp2


def test_every_non_test_warp2_module_imports():
    """Every runtime component has a loadable Python boundary."""
    failures = []
    modules = []
    for found in pkgutil.walk_packages(warp2.__path__, warp2.__name__ + "."):
        name = found.name
        if ".tests" in name:
            continue
        modules.append(name)
        try:
            importlib.import_module(name)
        except Exception as exc:  # report every broken component together
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
    assert not failures, "runtime modules failed to import:\n" + "\n".join(failures)
    assert len(modules) >= 500, f"component discovery unexpectedly found only {len(modules)} modules"
