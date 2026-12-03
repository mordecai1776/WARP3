# WARP3/warp2/capability/tests/test_parts_first_keeps_to_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/test_parts_first_keeps_to_its_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/capability/components.py (Prerequisites), projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    Before a task is tried, the known parts of its classes are taught (bottom up). That teaching keeps to the
#    step's turn: once the turn is over it stops between classes, after at least one class was taught; the
#    classes not reached keep their parts untaught for the next try. With no turn open, every class is taught.
#  User intention (Andrew, 2026-11-09): "All work on the warp should use a set amount of compute and be built to
#    do so." (BUILD_LOG 2455: try_eye_on_tasks was given 16.95 s and ran 30+ minutes teaching ten classes.)
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.turn_clock import turn  # noqa: E402
from warp2.capability.components import Prerequisites  # noqa: E402

CLASSES = ["airplane", "bird", "ship"]


class _Search:
    """Intention: a stand-in component search: every class has one untaught part; teaching it is recorded."""

    def __init__(self):
        self.taught = []
        self.book = SimpleNamespace(untaught=lambda concept: [concept.split(": ")[-1] + " part"])

    def missing(self, eye_book, concept, parts):
        return list(parts)

    def teach(self, eye_book, concept, parts):
        self.taught.append(concept)
        return {"taught": {p: 3 for p in parts}}


def test_a_turn_already_over_teaches_one_class_and_stops():
    """Intention: fails on the old code (all three classes taught); one class, then the turn is kept."""
    search = _Search()
    with turn(1e-9):
        done = Prerequisites(".", ".", search=search).first(None, "task: t", CLASSES)
    assert search.taught == ["task: t: airplane"] and list(done) == ["task: t: airplane"]


def test_with_no_turn_open_every_class_is_taught():
    """Intention: outside a turn nothing changes - every class with untaught parts is taught."""
    search = _Search()
    done = Prerequisites(".", ".", search=search).first(None, "task: t", CLASSES)
    assert search.taught == [f"task: t: {c}" for c in CLASSES] and len(done) == 3


def test_a_turn_with_time_left_teaches_every_class():
    """Intention: a turn not yet over does not cut the teaching short."""
    search = _Search()
    with turn(3600):
        Prerequisites(".", ".", search=search).first(None, "task: t", CLASSES)
    assert len(search.taught) == 3
