# WARP3/warp2/wise_men/tests/test_the_wise_men_read_correct_by_chance.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/tests/test_the_wise_men_read_correct_by_chance.py
#  Used by   : pytest; the tiny runner on the Linux VM.
#  Uses      : warp2/wise_men/ballot.py (vote, vote_read, CORRECT, paths),
#              warp2/wise_men/rounds.py (WiseRound._poll), warp2/store/store.py,
#              warp2/train/training_blocks.py.
#  Description:
#    Item f for the 3 wise men: a voter whose JSON cannot be read still gives
#    a "correct" score when the fleet has token chances (no unread vote for
#    that category); the chance wins over the text score; a fleet without
#    chances keeps the text path; and the poll records which path each
#    voter's "correct" used. Fails on the old ballot.py (no vote_read, chances
#    ignored), passes on the new.
#  User intention (Andrew, 2026-10-16, item f): "score the fixed options
#    directly ... so an unreadable verdict cannot happen. Keep the text path
#    only where logprobs are not available, and record which path each
#    verdict used."
# ============================================================================
from __future__ import annotations

import json
import re

from warp2.wise_men.ballot import CHANCE, CORRECT, MIXED, NONE, TEXT, vote, vote_read

ITEMS = ["What is 7 times 8? 56.", "What is 7 times 8? 54."]


class TextOnly:
    """Intention: a fleet with no token chances, whose judges answer readable JSON."""

    def names(self, kind: str = "") -> list:
        return ["a", "b", "c"]

    def room_for_prompt(self, name: str) -> int:
        return 0

    def ask(self, name: str, prompt: str) -> str:
        if name == "c":
            return "I cannot say."
        items = re.findall(r"^(\d+)\. (.*)$", prompt, flags=re.MULTILINE)
        return json.dumps({CORRECT: {at: 0.5 for at, _ in items}, "clear": {at: 0.2 for at, _ in items}})


class WithChance(TextOnly):
    """Intention: the same fleet, now with token chances; "54" is judged wrong."""

    def chance(self, name: str, prompt: str):
        if "Answer only yes or no" not in prompt:
            raise AssertionError("chance asked without the fixed-option question")
        return 0.1 if "54" in prompt else 0.9


class SomeChance(TextOnly):
    """Intention: token chances only for the first item."""

    def chance(self, name: str, prompt: str):
        return 0.9 if "56" in prompt else None


def test_unreadable_text_still_gives_correct_by_chance():
    read = vote_read(WithChance(), "c", "Judge these.", "answers", ITEMS)
    assert read["path"] == CHANCE
    assert read["ballot"][CORRECT] == {1: 0.8, 2: -0.8}


def test_chance_wins_over_text_and_other_categories_stay():
    ballot = vote(WithChance(), "a", "Judge these.", "answers", ITEMS)
    assert ballot[CORRECT] == {1: 0.8, 2: -0.8}
    assert ballot["clear"] == {1: 0.2, 2: 0.2}


def test_without_chances_the_text_path_is_kept_and_named():
    # BUILD_LOG 2278: a ballot also says how it was heard; only ballot and path are this test's subject.
    read = vote_read(TextOnly(), "a", "Judge these.", "answers", ITEMS)
    assert {k: read[k] for k in ("ballot", "path")} == {
        "ballot": {CORRECT: {1: 0.5, 2: 0.5}, "clear": {1: 0.2, 2: 0.2}}, "path": TEXT}
    read = vote_read(TextOnly(), "c", "Judge these.", "answers", ITEMS)
    assert {k: read[k] for k in ("ballot", "path")} == {"ballot": {}, "path": NONE}


def test_some_chances_are_mixed():
    read = vote_read(SomeChance(), "a", "Judge these.", "answers", ITEMS)
    assert read["path"] == MIXED
    assert read["ballot"][CORRECT] == {1: 0.8, 2: 0.5}


def test_the_poll_records_each_voters_path(tmp_path):
    from warp2.store.store import Store
    from warp2.train.training_blocks import TrainingBlockIngestor
    from warp2.wise_men.rounds import WiseRound
    roster = [{"name": n, "legacy": True} for n in ("a", "b", "c")]
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    ingestor = TrainingBlockIngestor(state, store=Store(state / "store.db"))
    round_ = WiseRound(state, WithChance(), roster, ingestor)
    counted = round_._poll("Judge these.", "answers", ITEMS)
    assert counted["paths"] == {"a": CHANCE, "b": CHANCE, "c": CHANCE}
    assert sorted(counted["voters"]) == ["a", "b", "c"]


def test_the_weigh_record_names_the_paths(tmp_path):
    """Intention: rounds.jsonl, the round's lasting record, says which path each voter's "correct" used."""
    from warp2.store.store import Store
    from warp2.train.training_blocks import TrainingBlockIngestor
    from warp2.wise_men.rounds import WEIGH, WiseRound
    roster = [{"name": n, "legacy": True} for n in ("a", "b", "c")]
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    ingestor = TrainingBlockIngestor(state, store=Store(state / "store.db"))
    round_ = WiseRound(state, WithChance(), roster, ingestor)
    key = round_.book.add("What is 7 times 8?", "a")
    round_.book.save()
    round_._next(WEIGH, question=key, answers={"a": "56", "b": "54"})
    WiseRound(state, WithChance(), roster, ingestor).turn()
    line = (state / "wise_men" / "rounds.jsonl").read_text(encoding="utf-8").splitlines()[-1]
    assert json.loads(line)["paths"] == {"a": CHANCE, "b": CHANCE, "c": CHANCE}
