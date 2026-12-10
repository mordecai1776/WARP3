# WARP3/projects/behemoth_eye/eye/tests/test_a_looks_size_does_not_drown_what_it_saw.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_looks_size_does_not_drown_what_it_saw.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/adapters.py (Adapters._landing, keeping_map); torch.
#  Description:
#    The fixed keeping map reads only what a look saw; the scale part at the end of the row goes in through the
#    adapter's learned leaning alone. So two looks that saw the same thing land the same through the map however big
#    their frame is, and two looks that saw different things stay apart even when a big frame is added.
#  User intention (Andrew, 2026-12-09 10:28 "Do the things still waiting"; BUILD_LOG 2827).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.adapters import Adapters  # noqa: E402


class _Still:
    """Intention: a pair that has learned nothing - its leaning adds nothing, so only the keeping map is seen."""

    def leaning(self, inputs):
        """Intention: no leaning."""
        return torch.zeros(inputs.size(0), 1)


def _rows(seen, frame):
    """Intention: rows that saw `seen`, each ending with the scale part `frame`."""
    return torch.cat([seen, torch.full((seen.size(0), 1), float(frame))], dim=1)


def test_the_frame_does_not_change_where_the_map_lands_a_look():
    """Intention: the same look with a small and a huge frame lands in the same place through the map."""
    seen = torch.rand(3, 12, generator=torch.Generator().manual_seed(4))
    adapters = Adapters()
    small = adapters._landing("t:data", _Still(), _rows(seen, 1), 1)
    huge = adapters._landing("t:data", _Still(), _rows(seen, 60), 1)
    assert torch.allclose(small, huge)


def test_looks_that_saw_different_things_stay_apart_under_a_big_frame():
    """Intention: what the looks saw still sets where they land, whatever their frame."""
    seen = torch.rand(2, 12, generator=torch.Generator().manual_seed(5))
    landed = Adapters()._landing("t:data", _Still(), _rows(seen, 60), 1)
    assert float((landed[0] - landed[1]).abs().mean()) > 0.1
