# WARP3/warp2/house/tests/test_a_door_answer_that_says_nothing_is_not_taught.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_door_answer_that_says_nothing_is_not_taught.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/house/door_lessons.py, warp2/train/outputs.py.
#  Description:
#    A door answer that is only a model's inside code ("#hidden_100"), one bare
#    <token>, or a line of the prompt said back is not taught to the LoRAs;
#    real words and real tags still are. Measured 2026-11-20: such answers were
#    taught as right, and the models came to answer every question with a code.
#  User intention (Andrew, 2026-11-15 13:59): the LoRAs were put back "to make
#    the models work with the dehydrated tag system".
# ============================================================================
from __future__ import annotations

from warp2.house.door_lessons import DoorLessons, says_nothing
from warp2.train.outputs import Outputs

PROMPT = 'KEY\n[[say "You are judging one piece of work."] prompt]\n[[say "Question: what is a heap?"] prompt]'


def test_codes_bare_tokens_and_echoes_say_nothing():
    """Intention: the junk seen in the record is caught; real words are not."""
    for junk in ("#hidden_100", '#"', "#", "#decide:_gate_accepts:_accept", "<wt:709033>", "<tags>",
                 "You are judging one piece of work.", "  "):
        assert says_nothing(PROMPT, junk), junk
    for real in ("A heap is a tree kept in order.", '{"belongs": true, "why": "same job"}', "yes"):
        assert not says_nothing(PROMPT, real), real


def test_only_real_answers_become_lessons(tmp_path):
    """Intention: of four kept door exchanges, the code and the echo are passed over; words and tags are taught."""
    outputs = Outputs(tmp_path)
    asks = [("#hidden_100", "not tags"), ("You are judging one piece of work.", "not tags"),
            ("A heap is a tree kept in order.", "not tags"), ('[[is "tree"] heap]', "taken")]
    for at, (answer, about) in enumerate(asks):
        outputs.keep("m", PROMPT + f"\n[[say \"turn {at}\"] prompt]", answer, kind="door", about=about)
    taught = [lesson["answer"] for lesson in DoorLessons(tmp_path).lessons()]
    assert len(taught) == 2
    assert any("A heap is a tree kept in order." in answer for answer in taught)
    assert '[[is "tree"] heap]' in taught
