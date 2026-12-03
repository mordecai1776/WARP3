# WARP3/projects/pop_growth_lab/lab/eye_rungs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/eye_rungs.py
#  Used by   : lab/dials.py (at: a dial named "eye:<rank>"), tests.
#  Uses      : lab/real.py (biggest_pairs); behemoth_eye (the pair's saved form, READ ONLY); torch; stdlib.
#  Description:
#    RUNGS MADE OF THE EYE'S OWN ROWS. The ladder's rungs are made up from two numbers; what is found on them has
#    to hold on what the Eye really learns. Here one of the Eye's kept pairs gives its own held-back rows as a
#    task, and a dial cuts it down: at turn t only the rows of the first share t of its answers are kept (the
#    answers with the most rows first; never fewer than two answers). At a low turn one node may do; turned up,
#    it stops being enough - the same question as the made-up dials, on real rows. Half the rows are taught, the
#    other half never shown and used as the measure. The pair's file is only read.
#  User intention (Andrew, 2026-11-27 15:57): "make a plan to get it all in then start to do so" - number 5.
# ============================================================================
"""One of the Eye's kept pairs as a task that a dial makes simpler or harder."""
from __future__ import annotations

import copy
import math
from pathlib import Path

import torch

STATE = Path(__file__).resolve().parents[3] / "state"


class EyeRows:
    """Intention: a task made of real rows - `name`, `width`, `classes`, and batch(rows, seed) as every lab task."""

    def __init__(self, name: str, rows_x: list, rows_t: list, turn: float) -> None:
        """Intention: the rows of one shape (the newest row's), flat; only the rows whose answer is among the
        first share `turn` of the answers (most rows first, at least two answers); split in two."""
        shape = rows_x[-1].shape
        rows = [(x.detach().cpu().float().reshape(-1), t.detach().cpu().float().reshape(-1))
                for x, t in zip(rows_x, rows_t) if x.shape == shape]
        tops = [int(t.argmax()) for _x, t in rows]
        by_count = sorted(set(tops), key=lambda top: (-tops.count(top), top))
        self.answers = by_count[:max(min(2, len(by_count)), math.ceil(float(turn) * len(by_count)))]
        rows = [row for row, top in zip(rows, tops) if top in self.answers]
        self.name, self.width, self.classes = name, int(rows[0][0].numel()), int(rows[0][1].numel())
        self.teach, self.unseen = rows[0::2], rows[1::2]

    def batch(self, rows: int, seed: int) -> tuple:
        """Intention: the unseen rows for a seed below nought (the measure); else the taught rows, turned round
        by the seed so each batch starts at another row."""
        use = self.unseen if seed < 0 else self.teach
        turn = 0 if seed < 0 else int(seed) % len(use)
        use = use[turn:] + use[:turn]
        return torch.stack([x for x, _t in use]), torch.stack([t for _x, t in use])


def eye_rung(rank: int, turn: float, state: Path = STATE) -> EyeRows:
    """Intention: the task for the pair of this rank among the Eye's biggest (1 is the biggest), at this turn."""
    from behemoth_eye.eye.held_small.door import read_beside
    from behemoth_eye.pairs.pop_pair import PopPair
    from .real import biggest_pairs
    eye_home = Path(state) / "models" / "eye"
    stem, _nodes = biggest_pairs(eye_home, int(rank))[int(rank) - 1]
    saved = read_beside(eye_home / "pairs" / f"{stem}.pt")
    net = PopPair.restore(copy.deepcopy(saved), "cpu").normal
    return EyeRows(f"eye:{int(rank)}@{float(turn):.3f}", list(net.held_x), list(net.held_t), turn)
