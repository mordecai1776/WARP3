# WARP2/warp2/train/tests/test_original_form.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_original_form.py
#  Used by   : pytest.
#  Uses      : warp2/train/original_form.py, warp2/models/backup.py.
#  Description:
#    The base model's original form is recorded once, and a changed weight
#    file is caught.
#  User intention (Andrew, 2026-07-17 / 2026-09-18):
#    "They should have a back up of their original form" — wired in on 09-18.
# ============================================================================
from __future__ import annotations

from warp2.train.original_form import OriginalForm


def _model(tmp_path):
    """Intention: a tiny weight folder standing in for a real model."""
    home = tmp_path / "hf_dl" / "tiny"
    home.mkdir(parents=True)
    (home / "model.safetensors").write_bytes(b"weights-v1")
    return home


def test_the_original_is_kept_and_an_untouched_base_is_intact(tmp_path, monkeypatch):
    """Intention: kept once, then the check says intact."""
    home = _model(tmp_path)
    form = OriginalForm(tmp_path / "state", "tiny")
    monkeypatch.setattr(form, "where", lambda: home)
    assert form.keep()["status"] == "kept"
    assert form.check()["status"] == "intact"


def test_a_changed_weight_file_is_drift(tmp_path, monkeypatch):
    """Intention: the round must not have changed the base."""
    home = _model(tmp_path)
    form = OriginalForm(tmp_path / "state", "tiny")
    monkeypatch.setattr(form, "where", lambda: home)
    form.keep()
    (home / "model.safetensors").write_bytes(b"weights-v2")
    checked = form.check()
    assert checked["drifted"] is True and checked["changed_files"] == ["model.safetensors"]


def test_the_record_is_not_rewritten_after_a_change(tmp_path, monkeypatch):
    """Intention: keep() on a changed base must not bless the change."""
    home = _model(tmp_path)
    form = OriginalForm(tmp_path / "state", "tiny")
    monkeypatch.setattr(form, "where", lambda: home)
    form.keep()
    (home / "model.safetensors").write_bytes(b"weights-v2")
    form.keep()
    assert form.check()["drifted"] is True


def test_no_weights_here_is_said_not_failed(tmp_path, monkeypatch):
    """Intention: a machine without the model has nothing to keep."""
    form = OriginalForm(tmp_path / "state", "absent")
    monkeypatch.setattr(form, "where", lambda: None)
    assert form.keep()["status"] == "no_weights_here"
    assert form.check()["drifted"] is False
