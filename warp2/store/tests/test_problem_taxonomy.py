# WARP3/warp2/store/tests/test_problem_taxonomy.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_problem_taxonomy.py
#  Used by   : pytest
#  Uses      : warp2/store/problem_taxonomy.py
#  Description:
#    Tests for the Common Problem Taxonomy: 4-tier hierarchy, logic errors,
#    and fallback classification.
#  User intention:
#    The same as the file it tests: see the header of
#    warp2/store/problem_taxonomy.py.
# ============================================================================
"""Tests for the Common Problem Taxonomy: 4-tier hierarchy, logic errors, and fallback classification."""
from __future__ import annotations

import pytest
from warp2.store.problem_taxonomy import (
    ProblemTaxonomy,
    TaxonomyEntry,
    TAXONOMY_NODES,
)


def test_taxonomy_root_and_pillars():
    tax = ProblemTaxonomy()
    root = tax.root()
    assert root is not None
    assert root.id == "problem:general"
    assert root.tier == "root"
    assert root.parent_id is None

    pillars = tax.pillars()
    pillar_ids = {p.id for p in pillars}
    assert "problem:syntax" in pillar_ids
    assert "problem:logic" in pillar_ids
    assert "problem:runtime" in pillar_ids
    assert "problem:contract" in pillar_ids
    assert "problem:env" in pillar_ids

    for p in pillars:
        assert p.parent_id == "problem:general"


def test_taxonomy_ancestor_lineage():
    tax = ProblemTaxonomy()
    # Test deepest node
    ancestors = tax.ancestors("problem:syntax:delimiters:unclosed_string:eol_variant")
    ids = [a.id for a in ancestors]
    assert ids == [
        "problem:general",
        "problem:syntax",
        "problem:syntax:delimiters",
        "problem:syntax:delimiters:unclosed_string",
        "problem:syntax:delimiters:unclosed_string:eol_variant",
    ]


def test_classify_logic_errors():
    tax = ProblemTaxonomy()

    # 1. Deductive Fallacy
    e1 = tax.classify_text("Refused: denying the antecedent detected in step 2")
    assert e1.id == "problem:logic:fallacy:denying_antecedent"
    assert e1.remediation_batch == "batch:deductive_logic"

    # 2. Contradiction
    e2 = tax.classify_text("unsatisfiable clause set in boolean constraint solver")
    assert e2.id == "problem:logic:contradiction:unsat_clause"

    # 3. Inverted Condition
    e3 = tax.classify_text("inverted condition in validation check")
    assert e3.id == "problem:logic:inversion:inverted_condition"

    # 4. Infinite Loop
    e4 = tax.classify_text("Infinite loop detected: while True never terminates")
    assert e4.id == "problem:logic:loop:infinite_loop"

    # 5. Dead Code
    e5 = tax.classify_text("unreachable code statement after return")
    assert e5.id == "problem:logic:condition:dead_code"

    # 6. Off-by-one
    e6 = tax.classify_text("off-by-one error in array boundary check")
    assert e6.id == "problem:logic:bounds:off_by_one"

    # 7. General reasoning flaw
    e7 = tax.classify_text("ambiguous_reasoning in model deduction step")
    assert e7.id == "problem:logic:generic:reasoning_flaw"


def test_classify_syntax_runtime_contract_env():
    tax = ProblemTaxonomy()

    # Syntax
    s1 = tax.classify_text("SyntaxError: EOL while scanning string literal")
    assert s1.id == "problem:syntax:delimiters:unclosed_string:eol_variant"

    s2 = tax.classify_text("SyntaxError: expected ':' at line 4")
    assert s2.id == "problem:syntax:grammar:missing_colon"

    # Runtime
    r1 = tax.classify_text("IndexError: list index out of range")
    assert r1.id == "problem:runtime:bounds:index_error"

    r2 = tax.classify_text("ZeroDivisionError: division by zero")
    assert r2.id == "problem:runtime:arithmetic:zero_division"

    r3 = tax.classify_text("AttributeError: 'NoneType' object has no attribute 'val'")
    assert r3.id == "problem:runtime:types:nonetype_attribute"

    # Contract
    c1 = tax.classify_text("placeholder marker present: your code here")
    assert c1.id == "problem:contract:placeholder:stub_marker"

    c2 = tax.classify_text("contract_violation_no_json: expected valid JSON object")
    assert c2.id == "problem:contract:schema:invalid_json"

    # Environment
    env1 = tax.classify_text("Model inference timeout after 5000ms")
    assert env1.id == "problem:env:timeout:inference"

    env2 = tax.classify_text("endpoint_offline: connection refused on port 11434")
    assert env2.id == "problem:env:network:offline_endpoint"


def test_classify_unknown_falls_back_to_general_error():
    tax = ProblemTaxonomy()
    entry = tax.classify_text("completely unrecognised gibberish error message xyz")
    assert entry.id == "problem:general:unclassified"
    assert entry.parent_id == "problem:general"

    # Ancestors must trace up to General Error
    ancestors = tax.ancestors(entry.id)
    assert ancestors[0].id == "problem:general"
    assert ancestors[-1].id == "problem:general:unclassified"


def test_every_gate_refusal_has_its_own_place_in_the_problem_web():
    """A NEW GATE CLAUSE MUST SAY WHAT KIND OF PROBLEM IT CATCHES.

    Intention: found 2026-09-18 — 17 of the gate's 22 clauses fell through to
    "Unclassified", including "uses names it never imports or defines", the
    most common refusal of the 09-17 run. Every refusal a clause can give must
    land on a node of its own, so the mistake tally, the model analysis and
    the remediation batches can tell the problems apart. Add a taxonomy node
    with the clause, or this fails.
    """
    from warp2.gate import checks
    from warp2.gate.contracts import CONTRACTS
    from warp2.store.problem_web import ProblemWeb
    web = ProblemWeb()
    loose = []
    for contract in CONTRACTS.values():
        for clause in contract.clauses:
            said = clause.failure(clause.fails, checks.EXAMPLE_CONTEXT.get(clause.name, {})) if clause.fails else ""
            if said and web.classify(said)["node_id"] == "problem:general:unclassified":
                loose.append(f"{clause.name}: {said[:60]}")
    assert not loose, "gate refusals with no place in the problem web: " + "; ".join(sorted(set(loose)))
