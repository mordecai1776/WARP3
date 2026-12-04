# WARP3/warp2/control/tests/test_a_source_change_says_what_it_touched.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_source_change_says_what_it_touched.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/changed_source.py, warp2/run.py (_Reload, _source_snapshot).
#  Description:
#    When the runner ends a sitting because the source changed, it writes down which changed files it had loaded
#    and which it had not. A changed, an added and a removed file are each seen; a file is "loaded" only when a
#    module of this process came from it; the line says whether the restart was needed; a record that cannot be
#    written does not stop the runner; and the runner's own watcher writes the line when it fires - and still
#    fires exactly as before.
#  User intention (Andrew, 2026-12-03 16:03): "anything we can do to make thing better".
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from warp2.control import changed_source


def _source(root: Path, files: dict) -> None:
    """Intention: a small package written out; each file's text given."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_a_changed_an_added_and_a_removed_file_are_each_seen():
    before = (("a.py", 1, 10), ("b.py", 1, 10), ("gone.py", 1, 10))
    now = (("a.py", 2, 10), ("b.py", 1, 10), ("new.py", 1, 5))
    assert changed_source.changed(before, now) == ["a.py", "gone.py", "new.py"]
    assert changed_source.changed(before, before) == []


def test_a_file_is_loaded_only_when_a_module_of_this_process_came_from_it(tmp_path):
    _source(tmp_path, {"a.py": "", "side/b.py": "", "side/c.py": ""})
    modules = {"a": SimpleNamespace(__file__=str(tmp_path / "a.py")),
               "b": SimpleNamespace(__file__=str(tmp_path / "side" / "b.py")),
               "built_in": SimpleNamespace(), "elsewhere": SimpleNamespace(__file__=str(tmp_path.parent / "x.py"))}
    assert changed_source.loaded_files(tmp_path, modules) == {"a.py", "side/b.py"}
    before = (("a.py", 1, 1), ("side/b.py", 1, 1), ("side/c.py", 1, 1))
    only_unloaded = (("a.py", 1, 1), ("side/b.py", 1, 1), ("side/c.py", 2, 1))
    said = changed_source.what_it_touched(tmp_path, before, only_unloaded, modules)
    assert said == {"changed": 1, "loaded": [], "not_loaded": ["side/c.py"], "restart_was_needed": False}
    both = (("a.py", 2, 1), ("side/b.py", 1, 1), ("side/c.py", 2, 1))
    said = changed_source.what_it_touched(tmp_path, before, both, modules)
    assert said["loaded"] == ["a.py"] and said["not_loaded"] == ["side/c.py"] and said["restart_was_needed"]


def test_the_line_is_kept_and_a_record_that_cannot_be_written_stops_nothing(tmp_path):
    state = tmp_path / "state"
    line = changed_source.write_down(state, tmp_path, (("a.py", 1, 1),), (("a.py", 2, 1),), {})
    kept = [json.loads(row) for row in (state / "diagnostics" / "source_changes.jsonl").read_text().splitlines()]
    assert kept == [line] and line["not_loaded"] == ["a.py"] and line["when"]
    blocked = tmp_path / "a_file_where_the_state_folder_should_be"
    blocked.write_text("x", encoding="utf-8")
    assert changed_source.write_down(blocked, tmp_path, (), (("a.py", 1, 1),), {})["changed"] == 1


def test_the_runners_watcher_writes_the_line_when_it_fires_and_fires_as_before(tmp_path, monkeypatch):
    from warp2 import run
    root, state = tmp_path / "tree", tmp_path / "state"
    _source(root / "warp2", {"a.py": "x = 1\n"})
    watch = run._Reload(root, state)
    monkeypatch.setattr(watch.watcher, "hold_reload", lambda why: False)
    assert watch.asked() == ""
    (root / "warp2" / "a.py").write_text("x = 22\n", encoding="utf-8")
    assert watch.asked() == "", "still being edited: it waits a pass"
    assert watch.asked() == "the source changed" and watch.fired
    kept = (state / "diagnostics" / "source_changes.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(kept) == 1 and json.loads(kept[0])["not_loaded"] == ["a.py"]
