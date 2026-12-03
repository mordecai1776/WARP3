# WARP3/projects/pop_growth_lab/lab/merge.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/merge.py
#  Used by   : lab/merge_run.py, tests.
#  Uses      : lab/concept_world.py (WORLD, WIDTH, Learned), lab/modalities.py (ConceptRung), lab/tasks.py (Task),
#              lab/description.py (model_bits, data_bits); behemoth_eye/pairs/targets.py (soft_loss); torch, math.
#  Description:
#    TWO CONCEPTS BECOME ONE PAIR WHEN ONE PAIR SAYS BOTH FOR FEWER BITS - AND BOTH NAMES STAY.
#    THE WORLD FOR IT: the lowest concepts of the lab's world, and beside them concepts known to be the same
#    thing under another name (a_up is a_high), the opposite of one (a_low is not a_high), and one that is only
#    near one (a_well_up: a above its upper quarter) - so what is merged can be checked against the truth. Two
#    concepts that use them (up_corner, low_corner) show whether a merged name still works plugged in.
#    THE RULE (lab/judge.py - as right, for fewer weights): one pair may carry another concept when, on that
#    concept's own labels for pieces never shown, it is as right as the concept's own pair - straight, or turned
#    over where the other is its opposite (the pair already has an "is" and an "is not" side) - not lower by
#    more than that reading's noise. Then the other pair's weights are saved. Two concepts that only mostly
#    agree are not as right and stay apart. (Until 2026-11-28 this was decided by description length, which
#    merged two different concepts because weights outweighed answers; bits are still written, and decide nothing.)
#    THE CONCEPT LEVEL STAYS: `under` gives the merged-away name back as a Learned of its own name, answered by
#    the carrying pair (turned over if opposite); plugged into a higher concept it puts ITS OWN name on the place.
#  User intention (Andrew, 2026-11-27 20:11): "should try to merge concepts when possible, but keep a level of
#    separation down to the concept level."
# ============================================================================
"""Merge two concepts into one pair by description length; each keeps its own name."""
from __future__ import annotations

import math

import torch

from behemoth_eye.pairs.targets import soft_loss

from .concept_world import WIDTH, WORLD, Learned
from .description import data_bits, model_bits
from .judge import as_right
from .modalities import ConceptRung
from .tasks import Task

UPPER_QUARTER = 0.6745   # fault: ok where the normal numbers' upper quarter starts - the world's own detail


def _a_low(x):
    return (x[:, 0] <= 0).long()


def _a_well_up(x):
    return (x[:, 0] > UPPER_QUARTER).long()


def _up_corner(x):
    return (WORLD["a_high"][0](x) & WORLD["b_high"][0](x)).long()


def _low_corner(x):
    return (_a_low(x) & WORLD["b_high"][0](x)).long()


# Intention: the lowest concepts to try merging - the truth of each beside it: (rule, what it truly is).
LOWEST = {"a_high": (WORLD["a_high"][0], "itself"), "b_high": (WORLD["b_high"][0], "itself"), "a_mid": (WORLD["a_mid"][0], "itself"),
          "a_up": (WORLD["a_high"][0], "a_high under another name"), "a_low": (_a_low, "the opposite of a_high"),
          "a_well_up": (_a_well_up, "only near a_high")}
# Intention: concepts that use them: (rule, the lower concepts it is truly made of).
USERS = {"up_corner": (_up_corner, ("a_up", "b_high")), "low_corner": (_low_corner, ("a_low", "b_high"))}


def rung_of(name: str) -> Task:
    """Intention: the plain rule of a concept of this world."""
    return Task(name, WIDTH, 2, (LOWEST.get(name) or USERS[name])[0])


def concept(name: str, pool: int | None = None) -> ConceptRung:
    """Intention: a concept of this world alone."""
    return ConceptRung(rung_of(name)) if pool is None else ConceptRung(rung_of(name), pool=pool)


def said(net, rows: torch.Tensor) -> torch.Tensor:
    """Intention: the network's raw answers for these rows, the network left as it was found."""
    was = net.model.training
    try:
        return net.logits(rows.to(net.device)).float().cpu()
    finally:
        net.model.train(was)


def bits_under(net, rows: torch.Tensor, spread: torch.Tensor, opposite: bool = False) -> float:
    """Intention: the bits an answer costs when this network answers for these labels - turned over (its "is"
    read as "is not") when the labels are its opposite's."""
    logits = said(net, rows)
    return float(soft_loss(logits.flip(1) if opposite else logits, spread)) / math.log(2)


def right_under(net, rows: torch.Tensor, spread: torch.Tensor, opposite: bool = False) -> float:
    """Intention: the share of these rows the network answers as these labels say - turned over for an opposite."""
    answers = said(net, rows).argmax(1)
    return float(((1 - answers if opposite else answers) == spread.argmax(1)).float().mean())


def agree(a_net, b_net, rows: torch.Tensor) -> float:
    """Intention: the share of the rows the two networks answer alike (near nought: they are opposites)."""
    return float((said(a_net, rows).argmax(1) == said(b_net, rows).argmax(1)).float().mean())


def cheapest(own: dict, cross: dict, weights: dict, pieces: int) -> dict:
    """Intention: for two concepts a and b - `own[x]` the bits an answer costs x's pair on x's labels,
    `cross[(carrier, opposite)]` the bits an answer costs the carrier's pair on the OTHER's labels, `weights[x]`
    its weights in use - the bits apart, the fewest bits merged, which pair carries and whether turned over, and
    the saving (above nought: merge)."""
    apart = sum(model_bits(weights[x], pieces) + data_bits(own[x], pieces) for x in own)
    best = None
    for (carrier, opposite), bits_each in cross.items():
        merged = model_bits(weights[carrier], pieces) + data_bits(own[carrier], pieces) + data_bits(bits_each, pieces)
        if best is None or merged < best["merged_bits"]:
            best = {"carrier": carrier, "opposite": bool(opposite), "merged_bits": merged}
    return {**best, "apart_bits": apart, "saving": apart - best["merged_bits"]}


def proposal(a: Learned, b: Learned, got: dict, seed: int, pieces: int) -> dict:
    """Intention: the merge of two taught concepts weighed on the pieces never shown - `got[name]` is what each
    came to (its bits and weights). Both read the same pieces (the same numbers by the same road)."""
    rows, a_spread, _by = a.task.pieces(seed, False)
    _rows, b_spread, _by = b.task.pieces(seed, False)
    labels = {a.name: a_spread, b.name: b_spread}
    other = {a.name: b, b.name: a}
    cross = {(x.name, opposite): bits_under(x.net, rows, labels[other[x.name].name], opposite)
             for x in (a, b) for opposite in (False, True)}
    bits = cheapest({x.name: got[x.name]["bits"] for x in (a, b)}, cross, {x.name: got[x.name]["weights"] for x in (a, b)}, pieces)
    # THE DECISION (lab/judge.py): a pair may carry the other when, on the other's labels for the pieces never
    # shown, it is as right as the other's own pair (straight or turned over). Of the ways that hold, the one
    # that saves the most weights is taken. Bits are written beside it and decide nothing.
    count, ways = int(rows.shape[0]), []
    for x in (a, b):
        gone = other[x.name]
        for opposite in (False, True):
            right = right_under(x.net, rows, labels[gone.name], opposite)
            if as_right(right, got[gone.name]["right"], count):
                ways.append({"carrier": x.name, "opposite": opposite, "carrier_right_on_the_other": right, "saving": float(got[gone.name]["weights"])})
    best = max(ways, key=lambda way: (way["saving"], way["carrier_right_on_the_other"])) if ways else {"carrier": bits["carrier"], "opposite": bits["opposite"], "saving": 0.0}
    return {"a": a.name, "b": b.name, "agree": agree(a.net, b.net, rows), "apart_bits": bits["apart_bits"], "merged_bits": bits["merged_bits"],
            "bits_saved": bits["saving"], **best, "merge": bool(ways)}


def merged(proposals: list) -> dict:
    """Intention: {a name merged away: (the name whose pair carries it, whether turned over)} - the proposals
    that save bits are taken biggest saving first; a concept already merged away, or already carrying, is left as
    it is (its own pair is gone, or its answers are already someone's), so no chain of carriers forms."""
    away, carrying = {}, set()
    for p in sorted((p for p in proposals if p["merge"]), key=lambda p: -p["saving"]):
        gone = p["b"] if p["carrier"] == p["a"] else p["a"]
        if gone in away or gone in carrying or p["carrier"] in away:
            continue
        away[gone] = (p["carrier"], p["opposite"])
        carrying.add(p["carrier"])
    return away


def under(name: str, learned: dict, away: dict) -> Learned:
    """Intention: the concept by its own name - its own pair, or, merged away, the carrying pair answering under
    this name (turned over if it is the opposite). The concept level stays."""
    if name not in away:
        return learned[name]
    carrier, opposite = away[name]
    return Learned(name, learned[carrier].task, learned[carrier].net, opposite=opposite)
