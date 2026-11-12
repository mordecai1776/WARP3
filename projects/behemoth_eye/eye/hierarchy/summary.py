# WARP2/projects/behemoth_eye/eye/hierarchy/summary.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/hierarchy/summary.py
#  Used by   : eye/warp_eye.py (WarpEye.save writes it beside the Eye, as
#              state/models/eye/hierarchy.json), state/diagnostics/probes/
#              eye_hierarchy_probe.py, warp2/app/pages/eye_tree.py (reads the
#              file), eye/tests/test_hierarchy.py.
#  Uses      : eye/relations/book.py (the relations), eye/relations/
#              space.py (the real concepts' scale), eye/relations/link.py
#              (through the Eye), eye/hierarchy/
#              hierarchy.py (the tree); (stdlib) time.
#  Description:
#    WHAT A PERSON NEEDS TO SEE OF THE HIERARCHY, small enough to read in a
#    window without opening the Eye (eye.pt and its pairs are gigabytes).
#    For each side (concepts, actions): the tree, group by group (members,
#    how it was cut, what it gained, whether its sides are opposites, its
#    pair, the tokens placed at it); every relation that stands, as
#    [a, b, value, shared]; the proven mix of each name the relations can
#    explain; and how steady the relations are (sets of looks, mean gap).
#    On the concept side too: the scale the real concepts set (closest and
#    usual distance) with the models too close to them (relations/space.py),
#    and each model's link to the activation layer (relations/link.py); the
#    same link on the action side; and each task — its concept, how its
#    concept and action things have done, and what it uses (tasks.py).
#    Mixes are worked out again only when the relations have taken in new
#    looks since the last time — the rest is carried over.
#    A FEW AT A TIME (2026-11-08, BUILD_LOG 1451): working out every name's
#    mix at once took hours inside the Eye's save (1,840 names; the main
#    runner held in teach_eye_what_was_made and train_pairs for 2-5 hours).
#    Each write now works out mixes, oldest first, for no longer than the
#    time since the last write's mixes ended, so mixes never take more than
#    half the time; the rest wait their turn and the last ones found are shown.
#  User intention (Andrew, 2026-09-25): "Add an Eye tree tab" — "The shown
#    data needs to be pruned out to what is needed to understand with more
#    of a visuals centered concept".
# ============================================================================
"""The hierarchy and relations of both sides, as small plain data for the window."""
from __future__ import annotations

import time


def standing(book) -> list:
    """Intention: every relation that stands, once per two names: [a, b, value, shared]."""
    return list(each_standing(book))


def each_standing(book):
    """Intention: one relation at a time; never make the whole upper triangle's Python rows for a save."""
    if not book.train.names:
        return
    table = book.table()
    names = book.train.names
    for i in range(len(names)):
        for offset in table["stands"][i, i + 1:].nonzero().flatten().tolist():
            j = i + 1 + offset
            yield [names[i], names[j], round(float(table["value"][i, j]), 4), round(float(table["shared"][i, j]), 1)]


def mixes(book, before: dict = None, clock=time.time) -> dict:
    """Each name's proven mix, {name: {part: weight}} with how much of the held-back looks it explains, and which names wait their turn.

    Returns {"mixes", "mixes_sets", "mixes_left", "mixes_ended"}. Intention
    (Andrew, 2026-11-08: "It says its still not running fix it"; BUILD_LOG
    1445): carried over while the relations are unchanged. When they have
    moved, every name is due again: names still waiting keep their place at
    the front, the ones just worked out go to the back, so every name comes
    round. One write works on them only as long as the time since the last
    write's mixes ended (at least one name) — a calculable share, never a
    set number — so the Eye's save hands control back instead of holding the
    runner for hours. `clock` is how time is read, so a test can say it.
    """
    before = before or {}
    names = list(book.train.names)
    here = set(names)
    out = {n: v for n, v in (before.get("mixes") or {}).items() if n in here}
    left = [n for n in before.get("mixes_left", []) if n in here]
    if before.get("mixes_sets", before.get("sets")) != book.sets:
        waiting = set(left)
        left = left + [n for n in names if n not in waiting]
    ended = before.get("mixes_ended")
    if not left:
        return {"mixes": out, "mixes_sets": book.sets, "mixes_left": [], "mixes_ended": ended}
    started = clock()
    allowance = started - float(ended) if ended else 0.0
    while left:
        name = left.pop(0)
        found = book.mix(name)
        if found:
            out[name] = {"parts": {p: round(w, 4) for p, w in found["parts"].items()},
                         "held": round(found["held"], 4)}
        else:
            out.pop(name, None)
        if clock() - started >= allowance:
            break
    return {"mixes": out, "mixes_sets": book.sets, "mixes_left": left, "mixes_ended": clock()}


def side(book, hierarchy, before: dict = None, streamed: bool = False) -> dict:
    """Intention: one side's tree, relations, mixes and steadiness."""
    return {"tree": hierarchy.tree.as_dict() if hierarchy.tree is not None else None,
            "relations": each_standing(book) if streamed else standing(book),
            **mixes(book, before),
            "sets": book.sets, "gap": book.gaps.get("mean", 0.0),
            "builds": hierarchy.rebuild.builds, "moved": hierarchy.rebuild.moved,
            "pairs_made": sum(1 for n in hierarchy.tree.walk() if n.pair) if hierarchy.tree is not None else 0}


def space(eye, before: dict = None) -> dict:
    """Intention: show the scale without waking deferred models just to write a display snapshot."""
    deferred = sum(p.kind == "concept" and p.peek_pair() is None
                   for p in eye.concepts.pairs.values())
    if deferred:
        prior = before or {}
        return {"closest_real": prior.get("closest_real"), "usual_real": prior.get("usual_real"),
                "too_close": prior.get("too_close", []), "measured_at": prior.get("measured_at"),
                "current": False, "deferred_pairs": deferred}
    from ..relations.space import ConceptSpace, trusted
    known = ConceptSpace(eye.concept_relations, {n: p.kind for n, p in eye.concepts.pairs.items()}, trusted(eye))
    return {"closest_real": known.closest_real(), "usual_real": known.usual_real(),
            "too_close": [[a, b, round(d, 4)] for a, b, d in known.too_close()],
            "current": True, "deferred_pairs": 0, "measured_at": time.time()}


def summary(eye, before: dict = None, streamed: bool = False) -> dict:
    """Intention: both sides, as the window reads them, the scale, each model's link to the layer, and when it was written."""
    before = before or {}
    concepts = side(eye.concept_relations, eye.concept_hierarchy, before.get("concepts"), streamed)
    concepts["space"] = space(eye, (before.get("concepts") or {}).get("space"))
    concepts["link"] = links(eye.concept_link)
    actions = side(eye.action_relations, eye.action_hierarchy, before.get("actions"), streamed)
    link = getattr(eye, "action_link", None)
    actions["link"] = links(link) if link is not None else {}
    return {"written": time.time(), "concepts": concepts, "actions": actions, "tasks": tasks_of(eye)}


def links(link) -> dict:
    """Intention: every name's link to its side's activation layer, rounded for the window."""
    return {n: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in got.items()} for n, got in link.all().items()}


def tasks_of(eye) -> dict:
    """Intention: each task — its concept, how its two sides have done, whether its action thing answers, and what it uses."""
    tasks = getattr(eye, "tasks", None)
    if tasks is None:
        return {}
    return {part: {"concept": f"task: {part}", "record": dict(tasks.record.get(part, {})),
                   "proven": tasks.proven(part), "used": dict(tasks.used.get(part, {}))}
            for part in tasks.actions}
