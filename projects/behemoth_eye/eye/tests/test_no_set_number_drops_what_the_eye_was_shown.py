# WARP2/projects/behemoth_eye/eye/tests/test_no_set_number_drops_what_the_eye_was_shown.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_no_set_number_drops_what_the_eye_was_shown.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye.keep), eye/errors/unexplained.py (Suspects), warp2/ask/parts.py (Parts),
#              eye/activation.py, warp2/capability/components.py (ComponentBook.saw), eye/grown.py.
#  Description:
#    Nothing the Eye was shown is dropped by a set number: a part keeps every example it is given (what leaves is
#    what training measured as not worth, or what memory cannot hold); the suspects book keeps every group and every
#    size; the parts reader names every part the readers agreed on; the activation layer has no concept cap left
#    in it; and the components book takes a pair's two sides only - a flat count is an old module, said plainly,
#    not papered over.
#  User intention (Andrew, 2026-11-06 19:11): "There should never be a hard cap anywhere ever it goes against the
#    design principles"; 00:06: "Clean is nothing left behind ... Adaptive means that situations adapt to something,
#    not settle for a certain point of view"; 15:34: "A flat node count would directly fly in the face of the
#    adaptive concept ... make sure there's no more ... like that in there."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def _warp_eye(tmp_path):
    """Intention: a WarpEye with only what keep() needs - no Eye opened."""
    from projects.behemoth_eye.eye import warp_eye as module
    from projects.behemoth_eye.eye.replay import Replay
    we = module.WarpEye.__new__(module.WarpEye)
    we.home = tmp_path
    we._pending = {}
    we._replay = Replay()
    return we


def test_a_part_keeps_every_example_it_is_given(tmp_path):
    """Intention: 600 different pictures kept for one part are all still in its set; none went to replay."""
    we = _warp_eye(tmp_path)
    for i in range(600):
        we.keep("pictures", np.full((3, 4, 4), i / 600.0, dtype=np.float32), "image", f"c{i % 7}")
    assert len(we.pending["pictures"]) == 600
    assert we.replay.items("pictures") == []


def test_a_part_lets_go_only_what_memory_cannot_hold(tmp_path, monkeypatch):
    """Intention: with the machine's free memory smaller than the set, the oldest go to replay until the set fits -
    a measured condition, not a number."""
    from projects.behemoth_eye.eye import warp_eye as module
    we = _warp_eye(tmp_path)
    one = np.zeros((3, 8, 8), dtype=np.float32).nbytes
    monkeypatch.setattr(module, "free_memory", lambda: one * 5 + 1)
    for i in range(8):
        we.keep("pictures", np.full((3, 8, 8), i, dtype=np.float32), "image", "c")
    assert len(we.pending["pictures"]) == 5 and len(we.replay.items("pictures")) == 3
    assert float(we.pending["pictures"][0][0][0, 0, 0]) == 3.0, "the oldest left first"


def test_the_suspects_book_keeps_every_group_and_every_size(monkeypatch):
    """Intention: 100 groups (none alike enough to join) and 300 sizes of one group are all kept."""
    from projects.behemoth_eye.eye.errors import unexplained
    monkeypatch.setattr(unexplained, "ALIKE", 1.01)
    book = unexplained.Suspects()
    for i in range(100):
        book.offer({"size": 0.1, "signature": [1.0 + i] + [0.0] * 8}, "k", f"f{i}")
    assert len(book.groups) == 100
    monkeypatch.setattr(unexplained, "ALIKE", -2.0)
    one = unexplained.Suspects()
    for i in range(300):
        one.offer({"size": float(i), "signature": [1.0] * 9}, "k", f"f{i}")
    assert len(one.groups[0]["sizes"]) == 300 and len(one.groups[0]["frames"]) == 300


def test_the_parts_reader_names_every_part_agreed_on():
    """Intention: five parts named by the readers are all returned, best first."""
    from warp2.ask.parts import Parts
    readers = [{"difference": "missing ['wheel', 'frame', 'saddle', 'pedal', 'chain']"},
               {"difference": "missing ['frame', 'chain']"}]
    assert Parts().missing({"readers": readers}) == ["chain", "frame", "pedal", "saddle", "wheel"]


def test_the_activation_layer_has_no_concept_cap_left():
    """Intention: the name of the old cap is gone from the module."""
    from projects.behemoth_eye.eye import activation
    assert not hasattr(activation, "MAX_ACTIVATED_CONCEPTS")


def test_the_components_book_takes_a_pairs_two_sides_only(tmp_path, monkeypatch):
    """Intention: a flat count is an old module in the process; it is said plainly, not accepted as a size."""
    from warp2.capability.components import ComponentBook
    from projects.behemoth_eye.eye.grown import Grown
    monkeypatch.setattr(Grown, "since", staticmethod(lambda eye, noted, parts=None: []))
    monkeypatch.setattr(Grown, "nodes", staticmethod(lambda eye: {"dress": {"normal": 7, "inverse": 3}, "bag": 3}))
    with pytest.raises(TypeError, match="bag.*older grown module"):
        ComponentBook(tmp_path).saw(SimpleNamespace())
