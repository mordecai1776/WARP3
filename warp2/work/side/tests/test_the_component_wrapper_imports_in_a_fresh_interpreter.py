# WARP3/warp2/work/side/tests/test_the_component_wrapper_imports_in_a_fresh_interpreter.py
#
#  Pathway   : WARP3/warp2/work/side/tests/test_the_component_wrapper_imports_in_a_fresh_interpreter.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/components.py (ComponentSearchInChild); stdlib pickle, subprocess, sys, pathlib.
# Description: a fresh interpreter can import the side wrapper while unpickling a child body, without opening the Eye.
# User intention: Andrew's hourly worker direction: repair observed defects, preserve active work and validate focused fixes.
"""Keep the Windows child import regression outside the separately deployed component feature tests."""
import pickle
import subprocess
import sys
from pathlib import Path


def test_the_component_child_imports_in_a_fresh_interpreter(tmp_path):
    """Intention: catch the capability-module copy that made every isolated Eye child exit before its target began."""
    from warp2.work.side.components import ComponentSearchInChild
    body = ComponentSearchInChild(tmp_path, tmp_path, "task: t: Dress")
    code = "import pickle, sys; body = pickle.loads(sys.stdin.buffer.read()); print(type(body).__name__)"
    result = subprocess.run([sys.executable, "-B", "-c", code], input=pickle.dumps(body),
                            capture_output=True, timeout=60, cwd=Path(__file__).resolve().parents[4])
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    assert result.stdout.strip() == b"ComponentSearchInChild"
