# WARP3/warp2/ui/tests/test_environment.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/tests/test_environment.py
#  Used by   : pytest
#  Uses      : warp2.ui.environment, warp2.ui.micro_systems, warp2.ui.observer
#  Description:
#    Verification suite for Global vs. User environments, adaptive salience
#    escalation, threat detection, and situational micro-systems.
#  User intention (Andrew):
#    "What everyone should see should be the mean but what I see should be
#    adjusted to what I need to complete what I need to do... keep it a min for
#    everyone and on that note it should be adaptive. Systems should show more
#    importance when things are wrong."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
import pytest

from warp2.ui.environment import (
    AdaptiveSalienceEngine,
    EnvironmentMode,
    EnvironmentProfile,
    OperatorPersona,
    SalienceLevel,
    ThreatEvent,
)
from warp2.ui.micro_systems import (
    ASTSyntaxProbe,
    DiffInspectorProbe,
    KnowledgeEgoProbe,
    MicroSystemRegistry,
    ModelFlawRadar,
    VRAMHardwareProbe,
)


def test_environment_profile_defaults_and_serialization(tmp_path: Path):
    """Test default profile values, dictionary conversion, and disk persistence."""
    prof = EnvironmentProfile()
    assert prof.mode == EnvironmentMode.USER_FOCUS
    assert prof.active_persona == OperatorPersona.GENERAL
    assert prof.auto_escalate is True
    assert prof.adaptive_escalation_enabled is True
    assert "ast_syntax" in prof.pinned_micro_systems

    d = prof.to_dict()
    assert d["mode"] == EnvironmentMode.USER_FOCUS
    assert d["auto_escalate"] is True

    # Save to disk
    state_dir = tmp_path / "state"
    prof.mode = EnvironmentMode.GLOBAL_MEAN
    prof.active_persona = OperatorPersona.ARCHITECT
    prof.save(state_dir)

    target_file = state_dir / "user_environment.json"
    assert target_file.exists()
    loaded_json = json.loads(target_file.read_text(encoding="utf-8"))
    assert loaded_json["mode"] == EnvironmentMode.GLOBAL_MEAN
    assert loaded_json["active_persona"] == OperatorPersona.ARCHITECT

    # Load back
    loaded_prof = EnvironmentProfile.load(state_dir)
    assert loaded_prof.mode == EnvironmentMode.GLOBAL_MEAN
    assert loaded_prof.active_persona == OperatorPersona.ARCHITECT

    # Load from non-existent directory falls back to default
    empty_prof = EnvironmentProfile.load(tmp_path / "empty_dir")
    assert empty_prof.mode == EnvironmentMode.USER_FOCUS


def test_adaptive_salience_nominal():
    """Test that a healthy nominal snapshot returns NOMINAL salience and zero abnormal threats."""
    nominal_snapshot = {
        "halted": False,
        "worker_running": True,
        "gate": {"status": "PASS"},
        "problem_web": {"total_incidents": 0, "hotspots": []},
        "model_analysis": [{"model": "llama-70b", "success_rate": 0.95, "total_trials": 10}],
    }
    level, threats, rec_tools = AdaptiveSalienceEngine.evaluate(nominal_snapshot)
    assert level == SalienceLevel.NOMINAL
    assert len(threats) == 1
    assert threats[0].level == SalienceLevel.NOMINAL
    # Intention: the nominal card no longer claims the gate was verified (#123).
    assert threats[0].title == "● NOTHING TO REPORT"
    assert "verified" not in threats[0].description
    assert len(rec_tools) == 0


def test_adaptive_salience_critical_halt():
    """Test that an emergency stop produces a CRITICAL salience threat."""
    halted_snapshot = {
        "halted": True,
        "halted_why": "Emergency invariant stop tripped",
        "worker_running": False,
        "gate": {"status": "PASS"},
    }
    level, threats, rec_tools = AdaptiveSalienceEngine.evaluate(halted_snapshot)
    assert level == SalienceLevel.CRITICAL
    assert len(threats) >= 1
    top = threats[0]
    assert top.level == SalienceLevel.CRITICAL
    assert top.remediation_action == "resume"
    assert "diff_inspector" in rec_tools


def test_adaptive_salience_quality_gate_rejection():
    """Test that gate rejections escalate to WARNING salience with AST recommendations."""
    gate_failed_snapshot = {
        "halted": False,
        "worker_running": True,
        "gate": {"status": "SLOP_DETECTED"},
    }
    level, threats, rec_tools = AdaptiveSalienceEngine.evaluate(gate_failed_snapshot)
    assert level == SalienceLevel.WARNING
    assert len(threats) >= 1
    top = threats[0]
    assert "QUALITY GATE" in top.title
    assert "ast_syntax" in rec_tools


def test_adaptive_salience_defect_hotspot_and_model_flaw():
    """Test that recurring hotspots and degraded model performance generate prioritized threats."""
    troubled_snapshot = {
        "halted": False,
        "worker_running": True,
        "gate": {"status": "PASS"},
        "problem_web": {
            "total_incidents": 5,
            "hotspots": [
                {"name": "Infinite Loop Invariant", "tier": "pillar", "occurrences": 4, "remediation_batch": "batch:inv_fix"}
            ],
        },
        "model_analysis": [
            {"model": "qwen-coder", "success_rate": 0.40, "total_trials": 8, "signature_flaws": ["ast_loop_leak"]}
        ],
    }
    level, threats, rec_tools = AdaptiveSalienceEngine.evaluate(troubled_snapshot)
    assert level == SalienceLevel.WARNING
    assert len(threats) >= 2
    # First threat should be the pillar defect
    assert "DEFECT HOTSPOT" in threats[0].title
    assert threats[0].remediation_action == "apply_batch"
    # Second threat should be the degraded model
    assert "DEGRADED MODEL" in threats[1].title


def test_situational_micro_systems_probes():
    """Test all 5 situational micro-system probes and registry."""
    all_defs = MicroSystemRegistry.get_all()
    assert len(all_defs) >= 5
    ids = [d.id for d in all_defs]
    assert "ast_syntax" in ids
    assert "model_flaw" in ids
    assert "knowledge_ego" in ids
    assert "vram_hardware" in ids
    assert "diff_inspector" in ids

    # 1. AST Syntax Probe
    res_valid = ASTSyntaxProbe.validate_code("def foo(x):\n    return x * 2\n")
    assert res_valid["valid"] is True
    assert res_valid["node_count"] > 0

    res_invalid = ASTSyntaxProbe.validate_code("def broken(:\n    pass")
    assert res_invalid["valid"] is False
    assert "SyntaxError" in res_invalid["message"]

    # 2. Model Flaw Radar
    flaw_depths = ModelFlawRadar.recommend_depths(["syntax_error", "infinite_loop"])
    assert flaw_depths["logic"] >= 3
    assert flaw_depths["structural"] >= 3

    # 3. Knowledge Ego Probe
    mock_kg_snap = {
        "knowledge_graph": {
            "nodes": [
                {"id": "warp2.store.Store", "name": "Store", "kind": "module", "description": "Unified ledger and store"},
                {"id": "warp2.lens.Equalizer", "name": "Equalizer", "kind": "lens", "description": "Depth lens tuner"},
            ]
        }
    }
    kg_res = KnowledgeEgoProbe.query_concept("store", mock_kg_snap)
    assert kg_res["match_count"] == 1
    assert kg_res["top_matches"][0]["id"] == "warp2.store.Store"

    # 4. VRAM Hardware Probe
    mock_models = [
        {"name": "m1", "context_budget": 65536},
        {"name": "m2", "context_budget": 131072},
    ]
    vram_info = VRAMHardwareProbe.calculate_footprint(mock_models)
    assert vram_info["loaded_model_count"] == 2
    assert vram_info["total_context_tokens"] == 196608
    assert vram_info["models_with_budget"] == 2
    # Intention: no invented KV-cache figure; the card reads the machine or
    # says it is not measured (#123).
    assert "estimated_kv_vram_gb" not in vram_info
    assert set(vram_info) >= {"graphics_memory_total_gb", "graphics_memory_used_gb"}

    # 5. Diff Inspector Probe
    mock_projs = [
        {"name": "warp2", "python_files": 38},
        {"name": "game_player", "python_files": 12},
    ]
    diff_info = DiffInspectorProbe.inspect_projects(mock_projs)
    assert diff_info["active_projects"] == 2
    assert diff_info["total_files"] == 50
    # Intention: it never inspected a diff, so it no longer answers whether
    # anything is ready for the gate (#123).
    assert "ready_for_gate" not in diff_info


def test_observer_environment_lens_and_escalation_ui(tmp_path: Path, monkeypatch):
    """Test ObserverWindow mode switching, escalation banner, and micro dock integration."""
    import tkinter as tk
    from warp2.ui.observer import ObserverWindow

    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    try:
        app = ObserverWindow(root, state)
    except tk.TclError:
        pytest.skip("Tkinter display not available in current environment")
        return

    try:
        app.tk_root.withdraw()

        # Check widgets exist
        assert hasattr(app, "cmb_env_mode")
        assert hasattr(app, "frame_escalation_banner")
        assert hasattr(app, "frame_micro_dock")
        assert hasattr(app, "_micro_buttons")

        # Test switching to Boardroom Horizon
        app.cmb_env_mode.set("🏛️ Boardroom Horizon (The Mean)")
        app._on_env_mode_changed()
        assert app.environment_profile.mode == EnvironmentMode.GLOBAL_MEAN
        assert "BOARDROOM HORIZON" in app.title_lbl.cget("text")
        # In Boardroom mode, micro dock is unmanaged to keep cognitive load minimal
        assert app.frame_micro_dock.winfo_manager() != "pack"

        # Test switching to Subsystem Architect Persona
        app.cmb_env_mode.set("📐 Subsystem Architect")
        app._on_env_mode_changed()
        assert app.environment_profile.mode == EnvironmentMode.USER_FOCUS
        assert app.environment_profile.active_persona == OperatorPersona.ARCHITECT
        assert "ARCHITECT" in app.title_lbl.cget("text")
        # In Operator Focus, micro dock is packed
        assert app.frame_micro_dock.winfo_manager() == "pack"

        # Test Threat Escalation Banner trigger
        threat_snapshot = {
            "halted": True,
            "halted_why": "Safety limit exceeded",
            "worker_running": False,
            "gate": {"status": "PASS"},
            "ledger": {"done": 10, "open": 2, "sunk": 0, "total": 12, "share_done": 0.83},
            "recent": [],
            "models": [],
            "open_items": [],
            "projects": [],
        }
        app._latest = threat_snapshot
        app._refresh()

        # Banner should now be managed by pack with CRITICAL styling
        assert app.frame_escalation_banner.winfo_manager() == "pack"
        assert "CRITICAL" in app.lbl_escalation_badge.cget("text")

        # Test Dismiss action
        app._on_escalation_dismiss_clicked()
        assert app.frame_escalation_banner.winfo_manager() != "pack"

        # Test Escalation Remediation Action
        app._refresh()
        assert app._active_threat is not None
        app._on_escalation_action_clicked()
        # Remediating halt navigates to trajectory/overview tab
        current_tab_title = app.notebook.tab(app.notebook.select(), "text")
        assert current_tab_title in ("Activity Trajectory", "System Map")

    finally:
        app.close()


def test_an_unreadable_store_is_never_shown_as_healthy():
    """Intention: found 2026-10-09 (check G6). The cockpit never looked at
    `could_not_read`, so a snapshot that could not read the store evaluated
    to "System Healthy"."""
    from warp2.ui.environment import AdaptiveSalienceEngine, SalienceLevel
    level, threats, _ = AdaptiveSalienceEngine.evaluate(
        {"could_not_read": ["the ledger, from the store: OSError('locked')"]})
    assert level != SalienceLevel.NOMINAL
    assert any("COULD NOT READ" in t.title for t in threats)
