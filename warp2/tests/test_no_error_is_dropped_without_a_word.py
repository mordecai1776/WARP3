# WARP3/warp2/tests/test_no_error_is_dropped_without_a_word.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_no_error_is_dropped_without_a_word.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/integrity/silence.py (silent_handlers),
#              warp2/record/swallowed.py (noted, counts).
#  Description:
#    Fix 7.6 (check H5): no broad `except: pass` in warp2/ or in the two
#    projects the warp runs every day drops an error without a word — each
#    reports it (swallowed.noted) or says why silence is right. And the
#    reporting itself: said, counted, and never flooding the log.
#  User intention (Andrew, defect rule 7): no silent degradation.
# ============================================================================
from __future__ import annotations

import logging
from pathlib import Path

from warp2.integrity.silence import silent_handlers
from warp2.record import swallowed

ROOT = Path(__file__).resolve().parents[2]
WATCHED = ("warp2", "projects/behemoth_eye", "projects/centering_image")


def test_no_broad_catch_drops_an_error_without_a_word():
    """Intention: every one found is named, so it can be mended where it is."""
    found = []
    for folder in WATCHED:
        for path in sorted((ROOT / folder).rglob("*.py")):
            if not any(p in ("archive", "__pycache__") or p.startswith("_retired") for p in path.parts):
                found += silent_handlers(path, ROOT)
    assert not found, "an error dropped without a word at:\n" + "\n".join(found)


def test_a_catch_with_a_reason_or_a_report_is_not_silent(tmp_path):
    """Intention: a comment on the handler, or any body but pass, is a word."""
    path = tmp_path / "pkg" / "a.py"
    path.parent.mkdir()
    path.write_text("try:\n    x = 1\nexcept Exception:\n    pass\n"
                    "try:\n    x = 1\nexcept Exception:  # Intention: best effort; the caller retries.\n    pass\n"
                    "try:\n    x = 1\nexcept ValueError:\n    pass\n", encoding="utf-8")
    assert silent_handlers(path, tmp_path) == ["pkg/a.py:3"]


def test_a_stepped_past_error_is_said_and_counted_without_flooding(caplog):
    """Intention: said on the 1st, 2nd and 4th time, counted every time."""
    with caplog.at_level(logging.WARNING, logger="warp2.swallowed"):
        seen = [swallowed.noted("tests:flood", ValueError("bad")) for _ in range(5)]
    said = [r for r in caplog.records if "tests:flood" in r.getMessage()]
    assert len(said) == 3
    # Intention (2026-10-15): the count is what `noted` gives back.
    assert seen == [1, 2, 3, 4, 5]
