# WARP3/projects/behemoth_eye/eye/training/stages.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/training/stages.py
#  Used by   : training/__init__.py; eye/growing.py (self-training each
#              round of growth); eye/tests.
#  Uses      : eye/eye.py (Eye), eye/space.py (names_vector), eye/concepts.py,
#              eye/concept_cycle.py (sides, looks, adapter rows),
#              (IS, IS_NOT), eye/activation.py (REST); torch.
#  Description:
#    The training stages, first version:
#      * on its own — `Eye.teach` (whole pieces) and `teach_at` (the places
#        in a piece where the concept is, against the parts away from them);
#        `teach_nothing` teaches the activation layer that a piece holds
#        nothing it knows;
#      * with the master — `teach_master` teaches the master the conclusion
#        the unit came to on a piece (its tags, pooled); `train_with_master`
#        runs a set of pieces through the whole unit, teaching the concepts
#        on each, then the master on what the unit then concludes;
#      * as dependency units — `teach_unit` teaches every pair of a unit on
#        the same pieces in the same pass, so what depends on what stays true;
#      * self-training — `self_train` turns each pair's set-aside inverse
#        readings into examples for its normal network, weighted by how sure
#        the inverse network was and by the share of the output the pair has
#        earned for it (the better the pair has done, the more the inverse is
#        trusted), then lets those readings go.
#      * shared concepts — `align_heads` teaches each head's adapter to land
#        a piece where its concepts are and away from the others.
#  User intention (Andrew, 2026-09-19):
#    "All concepts will be shared across modalities."
#    "The point of the negative side is a later mechanism for self training."
#    "the negative network is trained on the world so the better the system
#    does the more likely its inverse is the right answer."
# ============================================================================
"""Training stages for the Eye."""
from __future__ import annotations

import torch

from ..activation import REST
from ..concept_cycle import first_looks, line_of, sides_of
from ..concepts import IS, IS_NOT
from ..space import names_vector


def teach_at(eye, name: str, taken, places: list) -> dict:
    """Teach a concept where it is in a piece: `places` are (side, center, span).

    Intention: the looks at those places are what it is; the halves of the
    whole that hold none of them are what it is not.
    """
    sides, here, away = eye.looks_at_and_away(taken, places)
    return eye.teach_looks(eye.named(name), sides, here, away)


def align_heads(eye, examples: list) -> list:
    """Heads landing on shared concepts: each piece's adapter taught where its concepts are.

    Intention: `examples` are (piece, names it is). The wanted place is
    every name it is at +1 and every other defined concept at -1 (squashed
    together), so pieces of different concepts are pushed apart as well as
    toward their own — the same concept lands in the same place whichever
    head it came in by, and nothing collapses onto one place.
    """
    said = []
    concepts = [n for n in eye.concepts.pairs]
    for taken, names in examples:
        present = {eye.named(n) for n in names}
        wanted = torch.tanh(names_vector({n: (1.0 if n in present else -1.0) for n in concepts}))
        sides = sides_of(taken)
        side = sides["data"]
        looks = [look for look in first_looks(sides) if look.side == "data"]
        said.append(eye.adapters.align(side.modality, side.kind, side.shape,
                                       [line_of(side, look) for look in looks], wanted))
    return said


def teach_nothing(eye, taken) -> dict:
    """Intention: the activation layer learns that this piece holds nothing it knows — it rests."""
    state = eye.first_state(taken)
    return eye.concept_activation.learn(state.reshape(1, -1), [REST])


def pooled_conclusion(seen) -> torch.Tensor:
    """Intention: the conclusion a piece came to — every tag's strength by name, squashed into -1..1."""
    total: dict = {}
    for tag in seen.tags:
        if tag.get("node"):
            continue
        total[tag["name"]] = total.get(tag["name"], 0.0) + tag["strength"]
    return torch.tanh(names_vector(total))


def teach_master(eye, seen) -> dict:
    """Intention: the master learns to answer, from what it read, the conclusion the unit came to;
    the master carry gate then learns which activated pairs lowered the master's error."""
    # Intention (2026-10-09, fix 4.4): none held back inside the pair — the
    # master's check rows are the practice's (eye/master_practice.py).
    wanted = pooled_conclusion(seen)
    said = eye.master.learn(seen.master_input.reshape(1, -1), wanted.reshape(1, -1),
                            holdable=[False])
    carry_gate = getattr(eye, "master_carry", None)
    if carry_gate is not None and getattr(seen, "carry_candidates", None):
        carry_said = carry_gate.learn_from_master(
            eye.master,
            getattr(seen, "master_settled", None),
            getattr(seen, "master_base_pooled", None),
            seen.carry_candidates,
            wanted,
        )
        if isinstance(said, dict):
            said = {**said, "master_carry": carry_said}
    return said


def train_with_master(eye, examples: list) -> list:
    """The concepts, then the master, on the same pieces.

    Intention: `examples` are (piece, names it is). Each piece teaches every
    defined concept (it is, or it is not), then is seen by the whole unit,
    and the master learns the conclusion reached.
    """
    said = []
    for taken, names in examples:
        present = set(names)
        for concept in [n for n, c in eye.concepts.pairs.items() if c.kind == "concept"]:
            eye.teach(concept, taken, concept in present)
        seen = eye.see(taken)
        said.append(teach_master(eye, seen))
    return said


def teach_unit(eye, unit: list, examples: list) -> dict:
    """Every pair of a dependency unit, taught on the same pieces in one pass.

    Intention: `examples` are (piece, names it is). The pairs in the unit
    learn together, piece by piece, so none gets ahead of what it depends on.
    """
    said = {}
    for taken, names in examples:
        present = set(names)
        for name in unit:
            if name in eye.concepts.pairs:
                said[name] = eye.teach(name, taken, name in present)
    return said


def self_train(eye) -> dict:
    """Each pair's set-aside inverse readings, turned into examples for it.

    Intention: the inverse network says what an input is NOT. Reversed, it
    says what it is: its "is not" share is the "is" answer. Each example is
    weighted by how sure it was (how far from even) times the share the
    pair has earned for its inverse. Nothing crosses a set line; weak
    readings simply count for little. The readings are then let go.
    """
    taught = {}
    for name, concept in eye.concepts.pairs.items():
        # Intention (2026-10-09, fix 4.9, check C9): only pairs already in
        # memory — reading `.pair` loaded every saved pair from disk. A pair
        # still on disk set nothing aside this sitting; its saved readings
        # come back with it the next time it is used.
        pair = concept.peek_pair() if hasattr(concept, "peek_pair") else concept.pair
        if pair is None:
            continue
        readings = list(pair.set_aside)
        pair.set_aside.clear()
        if not readings:
            continue
        inputs = torch.stack([r["input"] for r in readings]).float()
        inverse = torch.tensor([r["inverse"] for r in readings])
        is_share = inverse[:, pair.classes.index(IS_NOT)]
        labels = [IS if float(v) >= 0.5 else IS_NOT for v in is_share]
        weights = (2.0 * (is_share - 0.5)).abs() * float(pair.share.share)
        if float(weights.sum()) <= 0.0:
            continue
        pair.learn(inputs, labels, weights=weights, holdable=[False] * len(labels))
        taught[name] = len(labels)
    return taught
