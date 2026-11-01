# WARP2/warp2/work/research_lift.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/research_lift.py
#  Used by   : warp2/work/sources.py (derive — once a derivation, before the
#              detectors are asked, and on every research item it raises).
#  Uses      : warp2/research/weak_spots.py (boost — a weak spot's lift),
#              warp2/research/need.py (Needs.standing — how many questions are
#              open against how many were ever asked), warp2/work/sources.py
#              (BASE_RANK), warp2/make/book.py (JobBook.all — the make cycle's
#              jobs, to count who waits on each question).
#  Description:
#    How much research's rank is lifted by its own backlog: one plus the share
#    of every question ever asked that is still open. With nothing waiting it
#    is the rank sources.py states; with almost everything waiting it is
#    nearly twice that. The open research items are re-ranked to it, so the
#    backlog is worked down, and research eases off by itself as it clears.
#    And each research item is lifted again by how many make-cycle jobs are
#    waiting on its question (`waiting_on`): one job waiting doubles it, two
#    triple it, and so on up to the top rank — so a question that blocks work
#    is looked up before more work is started, and the lift falls away by
#    itself as the answers come in.
#  User intention (Andrew):
#    2026-10-08: chose "More research turns" — research gets a bigger share of
#    turns the more jobs are waiting on it, and less as the backlog clears
#    (all 28 make jobs were waiting on ~10 research answers each, none had
#    ever finished).
#    2026-09-24: "ya lets do it" — research asked 108 questions in two days
#    and answered 6, because its rank kept it behind building and testing.
# ============================================================================
from __future__ import annotations


def lift(needs) -> float:
    """Intention: 1 + open ÷ asked — measured, and never more than double."""
    if needs is None:
        return 1.0
    said = needs.standing()
    asked = int(said.get("asked") or 0)
    return 1.0 + (int(said.get("open") or 0) / asked if asked else 0.0)


def waiting_on(state_dir) -> dict:
    """{need: how many unfinished make-cycle jobs have a node that needs it}.

    Intention: the questions work is actually blocked on. A job counts once
    per question however many of its nodes need it. No jobs, no lift.
    """
    from warp2.make.book import JobBook as Book
    counts: dict = {}
    try:
        jobs = Book(state_dir).all()
    except Exception:
        return counts
    for job in jobs:
        nodes = getattr(job, "nodes", {}) or {}
        wanted = set()
        for node in (nodes.values() if isinstance(nodes, dict) else []):
            if str(node.get("status") or "") != "done":
                wanted.update(str(n) for n in node.get("needs") or [])
        for need in wanted:
            counts[need] = counts.get(need, 0) + 1
    return counts


def rerank(store, queue, weight: float, waiting: dict | None = None) -> int:
    """Set every open research item's rank to research's lifted rank; how many changed.

    Intention: an item's rank is set when it is raised, so a backlog that
    grew after it was raised would otherwise never reach it. `waiting` lifts
    a question by the jobs blocked on it (`waiting_on`).
    """
    from warp2.research.weak_spots import boost
    from warp2.work.sources import BASE_RANK
    waiting = waiting or {}
    changed = 0
    for item in queue.open_items():
        if item.get("kind") != "research":
            continue
        # Intention: a weak spot's question keeps its lift (weak_spots.boost),
        # and a question work waits on is lifted once more per job waiting.
        need = str(item.get("target") or "")
        rank = min(1.0, BASE_RANK["research"] * float(weight) * boost(store, need)
                   * (1.0 + float(waiting.get(need, 0))))
        if abs(float(item.get("rank") or 0.0) - rank) < 1e-6:
            continue
        store.assert_fact(item["item"], "has", attr="rank", value=f"{rank:.6f}")
        changed += 1
    return changed
