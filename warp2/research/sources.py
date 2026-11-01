# WARP2/warp2/research/sources.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/sources.py
#  Used by   : warp2/research/look.py (web_fetcher — every look the WARP takes),
#              warp2/research/tests/test_sources.py.
#  Uses      : public APIs that need no key (Crossref, arXiv, OpenAlex,
#              Semantic Scholar, Europe PMC, DOAJ, Zenodo, DataCite, HAL,
#              PLOS, OpenLibrary, Stack Exchange, Hacker News, Wikipedia,
#              Wikibooks); warp2/research/papers.py (Crossref + arXiv, kept
#              as they were); (stdlib) concurrent.futures, json, urllib, xml.
#  Description:
#    Where a look can go. One small function per place, each answering the
#    same shape — {"url", "title", "text", "source"} — and one gatherer that
#    asks them all at once and spreads the budget across whoever answered.
#      * PLACES — the list, academic first, so the evidence of a claim comes
#        from the literature before it comes from an encyclopedia or a forum.
#      * gather(question, most, seconds) — all of them together, each in its
#        own thread with its own timeout; one that fails or is blocked is
#        skipped without holding up the rest. Answers are kept one per place
#        in turn, so ten places give ten points of view rather than ten
#        results from whichever answered fastest.
#    Nothing is invented: a place that answers nothing contributes nothing,
#    and a record with no text is not evidence and is dropped.
#  User intention (Andrew, 2026-09-20): "They should all do internet research
#    as well" — "The internet research should include academic sources and as
#    many other sources as we can stuff in there."
# ============================================================================
"""Every place a look can go, asked at once."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

# Intention: the most bytes any one place may return. A place that answers
# with a book is a place that can stall a pass.
MOST_BYTES = 2 * 1024 * 1024
# Intention: a record shorter than this is a title, not evidence.
LEAST_CHARS = 80
AGENT = {"User-Agent": "WARP2-Researcher/2.0 (research; contact via WARP2)"}


def _read(url: str, seconds: float, headers: dict | None = None) -> bytes:
    """Intention: one bounded read. Anything that fails raises, and the caller drops that place."""
    request = urllib.request.Request(url, headers={**AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=seconds) as response:
        return response.read(MOST_BYTES)


def _json(url: str, seconds: float, headers: dict | None = None):
    """Intention: fetch a URL with the shared size and time limits and read the reply as JSON."""
    return json.loads(_read(url, seconds, headers).decode("utf-8", "replace"))


def _row(url, title, text, source) -> dict:
    """Intention: one shape for every place, so nothing downstream cares where it came from."""
    return {"url": str(url or ""), "title": " ".join(str(title or "").split())[:300],
            "text": " ".join(str(text or "").split()), "source": source}


def _clean(text: str) -> str:
    """Intention: abstracts arrive with markup; the words are what is wanted."""
    out, inside = [], False
    for ch in str(text or ""):
        if ch == "<":
            inside = True
        elif ch == ">":
            inside = False
        elif not inside:
            out.append(ch)
    return "".join(out)


# -- the places ---------------------------------------------------------------

def openalex(question: str, most: int, seconds: float) -> list:
    """Intention: OpenAlex — the open catalogue of scholarly work."""
    url = ("https://api.openalex.org/works?per-page=%d&search=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for work in (_json(url, seconds).get("results") or [])[:most]:
        spread = work.get("abstract_inverted_index") or {}
        words = sorted(((at, word) for word, places in spread.items() for at in places))
        text = " ".join(word for _, word in words)
        doi = work.get("doi") or work.get("id") or ""
        out.append(_row(doi, work.get("title"), text, "openalex"))
    return out


def semantic_scholar(question: str, most: int, seconds: float) -> list:
    """Intention: Semantic Scholar — abstracts with citation counts."""
    url = ("https://api.semanticscholar.org/graph/v1/paper/search?limit=%d&fields=title,abstract,url,year&query=%s"
           % (most, urllib.parse.quote(question)))
    return [_row(p.get("url"), p.get("title"), p.get("abstract"), "semantic_scholar")
            for p in (_json(url, seconds).get("data") or [])[:most]]


def europe_pmc(question: str, most: int, seconds: float) -> list:
    """Intention: Europe PMC — the life-science literature, including preprints."""
    url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&pageSize=%d&query=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for row in ((_json(url, seconds).get("resultList") or {}).get("result") or [])[:most]:
        doi = row.get("doi")
        where = ("https://doi.org/" + doi) if doi else row.get("fullTextUrlList", {})
        out.append(_row(where if isinstance(where, str) else row.get("id", ""),
                        row.get("title"), row.get("abstractText"), "europe_pmc"))
    return out


def doaj(question: str, most: int, seconds: float) -> list:
    """Intention: DOAJ — open-access journals."""
    url = ("https://doaj.org/api/search/articles/%s?pageSize=%d"
           % (urllib.parse.quote(question), most))
    out = []
    for row in (_json(url, seconds).get("results") or [])[:most]:
        body = row.get("bibjson") or {}
        links = body.get("link") or [{}]
        out.append(_row(links[0].get("url", ""), body.get("title"), body.get("abstract"), "doaj"))
    return out


def zenodo(question: str, most: int, seconds: float) -> list:
    """Intention: Zenodo — datasets, software and papers with a DOI."""
    url = ("https://zenodo.org/api/records?size=%d&q=%s" % (most, urllib.parse.quote(question)))
    out = []
    for row in ((_json(url, seconds).get("hits") or {}).get("hits") or [])[:most]:
        meta = row.get("metadata") or {}
        out.append(_row(row.get("doi_url") or row.get("links", {}).get("self", ""),
                        meta.get("title"), _clean(meta.get("description")), "zenodo"))
    return out


def datacite(question: str, most: int, seconds: float) -> list:
    """Intention: DataCite — what has a DOI and is not a journal article."""
    url = ("https://api.datacite.org/dois?page[size]=%d&query=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for row in (_json(url, seconds).get("data") or [])[:most]:
        attrs = row.get("attributes") or {}
        titles = attrs.get("titles") or [{}]
        described = (attrs.get("descriptions") or [{}])[0].get("description")
        out.append(_row("https://doi.org/" + str(attrs.get("doi") or ""),
                        titles[0].get("title"), _clean(described), "datacite"))
    return out


def hal(question: str, most: int, seconds: float) -> list:
    """Intention: HAL — the French open archive, strong on computer science."""
    url = ("https://api.archives-ouvertes.fr/search/?wt=json&rows=%d&fl=uri_s,title_s,abstract_s&q=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for row in ((_json(url, seconds).get("response") or {}).get("docs") or [])[:most]:
        title = (row.get("title_s") or [""])[0]
        text = (row.get("abstract_s") or [""])[0]
        out.append(_row(row.get("uri_s"), title, text, "hal"))
    return out


def plos(question: str, most: int, seconds: float) -> list:
    """Intention: PLOS — full open-access science."""
    url = ("https://api.plos.org/search?wt=json&rows=%d&fl=id,title,abstract&q=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for row in ((_json(url, seconds).get("response") or {}).get("docs") or [])[:most]:
        text = row.get("abstract")
        out.append(_row("https://doi.org/" + str(row.get("id") or ""), row.get("title"),
                        " ".join(text) if isinstance(text, list) else text, "plos"))
    return out


def open_library(question: str, most: int, seconds: float) -> list:
    """Intention: Open Library — books, for what a field wrote down before the web."""
    url = ("https://openlibrary.org/search.json?limit=%d&fields=title,author_name,first_sentence,key&q=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for row in (_json(url, seconds).get("docs") or [])[:most]:
        said = row.get("first_sentence")
        said = " ".join(said) if isinstance(said, list) else (said or "")
        who = ", ".join(row.get("author_name") or [])
        out.append(_row("https://openlibrary.org" + str(row.get("key") or ""), row.get("title"),
                        f"{said} {who}".strip(), "open_library"))
    return out


def stack_exchange(question: str, most: int, seconds: float) -> list:
    """Intention: Stack Exchange — what practitioners answered, with their votes."""
    url = ("https://api.stackexchange.com/2.3/search/advanced?site=stackoverflow&order=desc"
           "&sort=votes&filter=!nNPvSNdWme&pagesize=%d&q=%s" % (most, urllib.parse.quote(question)))
    out = []
    for row in (_json(url, seconds).get("items") or [])[:most]:
        out.append(_row(row.get("link"), row.get("title"),
                        f"{row.get('title', '')}. Score {row.get('score', 0)}, "
                        f"{row.get('answer_count', 0)} answers. {_clean(row.get('body_markdown') or '')}",
                        "stack_exchange"))
    return out


def hacker_news(question: str, most: int, seconds: float) -> list:
    """Intention: Hacker News — where a thing was argued about, and by whom."""
    url = ("https://hn.algolia.com/api/v1/search?hitsPerPage=%d&query=%s"
           % (most, urllib.parse.quote(question)))
    out = []
    for row in (_json(url, seconds).get("hits") or [])[:most]:
        out.append(_row(row.get("url") or f"https://news.ycombinator.com/item?id={row.get('objectID')}",
                        row.get("title"),
                        f"{row.get('title', '')}. {row.get('story_text') or ''} "
                        f"{row.get('points', 0)} points, {row.get('num_comments', 0)} comments.",
                        "hacker_news"))
    return out


def wikibooks(question: str, most: int, seconds: float) -> list:
    """Intention: Wikibooks — how a subject is taught, step by step."""
    params = {"action": "query", "generator": "search", "gsrsearch": question,
              "gsrlimit": most, "prop": "extracts", "exintro": 1, "explaintext": 1,
              "inprop": "url", "format": "json"}
    url = "https://en.wikibooks.org/w/api.php?" + urllib.parse.urlencode(params)
    pages = ((_json(url, seconds).get("query") or {}).get("pages") or {}).values()
    return [_row(f"https://en.wikibooks.org/?curid={p.get('pageid')}", p.get("title"),
                 p.get("extract"), "wikibooks") for p in list(pages)[:most]]


def rfcs(question: str, most: int, seconds: float) -> list:
    """Intention: the RFC index — where the protocols of the machine's own world are written."""
    url = ("https://www.rfc-editor.org/search/rfc_search_detail.php?title=%s&pubstatus%%5B%%5D=Any&pub_date_type=any"
           % urllib.parse.quote(question))
    body = _read(url, seconds).decode("utf-8", "replace")
    out, at = [], 0
    while len(out) < most:
        mark = body.find("/info/rfc", at)
        if mark < 0:
            break
        end = body.find('"', mark)
        name = body[mark + len("/info/"):end]
        at = end
        if name and name.startswith("rfc"):
            out.append(_row("https://www.rfc-editor.org/info/" + name, name.upper(),
                            f"{name.upper()} matched a search for {question}.", "rfc"))
    return out


# Intention: the order is the order a claim should be believed in — the
# literature first, then reference works, then what practitioners said.
PLACES: tuple = (
    ("openalex", openalex),
    ("semantic_scholar", semantic_scholar),
    ("europe_pmc", europe_pmc),
    ("doaj", doaj),
    ("zenodo", zenodo),
    ("datacite", datacite),
    ("hal", hal),
    ("plos", plos),
    ("open_library", open_library),
    ("wikibooks", wikibooks),
    ("stack_exchange", stack_exchange),
    ("hacker_news", hacker_news),
    ("rfcs", rfcs),
)


def gather(question: str, most: int = 8, seconds: float = 6.0, places=PLACES) -> list:
    """Ask every place at once, and keep one from each in turn until the budget is spent.

    Intention: SPREAD, NOT SPEED. Taking the first `most` answers would take
    them all from whichever place is quickest, and the look would be one
    source wearing many names. One from each place in turn means a claim is
    stood on by different kinds of source — a paper, a book, a forum — which
    is what makes agreement mean something.
    """
    question = str(question or "").strip()
    if not question or most <= 0:
        return []
    each = max(2, int(most))
    answers: dict = {}
    with ThreadPoolExecutor(max_workers=min(8, len(places))) as pool:
        asked = {pool.submit(place, question, each, seconds): name for name, place in places}
        for done in as_completed(asked, timeout=seconds * 2 + 2):
            name = asked[done]
            try:
                answers[name] = [row for row in (done.result() or [])
                                 if row.get("url") and len(row.get("text", "")) >= LEAST_CHARS]
            except Exception:
                answers[name] = []
    kept, seen, turn = [], set(), 0
    while len(kept) < most:
        added = False
        for name, _ in places:
            rows = answers.get(name) or []
            if turn >= len(rows):
                continue
            row = rows[turn]
            key = str(row.get("url") or "").lower().rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            kept.append(row)
            added = True
            if len(kept) >= most:
                break
        if not added:
            break
        turn += 1
    return kept
