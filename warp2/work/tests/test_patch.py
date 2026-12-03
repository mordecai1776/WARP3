# WARP3/warp2/work/tests/test_patch.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_patch.py
#  Used by   : pytest.
#  Uses      : warp2/work/patch.py.
#  Description:
#    Verify AST traceback mapping, single-function extraction, and safe splicing.
#  User intention (Andrew):
#    Only change the part that was asked about. A patch that silently drops a
#    definition, or that leaves the file uncompilable, is the failure this
#    guards against — so mapping, extraction and splicing are each held on
#    their own.
# ============================================================================
from __future__ import annotations

import pytest
from warp2.work.patch import extract_function, failing_function, is_patchable, splice_function

SAMPLE_CODE = """# A sample module
import math

def first_helper(x: int) -> int:
    return x * 2

def failing_calc(a: int, b: int) -> int:
    # defect here: off by one
    return a + b + 1

def third_helper(y: int) -> int:
    return y - 5
"""

SAMPLE_TRACEBACK = """
Traceback (most recent call last):
  File "test_sample.py", line 10, in test_calc
    assert failing_calc(2, 3) == 5
  File "sample.py", line 8, in failing_calc
    return a + b + 1
AssertionError: assert 6 == 5
"""


def test_failing_function_identifies_target():
    target = failing_function(SAMPLE_CODE, SAMPLE_TRACEBACK, artifact_filename="sample.py")
    assert target == "failing_calc"
    assert is_patchable(SAMPLE_CODE, SAMPLE_TRACEBACK, artifact_filename="sample.py")


def test_extract_function_returns_exact_code():
    code = extract_function(SAMPLE_CODE, "failing_calc")
    assert code is not None
    assert "def failing_calc(a: int, b: int) -> int:" in code
    assert "return a + b + 1" in code
    assert "third_helper" not in code


def test_splice_function_replaces_only_target():
    replacement = "def failing_calc(a: int, b: int) -> int:\n    return a + b\n"
    spliced = splice_function(SAMPLE_CODE, "failing_calc", replacement)
    
    assert "return a + b" in spliced
    assert "return a + b + 1" not in spliced
    # Other functions and comments remain completely intact
    assert "# A sample module" in spliced
    assert "def first_helper" in spliced
    assert "def third_helper" in spliced


def test_splice_refuses_invalid_syntax():
    bad_replacement = "def failing_calc(: broken syntax"
    with pytest.raises(ValueError, match="spliced source failed compilation"):
        splice_function(SAMPLE_CODE, "failing_calc", bad_replacement)


def test_a_part_of_a_file_is_folded_in_not_written_over():
    """WHAT THE CONNECT LANE KEPT BEING REFUSED FOR (#127).

    Intention: a unit asks for one function in a long file to be given a
    caller. A model answers with a short file holding that one function, and
    the gate refuses it for dropping the names it never mentioned — three
    times on one file in one sitting, twelve such units open for a week. A
    candidate that is a part is folded into the file: the function it carries
    replaces its namesake, what it adds is kept, and what it never mentioned
    is left exactly as it was.
    """
    from warp2.work.patch import merged_into

    previous = ("# Pathway   : spot/analysis.py\n"
                "import math\n\n\n"
                "def primary(x):\n    return x * 2\n\n\n"
                "def secondary(y):\n    return y + 1\n\n\n"
                "def render(z):\n    return str(z)\n")
    candidate = ("import json\n\n\n"
                 "def primary(x):\n    return helper(x) * 2\n\n\n"
                 "def helper(x):\n    return json.dumps(x)\n")

    folded = merged_into(previous, candidate)
    assert folded is not None
    # Intention: nothing it never mentioned is lost.
    assert "def secondary(y):" in folded and "def render(z):" in folded
    # Intention: what it changed is changed, and what it added is there.
    assert "return helper(x) * 2" in folded and "def helper(x):" in folded
    # Intention: the import it needs is added, the file's own is kept, and the
    # pathway line stays at the top.
    assert "import json" in folded and "import math" in folded
    assert folded.splitlines()[0].startswith("# Pathway")


def test_a_whole_rewrite_is_left_alone():
    """Intention: a candidate that keeps every name the file had is a rewrite,
    and writing it whole is what was meant. Folding it would be second-guessing
    an answer that answered everything."""
    from warp2.work.patch import merged_into

    previous = "def hold(n):\n    return max(1, n)\n"
    assert merged_into(previous, "def hold(n):\n    return max(2, n)\n") is None
    # Intention: and a candidate about nothing in the file is not a part of it.
    assert merged_into(previous, "def other(n):\n    return n\n") is None


def test_a_part_sent_back_empty_keeps_the_real_body():
    """Intention: a function restated as a stub to show where new code goes never replaces the real one (refused 2026-09-24 and 09-25)."""
    from warp2.work.patch import merged_into
    previous = ("def measured(n):\n    return n * 2\n\n\n"
                "def finest(n):\n    return n + 1\n")
    answer = ("def measured(n):\n    ...\n\n\n"
              "def finest(n):\n    pass\n\n\n"
              "def uses_them(n):\n    return measured(n) + finest(n)\n")
    merged = merged_into(previous, answer, part=True)
    assert "return n * 2" in merged and "return n + 1" in merged
    assert "def uses_them(n):" in merged
    assert "    ...\n" not in merged and "    pass\n" not in merged
    changed = merged_into(previous, "def measured(n):\n    return n * 3\n", part=True)
    assert "return n * 3" in changed and "return n + 1" in changed
