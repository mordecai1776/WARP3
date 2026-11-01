# WARP2/warp2/work/tests/test_settled.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_settled.py
#  Used by   : pytest.
#  Uses      : warp2/work/settled.py, warp2/work/queue.py, warp2/work/sources.py,
#              warp2/store/store.py.
#  Description:
#    Holds the hold: what was set down stays down until something about its
#    target actually changes, and lifts the moment it does.
#  User intention (Andrew):
#    "The loop must never sit idle" is not "the loop must always be busy". On
#    the 2026-08-29..09-04 run one item was set down and raised again twenty
#    times — 45 model calls, about 7.5 of the run's 17.5 hours — and every
#    settlement said the same sentence.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.work import settled
from warp2.work.queue import WorkQueue


def _sunk(tmp_path, target: str = "part.py"):
    store = Store(tmp_path / "state", run="settled", view_path=tmp_path / "view.sqlite3")
    store.assert_fact(target, "has", attr="user_intention", value="hold the guard")
    q = WorkQueue(store)
    q.offer("test:part", "test", target, verification=f"a test exists for {target}")
    q.finish("test:part", worked=False, note="nothing verifies it yet")
    return store, q


def test_setting_a_thing_down_records_what_was_true_then(tmp_path):
    """Intention: the reading is taken where the sinking happens, so the two
    cannot drift apart, and it is an ordinary fact — "why is this not being
    raised" stays answerable from the record afterwards."""
    store, q = _sunk(tmp_path)
    kept = store.current(subject="work:test:part", attr=settled.SHAPE)
    assert kept and kept[0]["value"] == settled.shape(store, "part.py")


def test_a_sunk_item_is_held_down_while_nothing_changes(tmp_path):
    """THE 20 RE-RAISES, ENDED.

    Intention: sourcing skipped what was OPEN and had no memory at all of what
    it had sunk, so the same gap was offered on the very next pass and a model
    was paid to re-learn what had just been written down.
    """
    store, q = _sunk(tmp_path)
    why = settled.held_down(store, "work:test:part")
    assert "was set down" in why and "part.py" in why


def test_the_hold_lifts_the_moment_the_record_changes(tmp_path):
    """Intention: NOT A TIMER AND NOT A BLACKLIST. The hold is a comparison
    against the evidence, so anything that changes what is known about the
    target — including somebody building it — lifts it on the next pass."""
    store, q = _sunk(tmp_path)
    assert settled.held_down(store, "work:test:part")
    store.assert_fact("part.py", "defines", "part.py::run")
    assert settled.held_down(store, "work:test:part") == ""


def test_re_stating_a_fact_that_already_held_is_not_a_change(tmp_path):
    """Intention: the digest is over fact KEYS, not rows or timestamps. The
    store re-asserts unchanged facts on every index pass, so a reading that
    moved with time would lift every hold every pass and hold nothing down."""
    store, q = _sunk(tmp_path)
    store.assert_fact("part.py", "has", attr="user_intention", value="hold the guard")
    assert settled.held_down(store, "work:test:part")


def test_an_open_item_and_an_unmeasured_one_are_not_held_down(tmp_path):
    """Intention: never assume a hold that was never measured. An item that is
    open is not sunk, and an item sunk before this was written carries no
    shape — both must be free to be offered."""
    store, q = _sunk(tmp_path)
    q.offer("test:other", "test", "other.py", verification="a test passes")
    assert settled.held_down(store, "work:test:other") == ""
    for fact in store.current(subject="work:test:part", attr=settled.SHAPE):
        store.invalidate(fact["key"], reason="as if it had never been written")
    assert settled.held_down(store, "work:test:part") == ""


def test_building_a_module_lifts_the_hold_on_its_project(tmp_path):
    """Intention: A PROJECT'S EVIDENCE IS ITS MODULES, and they do not carry
    the project's name — `index_tree` writes `defines` against the file path.
    A digest of facts naming `project:x` alone would not move when somebody
    built the very thing the test unit wanted to test."""
    store = Store(tmp_path / "state", run="settled", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("project:x", "has", attr="home", value="projects/x")
    store.assert_fact("project:x", "has", attr="user_intention", value="a prototype")
    q = WorkQueue(store)
    q.offer("test:project:x", "test", "project:x", verification="a test passes")
    q.finish("test:project:x", worked=False, note="nothing verifies it yet")
    assert settled.held_down(store, "work:test:project:x")
    store.assert_fact("projects/x/thing.py", "defines", "projects/x/thing.py::run")
    assert settled.held_down(store, "work:test:project:x") == ""


def test_work_that_closed_is_not_raised_again_either(tmp_path):
    """THE HOLE ON THE OTHER SIDE, WHICH THE FIRST LIVE RUN PUT IN THE RECORD.

    Intention: the hold was written for `sunk` and left `done` wide open, so a
    unit that CLOSED came straight back on the next pass and was closed again.
    MEASURED on the 2026-09-05 run: every reconcile close appears exactly twice
    in the journal — 44 closings for 22 units — and each repeat is a pass spent
    re-settling finished work instead of doing new work. The reason is the same
    on both sides: the gap that raised the item is answered, and asking again
    before anything changes can only produce the same answer.
    """
    store, q = _sunk(tmp_path)                     # raises and then sets down
    q.offer("test:other", "test", "other.py", verification="a test passes")
    q.finish("test:other", worked=True, note="its condition already held")

    why = settled.held_down(store, "work:test:other")
    assert "was closed" in why and "other.py" in why


def test_a_closed_unit_comes_back_when_its_target_changes(tmp_path):
    """Intention: not a tombstone. A test unit closes because something proved
    the artifact; if that proof is later dropped the evidence moves and the
    work is real again, which is exactly what should raise it."""
    store, q = _sunk(tmp_path)
    q.offer("test:other", "test", "other.py", verification="a test passes")
    q.finish("test:other", worked=True, note="proved")
    assert settled.held_down(store, "work:test:other")
    store.assert_fact("other.py", "has", attr="verified_by", value="tests/test_other.py")
    assert settled.held_down(store, "work:test:other") == ""


def test_the_two_settled_states_say_which_one_they_were(tmp_path):
    """Intention: "we already learned this" reads differently depending on what
    was learned, and a person reading the skip should not have to guess which."""
    store, q = _sunk(tmp_path)
    assert "was set down" in settled.held_down(store, "work:test:part")


def test_forgetting_the_shape_lets_the_item_be_raised_again(tmp_path):
    """Intention: THE PAIR TO `remember`, and it lives in the same file for the
    same reason — one module owns this attribute. Without the forgetting, a
    correction that reopens an item leaves the reading behind and the item is
    open and still unreachable, which is no correction at all."""
    store, q = _sunk(tmp_path)
    assert settled.held_down(store, "work:test:part")

    ended = settled.forget(store, "work:test:part", "the reading was taken "
                                                    "against a check that has changed")
    assert ended == 1
    assert not store.current(subject="work:test:part", attr=settled.SHAPE)
    store.close()


def test_the_queue_is_the_one_door_that_reopens_a_settled_item(tmp_path):
    """Intention: the mirror of `finish`. The queue is the one writer of a work
    item's state — the standing rule taken after 118 subject/attribute pairs
    were found holding two live answers — so reopening is a queue operation and
    not something a correction does to the store behind its back."""
    store, q = _sunk(tmp_path)

    said = q.reopen("test:part", "the check that closed this has changed")
    assert said["state"] == "open" and said["shape_forgotten"] == 1
    assert store.current(subject="work:test:part", attr="state")[0]["value"] == "open"
    assert settled.held_down(store, "work:test:part") == ""
    assert any(item["item"] == "work:test:part" for item in q.open_items())
    store.close()
