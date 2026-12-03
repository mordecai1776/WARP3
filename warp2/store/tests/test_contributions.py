# WARP3/warp2/store/tests/test_contributions.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_contributions.py
#  Used by   : pytest.
#  Uses      : warp2/store/contributions.py and warp2/store/store.py.
#  Description:
#    Holds the restored Loom merge function to preview, signature, validation,
#    lossless legacy-edge and idempotence rules.
#  User intention (Andrew, 2026-08-29):
#    Get all functions from WARP and the previous Loom into WARP3.
# ============================================================================
from __future__ import annotations

import json

import pytest

from warp2.store.contributions import ContributionError, inspect, merge
from warp2.store.store import Store


def _store(tmp_path):
    return Store(tmp_path / "state", run="merge", view_path=tmp_path / "view.sqlite3")


def _write(path, body):
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def _meta():
    return {"source_agent": "Andrew", "timestamp": "2026-08-29T12:00:00+00:00",
            "reason": "carry the staged facts"}


def test_preview_changes_nothing_and_merge_is_idempotent(tmp_path):
    store = _store(tmp_path)
    path = _write(tmp_path / "one.json", {
        "metadata": _meta(),
        "facts": [{"subject": "a.py", "relation": "depends_on", "object": "b.py"}],
    })
    seen = inspect(store, path)
    assert (seen["new"], seen["existing"], seen["errors"]) == (6, 0, [])
    assert store.current(subject="a.py") == []
    first = merge(store, path)
    second = merge(store, path)
    assert first["stated"] == 6
    assert second["stated"] == 0 and second["existing"] == 6
    assert [row["object"] for row in store.current(subject="a.py")] == ["b.py"]


def test_every_fact_is_validated_before_any_fact_is_written(tmp_path):
    store = _store(tmp_path)
    path = _write(tmp_path / "bad.json", {
        "metadata": _meta(),
        "facts": [
            {"subject": "would-have-landed", "relation": "contains", "object": "x"},
            {"subject": "bad", "relation": "related_to", "object": "x"},
        ],
    })
    with pytest.raises(ContributionError):
        merge(store, path)
    assert store.current() == []


def test_an_unsigned_contribution_is_refused(tmp_path):
    store = _store(tmp_path)
    path = _write(tmp_path / "unsigned.json", {"facts": []})
    report = inspect(store, path)
    assert len(report["errors"]) == 3
    with pytest.raises(ContributionError):
        merge(store, path)


def test_the_looms_nodes_edges_and_unknown_relations_are_not_lost(tmp_path):
    store = _store(tmp_path)
    path = _write(tmp_path / "loom.json", {
        "metadata": _meta(),
        "nodes": [
            {"id": "part:a", "type": "component", "intention": "hold the line"},
            {"id": "part:b", "type": "file", "tags": [{"name": "old", "data": 1}]},
        ],
        "edges": [
            {"from": "part:a", "to": "part:b", "type": "depends_on"},
            {"from": "part:b", "to": "part:a", "type": "woven_with",
             "summary": "an old relation with no new semantic equivalent"},
        ],
    })
    report = merge(store, path)
    assert report["shape"] == "loom" and report["stated"] > 0
    assert store.current(subject="part:a", relation="depends_on")[0]["object"] == "part:b"
    legacy = [row["object"] for row in store.current(
        subject=f"contribution:{report['digest']}", relation="contains")
              if str(row["object"]).startswith("legacy-edge:")]
    assert len(legacy) == 1
    assert store.current(subject=legacy[0], attr="relation")[0]["value"] == "woven_with"


def test_an_unpromoted_claim_refines_an_existing_loom_node(tmp_path):
    store = _store(tmp_path)
    store.assert_fact("part:a", "has", attr="status", value="BUILT")
    path = _write(tmp_path / "claim.json", {
        "metadata": _meta(),
        "nodes": [{"id": "part:a", "status": "TRIED_FAILED", "summary": "another reading"}],
    })
    merge(store, path)
    assert store.current(subject="part:a", attr="status")[0]["value"] == "BUILT"
    claims = store.current(relation="derives", obj="part:a")
    assert len(claims) == 1
    assert store.current(subject=claims[0]["subject"], attr="status")[0]["value"] == "TRIED_FAILED"


def test_the_human_command_previews_then_merges_only_with_yes(tmp_path, capsys):
    from warp2.run import main

    root, state = tmp_path / "tree", tmp_path / "runtime"
    root.mkdir()
    path = _write(tmp_path / "offered.json", {
        "metadata": _meta(),
        "facts": [{"subject": "left", "relation": "supports", "object": "right"}],
    })
    assert main(["merge", str(path), "--root", str(root), "--state", str(state)]) == 0
    assert "nothing was written" in capsys.readouterr().out
    assert main(["merge", str(path), "--yes", "--root", str(root),
                 "--state", str(state)]) == 0
    assert "merged 6 new fact" in capsys.readouterr().out
