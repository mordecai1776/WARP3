# WARP3/design/tests/test_no_new_faults.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_no_new_faults.py
#  Used by   : CHECK_FIXES.bat (every worker), the start gate.
#  Uses      : warp2/builders/faults.py, design/plans/faults_baseline.json.
#  Description:
#    No worker adds a fault of the kinds the sweep found (design/plans/AUDIT_2026-11-07.md): an error caught and a
#    default used in its place; a wrong shape or missing measure replaced by a number; a cap or count standing in
#    for a measurement; a kept JSON file read or written outside warp2/record/kept_file.py. The baseline holds the
#    faults that were there on 2026-11-07; the count per file and kind may only go down. A line that is one of
#    these on purpose says so: "# fault: ok <why>".
#  User intention (Andrew, 2026-11-07 04:01): "set the automation for Claude to look for errors like these and
#    other common errors that are being made within the construction of the warp ... make sure that all of the
#    automations follow that."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from warp2.builders import faults  # noqa: E402


def test_no_fault_of_the_known_kinds_was_added():
    """Intention: every fault beyond the baseline is named with its file, kind and lines; none is the pass."""
    found = faults.tree_faults(ROOT)
    new = faults.new_against(found, faults.read_baseline(ROOT))
    said = "\n".join(f"{path} {kind}: {now} (baseline {allowed})\n  " + "\n  ".join(lines[:8])
                     for path, kind, now, allowed, lines in new)
    assert not new, ("a fault of a known kind was added - fix it at the cause, or mark the line '# fault: ok <why>' "
                     "with a real reason:\n" + said)


def test_the_checker_sees_each_kind(tmp_path):
    """Intention: one file with one of each kind; the checker names all four and skips a marked line."""
    code = (
        "import json\n"
        "MOST_THINGS = 8\n"
        "def f(x, path):\n"
        "    y = x if isinstance(x, dict) else {}\n"
        "    z = x.get('loss', 0.0)\n"
        "    try:\n"
        "        return json.loads(path.read_text(encoding='utf-8'))\n"
        "    except Exception:\n"
        "        return {}\n"
        "    w = x[:50]  # fault: ok a page of the record, said in the note\n"
    )
    file = tmp_path / "one.py"
    file.write_text(code, encoding="utf-8")
    kinds = sorted({kind for kind, _, _ in faults.faults_in(file)})
    assert kinds == ["except_default", "kept_file", "set_number", "shape_default"]
    assert not any(line == 10 for _, line, _ in faults.faults_in(file))
