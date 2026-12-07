# WARP3/warp2/integrity/tests/test_the_flagged_files_keep_his_header_and_notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/integrity/tests/test_the_flagged_files_keep_his_header_and_notes.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py.
#  Description:
#    BUILD_LOG 2703 - check_changed_source (seq 24150) named three files as
#    breaking: growing.py's two `change` parts had no intention note, and two
#    house tests had headers without the padded field names. Each file now
#    passes the same rule the tree and the gate use.
#  User intention (Andrew): an intention note on every part and his file
#    header on every file.
# ============================================================================
from pathlib import Path

import pytest

from warp2.integrity.discipline import bare_parts, header_problems

ROOT = Path(__file__).resolve().parents[3]

FILES = (
    "projects/behemoth_eye/eye/growing.py",
    "warp2/house/tests/test_a_failed_answer_keeps_its_ram_low.py",
    "warp2/house/tests/test_a_failed_answer_keeps_only_measured_counts.py",
)


# Intention: the file keeps his header and notes.
@pytest.mark.parametrize("rel", FILES)
def test_the_file_keeps_his_header_and_notes(rel):
    path = ROOT / rel
    assert header_problems(path, ROOT) == []
    assert bare_parts(path, ROOT) == []
