# WARP3/warp2/sweep/tests/test_sweep.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/tests/test_sweep.py
#  Used by   : the test suite.
#  Uses      : warp2/sweep/{work_sweep,kg_sweep,archive,made_by_the_loop}.py,
#              warp2/store/store.py, warp2/work/queue.py.
#  Description:
#    The doctor's sweep: a file the loop wrote that cannot work is archived
#    and its build reopened, a person's file is never touched, and the KG's
#    echoes and orphans are marked untrue while real concepts stay.
#  User intention (Andrew, 2026-09-24): "a doctor sweep of the work and the kg
#    to get rid of slop."
# ============================================================================
from __future__ import annotations

import hashlib
import json


def _store(tmp_path):
    """Intention: a real store and queue in a scratch state folder."""
    from warp2.store.store import Store, store_home
    from warp2.work.queue import WorkQueue
    store = Store(store_home(tmp_path / "state"), run="sweep")
    return store, WorkQueue(store)


def _loop_wrote(tmp_path, path: str, code: str) -> None:
    """Intention: the file on disk, and a receipt saying the loop wrote exactly these bytes."""
    full = tmp_path / "tree" / path
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(code.encode("utf-8"))
    lane = tmp_path / "state" / "writes" / "writes" / "writes.jsonl"
    lane.parent.mkdir(parents=True, exist_ok=True)
    with lane.open("a", encoding="utf-8") as out:
        out.write(json.dumps({"stage": "receipt", "outcome": "written", "path": path,
                              "after": hashlib.sha256(code.encode("utf-8")).hexdigest()}) + "\n")


BROKEN = "class Game:\n    def __init__(self):\n        self.score = 0\n\n    def score(self):\n        return self.score\n"


def test_the_loops_slop_is_archived_and_remade_and_a_persons_file_is_left(tmp_path):
    """Intention: only the loop's own bytes are swept; the rest is never touched."""
    from warp2.sweep.work_sweep import by_code
    store, queue = _store(tmp_path)
    try:
        _loop_wrote(tmp_path, "projects/demo/game.py", BROKEN)
        mine = tmp_path / "tree" / "projects" / "demo" / "mine.py"
        mine.write_text(BROKEN, encoding="utf-8")
        queue.offer("build:projects/demo/game.py", "build", "projects/demo/game.py", verification="v", rank=0.5)
        queue.finish("work:build:projects/demo/game.py", worked=True)
        said = by_code(tmp_path / "tree", tmp_path / "state", store, queue)
        assert [s["path"] for s in said["slop"]] == ["projects/demo/game.py"]
        assert not (tmp_path / "tree" / "projects" / "demo" / "game.py").exists() and mine.exists()
        assert list((tmp_path / "tree" / "archive" / "_slop").rglob("game.py"))
        state = store.current(subject="work:build:projects/demo/game.py", attr="state")[0]["value"]
        assert state == "open"
        assert by_code(tmp_path / "tree", tmp_path / "state", store, queue)["looked"] == 0
    finally:
        store.close()


def test_kg_echoes_and_orphans_are_marked_untrue_and_real_concepts_stay(tmp_path):
    """Intention: no word list — an echo is the warp's own prompt copied back; an orphan has nothing but a name."""
    from warp2.sweep.kg_sweep import by_code
    store, _queue = _store(tmp_path)
    try:
        store.assert_fact("concept:echo", "has", attr="name", value="a short concept the answer is or does")
        store.assert_fact("concept:lonely", "has", attr="name", value="lonely word")
        store.assert_fact("concept:heap", "has", attr="name", value="heap")
        store.assert_fact("concept:heap", "has", attr="definition", value="a tree kept in order")
        store.assert_fact("concept:queue", "has", attr="name", value="knowledge graph")
        store.assert_fact("concept:queue", "supports", "concept:heap")
        said = by_code(store)
        assert said["echoes"] == ["concept:echo"] and said["orphans"] == ["concept:lonely"]
        assert not store.current(subject="concept:echo") and not store.current(subject="concept:lonely")
        assert store.current(subject="concept:heap", attr="definition") and store.current(subject="concept:queue")
    finally:
        store.close()
