# WARP3/projects/pop_growth_lab/lab/divide.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/divide.py
#  Used by   : lab/divide_run.py, tests.
#  Uses      : lab/modalities.py (ConceptRung), lab/concept_world.py (WORLD, Learned, Plugged), lab/eye_path.py
#              (concept_network), lab/study.py (watched, steps_of), lab/shapes.py (build), lab/measure.py
#              (unseen), lab/cost.py (weights_in_use, work); behemoth_eye/pairs/node_reading.py (node_outputs,
#              active); torch, math.
#  Description:
#    A HIDDEN CONCEPT DIVIDED OUT OF A CONCEPT. When a concept learns something new inside, a node takes up a
#    job (lab/study.py: a big step in bits with the load moving onto a node). That job may be a lower concept
#    other concepts could use. Here it is divided out:
#      taught_watched - a concept taught from one node with its own growth, read all the way;
#      taker          - the node that took up the load at the biggest step (its share of the answer rose most);
#      NodeSays       - what that node says, as a concept of its own: "is" where the node's output is above
#                       nought, on the same pieces by the same road. Its network is an Eye HIDDEN concept pair
#                       ("hidden:<name>" - a concept found in the data, not yet put into words), and it reads the
#                       piece alone, so it can be offered to any concept;
#      which_of       - on pieces never shown, which known concept the hidden one says the same as (the world's
#                       true parts are known, so this checks whether a real part was found).
#    Once taught it is a Learned like any other and goes into other concepts the Eye's way (lab/concept_world.py).
#  User intention (Andrew, 2026-11-27 18:12): "The eye will treat that as a reason to remake the concept and
#    devide it out into a hidden concept pair"; 20:23: "It becomes something that can be tried everywhere, and is
#    treated like the ones in the eye."
# ============================================================================
"""Find the node that took up a job, make what it says a hidden concept, and say which real part it is."""
from __future__ import annotations

import math

import torch

from behemoth_eye.pairs.node_reading import active, node_outputs

from .concept_world import WORLD
from .cost import weights_in_use, work
from .measure import unseen
from .modalities import ConceptRung
from .shapes import build
from .study import steps_of, watched

READINGS = 32   # fault: ok how many readings a watched teaching is cut into - a measure's own grid


def taught_watched(task, seed: int, seconds: float) -> tuple:
    """Intention: the task's network from one node, left to its own growth, taught for the time given and read
    all the way; (the network, what it came to, its readings)."""
    net, number = build(task, seed, (1,))
    net.growth_held = False
    del net._offer_removals
    readings = watched(net, task, seed, number, READINGS, None, slice_seconds=seconds / READINGS)
    spent = sum(work(before["weights"], after["batches"] - before["batches"]) for before, after in zip(readings, readings[1:]))
    seen = unseen(net, task, seed)
    return net, {"right": seen["right"], "loss": seen["loss"], "bits": seen["loss"] / math.log(2), "nodes": net.nodes(),
                 "weights": weights_in_use(net), "spent": spent, "batches": readings[-1]["batches"]}, readings


def taker(readings: list, net) -> tuple:
    """Intention: (level, index) of the node that took up the load at the biggest step down in bits - the one
    whose share of the answer rose most over that step (a node new at that step counts from nought). With no step
    down, or when that node is gone since, the node carrying most of the answer at the end."""
    steps = steps_of(readings, "bits")
    here = {(level, index) for level in range(int(net.model.max_levels)) for index in active(net.model, level)}
    name = None
    if steps and min(steps) < 0:
        at = min(range(len(steps)), key=lambda i: steps[i])
        before, after = readings[at]["node_share"], readings[at + 1]["node_share"]
        name = max(after, key=lambda n: after[n] - before.get(n, 0.0))
    found = None if name is None else (int(name.split("_")[0][1:]), int(name.split("_")[1][1:]))
    if found not in here:
        last = readings[-1]["node_share"]
        best = max(last, key=last.get)
        found = (int(best.split("_")[0][1:]), int(best.split("_")[1][1:]))
    return found


def part_score(said: torch.Tensor, is_it: torch.Tensor) -> float:
    """Intention: how much a node's yes/no looks like a PART of the concept and not the concept itself. A part
    of "A and B" is certain one way only: where A is not, the concept is not (that side is pure), and where A is,
    the concept may or may not be (that side is mixed). So: how much surer the purer side is than knowing nothing
    of the node (0: no surer than the concept's own commoner answer; 1: certain), times how mixed the other side
    is in bits (0 when it is certain too - then the node IS the
    concept, or its opposite, and scores nothing). Seen 2026-11-28: the node that took the load at the biggest
    step was the whole answer every time, never a part."""
    said, is_it = said.bool(), is_it.bool()
    sides = []
    for side in (said, ~said):
        count = int(side.sum())
        if count == 0:
            return 0.0                                  # it says the same of every piece: no part
        share = float(is_it[side].float().mean())
        mixed = 0.0 if share in (0.0, 1.0) else -(share * math.log2(share) + (1 - share) * math.log2(1 - share))
        sides.append((max(share, 1 - share), mixed))
    whole = float(is_it.float().mean())
    usual = max(whole, 1 - whole)                       # how sure one is of a piece knowing nothing of the node
    if usual >= 1.0:
        return 0.0
    surer = lambda pure: max(pure - usual, 0.0) / (1 - usual)      # 0: no surer than knowing nothing; 1: certain
    (pure_a, mixed_a), (pure_b, mixed_b) = sides
    return max(surer(pure_a) * mixed_b, surer(pure_b) * mixed_a)


def part_taker(net, task, seed: int) -> tuple:
    """Intention: ((level, index) of the active node whose yes/no on the taught pieces looks most like a part of
    the concept, its score) - (None, 0.0) when no node does."""
    rows, spread, _came_by = task.pieces(seed, True)
    model = net.model
    was = model.training
    model.train(False)
    try:
        with torch.no_grad():
            outputs = node_outputs(model, rows.to(net.device).float())[1]
            says = {(level, index): (outputs[level][:, index].float().cpu() > 0)
                    for level in range(int(model.max_levels)) for index in active(model, level)}
    finally:
        model.train(was)
    is_it = spread[:, 0] > 0.5
    scores = {where: part_score(said, is_it) for where, said in says.items()}
    best = max(scores, key=scores.get) if scores else None
    return (best, scores[best]) if best is not None and scores[best] > 0 else (None, 0.0)


class NodeSays(ConceptRung):
    """Intention: what one node of a taught concept says, as a concept of its own on the same pieces - taught to
    an Eye hidden concept pair that reads the piece alone."""

    def __init__(self, parent_task, parent_net, level: int, index: int, name: str) -> None:
        """Intention: the parent's pieces and road; the node whose saying is the lesson; the hidden concept's name."""
        self.parent_task, self.parent_net, self.level, self.index = parent_task, parent_net, int(level), int(index)
        self.name, self.classes, self.width, self.pool = str(name), 2, parent_task.width, parent_task.pool
        self.rung, self.mix, self._says = parent_task.rung, parent_task.mix, {}

    def network(self, name: str, device: str = ""):
        """Intention: an Eye hidden concept pair's "is" network."""
        from .eye_path import concept_network
        return concept_network(name, device, kind="hidden")

    def pieces(self, seed: int, shown: bool) -> tuple:
        """Intention: the parent's pieces with nothing in the tag half (the hidden concept reads the piece alone),
        and for each whether the node says yes (its output above nought) when the parent reads it."""
        from behemoth_eye.eye.space import SPACE_WIDTH
        key = (int(seed), bool(shown))
        if key not in self._says:
            rows, spread, came_by = self.parent_task.pieces(seed, shown)
            said = self.said(rows, spread)
            alone = rows.clone()
            alone[:, -SPACE_WIDTH:] = 0.0
            self._says[key] = (alone, torch.stack([said.float(), (~said).float()], dim=1), came_by)
        return self._says[key]

    def said(self, rows: torch.Tensor, spread: torch.Tensor) -> torch.Tensor:
        """Intention: for each of the parent's pieces, whether this hidden concept is there - here, whether the
        node says yes (its output above nought) when the parent reads the piece. (lab/subgroups.py GroupSays
        gives another answer: whether the piece lies in one subgroup.)"""
        model = self.parent_net.model
        was = model.training
        model.train(False)
        try:
            with torch.no_grad():
                out = node_outputs(model, rows.to(self.parent_net.device).float())[1][self.level][:, self.index].float().cpu()
        finally:
            model.train(was)
        return out > 0

    def splits(self, seed: int) -> bool:
        """Intention: whether the node says yes on some taught pieces and no on others - a node that says the same
        of every piece is no concept."""
        said = self.pieces(seed, True)[1][:, 0]
        return 0.0 < float(said.mean()) < 1.0


def which_of(task, seed: int, world: dict = WORLD) -> tuple:
    """Intention: on the pieces never shown, the known concept this one says the same as most often - (its name,
    the share of pieces they agree on, whether it says the opposite). The world's rules are asked of the very
    numbers the pieces were made from."""
    _rows, spread, _came_by = task.pieces(seed, False)
    said = spread[:, 0] > 0.5
    numbers, _plain = task.rung.batch(said.shape[0], (int(seed) + 1) * -1)
    best = ("", 0.0, False)
    for name, (rule, _parts) in world.items():
        same = float((rule(numbers).bool() == said).float().mean())
        for share, opposite in ((same, False), (1.0 - same, True)):
            if share > best[1]:
                best = (name, share, opposite)
    return best
