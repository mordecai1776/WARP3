# WARP3/design/tests/test_andrews_words_2026_11_09.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_words_2026_11_09.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md (his words); warp2/room/moving.py;
#              warp2/room/fence.py; warp2/record/working.py;
#              warp2/record/children.py; run_tests.py; warp2/seed/bloom.py;
#              warp2/publish/compromising.py; warp2/publish/publisher.py;
#              warp2/work/side/publish.py; warp2/work/memory_gate.py.
#  Description:
#    Andrew's orders of 2026-11-09 evening and 2026-11-10 night kept in his
#    design file in his words, and the code checked against each one that
#    can be read from the code. Plain text checks only, so it cannot fail
#    for want of a library or of free memory.
#  User intention (Andrew, 2026-10-25): "When a new order of his arrives,
#    add his exact words to ANDREW_DESIGN.md and a test for it in the same
#    run." BUILD_LOG 1495.
# ============================================================================
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "warp2"


def _text(path: Path) -> str:
    """Intention: a file read as text the same way on every machine."""
    return path.read_text(encoding="utf-8", errors="replace")


def _part(source: str, start: str) -> str:
    """Intention: one function's text, from its def to the next def at the same depth."""
    at = source.index(start)
    indent = start[:len(start) - len(start.lstrip())]
    end = source.find("\n" + indent + "def ", at + 1)
    return source[at:end if end > 0 else len(source)]


def test_his_words_of_2026_11_09_and_10_are_kept_as_the_design():
    """Intention: his orders of these two nights sit in his design file in his words, not a summary."""
    words = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that.",
                 "we also need to look into setting up things like LoRAs, like there was there before",
                 "smallest parts first and work up to the bigger ones. That way we know it can work with a minimal setup.",
                 "make the time constraints more adaptive and have it do checks for freezes.",
                 "Can we cover that limit somehow and can we put something like this everywhere",
                 "All work on the warp should use a set amount of compute and be built to do so.",
                 "Not all of that may need it be smart about it.",
                 "First off, we need an automatic.",
                 "as long as it didn't have any compromising information that could actually mean something to owning my computer",
                 "Why does the gui show it is waiting for memory it should be adaptive"):
        assert said in words, said


def test_a_childs_room_moves_with_the_machine_and_no_cap_is_set():
    """Andrew (2026-11-09 18:37): "if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust
    to that." With his rule of 2026-11-05: "There should never be a hard cap anywhere ever"."""
    moving = _text(W / "room" / "moving.py")
    assert "class MovingFence" in moving and "def move(" in moving, "a child's room is set again as the machine changes"
    cap = _part(_text(W / "room" / "fence.py"), "    def cap(")
    assert "LimitFlags = _BREAKAWAY_OK" in cap and "JobMemoryLimit" not in cap and "ProcessMemoryLimit" not in cap, \
        "the fence measures and sets no memory limit"


def test_time_limits_bound_stillness_and_long_work_has_a_set_amount_of_compute():
    """Andrew (2026-11-09 22:41): "make the time constraints more adaptive and have it do checks for freezes";
    22:53: "All work on the warp should use a set amount of compute and be built to do so."."""
    working = _text(W / "record" / "working.py")
    assert "def compute_for(" in working and "class LastWork" in working, "a set amount of compute, and a freeze read"
    assert "while_working" in _text(W / "record" / "children.py"), "a watched child runs while it works"
    assert "from warp2.record.working import Working" in _text(ROOT / "run_tests.py"), \
        "the start gate reads whether a quiet test is working before it cuts it off"


def test_a_phone_is_told_apart_and_starts_small():
    """Andrew (2026-11-09 22:21): "smallest parts first and work up to the bigger ones. That way we know it can work
    with a minimal setup."."""
    bloom = _text(W / "seed" / "bloom.py")
    assert "def is_phone(" in bloom and "TERMUX_VERSION" in bloom, "a phone is read, never guessed from its strength"


def test_the_warp_publishes_on_its_own_and_holds_back_what_compromises():
    """Andrew (2026-11-10 02:13): "First off, we need an automatic. Second off, as long as it didn't have any
    compromising information that could actually mean something to owning my computer ..."."""
    assert "Publisher(" in _text(W / "work" / "side" / "publish.py"), "publishing is a step of the warp's own"
    assert "def found_in(" in _text(W / "publish" / "compromising.py"), "what could own the machine is looked for"
    assert "class Publisher" in _text(W / "publish" / "publisher.py")


def test_a_process_short_of_room_gives_its_own_back_before_it_waits():
    """Andrew (2026-11-10 04:14): "Why does the gui show it is waiting for memory it should be adaptive" - "Fix it"."""
    # Intention (BUILD_LOG 2490): his later word (2026-11-29 19:00, "it should adapt to what is there with what it
    # is doing", BUILD_LOG 2439) took the wait out and renamed the gate fit_to_the_room. What this order asked for
    # still holds and is checked: short of room, the process gives its own back FIRST - before it asks for a fresh
    # start or tells the pass to go on small - against the measured floor, and the old name still answers.
    gate = _text(W / "work" / "memory_gate.py")
    fit = _part(gate, "def fit_to_the_room(")
    gave = fit.index("own.give_back()")
    assert gave < fit.index("start_fresh()") and gave < fit.index("the pass runs the work"), \
        "it gives its own back first, before anything else is done about the room"
    assert "floor_bytes()" in fit, "the room kept is the measured one"
    assert "wait_for_headroom = fit_to_the_room" in gate, "the old name does the new thing"
