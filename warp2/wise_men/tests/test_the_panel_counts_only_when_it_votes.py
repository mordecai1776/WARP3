# WARP3/warp2/wise_men/tests/test_the_panel_counts_only_when_it_votes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/tests/test_the_panel_counts_only_when_it_votes.py
#  Used by   : pytest.
#  Uses      : warp2/wise_men/{rounds,judges,tally}.py, warp2/train/learners.py,
#              warp2/train/training_blocks.py, warp2/store/store.py.
#  Description:
#    Fix 6.2 (checks E1, E2): the 3 wise men's votes decide. A stage where
#    nobody voted, or less than a quorum of the vote weight, gives no result
#    and is tried again; only the best answer is taught with its question;
#    the vote's weight reaches training; one rule says who is a learner.
#  User intention (Andrew, 2026-10-08): "all models vote to see what question
#    is best ... then the best in categories thing again and it is sent with
#    the question to train on". Fix plan 6.2: "A panel only counts when it
#    votes" (PoLL 2024).
# ============================================================================
from __future__ import annotations

import json
import re

from warp2.store.store import Store
from warp2.train.training_blocks import TrainingBlockIngestor
from warp2.wise_men.ballot import CORRECT
from warp2.wise_men.blocks import WiseBlocks
from warp2.wise_men.judges import Judges
from warp2.wise_men.rounds import WiseRound
from warp2.wise_men.tally import count, heard_enough

NAMES = ("old-a", "old-b", "learner")
ROSTER = [{"name": "old-a", "trainable": False}, {"name": "old-b", "legacy": True},
          {"name": "learner", "trainable": True, "learner": True}]


class Fleet:
    """Intention: three models; `voting` names the ones whose votes can be read, the rest answer nonsense."""

    def __init__(self, voting=NAMES) -> None:
        self.voting = set(voting)

    def names(self, kind: str = "") -> list:
        return sorted(NAMES)

    def room_for_prompt(self, name: str) -> int:
        return 0

    def ask(self, name: str, prompt: str) -> str:
        if prompt.startswith("You are one of several judges"):
            if name not in self.voting:
                return "I cannot say."
            items = re.findall(r"^(\d+)\. (.*)$", prompt, flags=re.MULTILINE)
            return json.dumps({CORRECT: {at: (-1.0 if "54" in text else 0.8) for at, text in items}})
        if prompt.startswith("Answer this question"):
            return {"old-a": "56", "old-b": "It is 54.", "learner": "7 times 8 is 56."}[name]
        return {"old-a": "What is 7 times 8?", "old-b": "Why is the sky blue?",
                "learner": "What is 2 plus 2?"}[name]


def _make(tmp_path, fleet):
    """Intention: a round with a real store and ingestor, as the loop gives it."""
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    ingestor = TrainingBlockIngestor(state, store=Store(state / "store.db"))
    return state, ingestor, (lambda: WiseRound(state, fleet, ROSTER, ingestor))


def test_no_vote_is_no_result(tmp_path):
    """Intention (E1): every ballot empty counted as every item 0.0 and item 1
    "best", and the round went to training with `voters: []`."""
    state, ingestor, make = _make(tmp_path, Fleet(voting=()))
    make().turn()                                   # ask
    got = make().turn()                             # judge, nobody votes
    assert got["stage"] == "judge" and "no quorum" in got["did"]
    assert make().at["stage"] == "judge"
    assert not [b for b in ingestor.load_blocks() if b.domain == "chat"]


def test_a_stage_needs_more_than_half_the_vote_weight():
    """Intention: a quorum is more than half the weight of the panel asked;
    one of three equal voters is not enough, two are."""
    weights = {"a": 1.0, "b": 1.0, "c": 1.0}
    one = count({"a": {CORRECT: {1: 1.0}}, "b": {}, "c": {}}, weights, 1)
    two = count({"a": {CORRECT: {1: 1.0}}, "b": {CORRECT: {1: 0.5}}, "c": {}}, weights, 1)
    assert not heard_enough(one, weights)
    assert heard_enough(two, weights)


def test_a_weigh_with_no_quorum_writes_no_round(tmp_path):
    """Intention: the answers wait to be weighed again; nothing is taught and no round is logged."""
    fleet = Fleet()
    state, ingestor, make = _make(tmp_path, fleet)
    for _ in range(4):                              # ask, judge, choose, answer
        make().turn()
    fleet.voting = {"learner"}
    got = make().turn()
    assert got["stage"] == "weigh" and "no quorum" in got["did"]
    assert make().at["stage"] == "weigh"
    assert not (state / "wise_men" / "rounds.jsonl").exists()


def test_only_the_best_answer_is_taught_and_every_answer_is_kept(tmp_path):
    """Intention: the best answer goes to training with its question; the
    others are kept in the round's record with their votes, not thrown away."""
    state, ingestor, make = _make(tmp_path, Fleet())
    for _ in range(5):
        make().turn()
    answers = [b for b in ingestor.load_blocks() if b.subject == "wise_men:answer"]
    assert len(answers) == 1 and answers[0].positive["best"] is True
    record = json.loads((state / "wise_men" / "rounds.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert len(record["answers"]) == 3
    assert {a["by"] for a in record["answers"]} == set(NAMES)
    assert all("overall" in a for a in record["answers"])


def test_the_vote_weight_reaches_training(tmp_path):
    """Intention (E1): a -0.9 answer and a +1 answer both came out of the
    KG at about 1.0; the vote's weight is now kept through the block's rating."""
    ingestor = TrainingBlockIngestor(tmp_path, store=None)
    blocks = WiseBlocks(ingestor)
    low = blocks.question("Is a banana a shoe?", "m1", {CORRECT: -0.9}, -0.9)
    high = blocks.question("What is 7 times 8?", "m2", {CORRECT: 1.0}, 1.0)
    got = {b.block_id: b.weight for b in ingestor.pull_from_kg()}
    assert got[high] > 5 * got[low]


def test_a_block_weight_does_not_grow_each_time_it_is_read(tmp_path):
    """Intention: the rating multiplied the block's current weight, so every
    read from the KG or disk multiplied it again; it now starts from the
    block's own weight each time."""
    ingestor = TrainingBlockIngestor(tmp_path, store=None)
    bid = WiseBlocks(ingestor).question("What is 7 times 8?", "m2", {CORRECT: 1.0}, 1.0)
    first = {b.block_id: b.weight for b in ingestor.pull_from_kg()}[bid]
    ingestor._rebuild_web_index()
    again = TrainingBlockIngestor(tmp_path, store=None)
    later = {b.block_id: b.weight for b in again.pull_from_kg()}[bid]
    assert abs(first - later) < 1e-9


def test_a_learner_is_who_training_trains():
    """Intention (E2): the wise men counted every `trainable` model as a
    learner, training trains only `learner: true` (and the default base)."""
    from warp2.train.learners import is_learner
    from warp2.train.runner import DEFAULT_BASE
    judges = Judges(Fleet(), [{"name": "a", "trainable": True}, {"name": "b", "learner": True},
                              {"name": DEFAULT_BASE}])
    assert judges.is_legacy("a") and not is_learner("a", {"trainable": True})
    assert not judges.is_legacy("b") and is_learner("b", {"learner": True})
    assert not judges.is_legacy(DEFAULT_BASE) and is_learner(DEFAULT_BASE, {})
    assert Judges(Fleet(), [{"name": "b", "learner": True, "legacy": True}]).is_legacy("b")
    # Intention: the roster spells the default base "qwen3:1.7b", the trainer
    # "qwen3-1.7b"; it is the same model and a learner either way.
    assert is_learner(DEFAULT_BASE.replace("-", ":", 1), {})
