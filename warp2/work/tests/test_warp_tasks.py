# WARP2/warp2/work/tests/test_warp_tasks.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_warp_tasks.py
#  Used by   : pytest.
#  Uses      : warp2/work/warp_tasks.py, warp2/work/user_tasks.py,
#              warp2/store/store.py, warp2/work/queue.py.
#  Description:
#    Tests for autonomous internal warp tasks, pathway separation, and
#    verification stringency.
#  User intention (Andrew, 2026-09-27):
#    "make it its own pathway and make something smaller that just shows a min
#    of them below it for warp task like that and have them follow the same
#    striengent path as user task. They should be seprate though to define
#    user task as the thing to interact with and the others to be dealt with
#    by the warp."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.store.store import Store
from warp2.work.queue import WorkQueue
from warp2.work.user_tasks import get_user_tasks
from warp2.work.warp_tasks import enforce_warp_task_stringency, get_warp_tasks


def test_task_panel_releases_its_connection_but_not_a_borrowed_store(tmp_path, monkeypatch):
    """Intention: repeated panel reads release SQLite resources without breaking a shared store."""
    import sqlite3
    import pytest
    from warp2.work import warp_tasks
    state = tmp_path / "state"
    original = Store(state, view_path=tmp_path / "owned.sqlite3")
    original.close()
    opened = []
    def open_store(path):
        store = Store(path, view_path=tmp_path / "owned.sqlite3")
        opened.append(store)
        return store
    monkeypatch.setattr(warp_tasks, "Store", open_store)
    assert get_warp_tasks(state) == []
    with pytest.raises(sqlite3.ProgrammingError):
        opened[-1].view.db.execute("SELECT 1")
    borrowed = open_store(state)
    try:
        assert get_warp_tasks(state, store=borrowed) == []
        assert borrowed.view.db.execute("SELECT 1").fetchone()[0] == 1
    finally:
        borrowed.close()


def test_task_panel_closes_owned_connection_when_the_read_fails(tmp_path, monkeypatch):
    """Intention: a failed task refresh must not leak a connection or conceal the read error."""
    import sqlite3
    import pytest
    from warp2.work import warp_tasks
    state = tmp_path / "state"
    Store(state, view_path=tmp_path / "failed.sqlite3").close()
    opened = []
    def open_store(path):
        store = Store(path, view_path=tmp_path / "failed.sqlite3")
        opened.append(store)
        return store
    def failed_read(queue):
        raise RuntimeError("read failed")
    monkeypatch.setattr(warp_tasks, "Store", open_store)
    monkeypatch.setattr(WorkQueue, "open_items", failed_read)
    with pytest.raises(RuntimeError, match="read failed"):
        get_warp_tasks(state)
    with pytest.raises(sqlite3.ProgrammingError):
        opened[-1].view.db.execute("SELECT 1")


def test_warp_tasks_pathway_separation_and_stringency(tmp_path: Path) -> None:
    """User intention (Andrew, 2026-09-27):

    "clean it out make it its own pathway and make something smaller that just
    shows a min of them below it for warp task like that and have them follow
    the same striengent path as user task. They should be seprate though to
    define user task as the thing to interact with and the others to be dealt
    with by the warp."
    """
    store_dir = tmp_path / "state" / "store"
    store_dir.mkdir(parents=True)
    store = Store(store_dir)
    queue = WorkQueue(store)

    # 1. Offer an autonomous internal warp skill item
    skill_subj = "work:build:projects/skills/code/ring_buffer.py"
    queue.offer(skill_subj, "build", "projects/skills/code/ring_buffer.py",
                verification="Realises ring buffer with unit tests")
    store.assert_fact(skill_subj, "has", attr="requested_by", value="warp")
    store.assert_fact(skill_subj, "has", attr="until_it_passes", value="true")

    # 2. Offer an autonomous split refactoring item
    split_subj = "work:split:projects/adaptive/trainer.py"
    queue.offer(split_subj, "split", "projects/adaptive/trainer.py",
                verification="Splits trainer under 500 lines without breaking tests")
    store.assert_fact(split_subj, "has", attr="requested_by", value="warp")
    store.assert_fact(split_subj, "has", attr="until_it_passes", value="true")

    # 3. Offer a user-tasked work item (requested by user)
    user_subj = "work:revise:projects/game/main.py"
    queue.offer(user_subj, "revise", "projects/game/main.py",
                verification="User requested audio update")
    store.assert_fact(user_subj, "has", attr="requested_by", value="user")
    store.assert_fact(user_subj, "has", attr="user_intention", value="Make player jump higher")
    store.assert_fact(user_subj, "has", attr="until_it_passes", value="true")

    # 4. Check Warp Tasks Pathway:
    # Must retrieve autonomous warp tasks (skill and split) and strictly enforce until_it_passes=True
    warp_tasks = get_warp_tasks(tmp_path / "state", store=store, limit=5)
    warp_ids = [t["id"] for t in warp_tasks]

    assert skill_subj in warp_ids
    assert split_subj in warp_ids
    # User-tasked item MUST NOT appear in warp tasks
    assert user_subj not in warp_ids

    for t in warp_tasks:
        # Stringent verification contract
        assert t["until_it_passes"] is True
        assert t["autonomous"] is True
        assert t["status"] in ("in_progress", "retrying_until_passes")

    # 5. Check User Tasks Pathway:
    # Must contain the user-tasked item, and strictly exclude the autonomous warp tasks
    user_tasks = get_user_tasks(tmp_path / "state", store=store)
    active_user_ids = [t["id"] for t in user_tasks["active"]]

    assert user_subj in active_user_ids
    assert skill_subj not in active_user_ids
    assert split_subj not in active_user_ids


def test_enforce_warp_task_stringency(tmp_path: Path) -> None:
    store_dir = tmp_path / "state" / "store"
    store_dir.mkdir(parents=True)
    store = Store(store_dir)

    target_subj = "projects/skills/logic/contraposition.py"
    enforce_warp_task_stringency(store, target_subj, verification="All logic tests pass")

    # Verify facts asserted in store
    state_facts = store.current(subject=target_subj, attr="state")
    assert state_facts and state_facts[-1]["value"] == "open"

    req_facts = store.current(subject=target_subj, attr="requested_by")
    assert req_facts and req_facts[-1]["value"] == "warp"

    until_facts = store.current(subject=target_subj, attr="until_it_passes")
    assert until_facts and until_facts[-1]["value"] == "true"
