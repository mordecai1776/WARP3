# WARP3/warp2/research/governor.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/governor.py
#  Used by   : warp2/research/look.py, warp2/research/wonder.py,
#              warp2/work/sources.py, warp2/work/loop.py.
#  Uses      : warp2/store/store.py, warp2/settings.py, warp2/util.py.
#  Description:
#    Wheel-spinning detection, proven status granting, recency & frequency
#    cooldowns, and extended related concept branching.
#  User intention (Andrew, 2026-09-08):
#    "We need a system to detect when it is 'spinning its wheels' then. The
#    problem seems to be research and I can see why. We need a system that
#    grants some research as generally proven. In that case we need to look
#    into extended related concepts to try to help. If not needed it will fill
#    out the kg if not then everyone learns. We just need to make sure it
#    confirms and not just not do new research so when something that it has
#    looked up a lot then don't look it up again look up things close to it
#    and only look up when not looked up in a while."
# ============================================================================
from __future__ import annotations

import datetime as _dt
import re
from typing import Optional

from warp2.settings import number
from warp2.util import now_iso, sha256_hex
from warp2.record.swallowed import noted

# Cooldown window in seconds before a frequently researched subject can be
# queried directly again.
COOLDOWN_SECONDS = number("WARP3_RESEARCH_COOLDOWN_SECONDS", 1800, minimum=60)

# How many attempts on a single subject trigger a cooldown if no new findings
# arrive.
MAX_ATTEMPTS_BEFORE_COOLDOWN = number("WARP3_RESEARCH_MAX_ATTEMPTS", 3, minimum=1)


# Known domain concept maps to seed rich neighboring KG exploration when
# local graph links are sparse.
DOMAIN_EXPANSIONS: dict[str, list[str]] = {
    "centering": [
        "bounding box detection",
        "spatial transformer networks",
        "image normalization",
        "contrastive representation learning",
        "perceptual hashing",
        "feature extraction computer vision",
    ],
    "centering_image": [
        "bounding box detection",
        "spatial transformer networks",
        "image normalization",
        "contrastive representation learning",
        "perceptual hashing",
        "feature extraction computer vision",
    ],
    "eye": [
        "competitive learning neural networks",
        "sparse coding representation",
        "activation clustering",
        "hebbian theory",
        "associative memory neural network",
    ],
    "behemoth_eye": [
        "competitive learning neural networks",
        "sparse coding representation",
        "activation clustering",
        "hebbian theory",
        "associative memory neural network",
    ],
    "trainer": [
        "gradient descent optimization",
        "learning rate schedule",
        "curriculum learning machine learning",
        "loss function machine learning",
        "unit testing python",
    ],
    "training": [
        "gradient descent optimization",
        "learning rate schedule",
        "curriculum learning machine learning",
        "loss function machine learning",
    ],
    "tagnet": [
        "knowledge graph embedding",
        "semantic network",
        "entity linking",
        "graph centrality",
        "concept hierarchy",
    ],
    "terms": [
        "knowledge graph embedding",
        "semantic network",
        "entity linking",
        "concept hierarchy",
        "ontology information science",
    ],
    "attention": [
        "attention mechanism deep learning",
        "transformer machine learning model",
        "self attention",
        "layer normalization",
    ],
    "adaptive": [
        "adaptive system",
        "reinforcement learning",
        "meta learning computer science",
    ],
    "test": [
        "unit testing python",
        "pytest",
        "test driven development",
        "software verification",
    ],
}


class ResearchGovernor:
    """Oversees research cadence, detects wheel-spinning, and expands the KG.

    Intention: stops the engine from hammering the same targets or querying
    machine hashes endlessly. When a subject is saturated or proven, research
    effort is steered toward related extended concepts to enrich the Knowledge
    Graph for all parts of the system.
    """

    def __init__(self, store, overgraph=None,
                 cooldown_seconds: Optional[float] = None,
                 max_attempts: Optional[int] = None) -> None:
        """Intention: keep the store and overgraph, and set the cooldown and attempt limit (module defaults when
        not given).
        """
        self.store = store
        self.overgraph = overgraph
        self.cooldown_seconds = float(cooldown_seconds or COOLDOWN_SECONDS)
        self.max_attempts = int(max_attempts or MAX_ATTEMPTS_BEFORE_COOLDOWN)

    # -- generally proven granting ------------------------------------------

    def grant_proven(self, subject: str, reason: str = "") -> dict:
        """Grant a subject as generally proven in the Knowledge Graph.

        Intention: Andrew — "We need a system that grants some research as
        generally proven. In that case we need to look into extended related
        concepts to try to help."
        """
        sub = str(subject).strip()
        if not sub:
            return {"subject": "", "status": "refused", "why": "empty subject"}

        self.store.assert_fact(sub, "has", attr="research_status", value="generally_proven")
        self.store.assert_fact(sub, "has", attr="proven_at", value=now_iso())
        why = reason or "sufficient knowledge acquired and verified"
        self.store.assert_fact(sub, "has", attr="proven_reason", value=why)

        # Close open needs deriving from or asking about this subject.
        # Intention: THE NEEDS LANE HAS ONE WRITER, AND IT IS NOT THIS FILE.
        # Both attributes below used to be written here as bare literals, so
        # the governor and `need.py` were two writers on `need:` — the
        # standing rule of 2026-09-04, broken exactly the way the 118
        # doubled attributes were. `Needs.mark_proven` is that lane's door
        # and owns which words it writes.
        from warp2.research.need import OPEN, Needs

        needs = Needs(self.store)
        closed = []
        from warp2.store.store import said_now_of
        for fact in said_now_of(self.store, "state"):   # 2026-11-22: two columns, not every row whole
            if fact.get("value") != OPEN:
                continue
            need = str(fact.get("subject") or "")
            if not need.startswith("need:"):
                continue
            about = _object(self.store, need, "derives")
            if about == sub or need == sub:
                needs.mark_proven(need, f"subject {sub} granted generally proven")
                closed.append(need)

        return {"subject": sub, "status": "generally_proven", "closed_needs": len(closed),
                "reason": why}

    def is_proven(self, subject: str) -> bool:
        """Is this subject already granted as generally proven?"""
        facts = self.store.current(subject=str(subject).strip(), attr="research_status")
        return any(f.get("value") == "generally_proven" for f in facts)

    # -- frequency & recency cooldown ----------------------------------------

    def record_lookup(self, subject: str, found: bool, sources_count: int = 0) -> None:
        """Record a completed lookup attempt to maintain the cadence ledger."""
        sub = str(subject).strip()
        if not sub:
            return

        now = now_iso()
        self.store.assert_fact(sub, "has", attr="last_researched_at", value=now)
        count = _count(self.store, sub, "lookup_count") + 1
        self.store.assert_fact(sub, "has", attr="lookup_count", value=str(count))

        # Intention: retrieving sources establishes a successful lookup, not
        # proof of every claim about the subject. Explicit proof decisions
        # remain at grant_proven; source counts cannot close unrelated open
        # questions or permanently disable direct research.

    @staticmethod
    def degenerate(topic: str) -> str:
        """Why a topic is not one that can be looked up — an internal ticket or a raw hash — or ""."""
        sub = str(topic).strip()
        if not sub:
            return "empty subject"
        if sub.startswith(("need:", "work:", "receipt:", "finding:", "need_")):
            return f"{sub} is an internal ticket, not a research topic"
        bare = sub.rsplit(":", 1)[-1]
        if len(bare) >= 16 and re.fullmatch(r"[0-9a-fA-F]+", bare):
            return f"{sub} is a raw hash, not a concept"
        return ""

    def may_research(self, subject: str, key: str = "") -> tuple[bool, str]:
        """Check whether a subject is permitted to be researched right now.

        Intention: Andrew — "when something that it has looked up a lot then
        don't look it up again look up things close to it and only look up when
        not looked up in a while." (2026-10-09, fix 5.3): `key` is what the
        lookups are counted under — one question — when it is not the topic.
        """
        sub = str(subject).strip()
        degenerate = self.degenerate(sub)
        if degenerate:
            return False, degenerate

        # If already proven, direct looking is settled
        if self.is_proven(sub):
            return False, f"{sub} is already granted as generally proven"

        # Check lookup count and temporal cooldown
        sub = str(key).strip() or sub
        count = _count(self.store, sub, "lookup_count")
        if count >= self.max_attempts:
            # Intention: A COOLDOWN FAILS CLOSED, AND AN ABSENT TIME IS NOT A
            # PERMITTING ONE. Past the attempt count the clock is the only
            # thing that can let a subject through, so a clock that cannot be
            # read for ANY reason holds it. Both reasons were once a fall
            # through to "permitted", and a subject that had spent its whole
            # count was looked up again, and again, for ever — the exact loop
            # this governor exists to end.
            #
            # The unreadable value was closed on 2026-09-11; THE MISSING ONE
            # WAS NOT. `if last_iso:` simply skipped the whole check when the
            # fact was absent, which is Andrew's own standing lesson of
            # 2026-09-05 read backwards: silence is not a report, and an
            # absent key is not an empty one. `record_lookup` writes the time
            # and the count as two separate facts, so nothing guarantees a
            # count arrives with a time beside it.
            last_iso = _text(self.store, sub, "last_researched_at")
            if not last_iso:
                return False, (f"{sub} looked up {count} times and has no recorded "
                               f"time; held until it is stated again")
            try:
                last_time = _dt.datetime.fromisoformat(last_iso)
                now = _dt.datetime.now(_dt.timezone.utc)
                if last_time.tzinfo is None:
                    last_time = last_time.replace(tzinfo=_dt.timezone.utc)
                elapsed = (now - last_time).total_seconds()
                if elapsed < self.cooldown_seconds:
                    remaining = int(self.cooldown_seconds - elapsed)
                    return False, (f"{sub} looked up {count} times; cooling down "
                                   f"for {remaining}s (look up related concepts instead)")
            except (ValueError, TypeError) as exc:
                return False, (f"{sub} looked up {count} times and its last time "
                               f"cannot be read ({exc}); held until it is stated again")

        return True, "permitted"

    # -- extended related concept discovery ----------------------------------

    def extended_concepts(self, subject: str, limit: int = 4) -> list[str]:
        """Find concepts related to this subject to explore and expand the KG.

        Intention: Andrew — "In that case we need to look into extended related
        concepts to try to help. If not needed it will fill out the kg if not
        then everyone learns."
        """
        sub = str(subject).strip()
        clean = self.clean_topic(sub)
        out: list[str] = []
        seen = {clean.lower(), sub.lower()}

        # 1. Look in Overgraph terms if available
        if self.overgraph is not None:
            try:
                for term in self.overgraph.terms_of(sub):
                    text = _text(self.store, term, "text") or term.split(":", 1)[-1]
                    c = self.clean_topic(text)
                    if c and c.lower() not in seen and len(c) > 2:
                        seen.add(c.lower())
                        out.append(c)
                        if len(out) >= limit:
                            return out
            except Exception as exc:
                noted("warp2/research/governor.py:ResearchGovernor.extended_concepts", exc)

        # 2. Domain expansions based on semantic keywords
        for keyword, expansions in DOMAIN_EXPANSIONS.items():
            if keyword in clean.lower() or keyword in sub.lower():
                for exp in expansions:
                    if exp.lower() not in seen:
                        seen.add(exp.lower())
                        out.append(exp)
                        if len(out) >= limit:
                            return out

        # 3. Fallback generic technical concepts if still empty
        if not out:
            for fallback in ("software testing", "system architecture", "data verification"):
                if fallback not in seen:
                    out.append(fallback)
                    if len(out) >= limit:
                        break

        return out[:limit]

    # -- confirming findings into the KG -------------------------------------

    def confirm_finding(self, need: str, concept: str, source: dict) -> str:
        """Confirm a verified research finding directly into the Knowledge Graph."""
        clean = self.clean_topic(concept)
        concept_id = f"concept:{sha256_hex(clean.encode('utf-8'))[:16]}"
        now = now_iso()

        self.store.assert_fact(concept_id, "has", attr="kind", value="concept")
        self.store.assert_fact(concept_id, "has", attr="name", value=clean)
        self.store.assert_fact(concept_id, "has", attr="confirmed_at", value=now)
        if source.get("url"):
            self.store.assert_fact(concept_id, "has", attr="source_url",
                                   value=str(source["url"]))

        # Link finding to concept and underlying need
        about = _object(self.store, need, "derives") or concept
        if about and about != concept_id:
            self.store.assert_fact(concept_id, "derives", about)
            # Intention (BUILD_LOG 2510): this was 700 - a magnitude typed here, saying nothing about the
            # concept. It is what the concept's own grounding supports now, and it rises only when enough judges
            # have agreed on the same bytes (warp2/store/sureness.py).
            from warp2.store import sureness
            self.store.assert_fact(concept_id, "supports", about,
                                   confidence=sureness.unjudged(self.store, concept_id))

        return concept_id

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def clean_topic(text: str) -> str:
        """Extract a clean, human concept from file paths, project IDs, or questions."""
        s = str(text or "").strip()
        # Remove common technical prefixes
        for prefix in ("project:", "work:research:", "work:", "need:", "store:"):
            if s.startswith(prefix):
                s = s[len(prefix):]
        # Remove file extensions and paths
        s = s.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        for ext in (".py", ".json", ".jsonl", ".sqlite3", ".txt", ".md"):
            if s.endswith(ext):
                s = s[:-len(ext)]
        # Replace underscores and hyphens with spaces
        s = re.sub(r"[_:\-]+", " ", s)
        return " ".join(s.split()).strip()


# Intention: text attribute reader helper
def _text(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


# Intention: object relation reader helper
def _object(store, subject: str, relation: str) -> str:
    facts = store.current(subject=subject, relation=relation)
    return str(facts[0]["object"]) if facts else ""


# Intention: integer counter reader helper
def _count(store, subject: str, attr: str) -> int:
    try:
        return int(_text(store, subject, attr) or 0)
    except (TypeError, ValueError):
        return 0
