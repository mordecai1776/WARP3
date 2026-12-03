# WARP3/projects/behemoth_eye/pairs/tests/test_a_new_concept_pair_is_born_from_the_labs_best.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_a_new_concept_pair_is_born_from_the_labs_best.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/best_settings.py, pairs/pop_net.py, pairs/pop_pair.py, eye/concepts.py.
#  Description:
#    With no file, or none proven, nothing is given and a pair is born as before; with a file its settings are
#    set on both networks of a new pair; a name the config lacks and a file that cannot be read are passed over;
#    a concept pair made by the Eye's concept book reads the file when it is born.
#  User intention (Andrew, 2026-11-27 22:51): "have the internals of the eyes concept pairs update with the
#    current best from the lab".
# ============================================================================
"""A new concept pair is born with the settings the lab has proven."""
from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")

from behemoth_eye.pairs import best_settings
from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.pop_net import PopNet
from behemoth_eye.pairs.pop_pair import PopPair


def test_with_no_file_or_none_proven_nothing_is_given(tmp_path):
    assert best_settings.born(None) == {} or best_settings.SOURCE is not None
    assert best_settings.born(tmp_path / "none.json") == {}
    (tmp_path / "empty.json").write_text(json.dumps({"settings": {}, "history": []}), encoding="utf-8")
    assert best_settings.born(tmp_path / "empty.json") == {}
    (tmp_path / "bad.json").write_text("not json", encoding="utf-8")
    assert best_settings.born(tmp_path / "bad.json") == {}


def test_the_proven_settings_are_set_on_both_networks_of_a_new_pair_and_an_unknown_name_is_passed_over(tmp_path):
    usual = PopNet("usual:normal", 2, VECTOR, "cpu", width=8)
    was = usual.config.grouping.level_fanout
    where = tmp_path / "lab_best.json"
    where.write_text(json.dumps({"settings": {"grouping.level_fanout": {"value": was + 2, "shown_by": "a test"},
                                              "no.such_setting": {"value": 1}}, "history": []}), encoding="utf-8")
    settings = best_settings.born(where)
    assert settings == {"grouping.level_fanout": was + 2, "no.such_setting": 1}
    pair = PopPair("concept:new", ["is", "is not"], VECTOR, "cpu", width=8, settings=settings)
    assert pair.normal.config.grouping.level_fanout == pair.inverse.config.grouping.level_fanout == was + 2
    assert PopPair("concept:plain", ["is", "is not"], VECTOR, "cpu", width=8).normal.config.grouping.level_fanout == was
    assert best_settings.apply(usual.config, {"no.such_setting": 1}) == []


def test_a_concept_pair_made_by_the_eyes_book_reads_the_file_when_it_is_born(tmp_path, monkeypatch):
    from behemoth_eye.eye.concepts import ConceptBook
    was = PopNet("usual:normal", 2, VECTOR, "cpu", width=8).config.grouping.level_fanout
    where = tmp_path / "lab_best.json"
    where.write_text(json.dumps({"settings": {"grouping.level_fanout": {"value": was + 1}}, "history": []}), encoding="utf-8")
    monkeypatch.setattr(best_settings, "SOURCE", where)
    book = ConceptBook(device="cpu")
    made = book._made("a new thing", "concept")
    assert made._pair_loader().normal.config.grouping.level_fanout == was + 1
    monkeypatch.setattr(best_settings, "SOURCE", None)
    assert book._made("another thing", "concept")._pair_loader().normal.config.grouping.level_fanout == was
