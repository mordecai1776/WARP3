# WARP3/warp2/store/small_kg/edge.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/edge.py
#  Used by   : warp2/store/small_kg/kg.py.
#  Uses      : warp2/tags/lane.py (as_fact), the store's lane (warp2/record/
#              journal.py: files, _entries_of, _last_of), warp2/store/small_kg/
#              names.py (words_of), warp2/record/stop.py (runtime_dir), warp2/record/kept_file.py
#              (read_kept), warp2/util.py (atomic_write_bytes).
#  Description:
#    THE PART OF THE RECORD NOT FOLDED IN YET. The small KG holds the record up
#    to the last segment its build folded in. Everything the lane holds after
#    that - the open segment the warp is writing now, and a segment closed
#    since - is read from the lane as it is written: each entry as the fact it
#    says, applied by the same rules the replay used (a statement makes a fact
#    only when none with its key stands; an end ends the standing one, folded or
#    not; a repeat is counted). Facts made here are numbered on from the folded
#    ones. Before every question the lane is looked at again and only what was
#    written since is read, so a fact another process wrote is seen as it was
#    in the store's old shared view. Whether a key stood among the folded facts
#    is a question of the build alone; what was found is noted under the build's
#    name in the runtime folder (edge_keys.json, a cache - 2026-11-22) with how far the lane was read, so the
#    next process to open asks only for the keys written after that.
#  User intention (Andrew, 2026-11-15 13:24): "It should unfold parts of that as
#    needed as it's going".
# ============================================================================
"""The lane after the fold point, read as written and applied by the replay's rules."""
from __future__ import annotations

import json
import os
import threading

from warp2.tags.lane import as_fact

# Intention: the parts of a fact an edge row is found by; the note beside the build of the keys already asked for.
FOUND_BY = ("subject", "relation", "object", "attr")
KEYS_NOTE = "edge_keys.json"
# Intention: the entries whose key is asked among the folded facts (a repeat only counts; it needs no fact).
_ASKS = ("assert", "invalidate")
_ROW = ("key", "subject", "relation", "object", "attr", "value", "evidence", "confidence", "valid_from", "run",
        "stamp", "proof")


class Edge:
    """Intention: facts after the fold point, by number and by each way they are found."""

    def __init__(self, kg, lane, evidence, after_seq: int) -> None:
        """Intention: the lane after order number `after_seq` (read at the first catch_up); `kg` answers for the
        folded facts."""
        self.kg, self.lane, self.evidence = kg, lane, evidence
        self.seq = int(after_seq)
        self.first = int(kg.folded_facts) + 1
        self.rows: dict = {}
        self.by = {name: {} for name in FOUND_BY}
        self.by_key: dict = {}
        self.live_key: dict = {}
        self.ended_folded: dict = {}
        self.repeats: dict = {}
        self._lock = threading.RLock()
        self._open = None
        self._offset = 0
        # Intention: keys found standing among the folded facts, and the order number up to which every key asked
        # for has been looked up (a key asked for up to there and not found is not among them) - from the note.
        self.known, self.known_through, self._asked = {}, -1, 0
        self._read_note()
        # Intention: each whole word of the edge's facts (subject, attr, value) and the facts it is in - made the
        # first time the words are searched, then kept up as facts are made.
        self._words = None

    @property
    def next_id(self) -> int:
        """Intention: the number the next fact made here gets."""
        return self.first + len(self.rows)

    # -- reading the lane ----------------------------------------------------

    def _note_path(self):
        """Intention (2026-11-22, measured: opening the store took 709 s, 600 s of it keeping this note by function
        - 71 chunks searched for their cheapest recipe on every open that asked a key): the note is only a cache of
        what was asked of this build, not a record, so it lives with the warp's other runtime files (off the synced
        tree), written plainly, under the build's own name. None when the KG has no build."""
        from warp2.record.stop import runtime_dir
        build = getattr(self.kg, "build", None)
        return runtime_dir() / "small_kg" / str(build) / KEYS_NOTE if build else None

    def _read_note(self) -> None:
        """Intention: the keys already asked for, from the note of this build (nothing when there is none)."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        path = self._note_path() if self.kg.folded_facts else None
        try:
            note = read_kept(path, {}) if path is not None else {}
        except UnreadableKept:  # fault: ok a note torn by a hard kill is only a cache - the keys are asked again
            note = {}
        if note.get("build") == getattr(self.kg, "build", None):
            self.known = {str(key): int(fact) for key, fact in (note.get("found") or {}).items()}
            self.known_through = int(note.get("through", -1))

    def _write_note(self) -> None:
        """Intention: the keys asked for so far noted beside the build, so the next open asks only for newer ones."""
        from warp2.record.swallowed import noted
        from warp2.util import atomic_write_bytes
        path = self._note_path()
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(path, json.dumps({"build": self.kg.build, "through": self.known_through,
                                                 "found": self.known}, separators=(",", ":")).encode("utf-8"))
            # Intention (Clean): the notes of older builds are let go - nothing asks them again.
            for older in path.parent.parent.iterdir():
                if older.is_dir() and older.name != path.parent.name:
                    for left in older.iterdir():
                        left.unlink()
                    older.rmdir()
        except OSError as exc:  # another process writing the same note: its note says as much, this one is let go
            noted("warp2/store/small_kg/edge.py:_write_note", exc)
        self._asked = 0

    def _folded_for(self, facts: list) -> dict:
        """Intention: the folded facts standing at the fold point for the keys these entries ask about - asked only
        for keys not asked before (not standing on the edge, not found, not in an entry the note covers)."""
        wanted = set()
        if not self.kg.folded_facts:
            return self.known
        for fact in facts:
            if fact.get("fact") not in _ASKS:
                continue
            key = str((fact.get("row") or {}).get("key") or fact.get("key") or "")
            seq = fact.get("seq")
            if (not key or key in self.live_key or key in self.known
                    or (isinstance(seq, int) and seq <= self.known_through)):
                continue
            wanted.add(key)
        if wanted:
            self.known.update(self.kg.folded_standing(wanted))
            self._asked += len(wanted)
        return self.known

    def _fact_of(self, entry: dict) -> dict:
        """Intention: a lane entry as the fact it says (a tag lane's entries are read from their tags)."""
        return as_fact(entry, self.evidence) if hasattr(self.lane, "fact_entries") else entry

    def _open_identity(self):
        """Intention: which file the open segment is now (it is a new file after each rotation), and its size - the
        file's own number and, where the system keeps it, when it was made (never a time a write changes)."""
        try:
            found = os.stat(self.lane.path)
        except OSError:  # fault: ok no open segment yet: nothing written since
            return None, 0
        return (found.st_ino, found.st_dev, getattr(found, "st_birthtime_ns", None)), found.st_size

    def catch_up(self) -> int:
        """Intention: everything the lane holds after what was read, applied; how many entries were read."""
        with self._lock:
            identity, size = self._open_identity()
            if identity is not None and identity == self._open and size >= self._offset:
                if size == self._offset:
                    return 0
                return self._read_open(size)
            return self._read_from_start(identity, size)

    def _read_from_start(self, identity, size: int) -> int:
        """Intention: the closed segments after the fold point, then the open one from its start."""
        read = 0
        batch = []
        for path in self.lane.files():
            if path == self.lane.path:
                continue
            last = json.loads(self.lane._last_of(path) or "{}")
            if int(last.get("seq", -1)) <= self.seq:
                continue
            for line in self.lane._entries_of(path):
                entry = line if isinstance(line, dict) else (json.loads(line) if line.strip() else None)
                if entry is not None and int(entry.get("seq", -1)) > self.seq:
                    batch.append(self._fact_of(entry))
                    read += 1
        self.apply_all(batch)
        self._open, self._offset = identity, 0
        if identity is not None:
            read += self._read_open(size)
        if self._asked:
            self._write_note()
        return read

    def _read_open(self, size: int) -> int:
        """Intention: the open segment's whole lines from where the last read stopped up to `size`."""
        with open(self.lane.path, "rb") as handle:
            handle.seek(self._offset)
            block = handle.read(size - self._offset)
        end = block.rfind(b"\n") + 1
        batch = []
        for line in block[:end].split(b"\n"):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except ValueError:  # fault: ok a torn line after a hard kill; the chain check reports it, the view skipped it too
                continue
            if int(entry.get("seq", -1)) > self.seq:
                batch.append(self._fact_of(entry))
        self._offset += end
        self.apply_all(batch)
        return len(batch)

    # -- applying facts -------------------------------------------------------

    def apply_all(self, facts: list) -> None:
        """Intention: facts in order, the folded facts their keys stand for found in one look; every key up to the
        last of them then counts as asked."""
        if not facts:
            return
        folded = self._folded_for(facts)
        for fact in facts:
            self.apply(fact, folded)
        self.known_through = max(self.known_through, self.seq)

    def apply(self, fact: dict, folded: dict | None = None) -> None:
        """Intention: one fact entry applied by the replay's rules; `folded` maps keys to standing folded facts
        (looked up when not given)."""
        with self._lock:
            kind = fact.get("fact")
            key = str((fact.get("row") or {}).get("key") or fact.get("key") or "")
            if folded is None:
                folded = self._folded_for([fact])
            standing_folded = folded.get(key)
            if standing_folded is not None and standing_folded in self.ended_folded:
                standing_folded = None
            if kind == "assert":
                if key not in self.live_key and standing_folded is None:
                    self._make(fact)
            elif kind == "invalidate":
                if key in self.live_key:
                    row = self.rows[self.live_key.pop(key)]
                    row["valid_to"], row["reason"] = fact.get("at"), fact.get("reason")
                elif standing_folded is not None:
                    self.ended_folded[standing_folded] = (fact.get("at"), fact.get("reason"))
            elif kind == "repeated":
                self._told_repeat(key, fact)
            seq = fact.get("seq")
            if isinstance(seq, int) and seq > self.seq:
                self.seq = seq

    def _make(self, fact: dict) -> None:
        """Intention: a new fact, numbered on, found by each of its parts and by its key."""
        given = fact.get("row") or {}
        row = {"id": self.next_id}
        for name in _ROW:
            row[name] = given.get(name)
        row.update(valid_to=None, reason=None, recorded_at=fact.get("ts"), seq=fact.get("seq"))
        self.rows[row["id"]] = row
        for name in FOUND_BY:
            if row.get(name) is not None:
                self.by[name].setdefault(row[name], []).append(row["id"])
        self.by_key.setdefault(row["key"], []).append(row["id"])
        self.live_key[row["key"]] = row["id"]
        if self._words is not None:
            self._index_words(row)

    def _told_repeat(self, key: str, fact: dict) -> None:
        """Intention: a `repeated` entry added to the fact's told count (as the old view's repeat table did)."""
        try:
            count = int(fact.get("count") or 0)
        except (TypeError, ValueError):  # fault: ok a count that is no number tells nothing, as before
            count = 0
        if not key or count <= 0:
            return
        held = self.repeats.setdefault(key, [0, None, None, 0])
        held[0] += count
        held[3] = max(0, held[3] - count)
        first, last = fact.get("first"), fact.get("last")
        if held[1] is None or (first is not None and first < held[1]):
            held[1] = first
        if held[2] is None or (last is not None and last > held[2]):
            held[2] = last

    def note_repeat(self, key: str, when: str) -> None:
        """Intention: one live restatement of a standing fact - counted, not written (until the seal)."""
        with self._lock:
            held = self.repeats.setdefault(str(key), [0, None, None, 0])
            held[3] += 1
            held[1] = held[1] if held[1] is not None else when
            held[2] = when

    def unsealed(self) -> list:
        """Intention: every fact with repeats the lane has not been told - (key, unsealed, first, last)."""
        with self._lock:
            return [(key, held[3], held[1], held[2]) for key, held in sorted(self.repeats.items()) if held[3] > 0]

    # -- asking -----------------------------------------------------------------

    def live(self, number: int) -> bool:
        """Intention: whether edge fact `number` still stands."""
        return self.rows[number]["valid_to"] is None and self.rows[number]["reason"] is None

    def found_by(self, name: str, value) -> list:
        """Intention: the numbers of the edge facts whose `name` part is `value`."""
        return list(self.by[name].get(value, ()))

    def holding_word(self, word: str) -> set:
        """Intention: the numbers of the edge facts whose subject, attr or value hold `word` (a whole word, lower
        case), ended or not."""
        with self._lock:
            if self._words is None:
                self._words = {}
                for row in self.rows.values():
                    self._index_words(row)
            return set(self._words.get(word, ()))

    def _index_words(self, row: dict) -> None:
        """Intention: one fact's words added to the edge's words."""
        from warp2.store.small_kg.names import words_of
        for part in ("subject", "attr", "value"):
            for word in words_of(row.get(part)):
                self._words.setdefault(word, []).append(row["id"])
