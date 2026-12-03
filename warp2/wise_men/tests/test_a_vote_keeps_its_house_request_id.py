# WARP3/warp2/wise_men/tests/test_a_vote_keeps_its_house_request_id.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/tests/test_a_vote_keeps_its_house_request_id.py
#  Used by   : pytest; the tiny runner on the Linux VM; CHECK_FIXES.bat.
#  Uses      : warp2/wise_men/ballot.py (vote_read), warp2/wise_men/rounds.py
#              (WiseRound._poll), warp2/store/store.py,
#              warp2/train/training_blocks.py.
#  Description:
#    BUILD_LOG 2277: a wise men ballot keeps the id of the house attempt its
#    text ask was ("sent") - from the fleet when the voter answered, from the
#    error when the house cut it - and the poll gathers them per voter, so a
#    vote the house cut can be paired by id with the house's residency line.
#    A fleet that keeps no ids gives no "sent". Fails on the old code (no
#    "sent" anywhere), passes on the new.
#  User intention (Andrew, 2026-10-16): self-improvement must be able to see
#    what each part did; asked by Codex 627 / Grok 800 (their question, not
#    Andrew's word).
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


class IdFleet:
    """Intention: a fleet that keeps the house id of each model's last attempt; "c" is cut every time."""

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
        items = re.findall(r"^(\d+)\. (.*)$", prompt, flags=re.MULTILINE)
        return json.dumps({"correct": {at: 0.5 for at, _ in items}})


class NoIds(IdFleet):
    """Intention: the same fleet with no ids kept."""

    request_id_of = None


def test_an_answered_and_a_cut_vote_each_keep_their_id():
    assert vote_read(IdFleet(), "a", "Judge these.", "answers", ITEMS)["sent"] == "id-a"
    cut = vote_read(IdFleet(), "c", "Judge these.", "answers", ITEMS)
    assert cut["ballot"] == {} and cut["sent"] == "id-c"
    fleet = NoIds()
    fleet.request_id_of = None
    assert "sent" not in vote_read(fleet, "a", "Judge these.", "answers", ITEMS)


def test_the_poll_gathers_each_voters_id(tmp_path):
    from warp2.store.store import Store
    from warp2.train.training_blocks import TrainingBlockIngestor
    from warp2.wise_men.rounds import WiseRound
    roster = [{"name": n, "legacy": True} for n in ("a", "b", "c")]
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    ingestor = TrainingBlockIngestor(state, store=Store(state / "store.db"))
    counted = WiseRound(state, IdFleet(), roster, ingestor)._poll("Judge these.", "answers", ITEMS)
    assert counted["sent"] == {"a": "id-a", "b": "id-b", "c": "id-c"}
