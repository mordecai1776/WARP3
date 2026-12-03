# WARP3/warp2/work/tests/test_the_memory_floor_does_not_load_the_eye.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_memory_floor_does_not_load_the_eye.py
#  Used by   : pytest.
#  Uses      : warp2/work/background_room.py, projects/behemoth_eye/eye/__init__.py.
#  Description:
#    The memory floor needs one small part of the Eye (save_pace). Measured
#    2026-11-09: asking for it loaded the whole Eye and torch - 8 s and a few
#    hundred MB in the window. Now the Eye's names load only when first used:
#    the floor loads no torch, and the Eye's names still work when asked for.
#  User intention (Andrew, 2026-11-09 16:19): "get the health part working
#    again ... look for more things to make the warp run leaner."
#    (BUILD_LOG 1480.)
# ============================================================================
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(code: str) -> str:
    """Intention: a fresh process, so nothing loaded by other tests counts."""
    done = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-800:]
    return done.stdout.strip()


def test_the_floor_loads_no_torch():
    """Intention: the window's memory floor reads the machine without loading the Eye."""
    said = _run("import sys; import warp2.work.background_room; import warp2.work.memory_gate; "
                "print('torch' in sys.modules, 'projects.behemoth_eye.eye.eye' in sys.modules)")
    assert said == "False False"
    print("\n  [OK] the memory floor loads neither torch nor the Eye")


def test_the_eyes_names_still_load_when_asked_for():
    """Intention: `from ...eye import Eye` works as before; a name it does not offer still says so."""
    said = _run("import projects.behemoth_eye.eye as e; from projects.behemoth_eye.eye import Eye, Taken; "
                "print(Eye.__name__, Taken.__name__, hasattr(e, 'nothing_here'))")
    assert said == "Eye Taken False"
