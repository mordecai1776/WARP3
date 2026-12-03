# Pathway: projects/behemoth_eye/eye/recreate/tests/test_concept_sheets_are_atomic_and_tool_imports.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: recreate/sheet.py, tools/recreate_pictures.py, warp2/record/kept_file.py.
# Intention: a failed concept-list replacement keeps the last whole list;
# the manual tool imports its shared atomic writer from outside the checkout.
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from projects.behemoth_eye.eye.recreate import sheet


@pytest.mark.parametrize("group", [False, True])
def test_a_failed_sheet_replace_keeps_the_previous_whole_list(tmp_path, monkeypatch, group):
    """Intention: both sheet writers preserve the existing list when atomic replacement fails."""
    from warp2.record import kept_file
    book = SimpleNamespace(names=["new"], patterns=np.ones((1, 1)), laid={"new": 1},
                           held={"new": 1}, found={"new": []})
    monkeypatch.setattr(sheet, "pattern_picture", lambda *args: np.zeros((1, 1), dtype=np.uint8))
    monkeypatch.setattr(sheet, "group_picture", lambda *args: np.zeros((1, 1), dtype=np.uint8))
    path = tmp_path / ("found_groups.json" if group else "found_concepts.json")
    previous = [{"name": "previous"}]
    path.write_text(json.dumps(previous), encoding="utf-8")

    def no_replace(*args, **kwargs):
        """Intention: a failed final replacement, after the new whole file has been staged."""
        raise OSError("replacement unavailable")

    monkeypatch.setattr(kept_file.os, "replace", no_replace)
    with pytest.raises(OSError, match="replacement unavailable"):
        if group:
            sheet.write_groups(book, tmp_path, 1, 1)
        else:
            sheet.write(book, tmp_path, 1)
    assert json.loads(path.read_text(encoding="utf-8")) == previous


def test_the_manual_tool_imports_its_atomic_writer_outside_the_checkout(tmp_path):
    """Intention: isolated Python loads the script and shared writer without launching its curriculum."""
    root = Path(__file__).resolve().parents[5]
    tool = root / "projects/behemoth_eye/eye/tools/recreate_pictures.py"
    probe = "import runpy; runpy.run_path(" + repr(str(tool)) + ", run_name='codex_import_probe')"
    result = subprocess.run([sys.executable, "-I", "-c", probe], cwd=tmp_path,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
