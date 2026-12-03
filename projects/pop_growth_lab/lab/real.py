# WARP3/projects/pop_growth_lab/lab/real.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/real.py
#  Used by   : lab/run.py (the run on the Eye's own pairs), tests.
#  Uses      : behemoth_eye/eye/held_small/door.py (read_beside - a kept pair read from the Eye's book, read only),
#              behemoth_eye/pairs/pop_pair.py (PopPair.restore), pairs/targets.py (soft_loss); torch; stdlib copy, json, pathlib.
#  Description:
#    THE EYE'S OWN KEPT PAIRS AS THE NETWORKS THE IDEAS START FROM. The made-up tasks gave networks of one or two
#    nodes, where a node on the next level has nothing to combine and every idea came out the same. Here a kept
#    concept pair is read from the Eye's book (never written), and its own network - with the nodes it grew in
#    the Eye - is the start. Its lessons are its own held-back examples: every other one is taught, the rest are
#    never shown and are the measure. Which pairs: the ones with the most nodes (read from the Eye's own notes of
#    each pair's size), so there is a level worth building on.
#  User intention (Andrew, 2026-11-27 13:11): "all of it" - the lab on the Eye's real networks first.
# ============================================================================
"""Real kept pairs of the Eye, read only, as the start every idea is tried from."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import torch

from behemoth_eye.pairs.targets import soft_loss


def biggest_pairs(eye_home: Path, most: int) -> list:
    """Intention: the kept pairs with the most nodes in their own network, most first - (file stem, nodes) - read
    from the Eye's notes of each pair's size."""
    found = []
    for note in (Path(eye_home) / "pair_sizes").glob("*.json"):
        try:
            nodes = int(json.loads(note.read_text(encoding="utf-8")).get("sizes", {}).get("normal", 0))  # fault: ok a read-only look at the Eye's notes
        except (OSError, ValueError):  # fault: ok a note being written now is passed over; the pair is just not offered
            continue
        found.append((nodes, note.stem))
    return [(stem, nodes) for nodes, stem in sorted(found, reverse=True)[:most]]


class HeldLessons:
    """Intention: a pair's own held-back examples as the lab's task - the even ones taught, the odd ones never
    shown and used as the measure."""

    def __init__(self, name: str, rows_x: list, rows_t: list) -> None:
        """Intention: the rows of one shape (the newest row's), split in two."""
        shape = rows_x[-1].shape
        rows = [(x.detach().cpu().float(), t.detach().cpu().float()) for x, t in zip(rows_x, rows_t) if x.shape == shape]
        self.name, self.classes, self.width = name, int(rows[0][1].numel()), int(rows[0][0].numel())
        self.teach, self.unseen = rows[0::2], rows[1::2]

    def batch(self, rows: int, seed: int) -> tuple:
        """Intention: the unseen rows for a seed below nought (the measure); else the taught rows, turned round by
        the seed so each batch starts at another row."""
        use = self.unseen if seed < 0 else self.teach
        turn = 0 if seed < 0 else int(seed) % len(use)
        use = use[turn:] + use[:turn]
        return torch.stack([x for x, _t in use]), torch.stack([t for _x, t in use])


class RealStuck:
    """Intention: one of the Eye's kept pairs as a stuck network: its saved form, its lessons, how big it is."""

    def __init__(self, eye_home: Path, stem: str, seed: int, device: str = "") -> None:
        """Intention: read from the Eye's book (read only); usable when it has rows to teach and rows to hold out."""
        from behemoth_eye.eye.held_small.door import read_beside
        from behemoth_eye.pairs.pop_pair import PopPair
        self.seed, self.device, self.reached, self.batches = int(seed), device, True, 0
        self.saved = read_beside(Path(eye_home) / "pairs" / f"{stem}.pt")
        self.usable, self.task, self.nodes, self.loss = False, None, 0, float("nan")
        if self.saved is None:
            return
        net = PopPair.restore(copy.deepcopy(self.saved), device).normal
        if len(net.held_x) < 2 ** 2:
            return
        self.task = HeldLessons(f"eye:{net.name}", list(net.held_x), list(net.held_t))
        self.nodes, self.usable = net.nodes(), bool(self.task.teach and self.task.unseen)

    def again(self):
        """Intention: a new copy of the pair's network, growth held, its probe filled with its own taught rows."""
        from behemoth_eye.pairs.pop_pair import PopPair
        net = PopPair.restore(copy.deepcopy(self.saved), self.device).normal
        net.growth_held = True
        inputs, spread = self.task.batch(0, 0)
        inputs, spread = inputs.to(net.device), spread.to(net.device)
        with torch.no_grad():
            loss = float(soft_loss(net.logits(inputs).float().to(spread.device), spread))
        net.probe.add((inputs, (lambda logits, wanted=spread: soft_loss(logits.float(), wanted)), loss, net.batches))
        return net
