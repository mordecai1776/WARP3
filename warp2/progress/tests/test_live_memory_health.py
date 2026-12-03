# WARP3/warp2/progress/tests/test_live_memory_health.py
# Pathway   : WARP3 / progress / current memory health.
# Used by   : pytest.
# Uses      : progress/health.py and app/parts/health_card.py.
# Description: current memory stays distinct from old watcher and image samples.
# User intention: make image-worker memory pressure visible in the Nexus GUI.
import json


def test_quick_reading_carries_live_health_without_a_full_store_read(tmp_path, monkeypatch):
    from warp2.app.feed import Reader
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 6000 * 2**20)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: 900 * 2**20)
    reading = Reader(tmp_path, tmp_path / "state")._quick()
    assert reading["health"]["memory_current"]["commit_free_mb"] == 900


def test_current_commit_is_not_hidden_by_an_old_ram_snapshot(tmp_path, monkeypatch):
    from warp2.progress.health import Health
    from warp2.work import memory_gate
    from warp2.app.parts.health_card import health_lines
    control = tmp_path / "control"
    control.mkdir()
    (control / "status.json").write_text(json.dumps({"memory_free_mb": 11000,
        "when": "2026-10-18 12:44:35"}), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    (work / "picture_device.jsonl").write_text(json.dumps({"event": "size", "t": 70,
        "private_mb": 20094}) + '\n{"event":', encoding="utf-8")
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 6000 * 2**20)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: 900 * 2**20)
    health = Health(tmp_path, clock=lambda: 100).read()
    assert health["memory_current"]["free_mb"] == 6000
    assert health["memory_current"]["commit_free_mb"] == 900
    assert health["memory_measured"]["free_mb"] == 11000
    assert health["image_memory"] == {"private_mb": 20094, "age_seconds": 30, "cascade_tags": None}
    lines = dict(health_lines(health, {}))
    assert lines["Commit headroom now"] == "900 MB"
    assert "20,094 MB" in lines["Image private (sample)"]


def test_unknown_commit_and_absent_image_are_not_reported_as_zero(tmp_path, monkeypatch):
    from warp2.progress.health import Health
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: None)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: None)
    health = Health(tmp_path, clock=lambda: 100).read()
    assert health["memory_current"]["commit_free_mb"] is None
    assert health["image_memory"]["private_mb"] is None


def test_a_wait_said_before_the_lane_was_started_again_is_not_its_last_word():
    """Intention (BUILD_LOG 2295): a lane stopped while it waited for memory never writes that the memory came back;
    after it is started again its old "waiting" must not stand as what the running lane says."""
    from warp2.progress.health import _memory_said
    low = "[WARP3] 2026-11-26 16:13:13 Low free RAM (2397 MB) against 4094 MB (room for the rest of the machine); waiting."
    started = "web lane running: research, new questions, the dataset search."
    assert _memory_said(low)["last"] == {"free_mb": 2397, "waiting": True, "tight": False}
    said = _memory_said(low + "\n" + started)
    assert said["last"] is None and said["waits"] == 1
    again = _memory_said(low + "\n" + started + "\n" + low.replace("2397", "1800"))
    assert again["last"] == {"free_mb": 1800, "waiting": True, "tight": False}


def test_a_tight_room_is_not_a_wait(monkeypatch):
    """Intention (Andrew, 2026-11-29 19:00; BUILD_LOG 2439): the runner does not wait for memory any more - a short
    room means it is running the work that sizes itself to the room. Its own words say that, and what the window
    reads must not turn them back into "paused"."""
    from warp2.progress.health import _memory_said
    tight = ("[WARP3] 2026-11-29 19:40:01 Room is tight (900 MB free against 2000 MB of room for the rest of the "
             "machine); gave back 120 MB in all, took back 0 MB of it, in 0 s; the pass runs the work that sizes "
             "itself to the room.")
    said = _memory_said(tight)
    assert said["last"] == {"free_mb": 900, "waiting": False, "tight": True}
    assert said["waits"] == 1 and said["lowest_mb"] == 900
    made = ("[WARP3] 2026-11-29 19:41:01 Room was tight (900 MB free RAM against 2000 MB of room for the rest of "
            "the machine); gave back 1200 MB of its own, which made the room; the pass goes on.")
    after = _memory_said(tight + "\n" + made)
    assert after["last"] == {"free_mb": 900, "waiting": False, "tight": False}
