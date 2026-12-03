# WARP3/projects/behemoth_eye/eye/tests/test_a_save_keeps_what_the_activation_layer_names.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_save_keeps_what_the_activation_layer_names.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/keeping.py (save, still_named,
#              pair_file, KEPT_NAMED, RETIRED, PAIRS).
#  Description:
#    A save whose concept book lacks a pair the live concept activation layer
#    still names keeps that pair's file in pairs/ (it is not put away into
#    pairs_retired) and writes one finding line naming the process that
#    saved; a file nothing names is still put away; a retired name is not
#    kept. On the old code the named file was moved aside (seen 2026-11-15
#    15:30:13 UTC; the next look crashed with KeyError, train_chat), so the
#    first two tests fail on the old code.
#  User intention (Andrew, 2026-10-25): "Concept pairs are SAVED AND
#    RETRAINED, not thrown away". Shape: Muse 1877 (BUILD_LOG 1690).
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import keeping  # noqa: E402

NAME = "skill: update_test: update_test"
REST = "(rest)"


class _Pair:
    """Intention: the activation layer's network, as far as the save reads it — its class names."""

    def __init__(self, classes) -> None:
        self.classes = list(classes)


class _Layer:
    """Intention: one activation layer: its network and its retired names."""

    def __init__(self, classes, retired=()) -> None:
        self.pair, self.retired = (_Pair(classes) if classes else None), set(retired)


class _Book:
    """Intention: a concept book that lost every pair (the 15:30:13 UTC save's state)."""

    def __init__(self) -> None:
        self.pairs = {}


class _Eye:
    """Intention: the parts of an Eye the pair-file tidy-up reads."""

    def __init__(self, classes, retired=()) -> None:
        self.concepts = _Book()
        self.concept_activation = _Layer(classes, retired)
        self.written = {}


def _save(tmp_path: Path, eye, monkeypatch) -> Path:
    """Intention: only the tidy-up of pair files runs; the whole-Eye parts are not built (no real Eye here)."""
    monkeypatch.setattr(keeping, "_apart", lambda e: {})
    monkeypatch.setattr(keeping, "kept", lambda e, apart=True: {})
    monkeypatch.setattr(keeping, "keep_home_only", lambda *a, **k: None)   # 2026-11-21: the Eye's own keep, not tested here
    path = tmp_path / "eye.pt"
    keeping.save(eye, path)
    return path


def _pair_on_disk(tmp_path: Path, name: str) -> Path:
    folder = tmp_path / keeping.PAIRS
    folder.mkdir(parents=True, exist_ok=True)
    own = folder / keeping.pair_file(name)
    own.write_bytes(b"pair")
    return own


def test_a_named_pair_file_stays_in_pairs(tmp_path, monkeypatch):
    own = _pair_on_disk(tmp_path, NAME)
    _save(tmp_path, _Eye([REST, NAME]), monkeypatch)
    assert own.is_file()
    retired = tmp_path / keeping.RETIRED
    assert not retired.is_dir() or not list(retired.glob("*.pt"))


def test_the_keep_is_written_down_with_the_saving_process(tmp_path, monkeypatch):
    _pair_on_disk(tmp_path, NAME)
    _save(tmp_path, _Eye([REST, NAME]), monkeypatch)
    lines = (tmp_path / keeping.KEPT_NAMED).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    finding = json.loads(lines[0])
    assert finding["name"] == NAME and finding["file"] == keeping.pair_file(NAME)
    assert isinstance(finding["pid"], int) and "argv" in finding


def test_a_file_nothing_names_is_still_put_away(tmp_path, monkeypatch):
    own = _pair_on_disk(tmp_path, "nobody names me")
    _save(tmp_path, _Eye([REST, NAME]), monkeypatch)
    assert not own.is_file()
    assert len(list((tmp_path / keeping.RETIRED).glob("*.pt"))) == 1


def test_a_retired_name_is_not_kept(tmp_path, monkeypatch):
    own = _pair_on_disk(tmp_path, NAME)
    _save(tmp_path, _Eye([REST, NAME], retired=[NAME]), monkeypatch)
    assert not own.is_file()
    assert not (tmp_path / keeping.KEPT_NAMED).exists()


def test_no_activation_layer_names_nothing(tmp_path, monkeypatch):
    assert keeping.still_named(_Eye([])) == {}
    assert keeping.still_named(_Eye([REST, NAME])) == {keeping.pair_file(NAME): NAME}


def test_the_finding_carries_the_book_size_at_save_time(tmp_path, monkeypatch):
    """Intention (Muse 1879, BUILD_LOG 1692): the finding says how big the saving book was, so a short save shows."""
    _pair_on_disk(tmp_path, NAME)
    _save(tmp_path, _Eye([REST, NAME, "another"]), monkeypatch)
    finding = json.loads((tmp_path / keeping.KEPT_NAMED).read_text(encoding="utf-8").splitlines()[0])
    assert finding["book_pairs"] == 0
    assert finding["named_live"] == 2
