# WARP3/design/tests/test_the_clarity_pages_are_made_from_the_code.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_the_clarity_pages_are_made_from_the_code.py
#  Used by   : CHECK_FIXES.bat (every worker).
#  Uses      : bench/clarity_maps.py, bench/graph_page.py, bench/repo_behind.py, warp2/store/store.py, warp2/store/projects.py,
#              warp2/work/side/turns.py; pytest's tmp_path.
#  Description:
#    The pages a first reader is sent to say what the code and the graph say, not what someone remembered:
#    the needs page lists an outside package a file really imports and leaves out Python's own and the tree's
#    own; the side steps page has one row for every step the loop holds; the graph page carries a project's
#    and an area's stated intention word for word, and says "nothing stated" where nothing was; and the line
#    on how far the repository is behind counts build log entries between the last commit and the tree.
#  User intention (Andrew, 2026-12-03 01:48): "build everything that can give any clarity to what we are doing".
# ============================================================================
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _tool(name: str):
    """Intention: a by-hand tool under bench/ loaded as a module, without bench having to be a package."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "bench" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_needs_page_lists_what_is_imported_from_outside_and_nothing_of_its_own():
    text = _tool("clarity_maps").dependencies(ROOT)
    rows = [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("| `")]
    assert "`numpy`" in rows and "`torch`" in rows
    assert not {"`warp2`", "`os`", "`pathlib`", "`eye`", "`projects`"} & set(rows)


def test_the_side_steps_page_has_a_row_for_every_step_the_loop_holds():
    from warp2.work.side import turns
    text = _tool("clarity_maps").side_steps(ROOT)
    for step in turns.ORDER:
        assert f"| `{step.verb}` |" in text
    assert f"**{len(turns.ORDER)} steps," in text


def test_the_graph_page_carries_each_stated_intention_word_for_word(tmp_path):
    from warp2.store.projects import Projects
    from warp2.store.store import Store
    store = Store(tmp_path / "state", run="page", view_path=tmp_path / "view.sqlite3")
    projects = Projects(store, tmp_path)
    projects.open("lantern", intention="light the way for a first reader")
    projects.add_area("lantern", "wick", "burn evenly | and long", artifact="lantern/wick.py")
    projects.open("unsaid")
    text = _tool("graph_page").page(store, tmp_path)
    assert "**2 projects.**" in text
    assert "**Asked for:** light the way for a first reader" in text
    assert "| wick | burn evenly / and long | `lantern/wick.py` |" in text
    assert "**Asked for:** (nothing stated)" in text


def test_how_far_the_repository_is_behind_is_counted_in_build_log_entries():
    tool = _tool("repo_behind")
    log = "## 7. one - x\n\ntext ## 99. not a heading\n## 12. two - y\n"
    assert tool.said(log, "Build 3-9: the window") == "the repository is 3 entries behind the tree (commit reaches 9, tree is at 12)"
    assert tool.said(log, "Build 12: all of it") == "the repository is current: build 12"
    assert "names no build" in tool.said(log, "tidy up")
