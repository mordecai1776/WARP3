# WARP3/warp2/research/look.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/look.py
#  Used by   : the loop, through a `research` unit of work.
#  Uses      : warp2/research/need.py, warp2/record/evidence.py (the bytes that
#              warp2/research/on_topic.py (how much a source is about its question, kept),
#              warp2/tags/grounding.py (its writes graded by who is speaking),
#              were actually read), warp2/store/store.py, warp2/settings.py,
#              warp2/tags/apply.py (the research family, through store.applier).
#  Description:
#    Going and looking. Every source is checked before it counts, the bytes are
#    kept by digest, and what comes back is a fact capped below certainty.
#  User intention (Andrew):
#    Outside evidence informs; it never proves. A finding is capped below the
#    confidence a verification receipt reaches, and it is a fact like any other
#    so it can be superseded, invalidated and explained.
# ============================================================================
from __future__ import annotations

from warp2.tags import grounding

from warp2.research.need import Needs
from warp2.settings import number
from warp2.util import now_iso, sha256_hex
from warp2.record.swallowed import noted
from warp2.store import sureness

# The most confidence a finding may carry. A verification receipt is the only
# thing in this system that reaches the top, and research must not be able to
# stand beside it — Andrew's rule, as a number rather than as a habit.
# Intention (BUILD_LOG 2510, Andrew 2026-12-01 21:27: "confidence should be measured not just size it should
# be judged by many before and decisions"): THERE IS NO SETTING FOR HOW SURE A FINDING IS ANY MORE. This said
# 700 for every source behind every finding and every concept drawn from one, judged or not, and it never
# moved again. A new thing is now written at what its own grounding supports and not a step more
# (warp2/store/sureness.py), and it rises only when enough judges have agreed on the same bytes.

# How many sources one look may keep. WARP fetched 1,164 across 469 records and
# 452 of them went to a registry of social-science trial pre-registrations.
MOST_SOURCES = number("WARP3_RESEARCH_MOST_SOURCES", 5, minimum=1)

# The shortest a source's text may be and still be worth keeping. A page that
# is a redirect, a cookie notice or an error is not a source.
LEAST_CHARS = number("WARP3_RESEARCH_LEAST_CHARS", 400, minimum=1)

LIVE = "live"
DEAD = "dead"
THIN = "thin"


def extract_search_query(question: str) -> str:
    """Extract clean domain search keywords from conversational questions.

    Intention: conversational boilerplates sent to Wikipedia return irrelevant
    trivia or empty results. Extracting the core nouns and technical concepts
    yields high-quality encyclopedia articles that meaningfully expand the KG.
    """
    import re
    q = str(question or "").strip()
    if not q:
        return ""
    boilerplates = [
        r"^what are the (?:key|leading)?\s*(?:principles|best practices|algorithms|alternative approaches and methods|alternatives) (?:for|of|to)\s*",
        r"^what is the usual way to do the (?:test|build|confirm|describe|research) of\s*",
        r"^what is the best known practice for (?:test|build|confirm|describe|research) of\s*",
        r"^what are the\s*",
        r"^how is\s*",
        r"^what is\s*",
        r"\s+and how do they compare$",
        r"\s+and what should it be for$",
        r"\s+and what makes it work$",
        r"\s+normally done$",
        # Intention (2026-11-01, Remy): the make cycle's common-problem agent
        # asks "how do you avoid <problem> when doing <what>", and a review of
        # a finding names its work "the finding for: <the first question>" —
        # measured 2026-10-31..11-01: 52 of 222 findings were the first kind,
        # 24 carried the second's whole question again, and both went to the
        # literature as they stood. The asking words, and the warp's own name
        # for the work it was doing (with any question it echoes), are not
        # what is being looked for; the problem is.
        r"^how do you avoid\s*",
        r"\s+when doing\s.*$",
        r"^where can examples of\s*",
        r"\s+be found\??$",
    ]
    cleaned = q
    for bp in boilerplates:
        cleaned = re.sub(bp, "", cleaned, flags=re.IGNORECASE)
    for pfx in ("project:", "need:", "work:research:", "work:", "store:"):
        cleaned = cleaned.replace(pfx, "")
    cleaned = cleaned.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    for ext in (".py", ".json", ".jsonl", ".txt", ".md"):
        cleaned = cleaned.replace(ext, "")
    cleaned = re.sub(r"[_:\-]+", " ", cleaned)

    stopwords = {"what", "is", "the", "usual", "way", "to", "do", "how", "and",
                 "should", "it", "be", "for", "normally", "done", "makes", "work",
                 "nobody", "has", "said", "leading", "alternative", "approaches",
                 "methods", "compare", "key", "principles", "best", "practices"}
    words = [w for w in cleaned.split() if w.lower() not in stopwords]
    query = " ".join(words).strip()
    return query or cleaned.strip() or q


# Intention: WHAT WAS ACTUALLY ASKED, as words. The question is already in hand
# at every call site — it is the thing the page was fetched to answer — so
# whether a captured phrase belongs in the graph can be DERIVED rather than
# guessed at. One tokenizer, the overgraph's, so a word here is the same word
# the tag network would make of it.
def asked_about(topic: str) -> set:
    """The distinguishing words of the question this text was fetched for."""
    from warp2.store.overgraph import _STOP, tokenize
    return {w for w in tokenize(extract_search_query(topic))
            if w not in _STOP and len(w) > 2}


def is_about_the_question(term: str, definition: str, asked: set) -> bool:
    """Whether a captured phrase is about what was asked, or about something else.

    Intention: THE GATE THAT WAS MISSING, and the reason the graph filled with
    a football club. Measured on the live store 2026-09-10: 32 concepts minted
    in one day, among them `the_arsenal_football_club`, `guardian_blood_balance`,
    `the_world_tag_team_championship`, `nicholas` ("the youngest champion at 10
    years old") and `foetus_papyraceus`. None of those were parsing failures —
    the parser worked. They are what the fetcher came back with, and NOTHING
    anywhere checked whether the answer had to do with the question.

    The guard that was here instead was a six-word list —
    `{"this", "it", "there", "which", "what", "these"}` — tested against the
    WHOLE phrase, so "This measurement" and "But this" walked straight past it.
    Andrew's rule from CENTERING_IMAGE, 2026-09-08: "There is no list of junk
    words and there must not be one." A list can only ever name the junk
    somebody already thought of, and the junk that matters is the rest.

    So: the question's own words must appear somewhere in the candidate. That
    keeps knowledge that is NEW — `federated_learning` is kept when federated
    learning is what was asked about — and drops knowledge that is merely
    ELSEWHERE. With nothing asked there is nothing to ground against, and the
    old behaviour stands.
    """
    if not asked:
        return True
    from warp2.store.overgraph import tokenize
    shared = asked & set(tokenize(f"{term} {definition}"))
    # Intention: MATCHING ONE WORD IS NOT MATCHING THE QUESTION, and this rule
    # had to be tightened once already. A question about
    # `spot/balance.py` asks about "spot balance"; a page selling "Guardian
    # Blood Balance" contains the word balance and would have walked through a
    # test that accepted any single word in common. So: at least two of the
    # question's words, and when the question only has one, that one. Nothing
    # listed, nothing weighted — the question says how much of it must be met.
    return len(shared) >= min(2, len(asked))


def extract_knowledge_elements(text: str, topic: str = "") -> dict:
    """Extract summary and structured functional concepts from research text.

    Intention: Outside research informs the Knowledge Graph by providing
    distillable concepts, definitions, and functional roles, rather than
    leaving the retrieved text stranded as an opaque evidence hash.
    """
    import re
    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return {"summary": "", "concepts": []}

    # Extract clean summary from initial sentences
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    summary_parts = [s for s in sentences if len(s.split()) >= 4]
    summary = " ".join(summary_parts[:2]).strip()
    if len(summary) > 400:
        summary = summary[:397].rsplit(" ", 1)[0] + "..."

    concepts = []
    seen_slugs = set()
    # Intention: worked out once, not per candidate — the question does not
    # change while its own page is being read.
    asked = asked_about(topic)

    # Pattern matching definitions: "<Term> is a/an ...", "<Term> refers to ..."
    patterns = [
        r"([A-Z][A-Za-z0-9\-\s]{2,40})\s+(?:is\s+(?:an?|the)|are\s+(?:an?|the)?|refers?\s+to|provides?|allows?|operates?\s+as|enables?)\s+([^.;]+[.!?])",
        r"([A-Z][A-Za-z0-9\-\s]{2,40})\s*\((?:[A-Z0-9]{2,6})\)\s+(?:is\s+(?:an?|the)|are\s+(?:an?|the)?|refers?\s+to|provides?|allows?|operates?\s+as|enables?)\s+([^.;]+[.!?])",
    ]

    for pat in patterns:
        for match in re.finditer(pat, cleaned):
            term = match.group(1).strip()
            def_text = match.group(0).strip()
            words = term.split()
            if len(words) < 1 or len(words) > 5:
                continue
            if not is_about_the_question(term, def_text, asked):
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", term.lower()).strip("_")
            if not slug or slug in seen_slugs:
                continue
            if len(slug) >= 16 and re.fullmatch(r"[0-9a-fA-F]+", slug):
                continue
            seen_slugs.add(slug)
            concepts.append({
                "id": f"concept:{slug}",
                "name": term,
                "definition": def_text[:250],
            })
            if len(concepts) >= 3:
                break
        if len(concepts) >= 3:
            break

    # If pattern matching didn't yield enough, extract the subject/topic if given.
    # Intention: this one needs no grounding test — it IS the question, so it
    # cannot be about something else.
    if not concepts and topic:
        clean_topic = extract_search_query(topic)
        if clean_topic and len(clean_topic.split()) <= 4:
            slug = re.sub(r"[^a-z0-9]+", "_", clean_topic.lower()).strip("_")
            if slug and slug not in seen_slugs and not (len(slug) >= 16 and re.fullmatch(r"[0-9a-fA-F]+", slug)) and summary:
                seen_slugs.add(slug)
                concepts.append({
                    "id": f"concept:{slug}",
                    "name": clean_topic.title(),
                    "definition": summary[:250],
                })

    return {"summary": summary, "concepts": concepts}


def _wikipedia_fetcher(question: str, max_results: int = 3, timeout: float = 3.0) -> list:
    """Lightweight stdlib web fetcher querying Wikipedia and public knowledge endpoints."""
    import json as _json
    import re as _re
    import urllib.parse as _up
    import urllib.request as _ur

    q = str(question or "").strip()
    if not q:
        return []

    # Banned raw hashes or internal tickets
    if q.startswith(("need:", "work:", "receipt:")) or (len(q) >= 16 and _re.fullmatch(r"[0-9a-fA-F]+", q)):
        return []

    search_query = extract_search_query(q)
    if not search_query:
        search_query = q

    params = {"action": "query", "generator": "search", "gsrsearch": search_query,
              "gsrlimit": min(5, max(1, int(max_results))), "prop": "extracts|info",
              "exintro": 1, "explaintext": 1, "inprop": "url", "format": "json"}
    url = "https://en.wikipedia.org/w/api.php?" + _up.urlencode(params)
    req = _ur.Request(url, headers={"User-Agent": "WARP3-Researcher/2.0"})
    try:
        with _ur.urlopen(req, timeout=timeout) as resp:
            data = _json.loads(resp.read(1024 * 1024).decode("utf-8", "replace"))
    except Exception:
        return []

    if data.get("error"):
        return []

    # Intention (2026-11-01, Remy): the title comes too — how much a source
    # is about its question is read from its title and text together
    # (on_topic.share), and an article's title is most of what it is about.
    results = [{"url": page.get("fullurl", ""), "title": page.get("title", ""), "text": page.get("extract", "")}
               for page in (data.get("query", {}).get("pages", {}).values())
               if page.get("fullurl") and page.get("extract")]

    # If focused search gave nothing and search_query was modified, fallback to original
    if not results and search_query != q:
        try:
            params["gsrsearch"] = q
            fallback_url = "https://en.wikipedia.org/w/api.php?" + _up.urlencode(params)
            fallback_req = _ur.Request(fallback_url, headers={"User-Agent": "WARP3-Researcher/2.0"})
            with _ur.urlopen(fallback_req, timeout=timeout) as resp:
                data = _json.loads(resp.read(1024 * 1024).decode("utf-8", "replace"))
            results = [{"url": page.get("fullurl", ""), "title": page.get("title", ""), "text": page.get("extract", "")}
                       for page in (data.get("query", {}).get("pages", {}).values())
                       if page.get("fullurl") and page.get("extract")]
        except Exception as exc:
            noted("warp2/research/look.py:_wikipedia_fetcher", exc)

    return results


def web_fetcher(question: str, max_results: int = 3, timeout: float = 3.0) -> list:
    """Every place at once — the literature, reference works and practitioners.

    Intention: academic evidence takes part in every ordinary look, and it is
    not alone. Crossref and arXiv are asked as they always were; beside them
    warp2/research/sources.py asks OpenAlex, Semantic Scholar, Europe PMC,
    DOAJ, Zenodo, DataCite, HAL, PLOS, Open Library, Wikibooks, Stack
    Exchange, Hacker News and the RFC index, and Wikipedia gives the plain
    context. One answer is kept from each place in turn, so what comes back
    is many kinds of source rather than many results from the fastest one.
    A place that is blocked, slow or silent is skipped and the rest stand.
    Andrew, 2026-09-20: "The internet research should include academic
    sources and as many other sources as we can stuff in there."
    """
    import re
    from warp2.research.papers import academic_fetcher
    from warp2.research.sources import gather
    q = str(question or "").strip()
    limit = min(12, max(0, int(max_results)))
    if not q or not limit or q.startswith(("need:", "work:", "receipt:")) or re.fullmatch(r"[0-9a-fA-F]{16,}", q):
        return []
    asked = extract_search_query(q) or q
    papers = academic_fetcher(asked, limit, timeout)
    many = gather(asked, most=limit, seconds=max(float(timeout), 6.0))
    context = _wikipedia_fetcher(q, limit, timeout)
    results, seen = [], set()
    # Intention: taken a place at a time, in this order, so the spread
    # survives the budget instead of the first list filling it.
    for source in _in_turn(papers, many, context):
        key = str(source.get("doi") or source.get("url") or "").lower().rstrip("/")
        if not key or key in seen or len(str(source.get("text") or "").strip()) < int(LEAST_CHARS):
            continue
        seen.add(key)
        results.append(source)
        if len(results) >= limit:
            break
    return results


def _in_turn(*lists) -> list:
    """Intention: one from each list in turn, so no single list fills the budget."""
    out, at = [], 0
    while True:
        took = False
        for rows in lists:
            if at < len(rows):
                out.append(rows[at])
                took = True
        if not took:
            return out
        at += 1


class Look:
    """One look, and what it is allowed to leave behind.

    Intention: the fetcher is INJECTED. This tree is tested on a machine with
    no network, and a piece that cannot be tested without one is a piece that
    is not tested. What arrives is a URL and bytes; where they came from is not
    this file's business.
    """

    def __init__(self, store, evidence=None, fetch=None, governor=None) -> None:
        """Intention: keep the store, evidence and fetch it looks things up with, and a governor (a fresh one if
        none is given).
        """
        self.store = store
        self.evidence = evidence
        # fetch(question) -> [{"url": str, "text": str}] — or nothing at all.
        self.fetch = fetch
        self.needs = Needs(store)
        if governor is None:
            from warp2.research.governor import ResearchGovernor
            self.governor = ResearchGovernor(store)
        else:
            self.governor = governor

    def about(self, need: str) -> dict:
        """Look for what one need asks, and record what was actually found.

        Intention: three things happen here that did not happen in WARP —
        every source is checked before it counts, the bytes that were read are
        kept so the claim can be checked again, and a look that found nothing
        says so and counts as an attempt rather than as a silence.
        """
        question = _text(self.store, need, "question")
        if not question:
            return {"need": need, "found": False, "said": "that need has no question"}

        about = _object(self.store, need, "derives") or need

        # Governor checks. Intention (2026-10-09, fix 5.3, check D5): what is
        # looked up is the QUESTION, so the question is what is checked for
        # being a hash or a ticket (a question about "concept:<hex>" was always
        # refused as a raw hash); the lookups and the cooling down are counted
        # per question (keyed on the need), not per file — every question about
        # one file shared one budget of three; and a refusal to look is not a
        # try — it was counted, and questions were set down never looked up.
        if self.governor is not None:
            degenerate = self.governor.degenerate(question)
            if degenerate:
                settled = self.needs.attempted(need, found=False, why=degenerate)
                return {"need": need, "found": False, "kept": [], "refused": [],
                        "state": settled["state"], "said": f"refused: {degenerate}"}
            if self.governor.is_proven(about):
                why = f"{about} is already granted as generally proven"
                self.needs.mark_proven(need, why=why)
                return {"need": need, "found": False, "kept": [], "refused": [],
                        "state": "proven", "said": why}
            allowed, why = self.governor.may_research(question, key=need)
            if not allowed:
                return {"need": need, "found": False, "kept": [], "refused": [],
                        "state": "open", "said": why}

        if self.fetch is None:
            return {"need": need, "found": False,
                    "said": "nothing here can go and look"}
        try:
            answers = list(self._fetched(question) or [])
        except Exception as exc:
            if self.governor is not None:
                self.governor.record_lookup(need, found=False, sources_count=0)
            self.needs.attempted(need, found=False, why=f"{type(exc).__name__}")
            return {"need": need, "found": False,
                    "said": f"the look failed: {type(exc).__name__}: {exc}"}

        kept, refused = [], []
        # Intention (2026-09-25): HOW MUCH EACH SOURCE IS ABOUT THE QUESTION IS
        # MEASURED AND KEPT, NOT USED TO THROW IT AWAY (warp2/research/
        # on_topic.py). Andrew: "of course most are nonsense they go to
        # training" — every finding goes to review and training, and the share
        # is one more signal there. Word weights come from every question the
        # warp has asked, so there is no word list.
        weight = self._weights()
        # Intention (2026-11-01, Remy): THE MOST ON-TOPIC ARE CHECKED FIRST.
        # Measured on the live store, 2026-10-31..11-01: the first three that
        # came back were kept, whatever they were about — median on_topic
        # 0.40, 38% under 0.3 ("Importing food into Saudi Arabia" for a
        # question about importing a module). Asked again for nine and
        # ordered by the same share, the three kept averaged 0.63 against
        # 0.44. Nothing is thrown away for its share and there is no bar:
        # the order is all that changes, and a source that is never checked
        # was never kept before either.
        pool = answers[:int(MOST_SOURCES) * 3]
        pool = sorted(pool, key=lambda a: -self._share(a or {}, question, weight))
        for answer in pool:
            verdict = self.check(answer)
            if verdict["state"] == LIVE:
                verdict = {**verdict, "on_topic": round(self._share(verdict, question, weight), 3)}
            (kept if verdict["state"] == LIVE else refused).append(verdict)
            if len(kept) >= int(MOST_SOURCES):
                break

        if not kept:
            if self.governor is not None:
                self.governor.record_lookup(need, found=False, sources_count=0)
            settled = self.needs.attempted(need, found=False,
                                           why="no source survived the check")
            return {"need": need, "found": False, "kept": [], "refused": refused,
                    "state": settled["state"],
                    "said": "nothing came back that was worth keeping"}

        self._record(need, question, kept)
        if self.governor is not None:
            for src in kept:
                self.governor.confirm_finding(need, about, src)
            self.governor.record_lookup(need, found=True, sources_count=len(kept))
        settled = self.needs.attempted(need, found=True)
        return {"need": need, "found": True, "kept": kept, "refused": refused,
                "state": settled["state"], "said": f"kept {len(kept)} source(s)"}

    def _fetched(self, question: str) -> list:
        """What the fetcher brings back for a question: enough to choose MOST_SOURCES from.

        Intention (2026-11-01, Remy): the web fetcher answers three unless it
        is asked for more, so the most a look could keep was three of three.
        It is asked for three times what is kept, when it can be asked at all;
        a fetcher that takes only the question is called as it always was.
        """
        import inspect
        try:
            takes = "max_results" in inspect.signature(self.fetch).parameters
        except (TypeError, ValueError):
            takes = False
        if takes:
            return self.fetch(question, max_results=int(MOST_SOURCES) * 3)
        return self.fetch(question)

    # -- checking ------------------------------------------------------------

    def _weights(self) -> dict:
        """Intention: each word's weight, from every question the warp has asked (on_topic.rarity)."""
        from warp2.research.on_topic import rarity
        return rarity(str(f.get("value") or "") for f in self.store.current(attr="question"))

    @staticmethod
    def _share(verdict: dict, question: str, weight: dict) -> float:
        """Intention: how much of what makes the question its own a checked source carries, 0 to 1 — title and text read together."""
        from warp2.research.on_topic import share
        return share(f"{verdict.get('title') or ''} {verdict.get('text') or ''}", question, weight)

    def check(self, answer: dict) -> dict:
        """Is this a source, or is it something that looks like one?

        Intention: MEASURED IN THE FIELD, 2026 — 3 to 13% of the URLs models
        cite are fabricated with no historical record, 5 to 18% do not resolve,
        and **agents with a search tool hallucinate MORE than models without
        one** (10.7% against 4.8%). The mitigation is mechanical and it took
        every model tested below 1%. A source that was not checked is not a
        source, which is the same sentence as "a test that was not run is not
        proof", one piece over.
        """
        url = str((answer or {}).get("url") or "").strip()
        text = str((answer or {}).get("text") or "")
        if not url or "://" not in url:
            return {"url": url, "state": DEAD, "why": "that is not an address"}
        if not text.strip():
            return {"url": url, "state": DEAD,
                    "why": "the address did not answer with anything"}
        if len(text.strip()) < int(LEAST_CHARS):
            # A redirect, a cookie notice or an error page. It resolved, which
            # is not the same as it having said something.
            return {"url": url, "state": THIN, "why": f"only {len(text.strip())} characters"}
        digest = self.evidence.put(text.encode("utf-8")) if self.evidence else \
            sha256_hex(text.encode("utf-8"))
        from warp2.research.papers import FIELDS
        metadata = {key: str(answer[key]) for key in FIELDS if answer.get(key)}
        return {**metadata, "url": url, "state": LIVE, "digest": digest, "text": text,
                "chars": len(text), "why": "it resolved and it said something"}

    # -- recording -----------------------------------------------------------

    # Intention: a finding is a FACT, so it can be superseded, invalidated and
    # explained like every other thing the store knows — and it carries a
    # confidence that cannot reach a verification's. Research informs; the gate
    # and the test prove.
    # Intention (2026-09-25): WRITTEN "NOT KNOWN" — a search alone stands
    # behind it. The review raises it to "checked" when every model passes it
    # (warp2/research/grade.py); until then it cannot outrank real knowledge.
    @grounding.spoken(grounding.NOT_KNOWN)
    def _record(self, need: str, question: str, kept: list) -> None:
        about = _object(self.store, need, "derives")
        finding = f"finding:{sha256_hex(need.encode('utf-8'))[:16]}"
        self.store.assert_fact(finding, "has", attr="kind", value="finding")
        self.store.assert_fact(finding, "has", attr="question", value=question)
        self.store.assert_fact(finding, "has", attr="found_at", value=now_iso())
        self.store.assert_fact(finding, "derives", need)
        # Intention: the research family of tag types applies to the finding, by code.
        applier = getattr(self.store, "applier", None)
        if applier is not None:
            applier.on("research", {"subject": finding, "kind": "finding", "attr": "question",
                                    "value": question})
        # Intention: THE VOCABULARY IS CLOSED AND THIS DOES NOT WIDEN IT.
        # `supports` is already the provenance relation for "this stands behind
        # that", and inventing `informs` and `cites` beside it would have given
        # the store three words for one idea — which is how a graph ends up
        # with 377,115 edges nobody can query.
        if about:
            self.store.assert_fact(finding, "supports", about,
                                   confidence=sureness.unjudged(self.store, finding))

        # Intention: RESEARCH MUST SUBSTANTIVELY POPULATE THE KNOWLEDGE GRAPH.
        # Andrew: "it should be allowed to and want to do research that just
        # fills out the kg in a significant way that gains knowledge and therefore
        # adds some function to the warp."
        # Extract summaries and structured functional concepts from the source text
        # and assert them into the store. This automatically drives the overgraph
        # distiller to cover these concepts in the tag network, making the knowledge
        # searchable and present in context slices for coding and reasoning.
        combined_text = " ".join(str(src.get("text") or "") for src in kept if src.get("text"))
        knowledge = extract_knowledge_elements(combined_text, topic=question)
        if knowledge.get("summary"):
            self.store.assert_fact(finding, "has", attr="summary",
                                   value=knowledge["summary"])

        is_alternative = "alternative" in question.lower()
        if is_alternative and about:
            existing_alts = [
                str(f.get("value") or "")
                for f in self.store.current(subject=about, attr="alternate_path")
            ]
            current_set = set()
            for ea in existing_alts:
                for piece in ea.split(","):
                    p = piece.strip()
                    if p:
                        current_set.add(p)
            for c in knowledge.get("concepts", []):
                current_set.add(c["name"])
            if current_set:
                self.store.assert_fact(about, "has", attr="alternate_path",
                                       value=", ".join(sorted(current_set)))

        for c in knowledge.get("concepts", []):
            cid = c["id"]
            self.store.assert_fact(cid, "has", attr="kind", value="concept")
            self.store.assert_fact(cid, "has", attr="name", value=c["name"])
            self.store.assert_fact(cid, "has", attr="definition", value=c["definition"])
            self.store.assert_fact(finding, "derives", cid)
            if about:
                self.store.assert_fact(cid, "supports", about,
                                       confidence=sureness.unjudged(self.store, cid))
                if is_alternative:
                    self.store.assert_fact(cid, "has", attr="alternative_to", value=str(about))

        from warp2.research.papers import FIELDS
        for source in kept:
            for key in FIELDS:
                if source.get(key):
                    self.store.assert_fact(source["url"], "has", attr=key, value=str(source[key]))
            # The bytes that were actually read, by digest, so the claim can be
            # checked again without trusting anybody's memory of the page.
            # Intention (2510): WRITTEN BEFORE THE EDGE, because the digest is what makes this source a proof on
            # exact bytes - the grounding ladder reads content_digest as "proven" - and the edge's confidence is
            # measured from what is known about the source at the moment it is written. Written after, the edge
            # would have been measured against a source that had no bytes behind it yet.
            self.store.assert_fact(source["url"], "has", attr="content_digest",
                                   value=source.get("digest", ""))
            self.store.assert_fact(source["url"], "supports", finding,
                                   confidence=sureness.unjudged(self.store, source["url"]))
            # Intention (2026-09-25): how much the source is about the question
            # (on_topic.share), kept beside it for the review and for training.
            if source.get("on_topic") is not None:
                self.store.assert_fact(source["url"], "has", attr="on_topic",
                                       value=f"{float(source['on_topic']):.3f}")

    def findings(self, about: str = "") -> list:
        """What has been found, and for what.

        Intention: readable as facts rather than as a 3 MB index nobody opens.
        """
        out = []
        for fact in self.store.current(relation="supports", obj=about or None):
            finding = fact["subject"]
            if not str(finding).startswith("finding:"):
                continue
            out.append({
                "finding": finding,
                "question": _text(self.store, finding, "question"),
                "supports": fact["object"],
                "confidence": fact.get("confidence"),
                "sources": [row["subject"] for row in
                            self.store.current(relation="supports", obj=finding)],
            })
        return out


# Intention: one attribute of one subject, read as text. A fact that is not
# there reads as "", because a caller asking what something says should not
# have to know the difference between silent and absent.
def _text(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


# Intention: the other side of a fact — what the subject points at. Same
# reading rule: absent is "".
def _object(store, subject: str, relation: str) -> str:
    facts = store.current(subject=subject, relation=relation)
    return str(facts[0]["object"]) if facts else ""
