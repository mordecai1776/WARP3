# WARP2/warp2/research/tests/test_sources.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/tests/test_sources.py
#  Used by   : pytest.
#  Uses      : warp2/research/sources.py (gather, PLACES).
#  Description:
#    #124 — a look goes to many places at once: the budget is spread one
#    answer per place in turn rather than filled by whichever answered first,
#    a place that fails is skipped without taking the others down, and a
#    record with no text is not evidence.
#  User intention (Andrew, 2026-09-20): "The internet research should include
#    academic sources and as many other sources as we can stuff in there."
# ============================================================================
from __future__ import annotations

from warp2.research import sources


def _place(name: str, count: int = 3, chars: int = 200):
    """Intention: a place that answers, stood in for — the tree is tested with no network."""
    def answer(question, most, seconds):
        return [{"url": f"https://{name}.example/{i}", "title": f"{name} {i}",
                 "text": "x" * chars, "source": name} for i in range(count)]
    return (name, answer)


def _broken(name: str):
    def answer(question, most, seconds):
        raise OSError("blocked")
    return (name, answer)


def test_every_place_is_asked_and_the_budget_is_spread_across_them():
    """Intention: eight answers from four places is two each, not eight from one."""
    places = (_place("one"), _place("two"), _place("three"), _place("four"))
    kept = sources.gather("anything", most=8, seconds=1.0, places=places)
    assert len(kept) == 8
    from collections import Counter
    spread = Counter(row["source"] for row in kept)
    assert set(spread) == {"one", "two", "three", "four"}
    assert max(spread.values()) - min(spread.values()) <= 1


def test_a_place_that_fails_is_skipped_and_the_rest_stand():
    """Intention: one blocked place must not take a look down."""
    places = (_broken("dead"), _place("alive", count=2))
    kept = sources.gather("anything", most=4, seconds=1.0, places=places)
    assert [row["source"] for row in kept] == ["alive", "alive"]


def test_a_record_with_no_words_is_not_evidence():
    """Intention: a title is not a source."""
    places = (_place("thin", count=2, chars=5), _place("full", count=1))
    kept = sources.gather("anything", most=4, seconds=1.0, places=places)
    assert [row["source"] for row in kept] == ["full"]


def test_the_places_are_many_and_the_literature_comes_first():
    """Intention: as many as can be stuffed in, academic first."""
    names = [name for name, _ in sources.PLACES]
    assert len(names) >= 12
    assert names[:4] == ["openalex", "semantic_scholar", "europe_pmc", "doaj"]
