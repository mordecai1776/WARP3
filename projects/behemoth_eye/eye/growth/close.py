# WARP3/projects/behemoth_eye/eye/growth/close.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/close.py
#  Used by   : eye/growth/gaps.py (`close_gaps` — which models are one
#              concept held twice), eye/growing.py (the merge, tried through
#              the creation cycle), eye/tests/test_merging.py.
#  Uses      : eye/relations/space.py (ConceptSpace — the distances and the
#              real concepts' scale), eye/growth/retire.py (retire),
#              pairs/inverse_share.py (combine — a pair's answer, read with no
#              side effects); torch.
#  Description:
#    MODELS THAT ARE TOO CLOSE MERGE INTO ONE.
#      * Which: two models whose answers are surely closer than two real
#        concepts ever are (relations/space.py). A person's concept is kept;
#        otherwise the one that has fired more is kept, and the other goes
#        into it.
#      * How: the two are pairs of pop networks that may have grown to
#        different shapes, so their weights cannot simply be averaged (that
#        needs the same shape and the units lined up — Git Re-Basin, ZipIt).
#        They are merged in what they DO instead (function space, as in
#        distillation): on every example either of them held back, the kept
#        pair is taught the two pairs' answers averaged by how right each is
#        on what it held back — the competence of each, as Fisher-weighted
#        averaging weighs each model by how sure it is (Matena & Raffel
#        2022). It is taught again while that brings its answers closer to
#        the average, and stops when a step brings them no closer (measured,
#        no count set). Then the other is retired and its name leads to the
#        kept one.
#    Every merge goes through the creation cycle: it is kept only if the Eye
#    does at least as well on held-back pieces, else undone exactly.
#  User intention (Andrew, 2026-09-26): "The system itself should have a
#    system to merge models and that should take care of duplicate pairs ...
#    a simple concept when two models are to close together the merge into
#    one ... if we cant find it in ai stuff we need to look at it as a pure
#    math problem. In any case all models should be trying to merge all the
#    time and try to refine themselves down to their concept."
# ============================================================================
"""Merging models that are one concept held twice: which, and how (in what they do, weighted by competence)."""
from __future__ import annotations

import torch

from ...pairs.inverse_share import combine
from ..relations.space import REAL, ConceptSpace, trusted
from .retire import retire


def answers(pair, inputs: torch.Tensor) -> torch.Tensor:
    """Intention: a pair's answer over its classes for each input — as `read` gives it, with nothing set aside."""
    with torch.no_grad():
        normal = pair.normal.logits(inputs.float())
        inverse = pair.inverse.logits(inputs.float())
        return torch.softmax(combine(normal, inverse, pair.share.share), dim=1)


def competence(pair) -> float:
    """Intention: how right a pair is on what it held back — the weight its answers carry in a merge."""
    return max(float(pair.check()["normal"]["accuracy"]), 0.0)


def which_way(eye, a: str, b: str) -> tuple:
    """(goes, kept) — a person's concept is kept; else the one that has fired more; else the older.

    Intention: the name that holds more of what the Eye knows stays.
    """
    pa, pb = eye.concepts.pairs[a], eye.concepts.pairs[b]
    if (pa.kind == REAL) != (pb.kind == REAL):
        return (b, a) if pa.kind == REAL else (a, b)
    fired = {n: eye.stats.get(n, {}).get("fired", 0) for n in (a, b)}
    if fired[a] != fired[b]:
        return (b, a) if fired[a] > fired[b] else (a, b)
    return (b, a) if int(getattr(pa, "born", 0)) <= int(getattr(pb, "born", 0)) else (a, b)


def close_gaps(eye, gram=None, read: dict | None = None) -> list:
    """Intention: every two models surely closer than two real concepts are, as merge gaps {kind, names: [goes, kept], why}.

    Intention (Andrew, 2026-12-09): guarded against standing broader/narrower
    asymmetry (same_concept.is_broader_asymmetry), so a narrower concept is
    never merged into a broader one just because their answers correlate.
    """
    kinds = {n: p.kind for n, p in eye.concepts.pairs.items()}
    space = ConceptSpace(eye.concept_relations, kinds, trusted(eye))
    scale = space.closest_real()
    if gram is None or read is None:
        from .same_concept import relation_readings
        gram, read = relation_readings(eye)
    from .same_concept import is_broader_asymmetry
    out, taken = [], set()
    for a, b, d in space.too_close():
        if a in taken or b in taken:
            continue
        if gram is not None and read is not None and a in gram.index and b in gram.index:
            if is_broader_asymmetry(read, gram.index[a], gram.index[b]):
                continue
        goes, kept = which_way(eye, a, b)
        taken |= {goes, kept}
        out.append({"kind": "close", "names": [goes, kept],
                    "why": f"answers alike (distance {d:.3f}, closer than the closest two real concepts, {scale:.3f})"})
    return out


def merge_close(eye, goes: str, kept: str) -> dict:
    """Two pairs merged in what they do: the kept one taught their competence-weighted answers on every example either held back.

    Intention: with no held-back example on either side there is nothing
    to teach from; the other is still retired into the kept one (they were
    measured alike on the Eye's own looks), and the creation cycle decides.
    """
    one, other = eye.concepts.pairs[goes], eye.concepts.pairs[kept]
    held = [x for p in (one, other) for x in p.pair.normal.held_x]
    steps = 0
    if held:
        device = other.pair.normal.device
        inputs = torch.stack([x.to(device) for x in held]).float()
        wa, wb = competence(one.pair), competence(other.pair)
        total = wa + wb
        mix_a, mix_b = (wa / total, wb / total) if total > 0 else (0.5, 0.5)
        target = mix_a * answers(one.pair, inputs) + mix_b * answers(other.pair, inputs)

        def apart() -> float:
            """Intention: how far the kept pair's answers are from the target (cross-entropy)."""
            return float(-(target * answers(other.pair, inputs).clamp(min=1e-12).log()).sum(dim=1).mean())
        before = apart()
        while steps < 100:
            other.pair.learn_soft(inputs, target, holdable=[False] * len(inputs))
            steps += 1
            now = apart()
            if now >= before:
                break
            before = now
    retire(eye, goes)
    eye.aliases[str(goes)] = str(kept)
    return {"steps": steps, "examples": len(held)}
