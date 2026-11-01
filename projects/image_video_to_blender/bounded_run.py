# WARP2/projects/image_video_to_blender/bounded_run.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/bounded_run.py
#  Used by   : blender_training_bridge.py (BlenderTrainingBridge.render_scenes).
#  Uses      : stdlib os, signal, subprocess, sys, tempfile, time.
#  Description:
#    Runs an outside program (Blender) for at most the time it was given, and
#    when that time is up ends the program AND everything it started. Its
#    output goes to a file, not a pipe, so nothing left holding a pipe can
#    keep the warp waiting after the kill.
#  User intention (Andrew): long waits for a possible failure are not
#    acceptable. Found 2026-10-09: the warp sat about 10 hours inside one
#    Blender render; `subprocess.run(..., timeout=)` with captured output can
#    hang after the kill while another process still holds the pipe
#    (cpython issue #82388).
# ============================================================================
"""Run a program for a bounded time, and end its whole process tree when the time is up."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time

# Intention: how long to wait for the tree to be gone after it is told to end
# — the kill is immediate, this only lets the system take the processes away.
SETTLE_SECONDS = 10.0


def _flags() -> dict:
    """Intention: the program in a process group of its own, with no console window on Windows."""
    if sys.platform == "win32":
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        group = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        return {"creationflags": no_window | group}
    return {"start_new_session": True}


def end_tree(proc: subprocess.Popen) -> None:
    """End the program and every process under it.

    Intention: on Windows `taskkill /T /F` takes the whole tree; elsewhere the
    whole process group is killed. Ending only the direct child is what left
    the warp waiting.
    """
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                       check=False)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
    try:
        proc.wait(timeout=SETTLE_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()


def run_bounded(command: list, seconds: float) -> tuple:
    """Run a command for at most `seconds`; returns (what it said, whether it ran out of time).

    Intention: output to a temporary file read after the end, so the wait is
    on the process alone and the time limit always holds.
    """
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as out:
        proc = subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT, **_flags())
        timed_out = False
        try:
            proc.wait(timeout=max(0.0, float(seconds)))
        except subprocess.TimeoutExpired:
            timed_out = True
            end_tree(proc)
        out.seek(0)
        return out.read(), timed_out
