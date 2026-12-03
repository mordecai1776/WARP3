# WARP3/warp2/wise_men/tests/test_a_vote_says_how_its_answer_was_heard.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/tests/test_a_vote_says_how_its_answer_was_heard.py
#  Used by   : pytest; the tiny runner on the Linux VM; CHECK_FIXES.bat.
#  Uses      : warp2/wise_men/ballot.py (vote_read), warp2/wise_men/rounds.py
#              (WiseRound._poll), warp2/store/store.py,
#              warp2/train/training_blocks.py.
#  Description:
#    BUILD_LOG 2278: a wise men ballot says how its text answer was heard -
#    "read" (votes came out), "unread" (an answer came but no vote could be
#    read from it) or "no answer: <why>" (the ask failed, e.g. the house cut
#    it) - and the poll gathers that per voter beside "sent", so a parse
#    rejection is told apart from a cut. Fails on the old code (no "heard"),
#    passes on the new.
#  User intention (Andrew, 2026-10-16): self-improvement must be able to see
#    what each part did; asked by Codex 629 (its question, not Andrew's word).
# ============================================================================
from __future__ import annotations

import json
import re

from warp2.wise_men.ballot import vote_read

ITEMS = ["What is 7 times 8? 56.", "What is 7 times 8? 54."]


class Cut(TimeoutError):
    """Intention: the error the house client raises when it cut an answer, carrying the attempt's id."""

    def __init__(self, request_id: str) -> None:
        super().__init__("the house cut the answer at the asker's wait of 600s")
        self.request_id = request_id


class MixedFleet:
    """Intention: "a" votes properly, "b" answers with words no vote can be read from, "c" is cut by the house."""

    def __init__(self) -> None:
        self.last = {}

    def names(self, kind: str = "") -> list:
        return ["a", "b", "c"]

    def room_for_prompt(self, name: str) -> int:
        return 0

    def request_id_of(self, name: str) -> str:
        return self.last.get(name, "")

    def ask(self, name: str, prompt: str) -> str:
        self.last[name] = f"id-{name}"
        if name == "c":
            raise Cut("id-c")
        if name == "b":
            return "I think the first one is better."
        items = re.findall(r"^(\d+)\. (.*)$", prompt, flags=re.MULTILINE)
        return json.dumps({"correct": {at: 0.5 for at, _ in items}})


def test_read_unread_and_cut_are_told_apart():
    fleet = MixedFleet()
    assert vote_read(fleet, "a", "Judge these.", "answers", ITEMS)["heard"] == "read"
    unread = vote_read(fleet, "b", "Judge these.", "answers", ITEMS)
    assert unread["ballot"] == {} and unread["heard"] == "unread" and unread["sent"] == "id-b"
    cut = vote_read(fleet, "c", "Judge these.", "answers", ITEMS)
    assert cut["ballot"] == {} and cut["heard"].startswith("no answer: ") and "cut" in cut["heard"]


def test_the_poll_gathers_how_each_voter_was_heard(tmp_path):
    from warp2.store.store import Store
    from warp2.train.training_blocks import TrainingBlockIngestor
    from warp2.wise_men.rounds import WiseRound
    roster = [{"name": n, "legacy": True} for n in ("a", "b", "c")]
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    ingestor = TrainingBlockIngestor(state, store=Store(state / "store.db"))
    counted = WiseRound(state, MixedFleet(), roster, ingestor)._poll("Judge these.", "answers", ITEMS)
    heard = counted["heard"]
    assert heard["a"] == "read" and heard["b"] == "unread" and heard["c"].startswith("no answer: ")
    assert counted["sent"] == {"a": "id-a", "b": "id-b", "c": "id-c"}
