# WARP3/warp2/seed/tests/test_warp3_has_its_own_seed_folder.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/tests/test_warp3_has_its_own_seed_folder.py
#  Used by   : pytest.
#  Uses      : warp2/seed/publish.py (SeedPublisher, SeedFolder, SeedNotes), warp2/seed/grow.py (_door_part).
#  Description:
#    WARP3's grown seed is copied into its own seed folder beside the warp (APEX/WARP3_SEED) with notes written from
#    the seed's record; it is copied again only when that folder's seed is not the grown one, and a missing file is
#    put back. The Eye's book door is found under either name the Eye's code goes by.
#  User intention (Andrew, 2026-11-22 21:49): "Ok the warp 3 needs its own warp seed get that in there and
#    updating."
# ============================================================================
from __future__ import annotations

import json

from warp2.seed.publish import SeedFolder, SeedPublisher


def _grown(state, manifest: str) -> dict:
    """Intention: a grown seed in state/seed as the grower leaves it, and its record."""
    seed = state / "seed"
    seed.mkdir(parents=True, exist_ok=True)
    record = {"manifest_sha256": manifest, "files": 3, "size_bytes": 12, "grown_at": "now", "card": "signed",
              "maker": "m1", "maker_fingerprint": "f-1", "light_eye": {"exported": True}}
    (seed / "warp_seed.zip").write_bytes(b"zip " + manifest.encode())
    (seed / "START_FROM_SEED.bat").write_text("@echo off\n", encoding="utf-8")
    (seed / "light_eye.pt").write_bytes(b"eye")
    (seed / "last.json").write_text(json.dumps(record), encoding="utf-8")
    return record


def test_the_grown_seed_goes_into_warp3_seed_beside_the_warp(tmp_path):
    root, state = tmp_path / "WARP3", tmp_path / "WARP3" / "state"
    record = _grown(state, "abc")
    said = SeedPublisher(root, state).turn(record)
    folder = tmp_path / "WARP3_SEED"
    assert said["did"] == "published" and said["folder"] == str(folder)
    assert (folder / "warp_seed.zip").read_bytes() == b"zip abc"
    assert SeedFolder(root).manifest() == "abc"
    notes = (folder / "SEED_NOTES.txt").read_text(encoding="utf-8")
    assert "WARP3 SEED" in notes and "f-1" in notes and "WARP3.bat" in notes
    assert not list(folder.glob("*.part"))


def test_it_is_copied_again_only_when_the_seed_changed_or_a_file_is_gone(tmp_path):
    root, state = tmp_path / "WARP3", tmp_path / "WARP3" / "state"
    publisher = SeedPublisher(root, state)
    assert publisher.turn(_grown(state, "abc"))["did"] == "published"
    assert publisher.turn(json.loads((state / "seed" / "last.json").read_text()))["did"] == "up to date"
    (tmp_path / "WARP3_SEED" / "light_eye.pt").unlink()
    assert publisher.turn(json.loads((state / "seed" / "last.json").read_text()))["did"] == "published"
    assert publisher.turn(_grown(state, "def"))["did"] == "published"
    assert (tmp_path / "WARP3_SEED" / "warp_seed.zip").read_bytes() == b"zip def"


def test_the_folder_can_be_named_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setenv("WARP3_SEED_DIR", str(tmp_path / "elsewhere"))
    assert SeedFolder(tmp_path / "WARP3").dir == tmp_path / "elsewhere"


def test_no_grown_seed_publishes_nothing(tmp_path):
    said = SeedPublisher(tmp_path / "WARP3", tmp_path / "WARP3" / "state").turn({})
    assert said["did"] == "nothing" and not (tmp_path / "WARP3_SEED").exists()


def test_the_eye_book_door_is_found_under_the_runner_s_name():
    from warp2.seed.grow import _door_part
    assert callable(_door_part("read_home")) and callable(_door_part("has_home"))


def test_a_relative_root_still_names_the_folder_beside_the_warp(tmp_path, monkeypatch):
    """Intention (2026-11-22): the warp's folder given as "." is the folder it stands for - its parent holds WARP3_SEED."""
    (tmp_path / "WARP3").mkdir()
    monkeypatch.chdir(tmp_path / "WARP3")
    monkeypatch.delenv("WARP3_SEED_DIR", raising=False)
    assert SeedFolder(".").dir == (tmp_path / "WARP3_SEED").resolve()
