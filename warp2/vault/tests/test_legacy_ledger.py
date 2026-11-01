# WARP2/warp2/vault/tests/test_legacy_ledger.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/vault/tests/test_legacy_ledger.py
#  Used by   : pytest
#  Uses      : warp2.vault.legacy_ledger
#  Description:
#    Tests seek-based offset indexing of append-only ledgers and typed archive records.
#  User intention:
#    Prove O(1) seek lookup, incremental indexing, truncation rebuilds, and record caching.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.vault.legacy_ledger import LedgerOffsetIndex


def test_ledger_offset_index_sync_and_seek(tmp_path: Path):
    ledger_file = tmp_path / "test_ledger.jsonl"
    r1 = {"sha256": "hash_1111", "payload": "hello world 1"}
    r2 = {"sha256": "hash_2222", "payload": "hello world 2"}
    r3 = {"sha256": "hash_3333", "payload": "hello world 3"}
    lines = [json.dumps(r1), json.dumps(r2), json.dumps(r3)]
    ledger_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    index = LedgerOffsetIndex(ledger_file)
    sync_res = index.sync()
    assert sync_res["state"] in ("extended", "rebuilt")
    assert sync_res["added"] == 3

    # Direct seek lookup
    rec1 = index.record_for("hash_1111")
    assert rec1 is not None
    assert rec1["payload"] == "hello world 1"

    rec2 = index.record_for("hash_2222")
    assert rec2 is not None
    assert rec2["payload"] == "hello world 2"

    rec_missing = index.record_for("hash_nonexistent")
    assert rec_missing is None


def test_ledger_offset_index_incremental_and_truncate(tmp_path: Path):
    ledger_file = tmp_path / "test_ledger.jsonl"
    r1 = {"sha256": "hash_a", "data": "A"}
    ledger_file.write_text(json.dumps(r1) + "\n", encoding="utf-8")

    index = LedgerOffsetIndex(ledger_file)
    assert index.sync()["added"] == 1
    assert index.sync()["state"] == "current"

    # Append r2
    r2 = {"sha256": "hash_b", "data": "B"}
    with ledger_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(r2) + "\n")

    res2 = index.sync()
    assert res2["state"] == "extended"
    assert res2["added"] == 1
    assert index.record_for("hash_b")["data"] == "B"

    # Truncate / replace ledger
    r3 = {"sha256": "hash_c", "data": "C"}
    ledger_file.write_text(json.dumps(r3) + "\n", encoding="utf-8")

    res3 = index.sync()
    assert res3["state"] == "rebuilt"
    assert index.record_for("hash_a") is None
    assert index.record_for("hash_c")["data"] == "C"
