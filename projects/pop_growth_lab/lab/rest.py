# WARP3/projects/pop_growth_lab/lab/rest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/rest.py
#  Used by   : lab/mine.py (read), lab/plug_run.py (taught - and through it the divide, merge, forms and refine
#              runs), lab/carry.py (at_rest: a carried network's stretch ends at rest); tests.
#  Uses      : lab/cost.py (weights_in_use, work), lab/stuck.py (ROWS, batch_seed); stdlib time.
#  Description:
#    A TEACHING ENDS WHEN THE NETWORK RESTS, NOT WHEN A CLOCK SAYS. The lab's runs taught each network for a set
#    number of seconds. Seen in the every-setting sweep (2026-11-28): settings that cannot touch these networks at
#    all (how big a picture is, how many loaders read pictures) "moved" the share right by 0.12 to 0.25 - because
#    the machine was busier at some hours than others, so the same seconds gave fewer batches. A set time
#    measures the machine's load. Here a network is taught until it rests: no node came or went for two of its
#    own stretches, and its loss over the last stretch is no better than the stretch before (the lab's own rule,
#    lab/stuck.py). The seconds a caller gives are only a cap - the user's limit on one teaching - and what ended
#    the teaching is said. It can also end as soon as it has spent more work than a bound (the mine: more work
#    than the best has already lost).
#  User intention (Andrew, project instructions): adaptive - "instead of hard limits ... the design of the
#    program itself is the limitation needed"; 2026-11-28 12:26: "keep building".
# ============================================================================
"""Teach a network until it rests; a time is only a cap."""
from __future__ import annotations

import time

from .cost import weights_in_use, work
from .stuck import ROWS, batch_seed


def at_rest(net, losses: list, grew_at: int) -> bool:
    """Intention: the lab's rest rule - the network's own rule has been asked (two ended epochs), no node came or
    went for two of its stretches, and its loss over the last stretch is no better than over the stretch before."""
    stretch = max(len(net.probe), 1)
    return (net.epoch > 2 and len(losses) - grew_at >= 2 * stretch  # fault: ok two ended epochs is the least the network's own rule needs (lab/stuck.py)
            and sum(losses[-stretch:]) >= sum(losses[-2 * stretch:-stretch]))


def teach_to_rest(net, task, seed: int, start: int, cap: float, work_bound: float | None = None) -> dict:
    """Intention: teach from batch `start` until the network rests; {"batches" (the number of the next batch),
    "work" (weights times batches spent here), "ended": "at rest" | "the cap" | "more work than the best"}."""
    began, losses, grew_at, spent, number, ended = time.monotonic(), [], 0, 0, int(start), "at rest"
    while True:
        weights, nodes = weights_in_use(net), net.nodes()
        inputs, spread = task.batch(ROWS, batch_seed(seed, number))
        losses.append(float(net.learn(inputs.to(net.device), spread.to(net.device))["loss"]))
        number += 1
        spent += work(weights, 1)
        grew_at = len(losses) if net.nodes() != nodes else grew_at
        if at_rest(net, losses, grew_at):
            break
        if work_bound is not None and spent > work_bound:
            ended = "more work than the best"
            break
        if time.monotonic() - began >= cap:
            ended = "the cap"
            break
    return {"batches": number, "work": spent, "ended": ended}
