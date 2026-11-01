# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_no_undefined_names.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_no_undefined_names.py
#  Used by   : pytest (the project's guard suite).
#  Uses      : pyflakes (required); (stdlib) pathlib, subprocess, sys.
#  Description:
#    THE TRIPWIRE for undefined names. A missing import is invisible to both
#    `py_compile` and `import module` — the module compiles and imports fine
#    and only explodes when the offending LINE is finally reached, which for a
#    long sweep can be minutes in or (worse) inside a try/except that swallows
#    it and silently kills a whole measurement. This test reaches every line
#    statically, so the failure surfaces at test time instead of run time.
#  User intention (Andrew 2026-07-24):
#    "I ran it and it threw an error as soon as I could see it." — np.stack was
#    used in battery.py with numpy never imported, and read_outputs /
#    labels_definable were used unimported inside a try/except, which had been
#    silently killing the label-definability result outright. Both were the
#    same invisible-to-import defect, so the check itself became structural.
# ============================================================================
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_undefined_names():
    """No module may reference a name it never imported or defined."""
    try:
        import pyflakes  # noqa: F401
    except ImportError as exc:
        raise AssertionError(
            "pyflakes is required: run `py -3.11 -m pip install pyflakes`"
        ) from exc

    targets = sorted(str(p) for p in (ROOT / "spot").glob("*.py"))
    targets += sorted(str(p) for p in (ROOT / "tests").glob("*.py"))
    proc = subprocess.run([sys.executable, "-m", "pyflakes", *targets],
                          capture_output=True, text=True)
    # Only undefined names are fatal here. Unused imports are style, not a
    # crash, and this guard must not become a reason to ignore the suite.
    fatal = [ln for ln in (proc.stdout + proc.stderr).splitlines()
             if "undefined name" in ln]
    assert not fatal, ("undefined names — these WILL crash at run time:\n  "
                       + "\n  ".join(fatal))
