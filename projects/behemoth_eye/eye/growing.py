# WARP3/projects/behemoth_eye/eye/growing.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growing.py
#  Used by   : eye/eye.py (Eye.grow).
#  Uses      : divide_out.py (DivideOut - base concepts found inside concepts, BUILD_LOG 2697),
#              growth/gaps.py, growth/retire.py, growth/close.py
#              (merge_close), growth/meta.py (moved),
#              training/stages.py (self_train), synthetic/converging.py
#              (through eye.convergence).
#  Description:
#    One round of growth for an Eye:
#     -1. base concepts divided out (BUILD_LOG 2697, eye/divide_out.py): for each concept taught by a labelled look
#         this turn, the node of its own network that is a part of it becomes a hidden concept linked under it;
#      0. every synthetic pair that holds tokens it was not trained on is
#         trained from them (Eye.train_held), for the time this round has
#         and in the order of what each is measurably learning a second
#         (#121);
#      1. self-training — each pair learns from its set-aside inverse
#         readings (the negative side's later mechanism);
#      2. every gap found (retire, merge) is tried through the creation
#         cycle, kept only if the Eye does at least as well on held-back
#         pieces;
#      3. every tag-token that has converged into a concept is merged into
#         it (the token leads to the concept; its holder lets it go), tried
#         the same way;
#      4. each meta pair proposes a move of its setting; the move is tried
#         the same way, and the meta pair learns from what happened.
#    Every step leaves a receipt.
#  User intention (Andrew, 2026-09-19):
#    "This will all grow out with the growth things for it laid out in the
#    knowledge for the eye." "The point of the negative side is a later
#    mechanism for self training."
# ============================================================================
"""One round of growth for an Eye."""
from __future__ import annotations

import time

from .growth.gaps import find_gaps
from .growth.meta import moved
from .growth.close import merge_close
from .growth.retire import merge, retire
from .growth.same_concept import apply_homonym_split, apply_relation_links, link_same_concept, relation_cases
from .training.stages import self_train


def grow(eye, seconds: float = 0.0) -> list:
    """Intention: self-train, then try every gap, every converged tag-token and every meta proposal through the creation cycle; the receipts of this round."""
    receipts = []
    deadline = time.monotonic() + seconds if seconds > 0 else None

    def expired():
        """Intention: stop between indivisible growth steps when the budget is spent."""
        return deadline is not None and time.monotonic() >= deadline

    # Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:53: "it should also have a system to find more base concepts of
    # things and all the funtions of mergeing and droping that it had before"): first the base concepts are
    # divided out of the concepts this turn's looks taught; the merging and dropping below then work on them too.
    from .divide_out import DivideOut
    for divided in DivideOut(eye).run(expired):
        if divided.get("divided"):
            receipts.append({"decision": f"divided out {divided['divided']} of {divided['concept']}", **divided})
    eye.growth.known = None
    for trained in eye.train_held(limit=1, seconds=seconds):
        receipts.append(eye.growth.record("synthetic trained", trained["synthetic"],
                                          f"from {trained['tokens']} of its {trained['of']} token(s), "
                                          f"{trained['made']} made each; right "
                                          f"{trained['right_before']:.3g} -> {trained['right_after']:.3g}"))
    if expired():
        return receipts
    left_birth = (deadline - time.monotonic()) if deadline is not None else 0.0
    for paid in eye.retrain_owed_birth(seconds=max(0.0, left_birth) if deadline is not None else 0.0):
        receipts.append(eye.growth.record(
            "birth retrain paid", paid["name"],
            f"via {paid['path']} on {paid['rows']} birth row(s) in {paid['steps']} step(s)",
        ))
    if expired():
        return receipts
    taught = self_train(eye)
    # Intention: the Eye has learned since anything was measured; the first
    # trial measures it afresh, and each trial after reads what the one
    # before left (growth/cycle.py).
    eye.growth.known = None
    if taught:
        receipts.append(eye.growth.record("self-training", ", ".join(sorted(taught)),
                                          f"inverse readings taught back: {taught}"))
    for gap in find_gaps(eye):
        if expired():
            return receipts
        names = gap["names"]
        if any(n not in eye.concepts.pairs for n in names):
            continue
        if gap["kind"] == "close":
            receipts.append(eye.growth.trial(eye, "merge", names[0], gap["why"] + f", into {names[1]}",
                                             lambda a=names[0], b=names[1]: merge_close(eye, a, b),
                                             touched=names))
            continue
        if gap["kind"] == "same_concept":
            # Intention (Andrew, 2026-12-09): two different real concepts that
            # answer as the same concept are linked and cross-distilled without
            # retiring either person-defined network.
            receipts.append(eye.growth.trial(eye, "same concept", f"{names[0]} = {names[1]}", gap["why"],
                                             lambda a=names[0], b=names[1]: link_same_concept(eye, a, b),
                                             touched=names))
            continue
        if gap["kind"] == "split_homonym":
            # Intention (Andrew, 2026-12-09): one name covering two distinct
            # concepts splits into two hidden sub-senses under it.
            receipts.append(eye.growth.trial(eye, "split homonym", names[0], gap["why"],
                                             lambda n=names[0], s=gap["side"]: apply_homonym_split(eye, n, s),
                                             touched=names))
            continue
        if gap["kind"] == "fold":
            # Intention (Andrew, 2026-11-01): one concept written two ways —
            # the kept pair learns what the other held back, the other
            # retires (its file put away, keeping.py), and its name is a
            # second token for the kept one.
            receipts.append(eye.growth.trial(eye, "merge", names[0], gap["why"] + f", into {names[1]}",
                                             lambda a=names[0], b=names[1]: merge(eye, a, b),
                                             touched=names))
            continue
        if gap["kind"] == "retire":
            receipts.append(eye.growth.trial(eye, "retire", names[0], gap["why"],
                                             lambda n=names[0]: retire(eye, n), touched=names))
        else:
            receipts.append(eye.growth.trial(eye, "merge", names[0], gap["why"] + f", into {names[1]}",
                                             lambda a=names[0], b=names[1]: merge(eye, a, b),
                                             touched=names))
    if expired():
        return receipts
    # Record measured non-merge relation cases (broader/narrower subsumptions and standing opposites).
    linked = apply_relation_links(eye, relation_cases(eye))
    if linked["broader_added"] or linked["opposite_added"]:
        receipts.append(eye.growth.record(
            "relation links", "concepts",
            f"broader +{linked['broader_added']}, opposite +{linked['opposite_added']}",
        ))
    for token, concept, why in eye.convergence.ready(eye._held_tokens(), eye._known()):
        if expired():
            return receipts
        holder = eye.concepts.holder_of(token)
        if holder is None:
            continue

        def change(t=token, c=concept, h=holder.name):
            """Intention: the token now leads to the concept it converged
            into; its holder lets it go, and a holder left holding nothing
            has nothing more to do and retires."""
            eye.aliases[t] = c
            eye.concepts.pairs[h].holds.pop(t, None)
            if not eye.concepts.pairs[h].holds:
                retire(eye, h)
        receipt = eye.growth.trial(eye, "token merge", token, f"{why}, into {concept}", change,
                                   touched=[holder.name, concept])
        if receipt["decision"].startswith("kept"):
            eye.convergence.forget(token)
        receipts.append(receipt)
    if expired():
        return receipts
    for setting, direction, confidence, inputs in eye.meta.propose(eye):
        before = eye.settings[setting]
        after = moved(setting, before, direction, confidence)

        def change(s=setting, v=after):
            """Intention: the Eye's setting takes the value meta proposed; the trial keeps it or puts it back."""
            eye.settings[s] = v
        receipt = eye.growth.trial(eye, "meta", setting, f"{direction} {before:.4g} -> {after:.4g}", change)
        eye.meta.learn(setting, inputs, direction if receipt["decision"].startswith("kept") else "keep")
        receipts.append(receipt)
    # Intention: nothing measured here is trusted outside this round.
    eye.growth.known = None
    return receipts
