# WARP3/projects/pop_growth_lab/lab/subgroups.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/subgroups.py
#  Used by   : lab/forms_run.py, tests.
#  Uses      : lab/divide.py (NodeSays); behemoth_eye/pairs/node_reading.py (active, node_outputs); torch, math.
#  Description:
#    HOW MANY SUBGROUPS A CONCEPT IS HELD IN - THE MATH IT FALLS BACK TO.
#    WHERE: a subgroup is looked for among the concept's "is" pieces, as the concept's OWN pair reads them - the
#    outputs of its nodes for each piece (`reads`). Pieces the pair treats alike lie close there.
#    HOW (DP-means, Kulis & Jordan): a piece joins the nearest subgroup, unless it is further from every one than
#    the PRICE of a subgroup - then it starts a new one. The price is the one dial; it is said as a multiple of
#    how spread the concept's pieces are in all, so the same price means the same thing for every concept.
#    WHICH PRICE (description length, ON PIECES THE GROUPING WAS NOT MADE FROM - held_out_bits): every other piece
#    makes the groups and the pieces between are said by them, so a grouping that only follows its own pieces
#    cannot win. (group_bits, on the grouping's own pieces, is kept and written as "fit_bits"; it over-split real
#    readings.) For the grouping each price gives, the bits to say every piece's reading -
#    which subgroup it is in, where it lies about that subgroup's centre, and the centres themselves (each said as
#    finely as its pieces can pin it down, anywhere inside the box the pieces lie in). `ladder` gives it for every price.
#      own price  - the price whose grouping takes the fewest bits for THIS concept (`own`);
#      Eye-wide   - the one price that takes the fewest bits over every concept together (`eye_wide`);
#      human use  - never coarser than the forms people have names for: from the chosen price the price is
#                   lowered until every named form met has a subgroup of its own (`at_least_human`).
#    With few pieces a centre costs more than it saves and few subgroups are kept; as pieces come in more pay for
#    themselves. That is the flux, and its settling - nothing is set.
#    A SUBGROUP AS A HIDDEN CONCEPT: GroupSays is "this piece lies in subgroup g", taught to an Eye hidden
#    concept pair that reads the piece alone - as a node's saying is (lab/divide.py).
#  User intention (Andrew, 2026-11-27 20:11): "use hidden networks to define out subgroups that we adapt to data
#    we can find ... it will become a matter of preference how many subgroups we define each thing into. That
#    should be defined by general static of the sample to how close each group is there should be some math we
#    can fall all of this back to"; 20:23 (the price): "Both and split always down to at least human use."
# ============================================================================
"""Subgroups of a concept by a price, the price by description length, never coarser than human use."""
from __future__ import annotations

import math

import torch

from behemoth_eye.pairs.node_reading import active, node_outputs

from .divide import NodeSays

# Intention: the prices tried, as multiples of the pieces' whole spread, dearest first - a measure's own grid.
# The first is a price nothing can pay: the concept kept whole, no subgroups (at four times the whole spread one
# far piece of a single group still split off - seen 2026-11-27 - so "one group" has to be on the ladder itself).
PRICES = (math.inf, *(2.0 ** (step / 2) for step in range(4, -13, -1)))   # fault: ok from four times the whole spread down to a sixty-fourth, by half-doublings
TINY = float(torch.finfo(torch.float32).tiny)                     # fault: ok only keeps a logarithm from nought; it cancels in every comparison


def reads(net, rows: torch.Tensor) -> torch.Tensor:
    """Intention: each row as the network's nodes answer it - every active node's output, level after level."""
    model = net.model
    was = model.training
    model.train(False)
    try:
        with torch.no_grad():
            outputs = node_outputs(model, rows.to(net.device).float())[1]
            cols = [outputs[level][:, active(model, level)].float().cpu() for level in range(int(model.max_levels))]
    finally:
        model.train(was)
    return torch.cat(cols, dim=1).double()


def spread_of(points: torch.Tensor) -> float:
    """Intention: how spread the points are in all - the mean squared distance from their middle."""
    return float(((points - points.mean(0)) ** 2).sum(1).mean()) if points.shape[0] else 0.0


def centres_of(points: torch.Tensor, groups: torch.Tensor) -> torch.Tensor:
    """Intention: the middle of each group."""
    return torch.stack([points[groups == g].mean(0) for g in range(int(groups.max()) + 1)])


def nearest(points: torch.Tensor, centres: torch.Tensor) -> torch.Tensor:
    """Intention: for each point, the group whose centre is closest."""
    return ((points[:, None, :] - centres[None, :, :]) ** 2).sum(2).argmin(1)


def dp_means(points: torch.Tensor, price: float) -> torch.Tensor:
    """Intention: the group of each point - a point joins the nearest centre unless it is more than the price
    (a squared distance) from every one, then it starts a group; centres move to their points' middle; again
    until nothing changes. One point at a time in the order given, so the same points give the same groups."""
    count = points.shape[0]
    if count == 0:
        return torch.zeros(0, dtype=torch.long)
    centres, groups = points.mean(0, keepdim=True), torch.full((count,), -1, dtype=torch.long)
    for _round in range(count):                       # it settles long before; a round for every point is the most it could need
        new = torch.empty(count, dtype=torch.long)
        for at in range(count):
            far = ((centres - points[at]) ** 2).sum(1)
            best = int(far.argmin())
            if float(far[best]) > price:
                centres = torch.cat([centres, points[at:at + 1]])
                best = centres.shape[0] - 1
            new[at] = best
        held = torch.unique(new)                       # groups left empty are dropped, the rest counted from nought
        new = torch.searchsorted(held, new)
        centres = centres_of(points, new)
        if torch.equal(new, groups):
            break
        groups = new
    return groups


def group_bits(points: torch.Tensor, groups: torch.Tensor) -> float:
    """Intention: the bits to say every point given its grouping - which group each is in; where it lies about
    its group's centre (one spread for all, each way); and each centre, said anywhere inside the box the points
    lie in, as finely as its points pin it down. Fewer bits: the better account of the points. (A centre said
    only within the points' usual spread was too cheap: one far point of a single group paid to be a group of
    its own - seen in the first test run, 2026-11-27.)"""
    count, wide = points.shape
    if count == 0:
        return 0.0
    box = points.max(0).values - points.min(0).values
    centres = centres_of(points, groups)
    within = max(float(((points - centres[groups]) ** 2).sum()) / (count * wide), TINY)
    sizes = torch.bincount(groups).double()
    which = float((sizes * torch.log2(count / sizes)).sum())
    about = count * wide * 0.5 * math.log2(2 * math.pi * math.e * within)
    room = float(torch.log2(box / math.sqrt(within)).clamp(min=0.0).sum())      # each way: the box over the spread about a centre
    said_centres = sum(wide * 0.5 * math.log2(float(size)) + room for size in sizes)
    return which + about + said_centres


def held_out_bits(points: torch.Tensor, price: float) -> float:
    """Intention: the bits a grouping at this price costs on points it was NOT made from. Every other point makes
    the groups (their centres, their one spread, each group's share); the points between are then said by them:
    which group (the nearest centre, at that group's share) and where about its centre. A grouping that only
    follows the points it was made from - groups of one piece, a spread of nearly nothing - says the others
    very badly, so it cannot win. (2026-11-28: judged on the points they were made from, a real pair's readings
    gave 27, 96 and 140 subgroups for one, two and three forms; saturated node outputs make any split look good.)
    A price that cannot be paid is the points kept whole: one group."""
    made_from, said = points[0::2], points[1::2]
    if made_from.shape[0] == 0 or said.shape[0] == 0:
        return 0.0
    groups = torch.zeros(made_from.shape[0], dtype=torch.long) if math.isinf(price) else dp_means(made_from, price)
    centres = centres_of(made_from, groups)
    wide = points.shape[1]
    within = max(float(((made_from - centres[groups]) ** 2).sum()) / (made_from.shape[0] * wide), TINY)
    shares = torch.bincount(groups).double() / groups.shape[0]
    far = ((said[:, None, :] - centres[None, :, :]) ** 2).sum(2)
    near = far.argmin(1)
    about = said.shape[0] * wide * 0.5 * math.log2(2 * math.pi * within) + float(far[torch.arange(said.shape[0]), near].sum()) / (2 * within * math.log(2))
    which = float(-torch.log2(shares[near]).sum())
    return which + about


def homes(groups: torch.Tensor, forms: torch.Tensor) -> int:
    """Intention: how many named forms have a subgroup of their own - the subgroup most of the form lies in,
    where that form is also the most of the subgroup; no subgroup counted for two forms."""
    taken = set()
    for form in torch.unique(forms[forms >= 0]).tolist():
        inside = groups[forms == form]
        home = int(torch.bincount(inside).argmax())
        most = int(torch.bincount(forms[(groups == home) & (forms >= 0)]).argmax())
        if most == form:
            taken.add(home)
    return len(taken)


def ladder(points: torch.Tensor, forms: torch.Tensor | None = None) -> list:
    """Intention: for every price, dearest first: the grouping it gives - {"price" (the multiple), "groups" (each
    point's group, made from all the points), "count", "bits" (what that price's grouping costs on points it was
    not made from - held_out_bits - the price is chosen by this), "fit_bits" (on its own points), "homes" (named forms with a subgroup of their own, where forms are given)}."""
    whole, out = spread_of(points), []
    for price in PRICES:
        groups = torch.zeros(points.shape[0], dtype=torch.long) if math.isinf(price) else dp_means(points, price * whole)
        out.append({"price": price, "groups": groups, "count": int(groups.max()) + 1 if groups.numel() else 0,
                    "bits": held_out_bits(points, price if math.isinf(price) else price * whole), "fit_bits": group_bits(points, groups), "homes": homes(groups, forms) if forms is not None and groups.numel() else 0})
    return out


def own(rungs: list) -> int:
    """Intention: the place on the ladder of the concept's own price - the grouping of fewest bits (the dearest
    of equals: no more subgroups than pay for themselves)."""
    return min(range(len(rungs)), key=lambda at: (rungs[at]["bits"], at))


def eye_wide(ladders: list) -> int:
    """Intention: the place of the ONE price for every concept - the fewest bits over all their ladders together."""
    return min(range(len(PRICES)), key=lambda at: (sum(rungs[at]["bits"] for rungs in ladders), at))


def at_least_human(rungs: list, at: int, named: int) -> int:
    """Intention: from the chosen place, the first place at that price or cheaper where every named form met
    has a subgroup of its own. Never coarser than human use - WHERE THE PAIR'S READINGS CAN TELL THE FORMS APART.
    If no price gives every named form a home, the pair does not yet read them as different, and no price will
    make it: the chosen place stands. (Until 2026-11-28 this fell to the cheapest price; on real readings that
    gave 139 and more subgroups of one piece each, one hidden pair taught for every one.)"""
    for place in range(at, len(rungs)):
        if rungs[place]["homes"] >= named:
            return place
    return at


class Subgroups:
    """Intention: a concept's subgroups as its own pair reads them - the pair and the centres - able to say which
    subgroup any piece lies in."""

    def __init__(self, net, points: torch.Tensor, groups: torch.Tensor) -> None:
        """Intention: hold the pair and each subgroup's centre."""
        self.net, self.centres = net, centres_of(points, groups)

    def of(self, rows: torch.Tensor, is_there: torch.Tensor) -> torch.Tensor:
        """Intention: each row's subgroup - the nearest centre - and below nought where the concept is not there."""
        out = torch.full((rows.shape[0],), -1, dtype=torch.long)
        if bool(is_there.any()):
            out[is_there] = nearest(reads(self.net, rows[is_there]), self.centres)
        return out


class GroupSays(NodeSays):
    """Intention: "this piece lies in subgroup g of the concept", as a concept of its own on the same pieces -
    taught to an Eye hidden concept pair that reads the piece alone."""

    def __init__(self, parent_task, subgroups: Subgroups, group: int, name: str) -> None:
        """Intention: the parent's pieces and road; the subgroups and which one this is."""
        super().__init__(parent_task, subgroups.net, 0, 0, name)
        self.subgroups, self.group = subgroups, int(group)

    def said(self, rows: torch.Tensor, spread: torch.Tensor) -> torch.Tensor:
        """Intention: whether each piece lies in this subgroup (only pieces the concept is in can)."""
        return self.subgroups.of(rows, spread[:, 0] > 0.5) == self.group
