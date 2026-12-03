# WARP3/warp2/room/tests/test_each_step_is_fitted_to_the_room_the_machine_has.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_each_step_is_fitted_to_the_room_the_machine_has.py
#  Used by   : pytest.
#  Uses      : warp2/room/{budget,peaks,wait,fence}.py, warp2/record/supervisor.py.
#  Description:
#    The room is measured, not set: free less what the rest of the machine is
#    owed. A step waits while the room is growing toward its measured need,
#    starts when it fits (or when nothing more frees, saying it did not fit),
#    and is given all the room there is. With no room at all it does not start.
#    Its peak is kept: a bigger peak is believed at once, a smaller one
#    halfway. A real child run through the supervisor comes back with its
#    measured peak, and that peak is what the step needs next time.
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to
#    reasonable levels and get it to be adaptive to what it has access to. That
#    way when it is on a bigger or smaller machine it can still run."
#    (BUILD_LOG 1481.)
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.room.budget import Budget
from warp2.room.peaks import Peaks
from warp2.room.wait import RoomWait

MB = 2 ** 20


def _budget(readings):
    """Intention: a budget whose free memory and held memory follow a list, one pair per look."""
    looks = iter(readings)
    last = {}

    def take():
        """Intention: the next look, the last one again when the list runs out."""
        last.update(dict(zip(("free", "held"), next(looks, (last.get("free"), last.get("held"))))))
    state = {"free": lambda: (take(), last["free"])[1], "owed": lambda: 100 * MB, "held": lambda: last["held"]}
    return Budget(**state)


class _Stop:
    """Intention: a stop that can be raised."""

    def __init__(self, up=False):
        self.up = up

    def raised(self):
        return self.up


def test_the_room_is_what_is_free_less_what_the_rest_of_the_machine_is_owed():
    """Intention: new = free - owed; may_hold = held + new; never below nought."""
    got = Budget(free=lambda: 900 * MB, owed=lambda: 300 * MB, held=lambda: 2000 * MB).reading()
    got = {name: got[name] for name in ("free", "owed", "held", "new", "may_hold")}  # 2282: marks beside
    assert got == {"free": 900 * MB, "owed": 300 * MB, "held": 2000 * MB, "new": 600 * MB, "may_hold": 2600 * MB}
    assert Budget(free=lambda: 50 * MB, owed=lambda: 300 * MB, held=lambda: 0).reading()["new"] == 0


def test_a_step_waits_while_the_room_grows_then_is_given_all_of_it():
    """Intention: 400 MB needed; the room grows 200, 300, 500 MB; it starts at 500 with all 500."""
    slept = []
    wait = RoomWait(_budget([(300 * MB, 0), (300 * MB, 900 * MB), (400 * MB, 800 * MB), (600 * MB, 700 * MB)]),
                    sleep=slept.append, every=0)
    got = wait.wait_for(400 * MB, _Stop())
    assert got["room"] == 500 * MB and got["fits"] and len(slept) == 2 and not got["halted"]


def test_a_step_that_cannot_fit_starts_when_nothing_more_frees_and_says_so():
    """Intention: the room stops growing at 200 MB; a 900 MB step starts fenced to 200 and says it did not fit."""
    wait = RoomWait(_budget([(300 * MB, 0), (300 * MB, 900 * MB), (300 * MB, 900 * MB)]), sleep=lambda s: None,
                    every=0)
    got = wait.wait_for(900 * MB, _Stop())
    assert got["room"] == 200 * MB and not got["fits"]


def test_the_stop_ends_the_wait():
    """Intention: ALL_STOP raised while waiting gives no room and says halted."""
    wait = RoomWait(_budget([(150 * MB, 0), (300 * MB, 0)]), sleep=lambda s: None, every=0)
    assert wait.wait_for(900 * MB, _Stop(up=True))["halted"]


def test_a_peak_is_believed_at_once_when_bigger_and_halfway_when_smaller(tmp_path):
    """Intention: 800 then 1,000 then 200 MB: the need goes 800, 1,000, 600."""
    peaks = Peaks(tmp_path / "room" / "peaks.json")
    assert peaks.need("train") == 0
    peaks.record("train", 800 * MB)
    peaks.record("train", 1000 * MB)
    assert peaks.need("train") == 1000 * MB
    peaks.record("train", 200 * MB)
    assert peaks.need("train") == 600 * MB and peaks.need("other") == 0


def _grow():
    """Intention: a child that holds about 60 MB for a moment, so its peak can be seen."""
    import time
    held = bytearray(60 * 2 ** 20)
    time.sleep(0.5)
    return len(held)


def test_a_child_is_fitted_and_its_peak_kept(tmp_path):
    """Intention: run through the supervisor, a child says its room and peak, and the peak is what it needs next."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor

    class _Roomy:
        """Intention: a room of 4 GB, given at once."""

        def wait_for(self, need, stop):
            return {"room": 4096 * MB, "need": need, "waited": 0.0, "fits": True, "halted": False}

    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=_Roomy())
    got = sup.run("grow_test", _grow, isolate=True)
    assert got["outcome"] == "ok", got
    assert got["memory"]["room_mb"] == 4096 and got["memory"]["peak_mb"] >= 60
    assert Peaks(state / "room" / "peaks.json").need("grow_test") >= 60 * MB
    print(f"\n  [OK] child given 4096 MB, peaked at {got['memory']['peak_mb']} MB, kept as its need")


def test_with_no_room_at_all_a_step_does_not_start(tmp_path):
    """Intention: no room means refused, with why, and no child."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor

    class _Full:
        """Intention: nothing free beyond what the rest of the machine is owed."""

        def wait_for(self, need, stop):
            return {"room": 0, "need": need, "waited": 0.0, "fits": False, "halted": False}

    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=_Full())
    got = sup.run("grow_test", _grow, isolate=True)
    assert got["outcome"] == "refused" and "no room" in got["error"] and "child_pid" not in got


class _Ollama:
    """Intention: an Ollama holding some models, that records what it was asked to put down."""

    def __init__(self, loaded, tags=()):
        self.models = [dict(m) for m in loaded]
        self.tags = list(tags)
        self.put_down = []

    def __call__(self, path, body=None):
        if path == "/api/ps":
            return {"models": self.models}
        if path == "/api/tags":
            return {"models": self.tags}
        if path == "/api/generate" and body and body.get("keep_alive") == 0:
            self.put_down.append(body["model"])
            self.models = [m for m in self.models if m["name"] != body["model"]]
        return {}


def test_an_ollama_model_is_given_room_by_putting_the_others_down_oldest_first():
    """Intention: 3 GB wanted in a 0.5 GB room with 2 GB and 1.5 GB held: the oldest goes first, then the next."""
    gb = 2 ** 30
    from warp2.room.ollama_room import OllamaRoom
    ollama = _Ollama([{"name": "b", "size": int(1.5 * gb), "expires_at": "2026-11-09T18:05"},
                      {"name": "a", "size": 2 * gb, "expires_at": "2026-11-09T18:01"}],
                     tags=[{"name": "big", "size": 3 * gb}])
    room = OllamaRoom(call=ollama, budget=Budget(free=lambda: gb // 2, owed=lambda: 0, held=lambda: 0))
    got = room.make_room_for("big")
    assert ollama.put_down == ["a", "b"] and got["need"] == 3 * gb and got["room"] == 4 * gb
    assert got["keep_alive"] == 0


def test_an_ollama_model_already_loaded_in_a_roomy_machine_is_left_alone():
    """Intention: nothing put down, and Ollama keeps it as it would."""
    gb = 2 ** 30
    from warp2.room.ollama_room import OllamaRoom
    ollama = _Ollama([{"name": "a", "size": 2 * gb, "expires_at": "x"}])
    got = OllamaRoom(call=ollama, budget=Budget(free=lambda: 8 * gb, owed=lambda: 0, held=lambda: 0)).make_room_for("a")
    assert ollama.put_down == [] and got["keep_alive"] is None


def test_the_warps_own_model_servers_are_not_the_room_kept_for_the_rest_of_the_machine(tmp_path):
    """Intention: llama-server counts as the WARP's; a most kept for it is measured again."""
    import json
    from warp2.work.background_room import BackgroundRoom, OutsideLook

    class _P:
        def __init__(self, name):
            self.info = {"name": name}

        def cmdline(self):
            return ["x"]
    assert OutsideLook("c:/warp2")._ours(_P("llama-server.exe")) and not OutsideLook("c:/warp2")._ours(_P("game.exe"))
    kept = tmp_path / "background_room.json"
    kept.write_text(json.dumps({"most": 12 * 2 ** 30, "by": "llama-server.exe"}), encoding="utf-8")
    assert BackgroundRoom(kept, look=OutsideLook("c:/warp2")).most == 0
