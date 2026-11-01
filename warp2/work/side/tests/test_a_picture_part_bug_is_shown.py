# WARP2/warp2/work/side/tests/test_a_picture_part_bug_is_shown.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_picture_part_bug_is_shown.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/{asked,asked_child}.py, warp2/ask/media.py
#              (make_project_image, replaced by a stand-in),
#              warp2/ask/request_folder.py.
#  Description:
#    Fix 6.4 (check E5). A bug inside one part of an asked picture is raised,
#    so the turn is a failure the record sees and the repair loop is offered
#    the file. It was caught as a TypeError and the whole un-split job was run
#    instead, in one long turn, with the bug hidden.
#  User intention (Andrew, 2026-10-02): "that is too long to wait for a
#    possible failure. We need to split it out into more small directed
#    parts." Defect rule 7: no silent degradation.
# ============================================================================
from __future__ import annotations

import pytest

import warp2.ask.media as media
from warp2.ask.request_folder import RequestFolder
from warp2.work.side.asked import AskedImageStep
from warp2.work.side.asked_child import ChildShared


def test_a_type_error_inside_a_part_is_raised_not_run_round(tmp_path, monkeypatch):
    """Intention: one call, with the parts; its error comes out as it is."""
    state, inbox = tmp_path / "state", tmp_path / "state" / "inbox"
    state.mkdir()
    RequestFolder(inbox).add("ask1", {"kind": "request", "subject": "a cat"})
    calls = []

    def stand_in(root, st, subject, **kw):
        """Intention: a picture maker whose one part has a bug."""
        calls.append(bool(kw.get("one_part")))
        if kw.get("one_part"):
            raise TypeError("unsupported operand type(s) for +: 'NoneType' and 'int'")
        return {"status": "more_to_do", "approved": False}

    monkeypatch.setattr(media, "make_project_image", stand_in)
    step = AskedImageStep(ChildShared(tmp_path, state, str(inbox)))
    with pytest.raises(TypeError, match="NoneType"):
        step._one_turn()
    assert calls == [True]
