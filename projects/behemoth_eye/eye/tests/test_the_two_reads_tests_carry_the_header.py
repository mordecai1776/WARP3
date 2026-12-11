# WARP3/projects/behemoth_eye/eye/tests/test_the_two_reads_tests_carry_the_header.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_two_reads_tests_carry_the_header.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (header_problems_text).
#  Description:
#    The warp's changed-source check (check_changed_source, 2026-12-09 18:21 UTC) named two Eye tests as
#    "breaking" because their header lacked Pathway / Used by / Uses / Description / User intention. Each now
#    carries the full header. Fails on the old files (5 problems each).
#  User intention (Andrew: his file header on every file; BUILD_LOG 2828).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from warp2.integrity.discipline import header_problems_text  # noqa: E402

NAMED = ["projects/behemoth_eye/eye/ladder/tests/test_a_picture_look_is_read_two_ways.py",
         "projects/behemoth_eye/eye/tests/test_a_picture_lesson_uses_both_reads.py"]


# Intention: each named eye test carries the full header.
def test_each_named_eye_test_carries_the_full_header():
    for rel in NAMED:
        assert header_problems_text((ROOT / rel).read_text(encoding="utf-8"), rel) == [], rel
