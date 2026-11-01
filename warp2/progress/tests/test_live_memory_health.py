# WARP2/warp2/progress/tests/test_live_memory_health.py
# Pathway   : WARP2 / progress / current memory health.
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
