# WARP2/design/tests/test_andrews_words_2026_11_10_everywhere.py
#
# ============================================================================
#  Pathway   : WARP2/design/tests/test_andrews_words_2026_11_10_everywhere.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md (his words); warp2/work/side/turns.py;
#              projects/behemoth_eye/eye/warp_eye.py; warp2/train/block_pairs.py.
#  Description:
#    Andrew's order of 2026-11-10 that every step works inside its turn and
#    keeps what it did, kept in his design file in his words, and the three
#    places it was built checked from the code. Plain text checks only.
#  User intention (Andrew, 2026-10-25): "When a new order of his arrives,
#    add his exact words to ANDREW_DESIGN.md and a test for it in the same
#    run." (Andrew, 2026-11-10 17:10): "Put it in everywhere". BUILD_LOG 1500.
# ============================================================================
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _text(*parts: str) -> str:
    """Intention: a file of the tree read as text the same way on every machine."""
    return ROOT.joinpath(*parts).read_text(encoding="utf-8", errors="replace")


def test_his_words_of_2026_11_10_on_turns_are_kept_as_the_design():
    """Intention: his words sit in his design file as he sent them, not a summary."""
    words = _text("design", "ANDREW_DESIGN.md").lower()
    for said in ("i told you things save so that loss doesn't happen",
                 "it should be built to avoid that to begin with",
                 "put it in everywhere",
                 "let's just get the eye working",
                 "if it does not use the concept network pairs it is wrong and useless",
                 "it learns slower because it only has 60 concepts",
                 "grammar, misspelled words, intention of actions, and the words themselves",
                 "not to mention inflection and thousands of other things",
                 "it should be making a concept pair for each word",
                 "it should train on each one of those concepts before it tries to make a reply",
                 "you just have to show it examples of where it is used and how it is used"):
        assert said in words, said


def test_every_child_body_runs_inside_its_steps_turn():
    """Intention ("Put it in everywhere"): the one door wraps a child body in its step's turn."""
    run = _text("warp2", "work", "side", "turns.py")
    run = run[run.index("def _run("):]
    assert "ClockedChild(body, self._turn_seconds(step))" in run
    assert "with turn(self.seconds)" in _text("warp2", "work", "side", "clocked_child.py")


def test_a_lesson_reads_its_clock_and_saves_as_it_goes():
    """Intention ("things save so that loss doesn't happen"; "going over what is expected"): the Eye's lesson
    asks whether its reading is done by the turn, and saves inside the reading loop."""
    eye = _text("projects", "behemoth_eye", "eye", "warp_eye.py")
    learn = eye[eye.index("    def learn("):]
    learn = learn[:learn.index("\n    def ", 1)]
    assert "self._reading_is_done(" in learn
    assert "self.warp.save()" in learn


def test_the_block_teaching_starts_no_domain_after_its_turn():
    """Intention: the block teaching asks the turn before each further domain."""
    teach = _text("warp2", "train", "block_pairs.py")
    teach = teach[teach.index("    def teach("):]
    assert "self._turn_is_over()" in teach[:teach.index("\n    def ", 1)]
