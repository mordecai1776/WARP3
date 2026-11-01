# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/capacity.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/capacity.py
#  Used by   : deep.py (builds the model ladder), tests.
#  Uses      : torch (guarded); spot/{config,model,balance}. Deliberately NOT
#              compose/truth — see _try_batch on why the probe's data is
#              synthetic.
#  Description:
#    WHAT CAN THIS MACHINE ACTUALLY HOLD — measured on the real device, with a
#    real training step, at each node count.
#
#    WHY THIS EXISTS. The ladder was the string "1:1,4:2,13:4,13:1". Batch
#    stopped at 4 because a 4 had been typed, not because anything ran out of
#    memory. Nothing had ever asked the GPU a question. That is exactly the
#    hard limit the project's Adaptive principle forbids: the number should
#    come from the machine, and the design should make the constant
#    unnecessary.
#
#    HOW THE CEILING IS FOUND. The batch ladder (1, 2, 4 ... MAX_BATCH) is
#    walked at each node count and the search stops at the first size that does
#    not fit. Four details matter:
#
#      A REAL STEP, NOT A FORWARD PASS. Peak memory is in the BACKWARD pass —
#      the stored activations plus the gradient plus the optimizer state. A
#      probe that only ran forward would report a ceiling roughly double the
#      truth and OOM hours into the run.
#
#      THE SEARCH IS BOUNDED BY MAX_BATCH, NOT BY OOM. It used to double until
#      CUDA refused and then binary-search the gap. That found ~3,500 on a
#      1-node model and took minutes to do it — a true answer to the wrong
#      question, since a step at that batch needs 90 seconds of canvas
#      generation. See MAX_BATCH below for the arithmetic.
#
#      MARGIN ONLY WHERE MEMORY ACTUALLY BOUND US. If the ladder reaches the cap
#      without the GPU objecting, the cap is the limit and there is nothing to
#      back off from; shaving 25% off a number the hardware never questioned
#      would silently shrink the experiment. When a real OOM is hit, the answer
#      IS scaled back and re-verified over several consecutive steps, because
#      the peak is not constant — evaluation probes and the mask visualisation
#      allocate on top of the training step, and fragmentation grows over a week.
#
#      PER NODE COUNT. A 13-node model holds far less than a 1-node one, so a
#      single global ceiling would either waste the small models' capacity or
#      kill the big ones.
#
#    ON CPU there is no OOM to find — the process would swap and crawl instead
#    of failing — so the ceiling comes from a memory estimate and a modest cap.
#    Reported honestly as "estimated", never as a measurement.
#  User intention (Andrew 2026-07-25):
#    "Its batch size should go up to where the computer can handle and then
#    increase node count ... let the batch hit the ceiling then when the node
#    count changes set it back to one and then let it hit the ceiling, and do
#    so for every node change."
# ============================================================================
from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# THE PRACTICAL CAP — the one number you change.
#
# Andrew asked for batch to climb "to where the computer can handle". Built as
# a pure VRAM search, that is ~3,500 on a 1-node model: this network stores only
# ~1.0 MB of activations per sample, so 8 GB holds an enormous batch. But
# holding it is not handling it. A step needs 2*batch canvases at ~11 ms each,
# so at the VRAM ceiling the run manages ONE STEP EVERY NINETY SECONDS — about
# 6,700 steps in a week, against a grok window at 10^5. The memory ceiling is
# real and unusable.
#
# So the cap is set by DEPTH instead. Measured throughput last run was ~441
# canvases/s; five node counts sharing a week gives, per configuration:
#
#     cap  32 -> 423,000 steps each     cap 128 -> 105,000
#     cap  64 -> 210,000 steps each     cap 256 ->  52,000
#
# 64 keeps every configuration comfortably past 10^5 where the grok window
# opens, and is 16x the batch 4 this all started from. VRAM is still probed —
# the cap only bounds the search, and a node count that cannot fit 64 gets its
# own lower ceiling measured, so nothing here overrides the hardware.
#
# CHANGE IT HERE, or pass --max-batch on the bat command line.
MAX_BATCH = 64


def _try_batch(cfg, n_nodes: int, batch: int, steps: int = 3) -> bool:
    """Run `steps` REAL training steps at this batch. True if they all fit.

    Real means forward, loss, backward and an optimizer step, because that is
    where the memory peak is. Anything less measures the wrong thing.

    THE DATA IS SYNTHETIC, AND THAT IS NOT A SHORTCUT. Memory depends on tensor
    SHAPE and DTYPE, not on what the pixels contain — a random tensor of the
    same shape allocates exactly what a real canvas would. The first version of
    this probe built real canvases through compose.positive/negative, which
    cost ~11 ms each. A trial is 2*batch of them per step, and the search does
    ~60 trials-worth of work per node count, so probing a card that fails near
    batch 512 meant roughly 30,000 canvases — over a minute PER NODE COUNT, and
    the whole probe ran past four minutes with nothing to show. That was pure
    waste: none of those pixels affected the answer.

    The target map is drawn from the same +1/-1 alphabet as a real one so the
    loss, the weighting and the backward graph are the shapes they will be in
    the run.
    """
    import torch
    from spot import model as spot_model
    from spot.balance import FluidBalance

    c = replace(cfg, n_nodes=int(n_nodes), batch_size=int(batch))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    px = c.image_size * max(1, int(c.aug_context_canvas_multiplier))
    net = opt = None
    try:
        net = spot_model.build(c).to(dev)
        opt = torch.optim.SGD(net.parameters(), lr=c.lr, momentum=c.momentum)
        bal = FluidBalance(c)
        for _s in range(steps):
            x = torch.rand(2 * batch, c.channels, px, px, device=dev) * 2 - 1
            tm = torch.where(
                torch.rand(2 * batch, px, px, device=dev) < 0.15,
                torch.ones(2 * batch, px, px, device=dev),
                -torch.ones(2 * batch, px, px, device=dev))
            opt.zero_grad(set_to_none=True)
            pmap = net.pixel_map(x)
            wp, wn = bal.weights(float((tm > 0).float().mean().item()))
            w = torch.where(tm > 0, torch.full_like(tm, wp), torch.full_like(tm, wn))
            loss = (w * (pmap - tm).pow(2)).mean()
            loss.backward()
            opt.step()
        return True
    except (RuntimeError, MemoryError) as exc:
        # Only out-of-memory counts as "too big". Any other RuntimeError is a
        # real bug and must not be silently reported as a capacity limit —
        # that would quietly cap the whole experiment at batch 1 and look like
        # a small GPU.
        msg = repr(exc).lower()
        if "out of memory" in msg or "alloc" in msg or isinstance(exc, MemoryError):
            return False
        raise
    finally:
        del net, opt
        try:
            import torch as _t
            if _t.cuda.is_available():
                _t.cuda.empty_cache()
        except Exception:
            pass


def _estimate_cpu_ceiling(cfg, n_nodes: int) -> int:
    """No OOM to find on CPU — it swaps instead of failing. Estimate from the
    activation footprint and cap modestly, and say it is an estimate."""
    px = (cfg.image_size * max(1, cfg.aug_context_canvas_multiplier)) ** 2
    per_sample = px * cfg.channels * 4 * (8 + 4 * max(1, n_nodes))   # bytes, rough
    budget = 1.5e9
    return max(1, min(64, int(budget / max(1.0, per_sample * 2))))


def probe_max_batch(cfg, n_nodes: int, margin: float = 0.75,
                    verbose: bool = True, cap: int = None) -> dict:
    """The largest batch this machine runs reliably at `n_nodes`.

    Returns the answer AND how it was reached, because a capacity number with
    no provenance is indistinguishable from another typed constant.
    """
    cap = int(cap or MAX_BATCH)
    try:
        import torch
        cuda = torch.cuda.is_available()
    except Exception:
        cuda = False

    if not cuda:
        est = min(cap, _estimate_cpu_ceiling(cfg, n_nodes))
        if verbose:
            print(f"  n{n_nodes}: no CUDA — estimated ceiling batch {est} "
                  f"(estimate, not a measurement)")
        return {"n_nodes": n_nodes, "max_batch": est, "method": "cpu-estimate",
                "largest_ok": est, "first_fail": None, "device": "cpu"}

    import torch
    dev_name = torch.cuda.get_device_name(0)

    # WALK THE LADDER UP TO THE CAP, and stop at the first size that does not
    # fit. No doubling into the thousands: the cap already bounds the search, so
    # the probe is a handful of small trials per node count instead of a
    # multi-minute climb toward an unusable ceiling.
    ok, fail = 0, None
    for b in batch_ladder(cap):
        if verbose:
            print(f"    n{n_nodes}: trying batch {b}...", flush=True)
        if _try_batch(cfg, n_nodes, b):
            ok = b
        else:
            fail = b
            break
    if ok == 0:
        if verbose:
            print(f"  n{n_nodes}: batch 1 does not fit — running at 1 anyway")
        return {"n_nodes": n_nodes, "max_batch": 1, "method": "floor",
                "largest_ok": 0, "first_fail": 1, "device": dev_name}

    # MARGIN ONLY WHERE THE HARDWARE ACTUALLY BOUND US. If the ladder reached
    # the cap with room to spare, the cap is the limit and there is nothing to
    # back off from — shaving 25% off a number the GPU never objected to would
    # just quietly shrink the experiment.
    if fail is None:
        chosen = ok
        method = "cap"
    else:
        chosen = max(1, int(ok * margin))
        while chosen > 1 and not _try_batch(cfg, n_nodes, chosen, steps=6):
            chosen = max(1, chosen // 2)
        method = "vram-bound"

    if verbose:
        why = (f"hit the cap of {cap}" if fail is None
               else f"ran out of memory at {fail}, backed off {margin:.0%}")
        print(f"  n{n_nodes}: largest that ran = {ok} ({why}) -> batch {chosen}")
    return {"n_nodes": n_nodes, "max_batch": chosen, "method": method,
            "largest_ok": ok, "first_fail": fail, "margin": margin,
            "cap": cap, "device": dev_name}


def batch_ladder(max_batch: int) -> list:
    """1 up to the ceiling, doubling — and the ceiling itself, exactly.

    NOT +1 STEPS. The earlier sweep stepped batch by one, which at a ceiling of
    128 would be 128 configurations for a single node count; the week would be
    split so thin that no model left the first few rungs. Doubling is the same
    log spacing the STEP ladder already uses, so the two axes are read the same
    way, and it keeps the number of configurations proportional to the DECADES
    of capacity rather than to its raw size.
    """
    m = max(1, int(max_batch))
    out, b = [], 1
    while b < m:
        out.append(b)
        b *= 2
    out.append(m)
    return out


def node_ladder(max_nodes: int = 13) -> list:
    """Node counts, smallest first, doubling to the cap and including it."""
    m = max(1, int(max_nodes))
    out, n = [], 1
    while n < m:
        out.append(n)
        n *= 2
    out.append(m)
    return sorted(set(out))


def plan(cfg, nodes=None, cache_path=None, verbose=True, cap=None) -> dict:
    """The full ladder: for EVERY node count, batch climbs 1 -> that node's own
    ceiling, then the node count changes and batch starts again at 1.

    Cached to disk, keyed by device and by everything that moves the memory
    footprint. Probing costs a minute or two and pushes the card to OOM on
    purpose; doing that on every launch of a resumable week-long run would be
    both slow and needlessly risky.
    """
    nodes = list(nodes) if nodes else node_ladder()
    cap = int(cap or MAX_BATCH)
    key = {"device": None, "cap": cap, "image_size": cfg.image_size,
           "canvas_mult": cfg.aug_context_canvas_multiplier,
           "channels": cfg.channels, "norm": cfg.norm,
           "activation": cfg.activation, "nodes": nodes}
    try:
        import torch
        key["device"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
    except Exception:
        key["device"] = "cpu"

    cache_path = Path(cache_path) if cache_path else (ROOT / "runs" / "capacity.json")
    if cache_path.is_file():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("key") == key:
                if verbose:
                    print(f"  capacity: reusing measurement from {cache_path.name}")
                return cached
        except (OSError, ValueError):
            pass

    if verbose:
        print("=" * 74)
        print("CAPACITY PROBE — asking this machine what it can actually hold")
        print(f"  batch ladder 1..{cap} per node count; a node that cannot fit "
              f"{cap} gets its own measured ceiling")
        print("=" * 74)
    t0 = time.time()
    ceilings = {}
    for n in nodes:
        ceilings[str(n)] = probe_max_batch(cfg, n, verbose=verbose, cap=cap)
    specs = []
    for n in nodes:                                  # node ascending
        for b in batch_ladder(ceilings[str(n)]["max_batch"]):   # batch 1 -> ceiling
            specs.append({"n_nodes": n, "batch_size": b})
    out = {"key": key, "ceilings": ceilings, "specs": specs,
           "probe_seconds": round(time.time() - t0, 1)}
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    except OSError:
        pass
    if verbose:
        print(f"\n  ladder: {len(specs)} configurations "
              f"(probe took {out['probe_seconds']}s)")
        for n in nodes:
            print(f"    node {n:<3} batch {batch_ladder(ceilings[str(n)]['max_batch'])}")
        print("=" * 74)
    return out


def main() -> int:
    from spot.config import SpotConfig
    plan(SpotConfig())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
