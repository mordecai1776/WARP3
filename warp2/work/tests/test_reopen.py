# WARP3/warp2/work/tests/test_reopen.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_reopen.py
#  Used by   : pytest.
#  Uses      : warp2/work/reopen.py, warp2/work/queue.py, warp2/work/settled.py,
#              warp2/store/store.py, warp2/store/projects.py.
#  Description:
#    The old answers, asked the current question. A settled build unit whose
#    area is not realised comes back open; one that is realised is left alone;
#    and asking twice changes nothing the second time.
#  User intention (Andrew):
#    2026-09-11, "fold it into the loop instead." Sixty build units were closed
#    because a non-empty file existed at the path, and `settled.held_down` will
#    not raise a done unit while nothing about its target has changed — so they
#    would have stayed closed for ever. These tests hold the correction and,
#    more importantly, hold the reason it is safe to ask on every start.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.work import settled
from warp2.work.queue import DONE, OPEN, WorkQueue
from warp2.work.reopen import false_builds, reopen_false_builds


def _closed_on_bytes(tmp_path, artifact: str = "part.py"):
    """A build unit closed the way the old check closed sixty of them.

    Intention: the file is really there and really has bytes in it, because
    that was the whole of the old test. Nothing says who built it and nothing
    proves it works.
    """
    root = tmp_path / "root"
    root.mkdir()
    (root / artifact).write_text("# a stub\n", encoding="utf-8")

    store = Store(tmp_path / "state", run="reopen",
                  view_path=tmp_path / "view.sqlite3")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    store.assert_fact(artifact, "has", attr="user_intention",
                      value="hold the guard")
    queue = WorkQueue(store)
    queue.offer("build:part", "build", artifact,
                verification=f"{artifact} exists and does its job")
    queue.finish("build:part", worked=True, note="the file is there")
    return store, queue, root, artifact


def test_a_build_closed_on_bytes_alone_is_found(tmp_path):
    """Intention: bytes at a path are not a build. The unit is settled, the
    file exists, and nothing in the record says either who built it or what
    proves it — so the current question answers no."""
    store, queue, root, artifact = _closed_on_bytes(tmp_path)
    assert store.current(subject="work:build:part", attr="state")[0]["value"] == DONE

    found = false_builds(store)
    assert [row["item"] for row in found] == ["work:build:part"]
    assert artifact in found[0]["why"]
    store.close()


def test_reopening_puts_the_unit_back_and_frees_the_hold(tmp_path):
    """Intention: the closure AND the reading that held it down both have to
    end. `settled.held_down` refuses to raise a settled unit while nothing
    about its target has changed, and nothing about these targets had — which
    is why fixing the checker alone would have changed nothing visible."""
    store, queue, root, artifact = _closed_on_bytes(tmp_path)

    report = reopen_false_builds(queue)
    assert report["found"] == 1 and report["reopened"] == 1

    assert store.current(subject="work:build:part", attr="state")[0]["value"] == OPEN
    assert not store.current(subject="work:build:part", attr=settled.SHAPE)
    store.close()


def test_a_build_something_verifies_is_left_alone(tmp_path):
    """Intention: the loop must not rebuild a working thing. A hand-written
    artifact that something proves is realised, and the unit that closed on it
    closed honestly."""
    store, queue, root, artifact = _closed_on_bytes(tmp_path)
    from hashlib import sha256
    test = root / "test_part.py"
    test.write_text("from part import run\ndef test_run(): assert run() == 1\n")
    store.assert_fact(artifact, "has", attr="verified_by", value="test_part.py")
    store.assert_fact(artifact, "has", attr="verified_bytes",
                      value=sha256((root / artifact).read_bytes()).hexdigest() + ":" + sha256(test.read_bytes()).hexdigest())

    assert false_builds(store) == []
    assert reopen_false_builds(queue)["reopened"] == 0
    assert store.current(subject="work:build:part", attr="state")[0]["value"] == DONE
    store.close()


def test_asking_twice_changes_nothing_the_second_time(tmp_path):
    """THIS IS WHY THE LOOP MAY ASK ON EVERY START.

    Intention: there is no "already corrected" flag to keep, and there must not
    be one — a flag is state that has to be right, and the run of 2026-09-11
    showed what depending on somebody remembering is worth. The question simply
    cannot match a unit it has already reopened, because that unit is open.
    """
    store, queue, root, artifact = _closed_on_bytes(tmp_path)

    first = reopen_false_builds(queue)
    second = reopen_false_builds(queue)

    assert first["reopened"] == 1
    assert second == {"found": 0, "reopened": 0, "units": []}
    store.close()


def test_a_unit_with_no_artifact_is_not_touched(tmp_path):
    """Intention: an honest "" is not a failure. A unit that derives nothing is
    not a build closed on bytes; it is a unit this correction has no opinion
    about, and reaching for it would be the correction inventing work."""
    store = Store(tmp_path / "state", run="reopen",
                  view_path=tmp_path / "view.sqlite3")
    store.assert_fact("work:build:nowhere", "has", attr="state", value=DONE)

    assert false_builds(store) == []
    store.close()


def test_sunk_build_is_not_reopened_by_recovery(tmp_path):
    """Intention: failed work stays down across run boundaries."""
    store, queue, root, artifact = _closed_on_bytes(tmp_path)
    queue.reopen("build:part", "retry once")
    queue.finish("build:part", worked=False, note="failed its behavior test")
    assert reopen_false_builds(queue)["reopened"] == 0
    assert settled.held_down(store, "work:build:part")
    store.close()


def test_write_receipt_does_not_prove_behavior(tmp_path):
    """Intention: accepting code must not close a build without a test."""
    store, queue, root, artifact = _closed_on_bytes(tmp_path)
    store.assert_fact(artifact, "has", attr="built_by", value="work:build:part")
    assert reopen_false_builds(queue)["reopened"] == 1
    store.close()
