# WARP3/warp2/research/whole_paper.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/whole_paper.py
#  Used by   : warp2/research/papers.py (link_of - the link kept with every paper found);
#              warp2/work/side/whole_papers.py (WholePapers - the fallback fetch inside a turn);
#              warp2/research/fetch_ahead.py (WholePapers.each - the fetching outside the turn); tests.
#  Uses      : pypdf (PdfReader - only when a paper is a PDF); (stdlib) gzip, io, json, tarfile, time, urllib.request.
#  Description:
#    THE WHOLE PAPER, OR A LINK TO IT. `link_of` says where a paper can be read
#    whole (an arXiv paper's PDF; a DOI's own page), so a paper that is not kept
#    whole always says where it is. `source_text` is how a whole paper is kept
#    small: an arXiv paper is asked for as its SOURCE (the words the authors
#    wrote - TeX, its lists of references - packed by arXiv), not as its PDF.
#    The source is text, so it is kept the way the warp keeps text; a PDF is
#    pictures of pages already packed tight, and this machine has nothing that
#    reads one. A paper arXiv has only as a PDF is left as its link. WholePapers
#    fetches a list of papers inside the turn's time, never asking arXiv more
#    often than it allows, and hands back each one's text or why there is none.
#    BUILD_LOG 1900d (Andrew 2026-11-19 18:03: "then lets get a pdf reader in
#    there"): a paper with no source is read from its PDF (`pdf_text`, by
#    pypdf); a paper that is not arXiv's is looked up at Crossref for a link to
#    its PDF and read from that when the link gives one. BUILD_LOG 1930o
#    (18:13: "lets get all the things not in there in there"): such a paper is
#    also looked up at OpenAlex (no key, nothing of the user's sent) for an
#    open copy - an arXiv copy is taken as its source, any other as its PDF;
#    every place found is tried in turn. A paper no place gives is settled as
#    its link; one whose place did not answer is left to be tried again. The
#    file of a source that begins the paper comes first, the rest by name.
#  User intention (Andrew, 2026-11-19 17:23): "Let's change the system to where if it doesn't keep the
#    whole paper it keeps a link to it. With the ratios we have been getting
#    on text data we should be able to handle keeping the whole paper now. We
#    just have to be smart about how we keep it." BUILD_LOG 1800p.
# ============================================================================
"""Where a paper can be read whole, and a paper's whole text fetched as its source."""
from __future__ import annotations

import gzip
import io
import json
import tarfile
import time
import urllib.request

ARXIV_ABS, ARXIV_PDF, ARXIV_SOURCE = "arxiv.org/abs/", "https://arxiv.org/pdf/", "https://arxiv.org/e-print/"
DOI_PAGE = "https://doi.org/"
CROSSREF = "https://api.crossref.org/works/"
OPENALEX = "https://api.openalex.org/works/doi:"
BEGINS = b"\\documentclass"
PDF_TYPE = "application/pdf"
FROM_SOURCE, FROM_PDF = "its source text", "the text of its PDF"
# Intention: arXiv asks for no more than one request every three seconds (the same spacing papers.py keeps).
ARXIV_SPACING = 3.0  # fault: ok arXiv's own stated rule for automated requests
# Intention: the files of a paper's source that are its words (the rest are pictures and styles).
WORDS = (".tex", ".bbl", ".txt", ".md")
GZIP_MARK, PDF_MARK = b"\x1f\x8b", b"%PDF"
BLOCK = 1 << 16  # fault: ok a pace of reading from the network; what is read is the same


def arxiv_id(url: str) -> str:
    """Intention: an arXiv paper's own id from its link (nothing when the link is not arXiv's)."""
    for head in (ARXIV_ABS, "arxiv.org/pdf/"):
        if head in url:
            return url.split(head, 1)[1].strip("/")
    return ""


def link_of(url: str, doi: str = "") -> str:
    """Intention: where the whole paper can be read - its PDF at arXiv, else its DOI's page, else its own link."""
    if arxiv_id(url):
        return ARXIV_PDF + arxiv_id(url)
    return DOI_PAGE + doi if doi else url


def source_text(raw: bytes):
    """Intention: the words of a paper from what arXiv sends as its source - a packed folder of files, one packed
    file, or plain text; None when it is a PDF or holds no words."""
    if raw[:len(PDF_MARK)] == PDF_MARK:
        return None
    if raw[:len(GZIP_MARK)] == GZIP_MARK:
        raw = gzip.decompress(raw)
    if raw[:len(PDF_MARK)] == PDF_MARK:
        return None
    try:
        with tarfile.open(fileobj=io.BytesIO(raw)) as packed:
            parts = [(m.name, packed.extractfile(m).read()) for m in packed.getmembers()
                     if m.isfile() and m.name.lower().endswith(WORDS)]
    except tarfile.ReadError:  # fault: ok not a packed folder: the bytes are the one file of the paper
        parts = [("paper.tex", raw)]
    # Intention (1930o): the file that begins the paper first, then the rest by name.
    parts = sorted(parts, key=lambda part: (BEGINS not in part[1], part[0]))
    text = "\n".join(f"%%%% file: {name}\n{body.decode('utf-8', errors='replace')}" for name, body in parts)
    return text if text.strip() else None


def pdf_text(raw: bytes):
    """Intention (1900d): the words of a PDF, page after page with each page marked; None when the bytes are not a
    PDF or no words can be read from it (a paper that is only pictures of its pages)."""
    if raw[:len(PDF_MARK)] != PDF_MARK:
        return None
    from pypdf import PdfReader
    pages = [page.extract_text() or "" for page in PdfReader(io.BytesIO(raw)).pages]
    text = "\n".join(f"%%%% page: {at}\n{words}" for at, words in enumerate(pages, 1) if words.strip())
    return text if text.strip() else None


def doi_of(url: str, doi: str = "") -> str:
    """Intention: a paper's DOI - the one it says, else the one its doi.org link carries."""
    return doi or (url.split("doi.org/", 1)[1] if "doi.org/" in url else "")


def pdf_links(found: bytes) -> list:
    """Intention: the links Crossref gives to a paper's PDF, from what it answers about the paper."""
    links = json.loads(found.decode("utf-8")).get("message", {}).get("link") or []
    return [str(link["URL"]) for link in links if link.get("content-type") == PDF_TYPE and link.get("URL")]


def open_copies(found: bytes) -> list:
    """Intention (1930o): the open copies OpenAlex knows of a paper, best first - an arXiv copy as its abs link (it
    is then taken as source text), any other as the link to its PDF."""
    work = json.loads(found.decode("utf-8"))
    places = [work.get("best_oa_location") or {}] + list(work.get("locations") or [])
    links = []
    for place in places:
        for link in (place.get("landing_page_url"), place.get("pdf_url")):
            if link and arxiv_id(str(link)):
                links.append("https://" + ARXIV_ABS + arxiv_id(str(link)))
            elif link and link == place.get("pdf_url"):
                links.append(str(link))
    links.append(str((work.get("open_access") or {}).get("oa_url") or ""))
    return [link for at, link in enumerate(links) if link and link not in links[:at]]


class NotNow(Exception):
    """Intention (1930o): a place did not answer this time (the network, a busy server) - the paper is not settled;
    it is tried again on a later turn."""


def fetch(url: str, until: float) -> bytes:
    """Intention: everything at a link, read a block at a time; given up (TimeoutError) when the turn's time ends."""
    request = urllib.request.Request(url, headers={"User-Agent": "WARP3-Researcher/2.0"})
    blocks = []
    with urllib.request.urlopen(request, timeout=max(until - time.monotonic(), ARXIV_SPACING)) as response:
        while True:
            block = response.read(BLOCK)
            if not block:
                return b"".join(blocks)
            blocks.append(block)
            if time.monotonic() > until:
                raise TimeoutError(f"{url} was not all read inside the turn")


class WholePapers:
    """Intention: one turn's fetching, as plain values (each paper's link and DOI, the seconds it has) so it crosses
    into a spawned child; `get` is how a link is fetched (the network, unless a test gives its own)."""

    def __init__(self, papers: list, seconds: float, get=fetch) -> None:
        """Intention: the papers to fetch this turn, in order - (link, DOI) each - and the time for it."""
        self.papers, self.seconds, self.get = [tuple(paper) for paper in papers], float(seconds), get
        self.asked = 0

    def _get(self, url: str, until: float) -> bytes:
        """Intention: one request, never sooner after the last than the spacing arXiv asks (kept for every place)."""
        if self.asked:
            time.sleep(min(ARXIV_SPACING, max(until - time.monotonic(), 0.0)))
        self.asked += 1
        return self.get(url, until)

    def _try(self, link: str, until: float):
        """Intention: one place tried - (text, how) when it gives the paper, None when it does not; a place that
        cannot be reached at all is passed over (the next place may still give it)."""
        try:
            if arxiv_id(link):
                text = source_text(self._get(ARXIV_SOURCE + arxiv_id(link), until))
                if text:
                    return text, FROM_SOURCE
                link = ARXIV_PDF + arxiv_id(link)
            text = pdf_text(self._get(link, until))
        except TimeoutError:
            raise
        except Exception:  # fault: ok this place refused or gave something unreadable; the next place is tried
            return None
        return (text, FROM_PDF) if text else None

    def _places(self, url: str, doi: str, until: float) -> list:
        """Intention: every place the whole paper might be read, best first - arXiv itself for an arXiv paper; else
        the PDF links Crossref gives, then the open copies OpenAlex knows. A catalogue that does not answer is
        NotNow: the paper is tried again later, not settled."""
        if arxiv_id(url):
            return [url]
        if not doi_of(url, doi):
            return []
        places = []
        for catalogue, read in ((CROSSREF, pdf_links), (OPENALEX, open_copies)):
            try:
                places += read(self._get(catalogue + doi_of(url, doi), until))
            except TimeoutError:
                raise
            except OSError as exc:
                if getattr(exc, "code", None) == 404:  # fault: ok the catalogue's own answer for "no such paper here"
                    continue
                raise NotNow(f"{catalogue} did not answer: {type(exc).__name__}") from exc
        return [link for at, link in enumerate(places) if link not in places[:at]]

    def _whole(self, url: str, doi: str, until: float) -> tuple:
        """Intention: (the paper's whole text, how it was got) from the first place that gives it; (None, why not)
        when no place does."""
        places = self._places(url, doi, until)
        for link in places:
            got = self._try(link, until)
            if got:
                return got
        if not places:
            return None, "no open copy of it is known (Crossref, OpenAlex)" if doi_of(url, doi) else "it has no DOI to look a copy up by"
        return None, f"none of the {len(places)} places it might be read gave words that can be read"

    def each(self, until: float):
        """Intention (BUILD_LOG 2505): each paper's answer AS IT COMES, one at a time, so a reader can keep that
        answer before the next paper is asked for - which is what lets the fetching live outside a turn (the
        spacing between requests is kept across the whole walk, because it is one WholePapers doing all of them).
        A paper's answer is {url, text, how} when a place gave it, {url, why} when none did, and {url, later} when
        a place did not answer and it should be tried again. The walk ends when the time is up; papers it did not
        reach are simply not yielded, and are the next walk's work."""
        for url, doi in self.papers:
            if time.monotonic() >= until:
                return
            try:
                text, how = self._whole(url, doi, until)
            except TimeoutError:
                return
            except NotNow as later:
                yield {"url": url, "later": str(later)}
                continue
            if text:
                yield {"url": url, "text": text, "how": how}
            else:
                yield {"url": url, "why": how}

    def __call__(self) -> dict:
        """Intention: each paper's whole text and how it was got, or why there is none -
        {"papers": [{url, text, how | why | later}]} (`later`: a place did not answer; try again); papers the
        time did not reach are left out, for a later turn. The walk itself is `each`."""
        return {"papers": list(self.each(time.monotonic() + self.seconds))}
