# WARP3/warp2/research/wonder.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/wonder.py
#  Used by   : warp2/work/loop.py — when it gives up on a unit, and when a pass
#              closes nothing.
#  Uses      : warp2/research/need.py (raising a need is how looking happens),
#              warp2/work/queue.py through the store, warp2/settings.py,
#              warp2/research/weak_spots.py (what the warp is bad at — asked first),
#              warp2/store/store.py (said_now_of - who has which name, two columns).
#  Description:
#    Two reasons to go and look something up: the loop is stuck, or the loop
#    has nothing else to do.
#  User intention (Andrew, 2026-09-07):
#    "It should be able to do research about anything it is stuck on or has the
#    free time to do."
#    Before this, a need was only raised when a person asked or when an
#    intention was missing. So the machine could fail at the same thing five
#    times and never once go and read about it, and could sit with an empty
#    queue doing nothing at all.
#  Principles: Adaptive — being stuck is a reason to learn, not a reason to
#    stop. Smooth — free time is spent a few questions at a time, so a quiet
#    loop reads instead of either idling or flooding itself with questions.
# ============================================================================
from __future__ import annotations

import re

from warp2.research.need import NotAQuestion
from warp2.settings import number

# How many questions one quiet pass may raise. Intention: a bound, because this
# runs every time a pass closes nothing, and a loop with nothing to do would
# otherwise fill the store with questions faster than it could ever answer
# them. Small on purpose: the point is that the quiet time is used, not that it
# is filled.
WHILE_QUIET = number("WARP3_WONDER_WHILE_QUIET", 3, minimum=1)


def name_of(subject: str) -> str:
    """A thing named by its folder as well as its leaf.

    Intention: NAME A THING BY ENOUGH OF ITSELF TO BE ITSELF. Taking only the
    last path segment turns `projects/single_point_of_truth/spot/balance.py`
    into the English word "balance", and the open web then answers about a
    dietary supplement. MEASURED on the live store 2026-09-10, and it is not
    one bad page — it is every one of them:

        balance.py    -> "Guardian Blood Balance is a dietary supplement"
        spot          -> "Foetus papyraceus is a rare complication of twin pregnancy"
        TagNet.weight -> "Nicholas is the youngest champion at 10 years old"
        device.py     -> "Federated Learning allows edge devices to..."
        TagNet.best   -> "Airborne LiDAR bathymetry provides dense 3D point clouds"

    The question was never wrong about what it wanted; it was too short to say
    what it wanted. The folder a thing sits in is the rest of its name, so it
    goes in the question too.
    """
    text = str(subject or "").strip()
    if not text:
        return text
    parts = [p for p in text.replace("\\", "/").split("/") if p]
    return " ".join(parts[-2:]) if len(parts) > 1 else text


class Wonder:
    """Raises questions worth looking up.

    Intention: the loop already knows two things nobody was writing down — what
    it just failed at, and that it has nothing to do. Both are good reasons to
    read. This turns them into needs, and the research kind of work picks needs
    up from there.
    """

    def __init__(self, store, needs, queue, governor=None) -> None:
        """Intention: keep the store, needs and queue it works on, and a research governor (a fresh one if none
        is given).
        """
        self.store = store
        self.needs = needs
        self.queue = queue
        if governor is None:
            from warp2.research.governor import ResearchGovernor
            self.governor = ResearchGovernor(store)
        else:
            self.governor = governor

    # Intention: ALWAYS EXPLORE ALTERNATIVES OF WORK PERFORMED.
    # Andrew: "we also need to make sure it looks into alternatives of any work
    # it does and does research on that as well. If for nothing else to fill out
    # the knowlage of the kg."
    def alternatives_of(self, subject: str, intention: str = "") -> str:
        """Raise a research need to investigate alternative approaches and architectures for a work subject."""
        if not str(subject).strip() or self._is_banned_subject(subject):
            return ""
        if self._already_asked_alternatives(subject):
            return ""

        raw_name = name_of(subject)
        if ":" in raw_name:
            raw_name = raw_name.rsplit(":", 1)[-1]
        clean_name = raw_name.replace(".py", "").replace("_", " ").replace("-", " ").strip()
        if not clean_name:
            clean_name = str(subject).strip()

        for ch in ("{", "}", "[", "]", "\\", "`"):
            clean_name = clean_name.replace(ch, "")
        clean_name = " ".join(clean_name.split())

        purpose = ""
        if intention:
            clean_int = " ".join(str(intention).split())
            for ch in ("{", "}", "[", "]", "\\", "`"):
                clean_int = clean_int.replace(ch, "")
            # Intention: THE SUBJECT NAMED ONCE (found 2026-09-24: "... for
            # recursive self improvement lab held out benchmarks for held out
            # benchmarks in recursive_self_improvement_lab"). Only the words of
            # the purpose the name does not already say are added; a purpose
            # that says nothing new is left out, and so is a word that is a
            # file or folder name written with underscores.
            named = {w.lower() for w in clean_name.split()}
            int_words = [w for w in clean_int.split()
                         if w.lower().strip(".,;:") not in named and "_" not in w
                         and w.lower() not in ("for", "in", "of", "the", "a", "an", "to")]
            if int_words:
                purpose = f" to {' '.join(int_words[:6])}"

        question = f"what are the leading alternative approaches and methods for {clean_name}{purpose} and how do they compare"
        question = " ".join(question.split())
        words = question.split()
        if len(words) > 35:
            question = f"what are the leading alternative approaches and methods for {clean_name} and how do they compare"
            question = " ".join(question.split())

        return self._ask(subject, question, f"alternative exploration for {clean_name}")

    def _alternative_targets(self) -> set:
        """Every subject some finding is already an alternative to.

        Intention: MEASURED 2026-09-23. `read_the_frontier` went from about
        2 s to 20 s a pass once every area had been asked about once: the
        alternatives check then ran for each area, and each time it read
        EVERY `alternative_to` fact in the store to compare one value. The
        set is built once and kept until the store is next written.
        """
        seq = getattr(getattr(self.store, "lane", None), "_seq", None)
        memo = getattr(self, "_alternatives_memo", None)
        if seq is not None and memo is not None and memo[0] == seq:
            return memo[1]
        got = {str(fact.get("value")) for fact in
               self.store.current(relation="has", attr="alternative_to")}
        self._alternatives_memo = (seq, got)
        return got

    def _already_asked_alternatives(self, about: str) -> bool:
        """Check if alternatives have already been asked or recorded for this subject.

        Intention (2026-11-22, measured on the PC: 6,478 of 6,690 read_the_frontier passes asked nothing and took
        144,548 s - 40 hours in four days; each read up to three KG questions for every one of 4,016 named concepts,
        all long since asked): once a subject is found asked, that stays known in this process (`_asked_known`), so a
        pass reads the KG only for subjects it has not yet found asked. Being asked is not undone, so the answer
        stays true.
        """
        if not about:
            return True
        known = self._asked_known("alternatives")
        if str(about) in known:
            return True
        if self._asked_alternatives_now(str(about)):
            known.add(str(about))
            return True
        return False

    def _asked_known(self, kind: str) -> set:
        """Intention (2026-11-22): the subjects this process has found already asked, by kind of asking."""
        if not hasattr(self, "_asked_found"):
            self._asked_found = {}
        return self._asked_found.setdefault(kind, set())

    def _asked_alternatives_now(self, about: str) -> bool:
        """Intention: the KG read itself - an alternate path, a finding that is an alternative to it, or a need
        asking for alternatives that derives from it."""
        if self.store.current(subject=about, relation="has", attr="alternate_path"):
            return True
        if about in self._alternative_targets():
            return True
        for fact in self.store.current(relation="derives", obj=about):
            subj = str(fact.get("subject", ""))
            if subj.startswith("need:"):
                for qf in self.store.current(subject=subj, relation="has", attr="question"):
                    if "alternative" in str(qf.get("value", "")).lower():
                        return True
        return False

    # Intention: BEING STUCK IS A REASON TO LEARN. The loop sets a unit down
    # when it cannot succeed, or when its attempts run out, and until now that
    # was the end of it — the reason was written on the item and nothing ever
    # went and found out how the thing is normally done. The need says what it
    # was stuck on and why, so a person reading the list sees the same thing
    # the machine saw.
    def stuck(self, subject: str, why: str = "") -> str:
        """Ask how a thing the loop could not do is normally done."""
        if self._is_banned_subject(subject):
            return ""
        name = name_of(subject) or str(subject)
        return self._ask(subject,
                         f"how is {name} normally done and what makes it work",
                         f"stuck: {why}" if why else "stuck")

    # Intention: FREE TIME IS TIME TO READ. A pass that closed nothing used to
    # sleep or stop. It now spends that pass on the open work nobody has looked
    # anything up about yet — oldest first, a few at a time, and never the same
    # one twice because a need's identity is what it is about and what it asks.
    # If a topic has been researched a lot or is proven, it branches outward into
    # extended related concepts to fill out the Knowledge Graph so everyone learns.
    def spare_time(self, limit: int = 0) -> dict:
        """Raise a few questions about open work or its extended concepts."""
        room = int(limit or WHILE_QUIET)
        asked = []
        for row in self.queue.open_items():
            if len(asked) >= room:
                break
            if row.get("kind") == "research":
                continue
            about = str(row.get("target") or row.get("item") or "")
            if not about or self._is_banned_subject(about):
                continue

            # Check cadence / proven status with governor
            if self.governor is not None:
                allowed, _ = self.governor.may_research(about)
                if not allowed:
                    # Look up things close to it instead of repeating direct inquiry
                    for rel in self.governor.extended_concepts(about, limit=2):
                        if not self._already_asked(rel) and self.governor.may_research(rel)[0]:
                            made = self._ask(rel,
                                             f"what are the key principles and practices of {rel}",
                                             f"extended concept from {about}")
                            if made:
                                asked.append(made)
                                if len(asked) >= room:
                                    break
                    continue

            if self._already_asked(about):
                continue

            name = name_of(about) or about
            kind = str(row.get("kind") or "work")
            made = self._ask(about,
                             f"what is the usual way to do the {kind} of {name}",
                             "there was free time")
            if made:
                asked.append(made)

        return {"asked": asked, "count": len(asked)}

    def frontier_wonder(self, projects=None, limit: int = 3, weak=None) -> dict:
        """Proactively raise research questions for projects and concepts that lack KG knowledge.

        Intention: Andrew: "it should be allowed to and want to do research that just
        fills out the kg in a significant way that gains knowledge and therefore adds
        some function to the warp."
        Research is not only for when things break or when idling; the system actively
        seeks out the frontiers of what it is building and expands the graph with
        fundamental technical principles and domain algorithms.
        """
        room = int(limit or WHILE_QUIET)
        asked = []

        # 0. Intention: WHAT THE WARP IS BAD AT COMES FIRST (warp2/research/
        # weak_spots.py) — the gate rules that refuse most and the tasks the
        # Eye could not do, weakest first. Each is asked once, and the need
        # carries its weakness so its research is ranked above the rest.
        asked += self.weak_spots(weak, room)

        # 1. Check projects and their areas for missing research backing
        if projects is not None:
            names = projects.names() if hasattr(projects, "names") else []
            for name in names:
                if len(asked) >= room:
                    break
                areas = projects.areas(name) if hasattr(projects, "areas") else []
                for area in areas:
                    if len(asked) >= room:
                        break
                    area_name = area.get("name", "")
                    aname_clean = " ".join(area_name.replace("_", " ").split())
                    area_subj = f"area:{name}/{area_name}"
                    if self._already_asked(area_subj):
                        continue
                    has_findings = bool(self.store.current(relation="supports", obj=area_subj))
                    if not has_findings:
                        made = self._ask(area_subj,
                                         f"what are the key principles and best practices for {aname_clean} in {name}",
                                         "proactive knowledge graph expansion")
                        if made:
                            asked.append(made)
        # 2. Check projects and their areas for missing alternative explorations
        if projects is not None and len(asked) < room:
            names = projects.names() if hasattr(projects, "names") else []
            for name in names:
                if len(asked) >= room:
                    break
                areas = projects.areas(name) if hasattr(projects, "areas") else []
                for area in areas:
                    if len(asked) >= room:
                        break
                    area_name = area.get("name", "")
                    area_subj = f"area:{name}/{area_name}"
                    if not self._already_asked_alternatives(area_subj):
                        aname_clean = " ".join(area_name.replace("_", " ").split())
                        made = self.alternatives_of(area_subj, intention=f"{aname_clean} in {name}")
                        if made:
                            asked.append(made)

        # 3. If room remains, explore domain expansions from the governor
        if len(asked) < room and self.governor is not None and (projects is None or bool(getattr(projects, "names", lambda: [])())):
            from warp2.research.governor import DOMAIN_EXPANSIONS
            for domain, concepts in DOMAIN_EXPANSIONS.items():
                if len(asked) >= room:
                    break
                for concept in concepts:
                    if len(asked) >= room:
                        break
                    if self._already_asked(concept):
                        continue
                    allowed, _ = self.governor.may_research(concept)
                    if allowed:
                        made = self._ask(concept,
                                         f"what are the key principles and algorithms of {concept}",
                                         f"knowledge frontier of {domain}")
                        if made:
                            asked.append(made)

        # 4. If room still remains, explore alternatives for existing concepts in the graph
        if len(asked) < room:
            # Intention (2026-11-22, measured on the PC: read_the_frontier took 80-117 s every few minutes and asked
            # nothing; current(attr="name") alone was 20-28 s, building 4,016 whole rows to read two parts of each):
            # who has which name is read from the attribute's own columns (store.said_now), newest for each, in the
            # same order.
            from warp2.store.store import said_now_of
            for fact in said_now_of(self.store, "name"):
                subject, value = fact["subject"], fact["value"]
                if len(asked) >= room:
                    break
                cid = str(subject or "")
                if cid.startswith("concept:") and not self._already_asked_alternatives(cid):
                    cname = str(value or cid.replace("concept:", ""))
                    made = self.alternatives_of(cid, intention=cname)
                    if made:
                        asked.append(made)

        return {"asked": asked, "count": len(asked)}

    def weak_spots(self, weak, room: int) -> list:
        """Raise up to `room` questions about what the warp is bad at; the needs raised.

        Intention: `weak` is a WeakSpots; none given means none asked, so a
        caller that has not got one loses nothing.
        """
        if weak is None:
            return []
        from warp2.research.weak_spots import SEED, WEAKNESS
        asked = []
        for spot in weak.questions():
            if len(asked) >= room:
                break
            if self._already_asked(spot["about"]):
                continue
            made = self._ask(spot["about"], spot["question"], f"{SEED}: {spot['why']}")
            if made:
                self.store.assert_fact(made, "has", attr=WEAKNESS, value=f"{spot['weakness']:.4f}")
                asked.append(made)
        return asked

    # Intention: one place a need is raised, so both reasons record themselves
    # the same way and a question this tree will not accept is not an error in
    # the caller. A need that cannot be phrased is simply not raised.
    def _ask(self, about: str, question: str, seed: str) -> str:
        # Intention: NO SUBJECT, NO NEED. Found by this file's own test: asking
        # about "" produced the question "how is normally done and what makes
        # it work" — a real need, in the list, about nothing. The phrase
        # checker only reads the question, so the emptiness of the subject has
        # to be caught here.
        if not str(about).strip() or self._is_banned_subject(about):
            return ""
        try:
            made = self.needs.raise_need(str(about), question, seed=seed)
        except (NotAQuestion, ValueError):
            return ""
        return str(made["need"])

    def _is_banned_subject(self, subject: str) -> bool:
        """Bans machine tickets and raw hex hashes from becoming research subjects."""
        s = str(subject or "").strip()
        if not s or s.startswith(("need:", "work:research:", "work:", "receipt:", "finding:")):
            return True
        bare = s.rsplit(":", 1)[-1]
        import re
        if len(bare) >= 16 and re.fullmatch(r"[0-9a-fA-F]+", bare):
            return True
        return False

    # Intention: asked once is enough. Without this, every quiet pass would
    # walk the same open items and the bound above would be spent re-asking
    # rather than on anything new.
    def _already_asked(self, about: str) -> bool:
        """Intention: whether a need was raised about this subject; once found, kept known in this process
        (2026-11-22, as `_already_asked_alternatives`)."""
        known = self._asked_known("asked")
        if str(about) in known:
            return True
        for fact in self.store.current(relation="derives", obj=str(about)):
            if str(fact["subject"]).startswith("need:"):
                known.add(str(about))
                return True
        return False
