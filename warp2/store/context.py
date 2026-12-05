# WARP3/warp2/store/context.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/context.py
#  Used by   : the loop (piece 3) before it hands work to anything; later, every
#              warp2/app/parts/kg_filter.py (is_machinery — the KG view hides it),
#              model that needs its working set rather than the whole store.
#  Uses      : warp2/store/store.py (facts and the structural walk),
#              warp2/store/overgraph.py (the tag network's reach),
#              warp2/store/tagnet.py (the knobs, weighted by use),
#              warp2/store/helped.py (a tag that helped counts for more),
#              warp2/store/notes_in_context.py (the notes of the inference web on what the slice holds),
#              warp2/store/cookbook.py (proven code, offered unasked),
#              warp2/store/procedural.py (action memory, offered unasked),
#              warp2/webs/reader.py (what its webs hold, when given one),
#              warp2/tags/dehydrate.py (the slice rendered as dehydrated tags),
#              warp2/tags/grounding.py (every fact weighted by how it is known).
#  Description:
#    The context slice: given one focus, the bounded set of facts a worker
#    actually needs, ranked, with the reason each one is in it. Derived on
#    demand and thrown away — never stored.
#  User intention (Andrew):
#    From WARP's founding design — "models get only the relevant SLICE via a
#    weighted connection tag and spreading activation", and the board "resets
#    per separable task, no working-view bleed". The 2026-08-27 KG map found
#    this to be the one load-bearing capability the new store did not have.
#    WHY IT IS DERIVED AND NOT STORED: WARP kept its board on disk and it
#    reached 71 MB, went stale, and still had to be recomputed. A slice is a
#    question, not an asset.
# ============================================================================
from __future__ import annotations

from warp2.settings import fraction, number

# The default size of a slice, in facts. A bound, because the thing on the
# other end has a finite window and a slice that does not fit is not a slice.
BUDGET = number("WARP3_CONTEXT_BUDGET", 40, minimum=1)

# What one hop away is worth relative to the focus itself. A gradient, so
# nothing is either "in context" or "out of context" — everything has a
# distance and the budget decides where the line happens to fall.
DECAY = fraction("WARP3_CONTEXT_DECAY", 0.55, minimum=0.01)

# The knobs a reading of the context may differ on. Each changes what comes
# back, and which values are right is a question for use — the same weights,
# the same scoreboard, the same rule as search (purpose "context").
DEFAULT_KNOBS = {
    "hops": 2,
    "structure": 1.0,   # what depends_on / contains / defines is worth
    "terms": 0.6,       # what the tag network's reach is worth
    "history": 0,       # whether superseded facts come too
}

# The relations that carry structure. These are what "what would break if I
# change this" is made of, and they are walked in BOTH directions — a thing's
# context is what it needs AND what needs it.
#
# `derives` IS DELIBERATELY NOT HERE, and the first run is why: it is the tag
# network's own edge, so walking it filled the structural half of the slice
# with `phrase:single-writer derives kg/store.py` lines labelled "this depends
# on it" — machinery presented as meaning. The network contributes through the
# terms below, where it is weighed by rarity and says which term it came from.
STRUCTURE = ("depends_on", "contains", "defines")


# WHY THE SECOND HALF OF THAT LIST IS THERE, from the 2026-08-31 live run.
# A queue ticket's facts are its rank, its attempt count and the hour it was
# raised; a `learned:` row is a model's score on a tag; a `judgement:` is the
# gate's own tally. All of it is the loop's paperwork ABOUT the work, and none
# of it is the work. Measured: 27 of the 40 facts in a real slice were other
# tickets and other models' scores, and the model handed that slice invented a
# module called `Artifact` because nothing in front of it named a real one. A
# ticket still describes itself when it IS the focus — the focus's own facts
# are gathered before this ever runs.
#
# Intention: a fact ABOUT the tag network is not context, it is plumbing. A
# worker asking what it needs to know about a file should never be handed the
# address of the phrase that indexes it.
def is_machinery(fact: dict) -> bool:
    """Intention: the same rule, for a reader outside the context (the KG view hides machinery by it)."""
    return _is_machinery(fact)


def _is_machinery(fact: dict) -> bool:
    """Intention: whether a fact is the system's own bookkeeping (terms, configs, work, scores) and not about the
    work itself.
    """
    for end in (fact.get("subject"), fact.get("object")):
        if str(end or "").startswith(("point:", "phrase:", "tag:", "config:",
                                      "work:", "learned:", "judgement:",
                                      "watch:", "clause:", "helped:")):
            return True
    return str(fact.get("attr") or "").startswith(("candidate:", "knob:", "weight:",
                                                   "performance:", "trials:",
                                                   "helped:", "helped_uses:",
                                                   # (BUILD_LOG 2610) the marks of what was new to a model, the
                                                   # judge's word on it, and the passes' mark on a note.
                                                   "new_to:", "judged_new_to:", "passes_read"))


class Context:
    """Assembles one focus's working set, and forgets it.

    Intention: one owner of "what does this worker need to see". It writes
    nothing: every call is a fresh question against the current facts, which is
    what makes a stale board impossible rather than merely unlikely.
    """

    def __init__(self, store, overgraph=None, cookbook=None, procedural=None,
                 helped=None, webs=None) -> None:
        """Intention: keep the store and the optional extras (webs, helped record, overgraph, cookbook, action
        memory) a slice draws on.
        """
        self.store = store
        # Intention: THE WEBS ABOVE THE BASE (warp2/webs/, Andrew 2026-09-24).
        # What the focus's webs hold, best web for this kind of work first.
        # Optional, so a slice still works with no webs at all.
        self.webs = webs
        # Intention: WHAT HELPED BEFORE BRINGS A LITTLE MORE (Andrew,
        # 2026-09-18). The record of how work went when each tag was used;
        # optional, so a slice still works with no record at all.
        self.helped = helped
        self.overgraph = overgraph
        # Intention: THE COOKBOOK ARRIVES WITH THE CONTEXT OR IT DOES NOT
        # ARRIVE. WARP's cookbook held 15 proven recipes and recorded 0 uses in
        # five weeks, because finding one was a verb a model had to know to
        # call. A human coder does not query for an idiom; they are already
        # holding it. Optional, so a slice still works with no cookbook at all.
        self.cookbook = cookbook
        # Intention: PROCEDURAL ACTION MEMORY ARRIVES WITH THE CONTEXT.
        # Following Google's 2026 Procedural Graphs research and Andrew's
        # design, situational guidance for the active procedural step (next
        # steps, conditions, instructions, and pitfalls) is offered unasked so
        # workers know what to do, how to do it, and what failure modes to avoid.
        self.procedural = procedural

    def _excluded(self, subject: str, action_kind: str | None = None) -> bool:
        """Intention: whether a subject carries a live exclusion tag (`excluded_from`) for this slice or action."""
        if not subject:
            return False
        targets = {"all", "slice"}
        if action_kind:
            targets.add(str(action_kind))
        for row in self.store.current(subject=subject, attr="excluded_from"):
            val = str(row.get("value") or "all")
            if val in targets:
                return True
        return False

    def slice(self, focus: str, budget: int = 0, config=None,
              action_kind: str | None = None, work_id: str = "") -> dict:
        """The bounded, ranked set of facts a worker needs about one thing.

        Intention: three sources, each weighted and each labelled with WHY it
        is here — the thing's own facts, what it is structurally tied to, and
        what the tag network says it is about. The reason travels with the
        fact, so a model can be told why it is looking at something instead of
        being handed an undifferentiated pile.
        """
        knobs = dict(DEFAULT_KNOBS)
        if config is not None:
            knobs.update(getattr(config, "knobs", config))
        limit = int(budget or BUDGET)
        found: dict[tuple, dict] = {}
        excluded_cache: dict[str, bool] = {}

        def is_excluded(subj: str) -> bool:
            """Intention: cached check whether a subject has an active exclusion tag for this slice."""
            if not subj:
                return False
            if subj not in excluded_cache:
                excluded_cache[subj] = self._excluded(subj, action_kind)
            return excluded_cache[subj]

        def offer(fact: dict, weight: float, why: str, via: str = "") -> None:
            """Intention: offer one fact into the slice unless its subject or object is excluded."""
            subj = str(fact.get("subject") or "")
            obj = str(fact.get("object") or "")
            if fact.get("attr") == "excluded_from" and subj != focus:
                return
            if fact.get("attr") != "excluded_from" and (is_excluded(subj) or (obj and is_excluded(obj))):
                return
            self._offer(found, fact, weight, why, via=via)

        # Intention (BUILD_LOG 915): each part of the slice timed, a reading on the slice — build_context took ~80 s
        # a unit on the live machine (19 a day) and nothing said which part.
        import time
        clock, seconds = time.monotonic(), {}

        def took(part: str) -> None:

            """Intention: how long the part that just finished took, kept on its name (BUILD_LOG 929)."""
            nonlocal clock
            now = time.monotonic()
            seconds[part] = round(now - clock, 3)
            clock = now

        # 1. What is true of the thing itself. Nothing outranks this.
        for fact in self.store.current(subject=focus):
            offer(fact, 1.0, "the thing itself")

        # 1b. A PART OF A FILE BRINGS ITS FILE (2026-09-25). A focus such as
        #     "a.py::render" holds one fact of its own ("a.py defines it"), so
        #     a model asked to work on one function was shown almost nothing —
        #     measured on the live run: 1 fact available for a connect unit,
        #     and the model rewrote the whole file. The file's own facts come
        #     next, one fade step down.
        if "::" in str(focus):
            for fact in self.store.current(subject=str(focus).split("::", 1)[0]):
                if not _is_machinery(fact):
                    offer(fact, DECAY, "its file")

        took("itself")
        # 2. What it is structurally tied to, out and back, fading by distance.
        hops = max(1, int(knobs["hops"]))
        weight = float(knobs["structure"])
        for direction, why in ((False, "it reaches this"), (True, "this reaches it")):
            for fact in self.store.related(focus, STRUCTURE, depth=hops, backward=direction):
                if _is_machinery(fact):
                    continue
                distance = 1 if focus in (fact["subject"], fact["object"]) else 2
                offer(fact, weight * (DECAY ** distance), why)

        # 2b. Research records its relevance as finding -> supports -> task.
        # That edge is distinct from file structure and must not depend on
        # incidental term/web matching to bring the finding's actual summary.
        if weight > 0:
            for link in self.store.current(relation="supports", obj=focus):
                finding = str(link.get("subject") or "")
                if not finding.startswith("finding:") or _is_machinery(link):
                    continue
                offer(link, weight * DECAY, "research supports this task")
                for fact in self.store.current(subject=finding):
                    if not _is_machinery(fact):
                        offer(fact, weight * DECAY, "research supports this task")

        # 2c. WHAT THE INFERENCE WEB SAYS ABOUT WHAT IS HERE (Andrew, 2026-12-01: the notes and the layers above
        #     them "should then be the basis of what is given from the kg to the model cockpit"; BUILD_LOG 2601).
        #     Until now a slice never read a note. For the thing and everything tied to it so far, the notes on
        #     it come next, then the notes on those notes, each layer one fade step further off. The note is the
        #     `via`, so how the work went is folded into that note's own record and read back here next time.
        if weight > 0:
            from warp2.store.notes_in_context import NotesFor
            bases = {focus: 1.0}
            for held in list(found.values()):
                for end in (held.get("subject"), held.get("object")):
                    if end and float(held["weight"]) > bases.get(str(end), 0.0):
                        bases[str(end)] = float(held["weight"])
            for fact, at, note in NotesFor(self.store, self.helped, fade=DECAY).offer(bases, str(action_kind or "")):
                offer(fact, weight * at, "a note on what is here", via=note)
        took("notes")

        # 3. What the tag network says it is about — the things that share its
        #    terms. Weighted by how rare the shared term is, so being described
        #    by "shrink guard" counts and being described by "the" does not.
        took("structure")
        if self.overgraph is not None and float(knobs["terms"]) > 0:
            self._by_terms(found, focus, float(knobs["terms"]), limit, str(action_kind or ""), is_excluded=is_excluded)
        took("terms")

        # 3b. What its webs hold — the things it has been used with, or shares
        #     a meaning or a task tree with — weighted by how much each web
        #     helps this kind of work. The web is the `via`, so the outcome is
        #     credited to the web that brought it. Members are taken until the
        #     slice has as many facts as it can hold; the budget is the bound.
        if self.webs is not None:
            self._by_webs(found, focus, limit, str(action_kind or ""), is_excluded=is_excluded)
        took("webs")

        # 4. What it used to be true of, when a caller asks for it. Off by
        #    default: history is for explaining a decision, not for making one.
        if int(knobs["history"]):
            for fact in self.store.history(focus):
                if fact["valid_to"]:
                    offer(fact, DECAY ** 2, "no longer true")

        # 4b. WHAT EACH PART DID WHEN IT WAS SENT BEFORE (BUILD_LOG 2606; Andrew 2026-12-03 21:47: "if the thing had
        #     been put in before and did it help if it was in there"). The record of every part sent
        #     (warp2/store/parts_sent.py) is read back here: a part that helped this kind of work gets more room,
        #     one that hurt gets less. The thing the slice is about is never moved by it.
        if self.helped is not None and action_kind:
            from warp2.store.parts_sent import PartWeights
            parts = PartWeights(self.helped, str(action_kind))
            for row in found.values():
                if row["subject"] != focus and row["subject"] in parts.known:
                    row["weight"] = round(float(row["weight"]) * parts.factor(str(row["subject"])), 5)
        took("parts")
        items = sorted(found.values(), key=lambda i: (-i["weight"], i["subject"], i["key"]))
        took("rank")
        # 5. And the proven code that covers this, offered rather than
        #    searched for. Counted as offered whether or not it is used, so
        #    "offered a hundred times, used none" is a reading somebody can
        #    see instead of a silent zero.
        recipes = self._recipes(focus, items)
        took("recipes")
        # 6. And the procedural micro-graph situational guidance (action memory),
        #    pulled together through the Knowledge Graph.
        procedural = self._procedural(focus, items, action_kind, work_id)
        took("procedural")
        return {
            "focus": focus,
            "budget": limit,
            "used": min(limit, len(items)),
            "available": len(items),
            "items": items[:limit],
            "recipes": recipes,
            "procedural": procedural,
            "seconds": seconds,
        }

    # Intention: procedural action memory offering situational guidance for
    # the active node, candidate next steps, conditions, and known pitfalls.
    def _procedural(self, focus: str, items: list, action_kind: str | None = None,
                    work_id: str = "") -> list:
        # Intention: THE STEP IS THIS WORK ITEM'S, NOT THE ACTION'S. Action
        # memory holds one graph per kind of work and many items run against
        # it at once, so where a job has got to is asked for by the job's own
        # name. Passing nothing still works and reads from the entry step.
        if self.procedural is None:
            return []
        return self.procedural.offer(focus, items=items, action_kind=action_kind,
                                     work_id=work_id)

    # Intention: a recipe is about a thing, so the things already in the slice
    # are what decides which recipes belong in it. No second search, no second
    # index — the slice's own contents are the query.
    def _recipes(self, focus: str, items: list) -> list:
        if self.cookbook is None:
            return []
        about = {focus}
        for item in items:
            about.add(item["subject"])
            if item.get("object"):
                about.add(item["object"])
        return self.cookbook.offer(about)

    # Intention: the tag network's contribution, kept separate because it is the
    # one part that can run away — a common word reaches half the store. It is
    # bounded by the slice's own budget before anything is weighed.
    def _by_terms(self, found: dict, focus: str, weight: float, limit: int,
                  kind: str = "", is_excluded=None) -> None:
        for term in self.overgraph.terms_of(focus):
            # Intention (2026-11-22): the walk stops past what would be dropped (overgraph.things_of `most`).
            covered = self.overgraph.things_of(term, most=max(limit, 10) * 3)
            if len(covered) < 2 or len(covered) > max(limit, 10) * 3:
                # Covers only the focus, or covers so much it says nothing.
                continue
            # Intention: a tag that has helped this kind of work counts up to
            # twice as much; one that has hurt, down to half. 1 when unknown.
            rarity = (1.0 / float(len(covered))) * (
                self.helped.factor(term, kind) if self.helped is not None and kind else 1.0)
            for other in covered:
                if other == focus or (is_excluded is not None and is_excluded(other)):
                    continue
                for fact in self.store.current(subject=other):
                    if _is_machinery(fact) or fact.get("attr") == "excluded_from":
                        continue
                    obj = str(fact.get("object") or "")
                    if obj and is_excluded is not None and is_excluded(obj):
                        continue
                    self._offer(found, fact, weight * rarity * DECAY,
                                f"shares {term.split(':', 1)[-1]}", via=term)

    def _by_webs(self, found: dict, focus: str, limit: int, kind: str, is_excluded=None) -> None:
        """Intention: the focus's web-mates' facts, offered below its own and faded once."""
        try:
            mates = self.webs.offer(focus, kind, most=limit)
        except Exception:
            return
        start = len(found)
        for subject, weight, web in mates:
            if len(found) - start >= limit:
                return
            if is_excluded is not None and is_excluded(subject):
                continue
            facts = [fact for fact in self.store.current(subject=subject)
                     if not _is_machinery(fact) and fact.get("attr") != "excluded_from"]
            # Intention (2026-09-25): A WEB-MATE'S WEIGHT IS SHARED OVER WHAT
            # IT BRINGS, the way a term's is shared over what it covers
            # (_by_terms). Measured on the first run with webs: one old motif
            # brought 40 facts at full weight each and took the whole slice for
            # skill:syntax, leaving none of the skill's own facts.
            share = weight * DECAY / max(1, len(facts))
            for fact in facts:
                obj = str(fact.get("object") or "")
                if obj and is_excluded is not None and is_excluded(obj):
                    continue
                self._offer(found, fact, share, f"in a web with it ({web.split(':', 1)[0]})", via=web)

    # Intention: one place a fact enters a slice, so a fact reached twice keeps
    # its BEST weight and the reason that earned it. Without this the same fact
    # arrives once per path and the slice fills with duplicates.
    @staticmethod
    def _offer(found: dict, fact: dict, weight: float, why: str, via: str = "") -> None:
        # Intention: GROUND TRUTH FIRST (Andrew, 2026-09-25). Every fact's
        # weight is scaled by its grade — what was stated or proven counts
        # whole, one model's word a third, a fact of unknown source a sixth —
        # so a model is handed the ground truth before anything less sure.
        #
        # Intention (2026-09-25): RELEVANCE FIRST, GRADE SECOND. The grade
        # moves a fact by at most one fade step (DECAY): it orders facts that
        # are about as relevant, but a proven fact one step out never passes
        # the thing's own facts. Measured on the first graded run: scaling by
        # the grade alone put an unknown fact about the task itself (1 x 1/6)
        # below proven facts from a loose web neighbour, and the slice held
        # none of the task's own facts.
        from warp2.tags import grounding
        from warp2.tags.dehydrate import of_item
        level = grounding.of(fact)
        weight = weight * (DECAY + (1.0 - DECAY) * grounding.weight(level))
        key = (fact.get("key"), fact.get("valid_to") or "")
        current = found.get(key)
        if current and current["weight"] >= weight:
            return
        row = {
            "key": fact.get("key"),
            "subject": fact.get("subject"),
            "relation": fact.get("relation"),
            "attr": fact.get("attr"),
            "object": fact.get("object"),
            "value": fact.get("value"),
            "weight": round(float(weight), 5),
            "why": why,
            # Intention: the tag that brought it, so the outcome of the work
            # can be credited to exactly that tag. "" for the thing's own
            # facts and its structure.
            "via": via,
            # Intention: how it is known (warp2/tags/grounding.py).
            "proof": level,
            "dehydrated": of_item(fact),
        }
        if "web_tag" in fact and fact["web_tag"]:
            row["web_tag"] = str(fact["web_tag"])
        if "alterations" in fact and fact["alterations"]:
            row["alterations"] = fact["alterations"]
        found[key] = row

    # Intention: the slice as lines a model can read, which is the form it is
    # actually consumed in. Kept here so the shape of the rendering is one
    # decision rather than one per caller.
    def render(self, sliced: dict) -> str:
        # Intention (BUILD_LOG 2648; Andrew, 2026-12-04 18:51: "the dehydrated tags should just need to be
        # hydrated ... trying to use then in the dehydrated form with anything other than the eye will just make
        # them do worse"): HYDRATED FOR THE MODEL. From 2026-09-24 every model was handed the KG as dehydrated
        # tags with a key and asked to answer in the same form. Now each fact is said in plain words
        # (warp2/tags/dehydrate.py `hydrated`); the tags stay as they are stored, and the Eye reads those.
        from warp2.tags.dehydrate import IN_WORDS, hydrated
        lines = [f"# context for {sliced['focus']} "
                 f"({sliced['used']} of {sliced['available']} facts)", IN_WORDS]
        lines += hydrated(sliced["items"])
        # Intention: the recipes are rendered as WHAT THEY ARE FOR, not as
        # code — a worker asks for the body of the one it wants. Pasting three
        # snippets into every slice is how a window gets spent on answers to
        # questions nobody asked.
        for recipe in sliced.get("recipes") or []:
            about = ", ".join(recipe["about"][:2]) or "this"
            lines.append(f"- proven code for {about}: {recipe['recipe']}"
                         f"   [{recipe['summary'] or 'already passed its test'}]")
        # Intention: ONE RENDERER, NOT TWO. Action memory already turns a step
        # into lines — with the near options in full, what is further off as
        # the words it is about, and what is further still as a count — and
        # anything lifted into a shared motif put back on the way out. This
        # file used to render the same fields a second way, which is two
        # spellings of one decision and the shape that drifts.
        for proc in sliced.get("procedural") or []:
            joined = f"  (reached by {proc['linked_via']})" if proc.get("linked_via") else ""
            lines.append(f"\n# action memory: {proc['graph']}{joined}")
            lines.append(proc.get("rendered") or "")
        return "\n".join(lines)
