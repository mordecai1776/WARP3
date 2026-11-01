# WARP2/warp2/work/side/tests/test_the_size_line_says_what_the_eye_let_go.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_size_line_says_what_the_eye_let_go.py
#  Used by   : pytest (or the plain runner).
#  Uses      : warp2/work/side/picture_device.py (eye_room, child_size); a
#              stand-in keeping module in sys.modules; stdlib sys, types.
#  Description:
#    A picture child's size line carries the Eye's room-making counts when
#    the Eye's keeping module is loaded, under any package name, and nothing
#    when it is not — never importing torch or the Eye to find out.
#  User intention (Andrew, 2026-10-16 standing grant: get everything in
#    working order). Muse, muse-31: evictions next to crash times on the
#    record (build log 321).
# ============================================================================
from __future__ import annotations

import sys
import types

from warp2.work.side import picture_device


def _stand_in(name, room):
    """Intention: a module that looks like the Eye's keeping module, holding `room`."""
    module = types.ModuleType(name)
    module.ROOM = room
    return module


def test_the_counts_are_read_from_a_loaded_keeping_module(monkeypatch):
    """Intention: a loaded keeping module's ROOM shows up as pairs_* numbers."""
    name = "somewhere.behemoth_eye.eye.keeping"
    modules = {k: v for k, v in sys.modules.items() if not k.endswith("eye.keeping")}
    monkeypatch.setattr(sys, "modules", {**modules, name: _stand_in(name, {"let_go": 4, "read_back": 9, "written_on_leaving": 2})})
    assert picture_device.eye_room() == {"pairs_let_go": 4, "pairs_read_back": 9, "pairs_written_on_leaving": 2}


def test_no_eye_loaded_means_no_counts(monkeypatch):
    """Intention: without the Eye loaded, nothing is added and nothing is imported."""
    monkeypatch.setattr(sys, "modules", {k: v for k, v in sys.modules.items() if not k.endswith("eye.keeping")})
    assert picture_device.eye_room() == {}
    assert not any(k.endswith("eye.keeping") for k in sys.modules)


def test_the_size_line_carries_the_counts(monkeypatch):
    """Intention: child_size joins the counts with the memory figures."""
    monkeypatch.setattr(picture_device, "machine_memory", lambda: {"ram_free_mb": 1})
    monkeypatch.setattr(picture_device, "card_memory", lambda: {})
    monkeypatch.setattr(picture_device, "eye_room", lambda: {"pairs_let_go": 7})
    sizes = picture_device.child_size()
    assert sizes["pairs_let_go"] == 7 and sizes["ram_free_mb"] == 1


def test_cascade_counts_name_the_tags_kept_by_the_active_picture(monkeypatch):
    """The diagnostic reads counts only, without copying a potentially huge tag list."""
    import threading
    tags = types.SimpleNamespace(tags=[1, 2, 3, 4], _seen={"data": [1]})
    frame = types.SimpleNamespace(f_globals={"__name__": "behemoth_eye.eye.concept_cycle"},
        f_code=types.SimpleNamespace(co_name="run"),
        f_locals={"tags": tags, "looks": [1, 2], "cycle": 3}, f_back=None)
    monkeypatch.setattr(sys, "_current_frames", lambda: {threading.main_thread().ident: frame})
    # Intention (BUILD_LOG 651): the tag cut (641) and tag split (648) have their own tests;
    # held off here so an Eye module another test loaded cannot add keys to this exact count.
    monkeypatch.setattr(picture_device, "tag_cut_now", lambda: {})
    monkeypatch.setattr(picture_device, "tag_split_of", lambda tags, now=None: {})
    sizes = picture_device.cascade_size()
    # Intention (BUILD_LOG 485): the memory measures have their own tests; the counts stay exact.
    sizes = {key: value for key, value in sizes.items()
             if not key.startswith(("cascade_lists", "cascade_tag_objects"))}
    assert sizes == {"cascade_tags": 4, "cascade_readable_tags": 1,
                     "cascade_looks": 2, "cascade_cycle": 3}
