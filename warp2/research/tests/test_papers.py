# WARP3/warp2/research/tests/test_papers.py
# Pathway   : WARP3/warp2/research/tests/test_papers.py
# Used by   : pytest.
# Uses      : academic providers, research pipeline, temporary store.
# Description: Provider failure, metadata and budget regression coverage.
# User intention: Academic research must contribute traceable evidence.
import json
from warp2.research import papers, look
from warp2.research.tests.test_kg_research_expansion import _env


def test_crossref_survives_arxiv_failure(monkeypatch):
    # Intention: a failed provider cannot discard the other's evidence.
    monkeypatch.setattr(papers, '_LAST_ARXIV', 0)
    def read(url, timeout):
        if 'arxiv' in url:
            raise TimeoutError()
        return json.dumps({'message': {'items': [{'DOI': '10.123/ABC',
            'type': 'journal-article', 'title': ['A paper'],
            'abstract': '<jats:p>' + 'Academic evidence. ' * 40 + '</jats:p>',
            'author': [{'given': 'A', 'family': 'Researcher'}],
            'published': {'date-parts': [[2026, 9]]}}]}}).encode()
    monkeypatch.setattr(papers, '_read', read)
    result = papers.academic_fetcher('spatial transformer')
    assert len(result) == 1
    assert result[0]['doi'] == '10.123/abc'
    assert '<' not in result[0]['text']
    assert result[0]['review_status'] == 'unverified'


def test_arxiv_survives_crossref_failure(monkeypatch):
    # Intention: Atom namespaces and preprint labels survive real provider shapes.
    monkeypatch.setattr(papers, '_LAST_ARXIV', 0)
    def read(url, timeout):
        if 'crossref' in url:
            raise TimeoutError()
        return b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1234.56789</id><title>Paper</title><summary>Research abstract.</summary><author><name>Author</name></author></entry></feed>'
    monkeypatch.setattr(papers, '_read', read)
    result = papers.academic_fetcher('attention')
    assert result[0]['source_type'] == 'preprint'
    assert result[0]['authors'] == 'Author'
    assert result[0]['url'].startswith('https://')


def test_duplicates_thin_sources_and_limit(monkeypatch):
    # Intention: duplicate DOIs and thin sources cannot consume the evidence budget.
    # Intention (#124): the other places are stood down here, so this test is
    # about the budget and not about the network.
    from warp2.research import sources
    paper = {'url': 'https://doi.org/10.1/x', 'doi': '10.1/x', 'text': 'Evidence. ' * 60}
    monkeypatch.setattr(papers, 'academic_fetcher', lambda *a: [dict(paper, text='thin'), paper, paper])
    monkeypatch.setattr(sources, 'gather', lambda *a, **k: [])
    monkeypatch.setattr(look, '_wikipedia_fetcher', lambda *a: [{'url': 'https://example.org/context', 'text': 'Context. ' * 60}])
    assert len(look.web_fetcher('attention', 3)) == 2
    assert len(look.web_fetcher('attention', 1)) == 1
    assert look.web_fetcher('attention', 0) == []


def test_citation_metadata_is_stored(tmp_path):
    # Intention: abstracts retain their scope and authors through the KG write path.
    source = {'url': 'https://doi.org/10.123/example', 'text': 'Attention is a mechanism for selecting relevant information. ' * 12,
              'title': 'Attention paper', 'authors': 'A Researcher', 'provider': 'crossref',
              'content_scope': 'abstract', 'review_status': 'unverified'}
    store, _, needs, _, researcher, _ = _env(tmp_path, fetch=lambda q: [source])
    need = needs.raise_need('attention', 'what is attention and how does it work')['need']
    assert researcher.about(need)['found']
    for field in ('title', 'authors', 'content_scope', 'review_status'):
        assert store.current(subject=source['url'], attr=field)[0]['value'] == source[field]


def test_frontier_respects_budget(tmp_path):
    # Intention: every raised question counts toward the per-pass limit.
    from warp2.store.projects import Projects
    store, _, needs, _, _, wonder = _env(tmp_path)
    projects = Projects(store, tmp_path)
    projects.open('example', 'research example')
    for i in range(5):
        projects.add_area('example', 'area ' + str(i), 'learn methods')
    result = wonder.frontier_wonder(projects, limit=1)
    assert result['count'] == 1
    assert len(needs.open_needs()) == 1
