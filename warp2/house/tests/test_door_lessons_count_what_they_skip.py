# WARP3/warp2/house/tests/test_door_lessons_count_what_they_skip.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_door_lessons_count_what_they_skip.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/house/door_lessons.py, warp2/train/outputs.py.
#  Description:
#    Each read of the door lessons counts the door rows it taught and the ones
#    it passed over, by reason, and writes that as one line in
#    state/training/door_lessons.jsonl (BUILD_LOG 2397). Before, a turn with
#    no door lessons could not tell "tried and skipped" from "none there".
#    Each line also names the process (pid) and the code that asked (caller),
#    BUILD_LOG 2403.
#  User intention (Andrew, 2026-11-15 13:59): the LoRAs were put back "to make
#    the models work with the dehydrated tag system".
# ============================================================================
from __future__ import annotations

import json
import os

from warp2.house.door_lessons import DoorLessons
from warp2.train.outputs import Outputs

PROMPT = 'KEY\n[[say "Question: what is a heap?"] prompt]'


def test_counts_say_what_was_taught_and_why_the_rest_was_not(tmp_path):
    """Intention: one taught, one code passed over, one repeat of the same question - each counted under its name."""
    outputs = Outputs(tmp_path)
    outputs.keep("m", PROMPT, "A heap is a tree kept in order.", kind="door", about="not tags")
    outputs.keep("m", PROMPT, "A heap again.", kind="door", about="not tags")
    outputs.keep("m", PROMPT + '\n[[say "two"] prompt]', "#hidden_100", kind="door", about="not tags")
    door = DoorLessons(tmp_path)
    assert len(door.lessons()) == 1
    assert door.counts["taught"] == 1
    assert door.counts["says_nothing"] == 1
    assert door.counts["same_question"] == 1


def test_each_read_writes_one_line_of_counts(tmp_path):
    """Intention: the counts are kept on disk, one line a read, even when nothing was there to teach."""
    DoorLessons(tmp_path).lessons()
    DoorLessons(tmp_path).lessons()
    lines = (tmp_path / "training" / "door_lessons.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["taught"] == 0


def test_each_counts_line_names_the_process_and_the_caller(tmp_path):
    """Intention (BUILD_LOG 2403): the line says which pid read and which code asked, given or found by itself."""
    DoorLessons(tmp_path).lessons()
    DoorLessons(tmp_path).lessons(caller="warp2.house.tag_lessons:lessons")
    lines = [json.loads(x) for x in (tmp_path / "training" / "door_lessons.jsonl").read_text(encoding="utf-8").splitlines()]
    assert lines[0]["pid"] == os.getpid()
    assert lines[0]["caller"].endswith(":test_each_counts_line_names_the_process_and_the_caller")
    assert lines[1]["caller"] == "warp2.house.tag_lessons:lessons"
