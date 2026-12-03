# WARP3/projects/pop_growth_lab/lab/study.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/study.py
#  Used by   : lab/study_run.py, tests.
#  Uses      : behemoth_eye/pairs/node_reading.py (node_outputs, active), pairs/targets.py (soft_loss);
#              lab/cost.py (weights_in_use), lab/shapes.py (shape_of), lab/stuck.py (ROWS, batch_seed); torch.
#  Description:
#    WHAT LEARNING LOOKS LIKE FROM INSIDE. A network is watched while it is taught: every few batches a reading
#    is taken on rows never shown, of how well it has the task COMPRESSED and of what it is made of.
#      compression - bits: what it still costs to say each answer given the network (the loss, in bits);
#                    bits_saved: how much of an answer the network has taken in (chance's bits less those);
#                    bits_per_weight: bits saved for each weight in use - the task squeezed into the network;
#      formation   - nodes, the shape (nodes on each level), connections (wires open above the first level),
#                    weights in use;
#      inside      - carriers: how many nodes the answer really rests on (1 when one carries it all, n when n
#                    share it evenly); directions: how many different things the nodes are saying (the same,
#                    counted over what they give out); and for each node how far what it reads has TURNED since
#                    the last reading, with its share of the answer.
#      settings    - the inner things that can be changed, as they are at the reading: speed (the teaching
#                    step), shrink (how hard the weights are pulled back toward nought each step), rows (how
#                    many rows a batch holds) and rows_seen so far, gates_open and wires_open (how far the
#                    nodes' and the wires' own gates stand open, 0 to 1). A run can be given a change to one
#                    of them part way, so what the change does to the learning can be seen in the readings.
#    From the readings: each step's size against the usual step ("times usual"), how much of a whole change came
#    in few steps (jumpiness: 1/n when smooth, 1 when one step did it all), what changed alongside each of the
#    biggest steps, and over all steps how the size of a step goes with each thing that changed.
#    Steady learning is small steps with nothing turning much; a new thing learned inside should show as a jump in
#    bits with a node turning, directions going up, or the formation changing. This file only measures - what the
#    patterns are is for looking at.
#  User intention (Andrew, 2026-11-27 18:41): "We also need to take into account internal things that can be
#    changed like learning rate."
#  User intention (Andrew, 2026-11-27 18:12): "start looking for learning patterns and jumps in compression and
#    both of their associations with formations connections and node count ... what it looks like when it is
#    continously learning and what it looks like when a new internal concept is learned. The eye will treat that
#    as a reason to remake the concept and devide it out into a hidden concept pair and or try to find what
#    concept pair is needed to plug into it".
# ============================================================================
"""Readings of a network while it learns: how compressed, what formation, what is happening inside."""
from __future__ import annotations

import math

import torch

from behemoth_eye.pairs.node_reading import active, node_outputs
from behemoth_eye.pairs.targets import soft_loss

from .cost import weights_in_use
from .shapes import shape_of
from .stuck import ROWS, batch_seed


def spread_count(values: torch.Tensor) -> float:
    """Intention: how many of these really count - (sum)^2 / sum of squares: 1 when one has it all, n when n are
    even; nought of nothing."""
    values = values.double().abs()
    total = float(values.sum())
    return total * total / float((values * values).sum()) if total > 0 else 0.0


def connections(model) -> int:
    """Intention: the wires open from active nodes above the first level to active nodes below them."""
    count = 0
    for level in range(1, int(model.max_levels)):
        there, below = active(model, level), active(model, level - 1)
        if there and below:
            count += int((model.connection_mask[level - 1][there][:, below] > 0.5).sum())
    return count


def settings_of(net) -> dict:
    """Intention (Andrew 2026-11-27 18:41): the inner things that can be changed, as they stand now - the teaching
    step and the pull back toward nought (the optimiser's first group), and how far the active nodes' gates and
    the open wires' gates stand open."""
    model, group = net.model, net.optimizer.param_groups[0]
    gates, wires = [], []
    for level in range(int(model.max_levels)):
        there = active(model, level)
        if there:
            gates.append(torch.sigmoid(model.node_gates[level][there].detach().float()).cpu())
        below = active(model, level - 1) if level else []
        if level and there and below:
            open_now = model.connection_mask[level - 1][there][:, below] > 0.5
            if bool(open_now.any()):
                wires.append(torch.sigmoid(model.connection_gates[level - 1][there][:, below].detach().float())[open_now].cpu())
    return {"speed": float(group["lr"]), "shrink": float(group.get("weight_decay", 0.0)),
            "gates_open": float(torch.cat(gates).mean()) if gates else 0.0,
            "wires_open": float(torch.cat(wires).mean()) if wires else 0.0}


def reads_of(model) -> dict:
    """Intention: what each active node reads with now - {"L<level>_N<index>": its incoming weights}."""
    out = {}
    for level in range(int(model.max_levels)):
        rows = model.level_zero.weight if level == 0 else model.level_weights[level - 1]
        for index in active(model, level):
            out[f"L{level}_N{index}"] = rows[index].detach().float().cpu().clone()
    return out


class Watch:
    """Intention: one network watched on one task - each reading set beside the one before."""

    def __init__(self, net, task, seed: int) -> None:
        """Intention: the rows never shown that every reading is taken on, and nothing read yet."""
        self.net, self.task, self.seed, self.rows_seen = net, task, int(seed), 0
        inputs, spread = task.batch(ROWS * 2 ** 2, -batch_seed(seed, 1))
        self.inputs, self.spread = inputs.to(net.device), spread.to(net.device)
        self.before, self.readings = None, []

    def read(self, batches: int) -> dict:
        """Intention: one reading now, after this many batches."""
        model = self.net.model
        was = model.training
        model.train(False)
        try:
            with torch.no_grad():
                _features, levels, logits = node_outputs(model, self.inputs)
                logits = logits.float()
                loss = float(soft_loss(logits.to(self.spread.device), self.spread))
                right = float((logits.argmax(1) == self.spread.argmax(1)).float().mean())
                names, gives, hears = [], [], []
                bank = int(model.node_bank_size)
                for level in range(int(model.max_levels)):
                    for index in active(model, level):
                        names.append(f"L{level}_N{index}")
                        gives.append(levels[level][:, index].float())
                        hears.append(float(model.classifier.weight[:, level * bank + index].float().norm()))
                given = torch.stack(gives, dim=1) if gives else torch.zeros(self.inputs.shape[0], 0)
                share = torch.tensor(hears) * given.abs().mean(dim=0).cpu() if gives else torch.zeros(0)
                centred = given - given.mean(dim=0, keepdim=True) if gives else given
                strengths = torch.linalg.svdvals(centred.double().cpu()) if gives else torch.zeros(0)
        finally:
            model.train(was)
        reads = reads_of(model)
        turned = {}
        for name, now in reads.items():
            old = None if self.before is None else self.before.get(name)
            if old is None or old.shape != now.shape:
                turned[name] = None                                  # a node that was not there at the last reading
            else:
                turned[name] = 1.0 - float(torch.nn.functional.cosine_similarity(old, now, dim=0))
        self.before = reads
        whole = float(share.sum())
        weights = weights_in_use(self.net)
        bits, chance = loss / math.log(2), math.log2(int(self.spread.shape[1]))
        reading = {"batches": int(batches), "right": right, "bits": bits, "bits_saved": chance - bits,
                   "bits_per_weight": (chance - bits) / max(weights, 1), "nodes": len(names), "shape": list(shape_of(self.net)),
                   "connections": connections(model), "weights": weights,
                   "carriers": spread_count(share), "directions": spread_count(strengths * strengths),
                   "node_share": {n: (float(s) / whole if whole > 0 else 0.0) for n, s in zip(names, share)},
                   "node_turned": turned, "rows_seen": int(self.rows_seen), **settings_of(self.net)}
        self.readings.append(reading)
        return reading


def watched(net, task, seed: int, start: int, readings: int, stretch: int, turn=None, rows: int = ROWS,
            change=None, change_at: int | None = None, slice_seconds: float | None = None) -> list:
    """Intention: the network taught `stretch` batches then read, `readings` times, from batch `start`; `turn`
    (a rule's own turn on the network) is given its go after each stretch, before the reading. `rows` is how many
    rows a batch holds. `change` (a setting changed on the network) is made once, before the stretch that leads
    to reading number `change_at` (0: before any teaching), so the readings either side of it show what it did.
    `slice_seconds` is the time one stretch may take: a network that has grown teaches each batch more slowly, and
    a stretch sized when it was small then ran many times over its time (seen 2026-11-27: a concept run of six
    minutes still going after twenty-four) - with it a stretch ends at its time, and the reading says the batches
    it really had. With `stretch` None a stretch is ended by its time alone - so a run takes the time it was
    given whatever the network grows to, and a slow first batch (a concept's pieces are made at its first batch)
    cannot make every stretch too short (seen 2026-11-27: concept runs given six minutes ended in 26 seconds)."""
    import time
    if stretch is None and slice_seconds is None:
        raise ValueError("a stretch with no count needs its time")
    watch, number = Watch(net, task, seed), int(start)
    watch.rows_seen = int(start) * ROWS
    watch.read(number)
    for at in range(int(readings)):
        if change is not None and at == int(change_at or 0):
            change(net)
        began, taught_now = time.monotonic(), 0
        # with no stretch given the time alone ends it (stretch None needs slice_seconds)
        while stretch is None or taught_now < int(stretch):
            inputs, spread = task.batch(int(rows), batch_seed(seed, number))
            net.learn(inputs.to(net.device), spread.to(net.device))
            number += 1
            taught_now += 1
            if slice_seconds is not None and time.monotonic() - began >= slice_seconds:
                break
        watch.rows_seen += taught_now * int(rows)
        if turn is not None:
            turn(net)
        watch.read(number)
    return watch.readings


# ---- what the readings say ---------------------------------------------------------------------------------------

WATCHED = ("bits", "bits_per_weight", "directions", "carriers")          # the numbers whose steps are looked at
# what may change alongside a step: the formation, what is inside, and the settings (Andrew 2026-11-27 18:41)
BESIDE = ("nodes", "connections", "weights", "directions", "carriers", "speed", "shrink", "gates_open", "wires_open")


def steps_of(readings: list, key: str) -> list:
    """Intention: the change in one number from each reading to the next."""
    return [b[key] - a[key] for a, b in zip(readings, readings[1:])]


def jumpiness(steps: list) -> float:
    """Intention: how much of the whole movement came in few steps - sum of squares over the square of the sum of
    sizes: 1/n when every step is the same size, 1 when one step did it all; nought with no movement."""
    total = sum(abs(step) for step in steps)
    return sum(step * step for step in steps) / (total * total) if total > 0 else 0.0


def times_usual(steps: list) -> list:
    """Intention: each step's size against the usual size of the OTHER steps (their mean size) - 1 is an ordinary
    step; nought where the others did not move at all and nor did it."""
    out = []
    for at, step in enumerate(steps):
        others = [abs(other) for where, other in enumerate(steps) if where != at]
        usual = sum(others) / len(others) if others else 0.0
        out.append(abs(step) / usual if usual > 0 else (0.0 if step == 0 else float("inf")))
    return out


def most_turned(reading: dict) -> tuple:
    """Intention: the node that turned most since the last reading and how far (a node new at this reading counts
    as new, ahead of any turn); ("", 0.0) with none."""
    new = [name for name, turn in reading["node_turned"].items() if turn is None]
    if new:
        return new[0] + " (new)", 1.0
    turns = {name: turn for name, turn in reading["node_turned"].items() if turn is not None}
    if not turns:
        return "", 0.0
    name = max(turns, key=turns.get)
    return name, turns[name]


def biggest_steps(readings: list, key: str = "bits", most: int = 3) -> list:
    """Intention: the biggest steps of one number, biggest first, each with what changed alongside it: the
    formation, what is inside, and the node that turned most."""
    steps, sized = steps_of(readings, key), times_usual(steps_of(readings, key))
    order = sorted(range(len(steps)), key=lambda at: -abs(steps[at]))[:int(most)]
    out = []
    for at in order:
        before, after = readings[at], readings[at + 1]
        node, turn = most_turned(after)
        out.append({"at_batches": after["batches"], "step": steps[at], "times_usual": sized[at],
                    "right": [before["right"], after["right"]], "shape": [before["shape"], after["shape"]],
                    "beside": {name: after.get(name, 0.0) - before.get(name, 0.0) for name in BESIDE},
                    "turned_most": node, "turned": turn,
                    "its_share": [before["node_share"].get(node.split(" ")[0], 0.0), after["node_share"].get(node.split(" ")[0], 0.0)]})
    return out


def goes_with(runs: list, key: str = "bits") -> dict:
    """Intention: over every step of every run, how the SIZE of the step in `key` goes with each thing that changed
    alongside it and with how far the most-turned node turned - a number from -1 to 1 (0: no tie; nought also where
    a thing never changed)."""
    sizes, beside = [], {name: [] for name in (*BESIDE, "turned")}
    for readings in runs:
        for before, after, step in zip(readings, readings[1:], steps_of(readings, key)):
            sizes.append(abs(step))
            for name in BESIDE:
                beside[name].append(abs(after.get(name, 0.0) - before.get(name, 0.0)))
            beside["turned"].append(most_turned(after)[1])
    return {name: _tie(sizes, values) for name, values in beside.items()}


def _tie(a: list, b: list) -> float:
    """Intention: how two lists of numbers move together (-1 to 1); nought when either never moves."""
    if len(a) < 2:
        return 0.0
    x, y = torch.tensor(a, dtype=torch.float64), torch.tensor(b, dtype=torch.float64)
    x, y = x - x.mean(), y - y.mean()
    under = float(x.norm() * y.norm())
    return float((x * y).sum()) / under if under > 0 else 0.0


def around(readings: list, at: int, key: str = "bits") -> tuple:
    """Intention: what a change made at reading `at` did - (the mean step of `key` over the readings before it,
    the mean step over the readings after it); either is nought where there are none."""
    steps = steps_of(readings, key)
    before, after = steps[:int(at)], steps[int(at):]
    mean = lambda values: sum(values) / len(values) if values else 0.0
    return mean(before), mean(after)

