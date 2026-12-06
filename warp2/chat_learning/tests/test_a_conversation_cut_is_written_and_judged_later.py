# WARP3/warp2/chat_learning/tests/test_a_conversation_cut_is_written_and_judged_later.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/tests/test_a_conversation_cut_is_written_and_judged_later.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/chat_learning/cuts.py (CutRecord, line_for), warp2/chat_learning/lessons.py (see),
#              projects/behemoth_eye/eye/conversation_look.py (ConversationCut), projects/behemoth_eye/eye/warp_eye.py
#              (EyeBook), warp2/work/side/turn_judge.py (JudgeTurnsStep, CUT_VERB), warp2/train/outputs.py (Outputs).
#  Description:
#    A response's history is a cut of its conversation; each cut is written down with what was kept, what was left
#    out and the response; the judge step reads the cuts it has not seen, and its word on each is kept beside the
#    cuts and goes on the Eye's record.
#  User intention (Andrew, 2026-12-05 22:54): "The history should be a cut of the conversation and that should be
#    something that is judged later." BUILD_LOG 2718.
# ============================================================================
"""A conversation's history cut is written down and judged later."""
from __future__ import annotations

import json


def test_a_cut_is_written_with_what_was_kept_and_left_out(tmp_path):
    """Intention: one line a cut, its own key; read from where the judging stands; the line a judge reads says it."""
    from warp2.chat_learning.cuts import CutRecord, line_for
    record = CutRecord(tmp_path)
    assert not record.waiting(0)
    row = record.add("c1", ["hi", "about the cat", "what colour is it"], 1, "since the subject", "it is black",
                     ["answer"], "model:a")
    assert row["key"] == "cut:0" and row["history"] == ["about the cat", "what colour is it"]
    assert row["left_out"] == ["hi"]
    record.add("c1", ["hi"], 0, "since the subject", "hello", [], "eye")
    assert record.waiting(1) and not record.waiting(2)
    found, at = record.since(1, 5)
    assert at == 2 and [one["key"] for one in found] == ["cut:1"]
    said = line_for(row, 10 ** 6)
    assert said.startswith("HISTORY CUT: turns 2-3 of 3") and "Left out: hi" in said and "it is black" in said


def test_one_turn_is_its_own_cut_and_a_cut_is_inside_the_conversation(tmp_path):
    """Intention: the Eye's own way of telling things apart gives where the cut starts; it learns nothing doing it."""
    from projects.behemoth_eye.eye.conversation_look import ConversationCut
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    warp = EyeBook(tmp_path / "state", device="cpu").warp
    pieces = [warp.piece(text, WEB) for text in ("hi", "the cat is black", "the cat sleeps", "what time is it")]
    cut = ConversationCut(warp.eye)
    pairs = set(warp.eye.concepts.pairs)
    assert cut.start(pieces[:1]) == 0
    start = cut.start(pieces)
    assert 0 <= start <= 3 and cut.start(pieces) == start
    assert set(warp.eye.concepts.pairs) == pairs


def test_every_response_looked_at_writes_its_cut(tmp_path):
    """Intention: two candidate answers - two cuts written, and the step keeps where its cut started."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.chat_learning import lessons
    from warp2.chat_learning.cuts import CutRecord
    book = EyeBook(tmp_path / "state", device="cpu")
    user = {"role": "user", "text": "hi", "speaker": "user"}
    simulation = {"turns": [user, {"role": "assistant", "text": "hello there", "speaker": "a"}],
                  "steps": [{"context": [user], "chosen": "model:a", "candidates": {
                      "model:a": {"text": "hello there", "speaker": "a", "agreed": [{"name": "greeting", "weight": 1.0}]},
                      "model:b": {"text": "what time", "speaker": "b", "agreed": []}}}]}
    record = CutRecord(tmp_path / "chat")
    with turn(60.0):
        looked = lessons.see(book.warp, simulation, seconds=60.0, cuts=record)
    assert looked == 2 and simulation["steps"][0]["cut"] == 0
    found, _at = record.since(0, 5)
    assert [one["response"] for one in found] == ["hello there", "what time"] and found[0]["agreed"] == ["greeting"]


class _Shared:
    """Intention: what the judge step reads of the runner - the state folder; no tree, no loop."""

    def __init__(self, state) -> None:
        """Intention: a state folder; nothing told yet."""
        self.state, self.root, self.loop, self.told = state, None, None, []

    def tell(self, said: str, **more) -> None:
        """Intention: what the step said, kept to be read."""
        self.told.append(said)


def test_the_judge_reads_the_cuts_and_its_word_is_kept_beside_them(tmp_path):
    """Intention: the cut is a line for the judge; its verdict is kept by the cut's key and goes on the Eye's
    record; the judging's place moves so it is not read again."""
    from warp2.chat_learning.cuts import VERDICTS, CutRecord
    from warp2.train.outputs import Outputs
    from warp2.work.side.turn_judge import JudgeTurnsStep

    class Judge(JudgeTurnsStep):
        """Intention: one stand-in judge whose answer is handed in."""

        def names(self) -> list:
            """Intention: one model takes the seat."""
            return ["small"]

        def room(self, judge: str) -> int:
            """Intention: a stand-in model's prompt room, in characters."""
            return 40000   # fault: ok a stand-in model's prompt room, in characters

        def ask(self, judge: str, prompt: str) -> str:
            """Intention: the prompt kept; the verdict handed in."""
            self.asked = prompt
            return "1. FAILED - the cut left out the question"

    state = tmp_path / "state"
    CutRecord(state / "chat_learning").add("c1", ["what colour is the cat", "black?"], 1, "since the subject",
                                           "yes", [], "eye")
    step = Judge(_Shared(state))
    assert step.behind()
    said = step.body()
    assert said["judged"] == 1 and said["failed"] == 1 and "HISTORY CUT" in step.asked
    with (state / "chat_learning" / VERDICTS).open(encoding="utf-8") as rows:
        verdicts = [json.loads(line) for line in rows if line.strip()]
    assert verdicts == [{"key": "cut:0", "verdict": "FAILED", "why": "the cut left out the question", "judge": "small"}]
    graded = [row for row in Outputs.for_state(state).rows("graded") if row.get("target") == "cut:0"]
    assert graded and graded[0]["passed"] is False
    assert step.kept()["cuts_at"] == 1 and not step.behind()
