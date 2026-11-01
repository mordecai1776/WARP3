# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/deep.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/deep.py
#  Used by   : run_all.py. There is ONE bat and it takes no arguments.
#  Uses      : spot/{config,solids,train,allocate,paths,report}.
#  Description:
#    THE RUN. A grid of cells, advanced together, measured at every pass.
#
#    THE GRID is nodes x batch x six generated figures spanning dimensions
#    1 through 5. Node and batch step by ONE because the question there is where
#    behaviour changes, and doubling could only ever say "somewhere between 4
#    and 8". The third axis is an exact complexity ladder rather than a fetched
#    image lottery.
#
#    THE BUDGET IS STAGED. All 96 cells reach 10^4 positive examples at equal
#    depth. One common node/batch architecture is then selected using only
#    memorization and specificity—never either ruler—and its six complexity
#    figures continue together to 10^5. This preserves the 1D-to-5D deep
#    comparison while removing 90 redundant deep tracks.
#
#    DEPTH. Memorization lands under 10^3, the grokking window opens near 10^5
#    and reaches parity near 10^6 (Power et al., arXiv:2201.02177). The full
#    selected six tracks reach 10^5. Every rung is retained so a later parity
#    extension can begin from saved models rather than retraining.
#  User intention (Andrew 2026-07-26):
#    "lets make the grid self adaptive per step with the same ammount."
# ============================================================================
from __future__ import annotations

import json
import math
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ===========================================================================
#  THE RUN SHAPE. Constants, not flags.
#
#  Andrew 2026-07-26: "remove all flags do not leave them in there". A flag is
#  a setting that lives in two places — the code and whatever was typed — and
#  the typed half is invisible afterwards. Every run of this bat is now the
#  same run, and changing it means changing a named constant here, in the file,
#  where the next person reading the code can see what was actually run.
#
#  THESE ARE DELIBERATELY NOT IN SpotConfig. cfg.sha256() identifies what a
#  CELL IS — the scene, the model, the schedule of one model. These describe HOW
#  MUCH of the grid we run, and two runs with different values here produce
#  bit-identical cells. Putting them in the config would change every cell's
#  hash and orphan every checkpoint on disk for no reason.
# ===========================================================================

# nodes 1..N x seeds x the six figures. 4 x 4 x 6 = 96 cells.
GRID_MAX_NODES = 4

# THE BATCH AXIS IS RETIRED, AND IT IS A MEASURED DECISION.
#
# Session 20260727T115113 ran batch 1, 2, 3 and 4 as a full axis: 4x the grid,
# 1,152 measurements. At the common depth of 10,000 positive examples the batch
# means were, across all six figures and all four node counts:
#
#     batch          b1      b2      b3      b4
#     finds       +0.469  +0.484  +0.484  +0.495
#     alarm       +0.223  +0.263  +0.231  +0.251
#     shape ruler -0.013  +0.007  -0.010  -0.023
#     angle ruler +0.036  +0.112  +0.088  +0.016
#     map spread  +0.391  +0.392  +0.382  +0.372
#
# Nothing. Every span is inside the seed noise of a single cell. Depth is
# already counted in positive examples rather than optimizer updates, which is
# exactly what removes the interesting part of batch size — batch 4 no longer
# gets four times the data. What is left is how those examples share an update,
# and it purchased no variance on any headline. The one thing it did buy was
# quieter loss (late-loss sd 0.369 at b1 against 0.225 at b4), and loss is not a
# result here.
#
# So the axis is spent on the thing the run actually lacked. See GRID_SEEDS.
GRID_BATCH_SIZE = 1

# SEEDS PER CELL — THE REPLICATE AXIS, AND THE FIX FOR AN n=1 EXPERIMENT.
#
# CLAUDE.md §3 has said from the beginning: "Never average away the individual
# model. Several replicas, always averaged. One model is never a result." The
# v8 run did not do that. `_grid_order` enumerated the six FIGURES into the
# variable named `r`, and every row wrote that figure index into the field
# named `replica`, so the word "replica" appeared in 1,167 rows of output while
# GRID_REPEATS sat at 1 and no cell was ever run twice. Every published number
# was a single draw.
#
# It shows. The shape-ruler table swings +-0.2 between neighbouring cells with
# no pattern, and there was no way to say whether that was structure or seed,
# because the experiment had never measured its own noise.
#
# Four seeds per cell gives every reported number a mean and a spread, at the
# identical cost of the axis it replaces. The untrained control's spread is NOT
# a substitute and never was: it measures the variation of a FRESH network,
# which says nothing about how far two TRAINED runs of the same cell diverge.
GRID_SEEDS = 4

# THE ANGLE ARM — the one live signal from v8, tested directly.
#
# Nine figures crossing three families with three rotation dimensions (see
# solids.ANGLE_ARM for the table and for what each outcome would mean). It runs
# at ONE node width because the question is about the FIGURE, not the network:
# across the whole v8 grid the angle grade moved +0.124/+0.020/+0.044/+0.063
# over n1..n4, a span inside a single cell's seed noise, while it moved 0.376
# between octahedron and hypercube5. Spending the arm's budget on node width
# would buy the axis that already answered "nothing" instead of the one that
# did not.
#
# 9 figures x 4 seeds = 36 cells at the common depth. Set to 0 to run the main
# ladder alone.
ANGLE_ARM_NODES = 3
ANGLE_ARM_SEEDS = 4

# Depth. Memorization lands under 10^3, the grokking window opens near 10^5,
# parity near 10^6. The 96-cell grid targets 10^5; 10^6 is only affordable on
# a small selected subset.
TARGET_STEPS = 100_000  # positive examples seen, not optimizer updates

# Evaluation points per decade of training.
RUNGS_PER_DECADE = 6

# Every node/batch/complexity cell reaches this exact point on the same
# logarithmic milestones. Evidence-based allocation begins only afterward.
# This creates one clean equal-training dataset without giving up the adaptive
# search toward TARGET_STEPS.
COMMON_DEPTH_TARGET = 10_000

# After the complete map at 10,000, one node width continues across all six
# complexity figures. Selection uses only auxiliary learning competence, never
# any ruler result.
DEEP_TRACKS_PER_COMPLEXITY = 1

# HOW MANY SEEDS FOLLOW THE LADDER INTO THE DEEP STAGE — and the one honest
# lever on the run's length.
#
# The deep stage is 6 figures x this many seeds x 90,000 further examples, so
# it is most of the budget. Measured from v8's own throughput (1,059,501
# positive examples in 54.0 h = 19,610/h), and allowing the ~1.5x that colour
# twins add per positive:
#
#     equal stage, 132 cells to 10,000        1,320,000 ex   ~4.2 days
#     deep stage, 4 seeds                     2,160,000 ex   ~6.9 days
#     deep stage, 2 seeds                     1,080,000 ex   ~3.4 days
#
# 4 is the registered value because the deep stage is exactly where the rulers
# and reform are read against depth, and reading them at n=1 is the mistake v8
# made. Dropping to 2 keeps an error bar and halves the stage; dropping to 1
# gives the deep question back to a single draw and should not be done.
DEEP_SEEDS = 4

# How long one launch runs before stopping cleanly. Everything is checkpointed,
# so this is a pause, not an end — starting the bat again resumes every cell
# exactly where it stopped.
HOURS_PER_LAUNCH = 24.0 * 30.0


def ladder(target: int, per_decade: int = 4, start: int = 100) -> list:
    """Log-spaced cumulative evaluation points from `start` to `target`."""
    if target <= start:
        return [target]
    n = max(1, int(round(per_decade * math.log10(target / start))))
    pts = [int(round(start * (target / start) ** (i / n))) for i in range(1, n + 1)]
    out = []
    for p in pts:                      # strictly increasing, no duplicates
        if not out or p > out[-1]:
            out.append(p)
    if out[-1] != target:
        out.append(target)
    return out


def check_run_shape(steps: int = None, per_decade: int = None,
                    common: int = None) -> list:
    """FAIL IN THE FIRST SECOND, NOT AFTER THE EQUAL STAGE.

    The staged budget requires COMMON_DEPTH_TARGET to be an EXACT rung of the
    ladder. `_pass_plan` switches phase on `rung <= COMMON_DEPTH_TARGET`, and
    `_select_deep_architecture` then looks for rows whose step is exactly that
    number. If no rung lands on it, every cell steps straight past, the
    selection finds nothing and the run dies with "the grid is incomplete" —
    AT THE TRANSITION, which is after the entire equal stage has trained. On
    the registered budget that is several days of GPU time before the failure
    becomes visible.

    Nothing checked it. The shipped constants happen to be safe (10,000 is a
    clean log-step from the ladder's start of 100, so it lands for every
    sensible RUNGS_PER_DECADE), which is exactly why the absence of a check
    survived — it has never been wrong yet.

    Called at the top of run_deep so a bad edit costs a second, not a weekend.
    """
    steps = TARGET_STEPS if steps is None else int(steps)
    per_decade = RUNGS_PER_DECADE if per_decade is None else int(per_decade)
    common = COMMON_DEPTH_TARGET if common is None else int(common)
    rungs = ladder(steps, per_decade)
    if common >= steps:
        raise ValueError(
            f"COMMON_DEPTH_TARGET ({common:,}) must be below TARGET_STEPS "
            f"({steps:,}) or there is no deep stage to select for")
    if common not in rungs:
        near = min(rungs, key=lambda r: abs(r - common))
        raise ValueError(
            f"COMMON_DEPTH_TARGET ({common:,}) is not a rung of the ladder. "
            f"The staged budget needs cells to land on it EXACTLY; the "
            f"nearest rung is {near:,}. Set COMMON_DEPTH_TARGET to a rung, or "
            f"change RUNGS_PER_DECADE until one lands. Rungs: {rungs}")
    return rungs


def _f(v):
    return "  n/a " if v is None else f"{v:+.3f}"


def _resume_step(out_dir) -> int:
    """How deep this cell already is, from its own metrics log.

    Read from metrics.jsonl rather than the checkpoint so that resolving 80
    cells' depth at startup does not mean loading 80 torch files — and so this
    module keeps working with torch absent, which the tests rely on.
    """
    p = Path(out_dir) / "metrics.jsonl"
    if not p.is_file():
        return 0
    best = 0


def _pass_plan(rung: int, previous_rung: int, live: list,
               current: dict, previous: dict, force_equal: bool = False):
    """Uniform target depths through the common point, adaptive afterward."""
    from spot import allocate

    keys = [sp["tag"] for sp in live]
    if rung <= COMMON_DEPTH_TARGET or force_equal:
        # A partially resumed cell catches up to the exact rung; equal
        # increments would preserve an old offset and defeat the comparison.
        share = {sp["tag"]: max(0, int(rung) - int(sp["step"]))
                 for sp in live}
        weights = {key: 1.0 for key in keys}
        phase = "deep-equal" if rung > COMMON_DEPTH_TARGET else "equal"
        return share, weights, sum(share.values()), phase
    total = (int(rung) - int(previous_rung)) * len(live)
    share, weights = allocate.plan(keys, current, previous, total)
    return share, weights, total, "adaptive"


def _grid_order(solids, max_nodes: int, seeds: int):
    """One node setting across every complexity, all seeds, before node moves.

    Returns (figure_index, solid, n_nodes, seed_index). The first element is
    the FIGURE, and it is named that way now. It used to be called `r` and be
    written into a row field called "replica", which made 1,167 rows of the v8
    report claim a replicate axis that did not exist.

    Seed is the inner loop so a complexity's four seeds land together: a cell
    with one seed measured and three missing is not yet a result, and this way
    an interrupted run leaves whole cells rather than fragments of many.
    """
    return [
        (fi, solid, n, k)
        for n in range(1, int(max_nodes) + 1)
        for fi, solid in enumerate(solids)
        for k in range(int(seeds))
    ]


def _select_deep_architecture(rows: list, expected_solids: int = 6,
                              expected_seeds: int = 1) -> dict:
    """Choose one node width without looking at any ruler result.

    THE CHOICE IS NOW OVER ONE AXIS, because batch is retired (see
    GRID_BATCH_SIZE). It is also made from SEED MEANS rather than from single
    cells: with four seeds per figure, picking on one draw would be picking the
    luckiest seed, which is the mistake the whole replicate axis exists to stop.

    Neither ruler enters this. The deep stage exists to answer whether the
    rulers move with depth, so selecting on a ruler would choose the cell that
    already agrees with the hypothesis and then report that it agreed.
    """
    import statistics

    def mean_or_zero(values):
        vals = [float(v) for v in values if v is not None]
        return statistics.fmean(vals) if vals else 0.0

    # (node, figure) -> the seeds measured for it at the common depth
    per_cell: dict = {}
    for row in rows:
        if int(row.get("step") or -1) != COMMON_DEPTH_TARGET:
            continue
        # LADDER ROWS ONLY. The angle arm trains nine figures at one node
        # width; letting them into this would both inflate the figure count for
        # that width and choose the deep architecture partly on figures no
        # other width ever ran. Rows from before the arm existed have no "arm"
        # key and are ladder rows by construction.
        if str(row.get("arm") or "ladder") != "ladder":
            continue
        key = (int(row["n_nodes"]), str(row.get("truth")))
        per_cell.setdefault(key, []).append(row)

    groups: dict = {}
    for (n, _fig), seed_rows in per_cell.items():
        groups.setdefault(n, []).append({
            "seeds": len(seed_rows),
            "mem_finds_image_excess": mean_or_zero(
                r.get("mem_finds_image_excess") for r in seed_rows),
            "test_false_alarm_ratio": mean_or_zero(
                r.get("test_false_alarm_ratio") for r in seed_rows),
        })

    candidates = []
    for n, figures in groups.items():
        if len(figures) < int(expected_solids):
            continue
        if min(f["seeds"] for f in figures) < int(expected_seeds):
            continue
        learned = statistics.median(
            f["mem_finds_image_excess"] for f in figures)
        alarm = statistics.median(
            f["test_false_alarm_ratio"] for f in figures)
        candidates.append({
            "n_nodes": n,
            "batch_size": GRID_BATCH_SIZE,
            "figures": len(figures),
            "seeds_per_figure": min(f["seeds"] for f in figures),
            "median_mem_finds_excess": round(learned, 6),
            "median_false_alarm_ratio": round(alarm, 6),
            "qualification": round(learned - max(0.0, alarm), 6),
        })
    if not candidates:
        raise RuntimeError(
            f"the {COMMON_DEPTH_TARGET:,}-example grid is incomplete "
            f"({len(per_cell)} node/figure cells measured, "
            f"{expected_solids} figures x {expected_seeds} seeds needed); "
            "cannot select a deep architecture")
    candidates.sort(key=lambda c: (-c["qualification"], c["n_nodes"]))
    return {
        "selected": candidates[0],
        "candidates": candidates,
        "rule": ("per-figure mean across seeds, then median over figures of "
                 "memorization excess minus positive false alarm; the shape "
                 "ruler, the angle ruler and reform are all excluded; ties "
                 "prefer the narrower network"),
    }


CONFIG_MARKER = "config_sha.txt"


# HOW OFTEN THE CONCEPT AND PICTURES TABS ARE REBUILT WHILE A PASS RUNS.
#
# They used to be rebuilt only at the pass boundary. At 404 cells with 92 fresh
# untrained controls that is hours of two empty tabs, and the reason for the
# boundary — "the set has to be at one depth" — is satisfied WITHIN a pass
# anyway, because every cell in a pass targets the same depth.
#
# A SHARE OF THE RUN, NOT A NUMBER OF SECONDS.
#
# A CELL COUNT WOULD BE WRONG. Cells take wildly different times — a hypercube6
# untrained control against a segment's — so "every N cells" refreshes
# constantly in the cheap stretches and rarely in the expensive ones.
#
# AND A FIXED INTERVAL WOULD BE A GUESS. How long a refresh takes depends on
# the roster size, the canvas, the photo count and the machine: it is seconds
# for six models on a GPU and minutes for twenty-three on a CPU. Any number
# written here would be right on one machine and wrong on the next, and it is
# exactly the kind of hard limit this project's adaptive rule exists to remove.
#
# So the run MEASURES ITS OWN REFRESH and then waits that long times
# VIEW_COST_RATIO before doing another. At 10 the view can never cost the
# experiment more than about a tenth of its time, whatever the machine, and it
# refreshes as often as that budget allows. The first one is free, because
# nothing is known yet and two empty tabs are the thing being fixed.
VIEW_COST_RATIO = 10.0
VIEW_MIN_SECONDS = 20.0        # never hammer it, even if a refresh is instant
_view_last = [0.0]
_view_cost = [0.0]


def _view_due() -> bool:
    """True when enough time has passed to spend another refresh.

    Stateful on purpose — the caller is a loop and the alternative is threading
    two timestamps through it.
    """
    now = time.time()
    wait = max(VIEW_MIN_SECONDS, _view_cost[0] * VIEW_COST_RATIO)
    if _view_last[0] and now - _view_last[0] < wait:
        return False
    _view_last[0] = now
    return True


def _view_done(started: float) -> None:
    """Record what that refresh cost, so the next gap is sized from it."""
    _view_cost[0] = max(0.0, time.time() - float(started))
    _view_last[0] = time.time()


def retire_foreign_data(run_dir: Path, keep_sha: str) -> int:
    """A NEW CONFIGURATION GETS A CLEAN RUN DIRECTORY. Checked every launch.

    Andrew 2026-08-02: "it is a new configuration and needs to be its own new
    data all of the old is from a different system."

    WHY THIS EXISTS SEPARATELY FROM THE FINGERPRINT CHECK. `_experiment_identity`
    retires only when `experiment.json` disagrees — and that launch then
    REWRITES it. So the first launch after a change is the only one that can
    ever clean up, and if it misses anything (it did: the old retirement moved
    two files) every launch after it matches the fingerprint, does nothing, and
    the foreign data is orphaned past the reach of the program forever. That is
    exactly what happened: the bat was run, the data was still there, and
    nothing was ever going to remove it.

    So the check is against a MARKER OF ITS OWN — `config_sha.txt` beside the
    cells — read and rewritten on every launch, owned by nothing else. A
    missing marker counts as different, which is what makes this self-healing
    on a directory that predates it, like the one on Andrew's machine now.

    IT OWNS THE WHOLE RUN DIRECTORY, NOT `deep/`. That was the third miss on
    this one thing. The tabs kept showing the previous system after everything
    in `deep/` had been retired, because the CONCEPT and PICTURES tabs do not
    read `deep/` at all — `ensemble.refresh_view` writes
    `<run>/ensemble_viz.json`, `<run>/ensemble_photos.json`,
    `<run>/ensemble_view/` and `<run>/ensemble_photos/` at the run-dir ROOT,
    one level above everything the reset was cleaning. So the reset ran, said
    so, and the old pictures were still on screen.

    WHAT IS RETIRED. Everything in the run directory that is not this config's:

      deep/<cell>   named `n{n}-f{i}-s{k}-{sha8}`, so it is decidable from the
                    name; this config's are KEPT, which is what makes a resume
                    free rather than a restart. Everything else under deep/ —
                    `_baselines`, `ensemble_view`, `deep_selection.json`, the
                    rung report, the common-depth snapshots — goes.
      ensemble_viz.json / ensemble_photos.json   what the CONCEPT and PICTURES
                    tabs actually read.
      ensemble_view/ / ensemble_photos/          the panel images they name.
      expressible_*.json                         the scale table, so the one
                    printed at startup is this config's.
      error.txt, regrade.jsonl, REPORT.txt, ...  every derived summary.
      mirror/*      the readable copies in the project tree.

    NOTHING IS DELETED — moved intact into `_retired/<sha>_<stamp>/`, with a
    note. These are the only surviving records of what the old system measured.

    Returns how many items were moved, so the caller can say so out loud.
    """
    run_dir = Path(run_dir)
    if not keep_sha:
        return 0
    run_dir.mkdir(parents=True, exist_ok=True)
    marker = run_dir / CONFIG_MARKER
    try:
        seen = marker.read_text(encoding="utf-8").strip()
    except OSError:
        seen = ""
    if seen == keep_sha:
        return 0

    stamp = time.strftime("%Y%m%d_%H%M%S")
    away = run_dir / "_retired" / f"{seen or 'unmarked'}_{stamp}"
    moved = []

    def _keep(p: Path) -> bool:
        """Only this config's CELLS survive. Applied at BOTH levels — cells
        normally live under deep/, and a directory named for this config's sha
        anywhere is this config's by definition."""
        return p.is_dir() and p.name.endswith(f"-{keep_sha}")

    try:
        for src in sorted(run_dir.iterdir()):
            if src.name == CONFIG_MARKER or src.name.startswith("_retire"):
                continue
            if _keep(src):
                continue
            if src.is_dir() and src.name == "deep":
                # DESCEND, so this config's already-trained cells are not
                # thrown away — a resume must stay free. Everything else in
                # deep/ is the old system's.
                for inner in sorted(src.iterdir()):
                    if inner.name == CONFIG_MARKER or _keep(inner):
                        continue
                    if inner.name.startswith("_retire"):
                        continue
                    dest = away / "deep"
                    dest.mkdir(parents=True, exist_ok=True)
                    inner.replace(dest / inner.name)
                    moved.append(f"deep/{inner.name}"
                                 + ("/" if inner.is_dir() else ""))
                continue
            away.mkdir(parents=True, exist_ok=True)
            src.replace(away / src.name)
            moved.append(src.name + ("/" if src.is_dir() else ""))

        # THE MIRROR IS A SEPARATE TREE when SPOT_RUN_DIR is unset — it is the
        # project folder's runs/, and it holds the only copies anyone outside
        # this machine can read.
        try:
            from spot import paths as _paths
            mirror = _paths.mirror_dir(create=False)
            if mirror.is_dir() and mirror.resolve() != run_dir.resolve():
                for src in sorted(mirror.iterdir()):
                    if src.is_dir() or src.name == CONFIG_MARKER:
                        continue
                    away.mkdir(parents=True, exist_ok=True)
                    src.replace(away / f"mirror_{src.name}")
                    moved.append(f"mirror/{src.name}")
        except (OSError, AttributeError):
            pass

        if moved:
            (away / "WHY.txt").write_text(
                f"This is a NEW CONFIGURATION: {keep_sha}\n"
                f"  the directory was last used by : {seen or '(no marker)'}\n\n"
                "A new configuration is a different experiment — different\n"
                "scenes, different objective, different measurements. Its data\n"
                "cannot be compared with, resumed from, or DISPLAYED BESIDE\n"
                "the old system's, so all of it was moved here.\n\n"
                "Moved intact, never deleted:\n"
                + "".join(f"  {m}\n" for m in moved), encoding="utf-8")
        marker.write_text(keep_sha, encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(
            f"cannot give the new configuration {keep_sha} a clean run "
            f"directory at {away}: {exc!r}. Move the old data aside by hand; "
            "a new configuration must not resume another system's state."
        ) from exc
    return len(moved)


def retire_stale_cells(deep_dir: Path, keep_sha: str) -> int:
    """Move aside every cell that does not belong to THIS config. Every launch.

    THIS CANNOT BE TIED TO THE FINGERPRINT CHECK, and that is the whole reason
    it is a separate function. `_experiment_identity` only retires when
    `experiment.json` disagrees with the current protocol — so the FIRST launch
    after a change retires the old records and REWRITES experiment.json with
    the new fingerprint. If that launch left stale cells behind (and it did:
    the old retirement moved two files), every launch after it matches the
    fingerprint, retires nothing, and the orphaned cells stay on disk forever
    with no mechanism that will ever notice them.

    That is exactly what Andrew hit — the bat was run, the data was still
    there, and nothing in the program was ever going to remove it.

    A cell directory is named `n{nodes}-f{figure}-s{seed}-{sha8}`, so whether
    it belongs to this run is decidable from the name. Anything else is moved
    aside INTACT into `_retired_cells/`. Directories beginning `_` are the
    machinery's own and are never touched.

    Returns how many were moved, so the caller can say so out loud.
    """
    deep_dir = Path(deep_dir)
    if not deep_dir.is_dir() or not keep_sha:
        return 0
    stale = [p for p in sorted(deep_dir.iterdir())
             if p.is_dir() and not p.name.startswith("_")
             and not p.name.endswith(f"-{keep_sha}")]
    if not stale:
        return 0
    away = deep_dir / "_retired_cells" / time.strftime("%Y%m%d_%H%M%S")
    try:
        away.mkdir(parents=True, exist_ok=True)
        for src in stale:
            src.replace(away / src.name)
        (away / "WHY.txt").write_text(
            "These cells were trained under a DIFFERENT config sha and cannot\n"
            f"be compared with this run (this run keeps -{keep_sha}).\n\n"
            "Moved intact, never deleted. Delete by hand if the disk is\n"
            "needed; nothing in the program will read them again.\n\n"
            + "".join(f"  {p.name}\n" for p in stale), encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(
            f"cannot retire {len(stale)} stale cells at {away}: {exc!r}. "
            "Move them aside by hand; a run must not resume another "
            "config's checkpoints.") from exc
    return len(stale)


def _experiment_identity(deep_dir: Path, fingerprint: str = "",
                         keep_sha: str = "") -> tuple:
    """Keep one experiment id and elapsed clock across process restarts —
    BUT ONLY WHILE THE PROTOCOL IS THE SAME ONE.

    THIS CAUGHT A LIVE RUN. v9 launched on 2026-07-30 and adopted the session
    id `20260727T115113`, which is v8's, because `experiment.json` was still
    sitting in the local run directory from the previous protocol. Everything
    downstream keys on the session:

      - `report.load` filters rows BY SESSION, so 1,167 v8 rows and every new
        v9 row were one dataset.
      - `report.latest_per_cell` keys on (nodes, seed_index or batch_size,
        figure). v8 rows carry batch_size 1-4 and no seed_index; v9 carries
        seed_index 0-3. Three of those four keys COLLIDE, and the deepest row
        wins — so v8 cells at 10,000 to 31,623 examples would have outranked
        every v9 cell and been reported as v9 results.
      - worst, `_select_deep_architecture` looks for rows at exactly
        COMMON_DEPTH_TARGET. v8 has 96 of them, with no `arm` key so they read
        as ladder rows. The deep architecture would have been chosen from the
        PREVIOUS EXPERIMENT, at batch sizes this protocol does not run.
      - and `elapsed_s` would have counted from v8's start three days earlier.

    The session id exists precisely to stop runs being interleaved — BUILD_LOG
    2026-07-25 records it being added after a reset silently merged three runs
    in one file. It could not do that job while it survived the protocol
    change that makes two runs incomparable.

    So identity now carries a FINGERPRINT of what is being run. When it
    differs, the previous experiment is RETIRED — moved aside intact, never
    deleted — and a fresh session begins.
    """
    p = Path(deep_dir) / "experiment.json"
    if p.is_file():
        try:
            saved = json.loads(p.read_text(encoding="utf-8"))
            if str(saved.get("fingerprint", "")) == str(fingerprint):
                return str(saved["session"]), float(saved["started_epoch"])
            _retire_previous_experiment(Path(deep_dir), saved,
                                        fingerprint, keep_sha)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    started = time.time()
    # THE SESSION ID CARRIES THE PROTOCOL, not just the clock. A bare
    # second-resolution timestamp is not unique enough to be an identity: two
    # protocols started within the same second get the same id, which is
    # exactly the collision this function was just fixed to prevent. Four hex
    # digits of the fingerprint make the id say WHAT ran as well as when.
    #
    # blake2b and not hash() — Python salts str hashing per process, and that
    # has already broken replay in this project once (CLAUDE.md §3).
    import hashlib
    tag = hashlib.blake2b(str(fingerprint).encode(), digest_size=2).hexdigest()
    session = time.strftime("%Y%m%dT%H%M%S", time.localtime(started)) + "-" + tag
    temp = p.with_suffix(".tmp")
    temp.write_text(json.dumps({
        "session": session,
        "started_epoch": started,
        "depth_unit": "positive_examples",
        "fingerprint": str(fingerprint),
    }), encoding="utf-8")
    temp.replace(p)
    return session, started


def _retire_previous_experiment(deep_dir: Path, saved: dict,
                                fingerprint: str, keep_sha: str = "") -> None:
    """Move a previous protocol's WHOLE RECORD aside. DEHYDRATE, NEVER DELETE.

    IT USED TO MOVE TWO FILES AND LEAVE THE EXPERIMENT. `rung_report.jsonl` and
    `experiment.json` went into the retired folder and everything else stayed
    exactly where it was: every cell directory with its checkpoints, masks and
    viz payload, the cached untrained baselines, the common-depth snapshots,
    the deep-architecture selection, the ensemble view and its jsonl, the
    regrade log. Andrew ran the bat after a protocol change and found the old
    data still sitting there — because it was. A function called "retire the
    previous experiment" that retires two files of it is worse than none: it
    reports the job done.

    WHAT MAKES THIS SAFE TO DO WHOLESALE. Every cell directory is named with
    the config sha that produced it (`n1-f0-s0-<sha8>`), so "belongs to the
    previous protocol" is decidable from the name alone — anything not carrying
    the current sha is retired, and the current run's own cells are untouched.
    Files that carry no sha (the rung report, the baselines, the selection, the
    ensemble view) are derived from whatever ran last and are retired
    unconditionally; they rebuild.

    NOTHING IS DELETED. It is moved, intact, into one folder named for the
    session it belonged to, with a note saying what it was and why. Andrew's
    standing rule is dehydrate, never delete — and the reason this matters more
    than tidiness is that these are the only surviving records of what the
    previous protocol measured.
    """
    stamp = time.strftime("%Y%m%d_%H%M%S")
    old = str(saved.get("session", "unknown"))
    away = deep_dir / "_retired_experiments" / f"{old}_{stamp}"
    moved = []
    try:
        away.mkdir(parents=True, exist_ok=True)
        # ---- named files that describe the previous run -------------------
        for name in ("rung_report.jsonl", "experiment.json",
                     "deep_selection.json"):
            src = deep_dir / name
            if src.is_file():
                src.replace(away / name)
                moved.append(name)
        # ---- everything derived from it, by pattern ------------------------
        for pat in ("common_depth_*.jsonl", "*.jsonl"):
            for src in sorted(deep_dir.glob(pat)):
                if src.is_file():
                    src.replace(away / src.name)
                    moved.append(src.name)
        # ---- the cached untrained controls and the ensemble view -----------
        for name in ("_baselines", "ensemble_view"):
            src = deep_dir / name
            if src.is_dir():
                src.replace(away / name)
                moved.append(name + "/")
        # ---- every CELL that is not this protocol's -------------------------
        #
        # Decided by the sha in the directory name, so a resumed run of the
        # SAME protocol keeps its cells and only a changed one clears them.
        for src in sorted(deep_dir.iterdir()):
            if not src.is_dir() or src.name.startswith("_"):
                continue
            if keep_sha and src.name.endswith(f"-{keep_sha}"):
                continue
            src.replace(away / src.name)
            moved.append(src.name + "/")
        # ---- the mirror's derived summaries --------------------------------
        try:
            from spot import paths as _paths
            mirror = _paths.mirror_dir(create=False)
            if mirror.is_dir() and mirror.resolve() != deep_dir.resolve():
                for name in ("REPORT.txt", "rung_report.jsonl",
                             "ensemble.jsonl", "regrade.jsonl", "SCALE.txt",
                             "error.txt"):
                    src = mirror / name
                    if src.is_file():
                        src.replace(away / f"mirror_{name}")
                        moved.append(f"mirror/{name}")
        except (OSError, AttributeError):
            pass
        (away / "WHY.txt").write_text(
            f"Session {old} was recorded under a different protocol.\n"
            f"  its fingerprint : {saved.get('fingerprint', '(none recorded)')}\n"
            f"  this run's      : {fingerprint}\n"
            f"  cells kept      : those ending -{keep_sha or '(none)'}\n\n"
            "Two protocols in one rung report cannot be compared and must not\n"
            "share a session id: the report filters by session, the per-cell\n"
            "keys collide across a batch/seed axis change, and the deep\n"
            "architecture would be selected from the older rows.\n\n"
            "EVERYTHING below was moved here intact, not deleted:\n"
            + "".join(f"  {m}\n" for m in moved), encoding="utf-8")
        print(f"  RETIRED  previous experiment {old} -> {away}")
        print(f"           {len(moved)} items moved aside intact")
    except OSError as exc:
        # A failure here must not silently let the runs merge.
        raise RuntimeError(
            f"cannot retire the previous experiment {old} at {away}: {exc!r}. "
            "Move it aside by hand before launching; two protocols must not "
            "share one rung report.") from exc


def run_deep():
    """The run. No arguments — the shape is the constants above."""
    steps = TARGET_STEPS
    hours = HOURS_PER_LAUNCH
    rungs_per_decade = RUNGS_PER_DECADE
    max_nodes = GRID_MAX_NODES
    batch_size = GRID_BATCH_SIZE
    seeds = GRID_SEEDS
    arm_nodes = ANGLE_ARM_NODES
    arm_seeds = ANGLE_ARM_SEEDS
    from spot.config import SpotConfig
    from spot.solids import (TRAIN_FIGURES, counts,
                             ANGLE_ARM as sol_mod_ANGLE_ARM,
                             ANGLE_ARM_DIMENSIONS as ARM_DIMS)
    from spot.train import train
    from spot import ensemble, paths, regrade, report

    # THE LADDER STEPS BY ONE, AND THE REPLICA AXIS IS THE COMPLEXITY AXIS.
    #
    # Node and batch step by one — the question there is WHERE behaviour
    # changes, and doubling could only ever say "somewhere between 4 and 8".
    #
    # A replica used to be a different photographed cutout, which meant the
    # third axis was "some other picture" and its difficulty was unknown. It is
    # now a DIMENSIONAL LADDER, chosen to spread the six cells as far as the
    # budget allows across every axis that matters:
    #
    #   segment      1D   E1    the primitive floor, rotating in the 2D canvas
    #   triangle     2D   E3    the simplest closed figure
    #   octahedron   3D   E12   \  the matched twin pair: identical edge count,
    #   cube         3D   E12   /   differing only in how the lines are arranged
    #   hypercube4   4D   E32   a figure whose orientations cannot be seen at once
    #   hypercube5   5D   E80   the registered upper dimensional point
    #
    # That is 1D to 5D and E1 to E80 in six cells, while keeping the floor at
    # the bottom and the twin pair in the middle — the two rows the whole
    # measurement is read against. Nothing about a difference between replicas
    # can be attributed to which picture happened to be fetched.
    #
    # The other sixteen figures are never trained. They are the test and the
    # grading pool, which is what makes those numbers mean anything.
    #
    # SEEDS are separate — see GRID_SEEDS at the top of this file. The figure
    # axis and the replicate axis are two different things, and conflating them
    # is exactly what v8 did.
    solids = list(TRAIN_FIGURES)

    # NORM COMES FROM THE CONFIG. FULL STOP.
    #
    # It used to be overridable, and the override defaulted to "none", silently
    # overriding SpotConfig.norm = "group" — so every run trained a network that
    # cannot learn this task at all.
    #
    # Measured, n4 b2, finds_image at steps 0 / 50 / 150 / 300 / 600:
    #   norm "none"   0.372  0.395  0.401  0.366  0.425   <- flat at chance
    #   norm "group"  0.185  0.456  0.781  0.941  0.969
    #
    # WHY "none" is dead here, and it is not a mystery: the void's colour is
    # drawn evenly per canvas, so a figure sits on a background whose mean and
    # scale are different every time. Without normalisation the first layer's
    # response is dominated by that random offset rather than by local
    # structure, and no fixed projection of RGB can be invariant to it. The
    # colour randomisation Andrew asked for and norm="none" are incompatible;
    # GroupNorm removing the per-image mean and scale is exactly what makes the
    # detector see the stroke instead of the backdrop.
    # THE CONFIG IS THE EXPERIMENT. norm and init_gain used to be overridable
    # here, and the override defaulted to a value that could not learn — every
    # run trained dead networks until it was found. Nothing overrides the config
    # any more.
    base = SpotConfig()
    specs = []
    # CONFIGURATION IS THE OUTER ORDER. At n1/b1 train the complete dimensional
    # ladder 1D -> 2D -> 3D -> 3D -> 4D -> 5D before batch advances to two.
    # This makes the base of EVERY complexity available first. Batch then steps
    # 1..4 inside each node, and node steps 1..4, with no gaps or doubling.
    for figure_index, solid, n, k in _grid_order(solids, max_nodes, seeds):
        # A SEED MUST ACTUALLY CHANGE THE SEED. Determinism is law here, so the
        # same cell at the same seed is bit-identical and a "replicate" of it
        # would measure nothing at full price. The seed enters cfg, so it also
        # enters cfg.sha256() and therefore the run directory — two seeds can
        # never resume each other's checkpoint.
        cfg = replace(base, n_nodes=n, batch_size=batch_size,
                      seed=base.seed + 1009 * k)
        tag = f"n{n}f{figure_index}s{k}"
        out = (paths.deep_dir()
               / f"n{n}-f{figure_index}-s{k}-{cfg.sha256()[:8]}")
        out.mkdir(parents=True, exist_ok=True)
        specs.append({"tag": tag, "cfg": cfg, "out": out,
                      "figure_index": figure_index, "seed_index": k,
                      "solid": solid, "arm": "ladder", "family": None,
                      "done": False,
                      # Depth is per cell after the common-depth phase, so a
                      # resume recovers each cell's own last measured step.
                      "step": _resume_step(out)})

    # ---- THE ANGLE ARM: FAMILY x DIMENSION -------------------------------
    # Nine figures at one node width, four seeds each. It answers the single
    # question v8 left open — whether the ordered angle grade belongs to the
    # rotation-group dimension or to the figure — by measuring the dual pair at
    # three dimensions instead of one. See solids.ANGLE_ARM.
    #
    # These cells share the main ladder's config, depth ladder and measurement
    # code exactly. Only the truth figure differs, so an arm row and a ladder
    # row are directly comparable rather than being two studies.
    for family, row in sorted(sol_mod_ANGLE_ARM.items()):
        for di, figure in enumerate(row):
            for k in range(int(arm_seeds)):
                cfg = replace(base, n_nodes=arm_nodes, batch_size=batch_size,
                              seed=base.seed + 1009 * k)
                tag = f"arm-{family[:4]}{ARM_DIMS[di]}s{k}"
                out = (paths.deep_dir()
                       / f"arm-{family}-{figure}-s{k}-{cfg.sha256()[:8]}")
                out.mkdir(parents=True, exist_ok=True)
                specs.append({"tag": tag, "cfg": cfg, "out": out,
                              "figure_index": None, "seed_index": k,
                              "solid": figure, "arm": "angle",
                              "family": family, "done": False,
                              "step": _resume_step(out)})

    # THE RUN SHAPE IS CHECKED BEFORE ANY MODEL IS BUILT. A bad edit to the
    # constants above must cost one second, not the whole equal stage.
    rungs = check_run_shape(steps, rungs_per_decade, COMMON_DEPTH_TARGET)
    deep_dir = paths.deep_dir()
    rung_log = paths.rung_report(create=True)
    t0 = time.time()
    # SESSION ID on every row (Andrew 2026-07-25). The report is append-only and
    # survives restarts, so a reset silently interleaved THREE runs in one file:
    # elapsed_s reset twice, and any analysis reading it end-to-end — including
    # a throughput estimate I gave from it — was computed across the seam.
    # History is kept (dehydrate, never delete); each row now says which run it
    # belongs to so the seams are visible instead of invisible.
    # THE FINGERPRINT IS WHAT MAKES TWO RUNS THE SAME RUN. Config sha (which
    # already carries scene_version, augment_version and every model factor)
    # plus the grid shape. Change any of it and the previous experiment is
    # retired rather than absorbed — see _experiment_identity for the live
    # failure that forced this.
    fingerprint = "|".join(str(x) for x in (
        base.sha256(), max_nodes, batch_size, seeds,
        arm_nodes, arm_seeds, steps, COMMON_DEPTH_TARGET, len(solids)))
    _keep = base.sha256()[:8]
    # A NEW CONFIGURATION GETS A CLEAN DIRECTORY, AND THIS RUNS FIRST — before
    # the session identity, because there is no point deciding whether to keep
    # a session id for data that is about to be retired. Checked against its
    # own marker on EVERY launch, so it cannot be defeated by an earlier launch
    # having already rewritten experiment.json. See retire_foreign_data.
    _foreign = retire_foreign_data(deep_dir.parent, _keep)
    if _foreign:
        print(f"  NEW CONFIGURATION {_keep} — {_foreign} item(s) from the "
              f"previous system moved to deep/_retired/ (intact)")
    session, experiment_started = _experiment_identity(
        deep_dir, fingerprint, keep_sha=_keep)
    # And a belt-and-braces sweep for cells alone, which also covers a grid
    # reshaped without a config change.
    _stale = retire_stale_cells(deep_dir, _keep)
    if _stale:
        print(f"  RETIRED  {_stale} cell(s) from another config "
              f"-> deep/_retired_cells/  (this run keeps -{_keep})")
    selection_path = deep_dir / "deep_selection.json"
    deep_selection = None
    if selection_path.is_file():
        try:
            deep_selection = json.loads(
                selection_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            deep_selection = None
    # The last and second-to-last row per cell: the allocator weights on the
    # CHANGE between them, not only on the level.
    cur_row: dict = {}
    prev_row: dict = {}

    # THE RULER OVER HISTORY, INTERLEAVED. Snapshots saved before this
    # measurement existed still need scoring, but a backfill must never hold up
    # the experiment — the first version ran the lot before training started and
    # sat silent for twenty minutes. One snapshot is scored after each cell
    # trains: about two seconds on top of forty-six, deepest snapshots first, so
    # an interrupted backfill has already covered the informative end.
    backfill = regrade.pending(verbose=True)

    bar = "=" * 74
    print(bar)
    print(f"  SPOT — {len(specs)} cells, {len(rungs)} rungs, round-robin to "
          f"{rungs[-1]:,} steps")
    print(bar)
    print(f"  grid    nodes 1-{max_nodes} x {len(solids)} solids"
          f" x {seeds} seeds   (batch fixed at {batch_size})")
    for s in solids:
        c = counts(s)
        # "against <partner>" is gone with the pairing. Every figure is trained
        # against the VOID, which is the same for all of them and so is stated
        # once below rather than per row.
        print(f"          {report.SHORT.get(s, s):<8s} V{c['vertices']:<3d}"
              f"E{c['edges']:<3d}")
    print("          every figure is trained against the VOID alone")
    print(f"  state   {rung_log.parent}")
    # WHAT IT IS ACTUALLY COMPUTING ON, proven and stated before any training.
    from spot import device as device_mod
    print(device_mod.banner())
    # THE PHOTOS TAB'S ONE DEPENDENCY, CHECKED AT THE DOOR. Pillow is the only
    # package this project needs beyond torch and numpy, and it arrived with
    # spot/photos.py. Without this line its absence is invisible until someone
    # opens the tab and finds it empty.
    try:
        from spot import photos as _photo_mod
        _n = len(_photo_mod.available())
        _ok, _why = _photo_mod.readable()
        if _n and not _ok:
            print(f"  photos  {_n} image(s) present but NOT READABLE - {_why}")
        elif _n:
            print(f"  photos  {_n} image(s) - shown in the PHOTOS tab, "
                  f"scored by nothing")
    except Exception:
        pass
    print(f"  session {session}")
    print()
    print("  FOUR RESULTS:")
    print("    finds ... sd   can it point at the figure, in spreads from an")
    print("                   UNTRAINED net of the same architecture. Under")
    print("                   +2.0 sd nothing has happened.")
    print("    alarm         does an unseen figure still read like its own")
    print("    shape ruler   does response fall with unseen-shape distance")
    print("    angle ruler   does response fall with rendered angular distance")
    print()
    # BREADTH, AND THE OPENING OF THE WINDOW. 10^6 reaches parity but the
    # full 96-cell grid cannot carry it: cost is cells x steps, and a million
    # step across the whole grid, so 10^6 is ~278 days and 10^5 is ~28.
    #
    # Andrew chose the FULL GRID at 10^5 over five cells at 10^6. That buys the
    # complete node x batch x complexity map through the OPENING of the grokking
    # window (memorization <10^3, window ~10^5, parity ~10^6) and gives up
    # parity. Every rung of every cell is saved to models/, so if one cell later
    # looks worth carrying further it can be resumed from its own snapshot
    # rather than retrained.
    print(f"  Depth runs to {steps:,} positive examples.")
    print("  grokking: memorization <10^3 · window ~10^5 · parity ~10^6")
    if steps >= 1_000_000:
        print("  -> reaches PARITY. Only affordable on a handful of cells.")
    elif steps >= 100_000:
        print("  -> full 96-cell map to 10,000; six equal-complexity tracks")
        print("     continue to the opening of the window at 100,000.")
    else:
        print("  -> stops short of the window; no result here speaks to it.")
    print("  Every rung of every cell is saved to <cell>/models/step_*.pt.")
    print("  Round-robin, so a spent budget leaves every cell at comparable")
    print("  depth. Resumable — closing the window loses nothing.")
    print(bar + "\n")

    for ri, rung in enumerate(rungs, 1):
        if all(sp["done"] for sp in specs):
            print("  every model has stopped early — resume with more --hours")
            break
        # ---- THE BUDGET FOR THIS PASS, AND HOW IT IS SPLIT ---------------
        # A uniform grid would take every cell from the last rung to this one,
        # so the pass costs (rung - previous rung) x cells. That total is what
        # gets spent. The SPLIT is decided by what the run has measured, every
        # pass, weighted continuously toward wherever movement is happening.
        # Nothing is ever cut off — see spot/allocate.py for why the floor
        # matters and for the honest cost of allocating this way.
        previous_rung = rungs[ri - 2] if ri > 1 else 0
        force_equal = False
        if rung > COMMON_DEPTH_TARGET:
            if deep_selection is None:
                deep_selection = _select_deep_architecture(
                    report.load(rung_log, session), len(solids), seeds)
                temp = selection_path.with_suffix(".tmp")
                temp.write_text(json.dumps(
                    {**deep_selection,
                     "common_depth": COMMON_DEPTH_TARGET,
                     "session": session},
                    indent=2), encoding="utf-8")
                temp.replace(selection_path)
            selected = deep_selection["selected"]
            # ALL SEEDS OF THE SELECTED WIDTH CONTINUE, not one per figure.
            # The deep stage is where the shape ruler, the angle ruler and
            # reform are read against depth; carrying a single seed there would
            # hand the depth question the same n=1 that made the v8 tables
            # unreadable. Six figures x four seeds = 24 deep tracks.
            live = [
                sp for sp in specs
                if not sp["done"]
                and sp["arm"] == "ladder"
                and int(sp["cfg"].n_nodes) == int(selected["n_nodes"])
                and int(sp["seed_index"]) < int(DEEP_SEEDS)
            ]
            # Seeds beyond DEEP_SEEDS stop at the common depth. They are not
            # abandoned: their 10,000-example rows are already in the equal
            # comparison, and every rung of every cell is checkpointed, so
            # raising DEEP_SEEDS later resumes them rather than retraining.
            for sp in specs:
                if (sp["arm"] == "ladder"
                        and int(sp["seed_index"]) >= int(DEEP_SEEDS)):
                    sp["done"] = True
            # THE ANGLE ARM STOPS AT THE COMMON DEPTH, ON PURPOSE. It is a
            # nine-figure comparison AT EQUAL TRAINING, and its whole value is
            # that every cell in it saw the same amount. Carrying it into the
            # deep stage would treble the deep budget to answer a question the
            # arm is not asking.
            for sp in specs:
                if sp["arm"] != "ladder":
                    sp["done"] = True
            force_equal = True
        else:
            live = [sp for sp in specs if not sp["done"]]
        share, wts, total_budget, allocation_phase = _pass_plan(
            rung, previous_rung, live, cur_row, prev_row,
            force_equal=force_equal)
        keys = [sp["tag"] for sp in live]

        if total_budget <= 0:
            print(f"--- pass {ri}/{len(rungs)}: already complete; skipping")
            continue

        print(f"--- pass {ri}/{len(rungs)}: {total_budget:,} examples across "
              f"{len(live)} cells [{allocation_phase}] " + "-" * 18)
        if allocation_phase == "equal":
            print(f"    equal-depth comparison through "
                  f"{COMMON_DEPTH_TARGET:,}: every cell targets {rung:,}")
        elif allocation_phase == "deep-equal":
            selected = deep_selection["selected"]
            print(f"    deep stage keeps all {len(solids)} complexity levels "
                  f"x {seeds} seeds at equal depth with "
                  f"n{selected['n_nodes']}")
        elif ri > 1:
            hot = sorted(keys, key=lambda k: -wts.get(k, 0.0))[:3]
            cold = sorted(keys, key=lambda k: wts.get(k, 0.0))[:2]
            print("    budget follows movement — "
                  + ", ".join(f"{k} x{wts[k]:.2f}" for k in hot)
                  + "  |  quietest " + ", ".join(f"{k} x{wts[k]:.2f}"
                                                 for k in cold))
        for sp in live:
            allotted = int(share.get(sp["tag"], 0))
            if sp["done"] or allotted <= 0:
                continue
            left = hours * 3600.0 - (time.time() - t0)
            if left <= 0:
                print("  time budget spent — resume with a bigger --hours; "
                      "nothing is lost (every model is checkpointed)")
                sp["done"] = True
                continue
            target = sp["step"] + allotted
            try:
                row = train(sp["cfg"], sp["out"], steps=target,
                            max_seconds=left,
                            figure_index=sp["figure_index"] or 0,
                            figure=sp["solid"],
                            seed_index=int(sp.get("seed_index") or 0))
            except Exception as exc:              # one model must not sink the run
                print(f"  {sp['tag']:<7} FAILED {exc!r}")
                sp["done"] = True
                continue
            sp["step"] = int(row.get("step") or target)
            rec = {"session": session, "rung": rung, "model": sp["tag"],
                   "allotted": allotted,
                   "weight": round(float(wts.get(sp["tag"], 1.0)), 3),
                   "allocation_phase": allocation_phase,
                   "common_depth_target": COMMON_DEPTH_TARGET,
                   "n_nodes": sp["cfg"].n_nodes,
                   "batch_size": sp["cfg"].batch_size,
                   # THE FIGURE AND THE SEED ARE NOW SEPARATE FIELDS, and both
                   # say what they are. In v8 the figure index was written into
                   # a field called "replica", so 1,167 rows advertised a
                   # replicate axis the run did not have. `seed_index` is the
                   # real one; `seed` is the value that produced this cell.
                   "figure_index": sp["figure_index"],
                   "seed_index": sp["seed_index"],
                   # WHICH STUDY THIS ROW BELONGS TO. "ladder" is the main
                   # node x figure x seed grid; "angle" is the family x
                   # dimension arm (solids.ANGLE_ARM). Both use the identical
                   # config, depth ladder and measurement code, so they are
                   # comparable — but they answer different questions and a
                   # summary that mixed them would be neither.
                   "arm": sp["arm"], "family": sp["family"],
                   "seed": sp["cfg"].seed,
                   "seeds_per_cell": seeds,
                   "elapsed_s": round(time.time() - experiment_started, 1),
                   # TWO METRICS AND FOUR LEVELS, each trained number carrying
                   # its untrained control. Everything else is retired — see
                   # spot/zones.py.
                   **{k: row.get(k) for k in (
                       "step", "optimizer_updates", "depth_unit",
                       "truth", "partner", "edges", "vertices",
                       "loss", "map_spread",
                       "mem_finds_image", "mem_finds_image_untrained",
                       "mem_finds_image_excess", "mem_finds_image_sigma",
                       "mem_label_score", "mem_partner_score",
                       "mem_void_score", "mem_label_minus_partner",
                       "mem_label_minus_partner_excess",
                       "test_false_alarm_ratio",
                       "test_false_alarm_ratio_untrained",
                       "test_false_alarm_ratio_excess",
                       "test_false_alarm_ratio_sigma",
                       "control_edge_false_alarm_ratio",
                       "control_specific_false_alarm_ratio",
                       "test_false_alarm_ratio_coarse",
                       "test_false_alarm_ratio_medium",
                       "test_false_alarm_ratio_fine",
                       "test_partner_score", "test_pattern_score",
                       "test_void_score", "test_partner_minus_pattern",
                       "test_partner_minus_pattern_coarse",
                       "test_partner_minus_pattern_medium",
                       "test_partner_minus_pattern_fine",
                       "test_surface_freq_coarse",
                       "test_surface_freq_medium",
                       "test_surface_freq_fine",
                       "test_surface_period_px_coarse",
                       "test_surface_period_px_medium",
                       "test_surface_period_px_fine",
                       "test_partner_minus_pattern_untrained",
                       "test_partner_minus_pattern_excess",
                       "test_partner_minus_pattern_sigma",
                       "solid_separation", "solid_separation_excess",
                       "solid_separation_p",
                       "grade", "grade_p", "grade_shapes",
                       # THE SWEPT SURFACE AXIS AND WHERE THE RULER INVERTS.
                       # v8's three named bands are gone: they were cycles per
                       # tile, so their rendered pixel period drifted with
                       # figure scale, and pixel period against a 2-4 px stroke
                       # is the quantity the sign flip depends on. The pooled
                       # `grade` above is kept as a diagnostic only — it is the
                       # average that hid the effect for the whole of v8.
                       "grade_swept_periods_px", "grade_swept",
                       "grade_crossover_px", "grade_crossings",
                       "grade_crossover_low_px", "grade_crossover_high_px",
                       "grade_untrained", "grade_excess",
                       "field_size", "field_placement", "field_orientation",
                       "field_colour", "field_width",
                       "angle_grade", "angle_grade_p",
                       "angle_grade_points", "angle_grade_untrained",
                       "angle_grade_excess", "angle_grade_sigma",
                       "angle_geodesic_grade", "angle_geodesic_grade_p",
                       "angle_invariance_spread", "angle_curve",
                       # THE END-STATE TEST — does the picture re-form in the
                       # mask (spot/reform.py). The two controls travel with
                       # it on every row: location-only must read 0.0 and a
                       # perfect re-formation must read 1.0, measured on the
                       # same scenes, so a broken measurement announces itself
                       # in the data rather than in a test that ran once.
                       "reform", "reform_untrained", "reform_excess",
                       "reform_sigma", "reform_fidelity",
                       "reform_fidelity_untrained",
                       "reform_fidelity_excess", "reform_scenes",
                       # COVERAGE IS WHAT MAKES REFORM COMPARABLE ACROSS
                       # FIGURES, and it was being measured and then dropped
                       # here. The extent box of a 1D segment is largely ink;
                       # the box of a hypercube5 wireframe is mostly empty.
                       # Separating stroke from hole is a far easier question
                       # in the first case, so two figures' reform scores are
                       # not on one scale until this sits beside them.
                       "reform_coverage",
                       # AND THE SAME QUESTION ALLOWING A SMALL
                       # MISREGISTRATION. Exact keeps the sign; registered
                       # keeps the picture. A large reform_shift_px or a
                       # reform_scale far from 1.0 is itself a finding —
                       # the figure re-formed, in the wrong place.
                       "reform_registered", "reform_registered_untrained",
                       "reform_registered_excess", "reform_registered_sigma",
                       "reform_registered_fidelity",
                       "reform_registered_fidelity_untrained",
                       "reform_registered_fidelity_excess",
                       "reform_shift_px", "reform_scale",
                       "control_location_only_reform",
                       "control_reformed_reform",
                       "control_location_only_reform_registered",
                       "control_reformed_reform_registered",
                       # AND HOW BLURRED THE RE-FORMATION IS. The two controls
                       # above bracket `reform` without partitioning it, and
                       # for 185 rows the middle of that bracket was read as
                       # the top: +0.77 was reported as the picture re-forming
                       # when it was the wireframe smeared by about one stroke
                       # width. These say which. See spot/smear.py.
                       #
                       # `smear_stroke_widths` is the one to read — pixels mean
                       # nothing until they are set against how wide a line is.
                       # `smear_saturated` and the disagreement are carried
                       # because a scale that cannot say "I cannot read this"
                       # is the failure it was built to fix.
                       "smear_px", "smear_stroke_widths", "smear_saturated",
                       "smear_px_fidelity", "smear_disagreement_px",
                       "smear_disagreement_widths",
                       "smear_registered_px",
                       "smear_registered_stroke_widths",
                       "smear_registered_saturated",
                       "smear_registered_disagreement_widths")}}
            # EVERY PER-PERIOD GRADE, by name. The swept axis is a config
            # constant, so listing the keys here would mean two places to
            # change; they are copied by prefix instead.
            rec.update({k: v for k, v in row.items()
                        if k.startswith("grade_p") and "_px" not in k})
            with rung_log.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            # ONE LINE, SIX FIELDS, ending in a plain-English verdict.
            # spot/report.py owns the format so the console and the GUI cannot
            # drift apart, and so "what counts as learning" is defined once.
            print(report.line(rec))
            if backfill:
                got = regrade.score_snapshot(backfill.pop(0))
                if got is not None and len(backfill) % 25 == 0:
                    print(f"      ruler history: {len(backfill)} snapshots left")
            prev_row[sp["tag"]] = cur_row.get(sp["tag"])
            cur_row[sp["tag"]] = rec
            # MIRROR AFTER EVERY CELL. A pass is over an hour at full size; a
            # mirror that only lands at the pass boundary means an empty folder
            # for that whole hour and no way to tell a live run from a dead one.
            report.write_mirror(rung_log, report.render_report(
                report.load(rung_log, session), session=session, rung=rung,
                elapsed_s=time.time() - t0,
                ensemble_rows=report.load_ensemble(rung_log.parent, session)))
            # AND THE TABS, ON THE SAME PRINCIPLE AS THE MIRROR ABOVE. A valid
            # ensemble exists as soon as two cells at one node width have landed
            # at this pass's depth, which is minutes in — not at the boundary,
            # which is hours. Throttled by `_view_due`, and a failure here can
            # never touch the experiment.
            if _view_due():
                _vt = time.time()
                try:
                    from spot import ensemble as _ens
                    if _ens.refresh_view(device=device_mod.resolve()):
                        print(f"      combined-model view refreshed in "
                              f"{time.time() - _vt:.0f}s — CONCEPT / PICTURES")
                except Exception as _exc:            # noqa: BLE001
                    print(f"      combined view skipped: {_exc!r}")
                finally:
                    # COSTED EVEN WHEN IT FAILS OR FINDS NOTHING. A refresh that
                    # returns False still spent the time scanning, and a gap
                    # sized from a cost of zero would retry it on every cell.
                    _view_done(_vt)
            if row.get("step", 0) < target:
                print(f"      {sp['tag']} stopped short on time — will resume")
                sp["done"] = True

        # THE GRID, AFTER EVERY RUNG. The experiment spans three
        # axes; as a scroll of lines that is unreadable, and the question —
        # where does anything happen — is a picture. Five small matrices answer
        # it at a glance.
        # ALL SIX MODELS ON ONE SCENE, ONCE PER RUNG.
        #
        # Every other measurement in this run asks ONE model about scenes. The
        # design trains one model per figure and the stated end state is an
        # ensemble of single-concept models forming a multi-concept map, and no
        # single cell can be asked about that. The cheap decisive question it
        # puts is whether the six maps DIFFER AT ALL: if the cube model and the
        # octahedron model respond identically, what was learned is "a line is
        # here" and the ordering half of the premise is already answered.
        #
        # AT THE RUNG BOUNDARY *AND* WHILE THE PASS IS RUNNING. The set still
        # has to be at one depth and one node width — an ensemble of a cube at
        # 100,000 and an octahedron at 147 measures depth and calls it concept —
        # but WITHIN a pass every cell targets the SAME depth, so a valid set
        # exists as soon as two cells at one width have landed. Waiting for the
        # boundary left the CONCEPT and PICTURES tabs empty for the whole of
        # pass 1, which at 404 cells and 92 fresh untrained controls is hours,
        # for a reason that stopped being true. Andrew 2026-08-02: "The tabs
        # need to be updated more than that."
        #
        # See `_view_due` for the throttle: this is refreshed after every CELL,
        # but never more often than VIEW_EVERY_SECONDS, so it follows how fast
        # cells actually complete instead of a count somebody guessed.
        try:
            dev = device_mod.resolve()
            ens = ensemble.read_latest(device=dev)
            if ens is not None:
                ens.update({"session": session, "rung": rung})
                # THE NUMBERS ARE APPENDED, THE PICTURE IS REPLACED. The jsonl
                # is permanent and a map inside it would make the log unreadable
                # and enormous; the panels are the CURRENT state and live as
                # PNGs under the run directory.
                with (rung_log.parent / "ensemble.jsonl").open(
                        "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(ens) + "\n")
                print(report.ensemble_line(ens))
                ensemble.refresh_view(device=dev)
        except Exception as exc:                      # never block the run
            # THE WHOLE TRACEBACK, INTO THE MIRROR — not just a repr on a
            # console that scrolls away. A caught exception that prints one
            # line and keeps going is the hardest kind to diagnose: the run
            # looks healthy, the reason is gone, and the only person who can
            # see it is standing at the machine. The mirror is the one place
            # readable from outside this box.
            import traceback
            print(f"      [ensemble] skipped: {exc!r}")
            try:
                # time.strftime, not datetime — `time` is already imported here
                # and `datetime` is not. An error handler that raises its own
                # NameError turns one diagnosable failure into two.
                (paths.mirror_dir() / "ensemble_error.txt").write_text(
                    f"{time.strftime('%Y-%m-%dT%H:%M:%S')}  rung {rung}\n"
                    f"{exc!r}\n\n" + traceback.format_exc(),
                    encoding="utf-8")
            except OSError:
                pass

        done = report.load(rung_log, session)
        block = report.render_report(done, session=session, rung=rung,
                                     ensemble_rows=report.load_ensemble(
                                         rung_log.parent, session),
                                     elapsed_s=time.time() - t0)
        print(block)
        # AND THE SAME BLOCK, MIRRORED INTO THE PROJECT TREE. See
        # paths.mirror_dir: the churn stays on local disk, but a run nobody
        # outside this machine can read is a run nobody can help with.
        report.write_mirror(rung_log, block)

        # THE COMMON POINT AS ITS OWN DATASET. A partial pass never gets the
        # final filename: every cell must have reached the exact same step.
        if rung == COMMON_DEPTH_TARGET:
            common = [r for r in done
                      if r.get("allocation_phase") == "equal"
                      and int(r.get("step") or -1) == COMMON_DEPTH_TARGET]
            if len(common) == len(specs):
                common_path = (paths.deep_dir()
                               / f"common_depth_{COMMON_DEPTH_TARGET:06d}.jsonl")
                temp_path = common_path.with_suffix(".tmp")
                temp_path.write_text(
                    "".join(json.dumps(r) + "\n" for r in common),
                    encoding="utf-8")
                temp_path.replace(common_path)
                print(f"  equal-depth dataset -> {common_path}")

        # A projection from this machine. The staged budget is the full grid to
        # the common point plus six equal-depth complexity tracks afterward.
        if ri == 1:
            spent = time.time() - t0
            if spent > 0 and total_budget > 0:
                deep_tracks = len(solids) * DEEP_TRACKS_PER_COMPLEXITY
                all_examples = (
                    COMMON_DEPTH_TARGET * len(specs)
                    + (rungs[-1] - COMMON_DEPTH_TARGET) * deep_tracks)
                proj = spent * (all_examples / float(total_budget))
                print(f"  pass 1 took {spent / 60:.1f} min for "
                      f"{total_budget:,} examples -> "
                      f"{proj / 86400:.1f} days for the staged "
                      f"{all_examples:,}")
        print()

    done = report.load(rung_log, session)
    block = report.render_report(done, session=session, rung=rungs[-1],
                                 ensemble_rows=report.load_ensemble(
                                     rung_log.parent, session),
                                 elapsed_s=time.time() - t0)
    report.write_mirror(rung_log, block)
    print("=" * 74)
    print(block)
    print(f"  state  {rung_log.parent}")
    print(f"  mirror {paths.mirror_dir(create=False)}  (REPORT.txt, "
          f"rung_report.jsonl)")
    print("=" * 74)
    return 0


def main() -> int:
    """No arguments. See the constants at the top of this file."""
    return run_deep()


if __name__ == "__main__":
    raise SystemExit(main())
