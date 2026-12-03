# WARP3/projects/behemoth_eye/eye/tests/test_a_pair_is_sized_when_it_is_saved.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_pair_is_sized_when_it_is_saved.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/pair_sizes.py (noted_when_kept, PairSizes), projects/behemoth_eye/eye/grown.py
#              (Grown), projects/behemoth_eye/eye/concepts.py (ConceptPair), projects/behemoth_eye/eye/keeping.py
#              (save_pairs - only where torch is installed).
#  Description:
#    BUILD_LOG 2452. A pair's size note was written only when the pair was read back to be sized, so every
#    save left it stale: 628 pairs saved in one Eye save on 2026-11-30 all had stale notes, and the next
#    survey would read each back only to count it. Now the pair is noted when it is kept, and the next
#    sizing reads none of them.
#  User intention (Andrew, 2026-11-09): "All work on the warp should use a set amount of compute and be built
#    to do so."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.concepts import ConceptPair  # noqa: E402
from projects.behemoth_eye.eye.grown import Grown  # noqa: E402


def _pair(normal: int, inverse: int):
    """Intention: a stand-in pair whose two networks say their sizes."""
    return SimpleNamespace(normal=SimpleNamespace(nodes=lambda: normal), inverse=SimpleNamespace(nodes=lambda: inverse))


def _deferred(path: Path, reads: list):
    """Intention: a kept concept whose pair is not read in yet; each read is counted in `reads`."""
    def load():
        reads.append(path.name)
        return _pair(1, 1)
    load.path = path
    return ConceptPair("dress", "picture", None, _pair_loader=load)


def _small_form(tmp_path: Path, body: bytes) -> Path:
    """Intention: the pair kept only small (pairs_small/dress.tags), as the live Eye keeps it; its pairs/ path."""
    (tmp_path / "pairs").mkdir(exist_ok=True)
    (tmp_path / "pairs_small").mkdir(exist_ok=True)
    (tmp_path / "pairs_small" / "dress.tags").write_bytes(body)
    return tmp_path / "pairs" / "dress.pt"


def test_a_pair_noted_when_kept_is_not_read_back_to_be_sized(tmp_path):
    """Intention: after a save, sizing the Eye takes the pair's size from its note and does not read the pair."""
    from projects.behemoth_eye.eye.pair_sizes import noted_when_kept
    path = _small_form(tmp_path, b"t" * 8)
    assert noted_when_kept(path, _pair(12, 4)) is True
    reads = []
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"dress": _deferred(path, reads)}))
    assert Grown.nodes(eye) == {"dress": {"normal": 12, "inverse": 4}}
    assert reads == [], "a pair just saved was read back only to be counted"


def test_a_pair_saved_again_gets_a_fresh_note(tmp_path):
    """Intention: a stale note (the pair changed since) is replaced by the note made at the new save."""
    from projects.behemoth_eye.eye.pair_sizes import PairSizes, noted_when_kept
    path = _small_form(tmp_path, b"t" * 8)
    noted_when_kept(path, _pair(3, 3))
    (tmp_path / "pairs_small" / "dress.tags").write_bytes(b"u" * 20)
    assert PairSizes(path).read() is None
    noted_when_kept(path, _pair(9, 5))
    assert PairSizes(path).read() == {"normal": 9, "inverse": 5}


def test_nothing_on_disk_or_no_size_notes_nothing(tmp_path):
    """Intention: a pair never kept has no stamp to trust, and a pair that cannot say its size is not noted."""
    from projects.behemoth_eye.eye.pair_sizes import PairSizes, noted_when_kept
    (tmp_path / "pairs").mkdir()
    path = tmp_path / "pairs" / "dress.pt"
    assert noted_when_kept(path, _pair(2, 2)) is False
    path = _small_form(tmp_path, b"t" * 8)
    assert noted_when_kept(path, SimpleNamespace()) is False
    assert PairSizes(path).read() is None


def test_save_pairs_notes_each_pair_it_keeps(tmp_path, monkeypatch):
    """Intention: keeping.save_pairs (a lesson's pairs saved) leaves each saved pair's size noted."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye import keeping
    from projects.behemoth_eye.eye.pair_sizes import PairSizes

    def kept_small(target, saved, named=None):
        small = Path(target).parent.parent / "pairs_small" / (Path(target).stem + ".tags")
        small.parent.mkdir(parents=True, exist_ok=True)
        small.write_bytes(b"k" * 16)
    monkeypatch.setattr(keeping, "keep_beside_only", kept_small)
    monkeypatch.setattr(keeping, "_fingerprint", lambda pair: "f")
    pair = _pair(7, 2)
    pair.kept = lambda: {}
    concept = SimpleNamespace(peek_pair=lambda: pair)
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"dress": concept}))
    assert keeping.save_pairs(eye, tmp_path / "eye.pt", ["dress"]) == ["dress"]
    target = tmp_path / keeping.PAIRS / keeping.pair_file("dress")
    assert PairSizes(target).read() == {"normal": 7, "inverse": 2}
