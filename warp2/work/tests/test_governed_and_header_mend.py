# WARP2/warp2/work/tests/test_governed_and_header_mend.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_governed_and_header_mend.py
#  Used by   : pytest.
#  Uses      : warp2/work/governed.py, warp2/gate/header_mend.py,
#              warp2/gate/mend.py, warp2/gate/checks.py (the header clause),
#              warp2/record/guards.py (GOVERNED_PATHS).
#  Description:
#    Governed targets are recognised exactly as the guard recognises them,
#    and a file refused only for its header comes back with a header the gate
#    accepts — built from facts, never from nothing.
#  User intention (Andrew, 2026-09-23):
#    "watch for errors and look for places that can be improved."
# ============================================================================
from __future__ import annotations

from warp2.gate.checks import _carries_its_header
from warp2.gate.header_mend import HeaderMend
from warp2.gate.mend import Mend
from warp2.work.governed import governed

SAID = "build was refused for 1 unmet obligation:\n- the file's header is missing used by, uses, description, user intention"
BODY = ('# projects/demo/grid.py\n"""A grid for boards."""\nfrom __future__ import annotations\n\n'
        'import math\n\n\ndef size(n: int) -> int:\n    """Intention: the side of a square board."""\n'
        '    return int(math.sqrt(n))\n')
WANT = {"proves_intention": "a board the games can place pieces on", "intention_source": "stated",
        "target": "projects/demo/grid.py"}


def _tree(tmp_path):
    """Intention: a project with the file and one user of it."""
    root = tmp_path / "WARP2"
    (root / "projects" / "demo").mkdir(parents=True)
    (root / "projects" / "demo" / "grid.py").write_text(BODY, encoding="utf-8")
    (root / "projects" / "demo" / "rules.py").write_text("from grid import size\n", encoding="utf-8")
    return root


def test_governed_matches_the_guard():
    """Intention: the same marks and the same test as warp2/record/guards.py."""
    assert governed("warp2/record/sandbox.py") == "warp2/record/"
    assert governed("warp2\\gate\\contracts.py::obligations") == "warp2/gate/"
    assert governed("projects/game_builder/grid.py") == ""
    assert governed("") == ""


def test_a_header_refusal_is_mended_to_what_the_gate_accepts(tmp_path):
    """THE POINT. The mended file passes the very clause that refused it."""
    root = _tree(tmp_path)
    full = root / "projects" / "demo" / "grid.py"
    mended = HeaderMend(root)(full, BODY, SAID, WANT)
    assert mended is not None
    assert _carries_its_header(mended, WANT) == ""
    assert mended.startswith("# WARP2/projects/demo/grid.py\n")
    assert "projects/demo/rules.py" in mended          # used by: found in the project
    assert "math" in mended                             # uses: its own import
    assert "A grid for boards." in mended               # description: its own docstring
    assert "a board the games can place pieces on" in mended
    assert "# projects/demo/grid.py" not in mended       # the model's first line is replaced
    compile(mended, str(full), "exec")


def test_no_intention_no_header(tmp_path):
    """Intention: nothing is made up. Without the unit's intention it does nothing."""
    root = _tree(tmp_path)
    full = root / "projects" / "demo" / "grid.py"
    assert HeaderMend(root)(full, BODY, SAID, {}) is None


def test_other_refusals_are_left_alone(tmp_path):
    """Intention: only the header refusal is this mend's business."""
    root = _tree(tmp_path)
    full = root / "projects" / "demo" / "grid.py"
    assert HeaderMend(root)(full, BODY, "- parameter declared and never used: size(n)", WANT) is None


def test_mend_carries_the_context_through(tmp_path):
    """Intention: the loop's context reaches the header mend through Mend."""
    root = _tree(tmp_path)
    got = Mend(root).mend("projects/demo/grid.py", BODY, SAID, context=WANT)
    assert got is not None and got["by"] == ["header"]
    assert Mend(root).mend("projects/demo/grid.py", BODY, SAID) is None


def test_the_header_is_only_mended_when_it_is_the_only_refusal(tmp_path):
    """Intention: the header's words must never answer the intention clause for the code."""
    root = _tree(tmp_path)
    full = root / "projects" / "demo" / "grid.py"
    both = ("build was refused for 2 unmet obligations:\n- the file's header is missing uses\n"
            "- the artifact does not mention what it is for; write the thing the intention names")
    assert HeaderMend(root)(full, BODY, both, WANT) is None
