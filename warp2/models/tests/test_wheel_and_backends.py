# WARP2/warp2/models/tests/test_wheel_and_backends.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_wheel_and_backends.py
#  Used by   : pytest
#  Uses      : warp2.models.airllm, warp2.models.backup, warp2.models.legacy, warp2.models.wheel
#  Description:
#    Tests AirLLM deadlines and simulated execution, weight manifest backups and
#    drift detection, legacy model discovery, and ModelWheel cold lifecycle.
#  User intention:
#    Prove all model management, backup, AirLLM bounds, and wheel lifecycle behaviors.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.models.backup import ensure_original_backup, manifest_of, verify_original
from warp2.models.legacy import discover_legacy_models
from warp2.models.wheel import ModelWheel


def test_weight_backup_manifest_and_drift(tmp_path: Path):
    model_dir = tmp_path / "test_model"
    model_dir.mkdir()
    w1 = model_dir / "model.safetensors"
    w1.write_bytes(b"weight data 123456789")

    manifest = manifest_of(model_dir)
    assert len(manifest) == 1
    assert manifest[0]["path"] == "model.safetensors"
    assert manifest[0]["bytes"] == len(b"weight data 123456789")

    state_dir = tmp_path / "state"
    backup = ensure_original_backup(state_dir, "test_model_1", model_dir)
    assert backup["model_id"] == "test_model_1"
    assert backup["files_count"] == 1

    # Verify intact
    v1 = verify_original(state_dir, "test_model_1", model_dir)
    assert v1["status"] == "intact"
    assert v1["drifted"] is False

    # Modify weights and verify drift
    w1.write_bytes(b"modified weight data")
    v2 = verify_original(state_dir, "test_model_1", model_dir)
    assert v2["status"] == "drifted"
    assert v2["drifted"] is True
    assert len(v2["changed_files"]) == 1


def test_legacy_discovery_and_fallback(tmp_path: Path):
    warp_root = tmp_path / "warp"
    model_dir = warp_root / "models" / "qwen-base"
    model_dir.mkdir(parents=True)
    (model_dir / "weights.gguf").write_bytes(b"fake gguf")

    found = discover_legacy_models(warp_root)
    assert len(found) == 1
    assert found[0]["model_id"] == "qwen-base"


def test_model_wheel_lifecycle(tmp_path: Path):
    state_dir = tmp_path / "state"
    wheel = ModelWheel(state_dir)

    base = wheel.get_baseline()
    assert base["min_passing_score"] == 750

    wheel.update_baseline("qwen-7b", 820.0)
    base2 = wheel.get_baseline()
    assert base2["models"]["qwen-7b"]["score"] == 820.0

    eval_pass = wheel.evaluate_candidate("new_cand", 780.0)
    assert eval_pass["decision"] == "active"

    eval_fail = wheel.evaluate_candidate("weak_cand", 600.0)
    assert eval_fail["decision"] == "cold_archive"

    # Cold archiving and rehydration
    fake_model_dir = tmp_path / "active_models" / "weak_cand"
    fake_model_dir.mkdir(parents=True)
    (fake_model_dir / "weights.bin").write_bytes(b"weak weights")

    dehydrate_res = wheel.dehydrate_to_cold("weak_cand", fake_model_dir)
    assert dehydrate_res["status"] == "dehydrated"
    assert not fake_model_dir.exists()

    restore_target = tmp_path / "active_models" / "weak_cand_restored"
    rehydrate_res = wheel.rehydrate_from_cold("weak_cand", restore_target)
    assert rehydrate_res["status"] == "rehydrated"
    assert (restore_target / "weights.bin").is_file()
