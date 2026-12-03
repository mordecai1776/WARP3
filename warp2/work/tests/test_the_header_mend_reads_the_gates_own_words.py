# WARP3/warp2/work/tests/test_the_header_mend_reads_the_gates_own_words.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_header_mend_reads_the_gates_own_words.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/gate/checks.py (the header clause and the unchanged
#              clause, for their real words), warp2/gate/header_mend.py,
#              warp2/gate/mend.py.
#  Description:
#    The header mend runs on the refusal the gate really writes today
#    ("the file's header: first line should be ..."), also when the same
#    refusal says the copy was byte-identical. It still does nothing when
#    anything else was refused.
#  User intention (Andrew):
#    "The pathway of the file should be at the top of every file." And
#    2026-10-16: get everything in working order. Measured 2026-11-28: 12
#    header-only jobs refused, 1400-2800 s each, because the mend's trigger
#    words no longer matched the gate's (BUILD_LOG 2363).
# ============================================================================
from __future__ import annotations

from warp2.gate.checks import _carries_its_header, _changes_something
from warp2.gate.header_mend import HeaderMend, only_the_header
from warp2.gate.mend import Mend

TARGET = "projects/demo/tests/test_grid.py"
BODY = "import os\n\n\ndef test_size():\n    \"\"\"Assert the side.\"\"\"\n    assert os.sep\n"
WANT = {"proves_intention": "bring a test up to a rule it was made before",
        "intention_source": "practice", "target": TARGET, "previous": BODY}


def _said() -> str:
    """Intention: the refusal exactly as the gate writes it, built from the gate's own clauses."""
    reasons = [_carries_its_header(BODY, WANT), _changes_something(BODY, WANT)]
    assert all(reasons), "both clauses refuse the unchanged copy"
    return (f"update_test was refused for {len(reasons)} unmet obligations:\n"
            + "\n".join("- " + r for r in reasons))


def _tree(tmp_path):
    """Intention: a project holding the one test file."""
    root = tmp_path / "WARP3"
    (root / "projects" / "demo" / "tests").mkdir(parents=True)
    (root / TARGET).write_text(BODY, encoding="utf-8")
    return root


def test_the_gates_real_header_words_are_the_header():
    """Intention: the reason the gate writes today counts as the header, alone or with 'byte-identical'."""
    assert only_the_header(_said())
    assert only_the_header("- " + _carries_its_header(BODY, WANT))


def test_byte_identical_alone_or_with_other_work_is_not_mended():
    """Intention: 'unchanged' alone is not a header refusal, and other unmet work still blocks the mend."""
    assert not only_the_header("- " + _changes_something(BODY, WANT))
    other = _said() + "\n- the design test does not mention what it proves; state the intention it is testing"
    assert not only_the_header(other)
    assert not only_the_header("")


def test_the_refused_copy_is_mended_to_what_the_gate_accepts(tmp_path):
    """THE POINT: the very refusal that sank test_gui.py comes back with a header the gate passes."""
    root = _tree(tmp_path)
    got = Mend(root).mend(TARGET, BODY, _said(), WANT)
    assert got is not None and "header" in got["by"]
    mended = got["content"]
    assert mended.startswith("# WARP3/" + TARGET + "\n")
    assert _carries_its_header(mended, WANT) == ""
    assert _changes_something(mended, WANT) == ""
    assert "def test_size" in mended
    assert HeaderMend(root)(root / TARGET, BODY, _said(), {"target": TARGET}) is None, "no intention, no header"
