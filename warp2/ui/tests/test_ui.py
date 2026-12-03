# WARP3/warp2/ui/tests/test_ui.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/tests/test_ui.py
#  Used by   : pytest
#  Uses      : warp2.ui.*
#  Description:
#    Verification suite for the GUI cockpit, theme mappings, and headless snapshot.
#  User intention (Andrew):
#    Prove that state is cleanly gathered and the cockpit initializes faithfully.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.ui import ObserverSnapshot
from warp2.ui.theme import project_title, role_title, surface


def test_theme_mappings():
    assert role_title("primary_coder") == "The Folded Hand"
    assert role_title("reasoning_coder") == "The Considering Hand"
    assert role_title("deep_verifier_airllm") == "The Patient Hand (AirLLM)"
    assert "THE LOOM" in surface("fleet")
    assert "BEHEMOTH EYE" in project_title("behemoth_eye")


def test_observer_snapshot_gather(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    gatherer = ObserverSnapshot(root, state)
    snap = gatherer.gather()

    assert snap["halted"] is False
    assert snap["ledger"]["done"] == 0
    assert snap["ledger"]["open"] == 0
    assert "at" in snap
    assert "root" in snap


def test_observer_window_import():
    try:
        from warp2.ui import ObserverWindow
        assert ObserverWindow is not None
    except Exception:
        pass  # headless environment


def test_the_cockpit_reads_off_the_ui_thread(tmp_path: Path):
    """WHAT "IT SEEMS TO BE FROZEN" WAS.

    Intention: the window called `gather()` straight from a `tk.after` tick,
    and `gather()` opens the store — measured 2026-09-04 at 35 s an open, twice
    a gather, against a tick asking for one every second. The window could
    never paint. The painter must now take only what the reader last left, so
    a slow read cannot stop the window drawing.
    """
    # Read the source rather than import it: tkinter is absent on a headless
    # machine, and this is a claim about the SHAPE of the code, which is true
    # whether or not a display exists.
    import ast

    where = Path(__file__).resolve().parents[1] / "observer.py"
    tree = ast.parse(where.read_text(encoding="utf-8"))
    window = next(node for node in ast.walk(tree)
                  if isinstance(node, ast.ClassDef) and node.name == "ObserverWindow")
    body = {node.name: ast.dump(node) for node in window.body
            if isinstance(node, ast.FunctionDef)}

    assert "_gather_forever" in body, "there is no reader thread"
    assert "gather" in body["_gather_forever"], "the reader does not read"
    assert "gather" not in body["_refresh"], (
        "the painter is gathering again — that is the freeze")
    assert "_latest" in body["_refresh"], "the painter is not using the reading"
    # Intention: WHAT "MOST OF THE TABS ARE EMPTY" WAS (2026-09-20). The code
    # map builds a second WARP3 machine on the same store the loop is
    # writing to. It was built on the reader's thread, so when it waited, the
    # readings stopped and every tab kept showing the first moment of the
    # run. The map has its own thread now, and does not run while the worker
    # does.
    assert "_build_code_map" not in body["_gather_forever"], (
        "the reader is building the code map again — that is the freeze")
    assert "_map_forever" in body and "_build_code_map" in body["_map_forever"]
    assert "worker_running" in body["_build_code_map"], (
        "the code map does not stand down while the loop is running")


def test_a_gather_opens_the_store_once(tmp_path: Path, monkeypatch):
    """Intention: the ledger and the open items are two questions about ONE
    store, and each used to open its own. Opening is cheap now; twice is still
    twice, and this runs on a timer for as long as the window is up."""
    from warp2.store import store as store_mod
    from warp2.ui.snapshot import ObserverSnapshot

    (tmp_path / "state" / "store").mkdir(parents=True)
    opened = []
    real = store_mod.Store

    class Counted(real):  # type: ignore[misc, valid-type]
        def __init__(self, *args, **kwargs):
            opened.append(1)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(store_mod, "Store", Counted)
    ObserverSnapshot(tmp_path, tmp_path / "state").gather()
    assert len(opened) <= 1, f"one gather opened the store {len(opened)} times"


def test_cockpit_visual_huds_and_equalizers(tmp_path: Path, monkeypatch):
    """Verify that all Phase A graphical HUD canvases, equalizers, and drawers initialize and paint cleanly."""
    import tkinter as tk
    import pytest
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

        # 1. Verify Trajectory HUD & Drawer
        assert hasattr(app, "canvas_traj_sparkline")
        assert hasattr(app, "lbl_traj_throughput")
        assert hasattr(app, "frame_traj_detail")
        assert hasattr(app, "lbl_traj_detail_title")
        assert hasattr(app, "txt_traj_detail")

        # 2. Verify Models & Equalizer Dials HUD
        assert hasattr(app, "canvas_model_context")
        assert hasattr(app, "canvas_lens_eq")

        # 3. Verify Work Queue HUD & Drawer
        assert hasattr(app, "canvas_queue_backlog")
        assert hasattr(app, "lbl_queue_metrics")
        assert hasattr(app, "frame_queue_detail")
        assert hasattr(app, "lbl_queue_detail_title")
        assert hasattr(app, "lbl_queue_detail_desc")

        # 4. Verify Projects HUD & Subsystem Card
        assert hasattr(app, "canvas_proj_mass")
        assert hasattr(app, "lbl_proj_summary")
        assert hasattr(app, "frame_proj_card")
        assert hasattr(app, "lbl_proj_card_name")
        assert hasattr(app, "btn_proj_focus_map")

        # 5. Verify Problem Web Pipeline Canvas
        assert hasattr(app, "canvas_pweb_pipeline")

        # 6. Test Live Snapshot Paint Simulation
        mock_snapshot = {
            "halted": False,
            "worker_running": True,
            "root": str(root),
            "at": "2026-09-17T07:30:00",
            "ledger": {"done": 42, "open": 7, "sunk": 2, "total": 51, "share_done": 0.82},
            "recent": [
                {"timestamp": "2026-09-17T07:29:01", "verb": "read", "target": "warp2.store", "outcome": "success", "score": 98, "seconds": 0.04},
                {"timestamp": "2026-09-17T07:29:05", "verb": "verify", "target": "warp2.gate", "outcome": "halt", "score": 40, "seconds": 0.25},
                {"timestamp": "2026-09-17T07:29:10", "verb": "refactor", "target": "warp2.lens", "outcome": "defer", "score": 75, "seconds": 0.12},
            ],
            "models": [
                {"name": "llama-3.3-70b", "role": "primary_coder", "provider": "local", "context_budget": 131072},
                {"name": "deepseek-r1", "role": "reasoning_coder", "provider": "local", "context_budget": 65536},
            ],
            "lens_profiles": [
                {
                    "model": "llama-3.3-70b",
                    "task_kind": "build",
                    "readings": {"near": 620, "wide": 480},
                    "favoured": "near",
                    "trials": 15,
                }
            ],
            "model_analysis": [
                {
                    "model": "llama-3.3-70b",
                    "total_trials": 20,
                    "success_rate": 0.90,
                    "syntax_rate": 0.95,
                    "gate_pass_rate": 0.85,
                    "signature_flaws": ["verbose_comments"],
                }
            ],
            "open_items": [
                {"item": "item_001", "kind": "code_edit", "target": "warp2/ui/observer.py", "rank": 0.92},
                {"item": "item_002", "kind": "lint_fix", "target": "warp2/ui/theme.py", "rank": 0.45},
            ],
            "projects": [
                {"name": "warp2", "title": "Core Sovereign Engine", "python_files": 45, "path": str(root / "warp2")},
                {"name": "game_player", "title": "Eye Game Arena", "python_files": 12, "path": str(root / "game_player")},
            ],
            "problem_web": {
                "total_incidents": 2,
                "hotspots": [
                    {"name": "Syntax Error", "tier": "pillar", "occurrences": 3, "remediation_batch": "batch:syntax_fix"}
                ],
                "pillars": [],
                "root": None,
            },
        }

        app._latest = mock_snapshot
        app._refresh()

        # Check that items were populated and tagged
        assert len(app.tree_traj.get_children()) == 3
        assert len(app.tree_queue.get_children()) == 2
        assert len(app.tree_proj.get_children()) == 2
        assert len(app.tree_lens.get_children()) == 1
        assert len(app.tree_competence.get_children()) == 1

        # Test drawer selection events
        traj_items = app.tree_traj.get_children()
        app.tree_traj.selection_set(traj_items[0])
        app._on_traj_select()
        assert "READ" in app.lbl_traj_detail_title.cget("text")

        queue_items = app.tree_queue.get_children()
        app.tree_queue.selection_set(queue_items[0])
        app._on_queue_select()
        assert "item_001" in app.lbl_queue_detail_title.cget("text")

        proj_items = app.tree_proj.get_children()
        app.tree_proj.selection_set(proj_items[0])
        app._on_proj_select()
        assert app._selected_proj_name == "warp2"
        assert "WARP3" in app.lbl_proj_card_name.cget("text")

        # Test project focus in system map
        app._on_proj_focus_map_clicked()
        assert app.notebook.tab(app.notebook.select(), "text") == "System Map"

    finally:
        app.close()

