# WARP2/projects/behemoth_eye/eye/tests/test_an_error_is_said_not_used_as_an_answer.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_an_error_is_said_not_used_as_an_answer.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_pictures.py (_see_words, _draw_condition), eye/warp_eye.py (sync_from_kg_blocks),
#              pairs/value_loss.py, pairs/pop_net.py (restore), warp2/work/side/turns.py (the step's clock),
#              warp2/capability/notes.py (TaskNotes.rows), warp2/work/side/concept_datasets_step.py,
#              warp2/models/lifecycle/tend.py.
#  Description:
#    An error is said where it happens, never swallowed and a default used as if it were the answer: the words
#    the painter is conditioned on are seen with the subject or the lesson stops (no retry without it, no flat
#    grey fallback); "0 blocks synced" is only said when 0 were pulled; a loss function is the one asked for or
#    the step stops; a torn notes line is said, not read as "nothing was ever tried"; an Eye that cannot be read
#    stops the dataset feeding; a process check that fails does not say "alive".
#  User intention (Andrew, 2026-11-06 15:34): no more patching at the crash site; design/plans/AUDIT_2026-11-07.md
#    group C.
# ============================================================================
from __future__ import annotations

import inspect
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def test_the_words_are_seen_with_the_subject_or_the_lesson_stops():
    """Intention: no retry without the subject tag; no None from _draw_condition; no fallback to the picture's own code."""
    from projects.behemoth_eye.eye import warp_pictures
    src = inspect.getsource(warp_pictures)
    assert "return self.eye.see(prompt, quiet=True)\n" not in src.replace("\r\n", "\n")
    assert "if cond is None:" not in src
    pictures = warp_pictures.EyePictures.__new__(warp_pictures.EyePictures)
    pictures._prompt_piece = lambda tag, subject: "words"
    pictures._subject_tag = lambda subject, prompt: {"name": subject}
    pictures.warp = SimpleNamespace(eye=SimpleNamespace(see=lambda *a, **k: (_ for _ in ()).throw(RuntimeError("the words could not be seen"))))
    with pytest.raises(RuntimeError, match="could not be seen"):
        pictures._draw_condition({"name": "cat"}, "cat")


def test_zero_synced_is_only_said_when_zero_were_pulled():
    """Intention: a pull that raises is raised; only an ingestor that is not there is 0."""
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    we = WarpEye.__new__(WarpEye)
    we.home = None
    class _Ingestor:
        def pull_from_kg(self, limit):
            raise RuntimeError("the store is locked")
    with pytest.raises(RuntimeError, match="locked"):
        we.sync_from_kg_blocks(ingestor=_Ingestor())


def test_the_loss_function_is_the_one_asked_for_or_it_stops():
    """Intention: value_loss has no "except: use defaults" around the policy."""
    from projects.behemoth_eye.pairs import value_loss
    src = inspect.getsource(value_loss)
    assert "use_perceptual = bool(perceptual)\n        w = {}" not in src.replace("\r\n", "\n")


def test_a_torn_notes_line_is_said():
    """Intention: one bad line in notes.jsonl raises with its line number; the good rows are not lost as 'none'."""
    from warp2.capability.notes import TaskNotes
    import tempfile, json
    with tempfile.TemporaryDirectory() as d:
        notes = TaskNotes(Path(d))
        notes.add({"task": "A", "dataset": "x", "shape": "image"})
        notes.path.write_text(notes.path.read_text(encoding="utf-8") + "{torn\n", encoding="utf-8")
        with pytest.raises(ValueError, match="line 2"):
            notes.rows()


def test_an_eye_that_cannot_be_read_stops_the_feeding(monkeypatch):
    """Intention: _known raises instead of returning None (no filter)."""
    from warp2.work.side import concept_datasets_step as module
    step = module.ConceptDatasetsStep.__new__(module.ConceptDatasetsStep)
    step.shared = SimpleNamespace(state=Path("nowhere that exists"))
    monkeypatch.setattr("projects.behemoth_eye.eye.warp_eye.WarpEye.for_state", staticmethod(lambda state: (_ for _ in ()).throw(OSError("no eye"))))
    with pytest.raises(OSError):
        step._known()


def test_a_process_check_that_fails_does_not_say_alive():
    """Intention: tend's check: a check that raises is said as 'could not tell', and is not 'alive forever'."""
    from warp2.models.lifecycle import tend
    src = inspect.getsource(tend)
    assert "alive = True" not in src and "could not tell" in src
