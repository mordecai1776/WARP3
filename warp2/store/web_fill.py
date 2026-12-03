# WARP3/warp2/store/web_fill.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/web_fill.py
#  Used by   : warp2/work/side/webs.py (the keep_webs step),
#              warp2/store/tests/test_web_fill.py.
#  Uses      : warp2/store/web_membership.py (the webs), warp2/store/small_kg/webs.py
#              (which web a fact is in, on the KG's codes - BUILD_LOG 1656c),
#              warp2/research/need.py (Needs.raise_need),
#              warp2/research/look.py (Look.about — the internet),
#              warp2/research/governor.py (what may be looked up).
#  Description:
#    The part of each web that comes from OUTSIDE the machine. Every web is
#    fed by the machine's own work (warp2/store/web_membership.py names the
#    system for each); this asks the internet as well, one web a pass, in
#    turn, so every web is researched over a run.
#      * thinnest(web) — the subject in that web the machine knows least
#        about: fewest facts, and nothing learned from outside yet.
#      * question(web, subject) — what to ask about it, in this web's terms.
#      * fill(web) — raise the need, go and look, and write what came back
#        ON THAT SUBJECT, so the answer lands in the web that asked. What was
#        read is kept by the looker as a finding with its sources, so the
#        claim can be checked again.
#    Nothing is invented here: a look that finds nothing writes nothing and
#    says so.
#  User intention (Andrew, 2026-09-20): "We need to make sure there are
#    systems to fill out each web that run each run" — "They should all do
#    internet research as well."
# ============================================================================
"""The outside half of filling a web: one question a pass, asked of the web."""
from __future__ import annotations

from warp2.store import web_membership as membership

# Intention: what each web wants to know about one of its own things. The
# question is in the web's own terms, because a web is a way of looking and
# the question it asks is what makes it that way.
ASKS: dict = {
    "semantic": "what is {name}",
    "structural": "how is {name} usually organised",
    "action": "what is the best known practice for {name}",
    "training": "what makes a good training example for {name}",
    "logic": "what does {name} require",
    "problem": "how is {name} usually fixed",
    "provenance": "how is {name} usually verified",
    "karma": "how do systems recover from repeated {name}",
    "lens": "how much context does {name} usually need",
    "other": "what is {name}",
}

# Intention: how much of a subject's name to ask about. A name longer than
# this is a sentence, not a thing, and a question built from it searches for
# nothing.
MOST_WORDS = 12
# Intention: how many of a web's thinnest things are looked at for one askable name, and how many of its commonest
# values for a topic - the bounds the old grouped questions had (40 and 20).
THINNEST_LOOKED_AT = 40
TOPIC_VALUES_LOOKED_AT = 20   # fault: ok the bound the old grouped question had


def _askable(name: str) -> bool:
    """Whether a name is worth asking the world about.

    Intention: A QUESTION BUILT FROM A KEY FINDS NOTHING. An identifier, a
    file path, a timestamp or a run of hex is a name inside this machine, not
    a thing the world has written about — asking about it wastes a look and
    teaches nothing. What is left is words.
    """
    name = str(name or "").strip()
    if len(name) < 6 or "/" in name or "\\" in name or "=" in name:
        return False
    plain = name.replace(" ", "")
    if len(plain) >= 8 and all(ch in "0123456789abcdefABCDEF" for ch in plain):
        return False
    digits = sum(ch.isdigit() for ch in plain)
    if plain and digits / len(plain) > 0.2:
        return False
    return True


def _name(subject: str) -> str:
    """Intention: the readable name inside a subject key — 'skill:fast_hash' is about fast hash."""
    text = str(subject)
    if ":" in text and not text.startswith("http"):
        text = text.split(":", 1)[1]
    text = text.replace("_", " ").replace("/", " ").strip()
    return " ".join(text.split()[:MOST_WORDS])


class WebFiller:
    """Asks the outside world one question for one web, and writes the answer into it."""

    def __init__(self, store, look=None, needs=None) -> None:
        """Intention: the store to write to, and the two research parts; both made if not given."""
        self.store = store
        self._look = look
        self._needs = needs

    @property
    def needs(self):
        """Intention: the research needs it files gaps into, made the first time they are asked for."""
        if self._needs is None:
            from warp2.research.need import Needs
            self._needs = Needs(self.store)
        return self._needs

    @property
    def look(self):
        """Intention: the research looker it fills gaps with, made the first time it is asked for, with its own
        governor.
        """
        if self._look is None:
            from warp2.research.governor import ResearchGovernor
            from warp2.research.look import Look
            self._look = Look(self.store, governor=ResearchGovernor(self.store))
        return self._look

    def thinnest(self, web: str) -> str:
        """The subject in this web the machine knows least about, and has not looked up.

        Intention: the thinnest thing is where a look is worth most. A subject
        that already carries something learned from outside is left alone, so
        the machine spreads out instead of asking about one thing for ever.
        """
        if web not in membership.WEBS:
            return ""
        # Intention: ASKED OF THE WEB A FACT IS REALLY IN — the same rules the
        # counts use, so a subject that an earlier rule takes is not offered
        # here as though it were this web's. File paths are left out: a path
        # is a name inside this machine, not a thing the world wrote about.
        # (BUILD_LOG 1656c: worked out on the small KG's codes, small_kg/webs.py.)
        from warp2.store.small_kg import webs
        kg = self.store.kg
        with kg._lock:
            kg.catch_up()
            found = webs.thinnest(kg, web, THINNEST_LOOKED_AT,
                                  lambda name: name.startswith("http") or "/" in name)
        rows = [{"subject": subject} for subject in found]
        for row in rows:
            subject = str(row.get("subject") or "")
            if _askable(self.named(subject)):
                return subject
        return ""

    def named(self, subject: str) -> str:
        """What this subject is called, as the machine wrote it, or the name in its key.

        Intention: a thing that was given a name is asked about by that name;
        the key is only the fallback.
        """
        for attr in ("name", "title", "question", "topic", "description", "summary"):
            row = self.store.current(subject=subject, attr=attr)
            said = str((row or {}).get("value") or "") if isinstance(row, dict) else str(row or "")
            if said and _askable(said):
                return " ".join(said.split()[:MOST_WORDS])
        return _name(subject)

    def question(self, web: str, subject: str) -> str:
        """Intention: this web's question about that subject, in plain words."""
        return ASKS.get(web, ASKS["other"]).format(name=self.named(subject))

    def topic(self, web: str) -> str:
        """What this web is about, from the words its own facts carry.

        Intention: WHEN NOTHING IN A WEB HAS AN ASKABLE NAME — a web of
        numbered blocks, say — the web still has something to ask about: the
        commonest thing its facts say they are. Counted, not chosen.
        """
        from warp2.store.small_kg import webs
        kg = self.store.kg
        with kg._lock:
            kg.catch_up()
            found = webs.topic_values(kg, web, ("modality", "domain", "kind", "name", "title", "subject"),
                                      TOPIC_VALUES_LOOKED_AT)
        rows = [{"value": value} for value in found]
        for row in rows:
            said = " ".join(str(row.get("value") or "").split()[:MOST_WORDS])
            if _askable(said):
                return said
        return ""

    def fill(self, web: str) -> dict:
        """One web's look: raise the need, go and look, write what came back into the web."""
        subject = self.thinnest(web)
        if subject:
            asked = self.question(web, subject)
        else:
            # Intention: the web asks about itself, and the answer is written
            # on the web, so nothing is left unasked just because its things
            # are numbered rather than named.
            about = self.topic(web)
            if not about:
                return {"web": web, "asked": "", "said": "nothing in this web to ask about yet"}
            subject = f"web:{web}"
            asked = ASKS.get(web, ASKS["other"]).format(name=about)
        raised = self.needs.raise_need(
            subject, asked, seed=f"the {web} web knew least about it")
        answer = self.look.about(raised["need"])
        kept = answer.get("kept") or []
        if not answer.get("found") or not kept:
            return {"web": web, "subject": subject, "asked": asked,
                    "found": False, "said": answer.get("said", "nothing was found")}
        # Intention: THE ANSWER IS WRITTEN ON THE THING THAT WAS ASKED ABOUT,
        # so it is in the web that asked. The looker keeps the finding and its
        # sources; this is the one line that says this subject has been looked
        # up, and where it was looked up from.
        first = kept[0]
        where = str(first.get("url") or first.get("source") or "")
        learned = f"learned:{raised['need'].split(':')[-1]}"
        self.store.assert_fact(subject, "has", attr=learned,
                               value=str(first.get("title") or asked)[:200])
        if where:
            self.store.assert_fact(subject, "has", attr="learned_from", value=where[:300])
        # Intention: CHECKED, NOT ASSUMED. The point of writing the answer on
        # the subject is that it lands in the web that asked; this says which
        # web it really landed in, so a rule that sends it elsewhere is seen
        # instead of being believed.
        landed = membership.of_fact(subject, "has", learned)
        return {"web": web, "subject": subject, "asked": asked, "found": True,
                "sources": len(kept), "landed_in": landed,
                "said": (f"kept {len(kept)} source(s)" if landed == web
                         else f"kept {len(kept)} source(s), but it landed in the {landed} web")}
