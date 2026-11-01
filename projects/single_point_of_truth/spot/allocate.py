from __future__ import annotations

# The floor is a share of the EVEN split, not an absolute number of steps, so
# it scales with the pass and with the grid size without anybody retuning it.
# 0.25 means the quietest cell still advances a quarter as fast as an even
# split would carry it — slow enough to free real budget, fast enough that a
# late mover is still reachable rather than frozen out.
DEFAULT_FLOOR = 0.25

# How much of the signal is CHANGE rather than level. At 0.5 they are equal
# partners: a cell that has moved a lot and stopped, and a cell that has moved
# little but is moving now, attract comparable budget.
DEFAULT_MOTION = 0.5


def activity(cur: dict, prev: dict | None, motion: float = DEFAULT_MOTION) -> float:
    """How much this cell is telling us, from its last two rows.

    Built from the two numbers the experiment reports and nothing else:
      finds_excess   how far above an untrained net of the same shape
      false alarm    how much of that leaks onto a figure it has never seen

    IT WEIGHTS ON EXCESS, NOT ON SIGMA, and that is a correction. Sigma divides
    by a spread estimated from a handful of inits; in the 2026-07-26 run one
    node count drew three unusually similar inits, its denominator collapsed to
    0.054, and its sigma read +9.4 while its raw finds was no better than its
    neighbours'. The allocator believed it and handed that row nearly twice the
    depth of every other — 581-721 steps against 309-386. A budget decision must
    not rest on the noise in a small variance estimate.

    Both terms are clipped at zero: a cell scoring BELOW untrained is evidence
    of nothing, not evidence of something interesting, and letting a large
    negative attract budget would reward noise.
    """
    def level(r):
        if not r:
            return 0.0
        ex = r.get("mem_finds_image_excess")
        # a cell that finds its figure AND does not leak onto unseen ones is
        # the interesting one; leaking is discounted, not punished into zero
        fa = r.get("test_false_alarm_ratio")
        keep = 1.0 if fa is None else max(0.25, 1.0 - max(0.0, float(fa)))
        return max(0.0, float(ex or 0.0)) * keep

    now = level(cur)
    was = level(prev)
    change = abs(now - was)
    return (1.0 - motion) * now + motion * change


def weights(activities: dict, floor: float = DEFAULT_FLOOR) -> dict:
    """Activity -> a weight per cell, floored and normalised to mean 1.0.

    Mean 1.0 means a weight IS a multiple of the even share, so the numbers are
    readable on the console: 1.0 is "exactly its share", 2.0 is "twice".
    """
    if not activities:
        return {}
    hi = max(activities.values())
    n = len(activities)
    if hi <= 1e-9:
        # NOTHING HAS HAPPENED ANYWHERE YET — which is the state of every run at
        # the first pass. An even split is the right answer then, and falling
        # back to it explicitly stops a divide-by-nothing from inventing a
        # preference out of floating-point dust.
        return {k: 1.0 for k in activities}
    raw = {k: floor + (1.0 - floor) * (v / hi) for k, v in activities.items()}
    s = sum(raw.values())
    return {k: v * n / s for k, v in raw.items()}


def allocate(total: int, w: dict) -> dict:
    """Split `total` steps by weight. Sums to EXACTLY `total`.

    Largest-remainder, so the rounding error is distributed rather than
    accumulated on whichever cell happens to be last in the dictionary.
    """
    if not w or total <= 0:
        return {k: 0 for k in w}
    s = sum(w.values()) or 1.0
    exact = {k: total * v / s for k, v in w.items()}
    out = {k: int(v) for k, v in exact.items()}
    left = total - sum(out.values())
    if left > 0:
        order = sorted(exact, key=lambda k: exact[k] - out[k], reverse=True)
        for k in order[:left]:
            out[k] += 1
    return out


def plan(cells: list, current: dict, previous: dict, total: int,
         floor: float = DEFAULT_FLOOR, motion: float = DEFAULT_MOTION) -> tuple[dict, dict]:
    """The whole decision for one pass.

    `cells` are opaque keys; `current`/`previous` map key -> the cell's last and
    second-to-last report row (either may be missing). Returns
    (steps_per_cell, weight_per_cell) — the weights come back so the console can
    show WHY the budget went where it did rather than only where it went.
    """
    acts = {c: activity(current.get(c), previous.get(c), motion) for c in cells}
    w = weights(acts, floor)
    return allocate(total, w), w
