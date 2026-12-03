# WARP3/projects/pop_growth_lab/lab/paths.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/paths.py
#  Used by   : lab/path_run.py, lab/path_on_eye.py, tests.
#  Uses      : lab/moves.py (every_move), lab/measure.py (unseen), lab/stuck.py (ROWS, batch_seed),
#              behemoth_eye/pairs/pop_net.py (PopNet.restore); stdlib copy.
#  Description:
#    PATHS FROM ONE NODE, SEARCHED AS ROWS OF MOVES. A state is a taught network kept whole (with its probe's
#    batches), the moves that led to it, and what it gets right on rows never shown with how many nodes. From a
#    state every move is tried on a copy - the move, then a stretch of teaching, then the measure. The best few
#    states are kept at each step (the others are the back-ups: a good first move that leads nowhere is dropped
#    when a rival's second move does better), and the search goes on from them, step after step. Better is more
#    right; when two are as good as each other (within `same`), the one with fewer nodes. Every state reached is
#    written down as its path: each move, and the right answers and nodes after it. While a path is searched
#    the network's own growth, removals and controller turns are held, so only the path changes it; each grown
#    node and each removal still passes the network's own guard.
#  User intention (Andrew, 2026-11-27 14:21): "find the best path that we can get go from one node to the least
#    amount needed. This could take a lot of paths."
# ============================================================================
"""Search rows of moves from a one-node network, keeping the best few at each step."""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path

from behemoth_eye.pairs.pop_net import PopNet

from .measure import unseen
from .moves import attach_skip, every_move, keep_skip_on

CHOICES = Path(__file__).resolve().parents[1] / "results" / "choices.jsonl"
from .stuck import ROWS, batch_seed


def hold(net) -> None:
    """Intention: only a path's moves change this copy - its own growth, removals and controller turns do nothing."""
    net.growth_held = True
    net._offer_removals = lambda: None
    net._batch_turn = lambda: None
    net._epoch_turn = lambda: None


class State:
    """Intention: one place a path has reached - the network kept whole, the steps so far, what it gets right, its nodes."""

    def __init__(self, net, steps: list, right: float, loss: float, taught: int) -> None:
        """Intention: keep the network as it is now (and its probe's batches), not the live object."""
        self.kept = net.kept()
        skip = getattr(net, "lab_skip", None)
        self.skip = None if skip is None else {k: v.detach().clone() for k, v in skip.state_dict().items()}
        self.squash = getattr(net, "lab_squash", None)
        self.speed = getattr(net, "lab_speed", None)
        from .cost import weights_in_use, work
        from .shapes import shape_of
        self.shape = shape_of(net)
        # what it costs to run, and what it has cost to teach this far: each stretch at the weights it had then
        self.weights = weights_in_use(net)
        self.spent = steps[-1]["spent"] if steps else work(self.weights, taught)
        self.probe = (list(net.probe.recent), list(net.probe.sample), net.probe.seen)
        self.device, self.steps = str(net.device), list(steps)
        self.right, self.loss, self.nodes, self.taught = float(right), float(loss), net.nodes(), int(taught)

    def again(self):
        """Intention: a new copy of this network, held, with its probe, for one more move."""
        net = PopNet.restore(copy.deepcopy(self.kept), device=self.device)
        recent, sample, seen = self.probe
        net.probe.recent.extend(recent)
        net.probe.sample, net.probe.seen = list(sample), seen
        hold(net)
        if self.skip is not None:
            import torch
            out, wide = self.skip["weight"].shape
            skip = torch.nn.Linear(int(wide), int(out)).to(net.device)
            skip.load_state_dict(self.skip)
            attach_skip(net, skip)
        if self.squash is not None:
            from .moves import attach_squash
            attach_squash(net, self.squash)
        if self.speed is not None:
            from .moves import keep_speed_on
            net.lab_speed = self.speed
            keep_speed_on(net)
        return net

    def features(self) -> list:
        """Intention: what a chooser may read of this state - its nodes, what it gets right, its loss, how many
        moves deep it is, how many nodes it gained over its last move."""
        last = self.steps[-2]["nodes"] if len(self.steps) > 1 else 1
        return [float(self.nodes), float(self.right), float(self.loss), float(len(self.steps)), float(self.nodes - last)]

    def said(self) -> dict:
        """Intention: the path as plain data - each move with the right answers and nodes after it."""
        return {"steps": self.steps, "right": self.right, "loss": self.loss, "nodes": self.nodes, "taught": self.taught,
                "shape": list(self.shape), "weights": self.weights, "spent": self.spent}


def teach(net, task, seed: int, start: int, batches: int) -> int:
    """Intention: the network taught the task's next batches; the number of the batch after the last."""
    for number in range(start, start + batches):
        inputs, spread = task.batch(ROWS, batch_seed(seed, number))
        net.learn(inputs.to(net.device), spread.to(net.device))
    return start + batches


def right_rows(net, task, seed: int):
    """Intention: which of the rows never shown the network gets right now."""
    import torch
    inputs, spread = task.batch(ROWS * 2 ** 2, -batch_seed(seed, 1))
    with torch.no_grad():
        logits = net.logits(inputs.to(net.device)).float().cpu()
    return logits.argmax(1) == spread.argmax(1)


def step_from(state: State, name: str, move, task, seed: int, stretch: int):
    """Intention: one move from a state on a copy, then a stretch of teaching, then the measure; None when the
    move could not be made (the guard refused, nothing to remove). The step says also what share of the rows the
    network got right before the move it still gets right after (old skills kept), and what the step cost."""
    net = state.again()
    before = right_rows(net, task, seed)
    began = time.monotonic()
    at = [state.taught]

    def one_batch() -> None:
        """Intention: one batch taught inside a move (between two nodes added at once); counted in the step's cost."""
        at[0] = teach(net, task, seed, at[0], 1)
    net.lab_one_batch = one_batch
    if not move(net):
        return None
    keep_skip_on(net)
    taught = teach(net, task, seed, at[0], stretch)
    seen = unseen(net, task, seed)
    after = right_rows(net, task, seed)
    kept = float((before & after).sum()) / max(float(before.sum()), 1.0)
    from .cost import weights_in_use, work
    weights = weights_in_use(net)
    step = {"move": name, "right": seen["right"], "nodes": net.nodes(), "kept": round(kept, 4),
            "batches": taught, "seconds": round(time.monotonic() - began, 2), "weights": weights,
            "spent": state.spent + work(weights, taught - state.taught),
            "gain": seen["right"] - state.right}
    return State(net, state.steps + [step], seen["right"], seen["loss"], taught)


def note_choice(state: State, name: str, got) -> None:
    """Intention (a chooser is to be taught from this): what the state looked like, the move tried, and what it
    gained in right answers and nodes - written down for every move the search tries."""
    CHOICES.parent.mkdir(parents=True, exist_ok=True)
    row = {"features": state.features(), "move": name, "made": got is not None,
           "gain": None if got is None else got.right - state.right, "nodes": None if got is None else got.nodes - state.nodes,
           "work": None if got is None else got.spent - state.spent, "weights": None if got is None else got.weights - state.weights}
    with CHOICES.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def better(a: State, b: State, same: float) -> bool:
    """Intention (Andrew 2026-11-27 17:31: not a close score - more right with less): a is ahead of b when it is
    more right; exactly as right, when it took less work; then fewer weights; then the lower loss. Nothing is
    "close enough": `same` is no longer read (kept so older callers still run)."""
    return (-a.right, a.spent, a.weights, a.loss) < (-b.right, b.spent, b.weights, b.loss)


def best_of(states: list, same: float, keep: int) -> list:
    """Intention: the best `keep` states. First those nothing beats (more right for what they cost - lab/cost.py
    frontier), the most right of them first, so the search goes on from every way of being ahead and not only
    from the one best score; then the rest by `better`."""
    from .cost import frontier
    ahead = sorted(frontier(states), key=lambda state: (-state.right, state.spent))
    if len(ahead) >= keep:
        return ahead[:keep]
    states = [state for state in states if not any(state is one for one in ahead)]
    return ahead + _ranked(states, same, keep - len(ahead))


def _ranked(states: list, same: float, keep: int) -> list:
    """Intention: the best `keep` by `better`, best first."""
    ranked = []
    for state in states:
        at = 0
        while at < len(ranked) and not better(state, ranked[at], same):
            at += 1
        ranked.insert(at, state)
    return ranked[:keep]


def search(start: State, task, seed: int, stretch: int, steps: int, keep: int, same: float, say=None, moves=None,
           task_at=None, go_on_until: float | None = None) -> list:
    """Intention: from the start, `steps` moves deep, the best `keep` kept at each step; every state reached, best
    first. CONTINUING (Andrew 2026-11-27 17:31): with `go_on_until` (a time) the search does not end at `steps`
    while its last step made something more right than anything before it and the time is not up."""
    # task_at(depth) gives the task taught after a move of that depth (teaching that starts simple and is turned
    # up); with none the same task is taught throughout. The last step is always taught on the task itself.
    moves = moves or every_move()
    front, reached = [start], [start]
    depth, still_gaining = 0, True
    while depth < steps or (go_on_until is not None and still_gaining and time.monotonic() < go_on_until):
        depth += 1
        tried = []
        for state in front:
            for name, move in moves.items():
                try:
                    taught_task = task if task_at is None or depth >= steps else task_at(depth)
                    got = step_from(state, name, move, taught_task, seed, stretch)
                    note_choice(state, name, got)
                except Exception as exc:  # fault: ok a move that breaks on one state is left out of the search and said
                    if say:
                        say(f"    {name}: failed - {type(exc).__name__}: {exc}")
                    continue
                if got is not None:
                    tried.append(got)
        if not tried:
            break
        front = best_of(tried, same, keep)
        most_right_before = max(state.right for state in reached)
        reached.extend(tried)
        still_gaining = max(state.right for state in tried) > most_right_before
        if say and not still_gaining:
            say(f"  step {depth}: no move made it more right than it was ({most_right_before:.3f})")
        if say:
            for state in front:
                say(f"  step {depth}: {' > '.join(s['move'] for s in state.steps)}: right {state.right:.3f}, {state.nodes} nodes, "
                    f"{state.weights} weights, work {state.spent}")
    return best_of(reached, same, len(reached))
