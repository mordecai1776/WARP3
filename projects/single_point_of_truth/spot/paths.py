# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/paths.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/paths.py
#  Used by   : deep.py, train.py, run_all.py, gui.py, report.py, tests.
#  Uses      : (stdlib) os, pathlib.
#  Description:
#    WHERE RUN STATE LIVES — one resolver, so code and state never share a
#    directory and nothing writes into OneDrive during a run.
#
#    WHY. The project tree sits on OneDrive. This run creates 80 directories at
#    once and then writes a checkpoint, a metrics line and a viz snapshot into
#    each of them, every rung, for days. On 2026-07-26 the first cell finished
#    in 55.5 s and then nothing was written for over three minutes; scene cost
#    was measured identical across all five solids, so the pause was not the
#    work. OneDrive has already caused this class of failure in this tree twice
#    — new-directory corruption (ERROR 267 / WinError 87), which is why
#    APEX_LOCK_DIR exists, and stale truncated reads through the mount.
#
#    So run state goes to LOCAL disk by default. The code stays where Andrew
#    keeps it; only the churn moves. The resolved path is printed at startup so
#    it is never a mystery where the numbers went.
#
#    ORDER: $SPOT_RUN_DIR, then %LOCALAPPDATA%, then the project tree. The last
#    is the fallback for a machine with neither, and it is the old behaviour,
#    so nothing breaks — it just goes back to being slow on OneDrive.
#  User intention (Andrew, standing): clean — "no data in programs will be left
#    to interfere with new data", and code and state never share a directory.
# ============================================================================
from __future__ import annotations

import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def resolve_run_dir(create: bool = True) -> Path:
    """The directory all run state is written under."""
    env = os.environ.get("SPOT_RUN_DIR", "").strip()
    if env:
        p = Path(env)
    else:
        local = os.environ.get("LOCALAPPDATA", "").strip()
        p = (Path(local) / "BEHEMOTH_EYE" / "SPOT" / "runs" if local
             else PROJECT / "runs")
    if create:
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError:
            # A machine that cannot make the local path still has to run.
            p = PROJECT / "runs"
            p.mkdir(parents=True, exist_ok=True)
    return p


def deep_dir(create: bool = True) -> Path:
    p = resolve_run_dir(create) / "deep"
    if create:
        p.mkdir(parents=True, exist_ok=True)
    return p


def mirror_dir(create: bool = True) -> Path:
    """A READABLE COPY, inside the project tree.

    Moving run state to local disk fixed the churn and broke something else:
    the project folder is the only thing anyone outside this machine can read,
    so the run became invisible the moment it started. That is not a trade
    worth making silently.

    So the CHURN stays local — 80 checkpoint files rewritten every rung, the
    per-cell metrics, the viz snapshots — and a SUMMARY is mirrored here: the
    rung report and a rendered REPORT.txt, two files, written once per rung.
    Two writes per rung is nothing; 80 directories rewritten continuously for
    days is what had to leave.
    """
    # IF THE RUN DIRECTORY WAS REDIRECTED, THE MIRROR FOLLOWS IT.
    #
    # The mirror used to be hardcoded to the project tree, so a run pointed
    # somewhere else by $SPOT_RUN_DIR still wrote its summary into the project's
    # runs/ — and on 2026-07-26 that meant sandbox test runs appended their toy
    # sessions into the live report, where they were read as the real run. A
    # mirror exists to make ONE run readable; two runs sharing one is worse than
    # no mirror at all.
    if os.environ.get("SPOT_RUN_DIR", "").strip():
        p = resolve_run_dir(create) / "mirror"
    else:
        p = PROJECT / "runs"
    if create:
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError:
            return resolve_run_dir(create)
    return p


def rung_report(create: bool = False) -> Path:
    return deep_dir(create) / "rung_report.jsonl"
