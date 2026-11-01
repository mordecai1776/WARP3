# WARP2/warp2/train/bible.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/bible.py
#  Used by   : warp2/train/proving.py (standing), warp2/train/practice.py,
#              warp2/run.py (`skills`), the suite.
#  Uses      : warp2/gate/clause.py and warp2/gate/checks.py and
#              warp2/gate/contracts.py — the code bible, reused rather than
#              copied; warp2/train/attempt.py (running the worked examples).
#  Description:
#    The skill bible. One entry per skill: the line it is said in, the check
#    that decides it, and one example it must accept and one it must refuse.
#    Same shape as a gate clause, for the same reason.
#  User intention (Andrew, 2026-09-07):
#    "we need to set up a skill bible that is just like the code bible already
#    in the kg", and "the old warp had one if it is not in the new it needs to
#    be." A skill is measured by "a check that decides, like a clause".
# ============================================================================
"""What the old WARP had, kept, and given the shape the code bible has.

WHERE THIS CAME FROM, so nothing here is invented. The old tree held its skills
in two halves that never met:

  * `warp/train/projects.py` `_SKILL_TEMPLATES` — five named skills (syntax,
    testing, architecture, repair, data_processing), each with the function it
    must define, worked examples, a reference solution and a complexity. That
    is the bible: a named skill with a check that decides.
  * `warp/models/curriculum.py` — the standing. UNPROVEN / PROBATION / PROVEN /
    TRUSTED, three passes to probation, five to proven, ten to trusted, and a
    score that decays 0.02 a day. That half is now `warp2/train/proving.py`.

MEASURED IN THE OLD TREE 2026-08-20, from `state/models/proofs.json`: nineteen
model-and-skill pairs, of which four ever reached PROVEN and two TRUSTED —
`cookbook` and `net_tokens`, both on qwen3-1.7b. `patch` had 33 consecutive
failures and `breakdown` 39, with no entry in the templates for either, so
nothing could generate practice for the two skills that failed most. THAT is
the defect this file exists to close: **every skill a model is scored on has an
entry here, or it is not a skill, it is a task nobody described.**

THE ENTRIES DECIDE TWO WAYS, and the way is stated on the entry.

  BY_EXAMPLES — the work must define a named function that answers worked
  examples. Carried over from the old templates, examples word for word.

  BY_CONTRACT — the work must satisfy the gate's contract for a kind of work.
  These are not typed out here; they are DERIVED from `CONTRACTS`, so a clause
  added to the gate reaches the bible in the same commit and the two can never
  disagree about what `build` means. This is the same reason a clause holds its
  own check: one statement, one place.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from warp2.gate import checks as c
from warp2.gate.clause import Clause
from warp2.gate.contracts import CONTRACTS, contract_for
from warp2.store.cookbook import MOST_BYTES
from warp2.train.attempt import scored, try_it
from warp2.record.swallowed import noted

# The same cap the gate puts on a clause line, for the same reason: a skill
# that will not fit on one line is nearly always two skills wearing a coat.
SKILL_MAX_CHARS = 72

BY_EXAMPLES = "by_examples"
BY_CONTRACT = "by_contract"

# What share of the worked examples counts as showing the skill. All of them.
# Intention: the old bible scored a share and called anything short of whole
# a partial pass, and a partial pass is what let `component` sit at 15 failures
# while the curriculum still had something to report.
ALL_OF_THEM = 1.0


@dataclass(frozen=True)
class Skill:
    """One skill: what it is, the check that decides it, and its two examples.

    Intention: THE SAME OBJECT AS A CLAUSE, ON PURPOSE. The gate's most
    expensive lesson was that a requirement written in one place and a check
    written in another drift, and every drift is work punished for missing an
    instruction nobody gave. A skill has exactly the same failure mode — a
    model scored on `patch` that was never told what `patch` is — so it gets
    exactly the same cure.

    `passes` and `fails` are work the suite runs. They are not documentation.
    An untested skill is a hole with a name, the same as an untested predicate.
    """

    name: str
    intention: str
    decided_by: str
    entrypoint: str = ""
    examples: tuple = ()
    demands: tuple = ()
    # Which contract decides it, when that is not its own name. `cookbook` is
    # judged by everything `build` is judged by and one thing more, and saying
    # that by borrowing is the only way to say it once.
    contract: str = ""
    after: tuple = ()
    practice: tuple = ()
    passes: str = ""
    fails: str = ""
    context: dict = field(default_factory=dict)

    def line(self) -> str:
        """The skill as the work is told it.

        Intention: the work is shown the same words the check decides on, so a
        model cannot be refused for a standard it was never read.
        """
        if self.decided_by == BY_CONTRACT and not self.intention:
            contract = contract_for(self._contract())
            return contract.purpose if contract is not None else self.name
        return self.intention

    def obligations(self, context: dict | None = None) -> tuple:
        """Everything this skill will be checked on, in order.

        Intention: nothing checked is left out and nothing left out is checked
        — the gate's sentence, kept here word for word because it is the same
        promise.
        """
        seen = dict(self.context)
        seen.update(dict(context or {}))
        if self.decided_by == BY_CONTRACT:
            contract = contract_for(self._contract())
            borrowed = contract.obligations(seen) if contract is not None else ()
            return tuple(borrowed) + tuple(
                clause.line(seen) for clause in self.demands)
        spoken = [clause.line(seen) for clause in self.demands]
        if self.entrypoint:
            spoken.append(f"define a function called {self.entrypoint}")
        if self.examples:
            for case in self.examples:
                args_str = ", ".join(repr(a) for a in case.get("args", []))
                if case.get("kwargs"):
                    kw_str = ", ".join(f"{k}={repr(v)}" for k, v in case["kwargs"].items())
                    args_str = f"{args_str}, {kw_str}" if args_str else kw_str
                out_repr = repr(case.get("output"))
                spoken.append(f"when called as {self.entrypoint}({args_str}), return {out_repr}")
        return tuple(spoken)

    def failure(self, work: str, context: dict | None = None,
                run: Callable | None = None) -> str:
        """The complaint, or "" — and a complaint if the check itself broke.

        Intention: THE BIBLE FAILS CLOSED, exactly as the gate does. A check
        that raises has not said the work shows the skill; it has said nothing,
        and nothing is not proof.
        """
        seen = dict(self.context)
        seen.update(dict(context or {}))
        try:
            return self._decide(work, seen, run) or ""
        except Exception as exc:
            return (f"{self.name} could not be decided: "
                    f"{type(exc).__name__}: {exc}")

    # -- the two ways a skill is decided --------------------------------------

    def _decide(self, work: str, context: dict, run: Callable | None) -> str:
        """Intention: judge work the skill's way, by contract or by examples; returns the complaint, or "" when it passes."""
        # Intention: one place the two ways branch, so a third way would be one
        # line here rather than a condition repeated in every caller.
        if self.decided_by == BY_CONTRACT:
            return self._contract_says(work, context)
        return self._examples_say(work, context, run)

    def _contract(self) -> str:
        """Intention: the name of the gate contract that decides this skill."""
        # Intention: its own name unless it says otherwise. One line, so the
        # question "which contract decides this" has exactly one answer.
        return self.contract or self.name

    def _contract_says(self, work: str, context: dict) -> str:
        """Intention: judge work by the gate's contract plus this skill's own demands; "" when nothing is refused."""
        # Intention: the gate's own judgement, borrowed whole. If the bible
        # judged `build` by its own copy of the rules, the copy would drift and
        # a model could be TRUSTED at a skill the gate refuses every time.
        contract = contract_for(self._contract())
        if contract is None:
            return f"{self.name} has no contract, so nothing can decide it"
        refused = list(contract.failures(work, context))
        # Intention: AND WHAT THIS SKILL ASKS ON TOP. A borrowed contract is a
        # floor, not a ceiling — `cookbook` is `build` plus one more thing, and
        # a skill that could not add anything would have to copy the contract
        # to differ from it, which is the drift this whole file exists to stop.
        refused += [said for said in
                    (clause.failure(work, context) for clause in self.demands)
                    if said]
        return "; ".join(refused)

    def _examples_say(self, work: str, context: dict, run: Callable | None) -> str:
        """Intention: judge work by the skill's demands and then by running its examples; "" only when all pass."""
        # Intention: the stated demands first and the run second. Running work
        # that will not parse tells you it will not parse, in a subprocess, in
        # eight seconds — and the clause says it in a millisecond with the line
        # number.
        for clause in self.demands:
            complaint = clause.failure(work, context)
            if complaint:
                return complaint
        done = (run or try_it)(work, self.entrypoint, self.examples)
        if not done.get("ran"):
            return f"the examples could not be run ({done.get('how')}): {done.get('said')}"
        count = scored(done["results"])
        if count["share"] >= ALL_OF_THEM:
            return ""
        wrong = [one for one in done["results"] if not one.get("passed")]
        first = wrong[0] if wrong else {}
        told = first.get("broke") or f"answered {first.get('got', '')}"
        return (f"{count['passed']} of {count['total']} examples answered; "
                f"example {first.get('case', 0)} {told}")


# ---------------------------------------------------------------------------
# The five carried over from the old tree. Entrypoints and examples are the old
# ones unchanged — they are the record of what was actually asked for, and
# rewording them would quietly move a bar a model was already measured against.
# ---------------------------------------------------------------------------

_SOUND = (c.PARSES, c.NO_EMPTY, c.NO_PLACEHOLDERS, c.NO_TODO,
          c.NO_UNIMPLEMENTED, c.NO_IMPORT_EFFECTS)

SYNTAX = Skill(
    name="syntax",
    intention="write python that parses and holds up at the boundaries",
    decided_by=BY_EXAMPLES,
    entrypoint="solution_entry",
    examples=({"args": [[1, 2, 3], 2], "kwargs": {}, "output": 1},
              {"args": [[], 1], "kwargs": {}, "output": -1},
              {"args": [[10, 20], 30], "kwargs": {}, "output": -1}),
    demands=_SOUND,
    practice=("a stack with push, pop, peek and is_empty",
              "a linked list with append, prepend, delete and find",
              "a binary search over a sorted list, or -1",
              "a state machine validator with transition rules"),
    passes=("def solution_entry(items, wanted):\n"
            "    try:\n"
            "        return items.index(wanted)\n"
            "    except ValueError:\n"
            "        return -1\n"),
    fails=("def solution_entry(items, wanted):\n"
           "    return items.index(wanted)\n"),
)

DATA_WORK = Skill(
    name="data_processing",
    intention="turn shapeless input into records without falling over",
    decided_by=BY_EXAMPLES,
    entrypoint="process_data",
    examples=({"args": ["name,age\nAlice,30"], "kwargs": {},
               "output": [{"name": "Alice", "age": "30"}]},
              {"args": [""], "kwargs": {}, "output": []},
              {"args": ["single_header"], "kwargs": {}, "output": []}),
    demands=_SOUND,
    after=("syntax",),
    practice=("a csv reader that handles quoted fields and escaped commas",
              "a diff that produces patch records for two inputs",
              "a log reader that pulls out times and key-value fields",
              "a template formatter that substitutes variables safely"),
    passes=("def process_data(text):\n"
            "    lines = [line.strip() for line in text.splitlines() if line.strip()]\n"
            "    if len(lines) < 2:\n"
            "        return []\n"
            "    headers = lines[0].split(',')\n"
            "    return [dict(zip(headers, line.split(','))) for line in lines[1:]]\n"),
    fails=("def process_data(text):\n"
           "    lines = text.splitlines()\n"
           "    headers = lines[0].split(',')\n"
           "    return [dict(zip(headers, line.split(','))) for line in lines[1:]]\n"),
)

REPAIR = Skill(
    name="repair",
    intention="find the defect and fix it without breaking what worked",
    decided_by=BY_EXAMPLES,
    entrypoint="repair_target",
    examples=({"args": [[10, 20, 30], 2], "kwargs": {}, "output": [30, 50]},
              {"args": [[1, 1, 1, 1], 3], "kwargs": {}, "output": [3, 3]},
              {"args": [[5], 1], "kwargs": {}, "output": [5]}),
    demands=_SOUND,
    after=("syntax",),
    practice=("an off-by-one in a sliding window total",
              "a deadlock in a producer and consumer buffer",
              "a file left open when a batch raises partway",
              "a recursion that never reaches its base case"),
    passes=("def repair_target(values, window):\n"
            "    if not values or window <= 0:\n"
            "        return []\n"
            "    if window > len(values):\n"
            "        return [sum(values)]\n"
            "    return [sum(values[at:at + window])\n"
            "            for at in range(len(values) - window + 1)]\n"),
    fails=("def repair_target(values, window):\n"
           "    return [sum(values[at:at + window])\n"
           "            for at in range(len(values) - window)]\n"),
)

TESTING = Skill(
    name="testing",
    intention="check a thing at its edges, not only where it is easy",
    decided_by=BY_EXAMPLES,
    entrypoint="run_tests",
    examples=({"args": ["test@example.com"], "kwargs": {}, "output": True},
              {"args": ["invalid-email"], "kwargs": {}, "output": False},
              {"args": [""], "kwargs": {}, "output": False}),
    demands=_SOUND,
    after=("syntax",),
    practice=("checking email strings against the standard shape",
              "a fixed-size cache that tracks what it threw out",
              "nested json flattened into csv rows",
              "retries that back off and jitter"),
    passes=("def run_tests(address):\n"
            "    if len(address) < 5 or '@' not in address:\n"
            "        return False\n"
            "    return '.' in address.split('@')[-1]\n"),
    # Intention: A FAILING EXAMPLE MUST ACTUALLY FAIL. The first one written
    # here answered all three examples correctly — a bar that looks strict and
    # refuses nothing is the `inert` clause defect, caught by the suite before
    # it was ever committed to. This one gets `invalid-email` wrong, which is
    # exactly the mistake the skill exists to catch.
    fails=("def run_tests(address):\n"
           "    return len(address) >= 5\n"),
)

ARCHITECTURE = Skill(
    name="architecture",
    intention="give a part a small front door and no hidden state",
    decided_by=BY_EXAMPLES,
    entrypoint="process_event",
    examples=({"args": ["event_a", {"value": 10}], "kwargs": {},
               "output": {"status": "ok", "processed": 10}},
              {"args": ["event_b", {"value": -5}], "kwargs": {},
               "output": {"status": "ok", "processed": -5}},
              {"args": ["unknown", {}], "kwargs": {},
               "output": {"status": "ok", "processed": 0}}),
    demands=_SOUND,
    after=("syntax", "testing"),
    practice=("an event bus whose subscribers run in priority order",
              "a registry that finds and loads parts from a table",
              "a pipeline whose stages can be reordered while it runs",
              "a pool that lends a resource back with a timeout"),
    passes=("def process_event(kind, payload):\n"
            "    return {'status': 'ok', 'processed': payload.get('value', 0)}\n"),
    fails=("def process_event(kind, payload):\n"
           "    return {'status': 'ok'}\n"),
)

# ---------------------------------------------------------------------------
# The two the old tree actually got to TRUSTED, and the only two it ever did.
# They had no entry in its templates either — their standing came from a
# dataset preparer, so nothing could say what either skill WAS. Here each gets
# the check its own stated metric already implied.
# ---------------------------------------------------------------------------

# Intention: a recipe is an idiom, not a module. The number is the cookbook's
# own, read from the one place that owns it, so a recipe the bible would accept
# and a recipe the cookbook would hold can never be different sizes.
SMALL_ENOUGH_TO_BE_A_RECIPE = Clause(
    name="small_enough_to_be_a_recipe",
    intention="keep it to an idiom somebody would reach for, not a module",
    check=lambda code, _ctx: (
        "" if len(code.encode("utf-8")) <= int(MOST_BYTES)
        else f"{len(code.encode('utf-8'))} bytes; a recipe stops at {int(MOST_BYTES)}"),
    passes="def add(a, b):\n    return a + b\n",
    fails="def wide():\n    return '" + "x" * (int(MOST_BYTES) + 10) + "'\n",
)

COOKBOOK = Skill(
    name="cookbook",
    intention="write the small proven idiom, not a module dressed as one",
    decided_by=BY_CONTRACT,
    # Intention: BORROWED FROM `build`, because that is what its old stated
    # metric was — `gate_pass_rate`. A recipe is code the gate accepts; the
    # only thing that makes it a recipe rather than an artifact is its size.
    contract="build",
    demands=(SMALL_ENOUGH_TO_BE_A_RECIPE,),
    after=("syntax",),
    # Intention: the intention the borrowed contract judges against, carried on
    # the entry. `build` asks "did you write the thing this describes", and an
    # example that cannot answer that question is not an example of the skill.
    context={"proves_intention": "hold the number at one"},
    passes="def hold(number):\n    return max(1, number)\n",
    # Intention: THE ONLY THING WRONG WITH IT IS ITS SIZE. An example that
    # would also fail the borrowed contract proves nothing about the demand
    # this entry adds — the first one written here dropped its parameter, so
    # `build` refused it too and the test was measuring the wrong clause.
    fails=("def hold(number):\n"
           "    return str(number) + '" + "x" * (int(MOST_BYTES) + 10) + "'\n"),
)

NET_TOKENS = Skill(
    name="net_tokens",
    intention="shorten something and give it back with nothing lost",
    decided_by=BY_EXAMPLES,
    # Intention: THE OLD SPEC'S OWN METRIC, MADE RUNNABLE. It said
    # `exact_recovery_rate` and had no way to measure it. A round trip is that
    # metric: shorten it however you like, and what comes back must be what
    # went in — the same question `util.exactness_gap` exists to answer, which
    # is why a list that comes back a tuple is a failure and not a detail.
    entrypoint="round_trip",
    examples=({"args": [{"a": 1, "b": [2, 3]}], "kwargs": {},
               "output": {"a": 1, "b": [2, 3]}},
              {"args": [[]], "kwargs": {}, "output": []},
              {"args": [{"deep": {"deeper": ["x", None, True]}}], "kwargs": {},
               "output": {"deep": {"deeper": ["x", None, True]}}}),
    demands=_SOUND,
    after=("syntax", "data_processing"),
    practice=("a short form for a fact that restores it exactly",
              "a short form that survives being written and read back",
              "a short form that keeps a list a list"),
    passes=("import json\n\n\n"
            "def round_trip(value):\n"
            "    return json.loads(json.dumps(value))\n"),
    fails=("import json\n\n\n"
           "def round_trip(value):\n"
           "    return json.loads(json.dumps(value, default=str))['a']\n"),
)

FROM_THE_OLD_TREE = (SYNTAX, DATA_WORK, REPAIR, TESTING, ARCHITECTURE,
                     COOKBOOK, NET_TOKENS)

# What the old proofs file scored models on, so the bible covers every task
# type that ever had a score. `patch` and `breakdown` are the two that failed
# 33 and 39 times running with nothing in the old templates describing them.
ALSO_SCORED = ("build", "test", "revise", "connect", "design_test",
               "confirm", "research", "describe")


def _from_contract(kind: str) -> Skill:
    """A skill whose standard is the gate's contract, not a second copy of it.

    Intention: DERIVED, NEVER TYPED TWICE. The bible and the gate must mean the
    same thing by `build`, and the only way to guarantee that is for there to
    be one statement of it. A clause added to the gate reaches the curriculum
    in the same commit.
    """
    contract = contract_for(kind)
    purpose = contract.purpose if contract is not None else kind
    return Skill(name=kind, intention=purpose, decided_by=BY_CONTRACT,
                 after=("syntax",))


SKILLS = {skill.name: skill for skill in FROM_THE_OLD_TREE}
for _kind in ALSO_SCORED:
    if _kind in CONTRACTS:
        SKILLS[_kind] = _from_contract(_kind)


def named(name: str):
    """The skill by that name, or None when nothing describes it.

    Intention: None is not a permissive default, the same as `contract_for`. A
    model being scored on a name with no entry here is the `patch` defect
    happening again, and the caller must be able to see it.
    """
    return SKILLS.get(str(name or "").strip().lower())


def every() -> tuple:
    """Every skill, in a settled order so two readings agree."""
    return tuple(SKILLS[name] for name in sorted(SKILLS))


def open_to(proven) -> tuple:
    """The skills a learner may attempt now, given what it has already proven.

    Intention: MASTERY FIRST, which is Andrew's rule for the old curriculum and
    the reason the levels existed: "curriculum = ability scale from 0". A skill
    whose groundwork is unproven is not refused out of tidiness — practice on
    it teaches the model the groundwork badly.
    """
    held = {str(name) for name in (proven or ())}
    return tuple(skill for skill in every()
                 if not set(skill.after) - held and skill.name not in held)


def register_skill(skill: Skill) -> None:
    """Register a new or discovered skill in the active bible."""
    if not isinstance(skill, Skill):
        raise TypeError(f"expected Skill instance, got {type(skill).__name__}")
    key = str(skill.name).strip().lower()
    SKILLS[key] = skill


def load_skills_from_store(store) -> int:
    """Read machine- or user-discovered skills from the store and register them into the active bible."""
    if store is None or getattr(store, "current", None) is None:
        return 0
    loaded = 0
    try:
        skill_facts = store.current(relation="has", attr="kind")
        skill_subjects = {f["subject"] for f in skill_facts if f.get("value") == "skill"}
        for subj in sorted(skill_subjects):
            name = subj.replace("skill:", "").strip().lower()
            if not name or name in SKILLS:
                continue

            def _val(attr: str, fallback: str = "") -> str:
                """Intention: read one fact of the skill being loaded as text, or the fallback when it is missing or empty."""
                rows = store.current(subject=subj, attr=attr)
                return str(rows[0]["value"]) if rows and rows[0].get("value") is not None else fallback

            intention = _val("intention", f"Execute the {name} skill")
            decided_by = _val("decided_by", BY_CONTRACT)
            contract = _val("contract", "build")
            entrypoint = _val("entrypoint", "")
            after_raw = _val("after", "syntax")
            after = tuple(x.strip() for x in after_raw.split(",") if x.strip())
            practice_raw = _val("practice", "")
            practice = tuple(x.strip() for x in practice_raw.split(";") if x.strip())

            # Load worked examples if json encoded
            examples_raw = _val("examples_json", "")
            examples = ()
            if examples_raw:
                import json
                try:
                    loaded_ex = json.loads(examples_raw)
                    if isinstance(loaded_ex, list):
                        examples = tuple(loaded_ex)
                except Exception as exc:
                    noted("warp2/train/bible.py:load_skills_from_store", exc)

            new_skill = Skill(
                name=name,
                intention=intention[:SKILL_MAX_CHARS],
                decided_by=decided_by if decided_by in (BY_EXAMPLES, BY_CONTRACT) else BY_CONTRACT,
                entrypoint=entrypoint,
                contract=contract,
                examples=examples,
                demands=_SOUND if decided_by == BY_EXAMPLES else (),
                after=after,
                practice=practice,
            )
            register_skill(new_skill)
            loaded += 1
    except Exception as exc:
        noted("warp2/train/bible.py:load_skills_from_store", exc)
    return loaded


def undescribed(scored_names) -> tuple:
    """Names something is being scored on that the bible does not describe.

    Intention: the `patch` and `breakdown` finding, made catchable. A score
    against a name with no entry is a measurement of nothing, and it should be
    visible as a gap in the bible rather than as a bad model.
    """
    return tuple(sorted({str(name) for name in (scored_names or ())} - set(SKILLS)))

