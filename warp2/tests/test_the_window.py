# WARP3/warp2/tests/test_the_window.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_the_window.py
#  Used by   : pytest.
#  Uses      : warp2/observer.py.
#  Description:
#    The page held to three things: it says the true numbers, it fetches
#    nothing, and it never writes to the record.
#  User intention (Andrew, 2026-08-27):
#    "we need to see what is working and what does not."
# ============================================================================
from __future__ import annotations

from warp2 import observer
from warp2.work.loop import Loop


def _machine(tmp_path):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")
    return root, Loop(root, tmp_path / "state", run_id="window")


def test_the_page_says_the_numbers_the_ledger_says(tmp_path):
    """Intention: gathering and rendering are separate, so the numbers can be
    checked without parsing HTML — and a second way of showing them later does
    not have to re-derive any of it."""
    root, machine = _machine(tmp_path)
    machine.pass_once(index=True)
    seen = observer.snapshot(machine)
    assert seen["ledger"] == machine.queue.ledger()
    assert seen["root"] == str(root)
    assert seen["halted"] is False
    page = observer.render(seen)
    assert f">{seen['ledger']['open']}<" in page


def test_the_page_fetches_nothing(tmp_path):
    """Intention: it has to open from a folder on a machine that may have no
    network at all, so every style is inline and there is not one external
    reference in it."""
    root, machine = _machine(tmp_path)
    page = observer.render(observer.snapshot(machine))
    for forbidden in ("http://", "https://", "<script", "src=", "@import"):
        assert forbidden not in page, f"the page reaches outside itself: {forbidden}"


def test_looking_changes_nothing(tmp_path):
    """IT IS READ-ONLY, AND THAT IS THE WHOLE POINT.

    Intention: an observer that can change what it observes is a second writer
    nobody accounted for. The record is the same length after looking as
    before, and so is the store.
    """
    root, machine = _machine(tmp_path)
    machine.pass_once(index=True)
    before_actions = len(machine.pathway.entries())
    before_facts = machine.store.verify()["checked"]
    observer.write(machine, tmp_path / "look.html")
    observer.write(machine, tmp_path / "look2.html")
    assert len(machine.pathway.entries()) == before_actions
    assert machine.store.verify()["checked"] == before_facts


def test_the_page_does_not_call_a_retryable_attempt_a_half_written_effect(tmp_path):
    """Intention: the observer uses the same recovery boundary as the doctor.
    A killed model call can be retried; only a change that may have landed is
    an alert about half-done state."""
    root, machine = _machine(tmp_path)
    machine.pathway.receipts.intent("retry", "do_work", "work:test:x", {})
    seen = observer.snapshot(machine)
    assert seen["unconfirmed"] == 0
    assert seen["retryable_attempts"] == 1
    page = observer.render(seen)
    assert "No durable effect" in page
    assert "may safely be retried" in page


def test_a_project_with_no_areas_says_what_to_type(tmp_path):
    # Intention: an empty section that says nothing makes a person go and read
    # the code. The page says the command instead.
    root, machine = _machine(tmp_path)
    machine.projects.open("APEX", intention="the architecture")
    page = observer.render(observer.snapshot(machine))
    assert "No areas — so nothing to build" in page
    assert "projects area" in page


def test_a_raised_stop_is_the_first_thing_on_the_page(tmp_path):
    root, machine = _machine(tmp_path)
    machine.pathway.stop.raise_stop("Andrew said so")
    try:
        page = observer.render(observer.snapshot(machine))
        assert "ALL_STOP IS RAISED" in page
        assert "Andrew said so" in page
        assert page.index("ALL_STOP IS RAISED") < page.index("<div class=row>")
    finally:
        machine.pathway.stop.clear()


def test_a_defect_in_the_gate_is_named_as_one(tmp_path):
    """Intention: the page distinguishes a defect in the GATE from a defect in
    the work, because they call for opposite responses and WARP could tell
    neither."""
    root, machine = _machine(tmp_path)
    for _ in range(3):
        machine.gate.judge({"work_kind": "build", "target": "x.py",
                            "content": "def hold(n):\n    pass\n"})
    page = observer.render(observer.snapshot(machine))
    assert "no_empty_bodies" in page
    assert "defect in the gate, not in the work" in page


def test_everything_on_the_page_is_escaped(tmp_path):
    # Intention: the store holds text a person wrote, and a person writing
    # "<b>" into an intention must not be able to change the page.
    root, machine = _machine(tmp_path)
    machine.projects.open("APEX", intention="a <script>alert(1)</script> intention")
    page = observer.render(observer.snapshot(machine))
    assert "<script>" not in page
    assert "&lt;script&gt;" in page


def test_what_it_does_not_know_is_on_the_page(tmp_path):
    """Intention: WARP kept 469 research records in a 3 MB file and its 7.2%
    answer rate was in there where nobody read it. A number nobody looks at is
    a number nobody has."""
    root, machine = _machine(tmp_path)
    machine.store.assert_fact("pkg/thing.py", "has", attr="user_intention",
                              value="hold the shrink guard at one")
    machine.needs.raise_need("pkg/thing.py",
                             "does retrieving always beat retrieving sometimes")
    page = observer.render(observer.snapshot(machine))
    assert "What it does not know" in page
    assert "1 asked" in page
    assert "does retrieving always beat retrieving sometimes" in page


def test_a_tree_that_has_asked_nothing_says_nothing_about_research(tmp_path):
    # Intention: an empty section is noise. The page shows what there is.
    root, machine = _machine(tmp_path)
    assert "What it does not know" not in observer.render(observer.snapshot(machine))


def test_the_sittings_and_the_holds_are_on_the_page(tmp_path):
    """Intention: WARP recorded 257 opens and 125 seals, and a hold nobody can
    see is a stall. Both go on the page, because a held thing explains a queue
    that is not moving better than any number on it."""
    from warp2.work.session import Session
    root, machine = _machine(tmp_path)
    machine.questions.ask("pkg/thing.py", "should this hold at one or at zero")
    with Session(machine, role="run"):
        machine.pass_once(index=True)
    page = observer.render(observer.snapshot(machine))
    assert "Held until you answer" in page
    assert "hold at one or at zero" in page
    assert "Sittings" in page
    assert "ended because" in page


def test_what_follows_what_is_on_the_page(tmp_path):
    """Intention: automation is wired into the definitions, so the page shows
    the wiring rather than a list of things that happen by convention. And the
    refusals are here because "could not afford it" and "did not try" must not
    look the same — WARP lost a research emission to exactly that."""
    root, machine = _machine(tmp_path)
    machine.pass_once(index=True)
    page = observer.render(observer.snapshot(machine))
    assert "What follows what" in page
    assert "on_close" in page and "refine" in page
    assert "account balances" in page


def test_the_stop_is_the_first_thing_on_the_page_either_way(tmp_path):
    """Intention: ROW 7.19, as far as it honestly goes. A control a person
    cannot find in a panic is the same as no control — so the stop is stated
    whether or not it is raised, with both exact ways to raise it. And the page
    says plainly that it is not a button, because a button needs something
    listening and nothing here runs on its own."""
    root, machine = _machine(tmp_path)
    page = observer.render(observer.snapshot(machine))
    assert "TO STOP EVERYTHING" in page
    assert "ALL_STOP.bat" in page and "warp2.run stop" in page
    assert "ALL_STOP is not raised right now" in page
    assert "nothing here runs on its own" in page
    assert page.index("TO STOP EVERYTHING") < page.index("<div class=row>")

    machine.pathway.stop.raise_stop("a person said so")
    try:
        raised = observer.render(observer.snapshot(machine))
        assert "ALL_STOP IS RAISED" in raised
        assert "warp2.run clear" in raised
        assert "a person said so" in raised
        assert "TO STOP EVERYTHING" not in raised    # it is already stopped
    finally:
        machine.pathway.stop.clear()
