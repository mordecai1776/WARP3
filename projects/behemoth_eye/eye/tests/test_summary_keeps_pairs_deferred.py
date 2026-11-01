# Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_summary_keeps_pairs_deferred.py
# Used by   : pytest.
# Uses      : eye/hierarchy/summary.py, eye/concepts.py.
# Description: a display snapshot cannot wake the whole model bank during a checkpoint.
# User intention: reduce image-worker memory pressure while preserving learned work.
from types import SimpleNamespace

from behemoth_eye.eye.concepts import ConceptPair
from behemoth_eye.eye.hierarchy.summary import space


def test_display_scale_keeps_deferred_models_asleep_and_marks_prior_data():
    def unwanted_load():
        raise AssertionError("display snapshot woke a deferred model")
    concept = ConceptPair("cat", "concept", None, _pair_loader=unwanted_load)
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": concept}))
    prior = {"closest_real": 0.4, "usual_real": 0.8, "too_close": [["a", "b", 0.2]]}
    result = space(eye, prior)
    assert result["closest_real"] == 0.4 and result["too_close"] == prior["too_close"]
    assert result["current"] is False and result["deferred_pairs"] == 1
    assert concept.peek_pair() is None and "current" not in prior


def test_display_scale_without_prior_measurement_is_unknown():
    concept = ConceptPair("cat", "concept", None, _pair_loader=lambda: None)
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": concept}))
    result = space(eye)
    assert result["closest_real"] is None and result["usual_real"] is None
    assert result["too_close"] == [] and not result["current"]


def test_resident_scale_still_uses_the_original_trust_checks():
    from behemoth_eye.eye.relations import RelationBook
    calls = []
    pair = SimpleNamespace(classes=["is", "is not"],
                           check=lambda: (calls.append("checked") or {"normal": {"accuracy": 0.9}}))
    concept = ConceptPair("cat", "concept", pair)
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": concept}),
                          concept_relations=RelationBook())
    result = space(eye)
    assert calls == ["checked"] and result["current"] is True
    assert result["deferred_pairs"] == 0


def test_full_hierarchy_snapshot_carries_the_prior_scale_without_loading():
    from behemoth_eye.eye.hierarchy.summary import summary
    from behemoth_eye.eye.relations import RelationBook
    def unwanted_load():
        raise AssertionError("checkpoint display woke a deferred pair")
    concept = ConceptPair("cat", "concept", None, _pair_loader=unwanted_load)
    hierarchy = SimpleNamespace(tree=None, rebuild=SimpleNamespace(builds=0, moved=0))
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": concept}),
                          concept_relations=RelationBook(), action_relations=RelationBook(),
                          concept_hierarchy=hierarchy, action_hierarchy=hierarchy,
                          concept_link=SimpleNamespace(all=lambda: {}))
    prior = {"concepts": {"space": {"closest_real": 0.4, "usual_real": 0.8, "too_close": []}}}
    found = summary(eye, prior)
    assert found["concepts"]["space"]["closest_real"] == 0.4
    assert found["concepts"]["space"]["current"] is False
    assert concept.peek_pair() is None
