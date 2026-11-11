# WARP2/projects/behemoth_eye/eye/tests/test_the_say_pair_learns_an_answer.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_the_say_pair_learns_an_answer.py
#  Used by   : pytest; WARP2/CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye, _speaker, _say_rows, SAY), eye/heads (WEB),
#              eye/activation.py (REST), pairs/pop_pair.py; torch; (stdlib) tempfile.
#  Description:
#    The Eye's say pair, taught the rows for "hello , friend !" after "hi
#    there" as learn_to_say teaches them, says every word right within 200
#    lessons and has grown past its one birth node to do it. Before
#    BUILD_LOG 1094 it stayed at one node and was still wrong after 600.
#  User intention (Andrew, 2026-10-16): "get everything in working order".
#    BUILD_LOG 1092 (measured: the say action never learns).
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


def test_the_say_pair_learns_a_four_word_answer():
    """Intention: the say pair, made by the Eye, says "hello , friend !" within 200 lessons on the same rows."""
    warp = WarpEye.for_state(Path(tempfile.mkdtemp()))
    hi = warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)
    words = ["hello", ",", "friend", "!"]
    entry = {"prompt": warp.eye.heads.readers[WEB].write(hi.data, hi.metadata), "words": words}
    rows = warp._say_rows(entry, hi, entry["prompt"]).float()
    wanted = words + [REST]
    torch.manual_seed(0)
    warp.speaker = None
    speaker = warp._speaker(words, rows.size(1))
    assert speaker.whole_set is True
    learned_at = None
    for lesson in range(200):
        speaker.learn(rows, wanted, holdable=[False] * rows.size(0))
        if all(max(d, key=d.get) == w for d, w in zip(speaker.read(rows), wanted)):
            learned_at = lesson + 1
            break
    assert learned_at is not None, f"still wrong after 200 lessons at {speaker.normal.nodes()} node(s)"
    assert speaker.normal.nodes() > 1
