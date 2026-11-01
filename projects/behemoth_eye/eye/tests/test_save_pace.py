# WARP2/projects/behemoth_eye/eye/tests/test_save_pace.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_save_pace.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/save_pace.py (SavePace, ChangedFiles).
#  Description:
#    The save pace follows what saving costs, and a file is written only when
#    its bytes changed.
#  User intention (Andrew, 2026-10-16): "lets do that now and get everything
#    to a working state" — the Eye wrote about 1.2 GB every 3 minutes.
# ============================================================================
from __future__ import annotations

import importlib.util
from pathlib import Path

# Intention: loaded by path so this runs without torch (the eye package imports it).
_SPEC = importlib.util.spec_from_file_location("save_pace", Path(__file__).resolve().parents[1] / "save_pace.py")
save_pace = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(save_pace)


class Clock:
    """Intention: a clock the test moves by hand."""

    def __init__(self) -> None:
        """Intention: time starts at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the current made-up time."""
        return self.now


def _atomic(path, write) -> None:
    """Intention: the plain write the Eye's _atomic stands for, counted."""
    write(path)
    _atomic.calls += 1


def test_the_first_save_is_always_due():
    """Intention: nothing is ever held back before something has been written."""
    assert save_pace.SavePace(Clock()).due()


def test_a_costly_save_waits_in_proportion_to_its_cost(monkeypatch):
    """Intention: a 40 s save at a tenth share waits 360 s; a fast save is due at once."""
    monkeypatch.delenv("WARP2_EYE_SAVE_SHARE", raising=False)
    clock = Clock()
    pace = save_pace.SavePace(clock)
    started = pace.began()
    clock.now = 40.0
    pace.ended(started)
    assert round(pace.gap(), 6) == 360.0
    clock.now = 40.0 + 359.0
    assert not pace.due()
    clock.now = 40.0 + 360.0
    assert pace.due()
    quick = save_pace.SavePace(clock)
    quick.ended(quick.began())
    assert quick.due(), "a save that costs nothing never makes the next one wait"


def test_an_unchanged_file_is_not_written_again(tmp_path):
    """Intention: the same bytes twice write once; changed bytes write again."""
    _atomic.calls = 0
    files = save_pace.ChangedFiles()
    target = tmp_path / "maps.json"
    assert files.write(target, b'{"a": 1}', _atomic)
    assert not files.write(target, b'{"a": 1}', _atomic)
    assert files.write(target, b'{"a": 2}', _atomic)
    assert _atomic.calls == 2 and target.read_bytes() == b'{"a": 2}'


def test_a_file_already_on_disk_is_not_rewritten_by_a_new_writer(tmp_path):
    """Intention: after a restart the first save compares with what is already there."""
    _atomic.calls = 0
    target = tmp_path / "concept_web.json"
    target.write_bytes(b"[1, 2, 3]")
    assert not save_pace.ChangedFiles().write(target, b"[1, 2, 3]", _atomic)
    assert _atomic.calls == 0
