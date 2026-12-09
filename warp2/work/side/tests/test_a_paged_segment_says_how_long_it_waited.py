# WARP3/warp2/work/side/tests/test_a_paged_segment_says_how_long_it_waited.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_paged_segment_says_how_long_it_waited.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/work/side/keep_kg_small.py (KeepKgSmallStep); warp2/tags/dehydrated/segment_waits.py
#              (SegmentWaits); warp2/tags/lane.py (TagLane); projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    The upkeep's receipt says, for each closed segment it paged, how long it
#    had waited since it closed, and the oldest segment still waiting
#    (BUILD_LOG 2815; Muse 3379 "file the wait"). Fails on the old code: the
#    receipt had no segment_waits and there was no SegmentWaits. BUILD_LOG 2819:
#    each wait also said less the runner's own down time (Muse 3390).
#    BUILD_LOG 2821: a warp-only wait past the upkeep's own measured spacing is
#    flagged past_one_spacing in the receipt (Muse 3394).
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it." BUILD_LOG 2815.
# ============================================================================
"""A paged segment says how long it waited."""
from __future__ import annotations

import os
import time
from types import SimpleNamespace

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.record import journal
from warp2.tags.dehydrated.segment_waits import SegmentWaits
from warp2.tags.lane import TagLane
from warp2.work.side.keep_kg_small import KeepKgSmallStep


def _shared(tmp_path, monkeypatch) -> SimpleNamespace:
    """Intention: a state whose tag lane has rotated into closed segments, closed an hour ago."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "state" / "store" / "tags" / "tags.jsonl")
    for number in range(300):
        lane.append({"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "",
                                               "attr": "status", "value": "built", "confidence": 900,
                                               "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                               "stamp": "6cfebf804e787d7f", "proof": 4}})
    hour_ago = time.time() - 3600.0
    for path in (tmp_path / "state" / "store" / "tags" / "archive").glob("tags-*.jsonl"):
        os.utime(path, (hour_ago, hour_ago))
    said = []
    return SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=lambda text, **_: said.append(text), said=said,
                           loop=SimpleNamespace(store=None))


def test_the_upkeeps_receipt_says_how_long_each_paged_segment_waited(tmp_path, monkeypatch):
    """Intention: every segment the turn paged is named with the seconds since it closed; none is left waiting."""
    shared = _shared(tmp_path, monkeypatch)
    closed = sorted(path.name for path in (shared.state / "store" / "tags" / "archive").glob("tags-*.jsonl"))
    assert len(closed) >= 2
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    waits = done["segment_waits"]
    assert [row["segment"] for row in waits["paged"]] == closed
    assert all(3500.0 <= row["waited_seconds"] <= 3600.0 + 600.0 for row in waits["paged"])
    assert waits["still_waiting"] == 0 and waits["longest_waiting_seconds"] == 0.0


def test_a_segment_still_waiting_is_counted_and_its_wait_said(tmp_path):
    """Intention: a closed segment not yet in the record is still waiting, and its wait is the longest said;
    one already paged before the turn is not counted at all."""
    archive = tmp_path / "archive"
    archive.mkdir()
    old, new = archive / "tags-0001.jsonl", archive / "tags-0002.jsonl"
    for path, closed in ((old, 1000.0), (new, 5000.0)):
        path.write_text("{}\n", encoding="utf-8")
        os.utime(path, (closed, closed))
    waits = SegmentWaits([old, new], {"tags-0001.jsonl": {}})
    said = waits.after({"tags-0001.jsonl": {}}, now=8000.0)
    assert said == {"paged": [], "still_waiting": 1, "longest_waiting_seconds": 3000.0,
                    "longest_waiting_warp_only_seconds": 3000.0}
    said = waits.after({"tags-0001.jsonl": {}, "tags-0002.jsonl": {}}, now=8000.0)
    assert said == {"paged": [{"segment": "tags-0002.jsonl", "waited_seconds": 3000.0, "warp_only_seconds": 3000.0}],
                    "still_waiting": 0, "longest_waiting_seconds": 0.0, "longest_waiting_warp_only_seconds": 0.0}


def test_the_runners_down_time_is_taken_out_of_the_wait_beside_the_raw(tmp_path):
    """Intention (BUILD_LOG 2819, Muse 3390): a segment closed before the runner went down and paged after it came
    back says its raw wait and, beside it, the wait less the down span read from the journal (last line before an
    open_session to that open_session). Fails on the old code: no DownWindows, no warp_only_seconds."""
    from datetime import datetime, timezone
    from warp2.tags.dehydrated.segment_waits import DownWindows

    def stamp(at: float) -> str:
        """Intention: a journal ts for the given epoch second."""
        return datetime.fromtimestamp(at, tz=timezone.utc).isoformat()

    journal = tmp_path / "continuous.jsonl"
    lines = [f'{{"outcome":"ok","target":"step","ts":"{stamp(2000.0)}","verb":"do_work"}}',
             f'{{"outcome":"noted","ts":"{stamp(4500.0)}","verb":"unconfirmed_from_earlier_run"}}',
             f'{{"outcome":"opened","ts":"{stamp(5000.0)}","verb":"open_session"}}',
             f'{{"outcome":"ok","target":"step","ts":"{stamp(5100.0)}","verb":"do_work"}}']
    journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
    down = DownWindows(journal)
    assert down.spans == [(2000.0, 5000.0)]
    archive = tmp_path / "archive"
    archive.mkdir()
    old, new = archive / "tags-0001.jsonl", archive / "tags-0002.jsonl"
    for path, closed in ((old, 1000.0), (new, 6000.0)):
        path.write_text("{}\n", encoding="utf-8")
        os.utime(path, (closed, closed))
    waits = SegmentWaits([old, new], {})
    said = waits.after({"tags-0001.jsonl": {}}, now=8000.0, down=down)
    assert said["paged"] == [{"segment": "tags-0001.jsonl", "waited_seconds": 7000.0, "warp_only_seconds": 4000.0}]
    assert said["still_waiting"] == 1 and said["longest_waiting_seconds"] == 2000.0
    assert said["longest_waiting_warp_only_seconds"] == 2000.0
    assert DownWindows(tmp_path / "no_such_journal.jsonl").spans == []


def test_a_warp_only_wait_past_the_upkeeps_own_spacing_is_flagged(tmp_path):
    """Intention (BUILD_LOG 2821, Muse 3394): the upkeep's spacing is measured from its own passes in the journal
    (the middle warp-only gap, down time taken out), and the receipt flags each paged wait past it. Fails on the old
    code: no UpkeepSpacing, and after() took no spacing."""
    from datetime import datetime, timezone
    from warp2.tags.dehydrated.segment_waits import DownWindows, UpkeepSpacing

    def line(at: float, verb: str) -> str:
        """Intention: one journal line for the verb at the given epoch second."""
        return f'{{"outcome":"ok","ts":"{datetime.fromtimestamp(at, tz=timezone.utc).isoformat()}","verb":"{verb}"}}'

    journal = tmp_path / "continuous.jsonl"
    hour = 3600.0
    lines = [line(0.0, "keep_the_kg_small"), line(6 * hour, "keep_the_kg_small"), line(12 * hour, "keep_the_kg_small"),
             line(13 * hour, "do_work"), line(15 * hour, "open_session"),  # 2 h down
             line(22 * hour, "keep_the_kg_small"), line(28 * hour, "keep_the_kg_small")]
    journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
    down = DownWindows(journal)
    spacing = UpkeepSpacing(journal, down=down)
    assert spacing.seconds == 6 * hour  # gaps 6, 6, 10-2=8, 6 -> middle 6
    assert UpkeepSpacing(tmp_path / "none.jsonl").seconds is None
    few = tmp_path / "few.jsonl"
    few.write_text("\n".join(lines[:3]) + "\n", encoding="utf-8")
    assert UpkeepSpacing(few).seconds is None  # two gaps are too few to call a spacing
    archive = tmp_path / "archive"
    archive.mkdir()
    late, soon, left = (archive / f"tags-000{n}.jsonl" for n in (1, 2, 3))
    for path, closed in ((late, 20 * hour), (soon, 27 * hour), (left, 27.5 * hour)):
        path.write_text("{}\n", encoding="utf-8")
        os.utime(path, (closed, closed))
    waits = SegmentWaits([late, soon, left], {})
    said = waits.after({"tags-0001.jsonl": {}, "tags-0002.jsonl": {}}, now=28 * hour, down=down,
                       spacing=spacing.seconds)
    assert [row["past_one_spacing"] for row in said["paged"]] == [True, False]
    assert said["spacing_seconds"] == 6 * hour and said["longest_waiting_past_one_spacing"] is False


def test_the_flag_is_judged_against_a_fixed_line_not_the_moving_median(tmp_path):
    """Intention (BUILD_LOG 2822, Muse 3396): a median that grows with every pass slowing together cannot flag the
    slide, so the wait is judged against a fixed line read from its record file (seconds, set_on). The measured median
    stays beside it. No line file, or one without a positive number: the median is the line, as before. Fails on the
    old code: no SpacingLine, and after() took no line."""
    import json
    from warp2.tags.dehydrated.segment_waits import SpacingLine

    hour = 3600.0
    record = tmp_path / "line.json"
    record.write_text(json.dumps({"seconds": 6 * hour, "set_on": "2026-12-09"}), encoding="utf-8")
    line = SpacingLine(record)
    assert line.seconds == 6 * hour and line.set_on == "2026-12-09"
    assert SpacingLine(tmp_path / "none.json").seconds is None
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"seconds": 0}), encoding="utf-8")
    assert SpacingLine(bad).seconds is None
    assert SpacingLine().seconds is not None  # the warp's own line record ships beside segment_waits.py
    archive = tmp_path / "archive"
    archive.mkdir()
    paths = [archive / f"tags-000{n}.jsonl" for n in (1, 2)]
    for path, closed in zip(paths, (20 * hour, 13 * hour)):
        path.write_text("{}\n", encoding="utf-8")
        os.utime(path, (closed, closed))
    record_after = {"tags-0001.jsonl": {}}
    # The median has slid to 10 h with the passes; a 8 h wait is under it but past the fixed 6 h line.
    said = SegmentWaits(paths, {}).after(record_after, now=28 * hour, spacing=10 * hour, line=line)
    assert [row["past_one_spacing"] for row in said["paged"]] == [True]
    assert said["spacing_seconds"] == 10 * hour and said["line_seconds"] == 6 * hour
    assert said["line_set_on"] == "2026-12-09" and said["longest_waiting_past_one_spacing"] is True
    plain = SegmentWaits(paths, {}).after(record_after, now=28 * hour, spacing=10 * hour,
                                          line=SpacingLine(tmp_path / "none.json"))
    assert [row["past_one_spacing"] for row in plain["paged"]] == [False] and "line_seconds" not in plain
