# WARP3/warp2/tags/lane.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/lane.py
#  Used by   : warp2/store/store.py (open_lane — the KG's durable record),
#              warp2/store/small_kg/slow.py (records_of),
#              warp2/store/reader.py (lane_path), warp2/tags/convert.py.
#  Uses      : warp2/record/journal.py (Journal — chain, lock, rotation),
#              warp2/record/chain.py, warp2/tags/facts.py.
#  Description:
#    The KG's record, written in the three types. It is the same kind of lane
#    as before — append only, each entry linked to the one before, rotated by
#    size — but each entry holds the signatures and tags of one write
#    (dehydrated, see tree.py) and which of them is the event. The store's
#    view is still built from it, so everything that reads the KG reads it
#    as before; `fact_entries` reads the tags back into the facts they say.
#    A workspace is on the tag lane once it has been converted (the marker
#    state/store/tags/converted.json), or from the start if it never had the
#    old fact lane.
#  User intention (Andrew, 2026-09-24): "All of the kg and its parts should be
#    in the form of the 3 tag types."
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path

from warp2.record import chain
from warp2.record.journal import ROTATE_AFTER_BYTES, Journal
from warp2.tags import facts

MARKER = "converted.json"


def tags_dir(store_dir) -> Path:
    """Intention: state/store/tags — where the tag lane lives."""
    return Path(store_dir) / "tags"


def old_lane_path(store_dir) -> Path:
    """Intention: where the old fact lane lives, until it is converted and set aside."""
    return Path(store_dir) / "facts" / "facts.jsonl"


def on_tags(store_dir) -> bool:
    """Whether this workspace's KG is kept in tags.

    Intention: converted, or never had the old lane — a new workspace starts
    in tags. A workspace with an old lane stays on it until it is converted,
    so nothing changes under the warp before EAT is run.
    """
    if (tags_dir(store_dir) / MARKER).exists():
        return True
    old = old_lane_path(store_dir)
    return not old.exists() and not any((old.parent / "archive").glob("facts-*.jsonl"))


def lane_path(store_dir) -> Path:
    """Intention: the path of the lane this workspace's KG is in now."""
    return tags_dir(store_dir) / "tags.jsonl" if on_tags(store_dir) else old_lane_path(store_dir)


def body_of(payload: dict, resolve=None) -> dict:
    """Intention: a fact entry (assert or invalidate) as the tags it is."""
    if payload.get("fact") == "assert":
        records, act = facts.stated(payload.get("row") or {})
    elif payload.get("fact") == "invalidate":
        key = str(payload.get("key") or "")
        records, act = facts.ended(key, str(payload.get("reason") or ""), str(payload.get("at") or ""),
                                   resolve(key) if resolve else None)
    elif payload.get("fact") == "repeated":
        # Intention (BUILD_LOG 908): the knowledge that a fact repeated, as its own tag.
        key = str(payload.get("key") or "")
        records, act = facts.repeated(key, int(payload.get("count") or 0), str(payload.get("first") or ""),
                                      str(payload.get("last") or ""), resolve(key) if resolve else None)
    else:
        records, act = facts.kept(json.dumps(payload, sort_keys=True, default=repr))
    return {"tags": records, "act": act}


def _unpacked(entry: dict, evidence) -> tuple:
    """Intention: (records, act) of a stored entry, fetching them back if the lane had to keep them as evidence."""
    body = entry
    if "overflow" in body and "tags" in (body.get("dropped") or []) and evidence is not None:
        body = json.loads(evidence.get(body["overflow"]["evidence"]))
    records = body.get("tags")
    if records is None and "form" in body:
        from warp2.tags.dehydrated.entry_form import EntryForm
        records, act, _ts = EntryForm.from_web_tag(body)
        return records, act
    if isinstance(records, dict) and "evidence" in records and evidence is not None:
        records = json.loads(evidence.get(records["evidence"]))
    return records, body.get("act")


def records_of(entry: dict, evidence=None) -> tuple:
    """Intention (BUILD_LOG 1656c): (records, act) of a stored entry - its tags, fetched back from the evidence when
    the lane kept them there - for a reader that reads the tags themselves (the small KG's slow way)."""
    return _unpacked(entry, evidence)


def as_fact(entry: dict, evidence=None) -> dict:
    """The fact entry a tag entry says, with the lane's own seq, time and links.

    Intention: anything that is not a readable tag entry is passed on as
    "not a fact" with its place, so the view still counts it and stays
    in step with the lane.
    """
    own = {k: entry[k] for k in ("seq", "ts", chain.PREV_FIELD, chain.HASH_FIELD) if k in entry}
    try:
        records, act = _unpacked(entry, evidence)
        said = facts.read(records, act) if records is not None and act else {"fact": "not_a_fact"}
    except (KeyError, IndexError, TypeError, ValueError):
        said = {"fact": "not_a_fact"}
    return {**said, **own}


class TagLane(Journal):
    """The KG's lane, in tags."""

    def __init__(self, path: Path, evidence=None, resolve=None) -> None:
        """Intention: a Journal whose entries are tags; `resolve(key)` gives the fact a key stands for, to end it."""
        super().__init__(path, evidence)
        self.resolve = resolve
        # Intention (BUILD_LOG 2399): the open segment's small form, grown a line at a time. Made at the first
        # line, not here, so opening the lane reads no book.
        self._live_small = None
        self._live_small_off = False

    def append(self, payload: dict) -> dict:
        """Intention: one fact written as its tags; handed back as the fact it says, read from what was stored."""
        stored = super().append(body_of(payload, self.resolve))
        self._to_live_small()
        return as_fact(stored, self.evidence)

    def live_small(self):
        """Intention (BUILD_LOG 2399): the open segment's small form, opened the first time it is wanted; None once
        keeping it has failed (the lane itself is never held up by it)."""
        if self._live_small is None and not self._live_small_off:
            from warp2.tags.dehydrated.live_small import LiveSmall
            self._live_small = LiveSmall(self.path.parent)
        return self._live_small

    def _small(self):
        """Intention (BUILD_LOG 2651): the reader of the closed segments, told it may borrow the book this lane's
        writer holds - so a process that writes the lane holds the whole book once."""
        source = super()._small()
        if getattr(source, "lender", None) is None:
            source.borrow_from(self._lent_book)
        return source

    def _lent_book(self, home, pages: int):
        """Intention (BUILD_LOG 2651): the writer's book when it is open and covers those pages; else None."""
        small = self._live_small
        return small.lends(home, pages) if small is not None else None

    def _to_live_small(self) -> None:
        """Intention (BUILD_LOG 2399; Andrew 2026-11-28 14:43: "nothing should be able to go into it unless it is
        dehydrated"): the line just written also written small, as it goes in. THE LANE COMES FIRST: the fact is
        already written and handed back, so a failure here is said once and this is left off for the rest of the
        sitting rather than raising into the warp's write path."""
        line = getattr(self, "_line_written", b"")
        if not line or self._live_small_off:
            return
        try:
            small = self.live_small()
            if getattr(self, "_rotated", False):
                small.closed(getattr(self, "_rotated_to", ""))
                self._rotated, self._rotated_to = False, ""
            small.add(line)
            # Intention (BUILD_LOG 2654): the writer's book is open now; a reader that had read its own before
            # lets it go at once (lane_source.let_own_go), so the process holds the book once from here on.
            source = getattr(self, "_small_source", None)
            if source is not None:
                source.let_own_go()
        except Exception as trouble:  # noqa: BLE001 - the lane must not be held up by a second form of its line
            from warp2.record.swallowed import noted
            noted("warp2/tags/lane.py:TagLane._to_live_small", trouble)
            self._live_small, self._live_small_off = None, True

    # Intention (BUILD_LOG 2416): the small form is NOT written on every sync of the lane. It was (2399), so the
    # two would never stand far apart - but each writing costs disk syncs of its own, and the KG's writes go
    # through OneDrive where a sync is dear: warp2/store/tests/test_kg_batch_write.py measured 5 where a batch is
    # meant to cost 3. The form goes down every `every` lines and, above all, at the close of a segment
    # (live_small.closed), which is the moment what is set aside must cover the whole segment. Nothing of the
    # record rides on it: the record's lines are this lane's own file.

    def fact_entries(self):
        """Intention: every entry, oldest first, as the fact it says."""
        for entry in self.entries():
            yield as_fact(entry, self.evidence)

    def fact_entries_after(self, seq: int):
        """Intention: the entries after `seq`, as the facts they say."""
        for entry in self.entries_after(seq):
            yield as_fact(entry, self.evidence)

    def dehydrated_entries(self):
        """Intention: every entry in its dehydrated web-tag and tag-tree form, oldest first — closed segments directly
        from their small form without rehydrating lines or hashes, and live lines tagged as they are read."""
        from warp2.tags.dehydrated.book import Book
        from warp2.tags.dehydrated.entry_form import EntryForm
        from warp2.tags.dehydrated.time_value import TimeValue
        from warp2.tags.dehydrated.web_tagger import WebTagger
        live_book: Book | None = None
        tagger: WebTagger | None = None
        for path in self.files():
            if self._from_small(path):
                yield from self._small().dehydrated(path)
                continue
            if live_book is None:
                live_book = Book()
                tagger = WebTagger(live_book)
            with open(path, "rb") as handle:
                for raw_line in handle:
                    if not raw_line.strip():
                        continue
                    written, alterations, seq = EntryForm.of(raw_line)
                    form_id = live_book.form(written)
                    form = json.loads(written)
                    slots = [(i, live_book.signature(val)) for i, (kind, val) in enumerate(alterations) if kind == "s"]
                    wt_id, fixed = tagger.choose(form_id, slots)
                    fixed_map = dict(fixed)
                    slot_values, fixed_slots, delta_slots = [], [], []
                    for place, (kind, val) in enumerate(alterations):
                        text = TimeValue.written(val) if kind == "t" else val
                        slot_values.append(text)
                        if place in fixed_map:
                            fixed_slots.append((place, text))
                        else:
                            delta_slots.append((place, text))
                    tags, act, ts = EntryForm.unpacked(form, slot_values)
                    yield {
                        "seq": seq,
                        "ts": ts,
                        "web_tag": f"<wt:{wt_id}>",
                        "web_tag_id": wt_id,
                        "form_id": form_id,
                        "form": form,
                        "fixed": fixed_slots,
                        "alterations": delta_slots,
                        "tags": tags,
                        "act": act,
                    }


def open_lane(store_dir, evidence=None):
    """Intention: the lane this workspace's KG is in — tags, or the old one until converted."""
    if on_tags(store_dir):
        tags_dir(store_dir).mkdir(parents=True, exist_ok=True)
        return TagLane(tags_dir(store_dir) / "tags.jsonl", evidence)
    return Journal(old_lane_path(store_dir), evidence)


class BulkWriter:
    """Many tag entries written at once, for the conversion.

    Intention: the same entries, chain and rotation as appending one by one,
    without making the disk sync after every line — a conversion of two
    million entries would otherwise take hours. It syncs each time it says
    how far it has got, and at the end.
    """

    def __init__(self, lane: TagLane) -> None:
        """Intention: carry on after whatever the lane already holds."""
        self.lane = lane
        last = lane._last_entry()
        self.prev = chain.head(last)
        self.seq = int(last.get("seq", -1)) + 1 if last else 0
        self.handle = open(lane.path, "a", encoding="utf-8", newline="\n")

    def write(self, body: dict, ts: str) -> dict:
        """Intention: one entry, fitted and linked, with the time it first happened."""
        body = self.lane._fit(dict(body))
        body["seq"], body["ts"] = self.seq, ts
        entry = chain.link(body, self.prev)
        self.handle.write(json.dumps(entry, sort_keys=True, separators=(",", ":"), default=repr) + "\n")
        self.prev, self.seq = chain.head(entry), self.seq + 1
        if self.handle.tell() >= ROTATE_AFTER_BYTES:
            self._rotate()
        return entry

    def _rotate(self) -> None:
        """Intention: the live file set into the archive, as the lane itself does, and a new one begun."""
        self.sync()
        self.handle.close()
        # Intention (check G4): one past the highest archive, never the count.
        from warp2.record.journal import next_archive
        self.lane.path.rename(next_archive(self.lane.archive_dir, self.lane.path.stem))
        self.handle = open(self.lane.path, "a", encoding="utf-8", newline="\n")

    def sync(self) -> None:
        """Intention: what is written is on the disk."""
        self.handle.flush()
        os.fsync(self.handle.fileno())

    def close(self) -> None:
        """Intention: synced and closed."""
        self.sync()
        self.handle.close()
