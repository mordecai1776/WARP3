# WARP3/warp2/share/feed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/feed.py
#  Used by   : warp2/work/side/share.py (ShareStep), warp2/share/tests/.
#  Uses      : warp2/share/home.py (ShareHome), warp2/share/sides_view.py
#              (ShareSides), warp2/share/trust.py (MachineKey, Peers, Origins,
#              signed_by — zero trust), warp2/store/store.py (the lane after a point:
#              _facts_after; the one door: assert_fact, invalidate; payload;
#              _stood; its view's has_key - BUILD_LOG 1655c), warp2/store/schema.py (fact_key), warp2/share/held.py
#              (HeldBack: facts held back for a lost evidence blob); stdlib gzip, json, sqlite3, time.
#  Description:
#    The public feed (BUILD_LOG 1155).
#    FeedWriter: this machine's lane, read from where the last turn stopped,
#    every public fact written (its full value, not the evidence preview, so
#    the same fact has the same key everywhere) and every ending of a public
#    fact, into one new numbered chunk (gzip JSON lines) in this machine's
#    feed, with head.json saying how many chunks and how far. Facts and
#    endings that came in from another machine are not written back out
#    (CameIn keeps their keys; an ending taken in says so in its reason).
#    FeedReader: every other machine's feed, its chunks after the last one
#    read, taken in through the store's one door: a fact this machine has
#    never had is stated (marked as come in from that machine); a fact it has
#    — live or ended — is left (ended anywhere is ended everywhere); an ending
#    of a fact live here ends it here. A thing whose kind is not public here
#    but came in public is said public, so it stays on the public side.
#    Both stop at their seconds and carry on from there next turn.
#    Zero trust (BUILD_LOG 1156): every chunk has a signed note (whose, which
#    number, the chunk before's hash, its own hash, how many lines). Only a
#    machine Andrew trusted by its key's fingerprint is read; a chunk is taken
#    only when its note is signed by that machine's pinned key, it follows the
#    last chunk read, and its bytes are the ones signed. A bad signature or a
#    broken line stops the machine and puts the chunk in quarantine; a fork
#    (a chunk that does not follow) stops it; a chunk not yet whole waits.
#    What a peer may do is least: it can add public facts, never make a thing
#    this machine keeps private public, and end only facts that came from a
#    peer, never one this machine said itself. Every fact taken in keeps its
#    origin (machine, chunk), so one machine can be undone in one go.
#    BUILD_LOG 2243: a machine pinned only for the public KG a seed carried
#    (until_chunk on its pin) is read up to that chunk and no further.
#  User intention (Andrew, 2026-11-03 23:33): "We also need to have it work in a
#    zero trust way."
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg ... Those parts should always be trying to
#    improve those shared parts together. So there needs to a lot of
#    communication."
# ============================================================================
"""Writing this machine's public facts to its feed, and taking in every other machine's."""
from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

from warp2.share.held import HeldBack
from warp2.share.home import ShareHome
from warp2.share.sides_view import ShareSides
from warp2.share.trust import MachineKey, Origins, Peers, digest, signed_by

# Intention: the run name a fact taken in from another machine is written under, so it is never written back out.
CAME_IN = "share:"
# Intention: how an ending taken in from another machine begins its reason, so it is never written back out either.
ENDED_ELSEWHERE = "ended on another machine: "


class CameIn:
    """The keys of the facts this machine took in from another, so its writer never sends them back out.

    Intention: the lane is written in tags, and the run a fact was written
    under does not come back out of them; a small table of its own, in this
    machine's state (state/share/came_in.sqlite3), says it instead.
    """

    def __init__(self, home: ShareHome) -> None:
        """Intention: the table, made when first needed."""
        import sqlite3
        path = home.state / "share" / "came_in.sqlite3"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.execute("CREATE TABLE IF NOT EXISTS came_in (key TEXT PRIMARY KEY)")

    def add(self, key: str) -> None:
        """Intention: one fact's key, taken in."""
        self.db.execute("INSERT OR IGNORE INTO came_in (key) VALUES (?)", (str(key),))

    def has(self, key) -> bool:
        """Intention: whether this fact came in from another machine."""
        return bool(key) and self.db.execute("SELECT 1 FROM came_in WHERE key = ?", (str(key),)).fetchone() is not None

    def close(self) -> None:
        """Intention: what was added kept, and the table let go."""
        self.db.commit()
        self.db.close()


def _chunk_name(number: int) -> str:
    """Intention: chunk files sort in the order they were written."""
    return f"{int(number):09d}.jsonl.gz"


def _note_name(number: int) -> str:
    """Intention: a chunk's signed note, beside it."""
    return f"{int(number):09d}.note.json"


def _write_whole(path: Path, data: bytes) -> None:
    """Intention: a file written under another name and renamed, so a reader never sees half of it."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


class FeedWriter:
    """This machine's public facts, appended to its own feed."""

    def __init__(self, store, home: ShareHome, sides: ShareSides | None = None, clock=time.monotonic) -> None:
        """Intention: the store, the share home, the sides (read once if not given), and the clock seconds run on."""
        self.store, self.home, self.clock = store, home, clock
        self.sides = sides or ShareSides.of(store)

    def _assert_line(self, row: dict) -> dict:
        """Intention: a public fact as a feed line with its full value; KeyError when its evidence blob is gone."""
        value = self.store.payload(row) if row.get("evidence") else row.get("value")
        return {"fact": "assert", "key": row.get("key"), "subject": row["subject"], "relation": row["relation"],
                "object": row.get("object"), "attr": row.get("attr"), "value": value,
                "confidence": row.get("confidence"), "valid_from": row.get("valid_from")}

    def _retry_held(self, held: HeldBack, lines: list) -> list:
        """Intention: every held-back fact whose blob is back goes out now; the ones sent are returned to be marked."""
        sent = []
        for line in held.waiting():
            try:
                entry = self._assert_line(dict(line.get("row") or {}))
            except (KeyError, TypeError):
                continue
            lines.append(json.dumps(entry, ensure_ascii=False, sort_keys=True, default=str))
            sent.append({"event": "sent", "seq": line.get("seq"), "key": line.get("key")})
        return sent

    def _entry(self, said: dict) -> dict | None:
        """Intention: one lane entry as a feed line — a public fact with its full value, a public fact's ending — or None."""
        if said.get("fact") == "assert":
            row = dict(said.get("row") or {})
            if not self.sides.public(row) or self.came_in.has(row.get("key")):
                return None
            try:
                return self._assert_line(row)
            except KeyError:
                # Intention: a fact whose evidence blob is gone cannot be sent whole (a preview would key wrong on
                # the other machine), so it is left out and counted; the feed goes on past it instead of stopping
                # on it every turn (2026-11-04, share_public_kg KeyError). It is named on file (seq, key, the
                # missing digest) and tried again each turn, so held back means "not this turn", not "gone".
                self.lost_evidence += 1
                self.held_now.append({"event": "held", "seq": said.get("seq"), "key": row.get("key"),
                                      "evidence": row.get("evidence"), "row": row})
                return None
        if said.get("fact") == "invalidate":
            if str(said.get("reason") or "").startswith(ENDED_ELSEWHERE):
                return None
            stood = self.store._stood(str(said.get("key") or ""))
            if not stood or not self.sides.public(stood):
                return None
            # Intention: the ended fact's own words go with its key, so a machine that keyed it from the words it
            # was sent (a number sent as text keys differently) finds it too.
            return {"fact": "invalidate", "key": said["key"], "reason": said.get("reason", ""), "at": said.get("at", ""),
                    "subject": stood.get("subject"), "relation": stood.get("relation"), "object": stood.get("object"),
                    "attr": stood.get("attr"), "value": stood.get("value")}
        return None

    def write(self, seconds: float) -> dict:
        """Lane entries after the mark, public ones into one new chunk, until the seconds are spent.

        Intention: one chunk a turn, so a reader can take a chunk whole; the
        mark moves only after the chunk and head.json are written, so a stop
        loses nothing and writes nothing twice. The seconds run from the first
        entry after the mark (BUILD_LOG 2221), not from the asking.
        """
        self.key = MachineKey(self.home)
        self.key.publish()
        self._sign_written()
        marks = self.home.marks()
        mark = int(marks.get("written_seq", -1))
        lines, last, read = [], mark, 0
        self.came_in = CameIn(self.home)
        self.lost_evidence, self.held_now = 0, []
        held = HeldBack(self.home)
        sent = self._retry_held(held, lines)
        # Intention (Andrew, 2026-11-23 19:33: "Then get it to update it"; BUILD_LOG 2221): THE TURN'S SECONDS ARE FOR
        # READING, NOT FOR REACHING THE MARK. Measured on the live lane: the first entry after the mark came 33.5 s
        # after asking (the segment's small form opened, its book read in, and the 41,434 entries before the mark in
        # that segment passed over); after that 27,092 entries came a second. The turn gave the whole write 30 s, so
        # every turn ended on its first entry - the feed moved one fact a turn and sat at seq 10.23 million while the
        # lane was at 15.67 million. Now the seconds are counted from the first entry, and how long it took to reach
        # it is said with the result.
        began, ends, reach = self.clock(), None, None
        try:
            for said in self.store._facts_after(mark):
                if ends is None:
                    reach = self.clock() - began
                    ends = self.clock() + max(0.0, float(seconds))
                last = int(said.get("seq", last))
                read += 1
                line = self._entry(said)
                if line is not None:
                    lines.append(json.dumps(line, ensure_ascii=False, sort_keys=True, default=str))
                if self.clock() >= ends:
                    break
        finally:
            self.came_in.close()
        if last == mark and not lines:
            return {"read": 0, "written": 0, "chunk": None, "lost_evidence": 0, "held_back": [], "held_back_sent": 0}
        feed = self.home.own_feed()
        number = int(marks.get("chunks", 0))
        if lines:
            data = gzip.compress(("\n".join(lines) + "\n").encode("utf-8"))
            _write_whole(feed / _chunk_name(number), data)
            self._note(feed, marks, number, data, len(lines), last)
            number += 1
            head = {"machine": self.home.machine, "chunks": number, "last_seq": last, "key": self.key.public_hex,
                    "facts": int(marks.get("facts", 0)) + len(lines)}
            _write_whole(feed / "head.json", json.dumps(head, sort_keys=True).encode("utf-8"))
        marks.update(written_seq=last, chunks=number, signed=number, facts=int(marks.get("facts", 0)) + len(lines))
        # Intention (BUILD_LOG 2221): how many lane entries this turn read, kept so the share step can tell whether more
        # than one turn's reading is waiting (ShareStep.behind).
        marks["last_turn_read"] = int(read)
        self.home.keep_marks(marks)
        # Intention: held and sent are put on file only after the chunk and the mark are kept, so a stop between
        # never marks a fact sent that did not go out.
        held.add(self.held_now + sent)
        named = [{"seq": h["seq"], "key": h["key"], "evidence": h["evidence"]} for h in self.held_now[:20]]
        return {"read": read, "written": len(lines), "chunk": number - 1 if lines else None, "to_seq": last,
                "lost_evidence": self.lost_evidence, "held_back": named, "held_back_sent": len(sent),
                "seconds_to_reach_the_mark": None if reach is None else round(reach, 1)}

    def _note(self, feed: Path, marks: dict, number: int, data: bytes, count: int, last) -> None:
        """Intention: one chunk's signed note, chained to the chunk before; the chain's end kept in the marks."""
        note = self.key.sign({"machine": self.home.machine, "chunk": int(number), "prev": marks.get("written_hash", ""),
                              "sha256": digest(data), "lines": int(count), "to_seq": last})
        _write_whole(feed / _note_name(number), json.dumps(note, sort_keys=True).encode("utf-8"))
        marks["written_hash"] = note["sha256"]

    def _sign_written(self) -> None:
        """Intention: chunks written before chunks were signed get their notes now, in order, so the feed is whole."""
        marks = self.home.marks()
        feed = self.home.own_feed()
        signed = int(marks.get("signed", 0))
        if signed >= int(marks.get("chunks", 0)):
            return
        for number in range(signed, int(marks.get("chunks", 0))):
            data = (feed / _chunk_name(number)).read_bytes()
            count = sum(1 for text in gzip.decompress(data).decode("utf-8").splitlines() if text.strip())
            if number == 0:
                marks["written_hash"] = ""
            self._note(feed, marks, number, data, count, None)
        marks["signed"] = int(marks.get("chunks", 0))
        self.home.keep_marks(marks)


class FeedReader:
    """Every trusted machine's feed, each chunk checked whole before it is taken in through the store's one door."""

    def __init__(self, store, home: ShareHome, clock=time.monotonic) -> None:
        """Intention: the store, the share home, and the clock seconds run on."""
        self.store, self.home, self.clock = store, home, clock
        self.news: list = []

    def _known(self, key: str) -> bool:
        """Intention: whether this machine has ever had the fact — live or ended."""
        return self.store.has_key(key)   # Intention (BUILD_LOG 1656c): asked of the KG held small, by the key

    def _live(self, key: str) -> bool:
        """Intention: whether the fact stands here now."""
        return self.store.has_key(key, live=True)   # Intention (BUILD_LOG 1656c): as above

    def _here(self, thing: str) -> bool:
        """Intention: whether this machine already has the thing — then its side here is its own business."""
        return bool(self.store.facts(subject=thing, live=False, limit=1)
                    or self.store.facts(object=thing, live=False, limit=1))

    def _take(self, line: dict, sides: ShareSides, peer: str, number: int) -> str:
        """Intention: one checked line taken in, as little as a peer may do; what happened ("stated", "ended", "had", "refused", "kept")."""
        from warp2.store import schema
        if line.get("fact") == "invalidate":
            keys = [str(line.get("key") or "")]
            if line.get("subject") and line.get("relation"):
                keys.append(schema.fact_key(line["subject"], line["relation"], line.get("object"), line.get("attr"),
                                            line.get("value")))
            for key in keys:
                if key and self._live(key):
                    if not self.came_in.has(key):
                        return "kept"
                    self.store.invalidate(key, reason=ENDED_ELSEWHERE + str(line.get("reason", "")),
                                          at=line.get("at") or None)
                    return "ended"
            return "had"
        key = schema.fact_key(line["subject"], line["relation"], line.get("object"), line.get("attr"),
                              line.get("value"))
        if self._known(key) or (line.get("key") and self._known(str(line["key"]))):
            if self.came_in.has(key):
                self.origins.add(key, peer, number)
            return "had"
        ends = [str(end) for end in (line["subject"], line.get("object")) if end]
        for end in ends:
            if sides.side_of(end) != "public" and (end in sides.said or self._here(end)):
                return "refused"
        for end in ends:
            if sides.side_of(end) != "public":
                self.store.assert_fact(end, "has", attr="side", value="public")
                sides.said[end] = "public"
        stated = self.store.assert_fact(line["subject"], line["relation"], line.get("object"), attr=line.get("attr"),
                                        value=line.get("value"), confidence=line.get("confidence"),
                                        valid_from=line.get("valid_from"))
        self.came_in.add(stated)
        self.origins.add(stated, peer, number)
        return "stated"

    def _quarantine(self, peer: str, number: int, data: bytes, note: dict, why: str, peers: Peers) -> None:
        """Intention: a chunk that failed its check kept aside with why, and its machine stopped until looked at."""
        place = self.home.state / "share" / "quarantine" / str(peer)
        place.mkdir(parents=True, exist_ok=True)
        (place / _chunk_name(number)).write_bytes(data)
        (place / _note_name(number)).write_text(json.dumps(dict(note, why=why), sort_keys=True), encoding="utf-8")
        peers.stop(peer, f"chunk {number}: {why}")
        self.news.append(f"machine {peer} stopped: chunk {number} {why} (kept in state/share/quarantine)")

    def _checked(self, peer: str, number: int, mark: dict, key: str, peers: Peers):
        """One chunk read and checked; its lines, or None to wait, or False when the machine was stopped.

        Intention: the bytes are read once and the same bytes are checked and
        taken, so nothing can change between the check and the taking.
        """
        feed = self.home.feed_of(peer)
        try:
            note = json.loads((feed / _note_name(number)).read_text(encoding="utf-8"))
            data = (feed / _chunk_name(number)).read_bytes()
        except (OSError, ValueError):
            return None
        if not isinstance(note, dict) or not signed_by(note, key):
            self._quarantine(peer, number, data, note if isinstance(note, dict) else {}, "is not signed by its key", peers)
            return False
        if note.get("machine") != peer or note.get("chunk") != number:
            self._quarantine(peer, number, data, note, "is signed for another place", peers)
            return False
        if note.get("prev", "") != mark.get("hash", ""):
            self._quarantine(peer, number, data, note, "does not follow the chunk before (a fork)", peers)
            return False
        if digest(data) != note.get("sha256"):
            return None
        try:
            lines = [json.loads(text) for text in gzip.decompress(data).decode("utf-8").splitlines() if text.strip()]
        except (OSError, ValueError, EOFError):
            lines = None
        if lines is None or len(lines) != note.get("lines") or not all(map(_well_formed, lines)):
            self._quarantine(peer, number, data, note, "has lines that are not facts", peers)
            return False
        return lines, note["sha256"]

    def read(self, seconds: float) -> dict:
        """Every trusted machine's chunks after the last one read, checked, until the seconds are spent; what each gave.

        Intention: whole chunks, so the mark is always a chunk boundary with
        that chunk's hash; facts are written under the run "share:<machine>"
        and kept in CameIn so the writer never sends them back out.
        """
        from warp2.store.store import writing_many
        peers = Peers(self.home)
        self.news = peers.look()
        marks = self.home.marks()
        read_to = dict(marks.get("read", {}))
        ends = self.clock() + max(0.0, float(seconds))
        sides = ShareSides.of(self.store)
        said: dict = {}
        before = getattr(self.store, "run", "")
        self.came_in = CameIn(self.home)
        self.origins = Origins(self.home, db=self.came_in.db)
        try:
            for peer in self.home.peers():
                key = peers.trusted_key(peer)
                if not key:
                    continue
                got = said.setdefault(peer, {"chunks": 0, "stated": 0, "ended": 0, "had": 0, "refused": 0, "kept": 0})
                self.store.run = CAME_IN + peer
                mark = read_to.get(peer)
                mark = mark if isinstance(mark, dict) else {"chunk": 0, "hash": ""}
                until = peers.until(peer)   # BUILD_LOG 2243: a seed's public KG is read up to its last chunk only
                while self.clock() < ends:
                    number = int(mark["chunk"])
                    if until is not None and number >= until:
                        break
                    checked = self._checked(peer, number, mark, key, peers)
                    if not checked:
                        break
                    lines, chunk_hash = checked
                    with writing_many(self.store):
                        for line in lines:
                            got[self._take(line, sides, peer, number)] += 1
                    mark = {"chunk": number + 1, "hash": chunk_hash}
                    got["chunks"] += 1
                    read_to[peer] = mark
                    marks["read"] = read_to
                    self.home.keep_marks(marks)
                    self.origins.db.commit()
        finally:
            self.store.run = before
            self.origins.close()
            self.came_in.close()
        return said


def _well_formed(line) -> bool:
    """Intention: a line is a fact or an ending, with the words a fact needs, and nothing else gets past."""
    if not isinstance(line, dict) or line.get("fact") not in ("assert", "invalidate"):
        return False
    if line["fact"] == "invalidate":
        return isinstance(line.get("key"), str)
    return (isinstance(line.get("subject"), str) and bool(line["subject"]) and isinstance(line.get("relation"), str)
            and bool(line["relation"]) and (line.get("object") is None or isinstance(line["object"], str))
            and (line.get("attr") is None or isinstance(line["attr"], str)))
