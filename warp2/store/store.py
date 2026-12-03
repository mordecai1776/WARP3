# WARP3/warp2/store/store.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/store.py
#  Used by   : every piece that asks what WARP3 knows or tells it something.
#              The ONE door to the store.
#  Uses      : warp2/store/schema.py, warp2/store/small_kg/kg.py (the KG as the
#              record holds it small - every question is answered from it),
#              warp2/record/journal.py (the fact lane), warp2/tags/lane.py (the
#              same lane in tags), warp2/tags/grounding.py (every fact graded),
#              warp2/record/evidence.py
#              (payloads), warp2/record/bounds.py, warp2/util.py.
#  Description:
#    The door. A fact is asserted into an append-only lane; nothing is
#    overwritten. BUILD_LOG 1656c (Andrew, 2026-11-15 13:59: "The KG should be
#    the dehydrated tag one"): the questions are answered from the KG as the
#    record holds it small - the book and the corpus of entries, with the small
#    KG's pages beside them (warp2/store/small_kg/), every file kept by function
#    and unfolded only as a question needs it - and from the lane's open part as
#    it is written. There is no projected view any more: no copy of the KG is
#    kept in any other form.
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


# Intention (BUILD_LOG 1655c): how long a batch pauses between holds so a writer waiting in this process wakes and
# takes the lane - about the time an operating system takes to wake a waiting thread; measured 2026-11-15: with it the
# waiting writer got in every time (12 of 12), without it about half the time.
HAND_OVER = 0.001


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
            # Intention (BUILD_LOG 1655c): a writer waiting in this process is let in for real. A thread lock is not
            # fair: given back and taken again at once, the holder took it back before the waiting thread woke -
            # seen 2026-11-15 in test_a_batch_lets_the_lane_go_between_whole_writes, where the other writer waited
            # through ten whole writes about half the time once each write asked a few more questions. A pause as
            # long as a thread takes to wake hands the lane over.
            time.sleep(HAND_OVER)
            self.take()


class Store:
    """What WARP3 knows.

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
        # Intention (BUILD_LOG 1656c; Andrew 2026-11-15 13:19: "The warp should be running on the compressed KG,
        # the one we've already made"): the KG the store answers from is the record held small, read where it is.
        # `view_path` is no longer used (there is no view); it is still taken so old callers do not break.
        # Every Store on this folder in this process asks the same open KG (shared_kg), so opening one costs only
        # the first time.
        from warp2.store.small_kg.kg import shared_kg
        self.kg = shared_kg(self.state, self.lane, self.evidence)
        self._kg_held = True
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

    # Intention (BUILD_LOG 1656c): before a write, everything another process wrote to the lane is read, so the
    # rules (one standing fact per key, one status at a time) are kept against the whole record - as the shared
    # view kept them before. Only what was written since the last look is read.
    @_serialized
    def _match_view_to_lane(self) -> dict:
        """Intention: the KG's edge brought up to the lane's end; how many entries were read."""
        return {"caught_up": self.kg.catch_up()}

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
        # (BUILD_LOG 1656c: asked of the small KG by the key's first 64 bits, then the key itself.)
        if self.kg.has_key(key, live=True):
            # Intention (Andrew, 2026-10-29: "if there is repeated data, it should be the same tag over and over again
            # ... reduce that repeating down to just a knowledge of that it did repeat"; BUILD_LOG 908): the same tag
            # (the same key) — and the repeat kept as knowledge: counted in the view now, told to the lane as one
            # `repeated` tag per fact at the seal (flush_repeats), never as another copy of the fact.
            self.kg.edge.note_repeat(key, when)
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
        self.kg.edge.apply(entry)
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
        self.kg.edge.apply(entry)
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
        if self._kg_held:
            from warp2.store.small_kg.kg import let_go
            self._kg_held = False
            let_go(self.kg)

    @_serialized
    def flush_repeats(self) -> int:
        """Intention (BUILD_LOG 908): every repeat the lane has not been told, written as ONE `repeated` tag per fact
        (how many times, first and last) — the knowledge that it repeated, in the record, so a rebuilt view knows it
        too. The entry goes through the view like every other (BUILD_LOG 932: it was only subtracted from `unsealed`,
        never added to `count`, so the writer's own view forgot every repeat it sealed until a rebuild; and the view's
        checkpoint did not move, so the next open replayed the entry and counted it again). How many facts were told."""
        told = 0
        for key, count, first, last in self.kg.edge.unsealed():
            entry = self.lane.append({"fact": "repeated", "key": key, "count": int(count), "first": first, "last": last})
            self.kg.edge.apply(entry)
            told += 1
        return told

    def repeats_of(self, key: str) -> dict | None:
        """Intention: how often a fact was said again, and when — None when never (BUILD_LOG 908)."""
        return self.kg.repeats_of(key)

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
        # Intention: ONE STATUS AT A TIME, AT THE READ BOUNDARY TOO (measured 2026-09-04: 118 subject/attribute
        # pairs had more than one live row): an attribute question is answered with the LAST STATEMENT of it per
        # subject. A caller that wants the first thousand is handed only those (the bound is in the question).
        # BUILD_LOG 1656c: answered from the small KG (small_kg/kg.py current), the same rules as the old view's.
        return self.kg.current(subject=subject, relation=relation, obj=obj, attr=attr, limit=limit, value=value)

    def pairs(self, relation: str) -> list:
        """Every live (subject, object) of one relation, as plain tuples.

        Intention: THE NARROW DOOR, for the questions that are about a SHAPE
        rather than about facts. The tag network asks what derives what, a
        quarter of a million rows at a time, and every one of those rows was
        being built into a twelve-key dict on the way past. Measured on the
        live store 2026-09-11: the refinement asked this twice per pass and
        spent 1.4 s making dictionaries it threw away.
        """
        return self.kg.pairs(str(relation))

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
        return self.kg.degrees(kinds, str(prefix)) if kinds else {}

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
        return self.kg.attributed_like(str(prefix))

    def attributed(self, attr: str) -> list:
        """Every live (subject, value) carrying one attribute, as plain tuples.

        Intention: the same narrow door for the other big scan. "Which things
        carry a `kind`" is 45,000 rows on the live store and the answer needed
        is two columns of it.
        """
        return self.kg.attributed(str(attr))

    def said_now(self, attr: str) -> list:
        """Every thing's newest standing statement of one attribute, as (subject, value), in the order current(attr=)
        gives them (by the statement's own place in the record).

        Intention (2026-11-22, measured on the PC: current(attr="state") 29.6 s, attributed("state") 0.03 s warm and
        5.5 s cold, for the same 10,343 things): a caller that needs only who says what reads the attribute's own two
        columns (attributed) instead of every row whole. A thing with more than one standing statement keeps its
        newest, as current() does - attributed gives them oldest first, so the last one seen is the newest.
        """
        newest: dict = {}
        for at, (subject, value) in enumerate(self.attributed(str(attr))):
            newest[subject] = (at, value)
        return [(subject, value) for subject, (_at, value) in sorted(newest.items(), key=lambda kv: kv[1][0])]

    def as_of(self, when: str, subject: str | None = None) -> list:
        """What was true at a moment.

        Intention: the second time axis, and the reason this store is temporal
        at all. `valid_from <= when < valid_to` — the fact was believed then,
        whatever has happened since.
        """
        return self.kg.as_of(when, subject)

    def history(self, subject: str) -> list:
        """Intention: every fact ever held about one subject, ended ones too, in the order they were written.
        """
        return self.kg.history(subject)

    def ends(self, subject: str, relations: tuple = ()) -> list:
        """Intention (2026-11-22): the far ends of one subject's standing facts of these relations, names only
        (small_kg ends)."""
        return self.kg.ends(subject, relations)

    def related(self, subject: str, relations: tuple = (), depth: int = 1,
                backward: bool = False) -> list:
        """Walk the relations outward from one subject.

        Intention: the multi-hop question, which is where a graph beats a
        similarity search by around twenty points and where WARP's real
        questions live — what depends on this, what does this contain, what
        would break. Done as one recursive query so the cost is the database's
        problem and not a Python loop's.
        """
        return self.kg.related(subject, relations, depth, backward)

    def search(self, text: str, limit: int = 50) -> list:
        """Free-text search over the readable part of a fact.

        Intention: the third kind of question — neither an exact lookup nor a
        walk. It is here because FTS5 ships inside SQLite and costs nothing to
        have; embeddings are deliberately not here yet, because the questions
        WARP asks are structural and that is where a graph already wins.
        """
        return self.kg.search(text, limit)

    def facts(self, newest_first: bool = False, limit: int | None = None, **where) -> list:
        """Facts meeting plain conditions, as rows, oldest first (or newest first), at most `limit`.

        Intention (BUILD_LOG 1656c): the one way any part asks the KG a question of its own, now that there is no
        view to send SQL to. The conditions (warp2/store/small_kg/select.py): subject / relation / object / attr /
        value equal to a text; subjects / relations / attrs / objects one of several; subject_begins /
        object_begins / attr_begins / subject_or_object_begins beginning with a text (or one of several);
        subject_not_begins; value_most (a value no longer than so many characters); value_has_any (a value holding
        one of these words, any case); since (written at or after a
        time); after_id (made after a fact number); live (only standing facts - the default).
        """
        from warp2.store.small_kg.select import select
        with self.kg._lock:
            self.kg.catch_up()
            return select(self.kg, where, newest_first=newest_first, limit=limit)

    def count(self, **where) -> int:
        """Intention (BUILD_LOG 1656c): how many facts meet the conditions `facts` takes - counted on the KG's own
        numbers, nothing turned into text."""
        from warp2.store.small_kg.select import count
        with self.kg._lock:
            self.kg.catch_up()
            return count(self.kg, where)

    def things_in_order(self, begins: str = "", attr: str | None = None, value: str | None = None) -> dict:
        """Intention (BUILD_LOG 2030o): the things whose name begins so (every thing, for an empty beginning), or
        that say `attr` is `value` - {"numbers": their book numbers in the order of their names, "new": the names
        of those first stated after the fold}. No name is read to answer; `name_of` reads one when it is looked at."""
        from warp2.store.small_kg.in_order import things
        with self.kg._lock:
            self.kg.catch_up()
            return things(self.kg, begins, attr, value)

    def name_of(self, number: int) -> str:
        """Intention (BUILD_LOG 2030o): the name a book number stands for."""
        with self.kg._lock:
            return self.kg.names.text(int(number))

    def said_values(self, attr: str) -> dict:
        """Intention (BUILD_LOG 2030o): {value: how many standing facts say `attr` is it} - counted on codes."""
        from warp2.store.small_kg.in_order import said_values
        with self.kg._lock:
            self.kg.catch_up()
            return said_values(self.kg, attr)

    def subject_counts(self, prefixes, most: int) -> list:
        """Intention (BUILD_LOG 1656c): the things whose name begins with one of `prefixes`, with how many live facts
        each has, most first, at most `most` - counted on the KG's own numbers."""
        from warp2.store.small_kg.select import subject_counts
        with self.kg._lock:
            self.kg.catch_up()
            return subject_counts(self.kg, prefixes, int(most))

    def relation_counts(self) -> dict:
        """Intention (BUILD_LOG 1656c): {relation: live facts} - counted on the KG's own numbers."""
        from warp2.store.small_kg.select import relation_counts
        with self.kg._lock:
            self.kg.catch_up()
            return relation_counts(self.kg)

    def facts_held(self) -> int:
        """Intention (BUILD_LOG 1656c): how many facts the KG has ever held, ended ones too."""
        with self.kg._lock:
            self.kg.catch_up()
            return self.kg.folded_facts + len(self.kg.edge.rows)

    def has_key(self, key: str, live: bool = False) -> bool:
        """Intention (BUILD_LOG 1656c): whether a fact with this key is held - only a standing one, when asked."""
        return self.kg.has_key(key, live=live)

    def live_keys(self, keys) -> set:
        """Intention (BUILD_LOG 2227): which of these keys a standing fact has, asked of the KG at once."""
        return self.kg.live_keys(keys)

    def stood(self, key: str) -> dict | None:
        """Intention (BUILD_LOG 1656c): the newest fact with this key, ended or not, as a row; None when none."""
        return self.kg.stood(key)

    def payload(self, fact: dict) -> str | None:
        """Intention: a fact's full value from the evidence when it has one, else the value on the row."""
        # Intention: a fact's full value, fetched only when asked for. The row
        # carries a preview; the thing itself lives once, in the evidence lane.
        digest = (fact or {}).get("evidence")
        return self.evidence.text(digest) if digest else (fact or {}).get("value")

    # -- the recovery path ---------------------------------------------------

    @_serialized
    def rebuild(self) -> int:
        """The KG opened again from the record: the small KG's pages as built, the lane after them read anew.

        Intention: the store holds nothing the record does not; opening it again is the whole recovery. (BUILD_LOG
        1656c: the projected view this once threw away and rebuilt is gone - folding the record into the small KG
        again is warp2/store/small_kg/build.py.) How many facts it holds.
        """
        self.kg.reopen()
        return self.kg.weight()["facts"]

    def _facts(self):
        """Intention: THE LANE'S ENTRIES AS THE FACTS THEY SAY - the old lane's entries are facts already; the tag
        lane's are read back from their tags."""
        return self.lane.fact_entries() if hasattr(self.lane, "fact_entries") else self.lane.entries()

    def _facts_after(self, seq: int):
        """Intention: the lane's fact entries after a sequence number, from either kind of lane."""
        return (self.lane.fact_entries_after(seq) if hasattr(self.lane, "fact_entries_after")
                else self.lane.entries_after(seq))

    # Intention: the fact a key stands for, as it stood — so ending it can be
    # written as tags on that very fact, not only on its key.
    def _stood(self, key: str) -> dict | None:
        return self.kg.stood(key)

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
        weight = self.kg.weight()
        weight["lane_bytes"] = self.lane.weight()["bytes"]
        weight["evidence"] = self.evidence.weight()
        # Intention: the number the audit put a rule around. The view alone is a
        # flattering figure — it is rebuildable, so its bytes are not the cost of
        # keeping a fact. The lane plus the view is.
        facts = weight["facts"] or 1
        weight["bytes_per_fact_total"] = round(
            (weight["db_bytes"] + weight["lane_bytes"]) / facts, 1)
        return weight


def said_now_of(store, attr: str) -> list:
    """Intention (2026-11-22): every thing's newest statement of an attribute as {"subject", "value"}, in current()'s
    order - from the attribute's own two columns on a store that has them (Store.said_now), from current(attr=) on
    a stand-in that does not. For the many callers that read only who says what."""
    said = getattr(store, "said_now", None)
    if callable(said):
        return [{"subject": subject, "value": value} for subject, value in said(str(attr))]
    return [{"subject": f["subject"], "value": f.get("value")} for f in store.current(attr=str(attr))]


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
