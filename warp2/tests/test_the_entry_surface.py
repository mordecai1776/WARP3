# WARP3/warp2/tests/test_the_entry_surface.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_the_entry_surface.py
#  Used by   : pytest.
#  Uses      : warp2/run.py.
#  Description:
#    The commands a person types, held to one rule each: they run on a tree
#    with nothing in it, they say what they found in words, and the stop is
#    reachable without thinking.
#  User intention (Andrew):
#    A capability nobody can run is the same as one that does not exist. WARP
#    listed a deep verify receipt as never having been produced, and the reason
#    was that running it took a program somebody had to write.
# ============================================================================
from __future__ import annotations

import re

from warp2 import run


def _tree(tmp_path):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")
    return root, tmp_path / "state"


def test_the_doctor_runs_on_a_tree_with_nothing_in_it(tmp_path, capsys):
    """Intention: a doctor that cries wolf on a healthy system is worse than no
    doctor, because the next real alarm is ignored. On an empty tree the only
    thing wrong is that there are no models — which is true."""
    root, state = _tree(tmp_path)
    code = run.main(["doctor", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "ALL_STOP: clear" in said
    assert "record (actions): holds" in said
    assert "record (receipts): holds" in said
    assert "store: holds" in said
    assert "THE CHAIN IS BROKEN" not in said and "IS BROKEN" not in said
    assert "there are no models" in said
    assert code == 1          # something IS wrong: nothing can do the work


def test_a_run_says_what_moved_and_why_it_stopped(tmp_path, capsys):
    """Intention: the audit's second rule, where a person meets it — the ledger
    before and after, and the reason it stopped.

    It closes real units on a machine with NO MODELS, because describing a
    thing is work code can do. Which is the whole point of the hands: the
    kinds recorded as decidable are decided.

    WHAT THIS NO LONGER ASSERTS, AND WHY. It read `"closed 2"`, and that number
    is not a fact about this machine — it is a fact about the internet. The
    second unit a two-pass run reaches is a `research` need, and `research` is
    a hand, not a model: it goes and fetches. When the fetch answers, the need
    closes on its first attempt and two units close; when nothing comes back,
    the need is attempted, kept open, and set down three passes later — so one
    closes. Both are the machine working exactly as written.

    Chased on 2026-09-11 as a regression, and it was not one: the same
    assertion fails on a copy of this tree from before any of that day's
    changes, and `_wikipedia_fetcher` returns zero answers from a machine with
    no route out. A test of the entry surface must not be a test of the
    network. What it is FOR is the ledger moving and the run saying so, so that
    is what it asks.
    """
    root, state = _tree(tmp_path)
    run.main(["go", "--root", str(root), "--state", str(state), "--passes", "2"])
    said = capsys.readouterr().out
    assert "no models, so nothing can do the work" in said
    assert "stopped because" in said
    assert "share done" in said
    # The units that CAN close here are the ones the hands decide, and at least
    # one of them does — with no models at all, on a tree of one file.
    closed = int(re.search(r"closed (\d+)", said).group(1))
    assert closed >= 1, said
    assert "ledger: done 0 -> " in said


def test_the_stop_is_one_word_and_clearing_it_is_another(tmp_path, capsys):
    """Intention: it does exactly one thing, and a stop that has conditions is
    not a stop. Clearing is its own command so resuming is an act somebody
    performed rather than something that happened while nobody was looking."""
    root, state = _tree(tmp_path)
    assert run.main(["stop", "--state", str(state), "because", "I", "said"]) == 0
    assert "ALL_STOP is raised" in capsys.readouterr().out
    run.main(["doctor", "--root", str(root), "--state", str(state)])
    assert "ALL_STOP: RAISED" in capsys.readouterr().out
    assert run.main(["clear", "--state", str(state)]) == 0
    run.main(["doctor", "--root", str(root), "--state", str(state)])
    assert "ALL_STOP: clear" in capsys.readouterr().out


def test_a_run_under_all_stop_does_nothing(tmp_path, capsys):
    root, state = _tree(tmp_path)
    run.main(["stop", "--state", str(state)])
    capsys.readouterr()
    run.main(["go", "--root", str(root), "--state", str(state), "--passes", "3"])
    said = capsys.readouterr().out
    assert "0 pass(es)" in said and "ALL_STOP is raised" in said
    run.main(["clear", "--state", str(state)])


def test_the_gate_report_is_the_one_that_did_not_exist(tmp_path, capsys):
    """Intention: WARP's acceptance rate fell from 42% to 6% over eleven days
    and nothing reported it."""
    root, state = _tree(tmp_path)
    run.main(["gate", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "judged" in said and "fixed next try" in said
    assert "no_empty_bodies" in said


def test_asking_about_a_thing_nobody_knows_says_so(tmp_path, capsys):
    root, state = _tree(tmp_path)
    assert run.main(["look", "nothing-like-this", "--root", str(root),
                     "--state", str(state)]) == 1
    assert "nothing is known" in capsys.readouterr().out


def test_a_command_nobody_wrote_is_reported_not_ignored(tmp_path, capsys):
    """Intention: a command that quietly does something other than what was
    typed is worse than one that refuses."""
    assert run.main(["dance"]) == 2
    said = capsys.readouterr().out
    assert "no command called 'dance'" in said
    assert "doctor" in said


def test_a_sentence_does_not_swallow_the_flags(tmp_path, capsys):
    """FOUND BY TYPING IT.

    Intention: `projects area APEX "Shrink Guard" hold the number at one --root
    /tmp --state /tmp/state` put the two paths into the intention, and the card
    came out reading "hold the number at one /tmp /tmp/state". A person's
    sentence must not be able to absorb their flags.
    """
    root, state = _tree(tmp_path)
    run.main(["projects", "open", "APEX", "the", "architecture",
              "--root", str(root), "--state", str(state)])
    run.main(["projects", "area", "APEX", "Shrink Guard", "hold", "the", "number",
              "at", "one", "--root", str(root), "--state", str(state)])
    capsys.readouterr()
    run.main(["projects", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "Shrink Guard: hold the number at one" in said
    assert str(root) not in said.split("Shrink Guard")[1]


def test_an_area_of_a_project_nobody_opened_is_refused(tmp_path):
    """Intention: found by typing the two commands in the wrong order. The
    first failed, the second happily made an area belonging to nothing, and the
    listing then showed no projects while the folder held a card. A thing that
    can be half-created is a thing somebody will half-create."""
    import pytest
    from warp2.store.projects import Projects
    from warp2.store.store import Store
    root, state = _tree(tmp_path)
    store = Store(state / "store", run="t", view_path=tmp_path / "v.sqlite3")
    with pytest.raises(KeyError):
        Projects(store, root).add_area("NeverOpened", "An Area", "for something")


def test_projects_says_what_to_type_when_there_are_none(tmp_path, capsys):
    root, state = _tree(tmp_path)
    assert run.main(["projects", "--root", str(root), "--state", str(state)]) == 1
    assert "projects open <name>" in capsys.readouterr().out


def test_proposing_areas_writes_nothing_until_a_person_says_so(tmp_path, capsys):
    """PROPOSE, DO NOT ASSERT.

    Intention: what a project's areas are is Andrew's to say. A carry that
    quietly invented seven of them would be WARP's 198,047 model-written tags
    all over again — so this shows what it read and writes nothing until
    --yes is typed in the same breath.
    """
    root, state = _tree(tmp_path)
    doc = root / "arch.md"
    doc.write_text("Still to do:\n- hold the shrink guard at one\n"
                   "- convert modalities into fixed representations\n", encoding="utf-8")
    run.main(["projects", "open", "APEX", "the", "architecture",
              "--root", str(root), "--state", str(state)])
    capsys.readouterr()

    run.main(["projects", "propose", "APEX", str(doc),
              "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "nothing was written" in said
    assert "hold the shrink guard at one" in said

    run.main(["projects", "--root", str(root), "--state", str(state)])
    assert "0/0 areas" in capsys.readouterr().out

    run.main(["projects", "propose", "APEX", str(doc), "--yes",
              "--root", str(root), "--state", str(state)])
    capsys.readouterr()
    run.main(["projects", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "0/2 areas" in said
    assert "hold the shrink guard at one" in said


def test_a_held_thing_cannot_be_worked_on(tmp_path, capsys):
    """A REFUSAL IS A USER-SET HARD LIMIT — THE ONLY KIND THIS TREE ALLOWS.

    Intention: Andrew holds one thing, in his own words, and every altering
    action aimed at it is refused until he answers — including the ones nobody
    has written yet. The system may not work around it by doing the work anyway.
    """
    from warp2.record.pathway import Refusal
    root, state = _tree(tmp_path)
    run.main(["question", "ask", "pkg/thing.py", "should", "this", "hold", "at", "one",
              "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "held pkg/thing.py until answered" in said

    from warp2.work.loop import Loop
    machine = Loop(root, state, run_id="held")
    try:
        machine.guards({"verb": "do_work", "mutating": True, "target": "pkg/thing.py"})
    except Refusal as refused:
        assert "open question" in str(refused)
    else:
        raise AssertionError("a held thing was worked on anyway")

    # The doctor says what is held, because a hold nobody can see is a stall.
    run.main(["doctor", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "held: pkg/thing.py" in said
    assert "are held by an open question" in said


def test_answering_lifts_the_hold(tmp_path, capsys):
    root, state = _tree(tmp_path)
    run.main(["question", "ask", "pkg/thing.py", "one", "or", "zero",
              "--root", str(root), "--state", str(state)])
    held = capsys.readouterr().out.split("— ")[-1].strip()
    assert run.main(["question", "answer", held, "one,", "because", "the", "guard",
                     "floors", "it", "--root", str(root), "--state", str(state)]) == 0
    capsys.readouterr()
    run.main(["question", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert "1 answered" in said and "0 open" in said

    from warp2.work.loop import Loop
    Loop(root, state, run_id="lifted").guards(
        {"verb": "do_work", "mutating": True, "target": "pkg/thing.py"})


def test_why_reads_a_file_and_says_what_would_settle_each_guess(tmp_path, capsys):
    """Intention: WARP's self-analysis only ever spoke to the loop, so what it
    found sat in a report nobody opened. `why` is that same reading, reachable
    by typing it, and every guess it makes says how to check it."""
    root, state = _tree(tmp_path)
    (root / "pkg" / "hiding.py").write_text(
        "def go(n):\n"
        "    try:\n"
        "        return 1 / n\n"
        "    except Exception:\n"
        "        pass\n",
        encoding="utf-8")
    code = run.main(["why", "pkg/hiding.py", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert code == 0
    assert "pkg/hiding.py" in said
    assert "a failure is being swallowed" in said
    assert "it catches everything" in said
    # Every guess carries its own test — that is the rule the probe enforces.
    assert said.count("settled by:") == said.count("because   :") >= 2
    assert "weakness    :" in said and "risk        :" in said


def test_why_says_so_plainly_when_nothing_looks_wrong(tmp_path, capsys):
    """Intention: THE HONEST EMPTY ANSWER. A prober that always finds something
    is one nobody can believe when it finds the right thing."""
    root, state = _tree(tmp_path)
    code = run.main(["why", "pkg/thing.py", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert code == 0
    assert "nothing about this looks wrong from here" in said


def test_why_refuses_a_name_it_knows_nothing_about(tmp_path, capsys):
    """Intention: a command that quietly answers about the wrong thing is worse
    than one that says it has never heard of it."""
    root, state = _tree(tmp_path)
    code = run.main(["why", "pkg/never_existed.py",
                     "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert code == 1
    assert "nothing is known about pkg/never_existed.py" in said
    assert "not a file here" in said


def test_why_counts_the_complaints_the_record_kept(tmp_path, capsys):
    """Intention: a pattern is read from what was actually written down when a
    unit sank, not from a counter something keeps in its head."""
    root, state = _tree(tmp_path)
    machine = run.build(root, state, run_id="complained")
    # Three sinkings for one reason. The note is written once because the store
    # supersedes an identical fact — it is the sinking that is counted.
    machine.store.assert_fact("work:sinker", "has", attr="outcome_note",
                              value="the check never passed")
    for _ in range(3):
        machine.store.assert_fact("work:sinker", "has", attr="state", value="doing")
        machine.store.assert_fact("work:sinker", "has", attr="state", value="sunk")
    code = run.main(["why", "work:sinker", "--root", str(root), "--state", str(state)])
    said = capsys.readouterr().out
    assert code == 0
    assert "complaints  : 3" in said
    assert "it fails the same way every time" in said
    assert "the check never passed" in said
    # Three sinkings is a pattern (two) but not twice a pattern (four).
    assert "weakness    : moderate" in said


def test_the_outside_door_is_a_round_trip_a_person_can_run(tmp_path, capsys):
    """Intention: THIS IS HOW CLAUDE ENTERS AS A WORKER, and a capability
    nobody can run is the same as one that does not exist. Enrol, sign, submit,
    and the same envelope twice is answered once."""
    import json
    root, state = _tree(tmp_path)
    where = ["--root", str(root), "--state", str(state)]
    assert run.main(["who", "enrol", "claude", "a-secret", "describe"] + where) == 0
    assert "may work here" in capsys.readouterr().out

    assert run.main(["who", "sign", "claude", "a-secret", "1",
                     "describe", "pkg/thing.py"] + where) == 0
    envelope = json.loads(capsys.readouterr().out)
    path = tmp_path / "envelope.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")

    assert run.main(["do", str(path)] + where) == 0
    assert "processed" in capsys.readouterr().out
    # The same envelope again is a replay, not a second unit of work.
    run.main(["do", str(path)] + where)
    assert "already processed" in capsys.readouterr().out

    run.main(["who"] + where)
    said = capsys.readouterr().out
    assert "1 enrolled, 1 here now" in said and "never given work" not in said


def test_an_outsider_is_refused_for_the_reason_the_tree_refuses_itself(tmp_path, capsys):
    """Intention: WARP's three production failures were ALL its own
    open-user-question hold firing on an outside participant. The external door
    refusing for the same reason the internal one does is the whole case for
    having the door at all."""
    import json
    root, state = _tree(tmp_path)
    where = ["--root", str(root), "--state", str(state)]
    run.main(["who", "enrol", "claude", "a-secret"] + where)
    run.main(["question", "ask", "pkg/thing.py", "one", "or", "zero"] + where)
    capsys.readouterr()

    run.main(["who", "sign", "claude", "a-secret", "1", "do_work", "pkg/thing.py"] + where)
    path = tmp_path / "held.json"
    path.write_text(capsys.readouterr().out, encoding="utf-8")

    assert run.main(["do", str(path)] + where) == 1
    said = capsys.readouterr().out
    assert "held by an open question" in said
    assert said.count("refused") == 1        # not "refused: refused:"

    run.main(["who", "requests"] + where)
    assert "refused" in capsys.readouterr().out


def test_the_machine_says_who_is_holding_it(tmp_path, capsys):
    """Intention: the one question a lease exists to answer, which WARP's
    786-line device and lease layer could not answer about itself at any point
    in its life."""
    root, state = _tree(tmp_path)
    where = ["--root", str(root), "--state", str(state)]
    assert run.main(["machine"] + where) == 0
    said = capsys.readouterr().out
    assert "nothing is holding the machine" in said
    assert "workers" in said


def test_the_record_can_be_asked_a_question_and_rebuilt(tmp_path, capsys):
    """Intention: WARP3's record was honest, append-only, and unanswerable.
    WARP's projection could be asked and answered that `source_work` stalled
    79.2% of the time — with a stack naming the function — and the tree ran on
    for five more weeks. Both halves matter: the asking and the reading."""
    root, state = _tree(tmp_path)
    where = ["--root", str(root), "--state", str(state)]
    run.main(["go", "--passes", "1"] + where)
    capsys.readouterr()

    run.main(["did"] + where)
    said = capsys.readouterr().out
    assert "things done" in said and "stalled" in said

    # And throwing the whole view away loses nothing, which is the test of
    # whether it is a projection at all.
    run.main(["did", "rebuild"] + where)
    rebuilt = capsys.readouterr().out
    assert "threw the view away" in rebuilt
    # Every run's action lane, not just this command's own.
    assert "'actions': 0" not in rebuilt


def test_a_tree_can_be_kept_and_asked_what_has_changed_since(tmp_path, capsys):
    """Intention: WARP's capture worked perfectly, on one afternoon, and was
    never compared to anything again. A capture nobody compares against the
    source is a claim that ages silently."""
    root, state = _tree(tmp_path)
    where = ["--root", str(root), "--state", str(state)]
    assert run.main(["vault", "capture", str(root), "tree"] + where) == 0
    assert "files" in capsys.readouterr().out

    assert run.main(["vault", "drift", "tree"] + where) == 0
    assert "still matches what was captured" in capsys.readouterr().out

    (root / "pkg" / "thing.py").write_text("def hold(n):\n    return n\n",
                                           encoding="utf-8")
    assert run.main(["vault", "drift", "tree"] + where) == 1
    said = capsys.readouterr().out
    assert "1 difference(s)" in said and "pkg/thing.py" in said


# Intention: EVERY COMMAND THIS TREE OFFERS, run on a bare tree. Row 7.16 asks
# "is the tree still able to do what it could", and the honest mechanical form
# of that question is whether the things a person can type still run. WARP's
# capability audit ran when somebody triggered it by hand, and the first thing
# its record holds is a repair correctly refusing because ALL_STOP was up.
EVERY_COMMAND = [
    ["doctor"], ["window"], ["gate"], ["models"], ["terms"], ["projects"],
    ["needs"], ["question"], ["keep"], ["machine"], ["who"], ["did"],
    ["vault"], ["harvest"], ["agree"], ["recipes"], ["learned"],
    ["look", "pkg/thing.py"], ["why", "pkg/thing.py"],
    ["legacy"], ["causal"], ["wheel"], ["train"],
    # Intention: `cockpit check` and not `cockpit`, because the bare command
    # OPENS A WINDOW. It used to be listed bare and passed only because the
    # command read PYTEST_CURRENT_TEST and returned early — a production branch
    # whose only purpose was this row, which meant this row covered nothing.
    ["cockpit", "check"],
    # The action centre, asked the same way and for the same reason: the bare
    # command opens a window.
    ["ask", "check"], ["ask", "list"],
]


def test_every_command_this_tree_offers_still_runs(tmp_path, capsys):
    """Intention: a capability nobody can run is the same as one that does not
    exist, and one that has quietly started raising is worse — it looks like a
    capability right up until somebody needs it. This is row 7.16 asked
    mechanically: every command, on a bare tree, no exceptions, and each one
    saying something rather than nothing."""
    root, state = _tree(tmp_path)
    where = ["--root", str(root), "--state", str(state)]
    broke, silent = [], []
    for words in EVERY_COMMAND:
        try:
            code = run.main(words + where)
        except Exception as problem:            # noqa: BLE001 - the point is any
            broke.append(f"{words[0]}: {type(problem).__name__}: {problem}")
            continue
        said = capsys.readouterr().out.strip()
        if not said:
            silent.append(words[0])
        assert isinstance(code, int), words[0]
    assert not broke, "commands that raised: " + "; ".join(broke)
    assert not silent, "commands that said nothing: " + ", ".join(silent)


def test_an_unknown_command_is_refused_and_lists_the_real_ones(tmp_path, capsys):
    """Intention: a command that quietly does something other than what was
    typed is worse than one that refuses — and the list it prints is what keeps
    the surface discoverable without a manual."""
    root, state = _tree(tmp_path)
    assert run.main(["nonsense", "--root", str(root), "--state", str(state)]) == 2
    said = capsys.readouterr().out
    assert "no command called 'nonsense'" in said
    for words in EVERY_COMMAND:
        assert words[0] in said, f"{words[0]} runs but is not offered"


def test_a_run_that_will_not_start_says_where_the_stop_lives(tmp_path, capsys, monkeypatch):
    """A STOP NOBODY CAN FIND IS A STOP NOBODY CAN LIFT.

    Intention: three launches in a row on 2026-09-04/05 sealed in a few seconds
    saying only "stopped because ALL_STOP is raised" — true, and no use. The
    flag that decides it lives OUTSIDE the tree, in the runtime directory, and
    the copy beside the workspace is only a mirror. Every other refusal in this
    tree names the way forward; this one has to as well.
    """
    from warp2.record.stop import Stop
    from warp2 import run as run_mod

    # THE RUNTIME DIRECTORY IS SHARED BY THE WHOLE TEST SESSION. conftest points
    # it at one sandbox so the suite can never reach the live stop; a test that
    # raises a stop in it and does not put it back leaves every later test
    # halted. This one gets its own, which is the only form that cannot leak.
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    state = tmp_path / "state"
    Stop(mirror=state / "locks" / "stop.flag").raise_stop("because I said so", by="andrew")

    run_mod.go(root, state, passes=1)
    said = capsys.readouterr().out

    assert "ALL_STOP is raised" in said
    assert "andrew" in said and "because I said so" in said
    assert "WARP3.bat clear" in said
    assert "STOP.json" in said, "it did not name the file that is holding it"


def test_a_run_that_is_free_to_start_says_none_of_that(tmp_path, capsys, monkeypatch):
    """Intention: the notice is for the case it describes. A machine that is
    not stopped must not be told how to un-stop itself."""
    from warp2 import run as run_mod

    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    run_mod.go(root, tmp_path / "state", passes=1)
    assert "ALL_STOP is raised" not in capsys.readouterr().out


class _Terminal:
    """A stdin that says somebody is sitting at it."""

    @staticmethod
    def isatty() -> bool:
        return True


def _stopped(tmp_path, monkeypatch):
    from warp2.record.stop import Stop
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    state = tmp_path / "state"
    Stop(mirror=state / "locks" / "stop.flag").raise_stop("because I said so", by="andrew")
    return root, state


def test_a_person_at_the_keyboard_may_lift_the_stop_and_run(tmp_path, capsys, monkeypatch):
    """THE FOUR LAUNCHES THAT EACH REFUSED AND SENT HIM AWAY FOR A COMMAND.

    Intention: the second command was never the safeguard. The safeguard is
    that lifting a stop is a deliberate act by a person, and answering `y` to a
    question that names who stopped it and why IS that act.
    """
    from warp2.record.stop import Stop
    from warp2 import run as run_mod

    root, state = _stopped(tmp_path, monkeypatch)
    monkeypatch.setattr(run_mod.sys, "stdin", _Terminal)
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")

    run_mod.go(root, state, passes=1)
    said = capsys.readouterr().out
    assert "ALL_STOP lifted" in said
    assert not Stop(mirror=state / "locks" / "stop.flag").raised()


def test_saying_no_leaves_the_stop_exactly_where_it_was(tmp_path, capsys, monkeypatch):
    """Intention: the default is the safe one. Anything that is not yes is no,
    including a bare Enter."""
    from warp2.record.stop import Stop
    from warp2 import run as run_mod

    root, state = _stopped(tmp_path, monkeypatch)
    monkeypatch.setattr(run_mod.sys, "stdin", _Terminal)
    monkeypatch.setattr("builtins.input", lambda prompt="": "")

    run_mod.go(root, state, passes=1)
    assert "WARP3.bat clear" in capsys.readouterr().out
    assert Stop(mirror=state / "locks" / "stop.flag").raised()


def test_with_nobody_there_it_does_not_ask_and_does_not_lift(tmp_path, capsys, monkeypatch):
    """A PROMPT NOBODY CAN ANSWER IS WORSE THAN A REFUSAL.

    Intention: a scheduled run, a pipe, a service — there is nobody to be
    deliberate, so nothing is asked and nothing is lifted. Asking anyway would
    hang the machine for ever on a question no one will ever see.
    """
    from warp2.record.stop import Stop
    from warp2 import run as run_mod

    root, state = _stopped(tmp_path, monkeypatch)

    class _Pipe:
        @staticmethod
        def isatty() -> bool:
            return False

    def _refuse(prompt=""):
        raise AssertionError("it asked a question nobody could answer")

    monkeypatch.setattr(run_mod.sys, "stdin", _Pipe)
    monkeypatch.setattr("builtins.input", _refuse)

    run_mod.go(root, state, passes=1)
    assert "WARP3.bat clear" in capsys.readouterr().out
    assert Stop(mirror=state / "locks" / "stop.flag").raised()


def test_a_run_under_all_stop_changes_no_file_and_builds_nothing(tmp_path, monkeypatch, capsys):
    """Intention: found 2026-10-09 (check F2). With the stop up and nobody to
    answer, `go` went on to swap proven improvements into the live source and
    build the machine before the loop noticed. A raised stop means nothing
    happens at all."""
    import io
    root, state = _tree(tmp_path)
    run.main(["stop", "--state", str(state)])
    touched = []
    monkeypatch.setattr(run, "_swap_proven_improvements", lambda *a, **k: touched.append("swap"))
    monkeypatch.setattr(run, "build", lambda *a, **k: touched.append("build"))
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert run.main(["go", "--root", str(root), "--state", str(state), "--passes", "0"]) == 0
    assert touched == []
    assert "ALL_STOP is raised" in capsys.readouterr().out
    run.main(["clear", "--state", str(state)])
