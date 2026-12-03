# WARP3/warp2/work/side/tests/test_reading_concept_names_lets_the_eye_go.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_reading_concept_names_lets_the_eye_go.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/concept_datasets_step.py (ConceptDatasetsStep._known),
#              projects/behemoth_eye/eye/warp_eye.py (WarpEye, _registry).
#  Description:
#    feed_concept_datasets opens the Eye only to read its concept names; an Eye it opened is let go again, and an
#    Eye that was already open is left open. Fails on the old code (the Eye it opened stayed in the process).
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program taking up the entire RAM of the device."
# ============================================================================
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from projects.behemoth_eye.eye import warp_eye
from warp2.work.side.concept_datasets_step import ConceptDatasetsStep


class _Eye:
    """Intention: a stand-in open Eye with two concept names."""

    def __init__(self, home, device=""):
        self.eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": 1, "dog": 2}))
        self.unsaved = False


def test_an_eye_opened_only_for_its_names_is_let_go(tmp_path, monkeypatch):
    def opened(self, home, device=""):
        self.eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": 1, "dog": 2}))
        self.unsaved = False
    monkeypatch.setattr(warp_eye.WarpEye, "__init__", opened)
    warp_eye._registry().clear()
    step = ConceptDatasetsStep(SimpleNamespace(state=tmp_path / "state", root=tmp_path))
    assert step._known() == {"cat", "dog"}
    assert warp_eye._registry() == {}


def test_an_eye_already_open_stays_open(tmp_path):
    home = str((Path(tmp_path / "state") / "models" / "eye").resolve())
    held = _Eye(home)
    warp_eye._registry().clear()
    warp_eye._registry()[home] = held
    step = ConceptDatasetsStep(SimpleNamespace(state=tmp_path / "state", root=tmp_path))
    assert step._known() == {"cat", "dog"}
    assert warp_eye._registry()[home] is held
    warp_eye._registry().clear()
