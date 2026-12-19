# WARP3/warp2/control/tests/test_an_audit_heading_closes_a_fix_entry.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_an_audit_heading_closes_a_fix_entry.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/reload_wait_count.py (why_said).
#  Description:
#    Muse's check-1 fixture (Muse 4007/4009): a "### Codex worker audit" heading closes the fix entry above it, so a
#    file named only in a no-edit audit is not said; the audit host with a fix line under it counts once. Check 2: a
#    "## NNNN" number used twice since the wait began is said as a fault. Fails on the old code (other.py was
#    credited to 3082; no fault was said). BUILD_LOG 3076.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes; limits come from what is
#    measured, so the measure must not lie.
# ============================================================================
from __future__ import annotations

import time

from warp2.control.reload_wait_count import why_said

FIXTURE = """## 3080 — plain entry (2026-12-19, Claude)
names warp2/a.py only.

### Codex worker audit1050 — trial repaired (2026-12-19 CST)
## 3081 — fix: trial.py first line repaired (2026-12-19, Codex)
Changed warp2/work/trial.py.

## 3082 — fix: beat stops lying (2026-12-19, Claude)
Changed warp2/beat.py.

### Codex worker audit1051 — audit only (2026-12-19 CST)
No own source edits. Read warp2/other.py.
"""
FILES = ["work/trial.py", "beat.py", "a.py", "other.py"]
FIRST_SEEN = time.mktime((2026, 12, 19, 12, 0, 0, 0, 0, 0))


def test_an_audit_after_a_fix_entry_is_not_read_as_its_body(tmp_path):
    """Intention: other.py, named only by a no-edit audit, is not said; host+fix line 3081 is counted once."""
    log = tmp_path / "BUILD_LOG.md"
    log.write_text(FIXTURE, encoding="utf-8")
    said = why_said(log, FILES, FIRST_SEEN)
    assert said["said_fix"] == ["work/trial.py", "beat.py"]
    assert said["not_said"] == ["a.py", "other.py"]
    assert said["entries"] == ["3081", "3082"]
    assert "fault" not in said


def test_a_number_used_twice_is_said_as_a_fault(tmp_path):
    """Intention: two entries sharing 3082 show as a fault, not a silent merge."""
    log = tmp_path / "BUILD_LOG.md"
    log.write_text(FIXTURE + "\n## 3082 — another builder's entry (2026-12-19, Codex)\nChanged warp2/c.py.\n",
                   encoding="utf-8")
    said = why_said(log, FILES, FIRST_SEEN)
    assert said["fault"] == "BUILD_LOG number used more than once since the wait began: 3082"
