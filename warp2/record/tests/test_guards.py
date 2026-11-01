# WARP2/warp2/record/tests/test_guards.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_guards.py
#  Used by   : pytest.
#  Uses      : warp2/record/guards.py, warp2/store/{store,questions}.py.
#  Description:
#    The preflight refusals, each held to the incident it exists to prevent.
#  User intention (Andrew, 2026-08-08):
#    "all changes should be done through the harness because if not there is a
#    chance of a fail cascade where repeated wrong things change the harness
#    itself."
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.guards import Guards, chain
from warp2.record.pathway import Refusal
from warp2.store.questions import Questions
from warp2.store.store import Store


def _store(tmp_path):
    return Store(tmp_path / "state", run="guards", view_path=tmp_path / "view.sqlite3")


def test_the_system_may_not_rewrite_what_governs_it(tmp_path):
    """THE FAIL CASCADE, AND IT IS THE ONE HARD LIMIT HERE.

    Intention: Andrew, 2026-08-08 — "all changes should be done through the
    harness because if not there is a chance of a fail cascade where repeated
    wrong things change the harness itself." Every other guarantee in this tree
    is enforced BY these files. One bad edit to the guard and every later write
    is unguarded, unrecorded and unstoppable, with nothing left able to notice.
    """
    guards = Guards()
    for governed in ("warp2/record/journal.py", "warp2/gate/guard.py",
                     "warp2/store/schema.py", "warp2/settings.py",
                     "warp2/util.py", "warp2/run.py",
                     "warp2\\record\\locks.py"):
        with pytest.raises(Refusal) as refused:
            guards({"verb": "write_file", "mutating": True, "writes": (governed,)})
        # The refusal names a PERSON as the way forward, because this is a
        # limit on the system, not on Andrew.
        assert "a person edits these by hand" in str(refused.value).lower()
    # And the work itself is untouched by this.
    guards({"verb": "write_file", "mutating": True,
            "writes": ("projects/apex/thing.py",)})


def test_a_path_another_system_owns_is_refused(tmp_path):
    guards = Guards()
    for owned in ("/usr/lib/python3/thing.py", "C:/Program Files/x/y.py",
                  ".git/config", "a/__pycache__/b.pyc",
                  "/home/x/site-packages/z.py", "C:\\Windows\\System32\\drivers"):
        with pytest.raises(Refusal) as refused:
            guards({"verb": "write_file", "mutating": True, "writes": (owned,)})
        assert "owned by another system" in str(refused.value)


def test_there_is_no_copy_verb(tmp_path):
    """Intention: Andrew's rule, kept as a refusal rather than as an absence.
    Copying is how stale state bled into new data — the copy succeeded, the
    delete did not, and two versions of one thing were both true."""
    guards = Guards()
    for verb in ("copy", "cp", "Duplicate"):
        with pytest.raises(Refusal) as refused:
            guards({"verb": verb, "source": "a/b.py", "target": "a/c.py"})
        assert "no copy verb" in str(refused.value)


def test_python_that_will_not_parse_is_refused_before_it_is_written(tmp_path):
    # Intention: one file that will not import stops collection for everything
    # after it. The gate says this to a model; the guard says it to any caller
    # at all, including the ones that never go near a model.
    guards = Guards()
    with pytest.raises(Refusal) as refused:
        guards({"verb": "write_file", "mutating": True,
                "writes": ("projects/a.py",), "content": "def hold(:\n"})
    assert "will not parse" in str(refused.value)
    guards({"verb": "write_file", "mutating": True, "writes": ("projects/a.py",),
            "content": "def hold(n):\n    return n + 1\n"})


def test_an_open_question_holds_its_thing(tmp_path):
    """WHEN A PERSON HAS ASKED SOMETHING, NOTHING MOVES UNTIL THEY ANSWER.

    Intention: a refusal is a user-set hard limit — the only kind this tree
    allows — and this is the surface where Andrew sets one, on one thing, in
    his own words. The system may not work around it by doing the work anyway.
    """
    store = _store(tmp_path)
    asking = Questions(store)
    guards = Guards(store)
    asked = asking.ask("pkg/thing.py", "should this hold at one or at zero")

    with pytest.raises(Refusal) as refused:
        guards({"verb": "do_work", "mutating": True, "target": "pkg/thing.py"})
    assert "held by an open question" in str(refused.value)
    assert "hold at one or at zero" in str(refused.value)
    assert "question answer" in str(refused.value)

    # Something else is not held.
    guards({"verb": "do_work", "mutating": True, "target": "pkg/other.py"})

    asking.answer(asked["question"], "at one")
    guards({"verb": "do_work", "mutating": True, "target": "pkg/thing.py"})
    assert asking.open_questions() == []


def test_a_unit_of_work_is_held_by_a_question_about_its_target(tmp_path):
    # Intention: the hold is on the THING, and a unit of work is about a thing.
    # A hold that only matched the work item would be lifted by renaming it.
    store = _store(tmp_path)
    Questions(store).ask("pkg/thing.py", "should this hold at one")
    guards = Guards(store)
    with pytest.raises(Refusal):
        guards({"verb": "do_work", "mutating": True,
                "target": "work:build:pkg/thing.py"})


def test_an_unanswered_required_need_holds_its_thing(tmp_path):
    """Intention: building on a thing that is known to be unknown. The need was
    raised because a stated intention asked something nobody here knows; going
    ahead anyway spends the work on a guess."""
    from warp2.store.questions import REQUIRED_NEED
    store = _store(tmp_path)
    asking = Questions(store)
    guards = Guards(store)
    asking.ask("pkg/thing.py", "what does a real depth dimension require",
               kind=REQUIRED_NEED)
    with pytest.raises(Refusal) as refused:
        guards({"verb": "do_work", "mutating": True, "target": "pkg/thing.py"})
    assert "waiting on required research" in str(refused.value)


def test_a_read_is_never_refused(tmp_path):
    """Intention: a system that cannot look at itself because a guard refused
    the looking is worse than one with no guard at all."""
    store = _store(tmp_path)
    Questions(store).ask("pkg/thing.py", "should this hold at one")
    guards = Guards(store)
    guards({"verb": "build_context", "target": "pkg/thing.py"})
    guards({"verb": "look", "target": "warp2/record/journal.py"})


def test_the_chain_is_one_guard_and_stops_at_the_first_refusal(tmp_path):
    """Intention: the pathway has exactly ONE guard plugged into it, so it can
    never be half-applied. The chain is built in one place and each link runs
    in turn."""
    seen = []

    def watcher(action):
        seen.append(action.get("verb"))

    guarded = chain(Guards(), watcher)
    guarded({"verb": "write_file", "mutating": True, "writes": ("projects/a.py",)})
    assert seen == ["write_file"]

    with pytest.raises(Refusal):
        guarded({"verb": "write_file", "mutating": True,
                 "writes": ("warp2/record/journal.py",)})
    # The second link never ran, because the first refused.
    assert seen == ["write_file"]
    assert len(guarded.guards) == 2


def test_the_guard_does_not_import_the_thing_it_guards():
    """Intention: the thing that refuses must not depend on the thing it
    refuses, or a change to the store could stop the guard that would have
    refused that change. The store is handed in."""
    import pathlib
    source = pathlib.Path(__file__).resolve().parents[1] / "guards.py"
    text = source.read_text(encoding="utf-8")
    for forbidden in ("from warp2.store", "import warp2.store",
                      "from warp2.work", "from warp2.models"):
        assert forbidden not in text, f"guards.py imports {forbidden}"


def test_a_write_to_a_thing_nothing_can_place_is_refused(tmp_path):
    """Intention: ROW 5.4. WARP had this guard and IT NEVER FIRED ONCE in
    52,412 events, while the repair it was meant to trigger ran 707 times. Two
    early returns are why — so this one has none."""
    store = Store(tmp_path / "state")
    guards = Guards(store, root=str(tmp_path))
    # The store has seen it — it carries a digest from indexing — but nothing
    # contains it, it defines nothing, and no term reaches it.
    store.assert_fact("pkg/orphan.py", "has", attr="sha256", value="a" * 64)

    with pytest.raises(Refusal) as refused:
        guards({"verb": "write_file", "mutating": True, "target": "pkg/orphan.py"})
    assert "is not placed" in str(refused.value)
    # A refusal that cannot be acted on is a dead end: it names what is missing.
    assert "nothing contains it" in str(refused.value)
    assert "no term reaches it" in str(refused.value)


def test_any_one_of_the_three_placements_is_enough(tmp_path):
    """Intention: a file reached by structure, or reached by a term, or holding
    something the tree can name, is a file that is in the tree rather than
    beside it."""
    store = Store(tmp_path / "state")
    guards = Guards(store, root=str(tmp_path))
    for placed, fact in (
            ("pkg/a.py", lambda: store.assert_fact("pkg", "contains", "pkg/a.py")),
            ("pkg/b.py", lambda: store.assert_fact("pkg/b.py", "defines", "sym:hold")),
            ("pkg/c.py", lambda: store.assert_fact("phrase:shrink guard", "derives",
                                                   "pkg/c.py"))):
        store.assert_fact(placed, "has", attr="sha256", value="b" * 64)
        fact()
        guards({"verb": "write_file", "mutating": True, "target": placed})
        assert guards.placement(placed)["placed"] is True


def test_a_file_the_tree_has_never_seen_is_new_work_not_unplaced_work(tmp_path):
    """Intention: refusing every first write would mean nothing could ever be
    created. What is refused is writing to a thing the store HAS seen and still
    cannot place — the state WARP's repair kept finding and its guard never
    acted on."""
    store = Store(tmp_path / "state")
    guards = Guards(store, root=str(tmp_path))
    guards({"verb": "write_file", "mutating": True, "target": "pkg/brand_new.py"})
    assert guards.placement("pkg/brand_new.py")["known"] is False


def test_the_placement_guard_has_no_escape_hatch(tmp_path):
    """Intention: WARP's returned None for any kind outside a list and for any
    target it could not find. A guard with an escape hatch is not a guard."""
    store = Store(tmp_path / "state")
    guards = Guards(store, root=str(tmp_path))
    store.assert_fact("pkg/orphan.py", "has", attr="sha256", value="c" * 64)
    # No kind, no work id, nothing that would let it opt out.
    with pytest.raises(Refusal):
        guards({"verb": "write_file", "mutating": True, "target": "pkg/orphan.py"})
    # It reaches a produced path too, not only the named target.
    with pytest.raises(Refusal):
        guards({"verb": "write_file", "mutating": True, "target": "",
                "produced": ("pkg/orphan.py",)})


def test_a_work_items_name_is_not_a_path_it_writes_to(tmp_path):
    """THE DEADLOCK A DRY RUN ON LIVE STATE CAUGHT.

    Intention: a unit's id carries what the work is ABOUT —
    `work:describe:warp2/record/locks.py` — and that read here as a path, so
    the governed-path guard refused the action that SETTLES the unit. The item
    could then never be settled, never counted an attempt and never sank, so
    the queue handed it back on every pass for ever. Describing a thing is not
    writing to it.
    """
    guards = Guards()
    guards({"verb": "settle_work", "mutating": True,
            "target": "work:describe:warp2/record/locks.py"})
    guards({"verb": "settle_work", "mutating": True,
            "target": "work:build:warp2/gate/guard.py"})


def test_the_hard_limit_still_holds_where_it_matters(tmp_path):
    """Intention: the guard above may not be a way around this one. An action
    that ALTERS a governed file names that file where a write is named, and
    that is refused exactly as it always was — including when the same action
    is about a unit of work."""
    guards = Guards()
    for named in ({"writes": ("warp2/record/locks.py",)},
                  {"produced": ("warp2/gate/guard.py",)},
                  {"path": "warp2/store/schema.py"},
                  {"target": "warp2/run.py"}):
        with pytest.raises(Refusal) as refused:
            guards({"verb": "write_file", "mutating": True,
                    "subject": "work:build:warp2/record/locks.py", **named})
        assert "a person edits these by hand" in str(refused.value).lower()


def test_a_work_id_is_not_a_path_wherever_it_is_named(tmp_path):
    """Intention: the skip was written into the `target` reading and not into
    the `produced` one, so the very actions the first fix was for came back
    refused through the other field — eight of them in five minutes on the
    2026-09-05 run. One rule, both places."""
    guards = Guards()
    for named in ({"target": "work:describe:warp2/record/locks.py"},
                  {"produced": ("work:describe:warp2/record/locks.py",)},
                  {"writes": ("work:build:warp2/gate/guard.py",)}):
        guards({"verb": "do_work", "mutating": True, **named})
