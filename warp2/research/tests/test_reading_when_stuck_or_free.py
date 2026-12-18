# WARP3/warp2/research/tests/test_reading_when_stuck_or_free.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_reading_when_stuck_or_free.py
#  Used by   : pytest.
#  Uses      : warp2/research/wonder.py, warp2/research/need.py,
#              warp2/work/queue.py, warp2/store/store.py.
#  Description:
#    Two reasons to read, held to what they promise: being stuck raises a
#    question about the thing it was stuck on, free time raises a few about
#    open work nothing has looked into, and neither asks the same thing twice.
#  User intention (Andrew, 2026-09-07):
#    "It should be able to do research about anything it is stuck on or has the
#    free time to do."
# ============================================================================
from __future__ import annotations

from warp2.research.need import Needs
from warp2.research.wonder import Wonder
from warp2.store.store import Store
from warp2.work.queue import WorkQueue


def _world(tmp_path):
    store = Store(tmp_path / "state" / "store", run="w",
                  view_path=tmp_path / "view.sqlite3")
    queue = WorkQueue(store)
    return store, queue, Wonder(store, Needs(store), queue)


def test_being_stuck_raises_a_question_about_the_thing_it_was_stuck_on(tmp_path):
    """Intention: the loop sets a unit down when it cannot succeed, and until
    now the reason was written on the item and that was the end of it. It could
    fail at the same thing five times and never find out how it is normally
    done."""
    store, queue, wonder = _world(tmp_path)
    raised = wonder.stuck("projects/thing/shrink.py", "no module to test against")
    assert raised.startswith("need:")
    open_needs = Needs(store).open_needs()
    assert len(open_needs) == 1
    assert open_needs[0]["about"] == "projects/thing/shrink.py"
    assert "shrink.py" in open_needs[0]["question"]
    assert open_needs[0]["seeded_by"] == "stuck: no module to test against"


def test_free_time_reads_about_open_work_nothing_has_looked_into(tmp_path):
    """Intention: a pass that closes nothing used to sleep or stop. Free time is
    time to read, so it goes to the open work no question has been asked about
    yet."""
    store, queue, wonder = _world(tmp_path)
    for number in range(5):
        queue.offer(item_id=f"work:build:part{number}", kind="build",
                    target=f"projects/thing/part{number}.py",
                    verification="its own test passes", rank=0.5)
    spent = wonder.spare_time()
    assert spent["count"] == 3          # the bound, not the whole queue
    asked = Needs(store).open_needs()
    assert len(asked) == 3
    assert {row["seeded_by"] for row in asked} == {"there was free time"}


def test_free_time_does_not_ask_the_same_thing_twice(tmp_path):
    """Intention: this runs on every quiet pass. Without the check, every pass
    would walk the same open items and the bound would be spent re-asking
    rather than on anything new."""
    store, queue, wonder = _world(tmp_path)
    for number in range(5):
        queue.offer(item_id=f"work:build:part{number}", kind="build",
                    target=f"projects/thing/part{number}.py",
                    verification="its own test passes", rank=0.5)
    first = {row for row in wonder.spare_time()["asked"]}
    second = {row for row in wonder.spare_time()["asked"]}
    assert first and second and not (first & second)
    assert len(Needs(store).open_needs()) == 5
    assert wonder.spare_time()["count"] == 0


def test_a_question_this_tree_will_not_accept_is_not_an_error(tmp_path):
    """Intention: a need that cannot be phrased is simply not raised. Being
    stuck must never become a second way for the loop to fail."""
    store, queue, wonder = _world(tmp_path)
    assert wonder.stuck("", "") == ""
    assert Needs(store).open_needs() == []


def test_research_cannot_generate_research_about_its_own_queue(tmp_path):
    """An unanswered lookup must not spawn an unbounded chain of needs."""
    from warp2.store.unstated import Unstated
    from warp2.store.questions import Questions
    store, queue, wonder = _world(tmp_path)
    needs = Needs(store)
    original = needs.raise_need("projects/example.py", "how can this algorithm be verified")
    queue.offer(item_id="work:research:example", kind="research", target=original["need"],
                verification="the question is answered", rank=0.5)
    before = needs.standing()["asked"]
    intention = Unstated(store, Questions(store), needs).working_intention(original["need"], "research")
    assert intention["text"] == original["question"]
    assert intention["researching"] == ""
    for _ in range(5):
        assert wonder.spare_time()["count"] == 0
        assert wonder.stuck(original["need"], "lookup timed out") == ""
    assert needs.standing()["asked"] == before
