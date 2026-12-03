# WARP3/projects/pop_growth_lab/lab/shapes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/shapes.py
#  Used by   : lab/dial_run.py, tests.
#  Uses      : behemoth_eye/pairs/pop_net.py (PopNet), pairs/fronts.py (VECTOR), pairs/node_reading.py (active);
#              lab/grow.py (grow), lab/ways/base.py (Way, incoming_row, column_of, usual_size), lab/measure.py
#              (unseen), lab/stuck.py (ROWS, batch_seed); torch; stdlib time.
#  Description:
#    A NETWORK MADE TO A SHAPE AND TAUGHT WHOLE. To know the least a task needs, networks are made with so many
#    nodes on each level - (1,), (2,), (3,), (2, 1) ... - before any real teaching, every new node started with
#    small random weights like a first node, a node above level 0 reading every node below. Then the whole
#    network is taught together, held from growing or pruning, for the time given. What each shape reaches on
#    rows never shown says how many nodes, set out how, the task truly needs: the smallest shape that does as
#    well as the best is the least.
#  User intention (Andrew, 2026-11-27 14:21): "find the best path that we can get go from one node to the least
#    amount needed"; 14:42: "then lets get it done" (the true least, by a search over made shapes).
# ============================================================================
"""Networks built to a given shape and taught from the start, to find the least a task needs."""
from __future__ import annotations

import time

import torch

from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.node_reading import active
from behemoth_eye.pairs.pop_net import PopNet

from .grow import grow
from .measure import unseen
from .stuck import ROWS, batch_seed
from .ways.base import Way, column_of, incoming_row, usual_size

# Intention: the shapes tried, smallest first - nodes on level 0, then on level 1.
SHAPES = ((1,), (2,), (3,), (4,), (2, 1), (2, 2), (3, 1))


class MadeAt(Way):
    """Intention: a node put on a given level and started like a first node - small random weights coming in, as
    big as its neighbours'; small random going out; reading every node below."""

    name = ""

    def __init__(self, level: int, draw: torch.Generator) -> None:
        """Intention: the level to build on, and the run's own draw so a seed gives the same network."""
        self.at, self.draw = int(level), draw

    def level(self, model, entries: list) -> int:
        """Intention: the level asked for."""
        return self.at

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: random in and out, sized like the nodes already there; connected to all of the level below."""
        rows, biases = incoming_row(model, level)
        weight = model.classifier.weight
        with torch.no_grad():
            fresh = torch.randn(rows.shape[1], generator=self.draw).to(rows.device)
            if level > 0:
                lower = torch.zeros(rows.shape[1], dtype=torch.bool, device=rows.device)
                lower[active(model, level - 1)] = True
                fresh = fresh * lower
                model.connection_mask[level - 1, index] = lower.float()
                gates = model.connection_gates[level - 1][index]
                gates.fill_(float(gates.min()))
                gates[lower] = 0.0
            rows[index] = fresh / max(float(fresh.norm()), 1e-12) * usual_size(rows, index, model, level)
            biases[index].zero_()
            model.node_gates[level][index] = 0.0
            others = [column_of(model, at, i) for at in range(int(model.max_levels)) for i in active(model, at)
                      if (at, i) != (level, index)]
            size = float(weight[:, others].norm(dim=0).mean()) if others else 1.0
            out = torch.randn(weight.shape[0], generator=self.draw).to(weight.device)
            weight[:, column_of(model, level, index)] = out / max(float(out.norm()), 1e-12) * size


def shape_of(net) -> tuple:
    """Intention: how many nodes the network has on each level in use, lowest first."""
    counts = [len(active(net.model, at)) for at in range(int(net.model.max_levels))]
    while counts and counts[-1] == 0:
        counts.pop()
    return tuple(counts)


def build(task, seed: int, shape: tuple, device: str = "", config=None) -> tuple:
    """Intention: (a network built to the shape and not yet taught beyond the batches building needs, the number of
    the next batch). Used by `made` and by the study (lab/study.py), which watches the teaching that follows. With
    `config` the network is born from that config (lab/settings.py: every setting changed alone)."""
    name = f"shape_{task.name}_{seed}_{'x'.join(map(str, shape))}"
    if config is not None:
        from .settings import network_with
        net = network_with(task, name, device, config)
    else:
        net = (task.network(name, device) if hasattr(task, "network")
               else PopNet(name, task.classes, kind=VECTOR, device=device, width=task.width))
    net.growth_held = True
    net._offer_removals = lambda: None
    draw = torch.Generator().manual_seed(int(seed) * 7919 + sum(shape))
    inputs, spread = task.batch(ROWS, batch_seed(seed, 0))
    net.learn(inputs.to(net.device), spread.to(net.device))          # one batch, so the network has something to read its own state from
    number = 1
    for level, wanted in enumerate(shape):
        while len(active(net.model, level)) < wanted:
            if not grow(net, MadeAt(level, draw), judged=False).get("grown"):
                break
            # one batch between two nodes: the network reads its own nodes and groups from a batch it has seen, and
            # a second node asked for in the same step was not added (seen on the PC 2026-11-27)
            inputs, spread = task.batch(ROWS, batch_seed(seed, number))
            net.learn(inputs.to(net.device), spread.to(net.device))
            number += 1
    return net, number


def made(task, seed: int, shape: tuple, seconds: float, device: str = "", batches: int | None = None) -> dict:
    """Intention: a network built to the shape, taught whole for the time (or, when `batches` is given, for that
    many batches - so it can be set beside a path that was taught as many), measured on rows never shown."""
    net, number = build(task, seed, shape, device)
    # held to its shape: the network's own turns (where its controller merges, prunes and promotes nodes by how
    # they fire together) do nothing on this copy - seen 2026-11-27: a network made (3,) came back (2,)
    net._batch_turn = lambda: None
    net._epoch_turn = lambda: None
    began = time.monotonic()
    while (time.monotonic() - began < seconds) if batches is None else (number < batches):
        inputs, spread = task.batch(ROWS, batch_seed(seed, number))
        net.learn(inputs.to(net.device), spread.to(net.device))
        number += 1
    seen = unseen(net, task, seed)
    from .cost import weights_in_use, work
    weights = weights_in_use(net)
    return {"task": task.name, "seed": seed, "asked": list(shape), "shape": list(shape_of(net)), "nodes": net.nodes(),
            "batches": number, "right": seen["right"], "loss": seen["loss"], "weights": weights, "spent": work(weights, number)}
