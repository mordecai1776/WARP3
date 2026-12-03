# WARP3/warp2/research/tests/test_a_paper_is_kept_whole_or_says_where_it_is.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_a_paper_is_kept_whole_or_says_where_it_is.py
#  Used by   : pytest.
#  Uses      : warp2/research/whole_paper.py, warp2/work/side/{whole_papers,turns}.py, warp2/store/store.py,
#              warp2/app/parts/library_reads.py (the whole text is what the Library shows); (stdlib) gzip, io, tarfile.
#  Description:
#    Links for arXiv and DOI papers; a packed source folder, a packed single
#    file and a PDF read as they should be; a turn (the network stood in for)
#    gives every paper its link, keeps an arXiv paper whole in the evidence,
#    leaves a PDF-only one and a DOI one as links with the reason, does not
#    fetch a settled paper again, and the Library shows the whole text.
#  User intention (Andrew, 2026-11-19 17:23): "Let's change the system to where if it doesn't keep the
#    whole paper it keeps a link to it. With the ratios we have been getting
#    on text data we should be able to handle keeping the whole paper now. We
#    just have to be smart about how we keep it." BUILD_LOG 1800p.
# ============================================================================
"""A paper is kept whole as its source text, or says where the whole of it is."""
from __future__ import annotations

import gzip
import io
import tarfile
from types import SimpleNamespace

from warp2.research.whole_paper import WholePapers, link_of, open_copies, pdf_links, pdf_text, source_text
from warp2.store.store import Store, store_home
from warp2.work.side.whole_papers import DIGEST, KEPT, LINK, STATE, WholePapersStep

TEX = (b"\\documentclass{article}\\begin{document} % a note to the typesetter\n\\section{Introduction}\nThe whole paper, every section of it.\n"
       b"\\subsection{Why}\nBecause.\n\\section*{Method}\nWe \\emph{kept} it small.\n\\end{document}\n")


def _packed() -> bytes:
    """Intention: a paper's source as arXiv sends it - a packed folder with its words and a picture."""
    held = io.BytesIO()
    with tarfile.open(fileobj=held, mode="w") as folder:
        for name, body in (("main.tex", TEX), ("fig1.png", b"\x89PNG not words"), ("refs.bbl", b"\\bibitem{a} A. Author.")):
            info = tarfile.TarInfo(name)
            info.size = len(body)
            folder.addfile(info, io.BytesIO(body))
    return gzip.compress(held.getvalue())


def _pdf() -> bytes:
    """Intention: a real PDF of two pages with words on them, made here."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    for words in ("words on page one", "words on page two"):
        page = writer.add_blank_page(width=300, height=200)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 100 Td ({words}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    held = io.BytesIO()
    writer.write(held)
    return held.getvalue()


def _every_name(folder) -> list:
    """Intention: every name a Library folder holds, however deep its nest of cuts goes - the Library nests a
    thing's name by its own marks (`:`, `/`, `#`), so the names of one kind are spread through the tree."""
    found = list(folder.get("names") or [])
    for kid in (folder.get("kids") or {}).values():
        found += _every_name(kid)
    return found

def test_a_pdf_is_read_page_by_page_and_crossref_s_links_are_found():
    text = pdf_text(_pdf())
    assert "%%%% page: 1" in text and "words on page one" in text and "words on page two" in text
    assert pdf_text(b"not a pdf") is None
    found = b'{"message": {"link": [{"URL": "https://a/x.xml", "content-type": "text/xml"}, {"URL": "https://a/x.pdf", "content-type": "application/pdf"}]}}'
    assert pdf_links(found) == ["https://a/x.pdf"] and pdf_links(b'{"message": {}}') == []


def test_links_and_what_a_source_holds():
    assert link_of("https://arxiv.org/abs/0704.1844v2") == "https://arxiv.org/pdf/0704.1844v2"
    assert link_of("https://doi.org/10.1/x", "10.1/x") == "https://doi.org/10.1/x" and link_of("https://a.b/c") == "https://a.b/c"
    text = source_text(_packed())
    assert "%%%% file: main.tex" in text and "every section of it" in text and "bibitem" in text and "PNG" not in text
    assert "every section" in source_text(gzip.compress(TEX)) and source_text(b"%PDF-1.4 ...") is None
    assert source_text(gzip.compress(b"%PDF-1.4 ...")) is None


def test_a_turn_links_every_paper_and_keeps_the_arxiv_ones_whole(tmp_path, monkeypatch):
    state = tmp_path / "state"
    store = Store(store_home(state))
    told, asked = [], []
    try:
        whole, pdf_only, doi = "https://arxiv.org/abs/1111.00001v1", "https://arxiv.org/abs/2222.00002v1", "https://doi.org/10.1/x"
        for paper in (whole, pdf_only, doi):
            store.assert_fact(paper, "has", attr="content_scope", value="abstract")
        store.assert_fact(doi, "has", attr="doi", value="10.1/x")

        def get(url: str, until: float) -> bytes:
            """Intention: the network stood in for - one paper has a source, one only a PDF of two pages, and the
            DOI paper has a PDF Crossref links to."""
            asked.append(url)
            if "api.crossref.org" in url:
                return b'{"message": {"link": [{"URL": "https://pub.example/x.pdf", "content-type": "application/pdf"}]}}'
            if "api.openalex.org" in url:
                return b'{"best_oa_location": {"pdf_url": "https://pub.example/x.pdf"}}'
            return _packed() if "1111.00001" in url else _pdf()

        monkeypatch.setattr("warp2.research.whole_paper.ARXIV_SPACING", 0.0)
        step = WholePapersStep(SimpleNamespace(state=state, root=tmp_path, loop=SimpleNamespace(store=store), tell=told.append))
        papers = step.waiting()
        assert papers == [(whole, ""), (pdf_only, ""), (doi, "10.1/x")] and dict(store.attributed(LINK))[doi] == "https://doi.org/10.1/x"
        step.after_child(WholePapers(papers, 30.0, get)())
        states = dict(store.attributed(STATE))
        assert states[whole] == KEPT and states[pdf_only] == states[doi] == "kept whole as the text of its PDF"
        assert "words on page two" in store.evidence.text(dict(store.attributed(DIGEST))[doi])
        assert "every section of it" in store.evidence.text(dict(store.attributed(DIGEST))[whole])
        assert asked == ["https://arxiv.org/e-print/1111.00001v1", "https://arxiv.org/e-print/2222.00002v1",
                         "https://arxiv.org/pdf/2222.00002v1", "https://api.crossref.org/works/10.1/x",
                         "https://api.openalex.org/works/doi:10.1/x", "https://pub.example/x.pdf"]
        assert "3 kept whole" in told[0] and step.waiting() == [] and step.child() is None
    finally:
        store.close()
    from warp2.app.parts import library_reads
    read = dict(library_reads.thing(state, whole)["facts"])
    assert "every section of it" in read["whole in full"] and read[LINK] == "https://arxiv.org/pdf/1111.00001v1"
    from warp2.work.side import turns
    assert WholePapersStep in turns.ORDER
    # Intention (2026-12-01): the Library's door changed on 2026-11-21 - its folders are read when they are OPENED
    # (top/inside), so there is no `things` to ask any more. The same question, asked the way it is asked now.
    held = _every_name(library_reads.inside(state, ("kind", "paper_section")))
    assert sorted(s for s in held if s.startswith(whole)) == [f"{whole}#part-{n}" for n in (1, 2, 3)] and read["whole_parts"] == "3"
    assert f"{pdf_only}#part-1" in held   # a paper read from its PDF is one part
    part = dict(library_reads.thing(state, f"{whole}#part-3")["facts"])
    assert part["title"] == "Method" and "kept" in part["body in full"] and part["derives"] == whole and part["place"] == "3 of 3"
    whole_read = library_reads.thing(state, whole)
    assert "\\emph" in library_reads.as_text(whole, whole_read) and "\\emph" not in library_reads.as_text(whole, whole_read, "plain")


def test_a_kept_paper_is_given_in_the_form_asked_for():
    import pytest
    from warp2.research.paper_forms import FORMS, as_form, sections
    text = source_text(gzip.compress(TEX))
    assert [title for title, _body in sections(text)] == ["front matter", "Introduction", "Method"]
    assert as_form(text, "source") == text and as_form(text, "outline") == "Introduction\n  Why\nMethod"
    words = as_form(text, "plain")
    assert "We kept it small." in words and "typesetter" not in words and "\\" not in words
    assert "== Method ==\nWe kept it small." in as_form(text, "parts") and set(FORMS) == {"source", "plain", "outline", "parts"}
    with pytest.raises(ValueError):
        as_form(text, "song")


def test_open_copies_are_found_and_a_place_that_does_not_answer_is_tried_again(tmp_path, monkeypatch):
    found = (b'{"best_oa_location": {"landing_page_url": "https://arxiv.org/abs/3333.00003", "pdf_url": "https://arxiv.org/pdf/3333.00003"},'
             b' "locations": [{"pdf_url": "https://repo.example/y.pdf"}], "open_access": {"oa_url": "https://repo.example/y.pdf"}}')
    assert open_copies(found) == ["https://arxiv.org/abs/3333.00003", "https://repo.example/y.pdf"] and open_copies(b"{}") == []
    monkeypatch.setattr("warp2.research.whole_paper.ARXIV_SPACING", 0.0)
    down = {"now": True}

    def get(url: str, until: float) -> bytes:
        """Intention: Crossref knows no PDF; OpenAlex is down the first time, then knows an arXiv copy."""
        if "api.crossref.org" in url:
            return b'{"message": {}}'
        if "api.openalex.org" in url:
            if down["now"]:
                raise OSError("the network is down")
            return found
        return _packed() if "e-print/3333.00003" in url else b"nothing"

    paper = [("https://doi.org/10.9/z", "10.9/z")]
    first = WholePapers(paper, 30.0, get)()["papers"][0]
    assert "later" in first and "text" not in first
    down["now"] = False
    second = WholePapers(paper, 30.0, get)()["papers"][0]
    assert second["how"] == "its source text" and "every section of it" in second["text"]
    assert second["text"].index("main.tex") < second["text"].index("refs.bbl")   # the file that begins the paper first
    state = tmp_path / "state"
    store = Store(store_home(state))
    try:
        store.assert_fact(paper[0][0], "has", attr="content_scope", value="abstract")
        step = WholePapersStep(SimpleNamespace(state=state, root=tmp_path, loop=SimpleNamespace(store=store), tell=print))
        step.after_child({"papers": [first]})
        assert dict(store.attributed("whole_tried")) == {paper[0][0]: "1"} and dict(store.attributed(STATE)) == {}
        assert step.waiting() == [(paper[0][0], "")]   # not settled: it waits to be tried again
    finally:
        store.close()
