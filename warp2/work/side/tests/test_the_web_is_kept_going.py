# WARP3/warp2/work/side/tests/test_the_web_is_kept_going.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_web_is_kept_going.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/{kg_checks,kg_own_layers}.py; warp2/room/{side_step_jobs,store_step_jobs}.py;
#              warp2/store/{store,notes,checks}.py.
#  Description:
#    The three passes find the notes by who wrote them and read each once: a clean note is marked on the note
#    and not read again until it is written again; a pass's own finding is never read. New notes written wake
#    the combining and the passes, in the runner and in spare memory, even when their last turn said nothing
#    was left. The passes are a side step done in spare memory too.
#  User intention (Andrew, 2026-12-03 23:01): "Then correct it and do not leave things like that form not on".
# ============================================================================
from __future__ import annotations

from warp2.record.kept_file import write_kept
from warp2.room import side_step_jobs
from warp2.room.odd_job import room_folder
from warp2.room.store_step_jobs import SharedStandIn
from warp2.store import checks, notes
from warp2.store.store import Store
from warp2.work.side import kg_own_layers
from warp2.work.side.kg_checks import READ, KgChecksStep, StandsAsAsked


def _store(tmp_path):
    """Intention: a small store with one clean note and one note a pass will doubt."""
    store = Store(tmp_path / "store", run="web", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("finding:one", "has", attr="kind", value="finding")
    clean = notes.write(store, "finding:one", "the warp's own reading", says="a careful reading",
                        proves="that this much holds", does_not_prove="that anything more does",
                        infers="that the next step is worth taking")
    doubted = notes.write(store, "finding:one", "maker:eye", says="a reading", proves="that the thing holds")
    return store, clean, doubted


def test_the_passes_read_each_note_once_and_again_only_when_it_is_written_again(tmp_path):
    """Intention: a turn works on what has not been read; a clean note is not read for ever."""
    store, clean, doubted = _store(tmp_path)
    try:
        said_lines = []
        step = KgChecksStep(SharedStandIn(tmp_path, store, said_lines.append))
        assert KgChecksStep._waiting(store, notes, checks) == sorted([clean, doubted])
        first = step.body()
        assert first["checked"] == 2 and first["waiting"] == 0 and first["contenders_written"] >= 1
        assert {row["subject"] for row in store.current(attr=READ)} == {clean, doubted}
        assert KgChecksStep._waiting(store, notes, checks) == [], "the findings are not read; the read are not read again"
        from warp2.train.outputs import Outputs
        graded = Outputs.for_state(tmp_path).rows("graded")
        assert sorted(str(row.get("passed")) for row in graded) == ["False", "True"], \
            "a note with a fault is a wrong on its writer's record, a clean one a pass"
        assert any("no limit" in str(row.get("faults")) for row in graded)
        assert step.body()["checked"] == 0 and not step.behind()
        notes.write(store, "finding:one", "the warp's own reading", says="a careful reading, written again",
                    proves="that this much holds", does_not_prove="that anything more does")
        assert KgChecksStep._waiting(store, notes, checks) == [clean]
    finally:
        store.close()


def test_what_a_note_stands_on_is_asked_from_the_note(tmp_path):
    """Intention: the ring is looked for from the note, with no reading of the whole graph."""
    store, clean, _doubted = _store(tmp_path)
    try:
        stands = StandsAsAsked(store, ("derives",))
        assert stands and stands.get(clean) == {"finding:one"} and stands.get("finding:one") == ()
        store.assert_fact("finding:one", "derives", clean)
        assert "it stands on something that stands on it" in checks.logic_faults(
            notes.read(store, clean), StandsAsAsked(store, ("derives",)), clean)
    finally:
        store.close()


def test_new_notes_wake_the_combining_and_the_passes_here_and_in_spare_memory(tmp_path):
    """Intention: a layer above that said nothing was left has work again the moment notes are written under it."""
    for verb in ("combine_the_layers", "check_the_inference_web"):
        kg_own_layers.say_waiting(tmp_path, verb, 0)
        assert not kg_own_layers.waiting_said(tmp_path, verb)
    write_kept(room_folder(tmp_path) / side_step_jobs.SAID,
               {"combine_the_layers": {"wrote": 0, "groups_still_waiting": 0},
                "check_the_inference_web": {"checked": 0, "waiting": 0}})
    assert not side_step_jobs.has_more(tmp_path, "combine_the_layers")
    kg_own_layers.notes_were_written(tmp_path)
    assert kg_own_layers.waiting_said(tmp_path, "combine_the_layers")
    assert kg_own_layers.waiting_said(tmp_path, "check_the_inference_web")
    assert side_step_jobs.has_more(tmp_path, "combine_the_layers")
    assert side_step_jobs.has_more(tmp_path, "check_the_inference_web")
    assert "check_the_inference_web" in side_step_jobs.BODIES
    assert side_step_jobs.more_left("check_the_inference_web", {"waiting": 3})
    assert not side_step_jobs.more_left("check_the_inference_web", {"waiting": 0})
