# WARP3/projects/centering_image/tests/test_no_reader_is_not_judged.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_no_reader_is_not_judged.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/readers.py (test_searched_image).
#  Description:
#    With no vision reader running, a picture is "not judged" — never passed.
#    The stand-in that scored any picture with some variance at 0.75–0.85
#    ("Depicts 'cat' with clear structure") is gone.
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fix 3.4 of
#    claude/warp2_fix_plan_2026_10_09.md (check B4: random noise passed at 0.75).
# ============================================================================
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import readers
from readers import test_searched_image


def _noise() -> str:
    """Intention: random noise — nothing in it is a cat."""
    path = Path(tempfile.mkdtemp()) / 'noise.png'
    Image.fromarray((np.random.default_rng(1).random((64, 64, 3)) * 255).astype('uint8')).save(path)
    return str(path)


def test_noise_with_no_reader_running_is_not_judged(monkeypatch):
    """Intention: no reader means nobody looked; the answer says so and does not pass."""
    monkeypatch.setattr(readers, 'available_readers', lambda *a, **k: [])
    got = test_searched_image(_noise(), {'name': 'cat'})
    assert got['passed'] is False and got['judged'] is False and got['score'] == 0.0


def test_the_running_readers_are_asked_when_none_are_given(monkeypatch):
    """Intention: no readers passed in means ask the vision readers that are running, not a stand-in."""
    asked = []

    class _Running:
        def __init__(self, name, **kwargs):
            self.name = name

        def read(self, path, tag):
            asked.append(self.name)
            return {'name': self.name, 'score': 0.1, 'answer': 'no'}

    monkeypatch.setattr(readers, 'available_readers', lambda *a, **k: ['eyes:1b'])
    monkeypatch.setattr(readers, 'OllamaReader', _Running)
    got = test_searched_image(_noise(), {'name': 'cat'})
    assert asked == ['eyes:1b'] and got['passed'] is False and got['judged'] is True


def test_the_stand_in_reader_is_gone():
    """Intention: nothing left that could score a picture without seeing what is in it."""
    assert not hasattr(readers, 'FallbackVisualReader')
