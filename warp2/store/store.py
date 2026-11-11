# WARP2/warp2/store/store.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/store.py
#  Used by   : every piece that asks what WARP2 knows or tells it something.
#              The ONE door to the store.
#  Uses      : warp2/store/schema.py, warp2/store/projection.py,
#              warp2/record/journal.py (the fact lane), warp2/tags/lane.py (the
#              same lane in tags), warp2/tags/grounding.py (every fact graded),
#              warp2/record/evidence.py
#              (payloads), warp2/record/bounds.py, warp2/util.py.
#  Description:
#    The door. A fact is asserted into an append-only lane and reflected into
#    the projected view; nothing is overwritten; the view can be thrown away
#    and rebuilt from the lane at any time.
#  User intention (Andrew):
#    "All graph I/O belongs ONLY in kg/" was WARP's law, violated twenty times
#    (incident ERR-KG-001), because the graph was a file anyone could open. Here
#    the durable form is a lane and the queryable form is a rebuildable
#    database, so a second writer is not a temptation — it is a rebuild away
#    from being irrelevant.
# ============================================================================
from __future__ import annotations

from pathlib import Path
from contextlib import contextmanager
from functools import wraps
from warp2.record.locks import Lock

from warp2.record import bounds
from warp2.record.evidence import Evidence
from warp2.store import schema
from warp2.store.projection import Projection
from warp2.util import ensure_dir, now_iso


# Intention: ONE DEFINITION OF WHERE THE STORE LIVES. The store's bytes sit in
# a folder named `store` under the state folder. That one sentence used to be
# spelled out at every call site — `state / "store"` appears in work/loop.py,
# ui/snapshot.py four times, ask/window.py twice and store/reader.py — and a
# caller who did not know the convention did not get an error. It got a SECOND,
# EMPTY record, created on the spot, and nothing anywhere said so.
#
# MEASURED on Andrew's tree 2026-09-11: `state/store/facts/facts.jsonl` held the
# live 1.35M-fact lane while `state/facts/facts.jsonl` held 4,855 entries from
# hand-run programs that had passed the state folder, and `state/facts.db/` and
# `state/store.sqlite3/` were empty folders left by two more spellings. The
# correction program written the day before, `reopen_false_builds.py`, passed
# the state folder — so it would have read the empty lane and reported that
# there was nothing to correct.
#
# Asking twice gives the same answer, on purpose: a folder already named
# `store` IS the home. So both spellings name the same bytes, nothing nests,
# and every existing call site keeps pointing exactly where it pointed before.
STORE_FOLDER = "store"


def store_home(state) -> Path:
    """The folder holding the store's bytes, given the state folder.

    Intention: the caller says where state lives; this says where the store
    lives inside it. Idempotent, so it cannot be applied twice by mistake.
    """
    state = Path(state)
    return state if state.name == STORE_FOLDER else state / STORE_FOLDER


# Intention: HOW LONG A BATCH KEEPS THE LANE BEFORE IT LETS OTHERS IN. Long
# enough that hundreds of facts share one lock and one disk sync; short enough
# that the web lane, waiting to write one fact, never waits more than a blink.
BATCH_HOLD_SECONDS = 2.0


def _serialized(method):
    """Keep lane append, projection update and recovery in one cross-process order."""
    @wraps(method)
    def guarded(self, *args, **kwargs):
        """Intention: run the method under the lane lock, bringing the view up to the lane first for a write.
        Inside this thread's batch the lock is already held and the view already matched, so neither is
        done again; the batch lets others in between whole writes.
        """
        hold = self._hold_here()
        if hold is not None:
            hold.depth += 1
            try:
                return method(self, *args, **kwargs)
            finally:
                hold.depth -= 1
                if hold.depth == 0 and method.__name__ in ("assert_fact", "invalidate"):
                    hold.breathe()
        with Lock(self.lane.path, seconds=600):
            if method.__name__ in ("assert_fact", "invalidate"):
                self._match_view_to_lane()
            return method(self, *args, **kwargs)
    return guarded


class _BatchHold:
    """One thread's hold on the lane for many writes.

    Intention: MEASURED 2026-10-26 on Andrew's tree: about 140 ms a fact, because
    every fact took the lane lock, re-read the lane's tail to match the view, and
    synced the disk. 429,074 web joins waiting meant 17 hours. Held once for many
    facts, the lock, the match and the sync are paid once per hold instead.
    """

    def __init__(self, store, seconds: float) -> None:
        """Intention: remember the store and how long to keep the lane before letting others in."""
        self.store = store
        self.seconds = float(seconds)
        self.depth = 0
        self.lock = None
        self.taken_at = 0.0
        self.holds = 0

    def take(self) -> None:
        """Intention: take the lane lock, bring the view up to the lane once, and ask the lane to sync later."""
        import time
        self.lock = Lock(self.store.lane.path, seconds=600)
        self.lock.__enter__()
        try:
            Store._match_view_to_lane.__wrapped__(self.store)
            self.store.lane.sync_later = True
        except BaseException:
            self.lock.__exit__(None, None, None)
            self.lock = None
            raise
        self.taken_at = time.monotonic()
        self.holds += 1

    def give_back(self) -> None:
        """Intention: sync what was written, stop syncing later, and let the lane go."""
        if self.lock is None:
            return
        try:
            self.store.lane.sync_later = False
            sync = getattr(self.store.lane, "sync_now", None)
            if sync is not None:
                sync()
        finally:
            self.lock.__exit__(None, None, None)
            self.lock = None

    def breathe(self) -> None:
        """Intention: between whole writes, after the hold's share of time, let others write, then take it again."""
        import time
        if time.monotonic() - self.taken_at >= self.seconds:
            self.give_back()
            self.take()


class Store:
    """What WARP2 knows.

    Intention: one door, one vocabulary, one truth about time. Callers state
    facts and ask questions; where the bytes live is this file's business and
    nobody else's.
    """

    def __init__(self, state: Path, evidence: Evidence | None = None,
                 run: str = "", stamp: dict | None = None,
                 view_path: Path | None = None) -> None:
        """Intention: open the store: settle its folder, open the evidence, the lane and the view, and bring them
        in line.
        """
        # Intention: the caller may name the state folder or the store folder
        # inside it. `store_home` settles which, once, for everybody.
        self.state = ensure_dir(store_home(state))
        self.evidence = evidence or Evidence(self.state / "evidence")
        # Intention: the fact lane is its own lane — separate from actions and
        # from receipts — because what the system BELIEVES and what it DID are
        # different records with different lifetimes.
        # AND IT IS WRITTEN IN TAGS (Andrew, 2026-09-24: "All of the kg and
        # its parts should be in the form of the 3 tag types"). The tag lane
        # (warp2/tags/lane.py) is the same kind of lane — chained, locked,
        # rotated — holding each write as its signatures and tags. A
        # workspace with the old fact lane stays on it until it is converted
        # (EAT_KG_INTO_TAGS.bat); a new workspace starts in tags.
        from warp2.tags.lane import TagLane, open_lane
        self.lane = open_lane(self.state, self.evidence)
        if isinstance(self.lane, TagLane):
            self.lane.resolve = self._stood
        # Intention: THE VIEW DOES NOT LIVE IN THE SYNCED TREE. It is
        # rebuildable, so it is volatile runtime state and belongs where the
        # stop flag and the locks live — the same resolver, so there is one
        # thing to point elsewhere in a test. Found the hard way on
        # 2026-08-27: creating it under the OneDrive-backed folder failed with
        # "disk I/O error" before a single row was written, and a synced
        # database is a corruption waiting to happen even where it succeeds.
        # The durable half — the fact lane and the evidence — stays in the tree,
        # which is the whole point of the view being a projection.
        with Lock(self.lane.path, seconds=600):
            self.view = Projection(Path(view_path) if view_path else self._default_view())
        self.run = run
        self.stamp = stamp or {}
        # Intention: the semantic layer is ATTACHED, not imported. The store
        # knows nothing about how things are summarised — it only offers the
        # moment at which summarising is cheap, which is the moment a fact
        # arrives. Nothing is distilled by a pass over everything.
        self.distiller = None
        # Intention: the tag types' applier, attached like the distiller (the
        # loop attaches it); None means no made types are applied.
        self.applier = None
        # Intention: who is speaking, as a grade, for the writes inside a
        # `with store.as_source(level):` block (warp2/tags/grounding.py).
        self._speaking: list = []
        self._match_view_to_lane()

    # Intention: one name per workspace, derived from where its state lives, so
    # two WARP2 trees on one machine never share a view — and so a person can
    # find it without being told where it is.
    def _default_view(self) -> Path:
        from warp2.record.stop import runtime_dir
        from warp2.util import sha256_hex
        tag = sha256_hex(str(self.state.resolve()).encode("utf-8"))[:12]
        return runtime_dir() / "store" / f"view-{tag}.sqlite3"

    # Intention: A PROJECTION IS ONLY TRUE OF THE THING IT PROJECTS. Checked at
    # open, because that is the one moment where rebuilding costs nothing that
    # was not already going to be paid. Found the hard way: a state folder was
    # deleted and its view — which lives elsewhere on purpose, outside the
    # synced tree — was not, so the store reported 32 facts while the queue
    # read twelve open items out of a projection of a lane that no longer
    # existed. Nothing anywhere noticed.
    @_serialized
    def _match_view_to_lane(self) -> dict:
        # Intention: opening a current view reads a tail, never counts the entire archive.
        lane = str(self.lane.path.resolve())
        last = self.lane._last_entry()
        entries = int(last.get("seq", -1)) + 1
        owner, applied = self.view.belongs_to()
        head = (self.view.one("SELECT value FROM meta WHERE name='head'") or {}).get("value", "")
        version = (self.view.one("SELECT value FROM meta WHERE name='replay_version'") or {}).get("value")
        if owner == lane and version == "2":
            # Intention: THE HEAD IS THE TEST, THE COUNT IS A HINT. A view whose
            # head is the lane's last entry has been replayed to the tip; that
            # is what "current" means. The count was being asked to mean the
            # same thing and cannot, because `entries` comes from the last
            # entry's GLOBAL sequence while the projection holds only what the
            # files present could produce — so a lane whose archive segments are
            # missing or unreadable can never make the two agree.
            #
            # MEASURED 2026-09-11 on a copy of the live lane with its archive
            # absent: applied 46,302 against entries 1,346,835, `catch_up`
            # refusing, and the WHOLE projection rebuilt on every single call.
            # Writes went from 1 ms to 913 ms — 944 times slower — and the only
            # thing said about it was "projection absent, legacy or replaced
            # lane", on a path nobody reads. Silence and a 900x slowdown is the
            # worst pair of the two.
            if head and head == last.get("hash", ""):
                short = applied != entries
                return {"rebuilt": 0, "caught_up": 0,
                        "why": ("the projection is at the lane's head but holds "
                                f"{applied} of {entries} entries — archived "
                                "segments are missing or unreadable") if short else "",
                        "short": short}
            if 0 < applied < entries and head:
                try:
                    count = self.view.catch_up(self._facts_after(applied - 1), applied, head)
                    return {"rebuilt": 0, "caught_up": count, "why": "replayed missing facts"}
                except ValueError:
                    pass
        count = self.rebuild()
        return {"rebuilt": count, "caught_up": 0, "why": "projection absent, legacy or replaced lane"}

    # -- writing -------------------------------------------------------------

    def _hold_here(self):
        """Intention: this thread's batch hold on the lane, or None when it holds none."""
        import threading
        return getattr(self, "_holds", {}).get(threading.get_ident())

    @contextmanager
    def batch(self, seconds: float | None = None):
        """Many writes under one hold of the lane.

        Intention: the same facts, the same lane, the same order as writing them
        one by one; only the lock, the view check and the disk sync are shared.
        Every BATCH_HOLD_SECONDS (between whole writes) the lane is let go and
        taken again, so another process's write waits a moment, never the whole
        batch. A batch inside a batch is the same batch.
        """
        import threading
        if self._hold_here() is not None:
            yield self
            return
        if not hasattr(self, "_holds"):
            self._holds = {}
        hold = _BatchHold(self, BATCH_HOLD_SECONDS if seconds is None else seconds)
        hold.take()
        self._holds[threading.get_ident()] = hold
        try:
            yield self
        finally:
            self._holds.pop(threading.get_ident(), None)
            hold.give_back()

    @contextmanager
    def as_source(self, level: int):
        """Every write inside the block is graded as coming from this source.

        Intention: the writer that knows who is speaking says it once — the
        conversation for Andrew, the gate for a proof, the index for what code
        read — instead of every one of its facts guessing.
        """
        self._speaking.append(int(level))
        try:
            yield self
        finally:
            self._speaking.pop()

    @_serialized
    def assert_fact(self, subject: str, relation: str, obj: str | None = None,
                    attr: str | None = None, value: object = None,
                    confidence: int | None = None, valid_from: str | None = None,
                    seq: int | None = None) -> str:
        """State one thing that is true, and return the fact's identity.

        Intention: validated first, recorded second, projected third — in that
        order, so a fact the vocabulary refuses never reaches the lane, and a
        fact in the lane is always reflected in the view.
        """
        schema.validate({"subject": subject, "relation": relation, "object": obj,
                         "key": attr, "confidence": confidence})
        stored, evidence_digest = self._value_of(value)
        key = schema.fact_key(subject, relation, obj, attr, value)
        when = valid_from or now_iso()
        # Intention: EVERY FACT IS GRADED AS IT IS WRITTEN (Andrew, 2026-09-25:
        # "ground things in logic and previous known results ... weights
        # everything else off of levels of confidence of the source"). The
        # writer that knows who is speaking said so; otherwise the fact's
        # shape decides (warp2/tags/grounding.py).
        from warp2.tags import grounding
        level = grounding.grade({"subject": subject, "relation": relation, "object": obj,
                                 "attr": attr, "value": stored},
                                self._speaking[-1] if self._speaking else None)

        # Intention: an attribute is the one place a new statement REPLACES an
        # old one — a thing has one status at a time. It is done by ending the
        # previous fact, never by editing it, so "what did we believe last
        # Tuesday" stays answerable.
        if relation == schema.ATTRIBUTE:
            # Intention: A WEAKER WORD NEVER REPLACES A STRONGER ONE. What a
            # test proved, or code read exactly, or Andrew said, is not undone
            # by something known less well; the weaker value is kept beside it
            # as a claim (`claimed:<attr>`), where it can be seen and checked,
            # and it does not spread as if it were true.
            stronger = [e for e in self.current(subject=subject, attr=attr)
                        if e["key"] != key and grounding.of(e) > level]
            if stronger and not str(attr).startswith("claimed:"):
                return self.assert_fact(subject, "has", attr=f"claimed:{attr}", value=value,
                                        confidence=confidence, valid_from=valid_from, seq=seq)
            for existing in self.current(subject=subject, attr=attr):
                if existing["key"] != key:
                    self.invalidate(existing["key"], reason=f"superseded by {key}", at=when)

        # Intention: A RECORD OF WHAT CHANGED, NOT OF WHAT WAS SAID AGAIN.
        # The key already covers subject, relation, object, attribute and
        # value, so a live fact with this key is this exact statement, already
        # standing. Appending it again moves nothing: the projection has said
        # since the first day that "the same claim asserted twice is one fact"
        # and ignores the row. Only the lane grew.
        # MEASURED on Andrew's lane 2026-09-11: 1,170,587 asserts, 407,823
        # distinct facts — **65.2% of everything ever written was a restatement
        # of something already exactly true.** That is the compression he asked
        # for, and it is taken by not writing it in the first place.
        # The key alone decides, because the view's `fact_live` index is UNIQUE
        # on (key) WHERE valid_to IS NULL — a live fact with this key can only
        # exist once, so a second statement of it could never be taken anyway.
        # That also means CONFIDENCE IS FIXED AT FIRST STATEMENT: re-stating
        # the same value with a different number used to write a lane entry the
        # view would ignore for ever, which is a record of something that did
        # not happen. To change how strongly a thing is believed, end the fact
        # and state it again.
        if self.view.one("SELECT key FROM fact"
                         " WHERE key = ? AND valid_to IS NULL LIMIT 1", (key,)):
            # Intention (Andrew, 2026-10-29: "if there is repeated data, it should be the same tag over and over again
            # ... reduce that repeating down to just a knowledge of that it did repeat"; BUILD_LOG 908): the same tag
            # (the same key) — and the repeat kept as knowledge: counted in the view now, told to the lane as one
            # `repeated` tag per fact at the seal (flush_repeats), never as another copy of the fact.
            self.view.note_repeat(key, when)
            return key

        row = {
            "key": key, "subject": subject, "relation": relation, "object": obj,
            "attr": attr, "value": stored, "evidence": evidence_digest,
            "confidence": confidence, "valid_from": when,
            "run": self.run, "stamp": _stamp_digest(self.stamp), "seq": seq,
            "proof": level,
        }
        # Intention: an absent field is not written. Most facts are a plain
        # relation with no attribute, value, evidence or confidence, and writing
        # `"attr": null` five times per fact is exactly the shape of boilerplate
        # that put 1.7 KB on every one of WARP's 399,128 tags. Measured here at
        # roughly a tenth of the lane's bytes.
        entry = self.lane.append({
            "fact": "assert",
            "row": {name: field for name, field in row.items() if field not in (None, "")},
        })
        self.view.apply(entry)
        if self.distiller is not None and relation == schema.ATTRIBUTE:
            self.distiller.cover_fact(subject, attr, value)
        # Intention: THE TAG TYPES OF THE WRITE FAMILY APPLY NOW, by code
        # (warp2/tags/apply.py) — and what Andrew states sets off the stated
        # family. Optional, like the distiller: a store with no applier works.
        if self.applier is not None:
            event = {"subject": subject, "relation": relation, "object": obj, "attr": attr,
                     "value": stored}
            self.applier.on("write", event)
            if attr == "user_intention":
                self.applier.on("stated", event)
        return key

    @_serialized
    def invalidate(self, key: str, reason: str, at: str | None = None) -> dict:
        """Say that a fact stopped being true, and why.

        Intention: the alternative — deleting it, or editing it in place — makes
        the store unable to explain a decision that was correct on the
        information available at the time. That is the question a build log
        exists to answer, so the store must be able to answer it too.
        """
        entry = self.lane.append({
            "fact": "invalidate", "key": key, "reason": reason, "at": at or now_iso(),
        })
        self.view.apply(entry)
        return entry

    # Intention: a fact holds facts, not payloads. Anything big enough to be the
    # thing itself goes to the evidence lane and leaves a digest — the rule that
    # answers WARP's 1.7 KB per tag directly.
    def _value_of(self, value: object) -> tuple:
        if value is None:
            return None, None
        if isinstance(value, (str, int, float, bool)) and not bounds.is_payload(value):
            return (value if isinstance(value, str) else str(value)), None
        reference = self.evidence.reference(value, bounds.PREVIEW_CHARS)
        return reference["preview"], reference["evidence"]

    # -- reading -------------------------------------------------------------

    def close(self) -> None:
        """Release this connection without closing another component's locks."""
        try:
            self.flush_repeats()
        except Exception:  # noqa: BLE001 — closing never fails on the repeat tags; they stay unsealed for next time
            pass
        self.view.db.close()

    @_serialized
    def flush_repeats(self) -> int:
        """Intention (BUILD_LOG 908): every repeat the lane has not been told, written as ONE `repeated` tag per fact
        (how many times, first and last) — the knowledge that it repeated, in the record, so a rebuilt view knows it
        too. The entry goes through the view like every other (BUILD_LOG 932: it was only subtracted from `unsealed`,
        never added to `count`, so the writer's own view forgot every repeat it sealed until a rebuild; and the view's
        checkpoint did not move, so the next open replayed the entry and counted it again). How many facts were told."""
        told = 0
        for key, count, first, last in self.view.unsealed_repeats():
            entry = self.lane.append({"fact": "repeated", "key": key, "count": int(count), "first": first, "last": last})
            self.view.apply(entry)
            told += 1
        return told

    def repeats_of(self, key: str) -> dict | None:
        """Intention: how often a fact was said again, and when — None when never (BUILD_LOG 908)."""
        return self.view.repeats_of(key)

    def current(self, subject: str | None = None, relation: str | None = None,
                obj: str | None = None, attr: str | None = None,
                limit: int | None = None, value=None) -> list:
        """What is true now.

        Intention: the default question. Everything else — history, as-of,
        traversal — is a deliberate step away from it, so the ordinary case
        cannot accidentally read superseded facts.

        Intention (BUILD_LOG 932): `value` narrows an attribute question to one value in the query itself
        (`current(attr="kind", value="project")`), on the fact_attr_value index, instead of every live row of
        the attribute being built into a dict and thrown away by the caller.
        """
        where = ["valid_to IS NULL"]
        params: list = []
        for column, given in (("subject", subject), ("relation", relation),
                              ("object", obj), ("attr", attr), ("value", None if value is None else str(value))):
            if given is not None:
                where.append(f"{column} = ?")
                params.append(given)
        # Intention: ONE STATUS AT A TIME, AT THE READ BOUNDARY TOO. The
        # supersede above ends the previous fact — but it can only end what the
        # WRITER'S OWN VIEW could see, and two writers on one lane each hold
        # their own view. MEASURED on the live record 2026-09-04: 118
        # subject/attribute pairs had more than one live row, and the one that
        # made it visible was `attempts` on a work item reading 8, then 6, then
        # 8 again inside a single process — the counter MAX_ATTEMPTS sinks on.
        # `clause:asserts_behaviour` had five live `passed` rows (2, 17, 13,
        # 15, 12) and the gate's own scoreboard was reading the first.
        #
        # Readers had already split over it: six ask for `found[-1]` and the
        # rest for `facts[0]`, which is the same disagreement written twice.
        # Answering the attribute question with the LAST STATEMENT makes both
        # spellings correct and needs no caller to change. Only for attribute
        # questions: "everything about this subject" is a different question,
        # and there every live row is a real row of the record.
        if attr is not None:
            where.append(
                "NOT EXISTS (SELECT 1 FROM fact AS newer"
                " WHERE newer.valid_to IS NULL AND newer.attr IS NOT NULL"
                " AND newer.subject = fact.subject AND newer.attr = fact.attr"
                " AND newer.id > fact.id)")
        # Intention: A CALLER THAT WANTS THE FIRST THOUSAND SHOULD NOT BE HANDED
        # A MILLION AND TOLD TO SLICE. `undescribed_things` asked for every live
        # fact and then took `[:1000]` — measured on the live store 2026-09-11,
        # that built 1.35 million dictionaries to look at a thousand of them,
        # 2.4 s of every derivation. The bound belongs in the query.
        bounded = f" LIMIT {int(limit)}" if limit else ""
        return self.view.query(
            f"SELECT * FROM fact WHERE {' AND '.join(where)} ORDER BY id{bounded}",
            tuple(params)
        )

    def pairs(self, relation: str) -> list:
        """Every live (subject, object) of one relation, as plain tuples.

        Intention: THE NARROW DOOR, for the questions that are about a SHAPE
        rather than about facts. The tag network asks what derives what, a
        quarter of a million rows at a time, and every one of those rows was
        being built into a twelve-key dict on the way past. Measured on the
        live store 2026-09-11: the refinement asked this twice per pass and
        spent 1.4 s making dictionaries it threw away.
        """
        return self.view.rows(
            "SELECT subject, object FROM fact"
            " WHERE valid_to IS NULL AND relation = ? AND object IS NOT NULL",
            (str(relation),))

    def degrees(self, relations, prefix: str) -> dict:
        """How many live relations of these kinds touch each thing whose name starts with `prefix`.

        Intention: the narrow door once more, for a COUNT. The wiring stage
        wanted only "how connected is each concept", and pulled every live
        pair of seven relations into Python to count them; seen 2026-11-06
        23:50 UTC, the runner wrote nothing for 122 s inside that loop
        (state/diagnostics/stuck_stacks.txt). The database groups and counts
        in one pass. Both ends of a fact are counted, as the loop did, and
        only facts still live with an object.
        """
        kinds = tuple(str(r) for r in relations)
        if not kinds:
            return {}
        marks = ",".join("?" * len(kinds))
        live = f"valid_to IS NULL AND object IS NOT NULL AND relation IN ({marks})"
        rows = self.view.rows(
            "SELECT end_, COUNT(*) FROM ("
            f" SELECT subject AS end_ FROM fact WHERE {live}"
            " UNION ALL"
            f" SELECT object AS end_ FROM fact WHERE {live}"
            ") WHERE substr(end_, 1, ?) = ? GROUP BY end_",
            kinds + kinds + (len(str(prefix)), str(prefix)))
        return {str(end): int(count) for end, count in rows}

    def attributed_like(self, prefix: str) -> list:
        """Every live (subject, attr) whose attribute starts with `prefix`.

        Intention: the narrow door again, for the one family of attributes
        whose NAME carries the data. A candidate word is written as
        `candidate:<word>` because an attribute holds ONE live value per
        subject — see `assert_fact` — so a single `candidate` attribute could
        hold only the last word proposed. The name therefore varies, and
        `attributed()` cannot be asked for it.

        Reading it as two columns is the whole point. MEASURED in a container
        2026-09-11: `confirm_candidates` asked for EVERY live attribute fact and
        built a full row dict for each on the way past, at about 5.9 us a fact —
        on a store the size of Andrew's that is seconds of every refinement
        pass, spent almost entirely on facts that are not candidates.
        """
        return self.view.rows(
            "SELECT subject, attr FROM fact"
            " WHERE valid_to IS NULL AND attr IS NOT NULL AND attr LIKE ?",
            (f"{str(prefix)}%",))

    def attributed(self, attr: str) -> list:
        """Every live (subject, value) carrying one attribute, as plain tuples.

        Intention: the same narrow door for the other big scan. "Which things
        carry a `kind`" is 45,000 rows on the live store and the answer needed
        is two columns of it.
        """
        return self.view.rows(
            "SELECT subject, value FROM fact"
            " WHERE valid_to IS NULL AND attr = ?", (str(attr),))

    def as_of(self, when: str, subject: str | None = None) -> list:
        """What was true at a moment.

        Intention: the second time axis, and the reason this store is temporal
        at all. `valid_from <= when < valid_to` — the fact was believed then,
        whatever has happened since.
        """
        where = ["valid_from <= ?", "(valid_to IS NULL OR valid_to > ?)"]
        params: list = [when, when]
        if subject is not None:
            where.append("subject = ?")
            params.append(subject)
        return self.view.query(
            f"SELECT * FROM fact WHERE {' AND '.join(where)} ORDER BY id", tuple(params)
        )

    def history(self, subject: str) -> list:
        """Intention: every fact ever held about one subject, ended ones too, in the order they were written.
        """
        # Intention: everything ever believed about one thing, superseded facts
        # included, in order. This is what "dehydrate, never delete" is FOR.
        return self.view.query("SELECT * FROM fact WHERE subject = ? ORDER BY id", (subject,))

    def related(self, subject: str, relations: tuple = (), depth: int = 1,
                backward: bool = False) -> list:
        """Walk the relations outward from one subject.

        Intention: the multi-hop question, which is where a graph beats a
        similarity search by around twenty points and where WARP's real
        questions live — what depends on this, what does this contain, what
        would break. Done as one recursive query so the cost is the database's
        problem and not a Python loop's.
        """
        vocabulary = tuple(r for r in relations if r in schema.RELATIONS)
        clause = ""
        params: list = [subject, max(1, int(depth))]
        if vocabulary:
            clause = " AND f.relation IN (%s)" % ",".join("?" * len(vocabulary))
        near, far = ("object", "subject") if backward else ("subject", "object")
        sql = f"""
            WITH RECURSIVE walk(node, depth) AS (
                SELECT ?, 0
                UNION
                SELECT f.{far}, walk.depth + 1
                  FROM fact f JOIN walk ON f.{near} = walk.node
                 WHERE f.valid_to IS NULL AND f.{far} IS NOT NULL
                   AND walk.depth < ?{clause}
            )
            SELECT DISTINCT f.* FROM fact f JOIN walk ON f.{near} = walk.node
             WHERE f.valid_to IS NULL AND f.{far} IS NOT NULL
               AND walk.depth < ?{clause}
             ORDER BY f.id
        """
        # Intention: the depth bound is needed TWICE — once to stop the walk and
        # once to stop the final join reporting the edges that leave the last
        # ring of nodes. Without the second one, depth=1 returned two hops, which
        # is how a "show me the immediate dependencies" question quietly becomes
        # the whole graph.
        return self.view.query(
            sql, tuple(params + list(vocabulary) + [max(1, int(depth))] + list(vocabulary))
        )

    def search(self, text: str, limit: int = 50) -> list:
        """Free-text search over the readable part of a fact.

        Intention: the third kind of question — neither an exact lookup nor a
        walk. It is here because FTS5 ships inside SQLite and costs nothing to
        have; embeddings are deliberately not here yet, because the questions
        WARP asks are structural and that is where a graph already wins.
        """
        if not self.view.has_text:
            like = f"%{text}%"
            return self.view.query(
                "SELECT * FROM fact WHERE valid_to IS NULL AND (value LIKE ? OR subject LIKE ?)"
                " ORDER BY id LIMIT ?", (like, like, limit))
        return self.view.query(
            "SELECT f.* FROM fact_text t JOIN fact f ON f.id = t.rowid"
            " WHERE fact_text MATCH ? AND f.valid_to IS NULL ORDER BY rank LIMIT ?",
            (text, limit))

    def payload(self, fact: dict) -> str | None:
        """Intention: a fact's full value from the evidence when it has one, else the value on the row."""
        # Intention: a fact's full value, fetched only when asked for. The row
        # carries a preview; the thing itself lives once, in the evidence lane.
        digest = (fact or {}).get("evidence")
        return self.evidence.text(digest) if digest else (fact or {}).get("value")

    # -- the recovery path ---------------------------------------------------

    @_serialized
    def rebuild(self) -> int:
        """Throw the view away and build it again from the lane.

        Intention: this is why the store is a projection. It is also the answer
        to WARP's worst incident — a save that reduced the graph to three nodes
        — which here is not an incident at all.
        """
        count = self.view.rebuild(self._facts())
        self.view.belongs(str(self.lane.path.resolve()), count)
        return count

    # Intention: THE LANE'S ENTRIES AS THE FACTS THEY SAY. The old lane's
    # entries are facts already; the tag lane's are read back from their tags.
    def _facts(self):
        return self.lane.fact_entries() if hasattr(self.lane, "fact_entries") else self.lane.entries()

    def _facts_after(self, seq: int):
        """Intention: the lane's fact entries after a sequence number, from either kind of lane."""
        return (self.lane.fact_entries_after(seq) if hasattr(self.lane, "fact_entries_after")
                else self.lane.entries_after(seq))

    # Intention: the fact a key stands for, as it stood — so ending it can be
    # written as tags on that very fact, not only on its key.
    def _stood(self, key: str) -> dict | None:
        return self.view.one("SELECT subject, relation, object, attr, value FROM fact "
                             "WHERE key = ? ORDER BY id DESC LIMIT 1", (key,))

    def verify(self) -> dict:
        """Intention: check the whole lane's chain and report what was found."""
        return self.lane.verify()

    def verify_tail(self, count: int = 20) -> dict:
        """Verify the recent store record at live-session boundaries."""
        return self.lane.verify_tail(count)

    def weight(self) -> dict:
        """Intention: what the store costs on disk: view, lane and evidence, and the bytes each fact costs in
        all.
        """
        weight = self.view.weight()
        weight["lane_bytes"] = self.lane.weight()["bytes"]
        weight["evidence"] = self.evidence.weight()
        # Intention: the number the audit put a rule around. The view alone is a
        # flattering figure — it is rebuildable, so its bytes are not the cost of
        # keeping a fact. The lane plus the view is.
        facts = weight["facts"] or 1
        weight["bytes_per_fact_total"] = round(
            (weight["db_bytes"] + weight["lane_bytes"]) / facts, 1)
        return weight


def writing_many(store):
    """Intention: a batch on a store that has one; a plain block on anything else (a test's stand-in store)."""
    from contextlib import nullcontext
    batch = getattr(store, "batch", None)
    return batch() if callable(batch) else nullcontext(store)


# Intention: a stamp is carried as one short digest rather than as five columns,
# because the store's job is to say WHICH versions were in force, and the record
# already holds what they were.
def _stamp_digest(stamp: dict) -> str:
    from warp2.record.stamp import COMPARABLE_FIELDS
    from warp2.util import canonical, sha256_hex
    material = canonical([stamp.get(field, "") for field in COMPARABLE_FIELDS])
    return sha256_hex(material.encode("utf-8"))[:16]
