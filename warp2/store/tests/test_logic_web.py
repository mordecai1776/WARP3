# WARP2/warp2/store/tests/test_logic_web.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_logic_web.py
#  Used by   : pytest.
#  Uses      : warp2/store/logic.py, warp2/store/webs.py, warp2/store/store.py.
#  Description:
#    Tests for the Logic Web and Web Formation system: signed temperature
#    validation, prerequisite schema enforcement, dynamic type registration,
#    higher inverse logic (contrapositives and duals), and web walking.
#  User intention (Andrew, 2026-09-15):
#    "we need to add more to the tag system... a set of tags to determine
#    connection of smaller concepts that better lets the logic flow. A simple
#    4 way system, disconnected, supports with a temp, disagrees with temp,
#    other for minor stuff... with the pos or neg being which one it is...
#    and we will have the first other as a tag to other thing to say it is
#    equivalent... and look for more logic to put there. We should have them
#    all under the same kind of thing as logic tags and have the type be in the
#    data and have that be a prerequisite of the needed data for the tag...
#    we should also create a system for their creation and of the creation of
#    new types... not just inverts inverse higher logic."
# ============================================================================
from __future__ import annotations

import pytest
from warp2.store.logic import LogicError, LogicRegistry, LogicStore
from warp2.store.webs import WebFormer


def test_supports_and_disagrees_signed_temperatures():
    registry = LogicRegistry()

    # Valid supports (positive temp)
    t_sup = registry.create_tag("concept_a", "concept_b", "supports", temp=0.85)
    assert t_sup.temp == 0.85
    assert t_sup.type_name == "supports"
    assert t_sup.as_dict()["temp"] == 0.85

    # Invalid supports (negative or zero)
    with pytest.raises(LogicError, match="must be in range"):
        registry.create_tag("concept_a", "concept_b", "supports", temp=-0.5)

    with pytest.raises(LogicError, match="must be in range"):
        registry.create_tag("concept_a", "concept_b", "supports", temp=0.0)

    # Valid disagrees (negative temp)
    t_dis = registry.create_tag("concept_a", "concept_c", "disagrees", temp=-0.6)
    assert t_dis.temp == -0.6
    assert t_dis.type_name == "disagrees"

    # Invalid disagrees (positive or zero)
    with pytest.raises(LogicError, match="must be in range"):
        registry.create_tag("concept_a", "concept_c", "disagrees", temp=0.4)

    # Disconnected (0.0 temp)
    t_disc = registry.create_tag("concept_a", "concept_d", "disconnected", temp=0.0)
    assert t_disc.temp == 0.0


def test_missing_prerequisite_data_is_refused():
    registry = LogicRegistry()

    # 'supports' without temp must fail
    with pytest.raises(LogicError, match="requires field 'temp'"):
        registry.create_tag("concept_a", "concept_b", "supports")

    # 'disagrees' without temp must fail
    with pytest.raises(LogicError, match="requires field 'temp'"):
        registry.create_tag("concept_a", "concept_b", "disagrees")


def test_other_logic_types():
    registry = LogicRegistry()

    # equivalent (first 'other')
    t_eq = registry.create_tag("lora", "low_rank_adaptation", "equivalent")
    assert t_eq.type_name == "equivalent"
    assert t_eq.source == "lora"
    assert t_eq.target == "low_rank_adaptation"

    # requires
    t_req = registry.create_tag("train", "dataset", "requires", reason="needs inputs")
    assert t_req.type_name == "requires"
    assert t_req.data.get("reason") == "needs inputs"

    # part_of
    t_part = registry.create_tag("encoder", "transformer", "part_of")
    assert t_part.type_name == "part_of"

    # causes
    t_cause = registry.create_tag("oom", "crash", "causes")
    assert t_cause.type_name == "causes"

    # inverts
    t_inv = registry.create_tag("compress", "decompress", "inverts")
    assert t_inv.type_name == "inverts"


def test_dynamic_creation_of_new_logic_types():
    registry = LogicRegistry()

    # Register a new logic type with prerequisite requirements
    registry.register_type(
        name="contrasts_on",
        required_fields=("axis",),
        description="Concepts contrast along a specific conceptual axis",
    )

    # Fails when required field 'axis' is missing
    with pytest.raises(LogicError, match="requires field 'axis'"):
        registry.create_tag("hot", "cold", "contrasts_on")

    # Succeeds when prerequisite data is provided
    t_custom = registry.create_tag("hot", "cold", "contrasts_on", axis="temperature")
    assert t_custom.type_name == "contrasts_on"
    assert t_custom.data["axis"] == "temperature"


def test_higher_inverse_logic():
    registry = LogicRegistry()

    # 1. Contrapositive of causes: A causes B => not(B) causes not(A)
    t_cause = registry.create_tag("rain", "wet_ground", "causes")
    cp_cause = registry.contrapositive(t_cause)
    assert cp_cause.source == "not(wet_ground)"
    assert cp_cause.target == "not(rain)"
    assert cp_cause.type_name == "causes"

    # 2. Contrapositive of supports: A supports B (+0.8) => not(B) disagrees with A (-0.8)
    t_sup = registry.create_tag("evidence_x", "hypothesis_y", "supports", temp=0.8)
    cp_sup = registry.contrapositive(t_sup)
    assert cp_sup.source == "not(hypothesis_y)"
    assert cp_sup.target == "evidence_x"
    assert cp_sup.type_name == "disagrees"
    assert cp_sup.temp == -0.8

    # 3. Dual: support (+0.8) -> disagreement (-0.8)
    dual_sup = registry.dual(t_sup)
    assert dual_sup.type_name == "disagrees"
    assert dual_sup.temp == -0.8


