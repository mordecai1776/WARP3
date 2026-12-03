# WARP3/warp2/work/prove_next.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/prove_next.py
#  Used by   : warp2/work/loop.py (right after a build's bytes are accepted),
#              warp2/work/sources.py (derive: the proofs still owed).
#  Uses      : warp2/store/store.py (said_now_of), warp2/work/sources.py (BASE_RANK, the order of kinds),
#              warp2/work/queue.py (offer with stands_for, wait_on, Refused),
#              warp2/work/settled.py (held_down — a proof already tried on
#              these same bytes is not raised again).
#  Description:
#    After a build is written and accepted, offers the test that will prove
#    it — at once, and ahead of the build itself — so the next pass writes the
#    proof instead of asking a model to build the same file again.
#  User intention (Andrew):
#    2026-09-24, watching the run: a model built the file, it was written, and
#    the unit was built again and again until it sank, because a build only
#    closes once a test proves it and nothing asked for that test. The work
#    should move to the step that is actually missing.
# ============================================================================
from __future__ import annotations

# Intention: how far ahead of a build the proof of that build goes. Any lift
# above the build's own rank is enough; a small one keeps the rest of the
# order as sources.py states it.
AHEAD = 0.05


def areas_by_artifact(store) -> dict:
    """Intention: {artifact: area} for every area, read once and asked many times."""
    # Intention (2026-11-22): who has which artifact read from the attribute's own columns (store.said_now_of).
    from warp2.store.store import said_now_of
    return {str(f.get("value") or ""): str(f["subject"]) for f in said_now_of(store, "artifact")}


def area_of(store, artifact: str, areas: dict | None = None) -> str:
    """The area whose artifact this is, or the artifact itself when none says so.

    Intention: the test unit is raised for the same subject the untested-
    intentions detector would use, so the two can never make two units for
    one thing. `areas` is the map from areas_by_artifact, when a caller asks
    about many artifacts — measured 2026-09-25: reading every area once per
    build cost 67 s for 63 builds.
    """
    table = areas if areas is not None else areas_by_artifact(store)
    return table.get(str(artifact), str(artifact))


def after_build(store, queue, artifact: str, build_unit: str = "", areas: dict | None = None) -> dict:
    """Offer the test that proves a just-accepted build. Says what it did.

    Intention: a refusal from the queue (the whole queue full, or already
    there) is an answer, not a failure — the report carries it and nothing is
    raised. `build_unit` is the build this proves: the proof takes that
    build's place in the queue and the build waits on it (queue.offer
    `stands_for`), so a full test queue cannot refuse it.
    """
    from warp2.work import settled
    from warp2.work.queue import Refused
    from warp2.work.sources import BASE_RANK
    subject = area_of(store, artifact, areas)
    unit = f"work:test:{subject}"
    # Intention: ONE UNIT PER THING. Already open is already asked for; one
    # that was set down on these same bytes stays down until they change.
    state = store.current(subject=unit, attr="state")
    if state and str(state[0].get("value")) == "open":
        if build_unit:
            queue.wait_on(build_unit, unit)
        return {"offered": False, "subject": subject, "why": "the proof is already asked for"}
    held = settled.held_down(store, unit)
    if held:
        return {"offered": False, "subject": subject, "why": held}
    rank = min(1.0, BASE_RANK.get("build", 0.8) + AHEAD)
    try:
        queue.offer(f"test:{subject}", "test", subject,
                    verification=f"a test exists for {subject} and passes", rank=rank,
                    stands_for=build_unit)
    except Refused as refusal:
        return {"offered": False, "subject": subject, "why": str(refusal)}
    return {"offered": True, "subject": subject, "rank": rank}


def owed(store, queue) -> list:
    """Ask for the proof of every open build whose file was already accepted.

    Intention (2026-09-25): THE BUILDS LEFT BEHIND. Before a proof could take
    its build's place, every proof asked for while the test queue was full
    was refused, and those builds are still open with their files accepted
    (`built_by`). Each is asked for once here; after_build says no to one
    already open or set down on the same bytes, so asking every pass costs a
    few reads and raises nothing twice.
    """
    asked, areas = [], None
    for item in queue.open_items():
        if item.get("kind") != "build" or item.get("waits_on"):
            continue
        target = str(item.get("target") or "")
        if target and store.current(subject=target, attr="built_by"):
            areas = areas if areas is not None else areas_by_artifact(store)
            said = after_build(store, queue, target, build_unit=item["item"], areas=areas)
            if said.get("offered"):
                asked.append(said["subject"])
    return asked

