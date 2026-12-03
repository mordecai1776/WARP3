# WARP3/warp2/store/layers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/layers.py
#  Used by   : warp2/store/notes.py (a note's layer is one above what it is about);
#              warp2/store/tests/test_a_layer_is_what_a_thing_stands_on.py; the steps that build the inference
#              web and the context slice that is handed out of the KG.
#  Uses      : warp2/store/store.py (Store.pairs - the narrow door for a question about a SHAPE); nothing else,
#              on purpose: a layer is a fact about the graph's shape and must not depend on what anything means.
#  Description:
#    WHICH LAYER A THING IS IN, WORKED OUT AND NEVER DECLARED.
#    Andrew, 2026-12-01: "the bottom layer that should try to stay compressed is the research papers users
#    intentions and data results. Above that should be the inference layers ... This should continue until
#    nothing more can be inferred."
#    SO NOBODY LABELS A LAYER. A thing is at the bottom when it stands on nothing that is itself in the graph -
#    a paper, an intention, a result, which came from outside and rest on nothing here. Anything else is one
#    layer above the deepest thing it stands on. That makes the layers a reading of the graph: add a note that
#    stands on two notes and it is at layer 2 the moment it is written, with nobody setting it and nothing to
#    keep consistent. "Until nothing more can be inferred" then has a meaning that can be measured - the deepest
#    layer stops growing.
#    WHAT "STANDS ON" MEANS is two of the store's own ten relations and no new vocabulary: `derives` (SUBJECT was
#    produced from OBJECT) and `depends_on` (SUBJECT needs OBJECT to work). A relation the schema does not know
#    is a relation no question can use, so layers use the ones every writer already writes.
#    A RING CANNOT HANG IT AND CANNOT GROW WITHOUT END. Where things stand on each other in a circle the walk
#    steps over the way back and reads it as ground, so a ring of three comes out as three layers and stops - it
#    costs its own length and not one layer more. A ring is a FAULT in the graph and not a shape to model (a note
#    standing on a note that stands on it proves nothing), so the promise here is only that the walk finishes and
#    stays finite; finding and saying such a ring is the logic pass's work, not this file's.
#    It is walked with a stack and not by calling itself, so a chain five thousand deep is no different from a
#    short one.
#  User intention (Andrew, 2026-12-01): the layered KG - sources at the bottom kept compressed, inference layers
#    above, each from the one below, until nothing more can be inferred. BUILD_LOG 2499.
# ============================================================================
"""Which layer a thing is in: the bottom stands on nothing, everything else is one above what it stands on."""
from __future__ import annotations

# Intention: the relations that mean "this was made out of that". Both are the store's own; a layer is about
# where a thing came from, not about what it says, so `supports` and `contradicts` are not here - a thing that
# agrees with another is not built on it.
STANDS_ON = ("derives", "depends_on")


def stands_on(store, relations: tuple = STANDS_ON) -> dict:
    """Intention: {thing: what it was made from} for the whole graph, in one question per relation.

    It goes through `pairs`, the store's narrow door for a question about a shape, because this is a question
    about a quarter of a million edges and not about any one fact.
    """
    held: dict = {}
    for relation in relations:
        for subject, obj in store.pairs(relation):
            if subject == obj:
                continue   # Intention: a thing standing on itself says nothing about depth
            held.setdefault(subject, set()).add(obj)
    return held


def layers_of(stands: dict) -> dict:
    """Intention: {thing: its layer}, worked out from what stands on what and nothing else.

    A thing that stands on nothing in the graph is at 0. Anything else is one above the deepest thing it stands
    on. A thing named only as a ground - a paper nothing was made from yet - never reaches here and is read as 0
    wherever it is asked for, which is what it is.
    Walked with a stack, so the depth of the graph is not the depth of Python's own calls.
    """
    done: dict = {}
    busy: set = set()
    for start in stands:
        if start in done:
            continue
        busy.add(start)
        stack = [(start, iter(sorted(stands.get(start, ()))))]
        while stack:
            thing, rest = stack[-1]
            went_down = False
            for ground in rest:
                if ground in busy or ground in done:
                    continue   # Intention: the way back round a ring, or ground already settled
                busy.add(ground)
                stack.append((ground, iter(sorted(stands.get(ground, ())))))
                went_down = True
                break
            if went_down:
                continue
            stack.pop()
            busy.discard(thing)
            deepest = -1
            for ground in stands.get(thing, ()):
                found = done.get(ground, 0)
                if found > deepest:
                    deepest = found
            done[thing] = deepest + 1
    return done


def layer_of(stands: dict, layers: dict, thing) -> int:
    """Intention: one thing's layer, with a thing nobody has built on - and so not in the working - read as the
    bottom, which is what a source is."""
    if thing in layers:
        return int(layers[thing])
    return 0


def by_layer(layers: dict) -> dict:
    """Intention: {layer: the things in it, in order} - what a turn walks when it works a layer at a time."""
    out: dict = {}
    for thing, layer in layers.items():
        out.setdefault(int(layer), []).append(thing)
    for layer in out:
        out[layer].sort()
    return out


def ground(stands: dict, layers: dict) -> list:
    """Intention: the bottom layer - everything that stands on nothing in the graph, in order. These are the
    papers, the intentions and the results, and they are what is kept compressed."""
    named = {ground_thing for grounds in stands.values() for ground_thing in grounds}
    out = {thing for thing, layer in layers.items() if int(layer) == 0}
    out |= {thing for thing in named if thing not in layers}
    return sorted(out)


def deepest(layers: dict) -> int:
    """Intention: how far the inference has got. "Until nothing more can be inferred" is this number standing
    still, which is a thing a turn can measure instead of a thing anyone has to judge."""
    return max((int(layer) for layer in layers.values()), default=0)


def says(stands: dict, layers: dict) -> dict:
    """Intention: what a turn can say about the shape in its own words."""
    counts = {layer: len(things) for layer, things in by_layer(layers).items()}
    return {"things": len(layers), "deepest": deepest(layers), "in_each_layer": dict(sorted(counts.items())),
            "at_the_bottom": len(ground(stands, layers)),
            "edges": sum(len(grounds) for grounds in stands.values())}
