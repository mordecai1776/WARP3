# WARP3/warp2/store/overgraph.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/overgraph.py
#  Used by   : warp2/store/store.py (covers a fact's text as it is asserted);
#              the loop and any model that searches or wants an overview.
#  Uses      : warp2/store/store.py (the one door — the overgraph is ordinary
#              facts; has_key asks whether an edge stands), warp2/store/schema.py
#              (fact_key), warp2/settings.py; stdlib re.
#  Description:
#    The semantic layer over the exact data. Distils each thing into short
#    phrases and single words, so the store can be searched by the words a
#    person would use and read as an overview without touching the facts
#    underneath. Terms are ordinary subjects, derived by one relation.
#  User intention (Andrew, 2026-08-27):
#    "A data overview that was tagged like all other parts, that acted like a
#    summary of the exact data in order to simplify the exact data to something
#    that could be made of parts that could be used with a pure logical
#    overview. It was also used for a search system for the KG where the terms
#    of the overgraph could be used to search for specific data."
#    And 2026-07-17, in WARP's own distiller: "distill the knowledge graph
#    itself with layers of simpler expression down to single points we can
#    search through."
#    Refinement: "done with the logical overview of the overgraph, and a soft
#    pass is derived from the tagging of the data by the models."
#    AND, 2026-08-27: "The overgraph SHOULD BE THE TAG NETWORK." So there is no
#    separate summary structure. Every tag — a distilled word, a repeated
#    phrase, a status, a kind, a project — is one shared address that the things
#    carrying it hang off, and the network those addresses form IS the
#    overview. A category tag and a distilled word are the same kind of thing
#    here, which is what lets one search and one overview read both.
#    THE MEASURED REASON FOR THE SHAPE: WARP's distiller worked — 78,878
#    `search` tags, nearly every node findable — and its two companions did not.
#    `layers` wrote 463 things and `commons` swept the whole graph to produce
#    377,115 identical links. So: distil on write, group on demand, and let
#    nothing be created by a pass over everything.
# ============================================================================
from __future__ import annotations

import re

from warp2.settings import number
from warp2.tags import worth

# How many phrases one thing may contribute. A bound, not a guess about
# language: a thing described in forty phrases is not being summarised.
MAX_PHRASES = number("WARP3_OVERGRAPH_MAX_PHRASES", 8, minimum=1)

# The longest a phrase may be, in words. Two and three words are what people
# repeat ("dashboard composer", "connection spanning selector"); longer strings
# are sentences, and sentences do not recur.
PHRASE_WORDS = number("WARP3_OVERGRAPH_PHRASE_WORDS", 3, minimum=2)

# How many edges one refinement may retire before it leaves the rest for the
# next pass. A bound on the WORK, not on the sweep: the scan always completes,
# so "is it finished" stays answerable, and only the writing is rationed. At
# the fact lane's measured 51 ms per append this is about 26 seconds, which
# sits inside the refinement's own measured budget instead of redefining it.
RETIRE_PER_PASS = number("WARP3_RETIRE_PER_PASS", 500, minimum=1)

# What any one refinement may WRITE in a single pass. The same bound and the
# same reason as RETIRE_PER_PASS: on this OneDrive tree an append to the fact
# lane costs 51 ms, so the number of writes IS the runtime, and a refinement
# that writes its whole backlog in one action runs past its own deadline and
# drags every later deadline up with it. Measured 2026-09-04 on the live
# record: the scans cost 0.05s and `things_of` 0.4ms each — the scan is cheap
# and stays unbounded, exactly as it does above. It is the writing that bites.
REFINE_PER_PASS = number("WARP3_REFINE_PER_PASS", 500, minimum=1)

# Levels of the layer, as the `kind` attribute a term carries.
POINT = "point"
PHRASE = "phrase"
# Intention (BUILD_LOG 2501): the carriers waiting on a candidate that does not yet use less data than writing
# its words out. One attribute fact on the candidate, named once here so a writer and a reader cannot spell it
# apart, and emptied when the term is declared.
WAITING = "waiting"
CATEGORY = "category"

# THE LEVELS, AS A SET, BECAUSE `kind` IS NOT THE LAYER'S PRIVATE WORD.
# Intention: found on the first real run of the loop. Refinement walked every
# subject carrying a `kind` attribute and retired the ones covering no tagged
# things — but `kind` is a plain attribute anything may have, so it invalidated
# a work item, and a tag network configuration, and would have gone on to
# anything else that borrowed the word. A refinement of the layer must only
# ever touch the layer.
TERM_KINDS = (POINT, PHRASE, CATEGORY)

# Intention: ONE SPELLING OF THE CANDIDATE PREFIX. A word a model proposed is
# written as `candidate:<word>` because an attribute holds one live value per
# subject, so the word has to be part of the NAME. That made the prefix data,
# and it was spelled out in three places — the writer, the cover filter that
# must refuse it, and the reader that promotes it. Three copies of a name are
# three chances for them to disagree about what a candidate is.
CANDIDATE = "candidate:"

# Intention: ONE tokenizer for distilling AND for querying, so a term always
# meets itself. camelCase, snake_case and path separators all fall apart the
# same way — `DashboardComposer`, `dashboard_composer` and `dashboard/composer`
# share their words, so a model or a person finds the thing with any spelling.
_WORD = re.compile(r"[A-Za-z0-9]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")

# Intention: a tiny, boring stop list. It exists to keep connective tissue out
# of the point layer, not to be a language model — rarity weighting at search
# time is what actually discriminates, so this list stays short on purpose.
_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "into", "not", "but",
    "are", "was", "were", "has", "have", "had", "its", "it", "of", "to", "in",
    "on", "at", "by", "as", "is", "be", "or", "an", "a", "so", "if", "then",
    "when", "what", "which", "who", "how", "why", "all", "any", "one", "two",
}


# Intention: A BARE NUMBER IS NOT A CONCEPT. `qwen2`, `7b` and `3b` are how a
# person looks for a model and they survive, because they carry a letter; `08`,
# `2026` and `794915` carry nothing and two things sharing one share only a
# coincidence of digits. Measured on the live store 2026-08-31: 47% of every
# phrase term in the network was a fragment of a timestamp, and a real context
# slice was filled with facts whose stated reason for being there was
# "shares 02-874231" — the microsecond the project happened to be opened.
def _is_a_word(token: str) -> bool:
    return not token.isdigit()


# When a stamp, a date or a digest is not worth a word in the tag network.
# Intention: exact shapes, not a guess at "looks technical" — a model name like
# `qwen3:4b` must still be findable, because the tokenizer's own note says that
# is how a person looks for one.
_A_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}([T ][\d:.]+([+-][\d:]+|Z)?)?$")
_A_DIGEST = re.compile(r"^[0-9a-f]{16,}$", re.I)


def _is_machine_text(value: str) -> bool:
    """A timestamp or a digest — something a clock or a hash wrote, not a person."""
    return bool(_A_TIME.match(value) or _A_DIGEST.match(value))


def tokenize(text: object) -> list[str]:
    """Break any text — prose, ids, paths — into lowercase words.

    Intention: single letters carry nothing, so they are dropped; a token of
    pure digits carries nothing either, for the reason stated above. Numbers
    attached to letters survive, because `qwen2` and `7b` are how a person
    actually looks for a model.
    """
    if not text:
        return []
    words: list[str] = []
    for whole in _WORD.findall(str(text)):
        parts = [p.lower() for p in _WORD.findall(_CAMEL.sub(" ", whole))
                 if len(p) > 1 and _is_a_word(p)]
        # Intention: KEEP THE WHOLE WORD AS WELL AS ITS CAMEL PARTS. Splitting
        # on lowercase-to-uppercase is right for `dashboardComposer` and wrong
        # for an acronym written the way people write it: measured on the real
        # headers, "LoRA" became "lo" and "ra", and a search for "lora adapter"
        # returned nothing at all while the file about it sat right there.
        # Indexing both forms costs one extra token and makes either spelling
        # find the thing.
        low = whole.lower()
        if len(low) > 1 and low not in parts and _is_a_word(low):
            words.append(low)
        words.extend(parts)
    return words


# Intention: one address per word in the whole store, so every use of a word
# lands on the same term and the layer stays small. The prefix is what tells a
# term from a thing at a glance, in a query, and in a person's eye.
def point_id(word: str) -> str:
    return f"point:{word.lower()}"


def phrase_id(words) -> str:
    """Intention: the one id of a phrase term, built from its words in lower case, so every writer agrees on it.
    """
    return "phrase:" + "-".join(w.lower() for w in words)


# Intention: the third kind of tag address — a named value carried by many
# things (`status=BUILT`, `kind=point`, `project=apex`). It is not distilled,
# because a category is already the simplest expression of itself; it joins the
# same network so that "everything BUILT" and "everything about shrink guards"
# are the same question asked of the same structure.
def tag_id(attr: str, value: object) -> str:
    return f"tag:{str(attr).strip().lower()}={str(value).strip().lower()}"


def is_term(subject: str) -> bool:
    """Whether an address belongs to the tag network rather than to the data.

    Intention: one test, used everywhere, so a tag can never be mistaken for a
    thing and distilled into more tags.
    """
    return str(subject).startswith(("point:", "phrase:", "tag:"))


# Intention: a value that is already its own simplest expression — a status, a
# kind, a short name — becomes ONE shared address. Prose becomes words and
# phrases instead. The line between them is length and shape, not a list of
# field names, so a new kind of value needs no code to be handled.
def is_category(value: object) -> bool:
    text = str(value).strip()
    if not text or len(text) > 40:
        return False
    if any(mark in text for mark in ".!?;:\n"):
        return False
    return len(text.split()) <= 4


def phrases_of(text: object) -> list[tuple]:
    """Short repeatable descriptions taken from a thing's own words.

    Intention: sliding windows of two and three words, in order, minus the
    connective tissue. A phrase is worth having only if it could be said again
    about something else — that is what makes it a shared address rather than a
    label. Bounded so one long paragraph cannot flood the layer.
    """
    words = [w for w in tokenize(text) if w not in _STOP]
    windows: list[tuple] = []
    seen = set()
    for size in range(2, PHRASE_WORDS + 1):
        for start in range(0, max(0, len(words) - size + 1)):
            window = tuple(words[start:start + size])
            if window in seen:
                continue
            seen.add(window)
            windows.append(window)
    if not windows and words:
        # A thing described in one word still deserves an address.
        return [(words[0],)]
    if len(windows) <= MAX_PHRASES:
        return windows
    # Intention: WHEN THERE ARE MORE WINDOWS THAN THE BOUND, TAKE THEM SPREAD
    # ACROSS THE TEXT, NOT THE FIRST FEW. Measured on the real headers: taking
    # the head meant a long intention contributed only its opening clause, and
    # a search for "lora adapter" — words that appear late in the sentence that
    # is about them — returned nothing at all. Even stride, so the beginning,
    # middle and end of a description all reach the layer, and deterministic,
    # so the same text always distils to the same terms.
    stride = len(windows) / float(MAX_PHRASES)
    return [windows[int(i * stride)] for i in range(MAX_PHRASES)]


# Intention: the knob defaults live here as plain data so a search can run
# without the configuration machinery being present at all — the tag network
# must work before anything is learned about how best to read it.
_DEFAULT_KNOBS = {"kinds": ("point",), "rarity": 1.0, "depth": 2, "expand": 0, "min_points": 1}


class Overgraph:
    """The layer of terms over the exact facts.

    Intention: it owns no storage of its own. Every term and every derivation
    is an ordinary fact through the store's door, which is what makes the
    overview subject to the same validity, provenance and weight as the data it
    summarises — Andrew's "tagged like all other parts".
    """

    def __init__(self, store) -> None:
        """Intention: keep the store, and remember which terms and edges were already written so none is written
        twice.
        """
        self.store = store
        # Intention: a term's `kind` and `text` are said once, ever. Without
        # this the projection deduplicates them but the LANE does not — every
        # repetition of a common word would append entries forever, which is
        # the per-fact cost rule broken by the very layer meant to make things
        # cheaper to find.
        self._declared: set = set()
        # Intention (BUILD_LOG 2501): the candidates not yet worth an address, and their waiting carriers, kept
        # here so the hot write path asks the store once per candidate and not once per sighting.
        self._waiting: dict = {}
        # Intention: how many terms there are, counted from the store and kept; `_how_many_tags` says when it is
        # counted again, and it is self-scaling rather than on a number anyone chose.
        self._tags_at = None
        self._tags_since = 0
        # Intention: THE SAME GUARD, FOR THE EDGES, AND IT WAS MISSING. A
        # term's `kind` and `text` were said once and its DERIVATIONS were said
        # every single time — and `derives` is a relation, not an attribute, so
        # nothing supersedes it and every restatement appends for ever.
        # MEASURED on the live run of 2026-09-07: 64,693 `derives` entries in
        # one hour, 33,543 of them distinct, one pair written 200 times, 29 MB
        # of a 50 MB lane segment. This file's own docstring says on-write
        # derivation exists so there is no sweep, "a pass over everything is
        # what produced WARP's 377,115 identical links" — and it was producing
        # identical links anyway, by a different road.
        #
        # It is not only bytes. `things_of` walks `derives`, so a duplicated
        # edge returns the same thing twice and the tag network's own weights
        # are counted off the repeats.
        self._edges: set = set()

    # Intention: an edge is stated once. Checked in memory first, then against
    # the record the first time this run has seen it, which is the same two-step
    # `_declare` uses — one read per new pair, none per repeat.
    def _edge(self, subject: str, obj: str, confidence: int | None = None) -> bool:
        seen = (subject, obj)
        if seen in self._edges:
            return False
        self._edges.add(seen)
        # Intention (2026-11-22, measured: assemble_webs' catch_up took 3,233 s for 8,511 things): asking
        # current(subject=tag, ...) read every fact the tag stands under - a web's tag has one for every member - for
        # each pair. The edge is a fact with no attribute, so its identity key says whether it stands, and the KG
        # finds a key at once (store.has_key, the check assert_fact makes itself).
        from warp2.store.schema import fact_key
        if self.store.has_key(fact_key(subject, "derives", obj, None, None), live=True):
            return False
        self.store.assert_fact(subject, "derives", obj, confidence=confidence)
        return True

    # Intention: the rule for what gets distilled, kept here because the layer
    # owns its own vocabulary. The store asks; it does not decide. Skipped: the
    # layer's own bookkeeping, and the candidates a model proposed — promoting
    # those before the hard track confirms them would put the model in the
    # deciding seat.
    def should_cover(self, attr: object, value: object) -> bool:
        name = str(attr or "")
        if not name or name in ("kind", "text", "content_digest", "carried_from"):
            return False
        if name.startswith(CANDIDATE):
            return False
        # Intention: the helped record is a number about a tag, not words to
        # index — indexing it would make tags out of the tag's own scores.
        # And a logic tag's value is its own structured record (store/logic.py).
        if name.startswith(("helped:", "helped_uses:", "logic:")):
            return False
        if not isinstance(value, str) or len(value.strip()) <= 2:
            return False
        # Intention: A CLOCK IS NOT A WORD AND NEITHER IS A HASH. Measured on a
        # real run: a project's `opened` time, "2026-09-06T12:03:00+00:00",
        # became the searchable term `phrase:06t12-t12`, and a model was then
        # SCORED on how well it did at that term. Every run snapshot digest
        # would do the same. The old guard was a list of attribute NAMES, which
        # cannot keep up — `made_digest` and `snapshot` are both new this week
        # and neither was on it. Judging the VALUE's shape needs no list and
        # covers the ones nobody has written yet.
        return not _is_machine_text(value.strip())

    # Intention: the door the store calls on write. It never raises — a
    # distiller that can break a write is a distiller that will one day lose a
    # fact, and the fact matters more than its index.
    def cover_fact(self, subject: str, attr: object, value: object) -> dict:
        try:
            if not self.should_cover(attr, value):
                return {"phrases": 0, "points": 0, "tags": 0}
            if is_category(value):
                return self.carry(subject, str(attr), value)
            return self.cover(subject, value)
        except Exception:
            return {"phrases": 0, "points": 0, "tags": 0, "error": True}

    # Intention: hang a thing off a named-value address. This is what makes the
    # overgraph the tag network rather than a word index: "everything BUILT"
    # and "everything about shrink guards" become the same walk over the same
    # relation, and a category tag can be a neighbour of a distilled word.
    def carry(self, subject: str, attr: str, value: object) -> dict:
        if is_term(subject):
            return {"phrases": 0, "points": 0, "tags": 0}
        tag = tag_id(attr, value)
        self._edge(tag, subject)
        self._declare(tag, CATEGORY, f"{attr}={value}")
        # The words of a category are points too, so a person searching
        # "built" finds it without knowing the field it lives in.
        for word in tokenize(f"{attr} {value}"):
            if word in _STOP:
                continue
            point = point_id(word)
            self._edge(point, tag)
            self._declare(point, POINT, word)
        return {"phrases": 0, "points": 0, "tags": 1}

    def _carry_edges(self, subject: str, attr: str, value: object) -> list:
        """Intention (BUILD_LOG 2227): the (from, to) edges carry() states for one tag, in carry's own order."""
        if is_term(subject):
            return []
        tag = tag_id(attr, value)
        edges = [(tag, subject)]
        for word in tokenize(f"{attr} {value}"):
            if word not in _STOP:
                edges.append((point_id(word), tag))
        return edges

    def ahead(self, carries) -> int:
        """Intention (BUILD_LOG 2227, measured: 6,423 carries took 2,238 s of a 3,972 s assemble_webs, each edge
        asking the KG alone whether it stands): before a batch of carries (subject, attr, value), ask the KG once
        which of their edges already stand, and remember those as stated - exactly what _edge would learn one
        has_key at a time. Nothing is written here; an edge not standing is still checked and stated by carry.
        A store without the batched question is left to carry's one-at-a-time check. Returns edges learned."""
        live_keys = getattr(self.store, "live_keys", None)
        if not callable(live_keys):
            return 0
        from warp2.store.schema import fact_key
        wanted = {}
        for subject, attr, value in carries:
            for edge in self._carry_edges(subject, attr, value):
                if edge not in self._edges:
                    wanted[fact_key(edge[0], "derives", edge[1], None, None)] = edge
        # Intention (BUILD_LOG 2229, Codex 591): how many edges this batch asked about, kept for the catch-up's
        # receipt, so "standing" is read against it (asked - standing = edges the carries go on to state).
        self.asked_last = len(wanted)
        if not wanted:
            return 0
        standing = live_keys(set(wanted))
        for key in standing:
            if key in wanted:
                self._edges.add(wanted[key])
        return len(standing)

    def _declare(self, term: str, kind: str, text: str) -> None:
        """Intention: write a term's kind and text once ever, skipping it if this run or the store already has
        it.
        """
        if term in self._declared:
            return
        if not self.store.current(subject=term, attr="kind"):
            self.store.assert_fact(term, "has", attr="kind", value=kind)
            self.store.assert_fact(term, "has", attr="text", value=text)
        self._declared.add(term)
        self._tags_since += 1

    # -- deriving ------------------------------------------------------------

    def cover(self, subject: str, text: object, confidence: int | None = None) -> dict:
        """Distil one thing into phrases and points, as it arrives.

        Intention: on write, never as a sweep. The cost is microseconds per
        fact, and it is why there is no backlog pass to run — a pass over
        everything is what produced WARP's 377,115 identical links.

        The derivation reads in one direction: a point was produced from a
        phrase, a phrase was produced from the thing. Membership needs no
        second edge — what a term covers is what you reach by walking
        `derives` from it.
        """
        report = {"phrases": 0, "points": 0, "waiting": 0}
        if is_term(subject):
            # A term is not distilled into more terms; that is how a layer
            # eats itself.
            return report
        for words in phrases_of(text):
            phrase = phrase_id(words)
            name = " ".join(words)
            # Intention (Andrew, 2026-12-01: "lets have the min repeat on tags be where it starts to use less
            # data"; BUILD_LOG 2501): A TERM IS NOT MADE ON ITS FIRST SIGHTING ANY MORE. Until it has as many
            # carriers as warp2/tags/worth.py says it needs to use less data than writing the words out, it is a
            # CANDIDATE: one small fact holding who is waiting for it, instead of an edge, a text and a point
            # for every word. When it reaches the number, it is declared and EVERY carrier that waited gets its
            # edge then, so nothing that mentioned it early is lost.
            held = self._waiting_for(phrase, subject)
            if held is not None and not worth.pays(name, len(held), self._how_many_tags()):
                # Intention: THE WORDS STILL FIND THE THING. A phrase that does not yet pay is held as a
                # candidate, but its WORDS are declared and edged straight to the thing - a point is a single
                # word, so it pays at its second carrier almost always and words recur constantly. So the saving
                # is the expensive half (99,613 phrase subjects on the live store, most of them said once) and
                # the reach is kept: a thing mentioned once is still found by any word of it, one hop instead of
                # two, and `things_of` walks two hops by default either way.
                report["waiting"] += 1
                for word in words:
                    point = point_id(word)
                    if worth.pays(word, 2, self._how_many_tags()):
                        self._edge(point, subject)
                        self._declare(point, POINT, word)
                        report["points"] += 1
                continue
            for carrier in (held or ()):
                self._edge(phrase, carrier, confidence=confidence)
            self._edge(phrase, subject, confidence=confidence)
            self._declare(phrase, PHRASE, name)
            if held is not None:
                self._done_waiting(phrase)
            report["phrases"] += 1
            for word in words:
                point = point_id(word)
                self._edge(point, phrase)
                self._declare(point, POINT, word)
                report["points"] += 1
        return report

    # Intention: the candidate's whole bookkeeping, kept together so the hot write path above reads as one
    # sentence and the rule can be changed in one place.

    def _waiting_for(self, phrase: str, subject: str):
        """Intention: the carriers waiting on this candidate, with this one added - or NOTHING when the term is
        already declared, which is the ordinary case and the one that must cost nothing to answer.

        The waiting list is kept as one attribute fact on the candidate itself, so it survives a restart and so
        a candidate that never pays leaves one small fact behind instead of a term nobody searches for.
        """
        if phrase in self._declared:
            return None
        held = self._waiting.get(phrase)
        if held is None:
            held = []
            for row in self.store.current(subject=phrase, attr=WAITING):
                held = [one for one in str(row.get("value") or "").split("\n") if one]
            if not held and self.store.current(subject=phrase, attr="kind"):
                self._declared.add(phrase)
                return None
        if subject not in held:
            held.append(subject)
        self._waiting[phrase] = held
        self.store.assert_fact(phrase, "has", attr=WAITING, value="\n".join(held))
        return held

    def _done_waiting(self, phrase: str) -> None:
        """Intention: the candidate's waiting list ended once the term is real - the fact is replaced by an empty
        one rather than removed, because a thing that was waiting and then arrived is history worth keeping."""
        self._waiting.pop(phrase, None)
        self.store.assert_fact(phrase, "has", attr=WAITING, value="")

    def _how_many_tags(self) -> int:
        """Intention: how many terms there are - what naming one of them costs, and so part of what a candidate
        must repeat to be worth an address.

        It is counted from the store and then kept, and counted again only once as many terms have been declared
        since as there were then. That is self-scaling and needs no number: the count only matters through its
        logarithm, so a cache that is never more than twice stale moves the answer by at most one bit.
        """
        if self._tags_at is None or self._tags_since >= max(1, self._tags_at):
            # Intention: counted through `said_values`, which answers {value: how many standing facts say the
            # kind is it} on the KG's own numbers. `count(attr=..., value=...)` was tried first and answered
            # ZERO on a store holding 42,263 points and 284,786 phrases - measured 2026-12-01 - which priced
            # naming a tag at one bit and would have let a two-letter name buy an address it can never repay.
            held = self.store.said_values("kind")
            self._tags_at = sum(int(held.get(kind) or 0) for kind in (POINT, PHRASE))
            self._tags_since = 0
        return int(self._tags_at)

    # -- reading -------------------------------------------------------------

    def things_of(self, term: str, depth: int = 2, most: int | None = None) -> list:
        """Everything a term covers, by walking the derivation down.

        Intention: two hops by default — point to phrase to thing — so the
        answer is one query and the layer cannot become a maze. The depth is a
        knob because it is one of the things a configuration is allowed to
        differ on, and which value is right is a question for use, not for
        whoever wrote this line.

        Intention (2026-11-22, measured on the PC: the slice's terms part took 254-480 s of a build_context, which
        read every thing a common word covers as whole rows, only to drop the word for covering too much): with
        `most`, the walk reads names only and stops once more than `most` things are reached - a caller that drops a
        term covering more than that gets more than `most` back and drops it, the same; under it, the same list.
        """
        ends = getattr(self.store, "ends", None)
        if most is None or not callable(ends):
            reached = self.store.related(term, ("derives",), depth=max(1, int(depth)))
            return sorted({f["object"] for f in reached if not is_term(f["object"])})
        things, seen, ring = set(), {term}, [term]
        for _step in range(max(1, int(depth))):
            following = []
            for node in ring:
                for other in ends(node, ("derives",)):
                    if not is_term(other):
                        things.add(other)
                        if len(things) > int(most):
                            return sorted(things)
                    if other not in seen:
                        seen.add(other)
                        following.append(other)
            ring = following
            if not ring:
                break
        return sorted(things)

    def terms_of(self, subject: str) -> list:
        """What this thing is described by — every tag that reaches it.

        Intention: the same edges read backwards, never a second index. It
        walks two hops because a word reaches a thing THROUGH the phrase or the
        category tag it belongs to, and "which words describe this" must
        answer with the words, not only with the address in between.
        """
        seen: set = set()
        frontier = [subject]
        for _ in range(2):
            nxt = []
            for node in frontier:
                for fact in self.store.current(relation="derives", obj=node):
                    candidate = fact["subject"]
                    # Intention: ONLY TERMS DESCRIBE A THING. Work tickets also
                    # `derive` from their targets so context can reach them; the
                    # old walk counted that bookkeeping edge as a tag. Merely
                    # offering `describe:x` therefore made x look described and
                    # let reconciliation close the item before the hand added a
                    # single word. The declared term prefix is the boundary.
                    if is_term(candidate) and candidate not in seen:
                        seen.add(candidate)
                        nxt.append(candidate)
            frontier = nxt
        return sorted(seen)

    def search(self, query: str, limit: int = 20, config=None) -> list:
        """Find things by the words a person would use, under one configuration.

        Intention: rarity is the ranking — a word carried by four things
        discriminates, a word carried by four thousand does not, and counting
        matches without weighting them is how a search returns the biggest node
        every time. But HOW HARD to discount, how far to walk, whether to widen
        the query through the network, and how many of the query's words a
        thing must carry are not settled by argument. They are knobs, each
        configuration sets them differently, and use decides which reading
        wins. With no configuration given the defaults apply, so the plain call
        still means exactly what it did.
        """
        knobs = dict(_DEFAULT_KNOBS)
        if config is not None:
            knobs.update(getattr(config, "knobs", config))
        seeds = self._seeds(query, knobs)
        hits: dict[str, float] = {}
        matched: dict[str, int] = {}
        for term, seed_weight in seeds.items():
            phrases = self.store.current(subject=term, relation="derives")
            if not phrases:
                continue
            # Intention: the rarity exponent. At 0 a common word counts as much
            # as a rare one; at 1 it is discounted by how much it covers; above
            # 1 the rare word dominates outright.
            rarity = (1.0 / float(len(phrases))) ** float(knobs["rarity"])
            for subject in self.things_of(term, depth=knobs["depth"]):
                hits[subject] = hits.get(subject, 0.0) + rarity * seed_weight
                matched[subject] = matched.get(subject, 0) + 1
        floor = max(1, int(knobs["min_points"]))
        ranked = sorted(
            ((s, v) for s, v in hits.items() if matched[s] >= floor or floor <= 1),
            key=lambda kv: (-kv[1], kv[0]),
        )
        return [{"subject": s, "score": round(score, 4), "points": matched[s]}
                for s, score in ranked[:limit]]

    # Intention: the addresses a query starts from, and what each is worth.
    # The query's own words come first at full weight; a configuration may then
    # widen the search through the network's neighbours at a discount, which is
    # how a search for one wording reaches a thing described in another.
    def _seeds(self, query: str, knobs: dict) -> dict:
        seeds: dict[str, float] = {}
        words = [w for w in tokenize(query) if w not in _STOP] or tokenize(query)
        for word in words:
            seeds[point_id(word)] = 1.0
        kinds = tuple(knobs.get("kinds") or ("point",))
        if PHRASE in kinds and len(words) > 1:
            for size in (3, 2):
                for start in range(0, max(0, len(words) - size + 1)):
                    seeds.setdefault(phrase_id(tuple(words[start:start + size])), 1.0)
        expand = int(knobs.get("expand") or 0)
        if expand:
            for term in list(seeds):
                for near in self.neighbours(term, limit=expand):
                    # A neighbour is evidence at the strength of its overlap,
                    # never at the strength of the word the person actually
                    # typed.
                    seeds.setdefault(near["term"], 0.0)
                    seeds[near["term"]] = max(seeds[near["term"]], float(near["overlap"]) * 0.5)
        return seeds

    def overview(self, limit: int = 25, max_share: float = 0.2,
                 extents: dict | None = None, kinds: list | None = None) -> list:
        """The point layer read as a picture: the widest terms that still discriminate.

        Intention: discrete, named, countable parts, each reachable by exact
        query. HONEST LIMIT, MEASURED: at the point level, frequency alone
        cannot tell "models" from "should" — both describe about a tenth of the
        store. The share ceiling removes the worst of it, but the overview
        Andrew asked for — parts a pure logical reading can work with — is the
        GROUP level, which is formed on demand and is not built yet. This is
        the picture available until then, and it says so rather than pretending.
        """
        # Intention: ONE PASS OVER THE DERIVATIONS, like its neighbours. This
        # ran the recursive `things_of` once per point term — the exact cost
        # that made `refine_terms` 53% of the 2026-09-10 run, left behind in
        # the one function the cockpit calls. `extents()` answers it for every
        # term at once and gives the same set, term by term.
        covered = self.extents() if extents is None else extents
        terms = []
        seen_things: set = set()
        for subject, kind in (self.store.attributed("kind") if kinds is None else kinds):
            if kind != POINT:
                continue
            things = covered.get(str(subject))
            if things:
                seen_things.update(things)
                terms.append({"term": str(subject), "covers": len(things)})
        total = len(seen_things) or 1
        # Intention: A TERM THAT DESCRIBES A THIRD OF EVERYTHING DESCRIBES
        # NOTHING. Ranking the overview by raw coverage put "should", "every"
        # and "there" at the top of the first real run — true, useless, and
        # exactly the noise a summary exists to remove. The ceiling is a share
        # of the whole, so it adapts as the store grows instead of being a
        # count somebody picked.
        useful = [t for t in terms if t["covers"] / total <= max_share]
        useful.sort(key=lambda t: (-t["covers"], t["term"]))
        for term in useful:
            term["share"] = round(term["covers"] / total, 4)
        return useful[:limit]

    def coverage(self, subjects) -> dict:
        """How much of the exact data the layer actually describes.

        Intention: the number that says whether the overgraph is doing its job.
        A layer covering a third of the store is a layer that will fail two
        searches in three, and nobody will be able to say why.
        """
        subjects = [s for s in subjects if not is_term(s)]
        described = [s for s in subjects if self.terms_of(s)]
        total = len(subjects) or 1
        return {"things": len(subjects), "described": len(described),
                "share": round(len(described) / total, 4),
                "gaps": sorted(set(subjects) - set(described))}

    def neighbours(self, term: str, limit: int = 12) -> list:
        """The tags that share things with this one — the network, read.

        Intention: this is what makes it a NETWORK and not a list, and it is
        derived rather than stored. Materialising tag-to-tag edges is what WARP
        did: 377,115 of them, all the same relation, and no question anyone
        asked was easier for it. Overlap is counted at the moment somebody
        wants it, over an extent that is already one query.
        """
        mine = set(self.things_of(term))
        if not mine:
            return []
        shared: dict[str, int] = {}
        for thing in mine:
            for other in self.terms_of(thing):
                if other != term:
                    shared[other] = shared.get(other, 0) + 1
        out = [{"term": other, "shared": n, "of": len(mine),
                "overlap": round(n / len(mine), 3)}
               for other, n in shared.items()]
        out.sort(key=lambda t: (-t["shared"], t["term"]))
        return out[:limit]

    # -- the hard track: pure logic over the layer's own structure -----------

    def extents(self) -> dict:
        """What every term covers, worked out in ONE pass over the derivations.

        Intention: THE SCAN WAS CHEAP UNTIL IT WAS ASKED ONE TERM AT A TIME.
        `things_of` is a recursive query, and this file's own note measured it
        at 0.4 ms — which is nothing, until `retire_empty` and `merge_identical`
        each run it once per term in the network. MEASURED ON THE LIVE RUN,
        2026-09-10: `refine_terms` took 26 SECONDS PER PASS and 53% of the
        whole run's time, and it cost the same 26 seconds whether it merged 500
        things or 2 — because the reading was never bounded, only the writing.

        The derivations are one table. Reading them once and walking two hops in
        memory answers the same question for every term at once. Same answer as
        `things_of` gives for each — the two hops, and terms are not things —
        and `things_of` stays exactly as it was for anyone asking about one.
        """
        onward: dict = {}
        for subject, obj in self.store.pairs("derives"):
            onward.setdefault(str(subject), []).append(str(obj))
        covered: dict = {}
        for term in onward:
            if not is_term(term):
                continue
            reached: set = set()
            for first in onward.get(term, ()):
                if not is_term(first):
                    reached.add(first)
                # Intention: THE SECOND HOP GOES THROUGH ANYTHING, term or not,
                # exactly as the recursive walk does — a work ticket derives its
                # target, and a point reaches a thing through the phrase that
                # carries it. Changing that here would make one term's extent
                # depend on which function asked.
                for second in onward.get(first, ()):
                    if not is_term(second):
                        reached.add(second)
            covered[term] = frozenset(reached)
        return covered

    def covered_things(self) -> set:
        """Everything the tag network can reach — the whole of what is findable.

        Intention: "can this be searched for" asked of a thousand subjects was
        a thousand two-hop walks. It is one question about the network, so it
        is asked of the network once. Measured on the live store 2026-09-11:
        `undescribed_things` spent 2.4 s per derivation asking it the other way.
        """
        found: set = set()
        for reached in self.extents().values():
            found |= reached
        return found

    def retire_empty(self, limit: int = 0, extents: dict | None = None,
                     kinds: list | None = None) -> int:
        """A term that covers nothing is not a term.

        Intention: the first refinement, and the cheapest. It fires after
        anything is invalidated, because that is the only way a term becomes
        empty — and it is written as an invalidation with a reason, so the term
        remains readable and can come back if the data does.
        """
        allowed = int(limit or REFINE_PER_PASS)
        retired = 0
        # Intention: the caller may already have the map — one refinement asks
        # the same question twice, and the answer only changes if something in
        # between invalidated an edge.
        covered = self.extents() if extents is None else extents
        for term, kind in (self.store.attributed("kind") if kinds is None else kinds):
            if retired >= allowed:
                break
            if kind not in TERM_KINDS:
                continue
            if covered.get(term):
                continue
            # Intention (BUILD_LOG 2509): the retiring gate answers first, here as everywhere. A term's kind is
            # never a user intention's or a finding's today, so this refuses nothing now - it is asked so that a
            # kind added later cannot open a hole in the one rule that must not have one.
            from warp2.store.retiring import may_go
            if not may_go(self.store, term):
                continue
            for edge in self.store.current(subject=term):
                self.store.invalidate(edge["key"], reason="term covers nothing")
                retired += 1
        return retired

    def retire_unspeakable(self, limit: int = 0, kinds: list | None = None) -> int:
        """A term the tokenizer would not make today is not a term.

        Intention: THE REFINEMENT IS HOW A CHANGED RULE REACHES WHAT THE OLD
        RULE ALREADY WROTE, and without this a fix to the tokenizer only stops
        the bleeding. `retire_empty` cannot reach these: a timestamp fragment
        covers plenty of things, which is exactly the problem — it is a real
        address to a coincidence. Asked by re-tokenizing the term's own words,
        so this needs no list of what is wrong and no second copy of the rule:
        it retires whatever the current tokenizer disowns, now and next time.

        TAKEN IN BITES, and the arithmetic is why. Measured from the live
        record on 2026-08-31: one append to the fact lane on that OneDrive tree
        costs 51 ms, and the first run of this has 12,191 edges to retire —
        10.4 minutes inside a single action whose measured budget is 201 s. It
        would not have been cancelled (nothing on that machine isolates) but it
        would have run four times past its own deadline, filed a late notice
        with a stack, and dragged the moving average for the whole refinement
        up with it, so every later deadline would be derived from one clean-up
        that happens once. The same reason the indexer takes a limit: a first
        pass over a large backlog belongs in bites, not in one action that will
        be reported as a stall. The scan is NOT bounded — it is cheap, it runs
        against the view, and stopping it early would mean never being sure the
        sweep was complete.
        """
        allowed = int(limit or RETIRE_PER_PASS)
        retired = 0
        for term, kind in (self.store.attributed("kind") if kinds is None else kinds):
            if retired >= allowed:
                break
            if kind not in (POINT, PHRASE):
                continue
            term = str(term)
            words = term.split(":", 1)[1].split("-") if ":" in term else []
            if words and all(tokenize(word) for word in words):
                continue
            # Intention (BUILD_LOG 2509): and here. The tokenizer disowning a term's words says nothing about
            # whether the thing is a person's intention or the only place something is written down.
            from warp2.store.retiring import may_go
            if not may_go(self.store, term):
                continue
            # Intention: a term can stand on both ends of its own edge, and
            # invalidating one fact twice would write a second retirement for
            # something already retired. Keyed, so each edge is spoken about
            # exactly once however many ways it was reached.
            edges = {edge["key"]: edge for edge
                     in self.store.current(subject=term) + self.store.current(obj=term)}
            for key in edges:
                self.store.invalidate(key, reason="term is not made of words")
                retired += 1
        return retired

    # Intention: WHAT IS ALREADY SAID IS NOT SAID AGAIN. Read once per pass
    # rather than per pair, because the whole point is to avoid touching the
    # lane and a per-pair query would trade writes for reads.
    def _already_folded(self) -> set:
        # Intention: the same rows `extents` reads, asked for the same way —
        # two columns, no dict per row. This was the second full pass over a
        # quarter of a million derivations in one refinement.
        return {(str(subject), str(obj)) for subject, obj in self.store.pairs("derives")}

    def merge_identical(self, limit: int = 0, extents: dict | None = None,
                        kinds: list | None = None) -> list:
        """Two terms that cover exactly the same things are one term.

        Intention: the layer's own logic, with no model and no opinion. The
        survivor is the shorter address — a single word beats the phrase that
        contains it — and the other is not deleted but pointed AT it, so a
        search for the merged wording still arrives.

        RE-STATING A FOLD THAT IS ALREADY RECORDED IS THE DEFECT THIS FIXES,
        and it was measured on the live record on 2026-09-04, four hours into
        a run: 138,389 `derives` rows written for 20,172 distinct pairs, one
        pair written 950 times, and 58,265 of those rows written in the two
        hours before it was found. It cost 60% of the machine's whole
        wall-clock and grew the fact lane from 3.8 MB to 25 MB — toward the
        50 MB rotation that ended the previous run with a PermissionError. The
        merge itself was right every time; saying it again was the waste.
        """
        allowed = int(limit or REFINE_PER_PASS)
        covered = self.extents() if extents is None else extents
        by_extent: dict[tuple, list] = {}
        for term, kind in (self.store.attributed("kind") if kinds is None else kinds):
            if kind not in TERM_KINDS:
                continue
            extent = tuple(sorted(covered.get(term, ())))
            if len(extent) < 1:
                continue
            by_extent.setdefault(extent, []).append(term)
        # Intention: ASKED FOR ONLY WHEN THERE IS SOMETHING TO ASK ABOUT. The
        # set of folds already recorded is a full pass over the derivations,
        # and in the steady state — the state a refinement is in on almost
        # every closed unit — there is no group of two terms to compare it
        # against. Built at the first candidate instead of before the loop.
        folded = None
        merged = []
        for extent, terms in by_extent.items():
            if len(terms) < 2:
                continue
            if folded is None:
                folded = self._already_folded()
            keeper = sorted(terms, key=lambda t: (len(t), t))[0]
            for other in terms:
                if other == keeper or (other, keeper) in folded:
                    continue
                if len(merged) >= allowed:
                    return merged
                self.store.assert_fact(other, "derives", keeper)
                folded.add((other, keeper))
                merged.append({"kept": keeper, "folded": other, "covers": len(extent)})
        return merged

    # -- the soft track: what the models' tagging proposes -------------------

    def propose(self, subject: str, words, confidence: int | None = None) -> int:
        """A model's words about a thing — evidence, not authority.

        Intention: Andrew's rule, exactly. The soft pass comes from the models'
        tagging of the data, and it may only PROPOSE. A candidate is recorded
        against the thing it describes and becomes a real term when the hard
        track confirms it. This is the line WARP crossed when 198,047
        model-written `user_intention` tags were filed as the user's words.
        """
        added = 0
        for word in tokenize(" ".join(str(w) for w in words)):
            if word in _STOP:
                continue
            self.store.assert_fact(subject, "has", attr=f"{CANDIDATE}{word}",
                                   value=word, confidence=confidence)
            added += 1
        return added

    def confirm_candidates(self, minimum: int = 2, limit: int = 0) -> list:
        """Promote a proposed word once the data itself supports it.

        Intention: the confirmation rule is arithmetic, not judgement — a
        candidate becomes a term when at least `minimum` different things carry
        it, because a word describing one thing is a label and a word
        describing several is a term. Below the line it stays a candidate, kept
        and visible, costing one row.
        """
        # Intention: ASK FOR THE CANDIDATES, NOT FOR EVERYTHING. This read
        # `current(relation="has")` — every live attribute fact in the store,
        # as a twelve-key dict each — and then threw away every one that was
        # not a candidate. It is the same shape as the three sweeps beside it
        # in `refine_terms`, all narrowed on 2026-09-11; this one was missed.
        counts: dict[str, list] = {}
        for subject, attr in self.store.attributed_like(CANDIDATE):
            counts.setdefault(str(attr).split(":", 1)[1], []).append(str(subject))
        # Intention: bounded like its neighbours, and for the same measured
        # reason — a promotion writes one cover per holder, so a word carried
        # by four hundred things is four hundred appends inside one action.
        # Counted in WORDS PROMOTED rather than in writes, because promoting
        # half a word would leave a term covering some of what it covers.
        allowed = int(limit or REFINE_PER_PASS)
        promoted = []
        for word, subjects in sorted(counts.items()):
            if len(promoted) >= allowed:
                break
            holders = sorted(set(subjects))
            if len(holders) < minimum:
                continue
            for subject in holders:
                self.cover(subject, word)
            promoted.append({"term": point_id(word), "confirmed_by": len(holders)})
        return promoted

    def record_failure_representation(self, subject: str, error_text: str, traceback_str: str = "") -> dict:
        """Store a compressed failure representation on the subject and index its canonical terms.

        Intention: BLOAT IS A FAILURE OF REPRESENTATION COMPRESSION.
        A 4,000-character traceback stored repeatedly across failed passes
        balloons the active store with duplicate strings. Distilling the failure into
        its canonical signature (error class, culprit symbol, and normalized phrase)
        allows the active graph to stay lean, while the raw debug dump stays cold in evidence.
        """
        compressed = compress_failure_representation(error_text, traceback_str)
        self.store.assert_fact(subject, "has", attr="failure_signature", value=compressed["signature"])
        self.cover(subject, compressed["phrase"])
        return compressed


def compress_failure_representation(error_text: str, traceback_str: str = "") -> dict:
    """Compress verbose traceback/error text into a canonical lightweight representation."""
    raw = f"{error_text}\n{traceback_str}".strip()
    if not raw:
        return {"error_type": "Unknown", "symbol": "none", "line": 0,
                "phrase": "unknown failure", "signature": "Unknown::none::0"}

    err_match = re.search(r"([A-Za-z0-9_]*(?:Error|Exception|Failure|Timeout))\b", raw)
    err_type = err_match.group(1) if err_match else "ExecutionError"

    line_match = re.search(r"line\s+(\d+)(?:,\s*in\s+([A-Za-z0-9_]+))?", raw)
    line_no = int(line_match.group(1)) if line_match and line_match.group(1) else 0
    symbol = line_match.group(2) if line_match and line_match.group(2) else "module"

    phrase = f"{err_type.lower()} {symbol}".strip()
    signature = f"{err_type}::{symbol}::{line_no}"
    return {
        "error_type": err_type,
        "symbol": symbol,
        "line": line_no,
        "phrase": phrase,
        "signature": signature,
    }

