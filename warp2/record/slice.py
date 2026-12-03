# WARP3/warp2/record/slice.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/slice.py
#  Used by   : warp2/run.py (`why`: what touched a thing and what led to its
#              last failure).
#  Uses      : nothing but the entries a journal yields.
#  Description:
#    Reads the action lane as a dependency graph rather than a list, and answers
#    one question: given this failure, which earlier actions could actually have
#    caused it. Backward slicing over the artifacts each action consumed and
#    produced.
#  User intention (Andrew, 2026-08-27):
#    From the 2026 trace research: "the node where an error manifests is often
#    not the node where it originates." A linear journal cannot be sliced
#    backward, so every entry records what it consumed and what it produced —
#    and this file is what that record is FOR. Without it, root cause is
#    guesswork over thousands of lines, which is how WARP came to carry 20,172
#    open items and no diagnosis.
# ============================================================================
from __future__ import annotations


# Intention: index who produced each artifact, in order. The LAST producer
# before a given point is the one that matters — an artifact written twice has
# two histories, and attributing a failure to the wrong one is worse than
# attributing it to nothing.
def producers(entries: list[dict]) -> dict:
    index: dict[str, list[int]] = {}
    for position, entry in enumerate(entries):
        for artifact in entry.get("produced") or ():
            index.setdefault(str(artifact), []).append(position)
    return index


# Intention: the causal ancestry of one entry. Walk back from what it consumed
# to whoever last produced that artifact before it, and keep walking. Returns
# entries in the order they happened, so the answer reads as a story rather than
# a set.
def backward(entries: list[dict], position: int, depth: int = 0) -> list[dict]:
    made = producers(entries)
    seen: set[int] = set()
    frontier = [position]
    reach = 0
    while frontier:
        if depth and reach >= depth:
            break
        reach += 1
        nxt: list[int] = []
        for at in frontier:
            if at in seen or at < 0 or at >= len(entries):
                continue
            seen.add(at)
            for artifact in entries[at].get("consumed") or ():
                candidates = [p for p in made.get(str(artifact), []) if p < at]
                if candidates:
                    nxt.append(candidates[-1])
        frontier = nxt
    return [entries[at] for at in sorted(seen)]


# Intention: the minimal thing a person or a model should read about a failure.
# Everything else in the lane is true and irrelevant; this is the part that could
# have caused it, plus the failure itself.
def why(entries: list[dict], predicate=None) -> list[dict]:
    failed = _last_failure(entries, predicate)
    if failed is None:
        return []
    return backward(entries, failed)


def _last_failure(entries: list[dict], predicate=None) -> int | None:
    """Intention: the position of the last failed entry (or the last one the test picks), or None."""
    test = predicate or (lambda e: e.get("outcome") in ("error", "cancelled", "refused"))
    for position in range(len(entries) - 1, -1, -1):
        if test(entries[position]):
            return position
    return None


# Intention: what an artifact's life looked like — every action that produced or
# consumed it, in order. The other direction of the same index, for the question
# "what has been touching this file".
def history(entries: list[dict], artifact: str) -> list[dict]:
    out = []
    for entry in entries:
        if artifact in (entry.get("produced") or ()) or artifact in (entry.get("consumed") or ()):
            out.append(entry)
    return out
