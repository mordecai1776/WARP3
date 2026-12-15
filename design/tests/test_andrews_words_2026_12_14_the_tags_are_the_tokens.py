# WARP3/design/tests/test_andrews_words_2026_12_14_the_tags_are_the_tokens.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_12_14_the_tags_are_the_tokens.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md.
#  Description:
#    His answer to what the tokens of a piece that comes as numbers are (sound, video, depth, picture changes)
#    is in his design, with the time he said it and what it was an answer to. NOT BUILT when this was written:
#    the build's own checks come with the build.
#  User intention (Andrew, 2026-12-14 23:01): "The tags and web tags are the tokens".
# ============================================================================
"""His words on what the tokens are are kept in his design."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_his_words_are_written_in_his_design():
    """Intention: his exact words are in ANDREW_DESIGN.md, with the time he said them and the question."""
    text = (ROOT / "design" / "ANDREW_DESIGN.md").read_text(encoding="utf-8")
    assert "The tags and web tags are the tokens" in text and "(23:01" in text
    assert "what should the tokens of a number piece be?" in text
