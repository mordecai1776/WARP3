# WARP3/projects/behemoth_eye/eye/tests/test_the_concept_web_file_is_compact.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_concept_web_file_is_compact.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/concept_web_parts.py (WebParts, compact_sections, expand),
#              eye/piece_json.py (PieceJson), eye/warp_eye.py (its save);
#              the small Eye of test_the_save_is_written_in_pieces.py.
#  Description:
#    concept_web.json beside the Eye is written compact - each edge a row,
#    each name once - and read back it is the whole web, edge for edge; it
#    is smaller than the key-per-edge web; and the Eye's save writes it that
#    way (its save line, pinned by the design test, unchanged).
#    Measured 2026-11-20: the key-per-edge file was 1.56 GB.
#  User intention (Andrew, keep everything, muse-503/510): "A compact version
#    is fine". (BUILD_LOG 1720, put in 2131r.)
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from projects.behemoth_eye.eye.concept_web_parts import WebParts, expand
from projects.behemoth_eye.eye.piece_json import PieceJson
from projects.behemoth_eye.eye.tests.test_the_save_is_written_in_pieces import _eye


def _compact_text() -> bytes:
    """Intention: the file's bytes, as the save writes them (WebParts.sections)."""
    return b"".join(PieceJson(WebParts(_eye(), "concepts", 0.1).sections()).pieces())


def test_the_compact_file_reads_back_as_the_whole_web():
    """Intention: nothing lost - every node, edge, key, group and count comes back."""
    whole = WebParts(_eye(), "concepts", 0.1).whole()
    compact = json.loads(_compact_text())
    assert compact["format"].startswith("concept_web compact 1")
    assert expand(compact) == whole
    assert whole["stats"]["edges"] == 3 and len(compact["edges"]) == 3


def test_the_compact_file_is_smaller_than_the_key_per_edge_web():
    """Intention: the keys and names are not written again on every edge."""
    keyed = b"".join(PieceJson(WebParts(_eye(), "concepts", 0.1).keyed_sections()).pieces())
    compact = json.loads(_compact_text())
    edges_keyed = len(json.dumps(json.loads(keyed)["edges"]))
    assert len(json.dumps(compact["edges"])) < edges_keyed / 2
    assert compact["names"] and compact["edge_columns"][0] == "source"


def test_the_eyes_save_writes_the_sections_that_are_compact():
    """Intention: the save beside the Eye writes WebParts.sections, and those are the compact form."""
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    assert 'self._json_if_changed("concept_web.json", WebParts(self.eye).sections())' in source
    assert [name for name, _ in WebParts(_eye(), "concepts", 0.1).sections().makers][0] == "format"
