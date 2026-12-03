# WARP3/warp2/ui/tests/test_problem_web_ui.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/tests/test_problem_web_ui.py
#  Used by   : pytest
#  Uses      : warp2/ui/observer.py, warp2/ui/snapshot.py
#  Description:
#    Tests for the Problem Web Tab in the Observer Desktop GUI Cockpit.
#  User intention:
#    The same as the file it tests: see the header of warp2/ui/observer.py
#    and warp2/ui/snapshot.py.
# ============================================================================
"""Tests for the Problem Web Tab in the Observer Desktop GUI Cockpit."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
import pytest

from warp2.ui.observer import ObserverWindow
from warp2.ui.snapshot import ObserverSnapshot


def test_problem_web_in_snapshot(tmp_path: Path):
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    snapshot = ObserverSnapshot(root, state).gather()
    assert "problem_web" in snapshot
    pweb = snapshot["problem_web"]
    assert "total_incidents" in pweb
    assert "hotspots" in pweb
    assert "pillars" in pweb


def test_problem_web_tab_widgets(tmp_path: Path, monkeypatch):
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

        # Check Tab
        tab_names = [app.notebook.tab(i, "text") for i in range(app.notebook.index("end"))]
        assert "Problem Web" in tab_names

        # Check Problem Web Widgets
        assert hasattr(app, "lbl_pweb_incidents")
        assert hasattr(app, "tree_pweb_hotspots")
        assert hasattr(app, "tree_pweb_tax")
        assert hasattr(app, "ent_pweb_input")
        assert hasattr(app, "btn_pweb_check")
        assert hasattr(app, "lbl_pweb_diag_result")

        # Test diagnostic check interaction
        app.var_pweb_input.set("while True: x = 1")
        app._on_pweb_check_clicked()
        res_text = app.lbl_pweb_diag_result.cget("text")
        assert "Infinite Loop" in res_text or "Logic" in res_text
        assert "batch:loop_invariants" in res_text

        # Test mock refresh
        mock_snapshot = {
            "problem_web": {
                "total_incidents": 5,
                "hotspots": [
                    {
                        "name": "Infinite Loop",
                        "tier": "base",
                        "occurrences": 3,
                        "remediation_batch": "batch:loop_invariants",
                    }
                ],
                "pillars": [],
                "root": {
                    "id": "problem:general",
                    "name": "General Error",
                    "tier": "root",
                    "occurrences": 5,
                    "children": [],
                },
            }
        }
        app._latest = mock_snapshot
        app._refresh()

        assert "5" in app.lbl_pweb_incidents.cget("text")
        children = app.tree_pweb_hotspots.get_children()
        assert len(children) == 1
        item_vals = app.tree_pweb_hotspots.item(children[0], "values")
        assert item_vals[0] == "Infinite Loop"
        assert item_vals[2] == "3"

    finally:
        app.close()
