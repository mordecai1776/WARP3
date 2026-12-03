# WARP3/projects/pop_growth_lab/lab/refine.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/refine.py
#  Used by   : lab/refine_run.py, tests.
#  Uses      : lab/real.py (RealStuck: one of the Eye's kept pairs, READ ONLY, as a lab task), lab/shapes.py
#              (build), lab/measure.py (unseen), lab/cost.py (weights_in_use), lab/stuck.py (ROWS, batch_seed),
#              lab/best.py (the lab's current best settings), lab/relate.py (one_answer); behemoth_eye/eye/keep_if_better.py (share_noise);
#              stdlib time.
#  Description:
#    THE LAB AS A WAY TO REFINE ONE OF THE EYE'S CONCEPT PAIRS. A kept pair is read (never written) and its own
#    held rows are split: half to teach on, half never shown and used as the measure. Then, on copies:
#      as it is              - the pair's own network, measured;
#      taught on             - a copy taught on for the time given, left to its own growth and removals;
#      fresh from one node   - a new network of the Eye's kind taught from one node for the same time;
#      fresh, the lab's best - the same, born with the lab's current best settings (lab/best.py), when there are any.
#    A way is BETTER only when it is MORE right on the rows never shown than the strongest of three yardsticks -
#    always saying the commoner answer, the pair as it is, a fresh network - AND uses no more weights than the
#    pair (Andrew 2026-11-27 17:31: more right with less, no allowance for "close"; 2026-11-28 00:41: "a measure
#    of what is better to relate to" - lab/relate.py showed the pair as it is was a sound yardstick for 5 of 30). It is also said whether the gain is past that reading's own noise (the Eye's
#    rule, eye/keep_if_better.py). The best of the better ways is the refined pair: `proposal` gives its kept
#    form, for the Eye to take in by its own hand and judge in place. Nothing here touches the Eye's book.
#  User intention (Andrew, 2026-11-27 22:51): "We need to have the internals of the eyes concept pairs update
#    with the current best from the lab and have the lab as a way to refine concept pairs."
# ============================================================================
"""Refine one of the Eye's kept pairs on copies; say which way is more right with less."""
from __future__ import annotations

import time

from .cost import weights_in_use
from .measure import unseen
from .shapes import build
from .stuck import ROWS, batch_seed


def teach(net, task, seed: int, start: int, seconds: float) -> int:
    """Intention: teach the network on the task for this long; the number of the next batch."""
    began, number = time.monotonic(), int(start)
    while time.monotonic() - began < seconds:
        inputs, spread = task.batch(ROWS, batch_seed(seed, number))
        net.learn(inputs.to(net.device), spread.to(net.device))
        number += 1
    return number


def measured(net, task, seed: int) -> dict:
    """Intention: how right on the rows never shown, and what it uses."""
    seen = unseen(net, task, seed)
    return {"right": seen["right"], "loss": seen["loss"], "nodes": net.nodes(), "weights": weights_in_use(net)}


def better(way: dict, own: dict, strongest: float | None = None) -> bool:
    """Intention: more right with less. With `strongest` (the best share right among always saying the commoner
    answer, the pair as it is, and a fresh network - measured 2026-11-28, results/RELATE.md: the pair as it is
    was a sound yardstick for 5 of 30 pairs, and 12 of 16 "refined" pairs were no better than one answer) the way
    must be MORE right than that and use no more weights than the pair. Without it: at least as right as the
    pair with no more weights, one of them truly better."""
    if strongest is not None:
        return way["right"] > strongest and way["weights"] <= own["weights"]
    return way["right"] >= own["right"] and way["weights"] <= own["weights"] and (way["right"] > own["right"] or way["weights"] < own["weights"])


def past_noise(way: dict, own: dict, rows: int) -> bool:
    """Intention: whether the gain in right is more than that reading's own noise on this many rows."""
    from behemoth_eye.eye.keep_if_better import share_noise
    noise = share_noise(own["right"], rows)
    return noise is not None and way["right"] - own["right"] > noise


class Refined:
    """Intention: one kept pair tried every way - what each way came to, and the best of the better ones."""

    def __init__(self, real, seed: int, seconds: float, best_config=None) -> None:
        """Intention: `real` is the pair as the lab reads it (lab/real.py RealStuck, usable); each way gets the
        same time. `best_config` is the lab's current best settings for a new network, or None."""
        task = real.task
        self.name, self.rows = task.name, len(task.unseen)
        own_net = real.again()
        self.own = measured(own_net, task, seed)
        self.ways, self.nets = {}, {}
        on = real.again()
        on.growth_held = False
        teach(on, task, seed, 0, seconds)
        self._keep("taught on", on, task, seed)
        fresh, number = build(task, seed, (1,), real.device)
        fresh.growth_held = False
        del fresh._offer_removals
        teach(fresh, task, seed, number, seconds)
        self._keep("fresh from one node", fresh, task, seed)
        if best_config is not None:
            best, number = build(task, seed, (1,), real.device, config=best_config)
            best.growth_held = False
            del best._offer_removals
            teach(best, task, seed, number, seconds)
            self._keep("fresh, the lab's best", best, task, seed)
        from .relate import one_answer
        self.one_answer = one_answer([t for _x, t in task.unseen])
        self.strongest = max([self.one_answer, self.own["right"]] + [got["right"] for name, got in self.ways.items() if name.startswith("fresh")])
        for got in self.ways.values():                         # related to the strongest yardstick, not to the pair alone
            got["better"] = better(got, self.own, self.strongest)
        ahead = [name for name, got in self.ways.items() if got["better"]]
        self.best = max(ahead, key=lambda name: (self.ways[name]["right"], -self.ways[name]["weights"])) if ahead else None

    def _keep(self, name: str, net, task, seed: int) -> None:
        """Intention: measure a way and say whether it is better than the pair as it is, and past the noise."""
        got = measured(net, task, seed)
        self.ways[name] = {**got, "better": better(got, self.own), "past_noise": past_noise(got, self.own, self.rows)}
        self.nets[name] = net

    def proposal(self) -> dict | None:
        """Intention: the refined pair's kept form (the best better way's network), or None when no way is better."""
        return None if self.best is None else self.nets[self.best].kept()

    def row(self) -> dict:
        """Intention: what is written down of it."""
        return {"pair": self.name, "unseen_rows": self.rows, "as_it_is": self.own, "ways": self.ways, "best": self.best,
                "one_answer": self.one_answer, "strongest": self.strongest}
