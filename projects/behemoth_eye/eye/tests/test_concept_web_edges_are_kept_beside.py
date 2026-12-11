# WARP3/projects/behemoth_eye/eye/tests/test_concept_web_edges_are_kept_beside.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_concept_web_edges_are_kept_beside.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/concept_web_arrays.py, eye/concept_web_parts.py (WebParts,
#              expand), eye/piece_json.py, eye/save_pace.py (ChangedFiles),
#              eye/edge_set_digest.py; the small Eye of
#              test_the_save_is_written_in_pieces.py.
#  Description:
#    BUILD_LOG 2863. With a home for its web, the Eye's concept_web.json keeps
#    its edges beside it as number arrays (concept_web_edges/), not as JSON
#    rows: read back it is the whole web, edge for edge and value for value;
#    the edge-set digest is the same as the compact form's; a moved value
#    moves the file; and the save gives the Eye its home before it writes.
#    Without a home the compact rows are written as before.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts". (Andrew, keep everything, muse-503/510): "A compact version is
#    fine".
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.concept_web_arrays import FOLDER
from projects.behemoth_eye.eye.concept_web_parts import WebParts, expand
from projects.behemoth_eye.eye.piece_json import PieceJson
from projects.behemoth_eye.eye.save_pace import ChangedFiles
from projects.behemoth_eye.eye.tests.test_the_save_is_written_in_pieces import _eye


def _atomic(path, write) -> None:
    """Intention: the save's own way - written under another name, then moved into place."""
    temporary = path.with_name(path.name + ".tmp")
    write(temporary)
    os.replace(temporary, path)


class _BigBook:
    """Intention: a relation book of 60 names with random readings, some edges standing, some names out of order."""

    def __init__(self, seed: int = 3) -> None:
        """Intention: names, a load order for most of them, and readings made from the seed."""
        rng = np.random.default_rng(seed)
        n = 60
        self.train = SimpleNamespace(names=[f"<wt:{k:064x}>" for k in range(n)])
        order = rng.normal(size=(n, n))
        self.order = SimpleNamespace(of=lambda: order, index={f"<wt:{k:064x}>": k for k in range(0, n, 3)})
        self.sets, self.gaps = 4, {"mean": 0.25}
        self._t = {k: rng.normal(size=(n, n)) * s for k, s in
                   (("value", 0.7), ("synonym", 0.3), ("opposite", 0.3), ("broader", 0.3), ("shared", 900.0))}
        self._t["stands"] = rng.random((n, n)) > 0.7

    def table(self) -> dict:
        """Intention: each reading as a table."""
        return dict(self._t)


def _big_eye():
    """Intention: the small Eye with the big book in place of the three-name one."""
    eye = _eye()
    eye.concept_relations = _BigBook()
    eye.concepts.pairs = {}
    return eye


def _write(eye, home: Path) -> Path:
    """Intention: concept_web.json written as the save writes it, the Eye given its home."""
    eye.web_home = home
    ChangedFiles().write_pieces(home / "concept_web.json", PieceJson(WebParts(eye).sections()), _atomic)
    return home / "concept_web.json"


def test_the_edges_are_kept_beside_and_read_back_as_the_whole_web(tmp_path):
    """Intention: every node, edge, key, value, group and count comes back; the file holds no edge rows."""
    for eye_of, weight in ((_eye, 0.1), (_big_eye, 0.0), (_big_eye, 0.5)):
        home = tmp_path / f"{eye_of.__name__}_{weight}"
        home.mkdir()
        whole = WebParts(eye_of(), "concepts", weight).whole()
        eye = eye_of()
        eye.web_home = home
        ChangedFiles().write_pieces(home / "concept_web.json",
                                    PieceJson(WebParts(eye, "concepts", weight).sections()), _atomic)
        written = json.loads((home / "concept_web.json").read_text(encoding="utf-8"))
        assert written["format"].startswith("concept_web arrays 1")
        assert written["edges"]["kept_in"] == FOLDER and written["edges"]["count"] == len(whole["edges"])
        assert expand(written, home) == whole
        assert sorted(p.name for p in (home / FOLDER).iterdir()) == sorted(
            ["names.json", "sides.json"] + [f"{c}.npy" for c in ("source", "target", "side", "value", "synonym",
                                                                  "opposite", "broader", "shared", "stands",
                                                                  "order")])


def test_the_edge_set_digest_is_the_same_as_the_compact_forms(tmp_path):
    """Intention: the receipt's edge set (BUILD_LOG 2228) does not move because only the form moved."""
    compact = WebParts(_big_eye())
    b"".join(PieceJson(compact.sections()).pieces())
    eye = _big_eye()
    _write(eye, tmp_path)
    assert compact.edge_set is not None and eye.made_edge_set == compact.edge_set


def test_the_file_is_much_smaller_than_the_compact_rows(tmp_path):
    """Intention: the edges are not in the JSON at all; the arrays are smaller than the rows were."""
    rows = b"".join(PieceJson(WebParts(_big_eye()).sections()).pieces())
    path = _write(_big_eye(), tmp_path)
    beside = sum(p.stat().st_size for p in (tmp_path / FOLDER).iterdir())
    assert path.stat().st_size < len(rows) / 10
    assert beside < len(rows)


def test_a_moved_value_moves_the_file(tmp_path):
    """Intention: a value moving with the edge set the same still changes concept_web.json (the sha256)."""
    path = _write(_big_eye(), tmp_path)
    before = json.loads(path.read_text(encoding="utf-8"))["edges"]["sha256"]
    eye = _big_eye()
    eye.concept_relations._t["value"] = eye.concept_relations._t["value"] * 1.01
    _write(eye, tmp_path)
    assert json.loads(path.read_text(encoding="utf-8"))["edges"]["sha256"] != before


def test_without_a_home_the_compact_rows_are_written_as_before():
    """Intention: an Eye given no home (the window's, the tests') gets the compact form, unchanged."""
    compact = json.loads(b"".join(PieceJson(WebParts(_eye(), "concepts", 0.1).sections()).pieces()))
    assert compact["format"].startswith("concept_web compact 1") and isinstance(compact["edges"], list)


def test_the_save_gives_the_eye_its_home_before_it_writes_the_web():
    """Intention: the save line Andrew's design test pins is unchanged, and the home is set just before it."""
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    at = source.index('kept = KeptWeb(self.home / "concept_web.json")')
    below = source[at:at + 3000]
    assert "self.eye.web_home = self.home" in below
    assert below.index("self.eye.web_home = self.home") < below.index('WebParts(self.eye).sections()')
    assert 'self._json_if_changed("concept_web.json", WebParts(self.eye).sections())' in below
