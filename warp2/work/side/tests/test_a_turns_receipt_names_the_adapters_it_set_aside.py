# WARP3/warp2/work/side/tests/test_a_turns_receipt_names_the_adapters_it_set_aside.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_turns_receipt_names_the_adapters_it_set_aside.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/set_aside.py (SetAside); projects/behemoth_eye/eye/adapters.py (Adapters); torch.
#  Description:
#    A turn's receipt names the adapters set aside during that turn - only those, with the line adapters.py wrote
#    (key, widths, the old one's held-back score) - and an Eye with no lines yet gives none.
#  User intention (Andrew, 2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.11).
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import pytest

from warp2.work.side.set_aside import SetAside


def _book(adapters):
    """Intention: a book whose Eye has these adapters."""
    return SimpleNamespace(warp=SimpleNamespace(eye=SimpleNamespace(adapters=adapters)))


def test_only_the_adapters_set_aside_this_turn_are_named():
    """Intention: a line from before the turn is not named; one written during it is, with its widths."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye.adapters import Adapters
    adapters = Adapters("cpu")
    adapters._made("sound:data", 4)
    adapters._made("sound:data", 5)
    aside = SetAside(_book(adapters))
    adapters._made("sound:data", 6)
    lines = aside.this_turn()
    assert [(one["key"], one["old_width"], one["new_width"]) for one in lines] == [("sound:data", 5, 6)]
    assert "last_held_back" in lines[0]


def test_an_eye_with_no_lines_names_none():
    """Intention: an Eye saved before the lines existed, or no Eye at all, gives an empty list - not an error."""
    assert SetAside(_book(SimpleNamespace())).this_turn() == []
    assert SetAside(SimpleNamespace()).this_turn() == []
