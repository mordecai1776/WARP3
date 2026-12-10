# WARP3/projects/behemoth_eye/eye/growth/same_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/same_concept.py
#  Used by   : eye/growth/gaps.py (synonym_merges, is_broader_asymmetry,
#              relation_cases, homonym_splits), eye/growing.py (link_same_concept,
#              apply_homonym_split, apply_relation_links), eye/growth/close.py.
#  Uses      : eye/relations/four_way.py (readings), eye/relations/space.py
#              (REAL, ConceptSpace, trusted), eye/growth/close.py (answers,
#              competence, which_way), eye/hierarchy/split.py (split); torch.
#  Description:
#    Synthetic-to-concept merging and the other concept-identity cases, all
#    judged from measured relations (never a set number):
#      * Synthetic -> Concept: a synthetic pair (named or unnamed) merges into
#        a real concept pair when their four-way synonym relation stands above
#        its own standard error (1 / sqrt(shared)) with no standing broader/
#        narrower asymmetry. If no concept matches yet, the synthetic pair is
#        left alone (the concept has not been found yet); duplicate synthetic
#        pairs that match each other still collapse into one waiting cluster.
#      * Different real concepts that are the same concept (e.g. sofa/couch):
#        neither person-defined concept is deleted; they are linked in
#        `eye.same_concepts` and cross-distilled on their held-back examples
#        through the creation cycle.
#      * Broader / narrower (subset/superset, e.g. cat/animal): guarded by
#        standing `broader` asymmetry so they are recorded as subsumption links
#        instead of falsely merged.
#      * Opposites (standing negative value): recorded as opposite links and
#        never merged.
#      * Same name, different concepts (homonyms): when one pair's held-back
#        positive examples split cleanly into two negatively correlated halves
#        with positive signed modularity gain (hierarchy/split.py), two hidden
#        sub-senses are created under it through the creation cycle.
#  User intention (Andrew, 2026-12-09): "The synthetic pairs should have a
#    system to merge them into concept pairs and if there are none there it
#    just means they have not been found yet there should also be a system to
#    handel other cases like when different things are the same concept."
# ============================================================================
"""Synthetic-to-concept merging, same-concept linking, and related relation cases."""
from __future__ import annotations

import torch

from ..hierarchy.split import split as modularity_split
from ..relations.four_way import readings as four_way_readings
from ..relations.space import REAL, ConceptSpace, trusted
from .close import answers, competence, which_way


def relation_readings(eye) -> tuple:
    """Read four-way relations once for the current concept-side gram, or (None, None) if empty."""
    gram = eye.concept_relations.own if eye.concept_relations.own.names else eye.concept_relations.train
    if not gram.names:
        return None, None
    return gram, four_way_readings(gram)


def is_broader_asymmetry(read: dict, i: int, j: int) -> bool:
    """Whether name i and name j have a standing broader/narrower asymmetry that dominates their sameness.

    Intention: |broader| > 1/sqrt(shared) AND |broader| > value — so a true
    subset/superset (cat inside animal) is guarded from merging, while a small
    norm difference between two identical concepts (value >> |broader|) is not.
    """
    shared = float(read["shared"][i, j])
    if shared <= 0.0:
        return False
    error = 1.0 / (shared ** 0.5)
    broader = abs(float(read["broader"][i, j]))
    return broader > error and broader > float(read["value"][i, j])


def synonym_merges(eye, busy: set = frozenset(), gram=None, read: dict | None = None) -> list:
    """Every measured same-concept pair from four-way readings: synthetic->concept, synthetic<->synthetic, and concept<->concept.

    Intention: a pair is a synonym candidate when its four-way value is
    positive, its synonym reading is positive, it stands above its own
    standard error (1 / sqrt(shared)), and there is no standing broader/
    narrower asymmetry. Synthetic pairs with no matching concept are left
    untouched here (not found yet); two real concepts that are the same
    concept are linked non-destructively (`same_concept`) rather than retired.
    """
    if gram is None or read is None:
        gram, read = relation_readings(eye)
    if gram is None or read is None:
        return []
    pairs = eye.concepts.pairs
    n = len(gram.names)
    if n < 2:
        return []
    upper = torch.triu(torch.ones(n, n, dtype=torch.bool, device=read["value"].device), diagonal=1)
    shared = read["shared"]
    error = 1.0 / shared.clamp(min=1e-12).sqrt()
    broader_dom = (read["broader"].abs() > error) & (read["broader"].abs() > read["value"])
    same_mask = (
        upper
        & read["stands"]
        & (read["value"] > 0.0)
        & (read["synonym"] > 0.0)
        & (~broader_dom)
    )
    coords = same_mask.nonzero().tolist()
    if not coords:
        return []
    scored = []
    for i, j in coords:
        a, b = gram.names[i], gram.names[j]
        if a not in pairs or b not in pairs:
            continue
        scored.append((float(read["value"][i, j]), float(read["synonym"][i, j]), int(float(shared[i, j])), a, b))
    scored.sort(key=lambda row: row[0], reverse=True)

    out, taken = [], set(busy)
    same_links = getattr(eye, "same_concepts", {})
    for val, syn, count, a, b in scored:
        if a in taken or b in taken:
            continue
        pa, pb = pairs[a], pairs[b]
        if pa.kind == REAL and pb.kind == REAL:
            if b in same_links.get(a, ()):
                continue
            taken |= {a, b}
            out.append({
                "kind": "same_concept",
                "names": [a, b],
                "why": f"different concepts answering as the same concept (value {val:.3f}, synonym {syn:.3f}, shared {count})",
            })
            continue
        goes, kept = which_way(eye, a, b)
        taken |= {goes, kept}
        out.append({
            "kind": "close",
            "names": [goes, kept],
            "why": f"measured same concept (value {val:.3f}, synonym {syn:.3f}, shared {count})",
        })
    return out


def relation_cases(eye, gram=None, read: dict | None = None) -> dict:
    """Measured non-merge relation cases: standing broader/narrower subsumptions and standing opposites."""
    if gram is None or read is None:
        gram, read = relation_readings(eye)
    if gram is None or read is None:
        return {"broader": [], "opposite": []}
    pairs = eye.concepts.pairs
    n = len(gram.names)
    if n < 2:
        return {"broader": [], "opposite": []}
    device = read["value"].device
    upper = torch.triu(torch.ones(n, n, dtype=torch.bool, device=device), diagonal=1)
    shared = read["shared"]
    error = 1.0 / shared.clamp(min=1e-12).sqrt()

    broader_mask = upper & (shared > 0) & (read["broader"].abs() > error)
    broader_rows = []
    for i, j in broader_mask.nonzero().tolist():
        a, b = gram.names[i], gram.names[j]
        if a not in pairs or b not in pairs:
            continue
        score = float(read["broader"][i, j])
        if score > 0.0:
            broader_rows.append((a, b, score))
        else:
            broader_rows.append((b, a, -score))

    opp_mask = upper & read["stands"] & (read["value"] < 0.0)
    opp_rows = []
    for i, j in opp_mask.nonzero().tolist():
        a, b = gram.names[i], gram.names[j]
        if a not in pairs or b not in pairs:
            continue
        opp_rows.append((a, b, float(read["value"][i, j])))

    return {"broader": broader_rows, "opposite": opp_rows}


def apply_relation_links(eye, cases: dict) -> dict:
    """Record standing broader/narrower and opposite links on the Eye without merging them."""
    links = getattr(eye, "concept_links", None)
    if links is None:
        links = eye.concept_links = {"broader": {}, "opposite": {}, "senses": {}}
    broader_map = links.setdefault("broader", {})
    opp_map = links.setdefault("opposite", {})
    added_broader, added_opp = 0, 0
    for parent, child, score in cases.get("broader", []):
        bucket = broader_map.setdefault(parent, {})
        if child not in bucket:
            added_broader += 1
        bucket[child] = round(float(score), 4)
    for a, b, val in cases.get("opposite", []):
        ba = opp_map.setdefault(a, {})
        bb = opp_map.setdefault(b, {})
        if b not in ba:
            added_opp += 1
        ba[b] = round(float(val), 4)
        bb[a] = round(float(val), 4)
    return {"broader_added": added_broader, "opposite_added": added_opp}


def link_same_concept(eye, a: str, b: str) -> dict:
    """Link two different real concepts as the same concept and cross-distill their held-back answers without retiring either."""
    a, b = str(a), str(b)
    eye.same_concepts.setdefault(a, set()).add(b)
    eye.same_concepts.setdefault(b, set()).add(a)
    pa, pb = eye.concepts.pairs[a], eye.concepts.pairs[b]
    held = [x for p in (pa, pb) for x in p.pair.normal.held_x]
    steps = 0
    if held:
        device = pa.pair.normal.device
        inputs = torch.stack([x.to(device) for x in held]).float()
        wa, wb = competence(pa.pair), competence(pb.pair)
        total = wa + wb
        mix_a, mix_b = (wa / total, wb / total) if total > 0.0 else (0.5, 0.5)
        target = mix_a * answers(pa.pair, inputs) + mix_b * answers(pb.pair, inputs)
        for p in (pa, pb):
            def apart(pair=p.pair) -> float:
                """Intention: how far this pair's answers sit from the shared target (cross-entropy); training stops when it no longer falls."""
                return float(-(target * answers(pair, inputs).clamp(min=1e-12).log()).sum(dim=1).mean())
            before = apart()
            while True:
                p.pair.learn_soft(inputs, target, holdable=[False] * len(inputs))
                steps += 1
                now = apart()
                if now >= before:
                    break
                before = now
    return {"linked": [a, b], "steps": steps, "examples": len(held)}


def homonym_splits(eye, busy: set = frozenset()) -> list:
    """Detect pairs whose held-back positives split cleanly into two distinct concepts (same name, different concepts).

    Intention: when one name covers two different things (e.g. a homonym),
    its held-back positive examples form two clusters with positive signed
    modularity gain (hierarchy/split.py) whose centroids are at least as far
    apart as two real concepts (or negatively correlated when no real scale
    exists yet).
    """
    kinds = {n: p.kind for n, p in eye.concepts.pairs.items()}
    scale = ConceptSpace(eye.concept_relations, kinds, trusted(eye)).closest_real()
    senses = getattr(eye, "concept_links", {}).get("senses", {})
    out = []
    for name, pair in eye.concepts.pairs.items():
        if name in busy or name in senses:
            continue
        xs = list(pair.pair.normal.held_x)
        ts = list(pair.pair.normal.held_t)
        pos = [x.detach().cpu().float().reshape(-1) for x, t in zip(xs, ts)
               if float(t[0] if t.ndim > 0 else t) > 0.5]
        if len(pos) < 4:
            continue
        mat = torch.stack(pos)
        norms = mat.norm(dim=1, keepdim=True)
        if not bool((norms > 1e-12).all()):
            continue
        unit = mat / norms
        sim = (unit @ unit.T).clamp(-1.0, 1.0)
        sim.fill_diagonal_(0.0)
        side, gain = modularity_split(sim)
        if gain <= 0.0:
            continue
        left = unit[side > 0]
        right = unit[side < 0]
        if len(left) < 2 or len(right) < 2:
            continue
        c_left = left.mean(dim=0)
        c_right = right.mean(dim=0)
        n_left, n_right = float(c_left.norm()), float(c_right.norm())
        if n_left <= 1e-12 or n_right <= 1e-12:
            continue
        cos = float((c_left @ c_right) / (n_left * n_right))
        dist = (max(0.0, 2.0 * (1.0 - max(-1.0, min(1.0, cos))))) ** 0.5
        distinct = (dist >= scale) if scale is not None else (cos < 0.0)
        if not distinct:
            continue
        out.append({
            "kind": "split_homonym",
            "names": [name],
            "side": side,
            "why": f"same name covering two distinct clusters (modularity gain {gain:.3f}, centroid distance {dist:.3f})",
        })
    return out


def apply_homonym_split(eye, name: str, side: torch.Tensor) -> dict:
    """Split one pair's two distinct positive clusters into two hidden sub-senses linked under it."""
    pair = eye.concepts.pairs[str(name)]
    xs = list(pair.pair.normal.held_x)
    ts = list(pair.pair.normal.held_t)
    pos = [x for x, t in zip(xs, ts) if float(t[0] if t.ndim > 0 else t) > 0.5]
    left = [x for x, s in zip(pos, side.tolist()) if s > 0]
    right = [x for x, s in zip(pos, side.tolist()) if s < 0]
    if not left or not right:
        return {"parent": name, "senses": []}
    made = []
    device = pair.pair.normal.device
    for idx, (mine, other) in enumerate(((left, right), (right, left)), start=1):
        sense = eye.concepts.add_hidden([f"{name}:sense:{idx}"])
        eye.concept_activation.join(sense.name)
        inputs = torch.stack([x.to(device) for x in mine + other]).float()
        targets = torch.tensor([[1.0, 0.0]] * len(mine) + [[0.0, 1.0]] * len(other),
                               dtype=torch.float32, device=device)
        sense.pair.learn_soft(inputs, targets)
        eye.concept_dependencies.saw(str(name), {sense.name: 1.0})
        made.append(sense.name)
    links = getattr(eye, "concept_links", None)
    if links is None:
        links = eye.concept_links = {"broader": {}, "opposite": {}, "senses": {}}
    links.setdefault("senses", {})[str(name)] = list(made)
    return {"parent": str(name), "senses": made}
