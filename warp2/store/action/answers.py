# WARP3/warp2/store/action/answers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/answers.py
#  Used by   : warp2/train/outputs_web.py (every graded answer is also an
#              action taken, and its outcome goes into the action web).
#  Uses      : warp2/store/action/graph.py (ProceduralGraph), the procedural
#              memory the loop holds (warp2/store/procedural.py — register,
#              get, record_outcome).
#  Description:
#    A model giving an answer is an action. Each kind of answer — a judge's
#    judgement at a level, a check job, the work a maker put up for
#    judging — has its own small action graph: give the answer, then it is
#    accepted or it is not. Every graded answer is one outcome on that graph,
#    with the faults as the words the failures are made of, so the action
#    web learns which ways each action fails and how often it succeeds.
#    Kinds the loop already records (build, test, repair and the rest with
#    a graph of their own) are left to the loop, so nothing is counted twice.
#  User intention (Andrew, 2026-09-25): "most of these are actions they should
#    fill out the action web should they not?" And 2026-09-10: "There should
#    be a lot of small ones for actions not just one big one and we will pull
#    the small ones together with the kg."
# ============================================================================
from __future__ import annotations

from warp2.store.action.graph import ProceduralGraph

# Intention: the namespace these graphs live in, apart from the seeded ones.
ANSWER = "action:answer:"

# Intention: the three steps every answer has.
GIVE, ACCEPTED, REFUSED = "give_the_answer", "accepted", "not_accepted"


def graph_name(kind: str) -> str:
    """Intention: one small graph per kind of answer."""
    return f"{ANSWER}{kind or 'answer'}"


def small_graph(kind: str) -> ProceduralGraph:
    """Intention: give the answer; it is accepted or it is not — the smallest action there is, grown by refinement from what it records."""
    graph = ProceduralGraph(name=graph_name(kind), summary=f"A model answers: {kind or 'an answer'}",
                            entry_node=GIVE, tags=["answer"] + [w for w in str(kind).split(":") if w])
    graph.add_node(GIVE, description="The model gives its answer", tags=["answer"])
    graph.add_node(ACCEPTED, description="What judged it accepted it", terminal=True, tags=["accepted"])
    graph.add_node(REFUSED, description="What judged it did not accept it", terminal=True, tags=["refused"])
    graph.add_edge(GIVE, "on_success", ACCEPTED, condition="the gate, the judges or the check accepted it",
                   guidance="", pitfalls=[])
    graph.add_edge(GIVE, "on_failure", REFUSED, condition="it was refused, scored below half, or could not be read",
                   guidance="", pitfalls=[])
    return graph


def fed_by_the_loop(memory, kind: str) -> bool:
    """Intention: a kind the loop already records outcomes for, under its own seeded graph (seeded first, so the answer is true)."""
    name = str(kind or "")
    return bool(name) and ":" not in name and f"action:{name}" in {g.name for g in memory.all_graphs()}


def record(memory, oid: str, kind: str, passed: bool, faults=()) -> dict:
    """One graded answer as one outcome on its kind's small action graph.

    Intention: the answer's id is the work item, so its position is its own
    and is dropped when it reaches accepted or not; the faults are the text
    the failure is recorded with, which is what the action web's contrast
    reads to learn how this action fails.
    """
    if memory is None or fed_by_the_loop(memory, kind):
        return {"moved": False}
    name = graph_name(kind)
    if memory.get(name) is None:
        memory.register(small_graph(kind))
    return memory.record_outcome({"kind": name, "item": f"answer:{oid}"}, {},
                                 passed=bool(passed), error=" | ".join(str(f) for f in faults or ()))
