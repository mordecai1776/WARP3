# WARP2/warp2/record/tests/test_retention.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_retention.py
#  Used by   : pytest.
#  Uses      : warp2/record/retention.py, warp2/record/journal.py.
#  Description:
#    Retention held to three things: it previews by default, it condenses by
#    exactly the rule a live write obeys, and the chain still verifies after.
#  User intention (Andrew, 2026-08-08):
#    "keep out bloat and recurrence to where it keeps the needed memory and
#    gets rid of repetitive logs."
# ============================================================================
from __future__ import annotations

from warp2.record import bounds, retention
from warp2.record.evidence import Evidence
from warp2.record.journal import Journal


def _lane(tmp_path, name="lane"):
    return Journal(tmp_path / f"{name}.jsonl", Evidence(tmp_path / "ev"))


def _archive(lane):
    """Move the live file into the archive, so the tool has something to work
    on — it never touches the file being appended to."""
    lane.path.rename(lane.archive_dir / f"{lane.path.stem}-0001.jsonl")
    return Journal(lane.path, lane.evidence)


def test_a_lane_written_under_the_bound_has_nothing_to_reclaim(tmp_path):
    """THE ANSWER THAT PROVES THE WRITER.

    Intention: WARP wrote 7.84 GB across 908 journal lines — 795 of them
    auto-saves carrying a copy of the graph — because its writer was unbounded
    and the bound arrived afterwards. Here the bound was there from the first
    entry, so "nothing to reclaim" is not a tool that failed; it is the tool
    reporting that the rule held.
    """
    lane = _lane(tmp_path)
    for index in range(20):
        lane.append({"verb": "save", "n": index,
                     "graph": {"nodes": ["x" * 400 for _ in range(50)]}})
    fresh = _archive(lane)
    report = retention.plan(fresh)
    assert report["condensed"] == 0
    assert report["reclaims"] == 0
    assert "nothing to reclaim" in report["says"]


def test_an_entry_written_under_a_larger_bound_is_condensed(tmp_path, monkeypatch):
    """Intention: the real use — entries written before a bound tightened. An
    old entry is condensed by exactly the rule a NEW one obeys, so there is no
    second policy and the two can never disagree."""
    monkeypatch.setattr(bounds, "MAX_VALUE_BYTES", 5_000_000)
    monkeypatch.setattr(bounds, "MAX_ENTRY_BYTES", 5_000_000)
    lane = _lane(tmp_path)
    for index in range(6):
        lane.append({"verb": "save", "n": index, "big": "x" * 20_000})
    fresh = _archive(lane)

    monkeypatch.setattr(bounds, "MAX_VALUE_BYTES", 2_000)
    monkeypatch.setattr(bounds, "MAX_ENTRY_BYTES", 4_000)
    report = retention.plan(fresh)
    assert report["condensed"] == 6
    assert report["reclaims"] > 50_000
    assert "would be condensed" in report["says"]
    assert report["applied"] is False
    # PREVIEW BY DEFAULT — nothing on disk moved.
    assert retention.plan(fresh)["before"] == report["before"]


def test_applying_keeps_the_chain_verifiable_and_says_what_was_replaced(tmp_path, monkeypatch):
    """Intention: condensing changes an entry, which changes its digest, which
    breaks every link after it. The chain is rebuilt so it still verifies — and
    each condensed entry records the digest and length of the line it replaced,
    so it still proves exactly what it carried."""
    import json

    monkeypatch.setattr(bounds, "MAX_VALUE_BYTES", 5_000_000)
    monkeypatch.setattr(bounds, "MAX_ENTRY_BYTES", 5_000_000)
    lane = _lane(tmp_path)
    for index in range(8):
        lane.append({"verb": "save", "n": index, "big": "y" * 20_000})
    fresh = _archive(lane)
    assert fresh.verify()["ok"] is True

    monkeypatch.setattr(bounds, "MAX_VALUE_BYTES", 2_000)
    monkeypatch.setattr(bounds, "MAX_ENTRY_BYTES", 4_000)
    done = retention.apply(fresh)
    assert done["applied"] is True and done["condensed"] == 8

    after = Journal(lane.path, lane.evidence)
    assert after.verify()["ok"] is True, after.verify()
    entries = list(after.entries())
    assert len(entries) == 8
    assert all("condensed_from" in entry for entry in entries)
    kept = entries[0]["condensed_from"]
    assert kept["bytes"] > 20_000 and len(kept["sha256"]) == 64
    # And the lane really is smaller.
    assert sum(len(json.dumps(e)) for e in entries) < done["before"]


def test_the_live_file_is_never_touched(tmp_path):
    # Intention: it is being appended to right now, by this process or another.
    lane = _lane(tmp_path)
    for index in range(5):
        lane.append({"verb": "step", "n": index})
    before = lane.path.read_bytes()
    retention.apply(lane, only_archived=True)
    assert lane.path.read_bytes() == before


def test_a_lane_can_say_what_it_weighs(tmp_path):
    """Intention: the first question, and WARP never asked it until 7.84 GB. A
    tool that can only condense is for an emergency; one that can also say what
    things weigh is one somebody runs on a Tuesday."""
    lane = _lane(tmp_path)
    for index in range(30):
        lane.append({"verb": "step", "n": index})
    weight = retention.weigh(lane)
    assert weight["lines"] == 30
    assert weight["bytes"] > 0
    assert weight["per_line"] > 0
    assert weight["files"][0]["live"] is True
