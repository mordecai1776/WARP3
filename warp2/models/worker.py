# WARP3/warp2/models/worker.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/worker.py
#  Used by   : the loop, which calls it with a unit of work and its context.
#  Uses      : warp2/models/fleet.py, warp2/gate/contracts.py (what the model
#              is TOLD is what it will be judged by), warp2/settings.py; a `rank`
#              handed in by warp2/work/loop.py (the gate_accepts action model);
#              a PartsBuilder (warp2/parts/) and a ReliableSize
#              (warp2/parts/reliable_size.py) handed in by warp2/models/roster.py;
#              warp2/work/patch.py (merged_into — parts folded into their file);
#              a Giver (warp2/given/giver.py) handed in by warp2/work/loop.py,
#              and warp2/given/parts.py (the skill parts it may hold, and the
#              sub-task a unit is).
#  Description:
#    The worker. Chooses a model by weight, builds the one thing that model
#    sees — cut to the window the roster says it has — reads back the files it
#    proposed, and escalates once, only when escalating plausibly helps.
#  User intention (Andrew, 2026-08-17):
#    "what the model sees is a lign of pure intention without the gruff of
#    lauange." The prompt is the obligations and the context, and nothing else.
# ============================================================================
from __future__ import annotations

import re

from warp2.gate.contracts import contract_for, obligations
from warp2.given.parts import CODING_RULES, CONNECTION_WEB, RULE_HINT, SKILL_LINE, TEST_RULES, key_of
from warp2.settings import number
from warp2.record.swallowed import noted

# How many files one answer may propose. A model that returns eleven files has
# not understood the unit of work, and taking them all would put a burst
# through the gate that nothing asked for.
MAX_FILES = number("WARP3_WORKER_MAX_FILES", 3, minimum=1)

# The complaints that are worth a second model. Everything else is not: the
# repair-rate measurements put name errors near 77% and syntax near 66%, but
# logical mistakes at 45%, and a file that does not realise its intention at
# all is a different model's problem or nobody's.
WORTH_ESCALATING = ("SyntaxError", "does not define", "no test_ functions",
                    "import the artifact module", "wildcard")

# Intention (BUILD_LOG, 2026-11-04): AN ANSWER THAT CHANGES NOTHING IS NO ANSWER.
# A model that hands back the very file that was already refused has not
# answered, the same as a model that returned no file - and no file already
# goes to the second model. MEASURED 2026-10-28..11-04: 6 writes refused as
# byte-identical, and none of them was sent on, because this words list is
# the only other way to the second rung. These are the gate's own words
# (warp2/gate/checks.py, _changes_something).
NOTHING_CHANGED = "byte-identical to the file that was refused"

_FENCE = re.compile(r"```(?:[a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)
_PATH = re.compile(r"(?m)^\s*(?:#|//)\s*(?:file|path)\s*:\s*(\S+)\s*$")

# An opening fence with no closing one — a truncated answer, which is the
# ordinary shape of a small model running out of room mid-file.
_OPEN_FENCE = re.compile(r"```[a-zA-Z0-9_+-]*[ \t]*\r?\n")

# How a line of python can begin at the top level of a file. Used only to find
# where the code in a prose-wrapped answer STARTS; whether the result is really
# python is decided by trying to compile it, never by this list.
_STARTS = ("import ", "from ", "def ", "class ", "@", "#", '"""', "'''",
           "if __name__")

# How many starts, and how many ends, to try when carving code out of prose.
# Bounded because this runs on every answer and the product of the two is the
# cost: 8 x 40 compiles of a small file is tens of milliseconds against a model
# call measured at 598 seconds on the run this was written for.
_TRIES = 8
_TAIL_TRIES = 40


class Worker:
    """One unit of work, done by a model, and read back into files.

    Intention: this is the thing the loop calls, and it is deliberately thin.
    It does not decide whether the work was good — the gate does. It does not
    write anything — the gateway does. It does not close anything — the check
    does. What it owns is the prompt and the reading of the answer, and those
    are the two places a model's output turns into something the rest of the
    system can be strict about.
    """

    def __init__(self, fleet, gate=None) -> None:
        """Intention: keep the fleet and gate; the optional helpers the roster hands in start as None."""
        self.fleet = fleet
        self.gate = gate
        # Intention: THE BIGGER THING USES THE SMALLER THING (Andrew,
        # 2026-09-18). The loop may hand in a ranking from its gate_accepts
        # action model: given the kind, the target and who is eligible, the
        # name likeliest to be accepted, or "" when it has not earned a say.
        self.rank = None
        # Intention: SMALLER PARTS FIRST (Andrew, 2026-09-18). When the roster
        # hands in a PartsBuilder, a new file is built part by part — code
        # for what code knows, a model for one function at a time — and the
        # whole-file ask below is only the fall-back.
        self.parts = None
        # Intention: HOW BIG AN ANSWER EACH MODEL HAS PROVEN IT CAN WRITE
        # (Andrew, 2026-09-23). The roster hands in a ReliableSize
        # (warp2/parts/reliable_size.py). A file bigger than that is asked for
        # in parts; None keeps the whole-file ask exactly as before.
        self.sizes = None
        # Intention: THE CONNECTION WEB (Andrew, 2026-09-23: "a connection web
        # that goes with the part it is working on to tell it what other parts
        # interact with it"). The roster hands in a PartWeb
        # (warp2/parts/web.py); None shows no web.
        self.web = None
        # Intention: BLAME THAT LANDS ON THE PART (warp2/parts/blame.py) —
        # every answer judged is counted part by part. None counts nothing.
        self.blame = None
        # Intention: WHAT THE MODEL IS GIVEN WITH ITS WORK, CHOSEN AND
        # MEASURED (Andrew, 2026-11-14: skills that a model has taken in, or
        # that hurt it, must not keep being given). The loop hands in a Giver
        # (warp2/given/giver.py): each skill part of the prompt is given or
        # held for each try, and how the try went teaches it. None gives
        # everything, as before.
        self.given = None

    def _web_of(self, item: dict, sliced: dict) -> dict:
        """Intention: the web of the part this unit is about, when it is a part of a file that exists; {} otherwise."""
        context = sliced.get("context") or {}
        previous = str(context.get("previous") or "")
        target = str(item.get("target") or item.get("item") or "")
        place = target.split("::", 1)[1] if "::" in target else str(context.get("split_part") or "")
        if self.web is None or not previous or not place:
            return {}
        try:
            return self.web.of(previous, self._target_file(item, sliced), place)
        except Exception:
            return {}

    def _answer_room(self, name: str) -> int:
        """Intention: the proven answer size for this model, or 0 when nothing measures it."""
        if self.sizes is None or not name:
            return 0
        try:
            return int(self.sizes.chars(name))
        except Exception:
            return 0

    @staticmethod
    def _in_its_parts(kind: str, sliced: dict, room: int) -> bool:
        """Whether the file is bigger than this model can write back, so only its parts are asked for.

        Intention: THE LIMIT IS THE MODEL'S, AND IT IS MEASURED. Seen 2026-09-23:
        projects/single_point_of_truth/spot/expressible.py, 68,841 characters,
        asked back whole sixteen times in two days; each answer was the file's
        opening comment cut off before any code, refused for dropping every
        name. No model on the card can write that file in one answer. It can
        write the function that changes.
        """
        previous = str((sliced.get("context") or {}).get("previous") or "")
        # Intention: a split is always answered in parts — the part and the new ones beside it.
        if kind == "split" and previous:
            return True
        return bool(room and previous and kind in ("connect", "revise", "build", "update", "update_test")
                    and len(previous) > room)

    def __call__(self, item: dict, sliced: dict) -> dict:
        """Intention: lets the worker be called like a function; same as do()."""
        return self.do(item, sliced)

    def _smaller_says(self, kind: str, target: str, first: str) -> str:
        """The action model's pick among this turn's eligible models, or the fleet's.

        Intention: it only chooses among who the fleet already lets try this
        turn, so the fleet's turns for learners still happen — the small model
        never shuts a door the fleet keeps open.
        """
        if self.rank is None or not first:
            return first
        try:
            picked = self.rank(kind, target, self.fleet.eligible(kind))
        except Exception:
            return first
        return picked or first

    def do(self, item: dict, sliced: dict) -> dict:
        """Ask, read, and if the gate refuses it, ask one other model.

        Intention: TWO RUNGS AND A REASON FOR THE SECOND. The 2026 cascade work
        found longer cascades gave no meaningful gain over a pair, and the
        second rung is only climbed when the complaint is of a kind another
        attempt plausibly fixes.
        """
        kind = str(item.get("kind") or "")
        target = str(item.get("target") or item.get("item") or "")
        expected_path = self._target_file(item, sliced)

        # Intention: THE MODEL IS CHOSEN BEFORE THE PROMPT IS WRITTEN, because
        # how much prompt there is room for is a property of the model. This
        # built the prompt first and handed the same one to whoever was picked,
        # so the roster's `context_budget` could not have been honoured even if
        # anything had read it. The second rung gets its own prompt for the
        # same reason — the two models need not have the same window.
        first = self.fleet.choose(kind, stream=str(item.get("item") or ""))
        first = self._smaller_says(kind, target, first)
        # Intention: AND THE ONE THAT HAS ALREADY HAD ITS ROUNDS DOES NOT GET
        # ANOTHER. Andrew, 2026-09-11: the task should be trained on and tried
        # again "until a set amount of times has been met and it changes
        # models". The unit carries the name of the model whose rounds are
        # spent - see warp2/train/repair.py - and the fleet's own weighting
        # would happily pick it again, because being refused three times on
        # ONE unit barely moves a standing built from every unit.
        #
        # A tree with only one model that can do this kind keeps it. There is
        # nothing to change to, and refusing to work would be a worse answer
        # than trying again.
        spent = str((sliced.get("context") or {}).get("instead_of") or "").strip()
        if spent and first == spent:
            first = self.fleet.second(kind, after=spent) or first
        if not first:
            return {"model": "", "files": {}, "said": "no model can do this kind of work"}

        attempt, fell = self._in_parts(first, item, sliced, expected_path)
        if attempt is None:
            room = self._answer_room(first)
            parts = self._in_its_parts(kind, sliced, room)
            chose = []
            prompt = self.prompt(item, sliced, room=self.fleet.room_for_prompt(first), parts_only=parts,
                                 name=first, chose=chose)
            attempt = self._attempt(first, kind, prompt, expected_path=expected_path, sliced=sliced,
                                    parts_only=parts)
            attempt["answer_room"] = room
            attempt["given"] = chose
            if fell:
                attempt["parts_fell"] = fell
        accepted = bool(attempt["files"]) and self._acceptable(kind, attempt, sliced)
        self._told(attempt, accepted)
        if accepted:
            return attempt

        if not self._worth_escalating(attempt):
            return attempt
        second = self.fleet.second(kind, after=first)
        if not second:
            return attempt
        room = self._answer_room(second)
        parts = self._in_its_parts(kind, sliced, room)
        chose_again = []
        again = self._attempt(second, kind,
                               self.prompt(item, sliced,
                                           room=self.fleet.room_for_prompt(second),
                                           parts_only=parts, name=second, chose=chose_again),
                               refused=attempt.get("issues", ()),
                               expected_path=expected_path, sliced=sliced, parts_only=parts)
        again["answer_room"] = room
        again["given"] = chose_again
        again["escalated_from"] = first
        # Intention: WHAT THE FIRST RUNG DID STAYS ON THE RECORD. Only one
        # attempt is returned, so how the first model's file-in-parts went —
        # which part failed, and why — was lost whenever the second model's
        # answer won (seen watching the 2026-09-18 run).
        again["first"] = {key: attempt[key] for key in ("model", "said", "issues", "parts", "parts_fell")
                          if attempt.get(key)}
        if not again["files"]:
            self._told(again, False)
            return attempt
        # Intention: THE SECOND RUNG IS JUDGED TOO. It was not, and three
        # things followed from that. The escalated answer went to the door
        # unjudged — the one attempt most likely to be wrong skipped the check
        # the first one got. `_attempt` always returns `issues: []`, so the
        # record said the worker found nothing wrong when it had never looked:
        # MEASURED on the 2026-09-05 live run, `work:test:project:behemoth_eye`
        # journalled `issues=[]` and the door then refused those exact bytes
        # for two unmet obligations. And the fleet never learned how the second
        # model did, because `_acceptable` is what records the trial — so the
        # rung that exists to rescue hard work was invisible to the weighting
        # that chooses who gets it.
        self._acceptable(kind, again, sliced)
        self._told(again, not again.get("issues"))
        # Intention: AND THE BETTER ANSWER WINS, which is what "escalate only
        # when it plausibly helps" has to mean once both are measured. A tie
        # goes to the first: it was chosen by weight, and a second model that
        # merely matches it has not earned the swap.
        if len(again.get("issues") or ()) < len(attempt.get("issues") or ()):
            return again
        return attempt

    def _in_parts(self, first: str, item: dict, sliced: dict, path: str) -> tuple:
        """(the file built in parts, "") — or (None, why) to ask for it whole.

        Intention: the fall-back is the whole-file ask, and the reason the
        parts way fell is carried on that attempt so it is journalled, never
        swallowed. `why` is "" when the parts way simply does not apply.
        """
        kind = str(item.get("kind") or "")
        if self.parts is None or not self.parts.can_build(kind, path, sliced.get("context") or {}):
            return None, ""
        try:
            built = self.parts.build(self, item, sliced, path, first)
        except Exception as exc:
            return None, f"{type(exc).__name__}: {exc}"
        if built is not None and not built["files"]:
            # Intention: a part no model could write is a refusal like any
            # other, so the fleet's standing hears about it.
            self.fleet.record(first, kind, answered=True, accepted=False,
                              seconds=built.get("seconds", 0.0))
        return built, "" if built is not None else "no outline to build from"

    @staticmethod
    def _target_file(item, sliced):
        """Intention: the file path a work item should write, worked out from its kind and target; "" when unknown."""
        from pathlib import PurePosixPath
        kind = str(item.get("kind") or "")
        target = str(item.get("target") or item.get("item") or "")
        if kind == "practice":
            skill_name = target.split(":", 1)[1] if target.startswith("skill:") else target
            return f"state/practice/{skill_name}.py"
        source = str((sliced.get("context") or {}).get("artifact_path") or target).split("::", 1)[0]
        if source.endswith(".py"):
            part = PurePosixPath(source)
            if kind in ("test", "design_test"):
                home = "/".join(part.parts[:2]) if source.startswith("projects/") else "projects/warp2_checks"
                return f"{home}/tests/test_{part.stem}.py"
            return source
        if target.startswith("project:"):
            project = target.split(":", 1)[1]
            if kind in ("test", "design_test"):
                return f"projects/{project}/tests/test_001.py"
            return f"projects/{project}/src/{project}.py"
        return ""

    # -- the one thing the model sees ---------------------------------------

    def prompt(self, item: dict, sliced: dict, room: int = 0, parts_only: bool = False,
               name: str = "", chose: list | None = None) -> str:
        """The obligations, the context, and the thing to do. In that order.

        `room` is how many characters this model said it can be given — see
        `Fleet.room_for_prompt`. 0 means it declared nothing and nothing is
        imposed. `name` is the model it is for and `chose` gathers what was
        chosen to give it (warp2/given/); without them every part is given.

        Intention: EVERY LINE HERE IS A LINE THAT WILL BE MECHANICALLY CHECKED.
        No preamble, no courtesy, no explanation of why — the justification
        lives in the files a person reads, and the model gets the obligation.
        The obligations come from the same object that will judge them, so the
        two cannot be about different things.
        """
        kind = str(item.get("kind") or "")
        expected_path = self._target_file(item, sliced)

        # Intention: SURGICAL AST REVISION FOR LOCAL MODELS.
        # When revising a file where a specific function failed a test, ask only
        # for that function so a local model does not run out of context/output tokens
        # rewriting hundreds of lines of working code.
        if kind == "revise":
            from warp2.work.patch import is_patchable, failing_function, extract_function
            context = sliced.get("context") or {}
            previous = str(context.get("previous") or "")
            traceback_str = str(context.get("last_traceback") or "")
            if previous and traceback_str and is_patchable(previous, traceback_str, expected_path):
                fn_name = failing_function(previous, traceback_str, expected_path)
                fn_code = extract_function(previous, fn_name) if fn_name else None
                if fn_name and fn_code:
                    lines = [
                        f"repair failing function `{fn_name}` in {expected_path}:",
                        "",
                        f"target file: {expected_path}",
                        "",
                        "traceback / error:",
                        traceback_str[:2000],
                        "",
                        f"current function `{fn_name}`:",
                        "```python",
                        fn_code,
                        "```",
                        "",
                        "rules: write only the corrected function implementation in one fenced python block.",
                        f"preserve the function name `{fn_name.split('.')[-1]}` and its signature.",
                        "",
                        "answer with the replacement function, in one fenced block, with its path on the first line as a comment:",
                        f"# path: {expected_path or '<path>'}",
                    ]
                    return "\n".join(lines)

        if parts_only:
            sliced = self._folded(item, sliced, room)
        lines = self.head(item, sliced, room, name=name, chose=chose)
        # Intention (Andrew, 2026-11-14; warp2/given/parts.py): the general
        # rules are skill text, so each is given or held for this model.
        rules = []
        coding = ("rules: write clean, executable Python code with standard imports and assertions; "
                  "do not make top-level function calls (like sys.path.append) or import imaginary packages.")
        if self._gives(item, CODING_RULES, coding, name, room, chose):
            rules.append(coding)
        if kind in ("test", "design_test"):
            testing = "use standalone test functions: `def test_...(): assert ...` or a standard `class Test...(unittest.TestCase):`."
            if self._gives(item, TEST_RULES, testing, name, room, chose):
                rules.append(testing)
        # Intention: A FILE TOO BIG TO WRITE BACK IS ANSWERED IN ITS PARTS
        # (see `_in_its_parts`). Only what changes is written; every part left
        # out stays exactly as it is, so nothing can be dropped by leaving it
        # out, and a part is placed by the name it already has in the file.
        answer = ("answer with ONLY the functions, methods and classes you change or add, each one "
                  "complete, in one fenced block, with the file's path on the first line as a comment; "
                  "do not repeat the file's header or anything you leave unchanged — it stays as it is:"
                  if parts_only else
                  "answer with the complete file, in one fenced block, with its path on the first line as a comment:")
        lines += rules + [
            "",
            answer,
            f"# path: {expected_path or '<path>'}",
        ]
        return "\n".join(lines)

    def _folded(self, item: dict, sliced: dict, room: int) -> dict:
        """The unit's context with the file itself in front, folded to fit (warp2/parts/fold.py).

        Intention: A MODEL ASKED FOR PARTS HAS TO SEE THE PARTS. The file goes
        first, so trimming for room takes the rest of the context before it.
        Its budget is the room left once everything else in the prompt is
        counted — measured, as `_fits` measures — or the whole file when the
        model declares no room.
        """
        from warp2.parts.fold import Fold
        context = sliced.get("context") or {}
        previous = str(context.get("previous") or "")
        if not previous:
            return sliced
        target = str(item.get("target") or item.get("item") or "")
        focus = target.split("::", 1)[1] if "::" in target else str(context.get("split_part") or "")
        web = self._web_of(item, sliced)
        linked = [p.split(".")[0] for p in web.get("uses", []) + web.get("used_by", [])]
        spent = sum(len(str(line)) + 1 for line in self.head(item, dict(sliced, text=""), room)) + 600
        budget = (room - spent) if room else len(previous)
        view = Fold(max(0, budget)).view(previous, focus=focus, linked=linked)
        text = f"the file as it is now ({self._target_file(item, sliced)}):\n```python\n{view}```"
        rest = str(sliced.get("text") or "")
        return dict(sliced, text=text + ("\n\n" + rest if rest else ""))

    @staticmethod
    def _skill_said(context: dict, gives=None) -> list:
        """For practice, the skill's intention and what its examples mean; nothing for other work.

        Intention: `gives(part, text)` says whether each line goes to this
        model (warp2/given/); None gives both, as before.
        """
        name = str(context.get("skill_name") or "")
        if not name:
            return []
        said = []
        line = f"the skill: {name} — {str(context.get('proves_intention') or '').strip()}"
        if gives is None or gives(SKILL_LINE, line):
            said.append(line)
        entry = str(context.get("entrypoint") or "")
        if entry:
            hint = (f"the examples show what {entry} does for any input: find the rule they "
                    f"follow and write that rule, not answers for these inputs alone")
            if gives is None or gives(RULE_HINT, hint):
                said.append(hint)
        return said + [""] if said else []

    def _gives(self, item: dict, part: str, text: str, name: str, room: int, chose) -> bool:
        """Whether this skill part goes into this model's prompt now.

        Intention (Andrew, 2026-11-14): always, unless a Giver is handed in
        and the prompt is for a named model; then the Giver chooses, and its
        ticket is gathered in `chose` to be told how the try went. A Giver
        that fails gives the part - the old way, never a missing rule.
        """
        if self.given is None or not name or chose is None:
            return True
        try:
            ticket = self.given.choose(key_of(item), part, name, len(text), room, item=item)
        except Exception as exc:
            noted("warp2/models/worker.py:Worker._gives", exc)
            return True
        chose.append(ticket)
        return bool(ticket["given"])

    def _told(self, attempt: dict, passed: bool) -> None:
        """How the try went, told to the Giver that chose what the model was given.

        Intention: a model that was never reached (`reached` is only set
        when the ask itself failed) saw nothing, so its choices are let go
        and nothing is counted.
        """
        chose = attempt.get("given") or []
        if self.given is None or not chose:
            return
        try:
            if "reached" in attempt:
                self.given.dropped(chose)
            else:
                self.given.saw(chose, bool(passed))
        except Exception as exc:
            noted("warp2/models/worker.py:Worker._told", exc)

    def head(self, item: dict, sliced: dict, room: int = 0, name: str = "", chose: list | None = None) -> list:
        """What the work is, where it goes, what binds it, and its context.

        Intention: the part of the prompt every ask about this unit shares —
        the whole file, its outline, or one of its parts — so a part is never
        asked for with less than the file would have been told. With `name`
        and `chose`, its skill parts are chosen for that model (`_gives`).
        """
        kind = str(item.get("kind") or "")
        target = str(item.get("target") or item.get("item") or "")
        told = sliced.get("obligations") or obligations(kind, sliced.get("context") or {})
        contract = contract_for(kind)
        purpose = contract.purpose if contract else "do the work"
        expected_path = self._target_file(item, sliced)
        lines = [f"{purpose}: {target}", ""]
        if expected_path:
            lines += [f"target file: {expected_path}", ""]
        if told:
            lines += ["obligations:", told, ""]
        # Intention (2026-09-25): PRACTICE SAYS WHAT THE SKILL IS. The prompt
        # named only "skill:syntax" and three examples; the model answered
        # those three inputs with a constant. The skill's own intention, and
        # that the examples are the rule for every input, are said plainly.
        lines += self._skill_said(sliced.get("context") or {},
                                  lambda part, text: self._gives(item, part, text, name, room, chose))
        # Intention: AND WHY THE LAST ATTEMPT AT THIS WAS TURNED AWAY. The
        # second rung of one `do_work` has always been told this — see
        # `_attempt` — and across passes nothing was, so every new pass started
        # the model from nothing and it made the same mistake again.
        #
        # MEASURED over the whole record 2026-09-11: 129 refused writes, 72
        # distinct (file, reason) pairs. One file refused SIXTEEN times for one
        # identical complaint. The same wording as `_attempt` uses, so the model
        # meets one sentence for one thing however it arrives.
        refused_before = str((sliced.get("context") or {}).get("last_complaint") or "").strip()
        if refused_before:
            lines += ["the last attempt at this was refused for:", refused_before, ""]
        # Intention: AND WHAT THE PART IS CONNECTED TO (warp2/parts/web.py), for
        # every unit about one part of a file that exists.
        web = self.web.says(self._web_of(item, sliced)) if self.web is not None else ""
        if web and self._gives(item, CONNECTION_WEB, web, name, room, chose):
            lines += [web, ""]
        # Intention: A SPLIT (warp2/work/sources.py `parts_to_split`) says how
        # small the parts must be — the size a model has proven it can write.
        split_to = int((sliced.get("context") or {}).get("split_to") or 0)
        if split_to:
            part = str((sliced.get("context") or {}).get("split_part") or "")
            lines += [f"split `{part}` into smaller functions, each under {split_to} characters: keep "
                      f"`{part.split('.')[-1]}` with its name and signature, and have it call the new ones", ""]
        # Intention: WHAT AN UPDATE IS FOR (warp2/gate/owed.py) — the one rule
        # this file was made before and does not meet yet, in the gate's words.
        owed = str((sliced.get("context") or {}).get("owed_said") or "").strip()
        if owed:
            lines += ["this file was made before a rule it does not meet yet — meet it:", owed, ""]
        where = ", ".join(contract.may_write) if contract and contract.may_write else ""
        if where:
            lines += [f"write only into: {where}", ""]
        if sliced.get("text"):
            lines += [self._fits(str(sliced["text"]), room, lines), ""]
        return lines

    # Intention: THE CONTEXT IS THE ONLY PART THAT MAY BE CUT, and cutting it
    # is SAID. The obligations, the rules and the line telling the model how to
    # answer are what make the reply usable — a prompt trimmed from the end is
    # a prompt with no instruction in it. So the room left after everything
    # else is what the context gets, the head is kept because that is the end
    # `build_context` ranks first, and the prompt itself carries a line saying
    # how much was dropped. Nothing is lost silently: the prompt is journalled.
    @staticmethod
    def _fits(text: str, room: int, rest: list) -> str:
        if room <= 0:
            return text
        # Intention: everything already in `lines`, plus the rules and the
        # answer instruction still to come. Measured rather than guessed at,
        # with a margin for the parts this does not hold yet.
        spent = sum(len(str(line)) + 1 for line in rest) + 600
        allowed = room - spent
        if allowed <= 0 or len(text) <= allowed:
            return text if allowed > 0 else ""
        note = (f"\n\n[context trimmed to fit this model: {allowed} of "
                f"{len(text)} characters kept]")
        return text[:max(0, allowed - len(note))] + note

    # -- reading the answer -------------------------------------------------

    def files(self, answer: str, expected_path: str = "") -> dict:
        """The files a model proposed, read out of whatever it wrapped them in.

        Intention: ONE SHAPE, STATED IN THE PROMPT, AND STILL READ FORGIVINGLY.
        A model that returns a bare file, markdown-wrapped file, or puts the path
        inside or outside fences is parsed cleanly without leaving backtick tokens
        or syntax defects in the generated body. When a model omits the path
        header, the known expected_path is used so valid code is not thrown away.
        """
        found = {}
        raw = str(answer or "").strip()
        blocks = _FENCE.findall(raw)
        if not blocks and raw:
            blocks = [_unfenced(raw)]
        for block in blocks[:int(MAX_FILES)]:
            named = _PATH.search(block)
            if not named:
                named = _PATH.search(raw)
            path = named.group(1).strip().strip("`\"'()[]") if named else expected_path
            if not path:
                continue
            body = _PATH.sub("", block, count=1)
            body = re.sub(r"^```[a-zA-Z0-9_+-]*\s*", "", body.strip())
            body = re.sub(r"\s*```$", "", body).strip()
            # Intention: THE FILE IS PYTHON OR IT IS NOT A FILE. Carving is
            # done here, once, on the way out of the reading — the gate must
            # judge what the model wrote, not what the reading did to it.
            if path.endswith(".py"):
                body = _the_python_in(body)
            if path and body.strip():
                found[path] = body.strip() + "\n"
        return found

    # -- the plumbing -------------------------------------------------------

    def _attempt(self, name: str, kind: str, prompt: str, refused=(), expected_path: str = "",
                 sliced: dict | None = None, parts_only: bool = False) -> dict:
        """Intention: one ask of one model, and what came back.

        Adds the last refusals to the prompt, asks, pulls the files out of the
        answer, records the outcome in the fleet, and returns a result dict.
        """
        import time
        if refused:
            # Intention: the previous complaints go in whole. Every unmet
            # obligation at once was the lesson that cost WARP 23 identical
            # refusals over ten days; handing on only the first would rebuild
            # that defect one level up.
            prompt = (prompt + "\n\nthe last attempt was refused for:\n"
                      + "\n".join(f"- {issue}" for issue in refused))
        started = time.monotonic()
        try:
            answer = self.fleet.ask(name, prompt)
        except Exception as exc:
            self.fleet.record(name, kind, answered=False, accepted=None)
            # Intention: `reached` False is a model server that was not there
            # — the loop leaves the unit open rather than charging it.
            # Intention: a failed ask has an issue even when the server was reached;
            # keeping it only in said made a CUDA failure look like an issue-free result.
            reason = f"{type(exc).__name__}: {exc}"
            return {"model": name, "files": {}, "said": reason,
                    "issues": [reason], "seconds": round(time.monotonic() - started, 3),
                    "reached": bool(getattr(exc, "reached", True))}
        seconds = round(time.monotonic() - started, 3)
        files = self.files(answer or "", expected_path=expected_path)
        if not files:
            self.fleet.record(name, kind, answered=False, accepted=None, seconds=seconds)
            return {"model": name, "files": {}, "seconds": seconds,
                    "said": "the answer contained no file with a path", "issues": []}

        # Intention: SURGICAL SPLICING FOR REVISIONS.
        # If the model returned only a patched function for a revise item,
        # splice it back into the original file so the complete module
        # preserves all other functions, imports, docstrings, and comments.
        if kind == "revise" and expected_path in files and sliced:
            context = sliced.get("context") or {}
            previous = str(context.get("previous") or "")
            traceback_str = str(context.get("last_traceback") or "")
            if previous and traceback_str:
                from warp2.work.patch import is_patchable, failing_function, splice_function, _spans
                if is_patchable(previous, traceback_str, expected_path):
                    fn_name = failing_function(previous, traceback_str, expected_path)
                    cand_code = files[expected_path]
                    prev_spans = _spans(previous)
                    cand_spans = _spans(cand_code)
                    cand_clean = cand_code.strip()
                    is_only_func = (
                        len(cand_spans) < len(prev_spans) or
                        cand_clean.startswith("def ") or
                        cand_clean.startswith("async def ") or
                        cand_clean.startswith("@")
                    )
                    if fn_name in prev_spans and is_only_func:
                        try:
                            spliced = splice_function(previous, fn_name, cand_code)
                            files[expected_path] = spliced
                        except Exception as exc:
                            noted("warp2/models/worker.py:Worker._attempt", exc)

        # Intention: AND THE SAME FOR CONNECT — AND FOR A REVISION WITH NO
        # TRACEBACK TO AIM AT (#127). The splice above needs a failing
        # function to find; `connect` has none, so a short answer used to be
        # written whole and refused for dropping the names it never mentioned.
        # A candidate that is a PART of the file is folded into it here
        # (`merged_into`), and one that is a rewrite is left alone.
        if kind in ("connect", "revise", "build", "update", "update_test", "split") and expected_path in files and sliced:
            previous = str((sliced.get("context") or {}).get("previous") or "")
            if previous:
                from warp2.work.patch import merged_into
                folded = merged_into(previous, files[expected_path], part=parts_only)
                if folded:
                    files[expected_path] = folded

        return {"model": name, "files": files, "seconds": seconds, "said": "", "issues": [],
                "prompt": prompt}

    # Intention: the worker asks the gate the same question the door will ask,
    # BEFORE spending a second model on it. That is not a second gate — it is
    # the same one, consulted early, which is the whole reason it is a callable
    # object rather than something buried in the pathway.
    def _acceptable(self, kind: str, attempt: dict, sliced: dict) -> bool:
        if self.gate is None:
            return True
        issues = []
        # Intention: the gate's size watch (warp2/gate/watches.py) is told how
        # big a part this model has proven it can write. It only observes.
        context = dict(sliced.get("context") or {})
        if attempt.get("answer_room"):
            context["reliable_chars"] = int(attempt["answer_room"])
        for path, content in attempt["files"].items():
            verdict = self.gate.judge({"work_kind": kind, "target": path,
                                       "content": content,
                                       "context": context})
            issues += verdict.get("issues", [])
            if self.blame is not None and str(path).endswith(".py"):
                try:
                    self.blame.judged(path, content, verdict.get("issues", []),
                                      previous=str(context.get("previous") or ""))
                except Exception as exc:
                    noted("warp2/models/worker.py:Worker._acceptable", exc)
        attempt["issues"] = issues
        self.fleet.record(attempt["model"], kind, answered=True,
                          accepted=not issues, seconds=attempt.get("seconds", 0.0))
        return not issues

    @staticmethod
    def _worth_escalating(attempt: dict) -> bool:
        """Intention: whether a failed attempt should go to another model: no files, or an issue marked as worth it."""
        if not attempt.get("files"):
            return True
        text = " ".join(attempt.get("issues") or ())
        # Intention: an unchanged file is no file (NOTHING_CHANGED), so it goes on like no file.
        if NOTHING_CHANGED in text:
            return True
        return any(marker in text for marker in WORTH_ESCALATING)


# Intention: AN ANSWER THAT NEVER CLOSED ITS FENCE STILL CONTAINS THE FILE.
# `_FENCE` needs both fences, so a truncated answer matched nothing and the
# whole reply — greeting, restated prompt and all — was handed on as the file.
# MEASURED on the 2026-08-29..09-04 run: ten of the fifty-four refused writes
# began with the prompt's own example line, ` (e.g. # path: .../test_001.py)`,
# and were refused as "unexpected indent at line 1". The model's python was
# sitting three lines below it. Everything after the opening fence is the file;
# if there is a closing fence somewhere later, the file ends there.
def _unfenced(raw: str) -> str:
    opened = _OPEN_FENCE.search(raw)
    if opened:
        rest = raw[opened.end():]
        closed = rest.find("```")
        return rest[:closed] if closed >= 0 else rest
    clean = re.sub(r"^```[a-zA-Z0-9_+-]*\s*", "", raw)
    return re.sub(r"\s*```$", "", clean)


# Intention: THE PYTHON IN AN ANSWER, WHEN THE ANSWER IS NOT ONLY PYTHON. The
# fence is the model's own frame and is trusted first; this is what is left
# when there was no frame at all. It carves rather than guesses — the largest
# run of lines that COMPILES wins, so the decision is made by the interpreter
# and not by a list of what prose looks like. If nothing parses the body is
# returned exactly as it came: a mangled file the gate refuses out loud is
# better than a quiet one, and "the model wrote nothing usable" is a real
# result the door should get to state.
def _the_python_in(body: str) -> str:
    if _parses(body):
        return body
    kept = ""
    for candidate in _carvings(body):
        if len(candidate) > len(kept) and _parses(candidate):
            kept = candidate
    return kept or body


# Intention: every run of lines worth trying, and the caller keeps the LONGEST
# that compiles rather than the first — trimming a file more than it had to be
# is how a whole test becomes a lone `import os` that then fails the gate for
# having no test functions, which is a worse answer than the mangled original.
# A start must look like the top of a file; an end may be any line, because
# trailing prose ends wherever the model stopped writing code.
def _carvings(body: str):
    lines = body.splitlines()
    heads = [0] + [at for at, line in enumerate(lines)
                   if line.strip() and not line[:1].isspace()
                   and line.lstrip().startswith(_STARTS)]
    tails = [len(lines) - back for back in range(min(len(lines), _TAIL_TRIES))]
    for head in heads[:_TRIES]:
        for tail in tails:
            if tail <= head:
                continue
            carved = "\n".join(lines[head:tail]).strip()
            if carved:
                yield carved


# Intention: asked of the interpreter, because nothing else can answer it, and
# a body that will not compile is exactly what the gate refuses at the door.
def _parses(text: str) -> bool:
    try:
        compile(text, "<answer>", "exec")
    except (SyntaxError, ValueError):
        return False
    return True
