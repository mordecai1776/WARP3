# WARP3/warp2/train/tests/test_a_busy_training_child_is_not_silent.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_a_busy_training_child_is_not_silent.py
#  Used by   : pytest (and the plain runner on the Linux VM — no pytest import,
#              no torch needed).
#  Uses      : warp2/train/speaking.py (Speaking), warp2/record/children.py
#              (run_watched), warp2/train/runner.py (said_tail),
#              warp2/train/finetune.py (source only).
#  Description:
#    2026-10-17: training round 39 taught 5161 steps, then started the cluster
#    expansion (which prints nothing) and was killed 300 s later as silent;
#    the record kept only "training child: timed_out". These tests say: long
#    work wrapped in Speaking keeps a child alive under a short silence bound,
#    the same work without it is killed, the trainer wraps the expansion, and
#    a round that did not finish keeps the last lines its child said.
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

from warp2.record.children import run_watched

ROOT = Path(__file__).resolve().parents[3]

_BUSY = """
import sys, time
sys.path.insert(0, {root!r})
{imports}
print("WARP3_TRAIN_BEGIN", flush=True)
{wrap}
print("WARP3_TRAIN_STEP done", flush=True)
"""


def _child(wrapped: bool) -> list[str]:
    """Intention: a child that says it began, then is quiet for 2.5 s of work, with or without Speaking around it."""
    if wrapped:
        imports = "from warp2.train.speaking import Speaking"
        wrap = "with Speaking('cluster_expansion', every=0.2):\n    time.sleep(2.5)"
    else:
        imports, wrap = "", "time.sleep(2.5)"
    return [sys.executable, "-c", _BUSY.format(root=str(ROOT), imports=imports, wrap=wrap)]


def test_quiet_work_without_speaking_is_read_as_silent():
    """Intention: the failure as it happened — quiet work past the bound is killed."""
    done = run_watched(_child(False), seconds=30.0, quiet_seconds=1.0)
    assert done["how"] == "timed_out"


def test_quiet_work_inside_speaking_finishes():
    """Intention: the same work, speaking, runs to its end and says what it was."""
    done = run_watched(_child(True), seconds=30.0, quiet_seconds=1.0)
    assert done["how"] == "finished", done
    assert "WARP3_TRAIN_BUSY what=cluster_expansion" in done["said"]


def test_the_trainer_wraps_the_cluster_expansion():
    """Intention: finetune.py runs the expansion inside Speaking and notes its start and end."""
    text = (ROOT / "warp2" / "train" / "finetune.py").read_text(encoding="utf-8")
    assert 'with Speaking("cluster_expansion")' in text
    assert 'told.say("cluster_began"' in text and 'told.say("cluster_ended"' in text


def test_a_round_that_did_not_finish_keeps_what_its_child_said():
    """Intention: the last non-empty lines are kept, in order, each cut short."""
    from warp2.train.runner import said_tail
    said = "\n".join([f"line {i}" for i in range(20)] + ["", "x" * 500])
    tail = said_tail(said, lines=3)
    assert tail == ["line 18", "line 19", "x" * 300]
    text = (ROOT / "warp2" / "train" / "runner.py").read_text(encoding="utf-8")
    assert 'result["said_tail"] = said_tail(' in text
