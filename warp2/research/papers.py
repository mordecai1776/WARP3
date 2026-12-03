# WARP3/warp2/research/papers.py
# Pathway   : WARP3/warp2/research/papers.py
# Used by   : warp2/research/look.py.
# Uses      : public Crossref and arXiv APIs, Python standard library; warp2/research/whole_paper.py (link_of).
# Description: Bounded academic abstract retrieval with citation provenance.
# User intention: Include academic research and papers in the running warp.
from __future__ import annotations

import html
import json
import itertools
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from warp2.record.swallowed import noted
from warp2.research.whole_paper import link_of

_LOCK = threading.Lock()
_LAST_ARXIV = 0.0
FIELDS = ("title", "authors", "published", "doi", "venue", "provider",
          "source_type", "content_scope", "review_status", "retrieved_at", "whole_link")


def _read(url, timeout):
    """Read a bounded provider response."""
    # Intention: external providers cannot supply unbounded response bodies.
    request = urllib.request.Request(url, headers={"User-Agent": "WARP3-Researcher/2.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read(2 * 1024 * 1024 + 1)
    if len(body) > 2 * 1024 * 1024:
        raise ValueError("research response exceeds budget")
    return body


def academic_fetcher(query: str, max_results: int = 3, timeout: float = 3.0) -> list:
    """Retrieve abstracts, never imply that full papers or peer review were verified.

    Intention: provider failures are isolated; title-only records do not count as evidence.
    """
    from warp2.util import now_iso
    global _LAST_ARXIV
    limit = min(5, max(0, int(max_results)))
    if not query.strip() or not limit:
        return []
    results = []
    params = urllib.parse.urlencode({"query.bibliographic": query, "rows": limit * 2,
                                    "filter": "has-abstract:true"})
    try:
        data = json.loads(_read("https://api.crossref.org/works?" + params, timeout))
        for item in data.get("message", {}).get("items", []):
            if item.get("type") not in {"journal-article", "proceedings-article", "posted-content"}:
                continue
            abstract = html.unescape(re.sub(r"<[^>]+>", " ", item.get("abstract") or ""))
            doi = str(item.get("DOI") or "").strip().lower()
            if not doi or not abstract.strip():
                continue
            results.append({"url": "https://doi.org/" + doi, "text": " ".join(abstract.split()),
                            "title": " ".join(item.get("title") or []), "doi": doi,
                            "authors": "; ".join(" ".join(filter(None, [a.get("given"), a.get("family")]))
                                                 for a in item.get("author", [])),
                            "published": "-".join(map(str, (item.get("published", {}).get("date-parts") or [[]])[0])),
                            "venue": "; ".join(item.get("container-title") or []),
                            "provider": "crossref", "source_type": item["type"],
                            "content_scope": "abstract", "review_status": "unverified",
                            "retrieved_at": now_iso(),
                            # Intention (BUILD_LOG 1800p): a paper not kept whole says where the whole of it is.
                            "whole_link": link_of("https://doi.org/" + doi, doi)})
    except Exception as exc:
        noted("warp2/research/papers.py:academic_fetcher", exc)
    # Intention: respect arXiv's three-second request spacing without delaying the loop.
    with _LOCK:
        permitted = time.monotonic() - _LAST_ARXIV >= 3.0
        if permitted:
            _LAST_ARXIV = time.monotonic()
    arxiv_results = []
    if permitted:
        params = urllib.parse.urlencode({"search_query": " AND ".join(
            'all:"' + word + '"' for word in re.findall(r"\w+", query)[:16]),
            "max_results": limit, "sortBy": "relevance"})
        try:
            root = ET.fromstring(_read("https://export.arxiv.org/api/query?" + params, timeout))
            ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
            for entry in root.findall("a:entry", ns):
                def value(tag):
                    """Intention: one arXiv field of this entry as plain text with its spaces squeezed, or empty
                    if missing.
                    """
                    return " ".join(entry.findtext(tag, default="", namespaces=ns).split())
                url = value("a:id").replace("http://", "https://", 1)
                if not url.startswith("https://arxiv.org/abs/") or not value("a:summary"):
                    continue
                arxiv_results.append({"url": url, "text": value("a:summary"),
                    "title": value("a:title"), "authors": "; ".join(
                        a.findtext("a:name", default="", namespaces=ns) for a in entry.findall("a:author", ns)),
                    "published": value("a:published"), "doi": value("x:doi").lower(),
                    "venue": value("x:journal_ref"), "provider": "arxiv",
                    "source_type": "preprint", "content_scope": "abstract",
                    "review_status": "unverified", "retrieved_at": now_iso(),
                    "whole_link": link_of(url)})
        except Exception as exc:
            noted("warp2/research/papers.py:academic_fetcher", exc)
    # Interleave providers without reversing their relevance order.
    return [source for pair in itertools.zip_longest(arxiv_results, results)
            for source in pair if source is not None]
