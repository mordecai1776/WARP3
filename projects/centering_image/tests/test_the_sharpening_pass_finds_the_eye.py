# WARP3/projects/centering_image/tests/test_the_sharpening_pass_finds_the_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_the_sharpening_pass_finds_the_eye.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/centering_image/action_population.py (ActionPopulation),
#              projects/centering_image/visual_operations.py; stdlib subprocess.
#  Description:
#    The sharpening pass after each picture loads and runs with the search
#    path a watcher restart gives the warp (the tree, centering_image and
#    behemoth_eye folders — not projects/), where `behemoth_eye` alone is not
#    a name Python can find.
#  User intention (Andrew, 2026-10-16): "Go on and do so" — fix the pass that
#    failed quietly on every picture the warp made.
# ============================================================================
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

RUN = """
import numpy as np
from PIL import Image
from projects.centering_image.action_population import ActionPopulation
from projects.centering_image.visual_operations import VisualOperationsAnalyzer
picture = Image.fromarray((np.random.default_rng(0).random((32, 32, 3)) * 255).astype("uint8"))
v_ops = VisualOperationsAnalyzer.analyze(picture, "cat")
pop = ActionPopulation()
targets = pop.determine_action_targets(v_ops)
steps = [{"action": k, "choice": v} for k, v in targets.items()]
made = pop.execute_visual_actions(picture, steps, visual_ops=v_ops)
print("made", made.size)
"""


def test_the_pass_runs_with_the_path_a_restart_gives():
    """Intention: the same three folders windows.py hands a headless restart; `behemoth_eye` alone cannot be found there."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(str(p) for p in (ROOT, ROOT / "projects" / "centering_image",
                                                         ROOT / "projects" / "behemoth_eye"))
    done = subprocess.run([sys.executable, "-B", "-c", RUN], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "made (32, 32)" in done.stdout
