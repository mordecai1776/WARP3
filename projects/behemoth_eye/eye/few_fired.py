# WARP3/projects/behemoth_eye/eye/few_fired.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/few_fired.py
#  Used by   : eye/concept_cycle.py (ConceptCycle.run - what each cycle hands the relations from the layer),
#              eye/eye.py (Eye._relate_actions); design/tests/test_andrews_words_2026_12_13_few_fire.py.
#  Uses      : heapq.
#  Description:
#    Of the activation layer's answer for every concept, the few the relations take: the concepts that ran, and as
#    many again of the concepts the layer said most surely are not here (its most negative answers). The ones that
#    ran say what is here; the ones most surely not say what it is set against - so opposites are still measured
#    (before, the layer's answer for every concept was written every cycle, which no Eye holds at millions of
#    concepts). Nothing else is taken.
#  User intention (Andrew, 2026-12-13 11:21): "It should have millions of concepts in the end and only a few should
#    be tought or fire at any given time".
# ============================================================================
"""The few of the layer's answers the relations take: what ran, and as many of what is most surely not here."""
from __future__ import annotations

import heapq


def fired_and_surely_not(layer: dict, ran) -> dict:
    """Intention: the layer's answer for the names that ran, and for as many others as ran whose answer is most
    surely "not here" (below 0, most negative first)."""
    ran = [n for n in ran if n in layer]
    if not ran:
        return {}
    taken = set(ran)
    against = heapq.nsmallest(len(ran), ((v, n) for n, v in layer.items() if n not in taken and float(v) < 0.0))
    out = {n: layer[n] for n in ran}
    out.update({n: v for v, n in against})
    return out
