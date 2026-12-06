# WARP3/projects/behemoth_eye/eye/tests/test_a_repeated_held_piece_is_measured_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_repeated_held_piece_is_measured_once.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : eye/held_once.py, eye/eye.py (Eye.held_pieces, Eye.held_once, Eye._watched_trainable),
#              eye/warp_eye.py (WarpEye._held_verdicts); numpy, torch.
#  Description:
#    BUILD_LOG 2696 (Codex 807 via Muse 3189): a piece held three times was scored three times, against the repeat
#    rule in held_tally.py ("kept and counted once when measuring"). Here a concept holds two distinct pieces, each
#    three times: the growth score's pieces, the watched rows and the verdict count see each once, and the held set
#    still keeps all six. The old code read six.
#  User intention (Andrew, 2026-11-01): held-back pieces judge training; nothing is thrown away.
# ============================================================================
"""A repeated held piece is measured once and still kept."""
from __future__ import annotations

from collections import deque
from types import SimpleNamespace

import numpy as np
import torch

from projects.behemoth_eye.eye.eye import Eye
from projects.behemoth_eye.eye.held_once import HeldOnce
from projects.behemoth_eye.eye.warp_eye import WarpEye

NAME = "blocks: concept_expansion: right"


def _piece(v: float):
    """Intention: a small stand-in held piece; equal v, equal bytes."""
    return SimpleNamespace(modality="web", data=np.full(4, v, dtype=np.float32))


def _held() -> dict:
    """Intention: two distinct pieces (one is-it, one not), each held three times - as 24091's tally showed."""
    a, b = _piece(1.0), _piece(2.0)
    return {NAME: deque([(a, True), (b, False)] * 3, maxlen=32)}


class _Eye:
    """Intention: just what the readers touch - the held set, the name lookup, rows of a piece, the concept's pair."""

    def __init__(self) -> None:
        """Intention: a fixed held set and an identity reader make duplicate observation counts visible."""
        self.held = _held()
        pair = SimpleNamespace(pair=SimpleNamespace(), seen=lambda x: x)
        self.concepts = SimpleNamespace(pairs={NAME: pair})

    def named(self, name):
        """Intention: the stand-in keeps the concept's existing name."""
        return name

    def held_once(self, name):
        """Intention: exercise the real distinct-held reader on the stand-in."""
        return Eye.held_once(self, name)

    @staticmethod
    def piece_rows(taken):
        """Intention: one small CPU row for each observed held piece."""
        return torch.tensor(np.asarray(taken.data), dtype=torch.float32).view(1, -1)


def test_held_once_keeps_the_first_of_each_and_leaves_the_set_whole():
    """Intention: measure each distinct piece once while retaining all six stored pieces."""
    held = _held()
    once = HeldOnce.of(held[NAME])
    assert [bool(i) for _, i in once] == [True, False]
    assert len(held[NAME]) == 6


def test_the_growth_score_reads_each_held_piece_once():
    """Intention: the growth score receives two distinct pieces, not six repeat-weighted ones."""
    eye = _Eye()
    assert len(list(Eye.held_pieces(eye))) == 2
    assert len(eye.held[NAME]) == 6


def test_the_watched_rows_count_each_held_piece_once():
    """Intention: the trainable reading contains one row per distinct held piece."""
    eye = _Eye()
    watched = Eye._watched_trainable(eye, NAME)
    assert int(watched.watched_inputs.size(0)) == 2


def test_the_verdict_count_counts_each_held_piece_once():
    """Intention: verdict totals count one distinct yes and one distinct no."""
    warp = SimpleNamespace(eye=_Eye())
    assert WarpEye._held_verdicts(warp, NAME) == {"is": 1, "is_not": 1}
