# WARP3/projects/behemoth_eye/eye/tests/test_web_edges_are_written_in_runs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_web_edges_are_written_in_runs.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/concept_web_parts.py (WebParts, edge_runs, expand),
#              eye/piece_json.py (PieceJson); the small Eye of
#              test_the_save_is_written_in_pieces.py.
#  Description:
#    concept_web.json's compact edge rows come out in runs, one piece a run,
#    not one piece a row (13M+ pieces made concept_web.json 401 s of the
#    2026-12-08 20:38Z save), with exactly the bytes one json.dumps a row
#    joined by ", " gives - NaN, infinities, nulls and floats included.
#    (BUILD_LOG 2811.)
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time." (BUILD_LOG 1574)
# ============================================================================
"""Intention: same bytes, far fewer pieces."""
from __future__ import annotations

import json
import math
import random

from projects.behemoth_eye.eye.concept_web_parts import WebParts, edge_runs, expand
from projects.behemoth_eye.eye.piece_json import PieceJson
from projects.behemoth_eye.eye.tests.test_the_save_is_written_in_pieces import _eye


def _rows(n: int) -> list:
    """Intention: rows like the web's, with odd numbers among them."""
    rng = random.Random(5)
    odd = [math.nan, math.inf, -math.inf, None, 0.1 + 0.2, 1e-7, -0.0, 3]
    return [[i, i + 1, 0, rng.random(), odd[i % len(odd)], round(rng.random(), 4), None, 2.5, i % 2, None]
            for i in range(n)]


def test_runs_give_the_bytes_one_row_at_a_time_gave():
    """Intention: for any count of rows and any run size, the same bytes as the old way."""
    for n in (0, 1, 7, 50, 123):
        rows = _rows(n)
        old = ("[" + ", ".join(json.dumps(r, ensure_ascii=False) for r in rows) + "]").encode("utf-8")
        for run in (1, 3, 50, 1000):
            assert b"".join(edge_runs(iter(rows), run)) == old


def test_a_run_is_one_piece():
    """Intention: 120,001 rows in runs of 50,000 are 5 pieces (the brackets and 3 runs), not one a row."""
    assert len(list(edge_runs(iter(_rows(120_001)), 50_000))) == 5


def test_the_web_file_still_reads_back_whole_and_its_edges_are_one_piece():
    """Intention: the save's file reads back as the whole web, and its 3 edges came out as one run."""
    sections = WebParts(_eye(), "concepts", 0.1).sections()
    pieces = list(PieceJson(sections).pieces())
    text = b"".join(pieces)
    assert expand(json.loads(text)) == WebParts(_eye(), "concepts", 0.1).whole()
    start = pieces.index(b", " + b'"edges": ') + 1
    end = pieces.index(b", " + b'"names": ')
    assert len(pieces[start:end]) == 3, pieces[start:end]
