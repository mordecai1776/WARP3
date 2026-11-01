# WARP2/warp2/record/tests/test_journal.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_journal.py
#  Used by   : pytest.
#  Uses      : warp2/record/journal.py, warp2/record/evidence.py,
#              warp2/record/chain.py.
#  Description:
#    Holds the execution lane to its promises: nothing is lost, entries stay
#    bounded, the chain survives rotation and restart, and a break is named
#    with a file as well as an index.
#  User intention (Andrew):
#    Each test is one way the record could quietly stop being true. WARP's
#    journals grew to 249 MB and its rotation named files after their own
#    rotations, nine deep — both of those are tested against here.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.record import bounds, chain
from warp2.record.evidence import Evidence
from warp2.record.journal import Journal


def _journal(tmp_path):
    return Journal(tmp_path / "journals" / "actions.jsonl", Evidence(tmp_path / "evidence"))


def test_every_entry_is_sequenced_stamped_and_linked(tmp_path):
    j = _journal(tmp_path)
    first = j.append({"verb": "open", "outcome": "ok"})
    second = j.append({"verb": "close", "outcome": "sealed"})
    assert (first["seq"], second["seq"]) == (0, 1)
    assert first["prev"] == chain.GENESIS
    assert second["prev"] == first["hash"]
    assert first["ts"].endswith("+00:00")
    assert j.verify()["ok"] is True


def test_a_caller_cannot_write_its_own_provenance(tmp_path):
    # Intention: a record whose subject supplies its own sequence, timestamp or
    # hash is not a record. Those fields are stripped, not trusted.
    j = _journal(tmp_path)
    entry = j.append({"verb": "write", "seq": 999, "hash": "f" * 64, "ts": "1999-01-01T00:00:00+00:00"})
    assert entry["seq"] == 0
    assert entry["hash"] != "f" * 64
    assert entry["ts"].startswith("20")


def test_a_payload_goes_to_evidence_and_the_entry_keeps_a_verifiable_reference(tmp_path):
    j = _journal(tmp_path)
    body = "def build():\n    return 1\n" * 400
    entry = j.append({"verb": "write", "body": body})
    ref = entry["body"]
    assert ref["bytes"] == len(body.encode("utf-8"))
    assert ref["preview"].startswith("def build():")
    # The entry is small; the thing itself is still complete and exact.
    assert len(json.dumps(entry)) < bounds.MAX_ENTRY_BYTES
    assert j.evidence.get(ref["evidence"]).decode("utf-8") == body


def test_an_entry_of_many_legal_fields_is_bounded_without_losing_anything(tmp_path):
    # Intention: the caps say no single value may be fat AND no number of
    # ordinary values may add up to a fat entry. When the second one bites, the
    # whole payload is preserved in evidence and the entry SAYS what it dropped.
    j = _journal(tmp_path)
    wide = {f"field_{i:03d}": "y" * 2000 for i in range(60)}
    wide["verb"] = "write"
    entry = j.append(wide)
    assert len(json.dumps(entry)) < bounds.MAX_ENTRY_BYTES
    assert entry["dropped"], "an entry that had to drop fields must say so"
    restored = json.loads(j.evidence.text(entry["overflow"]["evidence"]))
    assert restored["field_059"] == "y" * 2000


def test_the_chain_survives_a_restart(tmp_path):
    path = tmp_path / "journals" / "actions.jsonl"
    first = Journal(path)
    first.append({"verb": "a"})
    first.append({"verb": "b"})
    second = Journal(path)
    entry = second.append({"verb": "c"})
    assert entry["seq"] == 2
    assert second.verify()["ok"] is True


def test_the_chain_survives_rotation_and_the_live_name_never_changes(tmp_path, monkeypatch):
    monkeypatch.setattr("warp2.record.journal.ROTATE_AFTER_BYTES", 900)
    path = tmp_path / "journals" / "actions.jsonl"
    j = Journal(path)
    for i in range(24):
        j.append({"verb": "act", "i": i})
    files = j.files()
    assert len(files) > 1, "the lane should have rotated"
    # WARP produced names nine rotations deep; the live file keeps one name and
    # the index lives in the archive filename.
    assert files[-1].name == "actions.jsonl"
    assert all(f.name.startswith("actions-") for f in files[:-1])
    # And rotation is invisible to verification: one continuous chain.
    assert j.verify()["ok"] is True
    assert len(list(j.entries())) == 24


def test_a_break_is_reported_with_an_index_and_the_file_it_is_in(tmp_path):
    path = tmp_path / "journals" / "actions.jsonl"
    j = Journal(path)
    for i in range(5):
        j.append({"verb": "act", "i": i})
    lines = path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[2])
    tampered["i"] = 99
    lines[2] = json.dumps(tampered, sort_keys=True, separators=(",", ":"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    report = Journal(path).verify()
    assert report["ok"] is False
    assert report["at"] == 2
    assert report["reason"] == "altered"
    assert report["file"].endswith("actions.jsonl")


def test_a_torn_final_line_is_surfaced_not_silently_skipped(tmp_path):
    # Intention: a hard kill mid-append leaves half a line. Skipping it quietly
    # would make a truncated record verify clean.
    path = tmp_path / "journals" / "actions.jsonl"
    j = Journal(path)
    j.append({"verb": "act"})
    with open(path, "a", encoding="utf-8") as handle:
        handle.write('{"verb": "half writ')
    report = Journal(path).verify()
    assert report["ok"] is False
    assert report["reason"] == "not_an_entry" or report["reason"] == "altered"


def test_reading_the_lane_never_loads_it_whole(tmp_path):
    # Intention: WARP's GUI froze parsing an 89 MB file and its graph loader hit
    # MemoryError at 177 MB. entries() is a generator, and this is the test that
    # stops someone turning it into a list later.
    j = _journal(tmp_path)
    j.append({"verb": "act"})
    stream = j.entries()
    assert hasattr(stream, "__next__")


def test_the_lane_reports_its_own_weight(tmp_path):
    j = _journal(tmp_path)
    for i in range(3):
        j.append({"verb": "act", "i": i})
    weight = j.weight()
    assert weight["files"] == 1 and weight["next_seq"] == 3 and weight["bytes"] > 0


def test_two_processes_appending_leave_a_chain_that_still_verifies(tmp_path, monkeypatch):
    """ONE WRITER AT A TIME, ACROSS PROCESSES, AND THE CHAIN IS WHY.

    Intention: two appends interleaving would not merely mix the order — each
    entry's digest links to the one before it, so a second writer that read
    `prev` before the first wrote would produce a chain that does not verify,
    and the corruption would look like tampering. Two real processes each
    append forty entries here, and the chain holds.
    """
    import subprocess
    import sys
    from pathlib import Path

    from warp2.record import journal as journal_mod
    from warp2.record.locks import close_handles

    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    close_handles()
    lane = tmp_path / "lane.jsonl"
    tree = str(Path(journal_mod.__file__).resolve().parents[2])
    writer = (
        "import os, sys\n"
        "os.environ['WARP2_RUNTIME_DIR'] = sys.argv[1]\n"
        "sys.path.insert(0, sys.argv[3])\n"
        "from warp2.record.journal import Journal\n"
        "from warp2.record.evidence import Evidence\n"
        "lane = Journal(sys.argv[2], Evidence(sys.argv[2] + '.evidence'))\n"
        "for i in range(40):\n"
        "    lane.append({'verb': sys.argv[4], 'n': i})\n")

    runs = [subprocess.Popen(
        [sys.executable, "-c", writer, str(tmp_path / "runtime"), str(lane),
         tree, who]) for who in ("one", "two")]
    for run in runs:
        assert run.wait(timeout=90) == 0

    from warp2.record.evidence import Evidence
    reader = Journal(lane, Evidence(tmp_path / "ev"))
    entries = list(reader.entries())
    assert len(entries) == 80, f"{len(entries)} entries, not 80"
    verdict = reader.verify()
    assert verdict["ok"] is True, verdict
    # Every sequence number is used exactly once — nobody overwrote anybody.
    assert sorted(e["seq"] for e in entries) == list(range(80))


def test_a_tail_check_says_it_is_a_tail_check(tmp_path):
    """A CONSTANT THAT SAID `ok: True` AND CALLED NOTHING.

    Intention: WARP's console and cockpit displayed a hard-coded
    `{"ok": True}` for the tamper-evident record — the one surface reporting
    whether the chain was intact was a constant, and would have shown a green
    chain over a broken one forever. Verifying the whole lane rescans every
    file, which is why the constant was tempting. So this checks what it can
    afford to and SAYS SO: an honest partial answer, not a confident whole one.
    """
    from warp2.record.evidence import Evidence
    lane = Journal(tmp_path / "lane.jsonl", Evidence(tmp_path / "ev"))
    for index in range(50):
        lane.append({"verb": "step", "n": index})

    whole = lane.verify()
    assert whole["ok"] is True and whole["scope"] == "whole"
    assert whole["checked"] == 50

    tail = lane.verify_tail(10)
    assert tail["ok"] is True
    assert tail["scope"] == "tail"
    assert tail["checked"] == 10
    assert "anything earlier was not read" in tail["says"]


def test_a_tail_check_finds_a_break_inside_its_own_scope(tmp_path):
    from warp2.record.evidence import Evidence
    lane = Journal(tmp_path / "lane.jsonl", Evidence(tmp_path / "ev"))
    for index in range(20):
        lane.append({"verb": "step", "n": index})
    lines = (tmp_path / "lane.jsonl").read_text(encoding="utf-8").splitlines()
    lines[17] = lines[17].replace('"n":17', '"n":999')
    (tmp_path / "lane.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert lane.verify_tail(5)["ok"] is False
    assert "the chain breaks" in lane.verify_tail(5)["says"]
    # And a tail short enough to miss it says everything is fine ABOUT WHAT IT
    # READ — which is why the scope is part of the answer.
    assert lane.verify_tail(1)["ok"] is True
    assert lane.verify_tail(1)["scope"] == "tail"


def test_the_tail_does_not_read_the_whole_lane(tmp_path, monkeypatch):
    # Intention: a tail that streams the entire history to find its last twenty
    # lines is exactly the cost this exists to avoid.
    from warp2.record.evidence import Evidence
    from warp2.record import journal as journal_mod
    lane = Journal(tmp_path / "lane.jsonl", Evidence(tmp_path / "ev"))
    for index in range(200):
        lane.append({"verb": "step", "n": index})

    read = []
    original = journal_mod.Journal.entries
    monkeypatch.setattr(journal_mod.Journal, "entries",
                        lambda self: read.append(1) or original(self))
    assert len(lane.tail(5)) == 5
    assert read == [], "the tail streamed the whole lane"


def test_a_rotation_the_filesystem_refuses_does_not_end_the_run(tmp_path, monkeypatch):
    """THE 48-HOUR SITTING THAT DIED OF HOUSEKEEPING, 2026-08-31.

    Intention: the fact lane crossed 50 MB on a OneDrive-backed tree and the
    rename came back `WinError 32, the process cannot access the file because
    it is being used by another process` — the sync client holding a file it
    did not write. The exception escaped the append it was tidying up for and
    ended the sitting mid-pass. Worse, it was unrecoverable by restarting: the
    lane stays over the threshold, so the very next fact would have done it
    again. Retiring an old file is not what the caller asked for. Losing the
    entry is the only real failure available here.
    """
    monkeypatch.setattr("warp2.record.journal.ROTATE_AFTER_BYTES", 900)
    # Intention: the gap between attempts is a share of the threshold, so at
    # the real 50 MB it is 512 KB — about 700 facts — and cannot be watched in
    # a fixture. Raised here to make the mechanism observable at 900 bytes;
    # what is being tested is that growth gates the retry, not the constant.
    monkeypatch.setattr("warp2.record.journal.RETRY_SHARE", 0.5)
    path = tmp_path / "journals" / "actions.jsonl"
    j = Journal(path)

    refusals = []

    def refuse(source):
        refusals.append(source.stat().st_size)
        raise PermissionError(32, "The process cannot access the file")

    monkeypatch.setattr(Path, "rename", lambda self, target: refuse(self))
    for i in range(24):
        j.append({"verb": "act", "i": i})

    # Every entry is there, the chain is whole, and the lane never rotated.
    assert len(list(j.entries())) == 24
    assert j.verify()["ok"] is True
    assert j.files() == [path]
    # AND IT SAYS SO, rather than a lane that quietly never shrinks.
    assert "WinError" in j.rotation_refused["why"] or "32" in j.rotation_refused["why"]
    assert j.rotation_refused["at_bytes"] > 0
    # Intention: GROWTH IS THE CLOCK, and this is the rule rather than a count
    # that would only restate this fixture. A lane nobody can rotate must not
    # pay a failed rename per fact, and every attempt after the first must be
    # separated from the one before it by real growth.
    assert len(refusals) < 24, "retried the refused rename on every append"
    gap = 900 * 0.5
    assert all(later - earlier >= gap
               for earlier, later in zip(refusals, refusals[1:])), refusals


def test_a_lane_that_can_rotate_again_stops_saying_it_cannot(tmp_path, monkeypatch):
    """Intention: the notice is state, not history. A filesystem that lets go
    of the file — the sync client finishing, the other process exiting — must
    leave no trace saying otherwise, or the next reader is told about a problem
    that is over."""
    monkeypatch.setattr("warp2.record.journal.ROTATE_AFTER_BYTES", 900)
    j = Journal(tmp_path / "journals" / "actions.jsonl")
    real_rename = Path.rename
    monkeypatch.setattr(Path, "rename",
                        lambda self, target: (_ for _ in ()).throw(OSError("busy")))
    for i in range(14):
        j.append({"verb": "act", "i": i})
    assert j.rotation_refused
    monkeypatch.setattr(Path, "rename", real_rename)
    for i in range(14, 40):
        j.append({"verb": "act", "i": i})
    assert j.rotation_refused == {}
    assert len(j.files()) > 1
    assert j.verify()["ok"] is True
    assert len(list(j.entries())) == 40


def test_catching_up_reads_the_tail_not_the_whole_lane(tmp_path):
    """THE COST EVERY FACT IN THIS SYSTEM WAS PAYING.

    Intention: `_catch_up` exists because another process may have appended,
    and its note has always said it is cheap because "it reads only the last
    line". It did read only the last line — by iterating every line in the file
    to reach it. MEASURED 2026-09-04 on the 33 MB live lane: 26 ms per append,
    11.6 s of the 24 s a Loop took to build. An index pass that states 5,558
    facts spent about two and a half minutes re-reading what it had just
    written.
    """
    lane = Journal(tmp_path / "lane.jsonl")
    for n in range(50):
        lane.append({"verb": "note", "n": n})

    read = []
    real_open = open

    def counted(path, *args, **kwargs):
        if str(path) == str(lane.path):
            read.append(str(path))
        return real_open(path, *args, **kwargs)

    import builtins
    builtins.open = counted
    try:
        lane._seen_bytes = -1          # as if another process had written
        lane._catch_up()
    finally:
        builtins.open = real_open

    # It still finds the right place in the chain...
    assert lane._seq == 50
    # ...and it did it by seeking, not by walking the file.
    import inspect
    assert "for line in handle" not in inspect.getsource(Journal._last_line)
    assert "seek" in inspect.getsource(Journal._last_line)


def test_a_lane_says_how_many_entries_it_has_without_parsing_them(tmp_path):
    """Intention: `_match_view_to_lane` already asks a lane for `count()` and
    fell back to parsing every entry in every file when no lane had one — 1.3 s
    of a Loop's build, on every command, for a number. An entry is one line."""
    lane = Journal(tmp_path / "lane.jsonl")
    for n in range(120):
        lane.append({"verb": "note", "n": n})
    assert lane.count() == 120 == sum(1 for _ in lane.entries())


def test_the_count_spans_the_archives_too(tmp_path, monkeypatch):
    """Intention: a rotated lane is still the lane. The view's own bookkeeping
    counts what it has applied across every file, so this must answer for the
    same set — a count of the live file alone would rebuild the projection on
    every open again, which is the defect this pair exists to end."""
    import warp2.record.journal as journal_mod
    monkeypatch.setattr(journal_mod, "ROTATE_AFTER_BYTES", 400)
    lane = Journal(tmp_path / "lane.jsonl")
    for n in range(60):
        lane.append({"verb": "note", "n": n})
    assert len(lane.files()) > 1, "the lane never rotated, so this proves nothing"
    assert lane.count() == 60 == sum(1 for _ in lane.entries())




def test_a_missing_archive_never_makes_the_next_rotation_overwrite_one(tmp_path):
    """Intention: found 2026-10-09 (check G4). The next archive was named by
    the count of archives plus one, so with one missing the next rotation took
    the newest archive's name and wrote over it."""
    from warp2.record.journal import next_archive
    for index in (1, 2, 4):
        (tmp_path / f"facts-{index:04d}.jsonl").write_text("kept\n")
    assert next_archive(tmp_path, "facts").name == "facts-0005.jsonl"
    assert next_archive(tmp_path / "none", "facts").name == "facts-0001.jsonl"
