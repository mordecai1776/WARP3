# WARP3/projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_being_read_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_being_read_back.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/grown.py (Grown), projects/behemoth_eye/eye/pair_sizes.py (PairSizes),
#              projects/behemoth_eye/eye/concepts.py (ConceptPair), warp2/capability/components.py (ComponentBook).
#  Description:
#    BUILD_LOG 2240. Sizing the Eye (Grown.nodes) read back every one of its 4,469 pairs, and
#    ComponentBook.saw sized it twice; search_components_for_grown_concepts sat 20+ minutes on it while the
#    runner waited. Now a pair not read back is sized from its note while the pair is unchanged on disk; a
#    pair written again is read and counted again; saw sizes the Eye once.
#  User intention (Andrew, 2026-11-05 18:57): "where a concept pair has its positive or negative part bigger
#    than the average part, let's have it look for it then."
# ============================================================================
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.concepts import ConceptPair  # noqa: E402
from projects.behemoth_eye.eye.grown import Grown  # noqa: E402


def _pair(normal: int, inverse: int):
    """Intention: a stand-in pair whose two networks say their sizes."""
    return SimpleNamespace(normal=SimpleNamespace(nodes=lambda: normal), inverse=SimpleNamespace(nodes=lambda: inverse))


def _kept(path: Path, sizes: tuple, reads: list):
    """Intention: a kept concept whose pair is deferred, read from `path`; each read is counted in `reads`."""
    def load():
        reads.append(path.name)
        return _pair(*sizes)
    load.path = path
    return ConceptPair("dress", "picture", None, _pair_loader=load)


def _eye(concept):
    """Intention: a stand-in Eye holding one concept."""
    return SimpleNamespace(concepts=SimpleNamespace(pairs={"dress": concept}))


def test_an_unchanged_pair_is_sized_from_its_note_not_read_back(tmp_path):
    """Intention: the first sizing reads the pair and notes it; a later sizing in a new process does not read it."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    path = pairs / "dress.pt"
    path.write_bytes(b"x" * 10)
    reads = []
    assert Grown.nodes(_eye(_kept(path, (7, 3), reads))) == {"dress": {"normal": 7, "inverse": 3}}
    assert reads == ["dress.pt"]
    assert Grown.nodes(_eye(_kept(path, (7, 3), reads))) == {"dress": {"normal": 7, "inverse": 3}}
    assert reads == ["dress.pt"], "an unchanged pair was read back again only to be sized"


def test_a_pair_written_again_is_read_and_counted_again(tmp_path):
    """Intention: a note is trusted only while the pair is the same on disk; a rewritten pair is read and recounted."""
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    path = pairs / "dress.pt"
    path.write_bytes(b"x" * 10)
    reads = []
    Grown.nodes(_eye(_kept(path, (7, 3), reads)))
    path.write_bytes(b"y" * 20)
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 5_000_000_000))
    assert Grown.nodes(_eye(_kept(path, (9, 4), reads))) == {"dress": {"normal": 9, "inverse": 4}}
    assert reads == ["dress.pt", "dress.pt"]


def test_a_pair_kept_only_small_is_noted_by_its_small_form(tmp_path):
    """Intention: with no pair file (the live Eye keeps only pairs_small/<stem>.tags), the small form's stamp is used."""
    (tmp_path / "pairs").mkdir()
    (tmp_path / "pairs_small").mkdir()
    (tmp_path / "pairs_small" / "dress.tags").write_bytes(b"t" * 8)
    path = tmp_path / "pairs" / "dress.pt"
    reads = []
    Grown.nodes(_eye(_kept(path, (5, 6), reads)))
    assert Grown.nodes(_eye(_kept(path, (5, 6), reads))) == {"dress": {"normal": 5, "inverse": 6}}
    assert reads == ["dress.pt"]


def test_the_components_book_sizes_the_eye_once(tmp_path, monkeypatch):
    """Intention: ComponentBook.saw counts the Eye's pairs once, not once for since() and again to note them."""
    from warp2.capability.components import ComponentBook
    calls = []
    real = Grown.nodes

    def counted(eye):
        calls.append(1)
        return real(eye)
    monkeypatch.setattr(Grown, "nodes", staticmethod(counted))
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"a": SimpleNamespace(pair=_pair(9, 2)),
                                                          "b": SimpleNamespace(pair=_pair(1, 1))}))
    ComponentBook(tmp_path).saw(eye)
    assert len(calls) == 1
