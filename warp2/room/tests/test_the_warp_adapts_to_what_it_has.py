# WARP3/warp2/room/tests/test_the_warp_adapts_to_what_it_has.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_warp_adapts_to_what_it_has.py
#  Used by   : pytest.
#  Uses      : warp2/room/{inline,machine,mine,peaks}.py, warp2/record/supervisor.py,
#              projects/behemoth_eye/eye/keeping.py (fenced_line, machine).
#  Description:
#    The WARP checks what it has and adjusts:
#      - a step run inside the runner has its growth kept; one that grows the
#        runner more than a bare child costs runs in a child next time; when
#        the room is short after it, memory is given back;
#      - a step's child is handed its room and the processor threads standing
#        idle, so the work inside can size itself (a thread count a person set
#        is left alone);
#      - inside a fenced child the Eye lets pairs go before the fence, by the
#        room it was given: more room keeps more.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if it
#    doesn't have enough, it needs to adjust. If it has more, it needs to adjust
#    to that ... adaptive all the way down to the hardware." (BUILD_LOG 1482.)
# ============================================================================
from __future__ import annotations

import os

from warp2.room.budget import Budget
from warp2.room.inline import InlineGrowth
from warp2.room.machine import idle_threads, thread_env
from warp2.room.mine import ROOM_ENV, my_room
from warp2.room.peaks import Peaks

MB = 2 ** 20


class _Stop:
    """Intention: a stop never raised."""

    def raised(self):
        return False


def test_a_step_that_took_nothing_lowers_its_need_halfway(tmp_path):
    """Intention: 800 MB then nothing: the need goes to 400; a step never measured taking nothing is not written."""
    peaks = Peaks(tmp_path / "peaks.json")
    peaks.record("inline:x", 800 * MB)
    peaks.record("inline:x", 0)
    assert peaks.need("inline:x") == 400 * MB
    assert peaks.record("inline:never", 0) == {} and peaks.need("inline:never") == 0


def test_an_inline_step_that_grew_the_runner_is_kept_and_memory_given_back_when_the_room_is_short(tmp_path):
    """Intention: 50 MB grown by the step; with 10 MB of room left, 30 MB is given back; with plenty, nothing is."""
    for room, gives in ((10 * MB, True), (8192 * MB, False)):
        peaks = Peaks(tmp_path / f"p{room}.json")
        sizes = {"now": 100 * MB}
        given = []

        def give_back():
            given.append(1)
            sizes["now"] = 120 * MB
        growth = InlineGrowth(peaks, "fill", budget=Budget(free=lambda r=room: r, owed=lambda: 0, held=lambda: 0),
                              give_back=give_back, own=lambda: sizes["now"])
        sizes["now"] = 150 * MB
        said = growth.ended()
        assert said["grew_mb"] == 50 and peaks.need("inline:fill") == 50 * MB
        assert bool(given) == gives and said["gave_back_mb"] == (30 if gives else 0)


def test_a_step_that_grows_the_runner_more_than_a_child_costs_is_run_in_a_child(tmp_path):
    """Intention: a cheap step is inline until it is measured to grow the runner past a bare child's size."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor
    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics")
    deadlines = sup.deadlines
    for _ in range(5):
        deadlines.observe("cheap", 0.0001)
    assert not sup.should_isolate("cheap")
    child = sup.child_memory()
    assert 0 < child < (1 << 62)
    sup.peaks.record("inline:cheap", child * 2)
    assert sup.should_isolate("cheap")
    print(f"\n  [OK] a bare child holds {child / MB:.0f} MB; a step growing the runner by twice that goes to a child")


def _said():
    """Intention: what a child was handed."""
    return {name: os.environ.get(name) for name in (ROOM_ENV, "WARP3_THREADS")}


def test_a_child_is_handed_its_room_and_the_idle_threads(tmp_path):
    """Intention: the room given and a thread count reach the child; the runner's own settings are as they were."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor

    class _Roomy:
        """Intention: 3 GB of room, given at once."""

        def wait_for(self, need, stop):
            return {"room": 3072 * MB, "need": need, "waited": 0.0, "fits": True, "halted": False}

    state = tmp_path / "state"
    before = os.environ.get(ROOM_ENV)
    got = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=_Roomy()).run(
        "said", _said, isolate=True)
    assert got["outcome"] == "ok" and got["value"][ROOM_ENV] == str(3072 * MB)
    assert int(got["value"]["WARP3_THREADS"] or os.environ.get("WARP3_THREADS") or 0) >= 1
    assert os.environ.get(ROOM_ENV) == before


def test_threads_follow_the_idle_cores_and_a_hand_set_count_is_kept():
    """Intention: 8 cores 75% busy gives 2; fully busy still 1; idle gives all; a person's own setting is kept."""
    assert idle_threads(cores=8, busy=75.0) == 2
    assert idle_threads(cores=8, busy=100.0) == 1 and idle_threads(cores=8, busy=0.0) == 8
    assert thread_env(3, environ={"OMP_NUM_THREADS": "6"}) == {"MKL_NUM_THREADS": "3", "WARP3_THREADS": "3"}


def test_my_room_is_what_was_handed_else_what_is_free(monkeypatch):
    """Intention: inside a child, what it holds now and what new work may take now (BUILD_LOG 2301: read again
    each time, not the number of its first second) - the room handed only when it cannot read itself; outside, a
    measured number."""
    from warp2.room import mine
    from warp2.room.budget import Budget
    monkeypatch.setenv(ROOM_ENV, str(123 * MB))
    room = Budget(free=lambda: 10 * MB, owed=lambda: 4 * MB, held=lambda: 0)
    assert my_room(room, held=50 * MB) == 56 * MB
    monkeypatch.setattr(mine, "_held_by_me", lambda: None)
    assert my_room(room) == 123 * MB
    monkeypatch.delenv(ROOM_ENV)
    assert my_room() >= 0


def test_inside_a_fenced_child_the_eye_lets_pairs_go_before_the_fence(monkeypatch):
    """Intention: the line is this process plus one measured pair against the room handed; the tighter line wins."""
    import pytest
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye import keeping
    monkeypatch.setitem(keeping.ROOM, "let_go", 4)
    monkeypatch.setitem(keeping.ROOM, "freed_kb", 4 * 1024 * 10)
    monkeypatch.setattr(keeping, "_private_bytes", lambda: 500 * MB)
    monkeypatch.setenv(ROOM_ENV, str(505 * MB))
    assert keeping.fenced_line() == (510 * MB, 505 * MB)
    import warp2.work.background_room as room
    monkeypatch.setattr(room, "background_room", lambda: type("R", (), {"line": lambda self: (8 * 1024 * MB, 16 * 1024 * MB)})())
    assert keeping.machine("cpu") == (510 * MB, 505 * MB)
    monkeypatch.setenv(ROOM_ENV, str(4096 * MB))
    assert keeping.machine("cpu") == (8 * 1024 * MB, 16 * 1024 * MB)
    monkeypatch.delenv(ROOM_ENV)
    assert keeping.fenced_line() is None


def _model(folder, size: int, saved: str = "bfloat16"):
    """Intention: a model folder with one weight file of `size` bytes, saved as `saved`."""
    import json
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(json.dumps({"torch_dtype": saved}), encoding="utf-8")
    with open(folder / "model.safetensors", "wb") as f:
        f.truncate(size)
    return folder


def test_a_model_is_placed_by_what_is_free_card_memory_or_disk(tmp_path):
    """Intention: 2 GB of bfloat16 weights: on a 3 GB card all on it; 1 GB card + 2 GB room split; less than that,
    the rest from disk; loaded as float32 it is measured twice as big."""
    from warp2.room.split_load import loaded_bytes, placement
    gb = 2 ** 30
    model = _model(tmp_path / "m", 2 * gb)
    assert loaded_bytes(model, "float32") == 4 * gb
    assert placement(model, "bfloat16", tmp_path / "off", room=8 * gb, card=3 * gb)["where"] == "card"
    split = placement(model, "bfloat16", tmp_path / "off", room=2 * gb, card=1 * gb)
    assert split["where"] == "card and memory" and split["kwargs"]["max_memory"] == {0: gb, "cpu": 2 * gb}
    disk = placement(model, "bfloat16", tmp_path / "off", room=gb // 2, card=gb // 2)
    assert disk["where"] == "split to disk" and (tmp_path / "off" / "m").is_dir()
    assert placement(model, "float32", tmp_path / "off", room=8 * gb, card=0) == {"where": "memory", "size": 4 * gb,
                                                                                 "kwargs": {}}
    assert placement(model, "float32", tmp_path / "off", room=gb, card=0)["kwargs"]["max_memory"] == {"cpu": gb}
