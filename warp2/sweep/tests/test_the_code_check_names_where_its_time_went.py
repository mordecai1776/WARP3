# WARP3/warp2/sweep/tests/test_the_code_check_names_where_its_time_went.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/tests/test_the_code_check_names_where_its_time_went.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/sweep/kg_sweep.py (by_code, PartClock), warp2/sweep/tests/test_sweep.py (_store).
#  Description:
#    BUILD_LOG 3058. Measured 2026-12-18 13:23 UTC: the KG code check took 421.6 s over 2,487 concepts and found
#    nothing (0 echoes, 0 orphans); none of that time had a name. It now says its seconds part by part - the
#    prompts, the concepts, the links, the definition asks and how many there were - and what is left unnamed.
#  User intention (Andrew, 2026-12-02 09:43): "Then speed it up." (measure first, then speed up)
# ============================================================================
"""The KG code check names where its time went."""
from __future__ import annotations

import time

from warp2.sweep import kg_sweep
from warp2.sweep.tests.test_sweep import _store


# Intention: a code check carries every part's seconds and the count of definition asks; a slow part shows its time.
def test_the_code_check_names_each_parts_seconds(tmp_path, monkeypatch):
    store, _queue = _store(tmp_path)
    try:
        store.assert_fact("concept:lonely", "has", attr="name", value="lonely word")
        store.assert_fact("concept:heap", "has", attr="name", value="heap")
        store.assert_fact("concept:heap", "has", attr="definition", value="a tree kept in order")
        real = kg_sweep._linked
        monkeypatch.setattr(kg_sweep, "_linked", lambda s: time.sleep(0.05) or real(s))
        said = kg_sweep.by_code(store, apply=False)
        parts = said["part_seconds"]
        for name in ("prompts", "concepts", "linked", "definition_asks", "unnamed"):
            assert name in parts
        assert parts["linked"] >= 0.04
        assert said["definition_asks"] == 2 and said["orphans"] == ["concept:lonely"]
    finally:
        store.close()


# Intention: what the check finds is the same as before the clock was added - echoes and orphans still taken out.
def test_the_clock_changes_nothing_the_check_finds(tmp_path):
    store, _queue = _store(tmp_path)
    try:
        store.assert_fact("concept:lonely", "has", attr="name", value="lonely word")
        said = kg_sweep.by_code(store)
        assert said["orphans"] == ["concept:lonely"] and said["facts_taken_out"] >= 1
        assert not store.current(subject="concept:lonely")
    finally:
        store.close()
