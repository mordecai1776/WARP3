# WARP2/warp2/store/problem_taxonomy.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/problem_taxonomy.py
#  Used by   : warp2/store/problem_web.py,
#              warp2/store/tests/test_problem_taxonomy.py,
#              warp2/ui/snapshot.py
#  Uses      : the standard library only
#  Description:
#    The Common Problem Taxonomy: A hierarchical classification of errors and
#    flaws.
#  User intention:
#    Not written down in this file yet; noted to ask Andrew (2026-09-18).
# ============================================================================
"""The Common Problem Taxonomy: A hierarchical classification of errors and flaws.

Inspired by MITRE CWE-1000, IBM Orthogonal Defect Classification (ODC), and IEEE 1044.
Levels:
  Tier 0: Root     - General Error (the umbrella root for all errors and flaws)
  Tier 1: Pillar   - Fundamental failure domain (syntax, logic, runtime, contract, environment)
  Tier 2: Class    - Intermediate structural grouping
  Tier 3: Base     - Specific defect pattern with concrete diagnostic checks
  Tier 4: Variant  - Technology/language-specific concrete flaw signature
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TaxonomyEntry:
    """A node definition in the Common Problem Taxonomy."""
    id: str
    tier: str  # 'root', 'pillar', 'class', 'base', 'variant'
    name: str
    parent_id: str | None
    description: str
    pattern_regex: str = ""
    remediation_batch: str = ""
    severity: str = "medium"  # 'low', 'medium', 'high', 'critical'


# ---------------------------------------------------------------------------
# Canonical Taxonomy Nodes
# ---------------------------------------------------------------------------
TAXONOMY_NODES: list[TaxonomyEntry] = [
    # =======================================================================
    # ROOT: GENERAL ERROR
    # =======================================================================
    TaxonomyEntry(
        id="problem:general",
        tier="root",
        name="General Error",
        parent_id=None,
        description="General error category for all system, code, contract, and reasoning defects",
        remediation_batch="batch:general_remediation",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:general:unclassified",
        tier="base",
        name="Unclassified General Error",
        parent_id="problem:general",
        description="Observed failure or anomaly that has not yet been resolved to a specific pattern",
        pattern_regex=r"(?i)(unclassified_error|unknown_error|generic_error)",
        remediation_batch="batch:general_remediation",
        severity="medium",
    ),

    # =======================================================================
    # PILLAR 1: SYNTAX & GRAMMAR
    # =======================================================================
    TaxonomyEntry(
        id="problem:syntax",
        tier="pillar",
        name="Syntax & Grammar",
        parent_id="problem:general",
        description="Violations of language grammar, token formation, and AST structure",
        remediation_batch="batch:syntax_prerequisites",
        severity="high",
    ),
    # Classes under Syntax
    TaxonomyEntry(
        id="problem:syntax:delimiters",
        tier="class",
        name="Delimiter & Bracket Matching",
        parent_id="problem:syntax",
        description="Unclosed quotes, mismatched parentheses, brackets, or braces",
        remediation_batch="batch:syntax_delimiters",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:syntax:indentation",
        tier="class",
        name="Indentation & Block Structure",
        parent_id="problem:syntax",
        description="Unexpected indentations, misaligned blocks, or unindent errors",
        remediation_batch="batch:syntax_blocks",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:syntax:grammar",
        tier="class",
        name="Grammar & Statement Syntax",
        parent_id="problem:syntax",
        description="Missing colons, invalid assignments, or malformed expressions",
        remediation_batch="batch:syntax_grammar",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:syntax:imports",
        tier="class",
        name="Import & Namespace Resolution",
        parent_id="problem:syntax",
        description="Missing imports, wildcard imports, circular or unresolvable modules",
        remediation_batch="batch:syntax_imports",
        severity="medium",
    ),

    # Bases & Variants under Syntax: Delimiters
    TaxonomyEntry(
        id="problem:syntax:delimiters:unclosed_string",
        tier="base",
        name="Unterminated String Literal",
        parent_id="problem:syntax:delimiters",
        description="String literal without closing quotation marks",
        pattern_regex=r"(?i)(unterminated string|eol while scanning string|unclosed string)",
        remediation_batch="batch:syntax_delimiters",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:syntax:delimiters:unclosed_paren",
        tier="base",
        name="Unclosed Parenthesis / Bracket",
        parent_id="problem:syntax:delimiters",
        description="Opening bracket, paren, or brace that is never closed",
        pattern_regex=r"(?i)(was never closed|unclosed bracket|unmatched '\('|\(\s*$)",
        remediation_batch="batch:syntax_delimiters",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:syntax:delimiters:unclosed_string:eol_variant",
        tier="variant",
        name="SyntaxError: EOL while scanning string literal",
        parent_id="problem:syntax:delimiters:unclosed_string",
        description="Specific Python EOL syntax error scanning single or double quotes",
        pattern_regex=r"(?i)SyntaxError: (EOL while scanning string|unterminated string literal)",
        remediation_batch="batch:syntax_string_escapes",
        severity="high",
    ),

    # Bases & Variants under Syntax: Indentation
    TaxonomyEntry(
        id="problem:syntax:indentation:unexpected_indent",
        tier="base",
        name="Unexpected Indentation",
        parent_id="problem:syntax:indentation",
        description="Indentation level higher than expected block depth",
        pattern_regex=r"(?i)unexpected indent",
        remediation_batch="batch:syntax_blocks",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:syntax:indentation:unindent_mismatch",
        tier="base",
        name="Unindent Does Not Match Outer Level",
        parent_id="problem:syntax:indentation",
        description="Unindent does not match any outer indentation level",
        pattern_regex=r"(?i)unindent does not match any outer indentation level",
        remediation_batch="batch:syntax_blocks",
        severity="medium",
    ),

    # Bases & Variants under Syntax: Grammar
    TaxonomyEntry(
        id="problem:syntax:grammar:missing_colon",
        tier="base",
        name="Missing Compound Statement Colon",
        parent_id="problem:syntax:grammar",
        description="Missing colon at the end of if, for, while, def, or class",
        pattern_regex=r"(?i)(expected ':'|missing colon|invalid syntax\s*.*def\s+.*[^:]$)",
        remediation_batch="batch:syntax_grammar",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:syntax:grammar:invalid_syntax_generic",
        tier="base",
        name="Generic Syntax Error",
        parent_id="problem:syntax:grammar",
        description="Unclassified Python SyntaxError during compilation or AST parsing",
        pattern_regex=r"(?i)SyntaxError:",
        remediation_batch="batch:syntax_grammar",
        severity="high",
    ),

    # Bases & Variants under Syntax: Imports
    TaxonomyEntry(
        id="problem:syntax:imports:missing_module",
        tier="base",
        name="Missing Module / Import",
        parent_id="problem:syntax:imports",
        description="Attempt to import a module that does not exist or is not declared",
        pattern_regex=r"(?i)(no module named|modulenotfounderror|missing required import)",
        remediation_batch="batch:syntax_imports",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:syntax:imports:wildcard",
        tier="base",
        name="Wildcard Import Disallowed",
        parent_id="problem:syntax:imports",
        description="Import of all symbols via wildcard *",
        pattern_regex=r"(?i)wildcard imports are not accepted",
        remediation_batch="batch:syntax_explicit_imports",
        severity="low",
    ),

    # =======================================================================
    # PILLAR 2: LOGIC & REASONING
    # =======================================================================
    TaxonomyEntry(
        id="problem:logic",
        tier="pillar",
        name="Logic & Reasoning",
        parent_id="problem:general",
        description="Flaws in deduction, invariant preservation, loops, and formal truth",
        remediation_batch="batch:directional_logic",
        severity="high",
    ),
    # Classes under Logic
    TaxonomyEntry(
        id="problem:logic:fallacy",
        tier="class",
        name="Formal Deductive Fallacies",
        parent_id="problem:logic",
        description="Errors in propositional logic deduction and inference rules",
        remediation_batch="batch:deductive_logic",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:contradiction",
        tier="class",
        name="Contradiction & Unsatisfiability",
        parent_id="problem:logic",
        description="Simultaneous assertion of mutually exclusive propositions",
        remediation_batch="batch:constraint_satisfaction",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:inversion",
        tier="class",
        name="Contrapositive & Inversion Errors",
        parent_id="problem:logic",
        description="Incorrect calculation of inverse relations or sign temperatures",
        remediation_batch="batch:directional_logic",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:logic:loop",
        tier="class",
        name="Loop & Termination Invariants",
        parent_id="problem:logic",
        description="Infinite loops, non-terminating recursion, or missing loop step advancement",
        remediation_batch="batch:loop_invariants",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:condition",
        tier="class",
        name="Condition & Branch Logic",
        parent_id="problem:logic",
        description="Unreachable code, tautological tests, or dead execution paths",
        remediation_batch="batch:branch_analysis",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:logic:bounds",
        tier="class",
        name="Boundary & Off-By-One Reasoning",
        parent_id="problem:logic",
        description="Fencepost errors, off-by-one comparisons, or boundary condition slips",
        remediation_batch="batch:boundary_conditions",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:generic",
        tier="class",
        name="General Reasoning & Deduction Flaws",
        parent_id="problem:logic",
        description="Unclassified flaws in reasoning, argumentation, or deductive inference",
        remediation_batch="batch:deductive_logic",
        severity="high",
    ),

    # Bases & Variants under Logic: Fallacy
    TaxonomyEntry(
        id="problem:logic:fallacy:denying_antecedent",
        tier="base",
        name="Denying the Antecedent",
        parent_id="problem:logic:fallacy",
        description="Assuming ~P implies ~Q from P -> Q",
        pattern_regex=r"(?i)(denying_antecedent|denying the antecedent|fallacy: antecedent)",
        remediation_batch="batch:deductive_logic",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:fallacy:affirming_consequent",
        tier="base",
        name="Affirming the Consequent",
        parent_id="problem:logic:fallacy",
        description="Assuming Q implies P from P -> Q",
        pattern_regex=r"(?i)(affirming_consequent|affirming the consequent)",
        remediation_batch="batch:deductive_logic",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:fallacy:false_dilemma",
        tier="base",
        name="False Dilemma",
        parent_id="problem:logic:fallacy",
        description="Assuming only two mutually exclusive outcomes exist when other options are valid",
        pattern_regex=r"(?i)(false dilemma|black and white fallacy)",
        remediation_batch="batch:deductive_logic",
        severity="medium",
    ),

    # Bases & Variants under Logic: Contradiction
    TaxonomyEntry(
        id="problem:logic:contradiction:unsat_clause",
        tier="base",
        name="Unsatisfiable Boolean Clause Set",
        parent_id="problem:logic:contradiction",
        description="Boolean clauses contain conflict with no truth assignment",
        pattern_regex=r"(?i)(unsatisfiable|conflict-free|unsat clause)",
        remediation_batch="batch:constraint_satisfaction",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:contradiction:direct_conflict",
        tier="base",
        name="Direct Logical Contradiction",
        parent_id="problem:logic:contradiction",
        description="Simultaneous assertion of fact and its direct negation",
        pattern_regex=r"(?i)(contradiction|mutually exclusive propositions|direct conflict)",
        remediation_batch="batch:constraint_satisfaction",
        severity="high",
    ),

    # Bases & Variants under Logic: Inversion
    TaxonomyEntry(
        id="problem:logic:inversion:inverted_condition",
        tier="base",
        name="Inverted Conditional Logic",
        parent_id="problem:logic:inversion",
        description="Condition logic is negated or reversed, triggering wrong execution path",
        pattern_regex=r"(?i)(inverted condition|reversed condition|contrapositive error)",
        remediation_batch="batch:directional_logic",
        severity="high",
    ),

    # Bases & Variants under Logic: Loop
    TaxonomyEntry(
        id="problem:logic:loop:infinite_loop",
        tier="base",
        name="Infinite Loop / Non-Termination",
        parent_id="problem:logic:loop",
        description="Loop condition never reaches terminal state or recursion exceeds limits",
        pattern_regex=r"(?i)(infinite loop|recursionerror|maximum recursion depth|never terminates|stuck in while)",
        remediation_batch="batch:loop_invariants",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:logic:loop:missing_progress",
        tier="base",
        name="Loop Counter Not Advanced",
        parent_id="problem:logic:loop",
        description="Iteration variable is not modified inside loop body",
        pattern_regex=r"(?i)(loop does not advance|counter not incremented)",
        remediation_batch="batch:loop_invariants",
        severity="high",
    ),

    # Bases & Variants under Logic: Condition
    TaxonomyEntry(
        id="problem:logic:condition:dead_code",
        tier="base",
        name="Unreachable Code / Dead Statement",
        parent_id="problem:logic:condition",
        description="Statement exists after unconditional return, break, or raise",
        pattern_regex=r"(?i)(unreachable code|dead code|statement after return|unreachable statement)",
        remediation_batch="batch:branch_analysis",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:logic:condition:tautology",
        tier="base",
        name="Tautological / Constant Condition",
        parent_id="problem:logic:condition",
        description="Conditional check is invariant and always evaluates to True or False",
        pattern_regex=r"(?i)(tautology|always true|always false|dead branch)",
        remediation_batch="batch:branch_analysis",
        severity="medium",
    ),

    # Bases & Variants under Logic: Bounds
    TaxonomyEntry(
        id="problem:logic:bounds:off_by_one",
        tier="base",
        name="Off-By-One / Fencepost Error",
        parent_id="problem:logic:bounds",
        description="Comparison using < instead of <=, or iteration count off by one",
        pattern_regex=r"(?i)(off-by-one|fencepost error|off by one)",
        remediation_batch="batch:boundary_conditions",
        severity="high",
    ),

    # Bases & Variants under Logic: Generic
    TaxonomyEntry(
        id="problem:logic:generic:reasoning_flaw",
        tier="base",
        name="General Reasoning Flaw",
        parent_id="problem:logic:generic",
        description="Deduction or reasoning step that violates formal correctness",
        pattern_regex=r"(?i)(logical_fallacy|reasoning error|logic error|invalid deduction|wrong logic|ambiguous_reasoning)",
        remediation_batch="batch:deductive_logic",
        severity="high",
    ),

    # =======================================================================
    # PILLAR 3: RUNTIME & EXECUTION
    # =======================================================================
    TaxonomyEntry(
        id="problem:runtime",
        tier="pillar",
        name="Runtime & Execution",
        parent_id="problem:general",
        description="Exceptions raised during code execution and state mutations",
        remediation_batch="batch:runtime_integrity",
        severity="critical",
    ),
    # Classes under Runtime
    TaxonomyEntry(
        id="problem:runtime:bounds",
        tier="class",
        name="Bounds & Sequence Limits",
        parent_id="problem:runtime",
        description="Out-of-range indexing, off-by-one errors, empty sequence accesses",
        remediation_batch="batch:boundary_conditions",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:runtime:types",
        tier="class",
        name="Types & None Coercion",
        parent_id="problem:runtime",
        description="Operating on NoneType or incompatible operand types",
        remediation_batch="batch:type_integrity",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:runtime:arithmetic",
        tier="class",
        name="Arithmetic & Domain Errors",
        parent_id="problem:runtime",
        description="Division by zero, float overflow, or invalid math arguments",
        remediation_batch="batch:arithmetic_safety",
        severity="high",
    ),

    # Bases & Variants under Runtime: Bounds
    TaxonomyEntry(
        id="problem:runtime:bounds:index_error",
        tier="base",
        name="Index Error (Out of Range)",
        parent_id="problem:runtime:bounds",
        description="Accessing a sequence index beyond its valid length",
        pattern_regex=r"(?i)(indexerror|list index out of range|tuple index out of range)",
        remediation_batch="batch:boundary_conditions",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:runtime:bounds:empty_sequence",
        tier="base",
        name="Empty Sequence Access",
        parent_id="problem:runtime:bounds",
        description="Attempting to access head/tail of an empty collection",
        pattern_regex=r"(?i)(pop from empty list|empty sequence|empty list)",
        remediation_batch="batch:boundary_conditions",
        severity="high",
    ),

    # Bases & Variants under Runtime: Types
    TaxonomyEntry(
        id="problem:runtime:types:nonetype_attribute",
        tier="base",
        name="Attribute Access on None",
        parent_id="problem:runtime:types",
        description="Attempting to access an attribute on None ('NoneType' object has no attribute)",
        pattern_regex=r"(?i)AttributeError: 'NoneType' object has no attribute",
        remediation_batch="batch:type_integrity",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:runtime:types:type_mismatch",
        tier="base",
        name="Type Error / Incompatible Operands",
        parent_id="problem:runtime:types",
        description="Operation applied to an object of inappropriate type",
        pattern_regex=r"(?i)TypeError: (unsupported operand type|can only concatenate|must be)",
        remediation_batch="batch:type_integrity",
        severity="high",
    ),

    # Bases & Variants under Runtime: Arithmetic
    TaxonomyEntry(
        id="problem:runtime:arithmetic:zero_division",
        tier="base",
        name="ZeroDivisionError",
        parent_id="problem:runtime:arithmetic",
        description="Division or modulo by zero",
        pattern_regex=r"(?i)(zerodivisionerror|division by zero)",
        remediation_batch="batch:arithmetic_safety",
        severity="high",
    ),

    # =======================================================================
    # PILLAR 4: CONTRACT & GATE COMPLIANCE
    # =======================================================================
    TaxonomyEntry(
        id="problem:contract",
        tier="pillar",
        name="Contract & Gate Compliance",
        parent_id="problem:general",
        description="Violations of output contracts, gate obligations, and schema rules",
        remediation_batch="batch:gate_obligations",
        severity="critical",
    ),
    # Classes under Contract
    TaxonomyEntry(
        id="problem:contract:schema",
        tier="class",
        name="Output Schema & Format",
        parent_id="problem:contract",
        description="Failure to satisfy requested JSON schema, missing keys, or formatting",
        remediation_batch="batch:schema_compliance",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:placeholder",
        tier="class",
        name="Placeholder / Incomplete Work",
        parent_id="problem:contract",
        description="Work containing stubs, TODOs, or NotImplementedError",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:exports",
        tier="class",
        name="Required Symbols & Functions",
        parent_id="problem:contract",
        description="Artifact fails to define or export required functions or symbols",
        remediation_batch="batch:symbol_declarations",
        severity="high",
    ),

    # Bases & Variants under Contract: Schema
    TaxonomyEntry(
        id="problem:contract:schema:invalid_json",
        tier="base",
        name="Malformed JSON Response",
        parent_id="problem:contract:schema",
        description="Output requested as JSON contains invalid characters or cannot be parsed",
        pattern_regex=r"(?i)(contract_violation_no_json|json_syntax_error|jsondecodeerror|expecting value)",
        remediation_batch="batch:schema_compliance",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:schema:missing_key",
        tier="base",
        name="Missing Required JSON Key",
        parent_id="problem:contract:schema",
        description="Output JSON is valid but is missing mandatory attributes",
        pattern_regex=r"(?i)(contract_violation_wrong_schema|missing required key|missing_key)",
        remediation_batch="batch:schema_compliance",
        severity="high",
    ),

    # Bases & Variants under Contract: Placeholder
    TaxonomyEntry(
        id="problem:contract:placeholder:stub_marker",
        tier="base",
        name="Placeholder Marker Present",
        parent_id="problem:contract:placeholder",
        description="Code contains stub comments like 'your code here' or 'placeholder'",
        pattern_regex=r"(?i)(placeholder marker present|your code here|pass\s*#\s*stub)",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:placeholder:not_implemented",
        tier="base",
        name="NotImplementedError Raised",
        parent_id="problem:contract:placeholder",
        description="Function raises NotImplementedError instead of executing",
        pattern_regex=r"(?i)raises notimplementederror instead of implementing",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:placeholder:note",
        tier="base",
        name="Note Saying The Work Is Not Done",
        parent_id="problem:contract:placeholder",
        description="A comment or docstring says the real work is still to be done, however worded",
        pattern_regex=r"(?i)a note says the work is not really done",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    # Intention: the three ways code that looks right will not run (warp2/gate/
    # self_reads.py, warp2/gate/calls_exist.py — Andrew, 2026-09-24: "is their
    # output not slop?"), each its own place so the tally tells them apart.
    TaxonomyEntry(
        id="problem:runtime:types:shadowed_method",
        tier="base",
        name="Value Stored Over A Method",
        parent_id="problem:runtime:types",
        description="A class stores a value on self under the name of one of its own methods",
        pattern_regex=r"(?i)stores self\.\w+ over its own method",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:runtime:types:read_never_set",
        tier="base",
        name="Value Read That Nothing Sets",
        parent_id="problem:runtime:types",
        description="A class reads a value on self that nothing ever sets",
        pattern_regex=r"(?i)reads values nothing ever sets",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:syntax:imports:missing_attribute",
        tier="base",
        name="Call To Something That Does Not Exist",
        parent_id="problem:syntax:imports",
        description="The code calls module.name where the module has no such name",
        pattern_regex=r"(?i)calls things that do not exist",
        remediation_batch="batch:syntax_imports",
        severity="high",
    ),

    # Bases & Variants under Contract: Exports
    TaxonomyEntry(
        id="problem:contract:exports:missing_function",
        tier="base",
        name="Missing Required Function",
        parent_id="problem:contract:exports",
        description="Artifact does not define the function name requested by the unit",
        pattern_regex=r"(?i)(does not define|missing_required_function|no test_ functions)",
        remediation_batch="batch:symbol_declarations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate_obligation_failed",
        tier="base",
        name="Gate Obligation Failed",
        parent_id="problem:contract",
        description="Artifact or model response failed to satisfy gate requirements",
        pattern_regex=r"(?i)(gate_obligation|gate_obligation_failed|gate_refused)",
        remediation_batch="batch:gate_obligations",
        severity="high",
    ),

    # =======================================================================
    # PILLAR 5: ENVIRONMENT & SYSTEM
    # =======================================================================
    TaxonomyEntry(
        id="problem:env",
        tier="pillar",
        name="Environment & System",
        parent_id="problem:general",
        description="Environmental, networking, timeout, and hardware resource faults",
        remediation_batch="batch:system_resilience",
        severity="critical",
    ),
    # Classes under Environment
    TaxonomyEntry(
        id="problem:env:timeout",
        tier="class",
        name="Deadline & Execution Timeouts",
        parent_id="problem:env",
        description="Inference or command execution exceeding configured deadline",
        remediation_batch="batch:timeout_remediation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:env:network",
        tier="class",
        name="Network & Socket Communication",
        parent_id="problem:env",
        description="Connection refused, offline endpoints, or socket failures",
        remediation_batch="batch:endpoint_availability",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:env:offline",
        tier="class",
        name="Weights / Backend Offline",
        parent_id="problem:env",
        description="Required direct model weights or external adapter unreachable",
        remediation_batch="batch:backend_validation",
        severity="medium",
    ),

    # Bases & Variants under Environment: Timeout
    TaxonomyEntry(
        id="problem:env:timeout:inference",
        tier="base",
        name="Model Inference Timeout",
        parent_id="problem:env:timeout",
        description="Model failed to complete answer generation within deadline",
        pattern_regex=r"(?i)(timeout|timed out|deadline exceeded)",
        remediation_batch="batch:timeout_remediation",
        severity="high",
    ),

    # Bases & Variants under Environment: Network
    TaxonomyEntry(
        id="problem:env:network:offline_endpoint",
        tier="base",
        name="Endpoint Offline / Connection Refused",
        parent_id="problem:env:network",
        description="Local or remote server port closed or refused connection",
        pattern_regex=r"(?i)(endpoint_offline|connection refused|target machine actively refused)",
        remediation_batch="batch:endpoint_availability",
        severity="high",
    ),

    # Bases & Variants under Environment: Offline Weights
    TaxonomyEntry(
        id="problem:env:offline:direct_weights",
        tier="base",
        name="Direct Weights Offline",
        parent_id="problem:env:offline",
        description="Direct local weights or adapter directory unmounted or absent",
        pattern_regex=r"(?i)direct_weights_offline",
        remediation_batch="batch:backend_validation",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:env:offline:historical_low_weight",
        tier="base",
        name="Historical Low Fleet Weight",
        parent_id="problem:env:offline",
        description="Model flagged with low confidence score in historical tagnet standing",
        pattern_regex=r"(?i)historical_low_weight",
        remediation_batch="batch:targeted_historical_low_weight",
        severity="low",
    ),

    # =======================================================================
    # GATE CLAUSES (2026-09-18). Every refusal the gate can give now lands on
    # its own node; 17 of 22 used to fall through to Unclassified, including
    # the most common refusal of the 09-17 run. The suite checks that every
    # clause's refusal classifies (warp2/store/tests/test_problem_taxonomy.py).
    # =======================================================================
    TaxonomyEntry(
        id="problem:syntax:imports:unbound_name",
        tier="base",
        name="Name Used Without Import",
        parent_id="problem:syntax:imports",
        description="A name is used that nothing imports or defines",
        pattern_regex=r"(?i)uses names it never imports or defines",
        remediation_batch="batch:syntax_imports",
        severity="medium",
    ),
    # Intention (2026-09-25): the gate refuses a file that imports itself
    # (warp2/gate/self_import.py) — the skill:syntax practice failed this way.
    TaxonomyEntry(
        id="problem:syntax:imports:imports_itself",
        tier="base",
        name="File Imports Itself",
        parent_id="problem:syntax:imports",
        description="A file imports its own module, so the names it asks for are not defined yet",
        pattern_regex=r"(?i)the file imports itself",
        remediation_batch="batch:syntax_imports",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:syntax:imports:relative_in_test",
        tier="base",
        name="Relative Import In A Test",
        parent_id="problem:syntax:imports",
        description="A test uses from . imports, which do not resolve where tests run",
        pattern_regex=r"(?i)relative imports \(from \. or from \.\.\) do not work in a test",
        remediation_batch="batch:syntax_imports",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:syntax:imports:relative_outside_package",
        tier="base",
        name="Relative Import Outside A Package",
        parent_id="problem:syntax:imports",
        description="A relative import in a file that is not in a package",
        pattern_regex=r"(?i)relative imports need a package",
        remediation_batch="batch:syntax_imports",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:placeholder:empty_bodies",
        tier="base",
        name="Empty Function Bodies",
        parent_id="problem:contract:placeholder",
        description="Functions whose body is pass or ...",
        pattern_regex=r"(?i)empty function bodies",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:placeholder:todo_marker",
        tier="base",
        name="Unfinished Marker Present",
        parent_id="problem:contract:placeholder",
        description="A TODO or unfinished marker left in the code",
        pattern_regex=r"(?i)unfinished marker present",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:exports:dropped_names",
        tier="base",
        name="Public Names Dropped",
        parent_id="problem:contract:exports",
        description="A revision removes public names the file already had",
        pattern_regex=r"(?i)drops public names the file already had",
        remediation_batch="batch:symbol_declarations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate",
        tier="class",
        name="Gate Clause Refusals",
        parent_id="problem:contract",
        description="A written artifact broke one of the gate's clauses",
        remediation_batch="batch:gate_obligations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:no_definitions",
        tier="base",
        name="No Implementation",
        parent_id="problem:contract:gate",
        description="The module defines nothing to run",
        pattern_regex=r"(?i)module contains no implementation definitions",
        remediation_batch="batch:complete_implementation",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:identity_function",
        tier="base",
        name="Returns Its Input Unchanged",
        parent_id="problem:contract:gate",
        description="A function hands back its own argument and does nothing",
        pattern_regex=r"(?i)returns its own argument unchanged",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:import_time_effects",
        tier="base",
        name="Work Done On Import",
        parent_id="problem:contract:gate",
        description="Calls run at module level, so importing the file does the work",
        pattern_regex=r"(?i)module executes calls at import time",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:off_intention",
        tier="base",
        name="Not About Its Intention",
        parent_id="problem:contract:gate",
        description="The artifact does not use the terms of what it was built for",
        pattern_regex=r"(?i)does not mention what it is for",
        remediation_batch="batch:gate_obligations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:no_header",
        tier="base",
        name="File Written Without Its Header",
        parent_id="problem:contract:gate",
        description="The file does not open with its pathway, used by, uses, description and user intention",
        # Intention (2026-10-15, fix 7.2): the gate's header rule is the
        # tree's now, and says which part is wrong ("the file's header: ...").
        pattern_regex=r"(?i)header is missing|the file's header:",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    # Intention (2026-10-15, fix 7.2): every part the gate lets in carries an
    # intention note; a refusal for a missing one has a place of its own.
    TaxonomyEntry(
        id="problem:contract:gate:no_intention_note",
        tier="base",
        name="Part Written Without An Intention Note",
        parent_id="problem:contract:gate",
        description="A function or class has no note saying what it does and why it is there",
        pattern_regex=r"(?i)give each of these an intention note",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:unused_parameter",
        tier="base",
        name="Parameter Never Used",
        parent_id="problem:contract:gate",
        description="A parameter is declared and never read",
        pattern_regex=r"(?i)parameter declared and never used",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:copy_of_another_part",
        tier="base",
        name="Copy Of Another Part",
        parent_id="problem:contract:gate",
        description="The file is byte for byte another part of the project",
        pattern_regex=r"(?i)same file, byte for byte",
        remediation_batch="batch:gate_obligations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:test_not_importing_artifact",
        tier="base",
        name="Test Does Not Import Its Artifact",
        parent_id="problem:contract:gate",
        description="A test that never imports the module it is meant to test",
        pattern_regex=r"(?i)test does not import artifact",
        remediation_batch="batch:gate_obligations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:trivial_assertions",
        tier="base",
        name="Assertions Prove Nothing",
        parent_id="problem:contract:gate",
        description="Tests assert only constants",
        pattern_regex=r"(?i)tests assert only constants",
        remediation_batch="batch:gate_obligations",
        severity="high",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:unchanged_resubmission",
        tier="base",
        name="Same Bytes Sent Again",
        parent_id="problem:contract:gate",
        description="The file is identical to the one already refused",
        pattern_regex=r"(?i)byte-identical to the file that was refused",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:test_off_intention",
        tier="base",
        name="Test Does Not Say What It Proves",
        parent_id="problem:contract:gate",
        description="A design test that never states the intention it checks",
        pattern_regex=r"(?i)design test does not mention what it proves",
        remediation_batch="batch:gate_obligations",
        severity="medium",
    ),
    TaxonomyEntry(
        id="problem:contract:gate:bad_stamp",
        tier="base",
        name="False Negative Stamp (Overturned On Appeal)",
        parent_id="problem:contract:gate",
        description="A negative stamp or refusal that failed re-test when appealed on the same work",
        pattern_regex=r"(?i)(bad_stamp|stamp failed re-test|overturned on appeal)",
        remediation_batch="batch:verifier_calibration",
        severity="high",
    ),
]


class ProblemTaxonomy:
    """Indexed registry and navigation engine for the problem taxonomy."""

    def __init__(self, entries: list[TaxonomyEntry] | None = None) -> None:
        """Intention: index the entries by id and list each entry's children, so the tree can be walked both
        ways.
        """
        self.entries: dict[str, TaxonomyEntry] = {}
        self.children_map: dict[str, list[str]] = {}
        for entry in (entries or TAXONOMY_NODES):
            self.register_entry(entry)

    def register_entry(self, entry: TaxonomyEntry) -> TaxonomyEntry:
        """Intention: register one taxonomy node into the live index and parent-child map."""
        self.entries[entry.id] = entry
        p = entry.parent_id
        if p is not None:
            kids = self.children_map.setdefault(p, [])
            if entry.id not in kids:
                kids.append(entry.id)
        return entry

    def mint_stamp_variant(self, digest: str, stamper: str, complaint: str) -> TaxonomyEntry:
        """Intention: every negative stamp that fails re-test mints a concrete variant error type under problem:contract:gate:bad_stamp."""
        clean_digest = str(digest or "unknown").strip().lower()[:12]
        node_id = f"problem:contract:gate:bad_stamp:{clean_digest}"
        existing = self.get(node_id)
        if existing is not None:
            return existing
        short = str(complaint or "refusal").strip()[:80]
        who = str(stamper or "gate").strip()
        entry = TaxonomyEntry(
            id=node_id,
            tier="variant",
            name=f"Bad Stamp by {who} ({clean_digest})",
            parent_id="problem:contract:gate:bad_stamp",
            description=f"Negative stamp by {who} overturned on appeal: {short}",
            pattern_regex=re.escape(f"bad_stamp:{clean_digest}"),
            remediation_batch="batch:verifier_calibration",
            severity="high",
        )
        return self.register_entry(entry)

    def get(self, node_id: str) -> TaxonomyEntry | None:
        """Get entry by exact ID."""
        return self.entries.get(str(node_id).strip().lower())

    def root(self) -> TaxonomyEntry | None:
        """Return the top-level general error root entry."""
        return self.get("problem:general")

    def pillars(self) -> list[TaxonomyEntry]:
        """Return all top-level category pillar entries under the general error root."""
        general = self.get("problem:general")
        if general and self.children("problem:general"):
            return [e for e in self.children("problem:general") if e.tier == "pillar"]
        return [e for e in self.entries.values() if e.tier == "pillar"]

    def children(self, parent_id: str) -> list[TaxonomyEntry]:
        """Return direct children of a node."""
        child_ids = self.children_map.get(str(parent_id).strip().lower(), [])
        return [self.entries[cid] for cid in child_ids if cid in self.entries]

    def ancestors(self, node_id: str) -> list[TaxonomyEntry]:
        """Return path from root down to this node."""
        path = []
        curr = self.get(node_id)
        while curr is not None:
            path.append(curr)
            curr = self.get(curr.parent_id) if curr.parent_id else None
        path.reverse()
        return path

    def classify_text(self, text: str) -> TaxonomyEntry:
        """Find the finest-grained taxonomy node that matches an error string.

        Drills down from General Error to Pillars, Classes, Bases, and Variants.
        If no specific pattern matches, categorizes under the general error fallback.
        """
        clean_text = str(text).strip()
        if not clean_text:
            return self.get("problem:general:unclassified") or self.root()

        # Try matching variants and bases first (finest granularity)
        sorted_entries = sorted(
            self.entries.values(),
            key=lambda e: (
                0 if e.tier == "variant" else
                1 if e.tier == "base" else
                2 if e.tier == "class" else
                3 if e.tier == "pillar" else 4
            )
        )

        for entry in sorted_entries:
            if entry.pattern_regex:
                try:
                    if re.search(entry.pattern_regex, clean_text):
                        return entry
                except re.error:
                    pass

        # High-level domain fallback based on keywords
        lower = clean_text.lower()
        if "syntax" in lower or "parse" in lower or "indent" in lower:
            entry = self.get("problem:syntax:grammar:invalid_syntax_generic")
            if entry:
                return entry
        if "logic" in lower or "reasoning" in lower or "deduction" in lower:
            entry = self.get("problem:logic:generic:reasoning_flaw")
            if entry:
                return entry
        if "runtime" in lower or "exception" in lower or "error:" in lower:
            entry = self.get("problem:runtime:types:type_mismatch")
            if entry:
                return entry
        if "contract" in lower or "schema" in lower or "json" in lower:
            entry = self.get("problem:contract:schema:invalid_json")
            if entry:
                return entry
        if "timeout" in lower or "offline" in lower or "connection" in lower:
            entry = self.get("problem:env:timeout:inference")
            if entry:
                return entry

        # Umbrella fallback: Unclassified under General Error
        fallback = self.get("problem:general:unclassified")
        if fallback is not None:
            return fallback
        return self.root() or sorted_entries[0]
