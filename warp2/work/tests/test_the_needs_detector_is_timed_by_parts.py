# WARP3/warp2/work/tests/test_the_needs_detector_is_timed_by_parts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_needs_detector_is_timed_by_parts.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/work/sources.py (unanswered_needs, _NeedClock).
#  Description:
#    BUILD_LOG 2784. unanswered_needs, given a `parts` dict, fills it with the
#    seconds of its parts (open_list, need_reads, boost) and the counts read,
#    kept and skipped. What it returns is the same with or without the dict.
#  User intention (Andrew, 2026-10-16): measure first, then fix by cost per
#    return. Muse 3324/3325: time the parts before choosing a fix.
# ============================================================================
"""Intention: the research-needs detector names where its seconds go."""
import time

from warp2.work import sources


class _Needs:
    """Intention: a stand-in for the needs book: three open needs, one an internal ticket, read slowly."""

    def each_open_need(self):
        """Intention: give the open needs one at a time, each read taking 20 ms."""
        for need, about in (("need:a", "thing:a"), ("need:b", "work:1"), ("need:c", "thing:c")):
            time.sleep(0.02)
            yield {"need": need, "about": about, "question": f"what is {about}?"}

    def standing(self):
        """Intention: the counts research_lift reads."""
        return {"open": 3, "asked": 3}


class _Store:
    """Intention: a store where thing:c is already generally proven, each read taking 10 ms."""

    def current(self, subject, attr):
        """Intention: answer the research_status read."""
        time.sleep(0.01)
        return [{"value": "generally_proven"}] if subject == "thing:c" else []


def test_the_parts_are_filled(monkeypatch):
    """Intention: every part and count is there, and the slow reads show under their own names."""
    import warp2.research.weak_spots as weak
    monkeypatch.setattr(weak, "boost", lambda store, need: 1.0)
    parts: dict = {}
    got = sources.unanswered_needs(_Needs(), store=_Store(), parts=parts)
    assert [row["target"] for row in got] == ["need:a"]
    assert parts["read"] == 3 and parts["kept"] == 1 and parts["skipped"] == 2
    assert parts["open_list"] >= 0.06 - 0.005
    assert parts["need_reads"] >= 0.02 - 0.005
    assert parts["boost"] >= 0


def test_the_answer_is_the_same_without_parts(monkeypatch):
    """Intention: timing changes nothing that is returned."""
    import warp2.research.weak_spots as weak
    monkeypatch.setattr(weak, "boost", lambda store, need: 1.5)
    plain = sources.unanswered_needs(_Needs(), store=_Store())
    timed = sources.unanswered_needs(_Needs(), store=_Store(), parts={})
    assert plain == timed
    assert plain[0]["weight"] == 1.5


def test_derive_files_the_parts(tmp_path):
    """Intention: derive_work's report carries unanswered_needs_seconds whenever the detector was asked."""
    from warp2.work.tests.test_sources import _world
    store, layer, q = _world(tmp_path)
    report = sources.derive(store, q, overgraph=layer, needs=_Needs())
    assert "unanswered_needs" in report["seconds"]
    assert report["unanswered_needs_seconds"]["read"] == 3
    assert set(report["unanswered_needs_seconds"]) >= {"open_list", "need_reads", "boost", "kept", "skipped"}
