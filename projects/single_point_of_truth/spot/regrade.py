# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/regrade.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/regrade.py
#  Used by   : run_all.py, at startup, automatically. NOT a separate entry
#              point — there is ONE bat and everything runs from it.
#  Uses      : torch; spot/{paths,config,model,scene,grade,report}.
#  Description:
#    RUN THE RULER OVER MODELS THAT ARE ALREADY ON DISK.
#
#    Every rung of every cell is saved as weights (train.py writes
#    <cell>/models/step_*.pt), so a measurement invented later can still be
#    applied to training that already happened. That is the whole reason those
#    snapshots exist, and this is the first thing to cash them in.
#
#    WHAT IT PRODUCES. One row per saved snapshot, written to
#    runs/regrade.jsonl in the project tree: the cell, the step, the ruler
#    score, its p-value, and the same score for an untrained net of that shape.
#    So the question "when did it start grading, if ever" can be asked of the
#    whole trajectory at once rather than only of the live cell.
#
#    IT IS INTERLEAVED, NOT A GATE. The first version ran the whole backfill
#    before training started: on an existing tree that is ten to twenty minutes
#    during which the real work has not begun and nothing is on screen. A
#    backfill must never block the experiment.
#
#    So deep.py scores ONE pending snapshot after each cell it trains. The cost
#    is about two seconds on top of a forty-six second cell, the history fills
#    in while the run does its actual job, and killing at any moment loses only
#    the snapshot in flight — every row is appended the instant it is computed
#    and the next start skips what is already there.
#
#    THERE IS NO SEPARATE BAT. A second entry point is a second thing to
#    forget, a second thing to run in the wrong order, and a second place for
#    the two to drift apart.
#  User intention (Andrew 2026-07-26):
#    "DO NOT SEPRATE THE BATS EVER THE PROGRAM SOULD ONLY HAVE ONE THAT IT RUNS
#    FROM BUILD THAT INTO THE FIRST BAT AND HAVE IT SHOW UP IN THE GUI"
# ============================================================================
from __future__ import annotations

import dataclasses
import json
import time
from pathlib import Path

import numpy as np


def _score_one(net, cfg, truth, partner, device, per_shape=2):
    """The ruler, for one network."""
    import torch
    from spot import grade as grade_mod
    from spot import scene as scene_mod
    from spot import patterns as pat_mod

    obs = []
    obs_by_scale = {scale: [] for scale in pat_mod.SCALE_NAMES}
    for si, shape in enumerate(grade_mod.test_shapes(truth, partner)):
        # Every shape is measured on every material scale.  `per_shape` is
        # retained for API compatibility but no longer controls an accidental
        # random mixture of frequencies.
        for k, scale in enumerate(pat_mod.SCALE_NAMES):
            c, z = scene_mod.test_scene(
                cfg, shape, 900_000 + si * 100 + k, "eval-grade",
                pattern_scale=scale)
            with torch.no_grad():
                pm = net.pixel_map(torch.from_numpy(c[None]).to(device))[0]
                pm = pm.detach().cpu().numpy()
            m = (z == scene_mod.PARTNER)
            if m.any():
                item = (shape, float(pm[m].mean()
                                     - pm[z == scene_mod.PATTERN].mean()))
                obs.append(item)
                obs_by_scale[scale].append(item)
    out = grade_mod.grade(truth, obs)
    for scale in pat_mod.SCALE_NAMES:
        scaled = grade_mod.grade(truth, obs_by_scale[scale])
        for key, value in scaled.items():
            suffix = key.removeprefix("grade")
            out[f"grade_{scale}{suffix}"] = value
    return out


def regrade(limit_per_cell: int = 0, verbose: bool = True,
            skip: set | None = None) -> int:
    import torch
    from spot import model as spot_model
    from spot import device as device_mod
    from spot import paths, report
    from spot.config import SpotConfig
    from spot.solids import ALL_FIGURES

    device = device_mod.resolve()   # proven by a real kernel; spot/device.py
    deep = paths.deep_dir(create=False)
    if not deep.exists():
        print("no run directory yet:", deep)
        return 1

    out_path = paths.mirror_dir() / "regrade.jsonl"
    rows, base_cache = [], {}
    cells = sorted(d for d in deep.glob("*") if d.is_dir())

    # HOW MUCH WORK IS THIS, SAID UP FRONT. The first version printed nothing
    # until it had finished and wrote nothing until then either, so a ten-minute
    # catch-up was indistinguishable from a hang — the exact failure that had
    # just been fixed for the training loop, reintroduced one file over.
    todo = 0
    for d in cells:
        if (d / "models").is_dir():
            for s in (d / "models").glob("step_*.pt"):
                if skip is None:
                    todo += 1
                else:
                    try:
                        if (d.name, int(s.stem.split("_")[1])) not in skip:
                            todo += 1
                    except (IndexError, ValueError):
                        todo += 1
    if verbose:
        print(f"[spot] ruler over history: {todo} snapshots across "
              f"{len(cells)} cells, roughly {todo * 2.0 / 60:.0f} min")
        print(f"[spot] writing as it goes -> {out_path}")
    done_n = 0
    t_start = time.time()

    for d in cells:
        snaps = sorted((d / "models").glob("step_*.pt")) if (d / "models").is_dir() else []
        if limit_per_cell:
            snaps = snaps[-int(limit_per_cell):]
        for s in snaps:
            if skip is not None:
                try:
                    if (d.name, int(s.stem.split("_")[1])) in skip:
                        continue
                except (IndexError, ValueError):
                    pass
            try:
                st = torch.load(s, map_location=device, weights_only=False)
            except Exception as exc:
                if verbose:
                    print(f"  skip {s.name}: {exc!r}")
                continue
            truth = st.get("truth")
            if truth not in ALL_FIGURES:
                continue
            partner = st.get("partner") or None
            cfg = dataclasses.replace(SpotConfig(),
                                      n_nodes=int(st.get("n_nodes", 1)),
                                      batch_size=int(st.get("batch_size", 1)))
            net = spot_model.build(cfg).to(device)
            try:
                net.load_state_dict(st["state"])
            except Exception as exc:
                if verbose:
                    print(f"  skip {s.name}: state mismatch {exc!r}")
                continue
            g = _score_one(net, cfg, truth, partner, device)

            # UNTRAINED CONTROL for this architecture and truth, cached. An
            # untrained net is not at zero on this measure either — it responds
            # to pixel statistics, and those have their own ordering.
            key = (cfg.n_nodes, truth)
            if key not in base_cache:
                vals = []
                for sd in range(3):
                    nb = spot_model.build(
                        dataclasses.replace(cfg, seed=cfg.seed + 977 * sd)).to(device)
                    vals.append(_score_one(nb, cfg, truth, partner, device)["grade"])
                    del nb
                base_cache[key] = float(np.mean([v for v in vals if v is not None]
                                                or [0.0]))
            row = {"cell": d.name, "n_nodes": cfg.n_nodes,
                   "batch_size": cfg.batch_size, "truth": truth,
                   "partner": partner, "step": int(st.get("step", 0)),
                   "grade": g["grade"], "grade_p": g["grade_p"],
                   "grade_shapes": g["grade_shapes"],
                   "grade_untrained": round(base_cache[key], 4),
                   "grade_excess": (None if g["grade"] is None else
                                    round(g["grade"] - base_cache[key], 4))}
            rows.append(row)
            # APPENDED IMMEDIATELY. Killing the run mid-catch-up now costs the
            # snapshot in flight and nothing else: the next start reads what is
            # already here and skips it. Holding results in memory meant a kill
            # threw away every minute spent.
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            done_n += 1
            if verbose and (done_n % 10 == 0 or done_n == todo):
                rate = (time.time() - t_start) / max(1, done_n)
                left = (todo - done_n) * rate / 60.0
                ruler = ("n/a" if row["grade_excess"] is None
                         else f"{row['grade_excess']:+.2f}")
                print(f"  {done_n}/{todo} snapshots · {left:.0f} min left · "
                      f"latest {row['truth']} step {row['step']:,} "
                      f"ruler {ruler}")
            del net
            if device == "cuda":
                torch.cuda.empty_cache()
        if verbose and snaps:
            print(f"  {d.name:<34s} {len(snaps)} snapshots")

    print(f"\n[spot] ruler over history done: {len(rows)} new rows -> {out_path}")

    if rows:
        print("\nRULER OVER DEPTH  (above an untrained net; +1 grades by "
              "difference, 0 treats all non-truth alike)")
        bands = [(0, 500), (500, 2_000), (2_000, 10_000), (10_000, 10 ** 9)]
        print(f'{"steps":>16s} {"n":>5s} {"ruler":>8s} {"untrained":>10s} '
              f'{"excess":>8s} {"p<=.05":>8s}')
        for lo, hi in bands:
            g = [r for r in rows if lo <= r["step"] < hi
                 and r["grade"] is not None]
            if not g:
                continue
            sig = sum(1 for r in g if (r["grade_p"] or 1) <= 0.05)
            print(f'{lo:>7,}-{hi if hi < 10**9 else "":<8} {len(g):>5d} '
                  f'{np.mean([r["grade"] for r in g]):>+8.3f} '
                  f'{np.mean([r["grade_untrained"] for r in g]):>+10.3f} '
                  f'{np.mean([r["grade_excess"] for r in g]):>+8.3f} '
                  f'{sig:>4d}/{len(g):<4d}')
    return 0


def _already_scored() -> set:
    """(cell, step) pairs that already have a ruler reading on disk."""
    from spot import paths
    p = paths.mirror_dir(create=False) / "regrade.jsonl"
    done = set()
    if not p.is_file():
        return done
    try:
        for ln in p.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
                done.add((r.get("cell"), int(r.get("step") or 0)))
            except (ValueError, TypeError):
                continue
    except OSError:
        pass
    return done


def pending(verbose: bool = False) -> list:
    """Snapshots with no ruler reading yet, deepest first.

    Deepest first because a late snapshot says more about whether the premise
    is coming true than an early one does, and if the backfill is interrupted
    the rows that landed are the informative ones.
    """
    from spot import paths
    deep = paths.deep_dir(create=False)
    if not deep.exists():
        return []
    done = _already_scored()
    out = []
    for d in sorted(deep.glob("*")):
        if not d.is_dir() or not (d / "models").is_dir():
            continue
        for s in (d / "models").glob("step_*.pt"):
            try:
                step = int(s.stem.split("_")[1])
            except (IndexError, ValueError):
                continue
            if (d.name, step) not in done:
                out.append((step, d.name, s))
    out.sort(reverse=True)
    if verbose and out:
        print(f"[spot] ruler history: {len(out)} snapshots to backfill, "
              f"one after each cell — training is not held up for it")
    return [s for _step, _cell, s in out]


_BASE_CACHE: dict = {}


def score_snapshot(snap_path, device=None) -> dict | None:
    """Score ONE saved snapshot and append its row. Returns the row, or None.

    This is what deep.py calls between cells. Never raises: a backfill must not
    be able to take down a run that is otherwise fine.
    """
    import torch
    from spot import model as spot_model
    from spot import paths
    from spot.config import SpotConfig
    from spot.solids import ALL_FIGURES

    try:
        if device is None:
            from spot import device as device_mod
            device = device_mod.resolve()   # proven by a real kernel
        st = torch.load(snap_path, map_location=device, weights_only=False)
        truth = st.get("truth")
        if truth not in ALL_FIGURES:
            return None
        partner = st.get("partner") or None
        cfg = dataclasses.replace(SpotConfig(),
                                  n_nodes=int(st.get("n_nodes", 1)),
                                  batch_size=int(st.get("batch_size", 1)))
        net = spot_model.build(cfg).to(device)
        net.load_state_dict(st["state"])
        g = _score_one(net, cfg, truth, partner, device)

        key = (cfg.n_nodes, truth)
        if key not in _BASE_CACHE:
            vals = []
            for sd in range(3):
                nb = spot_model.build(
                    dataclasses.replace(cfg, seed=cfg.seed + 977 * sd)).to(device)
                v = _score_one(nb, cfg, truth, partner, device)["grade"]
                if v is not None:
                    vals.append(v)
                del nb
            _BASE_CACHE[key] = float(np.mean(vals or [0.0]))
        base = _BASE_CACHE[key]
        row = {"cell": Path(snap_path).parent.parent.name,
               "n_nodes": cfg.n_nodes, "batch_size": cfg.batch_size,
               "truth": truth, "partner": partner,
               "step": int(st.get("step", 0)),
               "grade": g["grade"], "grade_p": g["grade_p"],
               "grade_shapes": g["grade_shapes"],
               "grade_untrained": round(base, 4),
               "grade_excess": (None if g["grade"] is None
                                else round(g["grade"] - base, 4))}
        with (paths.mirror_dir() / "regrade.jsonl").open(
                "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        del net
        if device == "cuda":
            torch.cuda.empty_cache()
        return row
    except Exception:
        return None


def catch_up(verbose: bool = True) -> int:
    """The whole backfill in one go. NOT used by the run — deep.py interleaves
    it instead. Kept for scoring a tree by hand without training."""
    from spot import paths
    deep = paths.deep_dir(create=False)
    if not deep.exists():
        return 0
    done = _already_scored()
    pending = 0
    for d in deep.glob("*"):
        if not d.is_dir() or not (d / "models").is_dir():
            continue
        for s in (d / "models").glob("step_*.pt"):
            try:
                step = int(s.stem.split("_")[1])
            except (IndexError, ValueError):
                continue
            if (d.name, step) not in done:
                pending += 1
    if not pending:
        return 0
    if verbose:
        print(f"[spot] ruler catch-up: {pending} saved snapshots have no "
              f"reading yet — scoring them once, then training starts")
    t0 = time.time()
    rc = regrade(verbose=verbose, skip=done)
    if verbose:
        print(f"[spot] catch-up took {(time.time() - t0) / 60:.1f} min")
    return rc
