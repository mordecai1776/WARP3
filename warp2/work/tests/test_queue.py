# WARP3/warp2/work/tests/test_queue.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_queue.py
#  Used by   : pytest.
#  Uses      : warp2/work/queue.py, warp2/store/store.py.
#  Description:
#    Holds the queue to the one thing it exists for: work cannot pile up faster
#    than it is finished, and the loop is told so.
#  User intention (Andrew):
#    185 built against 20,172 open. Little's Law says an unbounded queue is not
#    a queue with a long wait — it is the decision that waiting time has no
#    ceiling. These tests are that decision reversed.
# ============================================================================
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest

from warp2.store.store import Store
from warp2.work import queue as queue_mod
from warp2.work.owner import owner_of
from warp2.work.queue import Refused, WorkQueue


def _queue(tmp_path, **kwargs):
    store = Store(tmp_path / "state", run="q", view_path=tmp_path / "view.sqlite3")
    return store, WorkQueue(store, **kwargs)


def test_work_that_cannot_say_how_it_will_be_checked_is_refused(tmp_path):
    """Intention: objective misspecification, refused at the door. `NEEDS_BUILD`
    with no stated test is a wish, not work — and most of WARP's 20,172 open
    items are exactly that."""
    store, q = _queue(tmp_path)
    with pytest.raises(Refused) as refused:
        q.offer("i1", "build", "part.py", verification="")
    assert "how it will be checked" in str(refused.value)
    assert q.open_items() == []


def test_a_full_queue_refuses_the_source(tmp_path, monkeypatch):
    """THE SENTENCE THAT MAKES 20,172 IMPOSSIBLE.

    Intention: back-pressure has to be felt by whatever produces the work. A
    refusal that is logged and swallowed is the unbounded queue again with
    extra steps.
    """
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 3)
    store, q = _queue(tmp_path)
    for i in range(3):
        q.offer(f"i{i}", "build", f"p{i}.py", "pytest")
    with pytest.raises(Refused) as refused:
        q.offer("one_too_many", "build", "p9.py", "pytest")
    assert "queue is full" in str(refused.value)
    assert "finish something" in str(refused.value)
    assert len(q.open_items()) == 3


def test_finishing_is_the_only_thing_that_makes_room(tmp_path, monkeypatch):
    # Intention: the pressure the whole design rests on. The loop's rate is not
    # something it reports — it is the record of what it actually closed.
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 2)
    store, q = _queue(tmp_path)
    q.offer("a", "build", "a.py", "pytest")
    q.offer("b", "build", "b.py", "pytest")
    with pytest.raises(Refused):
        q.offer("c", "build", "c.py", "pytest")
    q.finish("a", worked=True)
    assert q.offer("c", "build", "c.py", "pytest")["accepted"] is True


def test_the_bound_is_derived_from_what_actually_gets_finished(tmp_path, monkeypatch):
    """LITTLE'S LAW, AS A TEST.

    Intention: nobody chooses the capacity. Finish rate times the wait we are
    willing to promise — so a loop that finishes more may hold more, and one
    that finishes nothing may hold almost nothing.
    """
    monkeypatch.setattr(queue_mod, "WINDOW_HOURS", 10.0)
    monkeypatch.setattr(queue_mod, "MIN_SPAN_HOURS", 10.0)
    store, q = _queue(tmp_path, target_wait_hours=10.0)
    for i in range(6):
        q.offer(f"i{i}", "build", f"p{i}.py", "pytest")
        q.finish(f"i{i}", worked=True)
    room = q.capacity("build")
    # six finished over ten hours = 0.6/hour; promised wait ten hours.
    assert room["basis"] == "measured"
    assert room["items"] == 6


def test_a_loop_that_finishes_nothing_may_hold_almost_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(queue_mod, "WINDOW_HOURS", 10.0)
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 3)
    store, q = _queue(tmp_path, target_wait_hours=1.0)
    for i in range(3):
        q.offer(f"i{i}", "build", f"p{i}.py", "pytest")
    for i in range(3):
        q.finish(f"i{i}", worked=False)     # sunk, not done
    # Intention: sinking work is not finishing it, so it buys no room.
    assert q.throughput()["basis"] == "unmeasured"
    assert q.capacity()["items"] == 3


def test_the_best_ranked_work_comes_next_and_ties_go_to_the_oldest(tmp_path):
    # Intention: rank decides, and age breaks ties — so an item cannot sit
    # behind a stream of equals forever, which is the starvation the old
    # queue's cooling mechanism was trying to prevent the hard way.
    store, q = _queue(tmp_path)
    q.offer("first", "build", "a.py", "pytest", rank=0.5)
    q.offer("second", "build", "b.py", "pytest", rank=0.5)
    q.offer("best", "build", "c.py", "pytest", rank=0.9)
    assert q.next()["item"] == "work:best"
    q.finish("best")
    assert q.next()["item"] == "work:first"


def test_choosing_the_next_thing_is_cheap(tmp_path, monkeypatch):
    """DEFECT 2, AS A TEST.

    Intention: WARP recomputed every item's share against every candidate on
    every pop. Two of its tests could not complete eight pops in sixty seconds.
    Here the open set is bounded by the capacity, so the choice is a sort over
    a few dozen rows — and the bound is what makes that true, not cleverness.
    """
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 60)
    store, q = _queue(tmp_path)
    for i in range(60):
        q.offer(f"i{i}", "build", f"p{i}.py", "pytest", rank=i / 100.0)
    started = time.monotonic()
    for _ in range(8):
        item = q.next()
        q.finish(item["item"])
    assert time.monotonic() - started < 10.0


def test_a_finished_item_leaves_the_queue_without_being_removed(tmp_path):
    # Intention: the queue is a question, not a container. Nothing is deleted;
    # the state simply supersedes, and the history stays readable.
    store, q = _queue(tmp_path)
    q.offer("a", "build", "a.py", "pytest")
    q.finish("a", worked=True, note="tests green")
    assert q.open_items() == []
    states = [f["value"] for f in store.history("work:a") if f["attr"] == "state"]
    assert states == ["open", "done"]


def test_the_ledger_is_the_loops_own_scoreboard(tmp_path):
    # Intention: the audit's second rule — a change is only an improvement if
    # this moves. WARP could count these and nothing ever read them.
    store, q = _queue(tmp_path)
    for i in range(4):
        q.offer(f"i{i}", "build", f"p{i}.py", "pytest")
    q.finish("i0", worked=True)
    q.finish("i1", worked=False)
    ledger = q.ledger()
    assert ledger["done"] == 1 and ledger["open"] == 2 and ledger["sunk"] == 1
    assert ledger["share_done"] == 0.25


def test_a_rank_moves_with_a_reason_that_can_be_read_afterwards(tmp_path):
    store, q = _queue(tmp_path)
    q.offer("a", "build", "a.py", "pytest", rank=0.1)
    q.rerank("a", 0.8, why="its neighbours started passing")
    assert q.next()["rank"] == 0.8
    reasons = [f["value"] for f in store.history("work:a") if f["attr"] == "rank_reason"]
    assert reasons == ["its neighbours started passing"]


def test_work_is_attached_to_the_thing_it_is_about(tmp_path):
    # Intention: the item derives from its target, so the context slice and the
    # tag network reach the work from the thing and the thing from the work.
    store, q = _queue(tmp_path)
    q.offer("a", "build", "kg/store.py", "pytest")
    assert store.current(subject="work:a", relation="derives")[0]["object"] == "kg/store.py"


def test_one_kind_finishing_quickly_does_not_buy_room_for_another(tmp_path, monkeypatch):
    """THE BOUND IS PER KIND, AND THE SOAK IS WHY.

    Intention: different work has different service times, and one rate for all
    of them is the wrong number for every one. Measured over forty passes:
    describing is fast, so thirty-eight quick describes measured a rate that
    opened the bound to its ceiling — and the bound is the thing that stops
    twenty thousand SLOW build items being raised. A rate measured on cheap
    work must not set the bound that expensive work then fills.
    """
    monkeypatch.setattr(queue_mod, "WINDOW_HOURS", 10.0)
    monkeypatch.setattr(queue_mod, "MIN_SPAN_HOURS", 10.0)
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 2)
    store, q = _queue(tmp_path, target_wait_hours=10.0)
    for i in range(20):
        q.offer(f"d{i}", "describe", f"thing{i}", "it is findable")
        q.finish(f"d{i}", worked=True)
    assert q.capacity("describe")["items"] > 2
    # And `build`, which has finished nothing, is still on its starting ration.
    assert q.capacity("build")["basis"] == "unmeasured"
    assert q.capacity("build")["items"] == 2
    q.offer("b0", "build", "a.py", "it exists")
    q.offer("b1", "build", "b.py", "it exists")
    try:
        q.offer("b2", "build", "c.py", "it exists")
    except queue_mod.Refused as refusal:
        assert "full for build" in str(refusal)
    else:
        raise AssertionError("a third build was taken on a describe's rate")


def test_a_rate_is_measured_over_the_time_it_actually_took(tmp_path, monkeypatch):
    """FOUND BY A FORTY-PASS SOAK, AND IT COLLAPSED THE BOUND TO ONE.

    Intention: dividing by the whole window says a system that has been running
    for thirty seconds and finished eight things does 0.05 an hour — so the
    moment the rate became measurable the bound fell to a single item, and a
    loop that had just proved it could work was told it could not have any.
    The window is how far back to LOOK; the span is how long it took.
    """
    monkeypatch.setattr(queue_mod, "WINDOW_HOURS", 168.0)
    monkeypatch.setattr(queue_mod, "MIN_SPAN_HOURS", 0.25)
    store, q = _queue(tmp_path, target_wait_hours=24.0)
    for i in range(8):
        q.offer(f"d{i}", "describe", f"thing{i}", "it is findable")
        q.finish(f"d{i}", worked=True)
    rate = q.throughput("describe")
    assert rate["basis"] == "measured"
    # Eight in well under the floor, so the floor decides: 8 / 0.25h = 32/hour.
    assert rate["hours"] == 0.25
    assert round(rate["per_hour"]) == 32
    # Not 8/168 = 0.048, which would have given a capacity of one.
    assert q.capacity("describe")["items"] > 1


def test_a_project_is_not_a_unit_of_work(tmp_path):
    """FOUND BY READING THE DOCTOR'S OWN OUTPUT.

    Intention: `state` is a plain attribute that anything may carry, and a
    project has `state = open` for its own reasons — so the queue counted six
    projects as six open work items and the ledger counted them too. The same
    shape as the tag network retiring things that were not tags: a word that
    belongs to one part is not that part's private word.
    """
    from warp2.store.projects import Projects
    store, q = _queue(tmp_path)
    board = Projects(store, tmp_path / "tree")
    board.open("APEX", intention="the architecture")
    assert q.open_items() == []
    assert q.ledger()["open"] == 0

    q.offer("test:a.py", "test", "a.py", "a test exists for a.py")
    assert [item["kind"] for item in q.open_items()] == ["test"]
    assert q.ledger()["open"] == 1
    # And a project held or finished does not move the ledger either.
    board.hold("APEX", "waiting on the encoding question")
    assert q.ledger()["open"] == 1


def test_a_lower_ranked_kind_is_not_starved_for_ever(tmp_path):
    """THE DEFECT THAT MADE 80 OF 80 UNITS THE SAME KIND.

    Intention: measured on the 2026-08-29..09-04 run. `test` is worth 0.60 and
    `connect` 0.55, sorting was by rank alone, so every unit the loop took was
    a `test` while 16 to 19 `connect` items sat open over their own capacity —
    refusing sourcing every pass and unable to drain. Waiting has to be worth
    something, and it has to be a gradient rather than a rotation: the item is
    passed over while its wait is short and takes the turn once it is long.
    """
    store, q = _queue(tmp_path, target_wait_hours=24.0)
    q.offer("waiting", "connect", "sym", "something depends on it", rank=0.55)
    q.offer("fresh", "test", "part.py", "a test passes", rank=0.60)
    assert q.next()["item"] == "work:fresh"

    # The same two items, with the lower-ranked one having waited a day.
    long_ago = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    store.assert_fact("work:waiting", "has", attr="raised", value=long_ago)
    assert q.next()["item"] == "work:waiting"


def test_a_turn_just_taken_is_not_a_wait(tmp_path):
    """THE 45 CONSECUTIVE TURNS ON ONE ITEM, ENDED.

    Intention: the same run took `work:test:project:adaptive_layers_by_
    attention` 45 times in a row, because a failed attempt left its rank
    exactly where it was and it won the next sort by the same margin. The wait
    is measured from the last turn, so an attempt puts an item back behind
    whatever else has been waiting.
    """
    store, q = _queue(tmp_path, target_wait_hours=24.0)
    long_ago = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
    for name in ("first", "second"):
        q.offer(name, "test", f"{name}.py", "a test passes", rank=0.60)
        store.assert_fact(f"work:{name}", "has", attr="raised", value=long_ago)
    taken = q.next()["item"]
    # An attempt is what settlement writes; it is also the record of a turn.
    store.assert_fact(taken, "has", attr="attempts", value="1")
    assert q.next()["item"] != taken


def test_an_unreadable_stamp_does_not_make_the_queue_unorderable(tmp_path):
    """Intention: a timestamp that will not parse means "no measured wait", not
    an exception in the middle of the sort. The same reading `_number` makes of
    a rank that will not parse, for the same reason."""
    store, q = _queue(tmp_path)
    q.offer("odd", "test", "part.py", "a test passes", rank=0.60)
    store.assert_fact("work:odd", "has", attr="raised", value="not a time")
    assert q.next()["item"] == "work:odd"
    assert q.worth(q.open_items()[0]) == pytest.approx(0.60)


def test_a_turn_is_recorded_apart_from_an_attempt(tmp_path):
    """Intention: a unit nobody could be seated for must not spend one of its
    three attempts on the machine's condition — but something has to say it was
    picked up, or its wait never moves and it is handed back for ever. Two
    facts, because they answer two questions."""
    store, q = _queue(tmp_path)
    q.offer("one", "test", "part.py", "a test passes", rank=0.60)
    q.touch("one")
    assert store.current(subject="work:one", attr="touched")
    assert not store.current(subject="work:one", attr="attempts")
    assert q.open_items()[0]["touched"]


def test_the_same_unit_is_not_handed_back_twice_running(tmp_path):
    """THE STALL THAT A GRADIENT CANNOT PREVENT ON ITS OWN.

    Intention: a turn resets an item to its own rank, so the highest-ranked
    open unit simply wins again. Measured 2026-09-04 with no model seatable:
    one `confirm` unit taken on nine passes in a row while twenty others
    waited. Waiting does overtake eventually, but at the real ranks that is 32
    hours against a queue promising 24 — so the promise was what broke.
    """
    store, q = _queue(tmp_path)
    q.offer("rich", "confirm", "step", "a receipt arrives", rank=0.70)
    q.offer("poor", "describe", "thing", "it is findable", rank=0.30)
    first = q.next()["item"]
    assert first == "work:rich"
    q.touch(first)
    assert q.next()["item"] == "work:poor", "the top unit did not step aside"
    q.touch("poor")
    assert q.next()["item"] == "work:rich", "and it comes straight back"


def test_a_queue_of_one_still_hands_that_one_back(tmp_path):
    """Intention: the rule is "step aside for somebody", not "wait your turn"
    — with nothing else open there is nobody to starve, and refusing the only
    unit there is would be a loop that stops working when it is nearly done."""
    store, q = _queue(tmp_path)
    q.offer("only", "test", "part.py", "a test passes", rank=0.60)
    q.touch("only")
    assert q.next()["item"] == "work:only"


def test_every_project_itself_and_its_duties_get_a_turn(tmp_path, monkeypatch):
    """THE MACHINE MAY NOT SPEND A SITTING ON ONE PROJECT (#126).

    Intention: Andrew, 2026-09-20, after a week in which 36 of 45 build
    attempts were one project's: "make sure it works on all of the projects
    each run", "and itself as well as the rest of its duitys". Rank alone
    cannot promise that — the highest-ranked project wins every sort. So the
    same gradient the queue already applies to a waiting UNIT is applied to a
    waiting OWNER: a project just worked on stops outbidding one that has
    waited. Nothing is reserved; a rested owner simply climbs.
    """
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 40)
    store, q = _queue(tmp_path)
    owners = {
        "one": "projects/one/part.py",
        "two": "projects/two/part.py",
        "itself": "warp2/work/part.py",
        "duty": "need:abc",
    }
    for name, target in owners.items():
        q.offer(f"i_{name}", "build" if name != "duty" else "research", target, "pytest")
        # Intention: the first project is ranked highest, so without the owner
        # lift it would win every single turn.
        q.rerank(f"i_{name}", 0.9 if name == "one" else 0.4)

    served = []
    for _ in range(8):
        item = q.next()
        assert item is not None
        served.append(owner_of(item["target"], item["kind"]))
        q.touch(item["item"])
        time.sleep(0.01)

    # Intention: every owner is worked, not only the highest-ranked one.
    assert set(served) == {"projects/one", "projects/two", "warp2 (itself)", "duty: research"}
    # Intention: and no owner takes more than its share of the turns.
    assert max(served.count(owner) for owner in set(served)) <= 3
    store.close()


def test_an_owner_is_a_project_the_warp_itself_or_a_duty():
    """Intention: one name per owner, read from the target it already has."""
    assert owner_of("projects/behemoth_eye/eye/eye.py", "build") == "projects/behemoth_eye"
    assert owner_of("warp2/work/loop.py", "test") == "warp2 (itself)"
    assert owner_of("need:abc", "research") == "duty: research"
    assert owner_of("", "") == "duty: work"


def test_the_proof_of_an_accepted_build_takes_the_builds_place(tmp_path, monkeypatch):
    """Intention (2026-09-25): a full test queue cannot refuse an accepted build's proof, and the build waits on it.

    Measured: the test kind stayed full, every proof was refused, and no
    build closed after 2026-09-23 — each accepted file was built again until
    it sank.
    """
    from warp2.work.prove_next import after_build, owed
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 1)
    store, q = _queue(tmp_path)
    q.offer("test:warp2/x.py", "test", "warp2/x.py", "pytest", rank=0.1)
    q.offer("build:projects/p/a.py", "build", "projects/p/a.py", "a.py realises it", rank=0.9)
    with pytest.raises(Refused):
        q.offer("test:other", "test", "other", "pytest")
    store.assert_fact("projects/p/a.py", "has", attr="built_by", value="work:build:projects/p/a.py")
    asked = owed(store, q)
    assert asked == ["projects/p/a.py"]
    assert {i["item"] for i in q.open_items()} >= {"work:test:projects/p/a.py", "work:build:projects/p/a.py"}
    assert q.next()["item"] != "work:build:projects/p/a.py"
    assert owed(store, q) == []
    assert after_build(store, q, "projects/p/a.py")["offered"] is False
    store.close()


def test_owed_proofs_read_the_areas_once(tmp_path, monkeypatch):
    """Intention: every area's artifact is read once per pass, however many builds are owed a proof (67 s for 63 on 2026-09-25)."""
    from warp2.work import prove_next
    store, q = _queue(tmp_path)
    for n in range(6):
        store.assert_fact(f"area:p/a{n}", "has", attr="artifact", value=f"projects/p/a{n}.py")
        q.offer(f"build:projects/p/a{n}.py", "build", f"projects/p/a{n}.py", f"a{n} realises it")
        store.assert_fact(f"projects/p/a{n}.py", "has", attr="built_by", value=f"work:build:projects/p/a{n}.py")
    reads = {"n": 0}
    real = store.current

    def counted(*args, **kwargs):
        if kwargs.get("attr") == "artifact" and not kwargs.get("subject"):
            reads["n"] += 1
        return real(*args, **kwargs)
    monkeypatch.setattr(store, "current", counted)
    # Intention (2026-11-22): the areas' artifacts are read from the attribute's own columns now (store.said_now_of);
    # that read is counted the same way.
    real_columns = store.attributed

    def counted_columns(attr):
        if attr == "artifact":
            reads["n"] += 1
        return real_columns(attr)
    monkeypatch.setattr(store, "attributed", counted_columns)
    asked = prove_next.owed(store, q)
    assert sorted(asked) == [f"area:p/a{n}" for n in range(6)]
    assert reads["n"] == 1
    store.close()


def test_user_requested_work_is_done_until_it_passes_and_notifies(tmp_path):
    """User intention (Andrew, 2026-09-26):

    "lets have it make a thing to do that is done until it passes when the user ask for it
    and have it get back to the user when it is done. We should have this be the case when ever
    the user ask for something."
    """
    from warp2.ask.thread import Thread
    store, q = _queue(tmp_path)
    item_id = "work:revise:projects/my_tool/feature.py"
    q.offer(item_id, "revise", "projects/my_tool/feature.py", "pytest passes")
    store.assert_fact(item_id, "has", attr="requested_by", value="user")
    store.assert_fact(item_id, "has", attr="user_intention", value="add audio synthesizer")
    store.assert_fact(item_id, "has", attr="until_it_passes", value="true")

    # 1. Attempt fails: should keep item open rather than sinking, and post in-progress to Thread
    res1 = q.finish(item_id, worked=False, note="pytest failed on first attempt")
    assert res1["state"] == "open"
    turns = Thread(tmp_path / "state").recent(limit=10)
    assert len(turns) >= 1
    assert "Continuing until it passes" in turns[-1]["said"]
    assert "add audio synthesizer" in turns[-1]["said"]

    # 2. Subsequent attempt passes: should close as done and notify completion to Thread
    res2 = q.finish(item_id, worked=True, note="pytest passed")
    assert res2["state"] == "done"
    turns = Thread(tmp_path / "state").recent(limit=10)
    assert len(turns) >= 2
    assert "what you asked for" in turns[-1]["said"]
    assert "All tests and gate verifications passed" in turns[-1]["said"]
    store.close()

