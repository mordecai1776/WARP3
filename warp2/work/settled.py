# WARP2/warp2/work/settled.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/settled.py
#  Used by   : warp2/work/queue.py, which records the shape of a target's
#              evidence at the moment it sets an item down; and
#              warp2/work/sources.py, which asks here before offering the same
#              item again.
#  Uses      : the store handed in (warp2/store/store.py), and
#              warp2/store/projects.py (artifact_for) for what a project's
#              evidence is; stdlib hashlib.
#  Description:
#    What has already been set down, and when it may be raised again. Sunk is
#    a measurement — "this was looked at and cannot be closed" — and raising
#    the same item again before anything about its target changed spends a
#    model to take that same measurement a second time.
#  User intention (Andrew):
#    "The loop must never sit idle" is not "the loop must always be busy".
#    MEASURED ON THE 2026-08-29..09-04 RUN, from the loop's own journal:
#    `work:test:project:adaptive_layers_by_attention` was set down and raised
#    again twenty times. 45 model calls. About 7.5 hours of the run's 17.5.
#    Every settlement said the same sentence — "nothing verifies it yet" — and
#    nothing about that project had changed between any two of them. Sourcing
#    skipped what was OPEN and had no memory at all of what it had sunk.
# ============================================================================
from __future__ import annotations

import hashlib

from warp2.store.projects import artifact_for

# Where the reading is kept. On the ITEM, beside its state and its attempts,
# because it is a fact about that unit of work and not about the target.
SHAPE = "sunk_shape"

# Intention: SETTLED IS SETTLED, DONE OR SUNK. The hold was written for sunk
# work and left `done` wide open, so a unit that CLOSED came straight back on
# the next pass and was closed again. MEASURED on the 2026-09-05 live run:
# every single reconcile close appears exactly twice in the journal — 44
# closings for 22 units — and each repeat is a pass spent re-settling work that
# was already finished instead of doing new work. The reason is the same on
# both sides: the gap that raised the item is answered, and asking again before
# anything changed can only produce the same answer.
# Intention (Andrew, 2026-10-29; BUILD_LOG 911): "learned" — set down after a failed attempt, as learned from, and
# raised again when a model's level on the rules it failed rises (warp2/work/reopen.py).
SETTLED = ("done", "sunk", "learned")


def shape(store, target: str) -> str:
    """A digest of everything the record currently knows about a target.

    Intention: the question is "has anything changed", so the answer must be a
    reading of CONTENT, not of time. Fact KEYS are used rather than rows: a key
    encodes subject, relation, object, attribute and value, so re-stating a
    fact that already held leaves the digest alone while a new, changed or
    invalidated fact moves it. The store re-asserts unchanged facts on every
    index pass, so a digest over timestamps would say "changed" every time and
    hold nothing down.
    """
    keys = {str(fact["key"]) for fact in store.current(subject=str(target))}
    keys |= {str(fact["key"]) for fact in store.current(obj=str(target))}
    keys |= _project_keys(store, target)
    text = "\n".join(sorted(keys))
    return hashlib.blake2b(text.encode("utf-8"), digest_size=16).hexdigest()


# Intention: A PROJECT'S EVIDENCE IS ITS MODULES, and they do not carry the
# project's name. `index_tree` writes `defines` against the FILE PATH, so a
# digest of facts naming `project:x` alone would not move when a module was
# added to it — and the one thing that should always lift a set-down test item
# is somebody building the thing it wanted to test. Read through `artifact_for`
# because that is the one owner of "which file would a test be written
# against", and this must not become a second opinion about it.
def _project_keys(store, target: str) -> set:
    if not str(target).startswith("project:"):
        return set()
    chosen = artifact_for(store, str(target))
    if not chosen:
        return {"artifact:none"}
    keys = {f"artifact:{chosen}"}
    keys |= {str(fact["key"]) for fact in store.current(subject=chosen)}
    return keys


def remember(store, item: str, target: str) -> str:
    """Record what was true about the target when this item was set down.

    Intention: written at the moment of setting down and nowhere else, so the
    reading and the sinking cannot drift apart. It is an ordinary fact on an
    ordinary subject, which means "why is this not being raised" is answerable
    from the record afterwards without anything extra being kept.
    """
    if not target:
        return ""
    digest = shape(store, target)
    store.assert_fact(str(item), "has", attr=SHAPE, value=digest)
    return digest


def forget(store, item: str, reason: str) -> int:
    """End the recorded shape, so the item may be raised again.

    Intention: THE PAIR TO `remember`, and in the same file for the same
    reason — one module owns this attribute, so the writing and the ending
    cannot drift apart. It is an invalidation with a stated reason rather than
    a deletion, so "why was this allowed to come back" stays answerable.
    """
    ended = 0
    for fact in store.current(subject=str(item), attr=SHAPE):
        store.invalidate(str(fact["key"]), reason=str(reason))
        ended += 1
    return ended


def held_down(store, item: str) -> str:
    """Why this item may not be raised again yet, or "" if it may.

    Intention: THE ANSWER IS A SENTENCE, NOT A BOOLEAN. A source that skips a
    row in silence leaves a person looking at a loop that has stopped
    mentioning their project with no way to find out why — the same reading
    `nothing_to_test` already makes. An item with no recorded shape is not held
    down: never assume a hold that was never measured.
    """
    subject = str(item) if str(item).startswith("work:") else f"work:{item}"
    state = _text(store, subject, "state")
    if state not in SETTLED:
        return ""
    was = _text(store, subject, SHAPE)
    if not was:
        return ""
    target = _target(store, subject)
    if not target:
        return ""
    if shape(store, target) != was:
        return ""
    settled_as = "set down" if state == "sunk" else "closed"
    return (f"{subject} was {settled_as} and nothing about {target} has changed "
            f"since — raising it again would spend a pass to learn the same "
            f"thing twice")


# Intention: what a fact SAYS, read the same way every other reader here reads
# it, so a state or a shape can never be answered from two different places.
def _text(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


# Intention: the item points at what it is about with `derives`, written when
# it was offered — the same reading `truth.py` makes, for the same reason: a
# renamed id must not be able to hold down the wrong thing.
def _target(store, subject: str) -> str:
    facts = store.current(subject=subject, relation="derives")
    return str(facts[0]["object"]) if facts else ""
