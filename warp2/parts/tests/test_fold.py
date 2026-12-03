# WARP3/warp2/parts/tests/test_fold.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/tests/test_fold.py
#  Used by   : pytest.
#  Uses      : warp2/parts/fold.py.
#  Description:
#    The folded view held to being smooth: the part the work is about is
#    always whole, nearer parts open before farther ones, and more room opens
#    more of the file a part at a time.
#  User intention (Andrew, 2026-09-23): "This should be a smooth system."
# ============================================================================
from __future__ import annotations

from warp2.parts.fold import Fold

SOURCE = ("# header line one\n# header line two\nimport math\n\n\n"
          + "".join(f"def part_{i}(n):\n" + "".join(f"    n += {j}\n" for j in range(8)) + "    return n\n\n\n"
                    for i in range(10))
          + "def curve(n):\n    return part_9(n) + math.pi\n")


def test_a_file_that_fits_is_shown_whole():
    assert Fold(len(SOURCE)).view(SOURCE, focus="curve") == SOURCE


def test_the_focus_is_whole_and_what_it_uses_opens_first():
    """Intention: `curve` uses `part_9`, so part_9 opens before part_0."""
    view = Fold(900).view(SOURCE, focus="curve")
    assert "return part_9(n) + math.pi" in view
    assert "def part_9(n):\n    n += 0" in view
    assert "def part_0(n):  # folded here" in view


def test_more_room_opens_more_a_part_at_a_time():
    """Intention: no step where everything changes at once — each extra part of room opens at most one more part."""
    opened = [Fold(budget).view(SOURCE, focus="curve").count("folded here")
              for budget in range(400, len(SOURCE) + 200, 20)]
    assert opened == sorted(opened, reverse=True)
    assert all(a - b <= 1 for a, b in zip(opened, opened[1:]))
    assert opened[-1] == 0
