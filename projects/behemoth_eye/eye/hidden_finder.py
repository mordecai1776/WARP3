# WARP2/projects/behemoth_eye/eye/hidden_finder.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/hidden_finder.py
#  Used by   : eye/eye.py (two finders: unexplained places, and
#              overlapping firing), eye/keeping.py.
#  Uses      : torch.
#  Description:
#    Where hidden concepts come from. Every place the Eye looked at and no
#    pair fired on is something the Eye has no concept for yet. Those places
#    are gathered into groups by how alike they are. A group becomes a hidden
#    concept when it has come back in more than one piece of data and its
#    members are more alike than the unexplained places are to each other in
#    general, by more than that likeness usually varies — both judged against
#    what was actually seen, never a set number. A group that has not come
#    back by the next piece is let go, so nothing old is left to crowd what
#    is new. The same finder, judging likeness on a place's firing signature
#    (how strongly each known concept answered there) instead of the place
#    itself, finds hidden concepts in overlapping firing. Count patterns (numbers, arrangements, levels of hidden) are
#    found by count_finder.py.
#    2026-10-29: the usual likeness is measured without building the square
#    table of every place against every place, and each place is compared to
#    the groups' kept middles in one step — same numbers, same groups. Found
#    live: one chat lesson's look had 63,717 unexplained places; the square
#    table was 16 GB, the runner held 20 GB and sat in it for over an hour.
#  User intention (Andrew, 2026-09-19):
#    "the hidden network pairs are derived from data to be concepts that have
#    not yet been found or expressed in tokens but arise form the data."
#    "a entire detailed system to derive out hidden concepts from the data".
# ============================================================================
"""Finding hidden concepts in what nothing explained."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import torch


@dataclass(eq=False)
class Group:
    """Unexplained places that look alike, and the pieces they came from."""

    mean: torch.Tensor
    count: int
    members: dict = field(default_factory=dict)
    notes: dict = field(default_factory=dict)

    def pieces(self) -> list:
        """Intention: which pieces of data this group has come back in."""
        return sorted(self.members)


def _alike(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """Intention: how alike two sets of places are, from -1 to 1 (cosine)."""
    a = a / a.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    b = b / b.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    return a @ b.T


def _unit(rows: torch.Tensor) -> torch.Tensor:
    """Intention: each row scaled to length one, exactly as _alike scales it."""
    return rows / rows.norm(dim=-1, keepdim=True).clamp(min=1e-12)


def _off_diagonal_likeness(rows: torch.Tensor) -> tuple:
    """How alike different places are on average, and the spread of that (sample std).

    Intention: the same two numbers as the mean and std of every place's
    likeness to every other place, worked out from sums instead of the
    square table: the sum of all likenesses is the length of the summed
    unit rows squared; the sum of their squares is the size of the rows'
    small width-by-width table. Memory grows with the places, not with
    the places squared (2026-10-29: 63,717 places made a 16 GB table).
    """
    unit = _unit(rows.double())
    count = unit.size(0)
    pairs = count * (count - 1)
    self_alike = (unit * unit).sum(dim=1)
    total = float((unit.sum(dim=0) ** 2).sum()) - float(self_alike.sum())
    squares = float(((unit.T @ unit) ** 2).sum()) - float((self_alike ** 2).sum())
    mean = total / pairs
    if pairs < 2:
        return mean, 0.0
    variance = (squares - pairs * mean * mean) / (pairs - 1)
    return mean, math.sqrt(max(variance, 0.0))


class _KeptMiddles:
    """The groups' middles, kept as unit rows on the part likeness is judged on.

    Intention: a place is compared to every group in one step, and only the
    middle that changed is worked out again — before, every group was
    stacked afresh for every place, so a look with tens of thousands of
    places did tens of thousands of full restacks.
    """

    def __init__(self, key, means: list) -> None:
        """Intention: start from the groups being watched now."""
        self.key = key
        self.rows = _unit(self.key(torch.stack(means))) if means else None
        self.size = len(means)

    def put(self, where: int, mean: torch.Tensor) -> None:
        """Intention: group `where` has this middle now (a new group goes on the end)."""
        unit = _unit(self.key(mean.reshape(1, -1)))[0]
        if self.rows is None:
            self.rows = unit.new_zeros((8, unit.numel()))
        if where >= self.rows.size(0):
            grown = self.rows.new_zeros((max(where + 1, self.rows.size(0) * 2), self.rows.size(1)))
            grown[:self.rows.size(0)] = self.rows
            self.rows = grown
        self.rows[where] = unit.to(self.rows.device, self.rows.dtype)
        self.size = max(self.size, where + 1)

    def alike(self, row: torch.Tensor) -> torch.Tensor:
        """Intention: how alike one place is to every group's middle, as _alike gives it."""
        unit = _unit(self.key(row.reshape(1, -1)))
        return (unit @ self.rows[:self.size].to(unit.device, unit.dtype).T)[0]


class HiddenFinder:
    """The groups being watched, and how alike unexplained places are in general.

    Intention: `key_width` judges likeness on the first that-many numbers of
    each row only (0: the whole row) — the overlapping-firing finder groups
    places by their firing signature and carries the pair input along
    behind it. `notes` given with rows are kept with their members.
    """

    def __init__(self, key_width: int = 0) -> None:
        """Intention: nothing watched yet, and no idea yet of how alike things usually are."""
        self.key_width = int(key_width)
        self.groups: list = []
        self.usual = None
        self.usual_pieces = 0
        self.spread = 0.0
        self.pieces_seen: list = []

    def _learn_usual(self, rows: torch.Tensor) -> None:
        """How alike unexplained places are to each other, and how much that varies.

        Intention: both averaged over every piece so far. "More alike than
        usual" then means beyond the usual likeness by its own spread, so a
        chance resemblance between two unrelated places does not count.
        """
        if rows.size(0) < 2:
            return
        mean, spread = _off_diagonal_likeness(self.key(rows))
        self.usual_pieces += 1
        n = max(len(self.pieces_seen), 1)
        if self.usual is None:
            self.usual, self.spread = mean, spread
        else:
            self.usual += (mean - self.usual) / n
            self.spread += (spread - self.spread) / n

    def key(self, rows: torch.Tensor) -> torch.Tensor:
        """Intention: the part of each row likeness is judged on."""
        return rows[..., :self.key_width] if self.key_width else rows

    def _beyond_usual(self) -> float:
        """Intention: how alike two places must be to count as alike — usual likeness plus its spread."""
        return float(self.usual) + float(self.spread)

    def offer(self, piece: str, rows: torch.Tensor, notes: list = None) -> list:
        """What nothing explained in one piece, and every group now ready to be a hidden concept.

        Intention: each place joins the group it is most like, if more alike
        than usual, or starts a group. Ready groups are handed back (and no
        longer watched); groups not seen in this piece or the one before are
        let go.
        """
        piece = str(piece)
        self.pieces_seen = (self.pieces_seen + [piece])[-2:]
        rows = rows.float()
        self._learn_usual(rows)
        if self.usual is None or rows.size(0) == 0:
            return []
        notes = list(notes) if notes is not None else [None] * rows.size(0)
        middles = _KeptMiddles(self.key, [g.mean for g in self.groups])
        for row, note in zip(rows, notes):
            best, where = -2.0, None
            if self.groups:
                sims = middles.alike(row)
                where = int(sims.argmax())
                best = float(sims[where])
            if where is not None and best > self._beyond_usual():
                group = self.groups[where]
                group.count += 1
                group.mean = group.mean + (row - group.mean) / group.count
                middles.put(where, group.mean)
                # Intention (2026-10-31): its own copy — a view held the whole piece's stacked rows alive.
                group.members.setdefault(piece, []).append(row.clone())
                group.notes.setdefault(piece, []).append(note)
            else:
                self.groups.append(Group(row.clone(), 1, {piece: [row.clone()]}, {piece: [note]}))
                middles.put(len(self.groups) - 1, self.groups[-1].mean)
        for group in self.groups:
            group.members = {p: m for p, m in group.members.items() if p in self.pieces_seen}
            group.notes = {p: n for p, n in group.notes.items() if p in self.pieces_seen}
        self.groups = [g for g in self.groups if g.members]
        ready = [g for g in self.groups if len(g.members) > 1 and self._tight(g)]
        self.groups = [g for g in self.groups if all(g is not r for r in ready)]
        return ready

    def _tight(self, group: Group) -> bool:
        """A group's members are certainly more alike than places usually are.

        Intention: the choice is made at a known point of certainty (Andrew,
        2026-09-20): the members' likeness to their middle, less one
        standard error of it, must still be beyond the usual likeness plus
        its spread — and the usual must itself have been measured over more
        than one piece. Measured 2026-09-20: without this, a WARP turn of six
        decisions made 4, then 12, then 5 new hidden concepts from records
        that shared nothing, and the saved Eye grew by about 45 MB a turn.
        """
        if self.usual_pieces < 2:
            return False
        members = self.key(torch.stack([m for rows in group.members.values() for m in rows]))
        sims = _alike(members, self.key(group.mean.reshape(1, -1))).reshape(-1)
        if sims.numel() < 2:
            return False
        low = float(sims.mean()) - float(sims.std()) / math.sqrt(sims.numel())
        return low > self._beyond_usual()
