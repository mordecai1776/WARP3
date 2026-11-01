# WARP2/projects/behemoth_eye/eye/growth/retire.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/growth/retire.py
#  Used by   : eye/eye.py (Eye.grow).
#  Uses      : nothing beyond the Eye's parts.
#  Description:
#    Retiring and merging concept-side pairs, by their family's rules. A
#    retired pair is taken out of the book and never activated again (its
#    place in the activation layer is kept, so nothing else moves). A merge
#    teaches the pair kept what the other one had held back, then retires
#    the other and records its name as an alias, so anything given the old
#    name reaches the pair that holds it now.
#  User intention (the Eye's knowledge, families table): hidden — "pruned if
#    it never fires again after a failed probe"; synthetic — "merges into a
#    hidden/concept pair after evidence that they are the same".
# ============================================================================
"""Retiring and merging pairs."""
from __future__ import annotations

import torch


def retire(eye, name: str) -> None:
    """Intention: the pair leaves the book and the activation layer never activates it again."""
    pair = eye.concepts.pairs.get(str(name))
    # User intention (Andrew, 2026-09-27): "but always keep networks for each concept"
    # Never retire a real concept network; distinct concepts must always retain their networks.
    if pair is not None and getattr(pair, "kind", "") == "concept":
        return
    eye.concepts.pairs.pop(str(name), None)
    eye.concept_activation.retire(str(name))


def merge(eye, source: str, into: str) -> None:
    """Intention: `into` learns what `source` held back, `source` retires, and its name leads to `into`."""
    gone, kept = eye.concepts.pairs[str(source)], eye.concepts.pairs[str(into)]
    held_x, held_t = list(gone.pair.normal.held_x), list(gone.pair.normal.held_t)
    if held_x:
        dev = kept.pair.normal.device
        kept.pair.learn_soft(torch.stack([x.to(dev) for x in held_x]),
                             torch.stack([t.to(dev) for t in held_t]))
    retire(eye, source)
    eye.aliases[str(source)] = str(into)
