# WARP2/warp2/refine/tests/test_a_built_dataset_counts_as_read.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/tests/test_a_built_dataset_counts_as_read.py
#  Used by   : pytest.
#  Uses      : warp2/refine/wants.py (Wants.times_read), warp2/refine/ledger.py.
#  Description:
#    A topic counts as read whether its dataset came from the hub or was
#    built from the warp's own examples, so it weighs less each time and
#    other wants get their turn.
#  User intention (Andrew, 2026-09-23): "constantly looking for new things to
#    learn". 2026-10-09, "ok lets get it done" — fix 5.6 of
#    claude/warp2_fix_plan_2026_10_09.md (R4: one built topic refined every
#    27 minutes for 10 hours, in every modality).
# ============================================================================
from __future__ import annotations

import json

from warp2.refine.wants import Wants


def test_built_runs_count_as_reads(tmp_path):
    """Intention: only "hub:" runs were counted, so a built topic never got lighter."""
    ledger = tmp_path / "refine" / "ledger.jsonl"
    ledger.parent.mkdir(parents=True)
    rows = [{"name": "built:python release cycle|image"}, {"name": "built:python release cycle|text"},
            {"name": "hub:python unit tests|any"}]
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    read = Wants(tmp_path, None).times_read()
    assert read == {"python release cycle": 2, "python unit tests": 1}
