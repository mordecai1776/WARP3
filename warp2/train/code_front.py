# WARP3/warp2/train/code_front.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/code_front.py
#  Used by   : warp2/train/rule_scores.py, warp2/work/truth.py (what a
#              refused attempt failed), warp2/work/reopen.py (the order
#              learned units come back), warp2/train/tests/test_code_front.py.
#  Uses      : warp2/train/front.py; (stdlib) nothing else.
#  Description:
#    THE GATE'S RULES AS A FRONT FOR CODE. The gate's obligations
#    (warp2/gate/checks.py) in one order, the simplest first — what a model
#    must be able to do before anything else: answer at all, parse, carry the header, leave
#    no placeholders, give bodies, import cleanly, use what it declares, say
#    what it is for, change the right thing, prove it. A refusal's complaint
#    lines are read back to the rule they belong to (`rule_of`), so what a
#    model keeps failing can be measured per rule (rule_scores.py) and the
#    simplest failing thing comes first.
#  User intention (Andrew, 2026-10-29, choosing a hybrid of "a failed attempt
#    closes the unit as learned from" and "the gate's rules become the front
#    for code training the way the error kinds are for the Eye — simplest
#    first"): "Maybe we can do A and B, or some sort of hybrid of the two."
# ============================================================================
"""The gate's rules as a front: simplest first, and a complaint read back to its rule."""
from __future__ import annotations

from warp2.train.front import Front

# Intention: the rules, simplest first. The names are the gate's own Clause names (warp2/gate/checks.py).
RULE_ORDER = (
    # Intention: the first rule of all — give an answer (a file to judge). Measured 2026-10-29: most open code units
    # never reached the gate because no model answered; that is the simplest failing thing, so it is the front.
    "answers",
    "parses",
    "carries_its_header",
    "no_placeholders", "no_todo_markers", "no_not_implemented", "no_placeholder_notes",
    "has_definitions", "no_empty_bodies",
    "no_wildcard_imports", "does_not_import_itself", "no_relative_imports", "relative_imports_need_a_package",
    "no_import_time_effects",
    "uses_every_parameter", "returns_more_than_input", "no_shadowed_methods", "sets_what_it_reads",
    "names_come_from_somewhere", "its_calls_exist",
    "every_part_has_a_note", "names_the_intention", "realizes_its_intention",
    "changes_something", "keeps_required_names", "keeps_its_contract", "not_a_copy_of_another_part",
    "has_tests", "asserts_behaviour", "imports_artifact", "names_what_it_proves",
)

# Intention: how each check's complaint begins (checks.py), so a complaint line finds its rule. Longest first where
# two could match.
FAULT_WORDS = (
    ("no usable answer", "answers"),
    ("SyntaxError", "parses"),
    ("the file's header", "carries_its_header"),
    ("placeholder marker present", "no_placeholders"),
    ("unfinished marker present", "no_todo_markers"),
    ("raises NotImplementedError", "no_not_implemented"),
    ("a note says the work is not really done", "no_placeholder_notes"),
    ("module contains no implementation definitions", "has_definitions"),
    ("empty function bodies", "no_empty_bodies"),
    ("wildcard imports", "no_wildcard_imports"),
    ("imports itself", "does_not_import_itself"),
    ("relative imports need a package", "relative_imports_need_a_package"),
    ("relative imports", "no_relative_imports"),
    ("module executes calls at import time", "no_import_time_effects"),
    ("parameter declared and never used", "uses_every_parameter"),
    ("returns its own argument unchanged", "returns_more_than_input"),
    ("over its own method", "no_shadowed_methods"),
    ("reads values nothing ever sets", "sets_what_it_reads"),
    ("uses names it never imports or defines", "names_come_from_somewhere"),
    ("calls things that do not exist", "its_calls_exist"),
    ("intention note", "every_part_has_a_note"),
    ("does not mention what it is for", "names_the_intention"),
    ("the paired test imports names this file does not define", "realizes_its_intention"),
    ("byte-identical", "changes_something"),
    ("drops public names", "keeps_required_names"),
    ("contract", "keeps_its_contract"),
    ("the same file, byte for byte, as", "not_a_copy_of_another_part"),
    ("no test_ functions", "has_tests"),
    ("tests contain no assertion", "asserts_behaviour"),
    ("tests assert only object shape", "asserts_behaviour"),
    ("test does not import artifact module", "imports_artifact"),
    ("the design test does not mention what it proves", "names_what_it_proves"),
)


def code_front() -> Front:
    """Intention: the rules as a Front — the first weighs 1, the last 1/N."""
    return Front(RULE_ORDER)


def rule_of(complaint: str) -> str | None:
    """Intention: the rule a complaint line belongs to, or None when no rule's words are in it."""
    text = str(complaint or "")
    if text.startswith("- "):
        text = text[2:]
    for words, rule in FAULT_WORDS:
        if words in text:
            return rule
    return None


def rules_of(complaint: str) -> list:
    """Intention: every rule named in a whole complaint (one line each), without repeats, front first."""
    found = []
    for line in str(complaint or "").splitlines() or [str(complaint or "")]:
        rule = rule_of(line)
        if rule and rule not in found:
            found.append(rule)
    front = code_front()
    return sorted(found, key=lambda r: front.position(r))


def simplest(rules) -> str | None:
    """Intention: of some rules, the one nearest the front — what to fix first."""
    front = code_front()
    known = [r for r in rules if r in front]
    return min(known, key=lambda r: front.position(r)) if known else None
