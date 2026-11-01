# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/profile_run.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/profile_run.py
#  Used by   : PROFILE.bat (seconds, no side effects on runs/).
#  Uses      : torch (guarded); spot/{config,truth,compose,prefetch,model,
#              balance,battery,train}.
#  Description:
#    WHERE THE TIME ACTUALLY GOES, measured on THIS machine.
#
#    WHY IT EXISTS. The run is slow and every explanation offered so far was an
#    extrapolation from numbers measured somewhere else — a 2-core sandbox with
#    no GPU. From that I concluded first that data generation was the bound,
#    then that the prefetch was doing nothing in parallel. Both were arithmetic
#    on a borrowed constant, and the second was wrong on its face: threads give
#    1.71x on two cores here, so they clearly do parallelise.
#
#    A slow run has exactly four candidate causes and they call for opposite
#    fixes, so guessing between them is worthless:
#
#      CANVAS GENERATION     the CPU cannot feed the GPU. Fix: cheaper void, or
#                            more workers, or processes instead of threads.
#      THE PREFETCH          workers exist but do not overlap (GIL-bound, or
#                            starved by torch's own threads). Fix: processes.
#      THE GPU STEP          the model itself is the cost. Fix: nothing to do
#                            about the data at all.
#      PER-RUNG EVALUATION   the 199-shuffle permutation null, six mask images,
#                            the untrained baseline — a fixed cost paid 735
#                            times across the full ladder. Fix: cheapen the
#                            evaluation, which changes no training.
#
#    This measures all four separately and prints the split, so the next change
#    is aimed at whichever one is actually large.
#  User intention (Andrew 2026-07-25): "it is running slow see what is up."
# ============================================================================
from __future__ import annotations

import os
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def _bar(label, seconds, total, width=34):
    frac = 0.0 if total <= 0 else seconds / total
    fill = int(round(frac * width))
    return f"  {label:<26} {seconds:7.2f}s  {frac*100:5.1f}%  |{'#'*fill}{' '*(width-fill)}|"


def main(batch: int = 8, steps: int = 30) -> int:
    from spot.config import SpotConfig
    from spot.truth import load_truth
    from spot import compose
    from spot.prefetch import BatchFeeder, resolve_workers

    cfg = SpotConfig()
    truth = sorted((ROOT / "truth").glob("t*.png"))[0]
    ta = load_truth(truth, cfg.image_size, cfg.channels)["array"]

    print("=" * 78)
    print("SPOT PROFILE — where the time goes on THIS machine")
    print("=" * 78)
    try:
        import torch
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        name = torch.cuda.get_device_name(0) if dev == "cuda" else "cpu"
    except Exception:
        torch, dev, name = None, "cpu", "cpu (torch missing)"
    print(f"  device        : {name}")
    print(f"  cpu cores     : {os.cpu_count()}   prefetch workers: {resolve_workers()}")
    print(f"  canvas        : {cfg.image_size * cfg.aug_context_canvas_multiplier}px"
          f"   batch under test: {batch}   steps: {steps}")
    print()

    # ---- 1. ONE CANVAS, serial ------------------------------------------
    compose.positive(ta, cfg, 0, "warm"); compose.negative(cfg, 0, "warm")
    t0 = time.perf_counter()
    for i in range(40):
        compose.positive(ta, cfg, 5_000 + i, "prof")
        compose.negative(cfg, 5_000 + i, "prof")
    per_canvas = (time.perf_counter() - t0) / 80
    print(f"  1. one canvas, serial          : {per_canvas*1000:6.2f} ms"
          f"   ({1/per_canvas:6.0f} canvases/s on one thread)")

    # ---- 2. THE FEEDER, serial vs threaded ------------------------------
    def rate(workers):
        f = BatchFeeder(ta, cfg, batch, 0, workers=workers)
        f.next_batch()                                  # warm the pool
        t = time.perf_counter(); n = 0
        while time.perf_counter() - t < 3.0:
            f.next_batch(); n += 1
        r = n / (time.perf_counter() - t)
        f.close()
        return r

    serial = rate(0)
    threaded = rate(None)
    speedup = threaded / max(serial, 1e-9)
    print(f"  2. feeder, serial              : {serial:6.2f} batches/s")
    print(f"     feeder, {resolve_workers():>2} threads          : {threaded:6.2f} batches/s"
          f"   -> {speedup:.2f}x")
    if speedup < 1.5:
        print("     ^^ THREADS ARE NOT HELPING — GIL-bound or starved. Processes would.")
    data_per_step = 1.0 / max(threaded, 1e-9)

    # ---- 2b. THE GPU CANVAS BUILDER vs the numpy one --------------------
    try:
        from spot import gpu_compose as _G
        from spot import pool as _P
        _G._CHOICE.clear()
        which, cpu_rate, gpu_rate = _G.choose_source(
            cfg, ta, _P.load_pool(cfg), dev, batch, verbose=False)
        print(f"  2b. canvases, numpy path       : {cpu_rate:6.2f} batches/s")
        print(f"      canvases, torch on {dev:<6}    : {gpu_rate:6.2f} batches/s"
              f"   -> {which.upper()}"
              f"  ({max(cpu_rate, gpu_rate)/max(min(cpu_rate, gpu_rate),1e-9):.1f}x)")
    except Exception as exc:
        print(f"  2b. gpu canvas path            : unavailable ({exc!r})")

    # ---- 3. THE GPU STEP, with data already in hand ---------------------
    gpu_per_step = float("nan")
    if torch is not None:
        from spot import model as spot_model
        from spot.balance import FluidBalance
        net = spot_model.build(replace(cfg, batch_size=batch)).to(dev)
        opt = torch.optim.SGD(net.parameters(), lr=cfg.lr, momentum=cfg.momentum)
        bal = FluidBalance(cfg)
        f = BatchFeeder(ta, cfg, batch, 0, workers=None)
        canv, tmap = f.next_batch()
        x = torch.from_numpy(canv).to(dev)
        tm = torch.from_numpy(tmap).to(dev)
        for _ in range(3):                              # warm cudnn autotune
            opt.zero_grad(set_to_none=True)
            (torch.ones_like(tm) * (net.pixel_map(x) - tm).pow(2)).mean().backward()
            opt.step()
        if dev == "cuda":
            torch.cuda.synchronize()
        t = time.perf_counter()
        for _ in range(steps):
            opt.zero_grad(set_to_none=True)
            pmap = net.pixel_map(x)
            wp, wn = bal.weights(float((tm > 0).float().mean().item()))
            w = torch.where(tm > 0, torch.full_like(tm, wp), torch.full_like(tm, wn))
            (w * (pmap - tm).pow(2)).mean().backward()
            opt.step()
        if dev == "cuda":
            torch.cuda.synchronize()
        gpu_per_step = (time.perf_counter() - t) / steps
        f.close()
        del net, opt
        if dev == "cuda":
            torch.cuda.empty_cache()
        print(f"  3. GPU step, data in hand      : {gpu_per_step*1000:6.2f} ms/step")

    # ---- 4. THE PER-RUNG EVALUATION -------------------------------------
    eval_s = float("nan")
    try:
        from spot.battery import _concept_classes_for
        from spot.train import train
        cc, cmask, csrc = _concept_classes_for(cfg, ROOT / "probes")
        out = ROOT / "runs" / "_profile"
        out.mkdir(parents=True, exist_ok=True)
        c2 = replace(cfg, n_nodes=1, batch_size=1, norm="none", init_gain=1.0)
        t = time.perf_counter()
        train(c2, truth, out, steps=2, concept_classes=cc, concept_masks=cmask,
              concept_sources=csrc)
        two_steps = time.perf_counter() - t
        # two steps of training is negligible; what is left is the evaluation
        eval_s = max(0.0, two_steps - 2 * (data_per_step + (gpu_per_step or 0)))
        print(f"  4. per-rung evaluation         : {eval_s:6.2f}s"
              f"   (paid once per rung per model)")
        import shutil
        shutil.rmtree(out, ignore_errors=True)
    except Exception as exc:
        print(f"  4. per-rung evaluation         : could not measure ({exc!r})")

    # ---- the verdict ----------------------------------------------------
    print()
    print("  WHERE A TRAINING STEP'S TIME GOES AT THIS BATCH")
    step_total = data_per_step + (0.0 if gpu_per_step != gpu_per_step else gpu_per_step)
    print(_bar("waiting on canvases", data_per_step, step_total))
    if gpu_per_step == gpu_per_step:
        print(_bar("the GPU step itself", gpu_per_step, step_total))
    print(f"  {'':<26} {step_total:7.2f}s per step total")
    print()
    if data_per_step > 4 * (gpu_per_step if gpu_per_step == gpu_per_step else 0):
        print("  VERDICT: the GPU is idle waiting for canvases. The fix belongs in")
        print("           data generation — cheaper void, or processes instead of")
        print("           threads if the speedup above is under ~1.5x.")
    elif gpu_per_step == gpu_per_step and gpu_per_step > data_per_step:
        print("  VERDICT: the model step dominates. Data generation is not the")
        print("           problem and speeding it up would buy nothing.")
    else:
        print("  VERDICT: data and compute are comparable; both would need work.")
    if eval_s == eval_s and eval_s > 2.0:
        print(f"  ALSO   : {eval_s:.1f}s of evaluation per rung x 735 rungs in the full"
              f" ladder\n           = {eval_s*735/3600:.1f} hours of pure measurement.")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    import sys
    b = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    raise SystemExit(main(batch=b))
