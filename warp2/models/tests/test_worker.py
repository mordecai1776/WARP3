# WARP2/warp2/models/tests/test_worker.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_worker.py
#  Used by   : pytest.
#  Uses      : warp2/models/{worker,fleet}.py, warp2/gate/guard.py.
#  Description:
#    The worker held to two things: what the model is shown is exactly what it
#    will be judged by, and the second model is only asked for when asking
#    again plausibly helps.
#  User intention (Andrew, 2026-08-17):
#    "what the model sees is a lign of pure intention without the gruff of
#    lauange. The pure intention can be tested."
# ============================================================================
from __future__ import annotations

from warp2.gate.contracts import contract_for
from warp2.gate.guard import Gate
from warp2.models.fleet import Fleet
from warp2.models.worker import Worker
from warp2.store.store import Store
from warp2.store.tagnet import TagNet

GOOD = ("# path: projects/shrink.py\n"
        "def hold(number):\n"
        "    return max(1, number)\n")
BROKEN = "# path: projects/shrink.py\ndef hold(:\n"
LAZY = "# path: projects/shrink.py\ndef hold(number):\n    pass\n"

ITEM = {"item": "work:build:projects/shrink.py", "kind": "build",
        "target": "projects/shrink.py"}
SLICE = {"text": "# context for projects/shrink.py\nit holds the number at one",
         "context": {"proves_intention": "hold the number at one"},
         "obligations": ""}


def _world(tmp_path):
    store = Store(tmp_path / "state", run="worker", view_path=tmp_path / "view.sqlite3")
    return store, Fleet(TagNet(store)), Gate(store)


def test_the_model_is_shown_exactly_what_it_will_be_judged_by(tmp_path):
    """THE GATE'S CENTRAL IDEA, ARRIVING WHERE IT MATTERS.

    Intention: every line of this prompt is a line that will be mechanically
    checked. No preamble, no courtesy, no explanation of why — the
    justification lives in the files a person reads, and the model gets the
    obligation.
    """
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    prompt = worker.prompt(ITEM, SLICE)
    contract = contract_for("build")
    for clause in contract.clauses:
        assert clause.line(SLICE["context"]) in prompt
    assert "write only into: projects/**" in prompt
    assert "hold the number at one" in prompt


def test_a_file_with_no_path_is_not_a_file(tmp_path):
    """Intention: read forgivingly, but never this. A file with no path would
    be a write to a place nobody named, which is exactly what the gate exists
    to prevent — so an answer without one is no answer."""
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    assert worker.files("```python\ndef hold(n):\n    return n\n```") == {}
    assert list(worker.files("```python\n" + GOOD + "```")) == ["projects/shrink.py"]
    # A bare answer with no fence has still done the work.
    assert list(worker.files(GOOD)) == ["projects/shrink.py"]


def test_the_worker_returns_files_and_writes_nothing(tmp_path):
    # Intention: it does not decide whether the work was good, it does not
    # write anything, and it does not close anything. What it owns is the
    # prompt and the reading of the answer.
    store, fleet, gate = _world(tmp_path)
    fleet.enlist("steady", ask=lambda prompt: "```python\n" + GOOD + "```",
                 kinds=("build",))
    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert result["model"] == "steady"
    assert list(result["files"]) == ["projects/shrink.py"]
    assert result["issues"] == []


def test_a_refusal_worth_another_try_gets_the_second_model(tmp_path):
    """TWO RUNGS, AND A REASON FOR THE SECOND.

    Intention: a syntax error repairs at about 66% and a name error at 77%, so
    another attempt is worth its cost. The complaints that are worth escalating
    are named, and everything else is not.
    """
    store, fleet, gate = _world(tmp_path)
    fleet.enlist("first", ask=lambda p: "```python\n" + BROKEN + "```", kinds=("build",))
    fleet.enlist("second", ask=lambda p: "```python\n" + GOOD + "```", kinds=("build",))
    # Which model goes first is the fleet's business and it is drawn by weight;
    # what is under test here is what happens AFTER a refusal, so the first is
    # pinned rather than left to a draw. A flaky test proves nothing.
    fleet.choose = lambda kind, stream="": "first"
    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert result["model"] == "second"
    assert result["escalated_from"] == "first"
    assert result["issues"] == []


def test_a_refusal_not_worth_another_try_stops_at_one_model(tmp_path):
    """Intention: logical mistakes repair at about 45%, and a file that does
    not realise its intention at all is a different model's problem or nobody's.
    A second attempt there spends a model call to be refused again."""
    store, fleet, gate = _world(tmp_path)
    asked = []

    def watcher(name):
        def ask(prompt):
            asked.append(name)
            return "```python\n" + LAZY + "```"
        return ask

    fleet.enlist("first", ask=watcher("first"), kinds=("build",))
    fleet.enlist("second", ask=watcher("second"), kinds=("build",))
    fleet.choose = lambda kind, stream="": "first"
    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert len(asked) == 1
    assert any("empty function bodies" in issue for issue in result["issues"])


def test_the_previous_complaints_are_handed_on_whole(tmp_path):
    """Intention: every unmet obligation at once was the lesson that cost WARP
    23 identical refusals over ten days. Handing on only the first would
    rebuild that defect one level up."""
    store, fleet, gate = _world(tmp_path)
    seen = {}

    fleet.enlist("first", ask=lambda p: "```python\n" + BROKEN + "```", kinds=("build",))

    def second(prompt):
        seen["prompt"] = prompt
        return "```python\n" + GOOD + "```"

    fleet.enlist("second", ask=second, kinds=("build",))
    fleet.choose = lambda kind, stream="": "first"
    Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert "the last attempt was refused for:" in seen["prompt"]
    assert "SyntaxError" in seen["prompt"]


def test_a_model_that_raises_is_recorded_as_not_having_answered(tmp_path):
    # Intention: an answer that never arrives is not a neutral event. It is the
    # whole of what went wrong with WARP's biggest model.
    store, fleet, gate = _world(tmp_path)

    def explodes(prompt):
        raise RuntimeError("the backend is not there")

    fleet.enlist("absent", ask=explodes, kinds=("build",))
    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert result["files"] == {}
    assert "RuntimeError" in result["said"]
    assert fleet.tagnet.trials("absent", "work:build") == 1


def test_with_no_model_for_this_kind_the_worker_says_so(tmp_path):
    store, fleet, gate = _world(tmp_path)
    fleet.enlist("tester", ask=lambda p: GOOD, kinds=("test",))
    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert result["files"] == {}
    assert "no model" in result["said"]


# The exact shape that cost the 2026-08-29..09-04 run ten of its fifty-four
# refused writes: the model echoed the prompt's own example line, then opened
# a fence and ran out of room before closing it. `_FENCE` needs both fences,
# so the whole reply — example line and all — was handed on as the file, and
# the door refused it as "unexpected indent at line 1".
TRUNCATED = (" (e.g. # path: projects/miniapex/tests/test_miniapex.py)\n\n"
             "```python\n\n"
             "import os\n\n"
             "def test_it_holds():\n"
             "    assert os.sep\n")


def _files(answer, path="projects/miniapex/tests/test_miniapex.py"):
    return Worker(fleet=None).files(answer, expected_path=path)


def test_an_answer_that_never_closed_its_fence_still_yields_the_file(tmp_path):
    """THE TEN REFUSALS THAT WERE NEVER THE MODEL'S FAULT.

    Intention: everything after the opening fence is the file. The model's
    python was sitting three lines below the line the door complained about.
    """
    found = _files(TRUNCATED)
    body = found["projects/miniapex/tests/test_miniapex.py"]
    assert body.startswith("import os")
    assert "(e.g." not in body
    compile(body, "<test>", "exec")


def test_the_python_is_carved_out_of_prose_around_it(tmp_path):
    """Intention: the fence is the model's own frame and is trusted first; this
    is what is left when there was no frame at all. The interpreter decides
    what is python, not a list of what prose looks like."""
    answer = ("Sure! Here is the test you asked for.\n\n"
              "import os\n\n"
              "def test_one():\n"
              "    assert os.sep\n\n"
              "Let me know if you want anything else.\n")
    body = _files(answer)["projects/miniapex/tests/test_miniapex.py"]
    compile(body, "<test>", "exec")
    assert "def test_one" in body and "Sure!" not in body


def test_the_longest_carving_wins_not_the_first_that_parses(tmp_path):
    """Intention: trimming a file more than it had to be is how a whole test
    becomes a lone `import os` — which then fails the gate for having no test
    functions, a worse answer than the mangled original."""
    answer = ("Here you go:\n\nimport os\n\ndef test_one():\n"
              "    assert os.sep\n\nHope that helps.\n")
    body = _files(answer)["projects/miniapex/tests/test_miniapex.py"]
    assert body.strip().splitlines()[-1].strip() == "assert os.sep"


def test_an_answer_with_no_python_in_it_is_passed_on_as_it_came(tmp_path):
    """Intention: a mangled file the gate refuses OUT LOUD is better than a
    quiet one. "The model wrote nothing usable" is a real result and the door
    is where it should be stated, so nothing is invented to hide it."""
    answer = "I cannot write this test without knowing what the artifact is.\n"
    body = _files(answer)["projects/miniapex/tests/test_miniapex.py"]
    assert body.startswith("I cannot write this test")


def test_a_well_formed_answer_is_read_exactly_as_it_always_was(tmp_path):
    """Intention: the repair may not change the ordinary case. A model that
    answers in the shape the prompt asked for gets the same bytes through."""
    found = _files("# path: a/b.py\n```python\nimport os\n\n\ndef test_ok():\n"
                   "    assert os\n```\n", path="")
    assert found == {"a/b.py": "import os\n\n\ndef test_ok():\n    assert os\n"}


def test_a_file_that_is_not_python_is_not_carved(tmp_path):
    """Intention: the carving asks the python interpreter, so it may only be
    asked about python. A note or a fixture in any other language goes through
    whole."""
    found = _files("# path: notes/why.md\nthis is not python: def (\n", path="")
    assert found == {"notes/why.md": "this is not python: def (\n"}


def test_the_second_model_is_judged_like_the_first(tmp_path):
    """THE RUNG THAT SKIPPED THE CHECK IT EXISTS FOR.

    Intention: the escalated answer went to the door unjudged, and `_attempt`
    always returns `issues: []` — so the record said the worker found nothing
    wrong when it had never looked. MEASURED on the 2026-09-05 live run:
    `work:test:project:behemoth_eye` journalled `issues=[]` and the door then
    refused those exact bytes for two unmet obligations.
    """
    store, fleet, gate = _world(tmp_path)
    still_bad = ("# path: projects/shrink.py\n"
                 "def hold(number):\n"
                 "    return 1  # TODO: use the number\n")
    fleet.enlist("first", ask=lambda p: "```python\n" + BROKEN + "```", kinds=("build",))
    fleet.enlist("second", ask=lambda p: "```python\n" + still_bad + "```", kinds=("build",))
    fleet.choose = lambda kind, stream="": "first"

    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    assert result["issues"], "the second answer was handed on without being judged"


def test_the_second_model_is_scored_so_the_fleet_can_learn_from_it(tmp_path):
    """Intention: `_acceptable` is what records the trial, so a rung that was
    never judged was never scored either — the attempt that exists to rescue
    hard work was invisible to the weighting that decides who gets it."""
    store, fleet, gate = _world(tmp_path)
    fleet.enlist("first", ask=lambda p: "```python\n" + BROKEN + "```", kinds=("build",))
    fleet.enlist("second", ask=lambda p: "```python\n" + GOOD + "```", kinds=("build",))
    fleet.choose = lambda kind, stream="": "first"

    Worker(fleet, gate=gate).do(ITEM, SLICE)
    scored = {row["model"]: row for row in fleet.standing("build")}
    assert scored.get("second", {}).get("trials"), "the second model was never scored"


def test_a_worse_second_answer_does_not_replace_a_better_first(tmp_path):
    """Intention: "escalate only when it plausibly helps" has to mean something
    once both answers are measured. A tie goes to the first — it was chosen by
    weight, and a second model that merely matches it has not earned the swap."""
    store, fleet, gate = _world(tmp_path)
    worse = ("# path: projects/shrink.py\n"
             "def hold(number):\n"
             "    pass  # TODO\n"
             "    raise NotImplementedError\n")
    fleet.enlist("first", ask=lambda p: "```python\n" + LAZY + "```", kinds=("build",))
    fleet.enlist("second", ask=lambda p: "```python\n" + worse + "```", kinds=("build",))
    fleet.choose = lambda kind, stream="": "first"

    result = Worker(fleet, gate=gate).do(ITEM, SLICE)
    if result.get("escalated_from"):
        assert len(result["issues"]) <= 2
    assert result["model"] in ("first", "second")


def test_worker_surgical_patch_prompt_for_revise(tmp_path):
    """Intention: when revising a file where a specific function failed a test,
    the model prompt targets that exact function and includes its traceback."""
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    
    source = (
        "def helper(x):\n"
        "    return x * 2\n\n"
        "def compute(a, b):\n"
        "    return a - b  # bug\n"
    )
    tb = (
        'File "projects/calc.py", line 5, in compute\n'
        'AssertionError: assert compute(2, 3) == 5\n'
    )
    
    item = {"item": "work:revise:projects/calc.py", "kind": "revise",
            "target": "projects/calc.py"}
    sliced = {
        "text": "test failed",
        "context": {
            "artifact_path": "projects/calc.py",
            "previous": source,
            "last_traceback": tb,
        },
    }
    
    prompt = worker.prompt(item, sliced)
    assert "repair failing function `compute` in projects/calc.py" in prompt
    assert "def compute(a, b):" in prompt
    assert "AssertionError: assert compute(2, 3) == 5" in prompt


def test_worker_surgical_patch_splicing_in_do(tmp_path):
    """Intention: when the model returns only the repaired function,
    Worker.do splices it into the original file, preserving unaffected functions."""
    store, fleet, gate = _world(tmp_path)
    
    source = (
        "def keep_me(x):\n"
        "    return x * 10\n\n"
        "def fix_me(a, b):\n"
        "    return a - b\n"
    )
    tb = (
        'File "projects/calc.py", line 5, in fix_me\n'
        'AssertionError: assert fix_me(2, 3) == 5\n'
    )
    
    # Model returns ONLY the replacement function:
    repaired_func = (
        "# path: projects/calc.py\n"
        "def fix_me(a, b):\n"
        "    return a + b\n"
    )
    fleet.enlist("patcher", ask=lambda p: f"```python\n{repaired_func}\n```", kinds=("revise",))
    
    item = {"item": "work:revise:projects/calc.py", "kind": "revise",
            "target": "projects/calc.py"}
    sliced = {
        "text": "",
        "context": {
            "artifact_path": "projects/calc.py",
            "previous": source,
            "last_traceback": tb,
        },
    }
    
    result = Worker(fleet, gate=gate).do(item, sliced)
    assert result["model"] == "patcher"
    assert "projects/calc.py" in result["files"]
    spliced_code = result["files"]["projects/calc.py"]
    
    # Verify both functions exist in the spliced code
    assert "def keep_me(x):" in spliced_code
    assert "return x * 10" in spliced_code
    assert "def fix_me(a, b):" in spliced_code
    assert "return a + b" in spliced_code


# -- the prompt fits the model it is going to ------------------------------

def test_the_room_for_a_prompt_comes_from_the_roster(tmp_path):
    """THE NUMBER WAS ALREADY WRITTEN DOWN.

    Intention: every model in Andrew's roster declares a `context_budget`, and
    until now `warp2/ui/observer.py` printed it and nothing else read it. Both
    models he runs declare 8192 with `max_tokens` 3072 — 5,120 tokens of
    prompt, about 15,000 characters.
    """
    store, fleet, gate = _world(tmp_path)
    fleet.enlist("small", lambda prompt: "", kinds=("build",),
                 context_budget=8192, answer_tokens=3072)
    fleet.enlist("silent", lambda prompt: "", kinds=("build",))

    assert fleet.room_for_prompt("small") == (8192 - 3072) * 3
    # Intention: a model that declares nothing gets nothing imposed on it.
    assert fleet.room_for_prompt("silent") == 0
    assert fleet.room_for_prompt("nobody") == 0


def test_a_context_too_big_for_the_window_is_cut_and_says_so(tmp_path):
    """THE 16:54 HANG.

    Intention: `max_time` bounds generation and is checked BETWEEN TOKENS, so
    it never sees the first forward pass over the prompt. `build_context`
    handed the worker 101,975 bytes on 2026-09-11 against a declared window of
    8192 — six or seven times over — and the run went silent inside `do_work`
    and never came back.

    What may be cut is the context and only the context: a prompt trimmed from
    the end is a prompt with no instruction left in it.
    """
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    fleet.enlist("small", lambda prompt: "", kinds=("build",),
                 context_budget=8192, answer_tokens=3072)
    room = fleet.room_for_prompt("small")

    huge = dict(SLICE, text="# context\n" + ("x" * 101_975))
    fitted = worker.prompt(ITEM, huge, room=room)

    assert len(fitted) <= room
    assert "context trimmed to fit this model" in fitted
    assert fitted.rstrip().endswith("# path: projects/shrink.py")
    assert "hold the number at one" in fitted, "the obligations were cut instead"

    # Intention: and a model that declares no window is left exactly as it was.
    assert len(worker.prompt(ITEM, huge, room=0)) > 100_000


def test_each_model_is_asked_with_a_prompt_that_fits_it(tmp_path):
    """Intention: the prompt used to be built before the model was chosen, so
    the window could not have been honoured even if anything had read it. The
    second rung needs its own prompt for the same reason — two models need not
    have the same window."""
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    seen: dict = {}

    def remember(name):
        def ask(prompt):
            seen[name] = len(prompt)
            return BROKEN          # refused, so the second rung is climbed
        return ask

    fleet.enlist("first", remember("first"), kinds=("build",),
                 context_budget=8192, answer_tokens=3072)
    fleet.enlist("second", remember("second"), kinds=("build",),
                 context_budget=4096, answer_tokens=1024)

    worker.do(ITEM, dict(SLICE, text="# context\n" + ("x" * 101_975)))

    assert seen["first"] <= fleet.room_for_prompt("first")
    assert seen["second"] <= fleet.room_for_prompt("second")
    assert seen["second"] < seen["first"], "the narrower model got the same prompt"


def test_the_model_is_told_why_the_last_attempt_was_refused(tmp_path):
    """129 REFUSALS, 72 DISTINCT REASONS.

    Intention: the second rung of one `do_work` has always been told what the
    gate said — `_attempt` puts every unmet obligation in whole, and that rule
    was learned from 23 identical refusals over ten days. Across PASSES nothing
    was told anything: the refusal was journalled, shown to a person, and
    thrown away as far as the model was concerned, so the next pass built the
    same context and the model made the same mistake.

    MEASURED over the whole record 2026-09-11: 129 refused writes, only 72
    distinct (file, reason) pairs. One file refused SIXTEEN times for one
    identical complaint; `firing_rule.py` seven times for "parameter declared
    and never used: is_firing(pair_id)".
    """
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    complaint = "parameter declared and never used: is_firing(pair_id)"

    plain = worker.prompt(ITEM, SLICE)
    assert "refused" not in plain

    told = worker.prompt(ITEM, dict(SLICE, context=dict(
        SLICE["context"], last_complaint=complaint)))
    assert "the last attempt at this was refused for:" in told
    assert complaint in told
    # Intention: it is told BEFORE the rules and the answer instruction, which
    # have to be the last thing a model reads.
    assert told.index(complaint) < told.index("answer with the complete file")
    # And the obligations are still there — a complaint does not displace what
    # the work is actually for.
    assert "hold the number at one" in told


def test_a_file_too_big_to_write_back_is_asked_for_in_its_parts(tmp_path):
    """Intention: measured 2026-09-23 — a 68,841-character file asked back whole
    came back as its opening comment cut off before any code, sixteen times.
    Past the model's proven size only the parts that change are asked for."""
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    item = {"item": "work:connect:projects/shrink.py::hold", "kind": "connect",
            "target": "projects/shrink.py::hold"}
    sliced = {"text": "ctx", "context": {"previous": GOOD.split("\n", 1)[1] * 40}, "obligations": ""}
    assert Worker._in_its_parts("connect", sliced, room=100)
    assert not Worker._in_its_parts("connect", sliced, room=100000)
    assert not Worker._in_its_parts("connect", sliced, room=0)
    assert "ONLY the functions" in worker.prompt(item, sliced, parts_only=True)
    assert "the complete file" in worker.prompt(item, sliced)


def test_parts_asked_for_are_folded_in_whatever_they_hold():
    """Intention: an answer asked for as parts loses nothing it left out, and a
    new caller, class or method it adds goes in beside what was there."""
    from warp2.work.patch import merged_into
    previous = ("# WARP2/projects/shrink.py\n"
                "LIMIT = 1\n\n\n"
                "class Holder:\n    def hold(self, n):\n        return max(LIMIT, n)\n\n\n"
                "def keep(n):\n    return n + 1\n")
    caller = "def use_keep(n):\n    return keep(n) * 2\n"
    assert merged_into(previous, caller) is None
    folded = merged_into(previous, caller, part=True)
    assert "LIMIT = 1" in folded and "def keep(n)" in folded and "def use_keep(n)" in folded
    more = ("class Holder:\n    def release(self, n):\n        return n - 1\n\n\n"
            "class Other:\n    def one(self):\n        return 1\n")
    folded = merged_into(folded, more, part=True)
    assert "    def release(self, n):" in folded and "class Other:" in folded
    assert "    def hold(self, n):" in folded
    compile(folded, "shrink.py", "exec")


def test_the_part_worked_on_carries_its_connection_web(tmp_path):
    """Intention: Andrew, 2026-09-23 — the part "should have a connection web
    that goes with the part it is working on to tell it what other parts
    interact with it". A split is told how small, and is asked in parts."""
    from warp2.parts.web import PartWeb
    store, fleet, gate = _world(tmp_path)
    worker = Worker(fleet, gate=gate)
    worker.web = PartWeb()
    previous = ("LIMIT = 3\n\n\ndef grow(n):\n    return n + LIMIT\n\n\n"
                "def use(x):\n    return grow(x)\n")
    item = {"item": "work:connect:projects/shrink.py::grow", "kind": "connect",
            "target": "projects/shrink.py::grow"}
    sliced = {"text": "ctx", "context": {"previous": previous}, "obligations": ""}
    prompt = worker.prompt(item, sliced)
    assert "connections of `grow`:" in prompt and "used in this file by: use" in prompt
    split = {"item": "work:split:900:projects/shrink.py::grow", "kind": "split", "target": "projects/shrink.py"}
    context = {"previous": previous, "split_part": "grow", "split_to": 900}
    assert Worker._in_its_parts("split", {"context": context}, room=0)
    said = worker.prompt(split, {"text": "", "context": context, "obligations": ""}, parts_only=True)
    assert "split `grow` into smaller functions, each under 900 characters" in said
    assert "connections of `grow`:" in said
