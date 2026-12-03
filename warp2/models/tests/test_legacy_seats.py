# WARP3/warp2/models/tests/test_legacy_seats.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_legacy_seats.py
#  Used by   : pytest.
#  Uses      : warp2/models/roster.py (find, legacy_seats), warp2/models/legacy.py.
#  Description:
#    A model dropped beside the workspace is offered as a legacy seat, marked
#    as one, and never twice.
#  User intention (Andrew, 2026-07-20 / 2026-09-18):
#    "put new legacy models for every task in case there is no trained
#    dehydrated token model for a task" — wired on 09-18.
# ============================================================================
from __future__ import annotations

from warp2.models import roster


def _drop(root, folder, name):
    """Intention: a folder with one weight file is a model."""
    home = root / folder / name
    home.mkdir(parents=True)
    (home / "model.safetensors").write_bytes(b"w")
    return home


def test_a_dropped_model_is_offered_as_a_legacy_seat(tmp_path, monkeypatch):
    """Intention: offered, marked legacy, and not written unless asked."""
    monkeypatch.setattr(roster, "discover", lambda bases=(): [])
    _drop(tmp_path, "drop_in_models", "tiny-base")
    found = roster.find(tmp_path)["found"]
    assert found == [{"name": "tiny-base", "how": "direct",
                      "path": str(tmp_path / "drop_in_models" / "tiny-base"),
                      "legacy": True, "source": "drop_in"}]
    assert not (tmp_path / "models.json").exists()


def test_a_model_the_weight_store_found_is_not_offered_twice(tmp_path, monkeypatch):
    """Intention: one name, one seat."""
    monkeypatch.setattr(roster, "discover",
                        lambda bases=(): [{"name": "tiny-base", "how": "direct", "path": "x"}])
    _drop(tmp_path, "models", "tiny-base")
    assert [row["name"] for row in roster.find(tmp_path)["found"]] == ["tiny-base"]


def test_named_addresses_skip_the_legacy_folders(tmp_path, monkeypatch):
    """Intention: asking named addresses is not a disk scan."""
    monkeypatch.setattr(roster, "discover", lambda bases=(): [])
    _drop(tmp_path, "models", "tiny-base")
    assert roster.find(tmp_path, bases=("http://127.0.0.1:1",))["found"] == []
