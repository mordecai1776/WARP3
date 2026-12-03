# WARP3/warp2/store/action/seeds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/seeds.py
#  Used by   : warp2/store/action/memory.py.
#  Uses      : warp2/store/action/graph.py.
#  Description:
#    The micro-graphs WARP starts with, one per action it already performs, and
#    the links between them. Everything after this is learned.
#  User intention (Andrew, 2026-09-10):
#    "There should be a lot of small ones for actions not just one big one."
#  Two things changed from the seeds written on 2026-09-10:
#    1. TAGS ARE PLAIN WORDS. They were `tag:test`, `tag:ast` — strings shaped
#       like the tag network's addresses but never declared in it, which every
#       `is_term` check in the system read as a term. A word here becomes an
#       address in exactly one place (tags.py), through the overgraph's own
#       `carry`, so it is declared, searchable and shared with the facts.
#    2. THE REPAIR PROCEDURE'S BREAK IS FIXED. It declared a step called
#       `locate_failing_frame` and then joined its transitions through
#       `isolate_culprit`, so the declared step sat unreachable while an
#       undescribed one was created by the edge that named it. A worker read
#       an untagged, undescribed step where a described one was meant to be.
# ============================================================================
from __future__ import annotations

from warp2.store.action.graph import ProceduralGraph

# Intention: how the actions relate, stated once as data rather than as five
# calls. A relation here is one of the store's own — nothing invented.
LINKS = (
    ("action:test", "triggers", "action:repair",
     "A failing test is what sets a repair going"),
    ("action:repair", "depends_on", "action:test",
     "A repair is only proven by the test that was failing"),
    ("action:research", "triggers", "action:test",
     "Something newly found out is something to write a test against"),
    ("action:practice", "depends_on", "action:test",
     "Practice is measured by tests that already pass"),
    ("action:refactor", "depends_on", "action:test",
     "A refactor is safe only as far as the tests covering it"),
)


def _test() -> ProceduralGraph:
    """Writing a test, proving it, and committing it."""
    graph = ProceduralGraph(
        name="action:test",
        summary="Write a unit test, prove it in the sandbox, and commit what passed",
        entry_node="inspect_invariants",
        tags=["test", "invariants", "verification"],
    )
    graph.add_node("inspect_invariants", description="Read the source and establish what must hold",
                   tags=["invariants", "ast"])
    graph.add_node("draft_assertions", description="Write assertions against what must hold",
                   tags=["test", "assertions"])
    graph.add_node("execute_sandbox_proof", description="Run the test under the gate's proof runner",
                   tags=["sandbox", "proof"])
    graph.add_node("commit_verified_test", description="Record the passing receipt and the verified bytes",
                   terminal=True, tags=["store", "proof"])
    graph.add_node("diagnose_proof_failure", description="Read the refusal or the failing trace",
                   tags=["repair", "diagnostics"])

    graph.add_edge("inspect_invariants", "leads_to", "draft_assertions",
                   condition="the source is available and not empty",
                   guidance="Cover the public functions and the edge conditions; do not test private mocks.",
                   pitfalls=["Inventing a dependency that is not there",
                             "Testing a symbol that does not exist"])
    graph.add_edge("draft_assertions", "leads_to", "execute_sandbox_proof",
                   condition="the test parses",
                   guidance="Save the draft to the sandbox mirror before running it.",
                   pitfalls=["Undefined names inside closures", "Writing to the live tree"])
    graph.add_edge("draft_assertions", "on_failure", "diagnose_proof_failure",
                   condition="the draft does not parse or fails a static check",
                   guidance="Read the parse error and rewrite the assertions.",
                   pitfalls=["Producing invalid syntax again"])
    graph.add_edge("execute_sandbox_proof", "on_success", "commit_verified_test",
                   condition="the run returned no failures and no errors",
                   guidance="Write the test through the verified writes gateway.",
                   pitfalls=["Calling it done without a hash-bound proof"])
    graph.add_edge("execute_sandbox_proof", "on_failure", "diagnose_proof_failure",
                   condition="the run failed, timed out, or the gate refused it",
                   guidance="Take the exact failing line and trace it back.",
                   pitfalls=["Retrying the same prompt without reading the trace"])
    return graph


def _repair() -> ProceduralGraph:
    """Finding what broke, patching it narrowly, and proving the patch."""
    graph = ProceduralGraph(
        name="action:repair",
        summary="Trace the cause, patch narrowly, prove it, or go back to the last known good",
        entry_node="slice_root_cause",
        tags=["repair", "patch", "healing"],
    )
    graph.add_node("slice_root_cause", description="Trace the causal slice back from the error receipt",
                   tags=["causal", "diagnostics"])
    graph.add_node("isolate_culprit", description="Name the one artifact responsible",
                   tags=["traceback", "frame"])
    graph.add_node("propose_minimal_patch", description="Write the smallest correction that could work",
                   tags=["patch", "ast"])
    graph.add_node("verify_patch_in_sandbox", description="Run the suite against the patched mirror",
                   tags=["sandbox", "test"])
    graph.add_node("restore_last_known_good", description="Put the unproven draft back to the last known good",
                   terminal=True, tags=["lastknowngood", "rollback"])
    graph.add_node("apply_verified_repair", description="Write the proven patch to the tree",
                   terminal=True, tags=["writes", "lastknowngood"])

    graph.add_edge("slice_root_cause", "leads_to", "isolate_culprit",
                   condition="the backward slice reaches something that produced it",
                   guidance="Walk back from what was consumed to the latest thing that produced it.",
                   pitfalls=["Blaming a downstream symptom"])
    graph.add_edge("isolate_culprit", "leads_to", "propose_minimal_patch",
                   condition="the responsible artifact is in the tree",
                   guidance="Keep the patch small and local; do not rewrite unrelated modules.",
                   pitfalls=["Refactoring broadly during an urgent repair"])
    graph.add_edge("propose_minimal_patch", "leads_to", "verify_patch_in_sandbox",
                   condition="the patch parses",
                   guidance="Check that the regression and the existing suites both pass.",
                   pitfalls=["Breaking passing tests while fixing one"])
    graph.add_edge("verify_patch_in_sandbox", "on_success", "apply_verified_repair",
                   condition="everything passes in the sandbox",
                   guidance="Commit through the writes gateway and register the new last known good.",
                   pitfalls=["Applying an unverified edit directly"])
    graph.add_edge("verify_patch_in_sandbox", "on_failure", "restore_last_known_good",
                   condition="the patch fails or causes a regression",
                   guidance="Restore immediately; a broken live tree costs more than a lost patch.",
                   pitfalls=["Leaving the tree broken and unproven"])
    return graph


def _research() -> ProceduralGraph:
    """Turning something unknown into stated facts."""
    graph = ProceduralGraph(
        name="action:research",
        summary="Turn an open need into a question, sources, and facts that are stated",
        entry_node="formulate_inquiry",
        tags=["research", "needs", "evidence"],
    )
    graph.add_node("formulate_inquiry", description="Reduce the open need to one specific question",
                   tags=["needs", "inquiry"])
    graph.add_node("fetch_sources", description="Retrieve the source material",
                   tags=["sources", "fetch"])
    graph.add_node("extract_facts", description="Take out the statements that answer the question",
                   tags=["facts", "evidence"])
    graph.add_node("assert_to_kg", description="State the facts into the store",
                   terminal=True, tags=["store", "facts"])

    graph.add_edge("formulate_inquiry", "leads_to", "fetch_sources",
                   condition="the question carries words that discriminate",
                   guidance="Aim at a specific authoritative source, not at a search term.",
                   pitfalls=["Researching the research need's own id", "Generic keywords"])
    graph.add_edge("fetch_sources", "leads_to", "extract_facts",
                   condition="the response has real content in it",
                   guidance="Drop boilerplate, error pages and promotional text.",
                   pitfalls=["Answering anyway when the source came back empty"])
    graph.add_edge("extract_facts", "leads_to", "assert_to_kg",
                   condition="the facts fit the store's relations",
                   guidance="Use supports, derives or has; nothing outside the vocabulary.",
                   pitfalls=["Stating a model's belief as a fact"])
    return graph


def _practice() -> ProceduralGraph:
    """Practising a declared skill and recording what was learned."""
    graph = ProceduralGraph(
        name="action:practice",
        summary="Practise a declared skill against real code and record the mastery",
        entry_node="read_skill_contract",
        tags=["practice", "skills", "mastery"],
    )
    graph.add_node("read_skill_contract", description="Read the obligations and the check",
                   tags=["skills", "contract"])
    graph.add_node("compose_scenario", description="Make a concrete exercise",
                   tags=["practice", "scenario"])
    graph.add_node("execute_practice", description="Run the exercise through the doer",
                   tags=["sandbox", "doer"])
    graph.add_node("record_learned_mastery", description="Move the learned score and the streak",
                   terminal=True, tags=["mastery", "score"])

    graph.add_edge("read_skill_contract", "leads_to", "compose_scenario",
                   condition="the skill is declared with something that decides it",
                   guidance="Anchor the exercise to code that is actually in the project.",
                   pitfalls=["Practising a toy problem detached from the workspace"])
    graph.add_edge("compose_scenario", "leads_to", "execute_practice",
                   condition="the exercise fits inside the obligation's bounds",
                   guidance="Measure the run against the learned deadline.",
                   pitfalls=["Running past the token or time budget"])
    graph.add_edge("execute_practice", "leads_to", "record_learned_mastery",
                   condition="the run produced something that can be judged",
                   guidance="Move the learned score by what the judgement said.",
                   pitfalls=["Counting an unproven attempt as mastery"])
    return graph


def _refactor() -> ProceduralGraph:
    """Changing structure without changing what holds."""
    graph = ProceduralGraph(
        name="action:refactor",
        summary="Change structure with the callers mapped and the invariants proven",
        entry_node="inspect_callers",
        tags=["refactor", "ast", "invariants"],
    )
    graph.add_node("inspect_callers", description="Map the call sites and who else consumes this",
                   tags=["ast", "callers"])
    graph.add_node("draft_structural_change", description="Write the change",
                   tags=["ast", "refactor"])
    graph.add_node("verify_invariants", description="Run the suite against the changed tree",
                   tags=["invariants", "test"])
    graph.add_node("commit_refactor", description="Commit through the writes gateway",
                   terminal=True, tags=["store", "writes"])

    graph.add_edge("inspect_callers", "leads_to", "draft_structural_change",
                   condition="every call site is accounted for",
                   guidance="Keep the interface compatible, or change the callers in the same step.",
                   pitfalls=["Breaking callers in a sibling package"])
    graph.add_edge("draft_structural_change", "leads_to", "verify_invariants",
                   condition="the syntax and the imports hold",
                   guidance="Run the unit and the integration suites both.",
                   pitfalls=["Renaming a public symbol without updating the declared door"])
    graph.add_edge("verify_invariants", "leads_to", "commit_refactor",
                   condition="nothing regressed",
                   guidance="Apply the write and move the content digest in the store.",
                   pitfalls=["Committing with a failing or skipped test"])
    return graph


def default_graphs() -> list[ProceduralGraph]:
    """The actions WARP starts knowing how to do."""
    return [_test(), _repair(), _research(), _practice(), _refactor()]
