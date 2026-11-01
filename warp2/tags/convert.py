# WARP2/warp2/tags/convert.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/convert.py
#  Used by   : warp2/run.py (`eat_kg_into_tags`, run by EAT_KG_INTO_TAGS.bat),
#              warp2/tags/tests/test_convert.py.
#  Uses      : warp2/record/journal.py (the old lane, read), warp2/tags/lane.py
#              (TagLane, BulkWriter, as_fact), warp2/store/projection.py (the
#              view, built again from the tags), warp2/store/store.py,
#              warp2/webs/use_links.py (the webs' use record, into tags too).
#  Description:
#    The whole KG turned into the three types, nothing lost:
#      1. every entry of the old fact lane, in order, written as its tags,
#         keeping the time it first happened;
#      2. each one read straight back from the tags and compared with the
#         entry it came from — any difference is counted and shown;
#      3. only if nothing differs: the old lane set aside (moved, never
#         deleted) to state/store/archive/, the marker written, and the view
#         built again from the tags so the warp opens straight onto them.
#    It keeps its place: stopped and run again, it carries on. An old entry
#    whose fact had been kept whole as evidence is read out of the evidence,
#    so it comes across as the fact it was.
#  User intention (Andrew, 2026-09-24): "All of the kg and its parts should be
#    in the form of the 3 tag types."
# ============================================================================
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from warp2.tags.lane import MARKER, BulkWriter, TagLane, as_fact, body_of, old_lane_path, tags_dir


def _whole_row(entry: dict, evidence) -> tuple:
    """Intention: (the entry with its row whole, whether it had to be fetched from evidence)."""
    row = entry.get("row")
    if isinstance(row, dict) and "evidence" in row and "subject" not in row and evidence is not None:
        try:
            return {**entry, "row": json.loads(evidence.get(row["evidence"]))}, True
        except (KeyError, ValueError):
            return entry, False
    return entry, False


def _row(held):
    """Intention: a held (subject, relation, object, attr, value) as the row ending needs; None when unknown."""
    if held is None:
        return None
    return dict(zip(("subject", "relation", "object", "attr", "value"), held))


def _payload(entry: dict) -> dict:
    """Intention: what to write — the fact as it was, or, for anything that is not a whole fact, the entry kept as it was."""
    row = entry.get("row")
    if entry.get("fact") == "assert" and isinstance(row, dict) and row.get("subject") and row.get("relation"):
        return entry
    if entry.get("fact") == "invalidate" and entry.get("key"):
        return entry
    return {"kept": {k: v for k, v in entry.items() if k not in ("seq", "ts", "prev", "hash")}}


def _same(original: dict, back: dict) -> bool:
    """Intention: whether the fact read back from the tags is the entry it came from."""
    kind = original.get("fact") if "kept" not in _payload(original) else "kept"
    if kind == "assert":
        want = {k: v for k, v in (original.get("row") or {}).items() if v not in (None, "")}
        return back.get("fact") == "assert" and back.get("row") == want
    if kind == "invalidate":
        return (back.get("fact") == "invalidate" and back.get("key") == original.get("key")
                and back.get("reason") == (original.get("reason") or "") and back.get("at") == (original.get("at") or ""))
    return back.get("fact") == "kept"


def convert(store_dir, say=print) -> dict:
    """Every old entry written as tags and checked; set aside only if all came across."""
    from warp2.record.evidence import Evidence
    from warp2.record.journal import Journal
    from warp2.util import now_iso
    store_dir = Path(store_dir)
    if (tags_dir(store_dir) / MARKER).exists():
        return {"did": "already in tags"}
    evidence = Evidence(store_dir / "evidence")
    old = Journal(old_lane_path(store_dir), evidence)
    tags_dir(store_dir).mkdir(parents=True, exist_ok=True)
    lane = TagLane(tags_dir(store_dir) / "tags.jsonl", evidence)
    writer = BulkWriter(lane)
    start = writer.seq
    stood: dict = {}
    counts = {"entries": 0, "written": 0, "differ": 0, "fetched": 0, "kept_as_is": 0}
    first_differ: list = []
    begun = last = time.time()
    if start:
        say(f"Carrying on after {start} entries already written.")
    # Intention: WHAT WAS WRITTEN BEFORE IS CHECKED AGAIN TOO. Carrying on
    # after a stop must not mean trusting the part already written: every
    # entry is compared, the ones already there read back from the lane.
    already = lane.entries() if start else iter(())
    for index, entry in enumerate(old.entries()):
        entry, fetched = _whole_row(entry, evidence)
        if entry.get("fact") == "assert" and isinstance(entry.get("row"), dict) and entry["row"].get("key"):
            row = entry["row"]
            # Intention: only what ending it needs, kept small — two million rows are held here.
            stood[row["key"]] = (row["subject"], row["relation"], row.get("object"), row.get("attr"), row.get("value"))
        counts["entries"] += 1
        if index < start:
            written = next(already, {})
        else:
            written = writer.write(body_of(_payload(entry), lambda key: _row(stood.get(key))),
                                   str(entry.get("ts") or now_iso()))
            counts["written"] += 1
        back = as_fact(written, evidence)
        counts["fetched"] += int(fetched)
        counts["kept_as_is"] += int(back.get("fact") == "kept")
        if not _same(entry, back):
            counts["differ"] += 1
            # Intention: every difference kept, so it can be read whole, not only the first few.
            with (tags_dir(store_dir) / "differ.jsonl").open("a", encoding="utf-8") as out:
                out.write(json.dumps({"seq": entry.get("seq"), "was": entry, "now": back}, default=repr) + "\n")
            if len(first_differ) < 5:
                first_differ.append({"seq": entry.get("seq"), "was": entry, "now": back})
        if time.time() - last >= 2.0:
            writer.sync()
            last = time.time()
            rate = (index + 1) / max(last - begun, 1e-9)
            say(f"  {index + 1} entries in tags and checked ({rate:.0f} a second); {counts['differ']} differ")
    writer.close()
    say(f"  {counts['entries']} entries in all; {counts['written']} written now; {counts['differ']} differ; "
        f"{counts['fetched']} whole facts fetched back out of evidence; {counts['kept_as_is']} kept as they were")
    if counts["differ"]:
        for row in first_differ:
            say(f"  DIFFERS at {row['seq']}: was {json.dumps(row['was'])[:600]} / now {json.dumps(row['now'])[:600]}")
        return {"did": "stopped: some entries did not come across exactly — the old lane is untouched", **counts,
                "first_differ": first_differ}
    return {"did": "converted", **counts}


def convert_use_log(state_dir, say=print) -> dict:
    """Intention: the webs' use record rewritten as tags, the old one kept beside it in the archive."""
    from warp2.util import now_iso
    from warp2.webs.home import folder
    from warp2.webs.use_links import encode_unit, read_log
    path = folder(state_dir) / "use.jsonl"
    if not path.exists():
        return {"units": 0}
    rows = list(read_log(state_dir))
    keep = folder(state_dir) / "archive"
    keep.mkdir(exist_ok=True)
    shutil.copy2(path, keep / f"use_before_tags_{now_iso()[:10]}.jsonl")
    from warp2.util import atomic_write_bytes
    atomic_write_bytes(path, "".join(json.dumps(encode_unit(r), ensure_ascii=False, sort_keys=True) + "\n"
                                     for r in rows).encode("utf-8"))
    say(f"  the webs' use record: {len(rows)} unit(s) in tags")
    return {"units": len(rows)}


def set_aside(store_dir, say=print) -> dict:
    """Intention: the old lane moved into the archive, the marker written, the view built from the tags."""
    from warp2.util import now_iso
    store_dir = Path(store_dir)
    home = store_dir / "archive" / f"facts_before_tags_{now_iso()[:10]}"
    home.parent.mkdir(parents=True, exist_ok=True)
    source = old_lane_path(store_dir).parent
    moved = True
    if source.exists():
        try:
            shutil.move(str(source), str(home))
        except OSError as refusal:
            # Intention: THE TAGS ARE WHOLE AND CHECKED, so a folder the sync
            # client is holding does not stop the KG going onto them. The old
            # lane is left where it is, unused, and said so.
            moved = False
            say(f"  the old lane could not be moved ({type(refusal).__name__}: {refusal}); it is left in "
                f"{source}, unused — it can be moved to the archive by hand")
    (tags_dir(store_dir) / MARKER).write_text(json.dumps({"at": now_iso(), "old_lane": str(home if moved else source)},
                                                         indent=1), encoding="utf-8")
    if moved:
        say(f"  the old lane set aside in {home}")
    return {"old_lane": str(home if moved else source), "moved": moved}


def build_view(store_dir, say=print) -> int:
    """The store's view built again from the tags, with progress, where the warp will look for it.

    Intention: so the first open of the warp finds a view already at the
    tags' head, instead of building it silently at start.
    """
    from types import SimpleNamespace

    from warp2.record.evidence import Evidence
    from warp2.store.projection import Projection
    from warp2.store.store import Store
    store_dir = Path(store_dir)
    lane = TagLane(tags_dir(store_dir) / "tags.jsonl", Evidence(store_dir / "evidence"))
    view = Projection(Store._default_view(SimpleNamespace(state=store_dir)))
    begun = last = time.time()
    count = 0

    def shown():
        """Intention: hand on every lane fact entry while counting them, and say the progress every two seconds.
        """
        nonlocal count, last
        for entry in lane.fact_entries():
            count += 1
            if time.time() - last >= 2.0:
                last = time.time()
                say(f"  view: {count} entries read back ({count / max(last - begun, 1e-9):.0f} a second)")
            yield entry
    total = view.rebuild(shown())
    view.belongs(str(lane.path.resolve()), total)
    view.close()
    say(f"  view built: {total} entries")
    return total
