# WARP2/warp2/tests/test_project_files_keep_the_rule.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tests/test_project_files_keep_the_rule.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/integrity/project_debt.py (scan, Debt).
#  Description:
#    Fix 7.3 (check H2): every project file keeps the tree's rules — the
#    pathway line, the header, a note on every part — unless it is on the
#    grandfathered list (docs/project_rule_debt.json), and a listed file may
#    not get worse than it was let off with.
#  User intention (Andrew, 2026-09-23): grandfather what is already there,
#    and mend it in turn; nothing new is let in without the rules.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.integrity.project_debt import Debt, scan

ROOT = Path(__file__).resolve().parents[2]


def test_no_project_file_breaks_the_rules_beyond_what_it_was_let_off_with():
    """Intention: a new project file keeps the rules; an old one only gets better."""
    breaking = Debt(ROOT).breaking(scan(ROOT))
    assert not breaking, "\n".join(f"{rel}: {why}" for rel, why in sorted(breaking.items()))
