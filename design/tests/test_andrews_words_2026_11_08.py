# WARP3/design/tests/test_andrews_words_2026_11_08.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_11_08.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md (his words); warp2/work/memory_gate.py;
#              warp2/work/background_room.py.
#  Description:
#    Andrew's two orders of 2026-11-08 kept in his design file in his words,
#    and the code checked against the one that can be read from the code:
#    the room the warp leaves for the rest of the machine is measured, not
#    a set number. Plain text checks only, so it cannot fail for want of a
#    library or of free memory.
#  User intention (Andrew, 2026-10-25): "When a new order of his arrives,
#    add his exact words to ANDREW_DESIGN.md and a test for it in the same
#    run." (Andrew, 2026-11-08 15:39): "we are going to always have
#    something running in the background". BUILD_LOG 1443.
# ============================================================================
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _text(path: Path) -> str:
    """Intention: a file read as text the same way on every machine."""
    return path.read_text(encoding="utf-8", errors="replace")


def test_his_words_of_2026_11_08_are_kept_as_the_design():
    """Intention: both of his 2026-11-08 orders sit in his design file in his words, not a summary."""
    words = _text(ROOT / "design" / "ANDREW_DESIGN.md").lower()
    for said in ("training should always fall to what is best",
                 "it needs to be an adaptive system to where it can run full tilt",
                 "at least leave enough for a simple game like oxygen not included to run in the background",
                 "we are going to always have something running in the background"):
        assert said in words, said


def test_the_room_left_for_the_machine_is_measured_not_set():
    """Intention (Andrew, 2026-11-08: "it needs to be an adaptive system"): the floor the warp keeps free asks
    the measured background room first; a set number stands only while nothing has been measured."""
    gate = _text(ROOT / "warp2" / "work" / "memory_gate.py")
    floor = gate[gate.index("def floor_bytes"):]
    floor = floor[:floor.index("\ndef ", 1)]
    assert "background_room().needed()" in floor, "the floor must ask the measured room"
    assert (ROOT / "warp2" / "work" / "background_room.py").is_file()
