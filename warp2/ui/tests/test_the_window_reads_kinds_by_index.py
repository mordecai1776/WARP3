# WARP2/warp2/ui/tests/test_the_window_reads_kinds_by_index.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/tests/test_the_window_reads_kinds_by_index.py
#  Used by   : pytest.
#  Uses      : warp2/ui/snapshot.py (prefix_reads_use_the_index), sqlite3.
#  Description:
#    The window's readings ask for facts by a lowercase prefix; on its
#    connection those are an index range over the live facts, not a scan of
#    every fact, and they find the same rows.
#  User intention (Andrew, 2026-11-01): "if you see a problem fix a problem"
#    (one window reading scanned 2.9 GB of facts for over twenty minutes).
# ============================================================================
from __future__ import annotations

import sqlite3

from warp2.ui.snapshot import prefix_reads_use_the_index

ASK = "SELECT subject FROM fact WHERE valid_to IS NULL AND subject LIKE 'concept:%' ORDER BY id DESC LIMIT 5"


def _facts():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE fact (id INTEGER PRIMARY KEY, subject TEXT NOT NULL, valid_to TEXT)")
    db.execute("CREATE INDEX fact_current ON fact(subject) WHERE valid_to IS NULL")
    db.executemany("INSERT INTO fact(subject, valid_to) VALUES(?, ?)",
                   [(f"{kind}:{i}", None if i % 3 else "gone") for i in range(50) for kind in ("concept", "area")])
    return db


def test_a_prefix_reading_is_an_index_range_with_the_same_rows():
    plain, indexed = _facts(), _facts()
    prefix_reads_use_the_index(indexed)
    plan = " ".join(str(row[-1]) for row in indexed.execute("EXPLAIN QUERY PLAN " + ASK))
    assert "fact_current" in plan and "SCAN fact" not in plan
    assert indexed.execute(ASK).fetchall() == plain.execute(ASK).fetchall()
