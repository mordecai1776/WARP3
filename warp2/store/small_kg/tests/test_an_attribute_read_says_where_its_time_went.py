# WARP3/warp2/store/small_kg/tests/test_an_attribute_read_says_where_its_time_went.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_an_attribute_read_says_where_its_time_went.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/kg.py (SmallKG.attributed, last_read),
#              warp2/work/sources.py (_last_kg_read).
#  Description:
#    derive_work's research_lift is one attributed("state") read; it took
#    15-40 s a pass on 2026-12-08 while the KG's catch-up read 0 entries in
#    0.0 s, so nothing said where the time went. Now the read keeps its parts
#    (lock wait, catch-up, pages, names, edge) as last_read, and derive_work's
#    receipt carries them. Checked: the parts are there and add up to the
#    whole, a slow part shows under its own name, the answer is unchanged,
#    and a stand-in store with no KG says nothing.
#  User intention (Andrew, 2026-10-16): the builder fixes what goes wrong in
#    the warp on its own, with a test that fails on the old code.
# ============================================================================
"""An attribute read of the small KG keeps the seconds of each of its parts."""
from __future__ import annotations

import threading
import time

from warp2.store.small_kg.kg import SmallKG
from warp2.work.sources import _last_kg_read


def _kg(catch_up_seconds: float = 0.0) -> SmallKG:
    """Intention: a SmallKG with no folded build and two edge rows, whose catch-up takes the given time."""
    kg = SmallKG.__new__(SmallKG)
    kg._lock = threading.RLock()
    kg.names = None
    kg.catch_up = lambda: time.sleep(catch_up_seconds) or 0
    kg._edge_rows = lambda where, live: [{"subject": "need:a", "value": "open"},
                                         {"subject": "need:b", "value": "answered"}]
    return kg


def test_the_read_keeps_its_parts_and_answers_the_same():
    """Intention: the same answer as before, and last_read names the attribute, the rows and each part."""
    kg = _kg()
    assert kg.attributed("state") == [("need:a", "open"), ("need:b", "answered")]
    read = kg.last_read
    assert read["asked"] == "state" and read["rows"] == 2
    for part in ("lock_wait", "catch_up", "edge"):
        assert part in read
    parts = read["lock_wait"] + read["catch_up"] + read["edge"]
    assert abs(read["seconds"] - parts) < 0.01


def test_a_slow_part_shows_under_its_own_name():
    """Intention: a slow catch-up is counted under catch_up, not anywhere else."""
    kg = _kg(0.2)
    kg.attributed("state")
    assert kg.last_read["catch_up"] >= 0.19
    assert kg.last_read["edge"] < 0.1 and kg.last_read["lock_wait"] < 0.1


def test_derive_reads_the_last_read_and_a_stand_in_says_nothing():
    """Intention: the receipt's research_lift_read is the KG's last read; a store with no KG gives an empty dict."""
    class _Store:
        """Intention: a stand-in store with no KG behind it."""
        pass

    store = _Store()
    assert _last_kg_read(store) == {}
    store.kg = _kg()
    store.kg.attributed("state")
    assert _last_kg_read(store)["asked"] == "state"
