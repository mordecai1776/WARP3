# WARP3/warp2/work/side/research_reliability.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/research_reliability.py
#  Used by   : warp2/work/side/turns.py (ORDER, after keep_papers_whole).
#  Uses      : warp2/work/side/step.py (Step); warp2/research/reliability.py (asking, answer_of, joined);
#              warp2/store/sureness.py (restate - how sure the source is, measured from the judges, once all have said);
#              warp2/work/side/whole_papers.py (STATE, LINK_ONLY); the loop's store and fleet.
#  Description:
#    THE WARP'S TURN OF SAYING HOW FAR ITS RESEARCH CAN BE RELIED ON. It takes
#    the research whose whole is not held (a paper left as its link). Each
#    turn one model that has not yet said is asked about one such source - a
#    single call, so the turn stays short - and its answer is kept as a
#    judgement like the KG's others (who, about what, what it saw, its degree)
#    with its reason. When every model of the fleet has said, the source is
#    given `reliability` (the degree they come to together - a short value,
#    so the KG's own tag network makes it a tag on the source) and
#    `reliability_why` (each model's reason and degree) beside it.
#  User intention (Andrew, 2026-11-19 17:43): "lets add a degree of reliability to research when it
#    is not the main source that we can get form all the models that touch it
#    with a reason on the tag." BUILD_LOG 1845r.
# ============================================================================
"""The warp's turn of asking each model how far a source held only in part can be relied on."""
from __future__ import annotations

from warp2.research.reliability import answer_of, asking, joined
from warp2.work.side.step import Step
from warp2.work.side.whole_papers import LINK_ONLY, STATE

DEGREE, WHY, OF = "reliability", "reliability_why", "reliability"
SHOWN = ("title", "provider", "source_type", "published", "venue", STATE)


class ResearchReliabilityStep(Step):
    """Intention: each turn, one model's word on one source that is not held whole; joined when all have said."""

    verb = "say_how_reliable_research_is"
    target = "state:store"
    produced = ("state:store",)

    def _said(self, store, source: str) -> list:
        """Intention: what the models have already said of this source - [(model, degree or None, reason)]."""
        said = []
        for row in store.current(attr="about", value=source):
            facts = {f.get("attr"): f for f in store.current(subject=row["subject"]) if f.get("attr")}
            if "of" in facts and facts["of"].get("value") == OF:
                degree = facts.get("score")
                said.append((str(facts["by"]["value"]), int(degree["value"]) if degree else None,
                             str(store.payload(facts["reason"]) or "")))
        return said

    def _next(self, store, models: list):
        """Intention: (the next source not held whole that some model has not spoken on, that model, what the
        others said); (None, None, []) when there is none."""
        done = {subject for subject, _degree in store.attributed(WHY)}
        for source in sorted(subject for subject, state in store.attributed(STATE) if str(state).startswith(LINK_ONLY)):
            if source in done:
                continue
            said = self._said(store, source)
            waiting = [model for model in models if model not in {who for who, _d, _w in said}]
            if waiting:
                return source, waiting[0], said
            self._join(store, source, said)
        return None, None, []

    @staticmethod
    def _join(store, source: str, said: list) -> None:
        """Intention: every model has said - the degree they come to and each one's reason written on the source."""
        degree, why = joined(said)
        if degree is not None:
            store.assert_fact(source, "has", attr=DEGREE, value=str(degree))
        store.assert_fact(source, "has", attr=WHY, value=why)
        # Intention (BUILD_LOG 2510, Andrew 2026-12-01 21:27: "confidence should be measured not just size it
        # should be judged by many before and decisions"): and HOW SURE the source is, measured now that every
        # model has said - the middle of what they said when they agree, the lowest when they do not - written on
        # the source with what it rests on. This step already judges by many, one model a turn, in the very shape
        # agree.py reads; all that was missing was the measurement coming back onto the thing.
        from warp2.store import sureness
        sureness.restate(store, source)

    @staticmethod
    def _shown(store, source: str) -> dict:
        """Intention: what a model is shown of a source - its facts, the part held, and what it supports."""
        facts = store.current(subject=source)
        shown = {f["attr"]: str(f.get("value") or "") for f in facts if f.get("attr") in SHOWN}
        digest = [str(f["value"]) for f in facts if f.get("attr") == "content_digest" and f.get("value")]
        shown["held"] = store.evidence.text(digest[0]) if digest and store.evidence.has(digest[0]) else ""
        claims = []
        for fact in facts:
            if fact.get("relation") == "supports":
                claims += [str(store.payload(f) or "") for f in store.current(subject=str(fact["object"]), attr="summary")]
        shown["supports"], shown["saw"] = "\n".join(claims), (digest[0] if digest else "")
        return shown

    def body(self) -> dict:
        """Intention: one model asked about one source; its answer kept; the source joined when it was the last."""
        loop = self.shared.loop
        store, fleet = getattr(loop, "store", None), getattr(loop, "fleet", None)
        models = list(fleet.names()) if fleet is not None else []
        if store is None or not models:
            return {"did": "nothing", "why": "this turn needs the store and models"}
        source, model, said = self._next(store, models)
        if source is None:
            return {"did": "nothing", "why": "no research held only in part waits for a model's word"}
        shown = self._shown(store, source)
        degree, why = answer_of(fleet.ask(model, asking(shown)))
        judgement = f"judgement:{model}:{OF}:{source}"
        store.assert_fact(judgement, "has", attr="kind", value="judgement")
        store.assert_fact(judgement, "has", attr="about", value=source)
        store.assert_fact(judgement, "has", attr="by", value=model)
        store.assert_fact(judgement, "has", attr="of", value=OF)
        store.assert_fact(judgement, "has", attr="saw", value=shown["saw"] or "nothing of it is held")
        store.assert_fact(judgement, "has", attr="reason", value=why)
        if degree is not None:
            store.assert_fact(judgement, "has", attr="score", value=str(degree))
        store.assert_fact(judgement, "derives", source)
        said = said + [(model, degree, why)]
        if len(said) >= len(models):
            self._join(store, source, said)
        return {"did": "asked", "source": source, "model": model, "degree": degree, "said": len(said), "of": len(models)}
