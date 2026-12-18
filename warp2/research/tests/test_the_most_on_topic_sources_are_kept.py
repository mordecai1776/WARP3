# WARP3/warp2/research/tests/test_the_most_on_topic_sources_are_kept.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_the_most_on_topic_sources_are_kept.py
#  Used by   : pytest.
#  Uses      : warp2/research/{need,look}.py, warp2/store/store.py,
#              warp2/record/evidence.py.
#  Description:
#    A look asks for more than it keeps and keeps the sources most about its
#    question; the asking words of a common-problem question are not searched.
#  User intention (Andrew):
#    "it should be allowed to and want to do research that just fills out the
#    kg in a significant way that gains knowledge". Measured 2026-10-31..11-01:
#    the first three back were kept whatever they were about.
# ============================================================================
from __future__ import annotations

from warp2.record.evidence import Evidence
from warp2.research import look as look_mod
from warp2.research.look import Look, extract_search_query
from warp2.research.need import Needs
from warp2.store.store import Store


def _world(tmp_path, fetch):
    store = Store(tmp_path / "state", run="res", view_path=tmp_path / "view.sqlite3")
    return store, Needs(store), Look(store, evidence=Evidence(tmp_path / "evidence"), fetch=fetch)


def test_the_most_on_topic_sources_are_kept_first(tmp_path):
    """Intention: off-topic pages came first and were kept; now the on-topic ones are."""
    asked_for = []

    def fetch(question, max_results=3):
        asked_for.append(max_results)
        off = [{"url": f"https://off.example/{i}", "title": "Importing food",
                "text": "Saudi food import permits and licences. " * 20} for i in range(6)]
        on = [{"url": f"https://on.example/{i}", "title": "Retrieval augmented ranking",
               "text": "Retrieval augmented ranking of sources. " * 20} for i in range(6)]
        return off + on

    store, needs, look = _world(tmp_path, fetch)
    store.assert_fact("pkg/rank.py", "has", attr="user_intention", value="rank what is found")
    raised = needs.raise_need("pkg/rank.py", "how does retrieval augmented ranking work")
    done = look.about(raised["need"])
    assert asked_for == [int(look_mod.MOST_SOURCES) * 3]
    assert len(done["kept"]) == int(look_mod.MOST_SOURCES)
    assert all(k["url"].startswith("https://on.example/") for k in done["kept"])


def test_a_fetcher_that_takes_only_the_question_still_works(tmp_path):
    """Intention: injected fetchers that take one argument are called as before."""
    page = {"url": "https://a.example/1", "text": "Retrieval as a decision. " * 40}
    store, needs, look = _world(tmp_path, lambda q: [page])
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    raised = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    assert look.about(raised["need"])["found"] is True


def test_the_asking_words_of_a_common_problem_are_not_searched():
    """Intention: "how do you avoid <problem> when doing <work>" searches the problem."""
    q = ("how do you avoid Uses names it never imports or defines when doing the finding "
         "for: what is the usual way to do the test of eye in_flight_capture.py")
    got = extract_search_query(q).lower()
    assert "avoid" not in got and "finding" not in got and "usual" not in got
    assert "imports" in got and "defines" in got
    assert extract_search_query("Where can examples of image text as video be found?") == "image text as video"
