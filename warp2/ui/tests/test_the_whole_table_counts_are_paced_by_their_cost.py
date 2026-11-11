# WARP2/warp2/ui/tests/test_the_whole_table_counts_are_paced_by_their_cost.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/tests/test_the_whole_table_counts_are_paced_by_their_cost.py
#  Used by   : pytest.
#  Uses      : warp2/ui/snapshot.py (ObserverSnapshot._read_kg, CostPace, _PACES).
#  Description:
#    The knowledge graph's whole-table counts (facts per relation and every
#    fact) are read again only when their own measured cost says it is time,
#    not every 25 s. Measured 2026-11-09 on 7 million facts: 220 s of each
#    window reading went to these counts. A slow count is kept and shown
#    again; once its pace has passed, it is counted again.
#  User intention (Andrew, 2026-11-09 16:19): "look for more things to make
#    the warp run leaner." (BUILD_LOG 1480.)
# ============================================================================
from __future__ import annotations

import time
import types

from warp2.ui import snapshot as snap

WHOLE = "GROUP BY relation"


class _View:
    """Intention: a store's reader that answers every question empty, the whole-table count slowly, and counts asks."""

    def __init__(self) -> None:
        """Intention: nothing asked yet."""
        self.asked = []

    def query(self, sql, *args):
        """Intention: the relation count is slow, as on a big store; everything else is instant."""
        self.asked.append(" ".join(str(sql).split()))
        if WHOLE in sql:
            time.sleep(0.2)
            return [{"relation": "is_a", "count": 5}]
        return []


def test_a_slow_whole_table_count_is_kept_until_its_pace_has_passed(tmp_path, monkeypatch):
    """Intention: the second reading reuses the count; after the pace's gap the count is read again."""
    state = tmp_path / "state"
    (state / "store").mkdir(parents=True)
    monkeypatch.setattr("warp2.store.store.store_home", lambda s: state / "store")
    view = _View()
    store = types.SimpleNamespace(view=view)
    reader = snap.ObserverSnapshot(tmp_path, state)
    monkeypatch.setattr(reader, "_shared_store", lambda: store)
    snap._AGGREGATE_CACHE.pop(str(reader.state), None)
    for key in [k for k in snap._PACES if k[0] == str(reader.state)]:
        snap._PACES.pop(key)
    first = reader._read_kg()
    counted = sum(WHOLE in a for a in view.asked)
    assert first["total_facts"] == 5 and counted == 1
    second = reader._read_kg()
    assert second["total_facts"] == 5 and sum(WHOLE in a for a in view.asked) == 1
    pace = snap._PACES[(str(reader.state), "rel_counts")]
    pace.last_end -= pace.gap() + 1
    reader._read_kg()
    assert sum(WHOLE in a for a in view.asked) == 2
    print(f"\n  [OK] a 0.2 s count kept for {pace.gap():.1f} s, then counted again")
