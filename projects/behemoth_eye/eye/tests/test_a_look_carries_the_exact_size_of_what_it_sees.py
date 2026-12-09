# WARP3/projects/behemoth_eye/eye/tests/test_a_look_carries_the_exact_size_of_what_it_sees.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_look_carries_the_exact_size_of_what_it_sees.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/ladder/scale.py, eye/concept_cycle.py (sides_of, first_looks, line_of), eye/heads (Heads,
#              Metadata), eye/adapters.py (Adapters); numpy.
#  Description:
#    Every look's row ends with its scale part: its channel's frame, the ladder's own whole number - so a quiet and a
#    loud sound of one shape differ. The piece's size, number kind and rate reach the Eye exactly in the metadata
#    side. The row is as wide as the adapter made for it.
#  User intention (Andrew, 2026-12-08 23:46): "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.adapters import Adapters  # noqa: E402
from behemoth_eye.eye.concept_cycle import first_looks, line_of, sides_of  # noqa: E402
from behemoth_eye.eye.heads.metadata import Metadata  # noqa: E402
from behemoth_eye.eye.heads.registry import Heads  # noqa: E402
from behemoth_eye.eye.ladder.scale import scale_width  # noqa: E402


def _data_rows(modality, data, rates=None):
    """Intention: the data side's first looks' rows, and the side."""
    meta = Metadata(modality)
    if rates:
        meta.rates = dict(rates)
    sides = sides_of(Heads().take(modality, np.asarray(data), meta))
    return [line_of(sides["data"], look) for look in first_looks(sides) if look.side == "data"], sides["data"]


def _wave(loud):
    """Intention: one wave shape at a given loudness."""
    return np.round(loud * np.sin(np.linspace(0, 40 * np.pi, 256)) * 30000).astype(np.int16)[None]


def test_the_row_is_as_wide_as_its_adapter():
    """Intention: a sound look's row has exactly the width its adapter is made for."""
    rows, side = _data_rows("sound samples", _wave(0.9))
    assert rows[0].shape[0] == Adapters().pairs_for("sound samples", "data", side.shape)[0].width


def test_the_frame_is_the_ladders_own_whole_number():
    """Intention: a quiet and a loud sound of one shape carry their exact, different frames."""
    quiet, quiet_side = _data_rows("sound samples", _wave(0.01))
    loud, loud_side = _data_rows("sound samples", _wave(0.9))
    at = -scale_width(loud_side.shape)
    assert quiet[0][at] == float(quiet_side.ladder.frame[0]) and loud[0][at] == float(loud_side.ladder.frame[0])
    assert quiet[0][at] < loud[0][at]


def test_size_kind_and_rate_reach_the_eye_in_the_metadata_side():
    """Intention: the piece's size, number kind and rate are not in every look - they come in exactly in the
    metadata side, the record's own bytes."""
    meta = Metadata("sound samples")
    meta.rates = {"sample_rate": 44100}
    taken = Heads().take("sound samples", _wave(0.5), meta)
    record = Metadata.from_array(taken.metadata.as_array())
    assert record.size == [1, 256] and record.dtype == "int16" and record.rates["sample_rate"] == 44100
