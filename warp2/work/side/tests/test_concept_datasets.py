# WARP2/warp2/work/side/tests/test_concept_datasets.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_concept_datasets.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/concept_datasets.py, warp2/ask/concept_worth.py.
#  Description:
#    The concepts the picture-concept report says have not learned get whole
#    datasets from the dataset generation system, put in as their references:
#    a few a turn, not too often, more pictures each time, and what was asked
#    is kept.
#  User intention (Andrew, 2026-10-28): "wiring the dataset generation system
#    to ... the normal concept pairs"; "go on and do so". BUILD_LOG 863.
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.ask.concept_worth import REPORT
from warp2.work.side.concept_datasets import ASK_EVERY, FIRST, PER_TURN, TIMES, ConceptDatasets


def _measuring(tmp_path, monkeypatch, feed):
    """Intention: the measuring step on stand-ins (no Eye, no network), with the given feed."""
    from warp2.ask import concept_worth, visual
    from warp2.work.side.picture_concepts import PictureConceptsStep
    learning = SimpleNamespace(state=tmp_path, _model=lambda: SimpleNamespace(eye=object()))
    monkeypatch.setattr(visual, "VisualLearning", lambda *a: learning)
    monkeypatch.setattr(concept_worth, "references_of", lambda *a: [{"path": "fixture"}])
    monkeypatch.setattr(concept_worth, "mark_of", lambda *a: "fixture")
    monkeypatch.setattr(concept_worth, "is_current", lambda *a: False)
    monkeypatch.setattr(concept_worth, "refresh", lambda *a: {"measured": 1})
    monkeypatch.setattr(ConceptDatasets, "feed", feed)
    return PictureConceptsStep(SimpleNamespace(root=tmp_path, state=tmp_path)).body()


def test_measuring_the_concepts_does_not_direct_training_datasets(tmp_path, monkeypatch):
    """Intention (Andrew's standing Eye Relay rule): diagnostics cannot select training, even by names alone."""
    calls = []
    def feed(self, *a, **kw):
        """Intention: detect successful training acquisition triggered by a diagnostic result."""
        calls.append(True)
        return [{"concept": "dog", "pictures": 3}]
    said = _measuring(tmp_path, monkeypatch, feed)
    assert said == {"measured": 1}
    assert calls == []


def test_measurement_does_not_depend_on_dataset_service_availability(tmp_path, monkeypatch):
    """Intention: a pure measurement has no dependency on a training dataset service."""
    def broken(self, *a, **kw):
        """Intention: a dataset generation system that cannot be reached."""
        raise OSError("offline")
    said = _measuring(tmp_path, monkeypatch, broken)
    assert said == {"measured": 1}


class _Curator:
    """Intention: a stand-in dataset generation system: one sample per ask, every ingest counted."""

    def __init__(self):
        self.asked, self.ingested = [], []

    def discover_and_create_needed(self, topics, min_samples=15):
        self.asked.append((list(topics), min_samples))
        return [{"train_samples": [{"image_path": "a.png"}], "test_samples": []}]

    def ingest_into_visual_learning(self, samples, subject):
        self.ingested.append((subject, len(samples)))
        return len(samples)


def _report(state, concepts):
    """Intention: a picture-concept report as concept_worth writes it."""
    (state / REPORT).parent.mkdir(parents=True, exist_ok=True)
    (state / REPORT).write_text(json.dumps({"concepts": concepts}), encoding="utf-8")


def test_the_concepts_that_have_not_learned_get_whole_datasets(tmp_path):
    """Intention: those that did not beat chance or are named everywhere, named on more than one picture, most named
    first, PER_TURN a turn; each put in as its references; what was asked kept."""
    _report(tmp_path, {"cat": {"named": 30, "learned": False}, "dog": {"named": 50, "learned": False},
                       "tree": {"named": 40, "learned": True}, "sky": {"named": 9, "learned": True, "everywhere": True},
                       "one": {"named": 1, "learned": False}})
    curator = _Curator()
    datasets = ConceptDatasets(tmp_path, tmp_path, curator=curator)
    assert datasets.weak() == ["dog", "cat", "sky"]
    said = datasets.feed(now=1e9)
    assert [s["concept"] for s in said] == ["dog", "cat"][:PER_TURN]
    assert curator.asked == [(["dog"], FIRST), (["cat"], FIRST)][:PER_TURN]
    assert curator.ingested == [("dog", 1), ("cat", 1)][:PER_TURN]
    kept = json.loads((tmp_path / "reports" / "concept_datasets.json").read_text(encoding="utf-8"))
    assert kept["dog"] == {"times": 1, "at": 1e9, "got": 1}


def test_it_asks_again_only_after_a_while_for_more_and_stops_after_enough_times(tmp_path):
    """Intention: not within ASK_EVERY; each time more pictures; at most TIMES times."""
    _report(tmp_path, {"dog": {"named": 50, "learned": False}})
    curator = _Curator()
    datasets = ConceptDatasets(tmp_path, tmp_path, curator=curator)
    now = 1e9
    datasets.feed(now=now)
    assert datasets.feed(now=now + 60) == [], "asked a minute ago"
    for time in range(1, TIMES + 2):
        datasets.feed(now=now + time * ASK_EVERY)
    assert [m for _, m in curator.asked] == [FIRST * (t + 1) for t in range(TIMES)]


# Intention (BUILD_LOG 868): the concept pairs are fed by their own step, chosen by how few pictures each has —
# never by the measurement's report. These fail on the code before 868 (no thin(), no step, not in the order).
def test_the_thinnest_concepts_are_chosen_by_their_pictures_not_by_a_report(tmp_path):
    """Intention: named on more than one picture, fewest first; a report saying otherwise changes nothing."""
    _report(tmp_path, {"dog": {"named": 50, "learned": False}})
    pictures = [{"tags": ["dog", "cat"]}, {"tags": ["dog", "cat"]}, {"tags": ["dog", "tree"]}, {"tags": ["tree", "one"]}]
    assert ConceptDatasets.thin(pictures) == ["cat", "tree", "dog"]
    curator = _Curator()
    said = ConceptDatasets(tmp_path, tmp_path, curator=curator).feed(now=1e9, names=ConceptDatasets.thin(pictures))
    assert [s["concept"] for s in said] == ["cat", "tree", "dog"][:PER_TURN]


def test_the_concept_datasets_step_feeds_the_pairs_in_the_web_lane(tmp_path, monkeypatch):
    """Intention: its own step, in the side order and the web lane; it reads the pictures, not the report."""
    from warp2.ask import concept_worth, visual
    from warp2.work.lanes import WEB_STEPS
    from warp2.work.side.concept_datasets_step import ConceptDatasetsStep
    from warp2.work.side.turns import ORDER
    assert ConceptDatasetsStep in ORDER and ConceptDatasetsStep.verb in WEB_STEPS
    monkeypatch.setattr(visual, "VisualLearning", lambda *a: object())
    monkeypatch.setattr(concept_worth, "references_of", lambda *a: [{"tags": ["cat"]}, {"tags": ["cat"]}])
    asked = []
    monkeypatch.setattr(ConceptDatasets, "feed", lambda self, now=None, names=None: asked.append(names) or
                        [{"concept": names[0], "pictures": 4}])
    monkeypatch.setattr(ConceptDatasetsStep, "_known", lambda self: None)
    done = ConceptDatasetsStep(SimpleNamespace(root=tmp_path, state=tmp_path)).body()
    assert asked == [["cat"]] and done["fed"] == 1 and done["datasets"][0]["concept"] == "cat"


# Intention (BUILD_LOG 871, Muse-766): the receipt carries the selector's inputs — each concept's count of usable
# pictures and which pictures — so the choice is checked from the receipt. Fails on the code before 871.
def test_the_receipt_carries_the_pictures_each_concept_was_chosen_on(tmp_path, monkeypatch):
    """Intention: count and picture ids per concept, and the selector named, on what the step returns."""
    from warp2.ask import concept_worth, visual
    from warp2.work.side.concept_datasets_step import SELECTOR, ConceptDatasetsStep
    pictures = [{"id": "p1", "tags": ["cat", "dog"]}, {"id": "p2", "tags": ["cat", "dog"]}, {"id": "p3", "tags": ["dog"]}]
    assert ConceptDatasets.inventory(pictures) == {"cat": ["p1", "p2"], "dog": ["p1", "p2", "p3"]}
    monkeypatch.setattr(visual, "VisualLearning", lambda *a: object())
    monkeypatch.setattr(concept_worth, "references_of", lambda *a: pictures)
    monkeypatch.setattr(ConceptDatasets, "feed", lambda self, now=None, names=None:
                        [{"concept": n, "pictures": 3} for n in names[:PER_TURN]])
    done = ConceptDatasetsStep(SimpleNamespace(root=tmp_path, state=tmp_path)).body()
    assert done["selector"] == SELECTOR
    assert done["datasets"][0] == {"concept": "cat", "pictures": 3, "usable_pictures": 2, "named_on": ["p1", "p2"]}
    assert done["datasets"][1]["usable_pictures"] == 3


# Intention (BUILD_LOG 875, Muse-770): the line between inventory and self-test is pinned — what a pair says of
# itself (its scores in the report, its saved checkpoint, a new measurement) never changes which concepts the step
# asks for. The readers' own notes (concept_scores above a quarter on a picture) stay an input: they are inventory.
# A guard on the code as it is (no change made); it fails the day a pair score reaches the selector.
def test_no_pair_score_reaches_the_concepts_the_step_asks_for(tmp_path, monkeypatch):
    """Intention: two opposite reports, pair files present and measuring forbidden: the same concepts asked, in order."""
    from warp2.ask import concept_worth, visual
    from warp2.work.side.concept_datasets_step import ConceptDatasetsStep
    pictures = [{"id": "p1", "tags": ["cat", "dog"]}, {"id": "p2", "tags": ["cat", "dog"], "concept_scores": {"sky": 0.9}},
                {"id": "p3", "tags": ["dog"], "concept_scores": {"sky": 0.8}}]
    pairs = tmp_path / "models" / "eye" / "pairs"
    pairs.mkdir(parents=True)
    (pairs / "cat.pt").write_bytes(b"a pair that says it has learned")

    def forbidden(*a, **k):
        raise AssertionError("the selector measured a pair")
    monkeypatch.setattr(visual, "VisualLearning", lambda *a: object())
    monkeypatch.setattr(concept_worth, "references_of", lambda *a: pictures)
    monkeypatch.setattr(concept_worth, "measure", forbidden)
    monkeypatch.setattr(concept_worth, "refresh", forbidden)
    asked = []
    monkeypatch.setattr(ConceptDatasets, "feed", lambda self, now=None, names=None: asked.append(list(names)) or
                        [{"concept": n, "pictures": 1} for n in names[:PER_TURN]])
    for scores in ({"cat": {"named": 2, "learned": True}, "dog": {"named": 3, "learned": False}},
                   {"cat": {"named": 2, "learned": False, "everywhere": True}, "dog": {"named": 3, "learned": True}}):
        _report(tmp_path, scores)
        ConceptDatasetsStep(SimpleNamespace(root=tmp_path, state=tmp_path)).body()
    assert asked == [["cat", "sky", "dog"], ["cat", "sky", "dog"]]


def test_caption_pieces_are_not_asked_for_as_concepts():
    """Intention (BUILD_LOG 886): thin() was asking for "aa" and "af" (caption pieces) ahead of real concepts; a name
    needs words of letters, one of them three letters or more."""
    assert not ConceptDatasets.a_name("aa") and not ConceptDatasets.a_name("af") and not ConceptDatasets.a_name("4k")
    assert ConceptDatasets.a_name("aged man") and ConceptDatasets.a_name("cat") and ConceptDatasets.a_name("x-ray film")


def test_only_a_concept_the_eye_holds_is_fed_a_dataset(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 932): caption pieces named on pictures ("alike if") are not concepts to feed; with the
    Eye's pair names given, only those are chosen; with none given, nothing is filtered."""
    from warp2.work.side.concept_datasets_step import ConceptDatasetsStep
    from warp2.ask import concept_worth, visual
    refs = [{"tags": ["cat", "alike if"]}, {"tags": ["cat", "alike if"]}, {"tags": ["tree", "alike if"]},
            {"tags": ["tree"]}]
    assert ConceptDatasets.thin(refs) == ["cat", "tree", "alike if"]
    assert ConceptDatasets.thin(refs, known={"cat", "tree"}) == ["cat", "tree"]
    assert ConceptDatasets.thin(refs, known=set()) == ["cat", "tree", "alike if"], "no names known: no filter"
    monkeypatch.setattr(visual, "VisualLearning", lambda *a: object())
    monkeypatch.setattr(concept_worth, "references_of", lambda *a: refs)
    monkeypatch.setattr(ConceptDatasetsStep, "_known", lambda self: {"tree"})
    asked = []
    monkeypatch.setattr(ConceptDatasets, "feed", lambda self, now=None, names=None: asked.append(names) or
                        [{"concept": names[0], "pictures": 4}])
    ConceptDatasetsStep(SimpleNamespace(root=tmp_path, state=tmp_path)).body()
    assert asked == [["tree"]]
