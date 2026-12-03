# WARP3/warp2/wise_men/tests/test_wise_men.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/tests/test_wise_men.py
#  Used by   : pytest.
#  Uses      : warp2/wise_men/{judges,ballot,tally,book,blocks,rounds}.py,
#              warp2/work/side/{wise_men,turns}.py,
#              warp2/train/training_blocks.py, warp2/train/dataset.py,
#              warp2/store/store.py.
#  Description:
#    A whole 3 wise men round on a fake fleet: questions asked, judged by
#    category ("correct" always among them), one chosen, answered, the best
#    answer picked; every question and answer is a weighted block, and what
#    scored at or above even reaches the training text. Legacy models count
#    1 and keep no trust record; a learner's weight follows its agreement.
#  User intention (Andrew, 2026-10-08):
#    "It is a way to get several models to train off of each others chat."
#    "There should be a legacy model that is never trained or changed."
# ============================================================================
from __future__ import annotations

import json
import re

from warp2.chat_learning.ledger import Ledger
from warp2.store.store import Store
from warp2.train.dataset import GroundTruthSynthesizer
from warp2.train.training_blocks import TrainingBlockIngestor
from warp2.wise_men.ballot import CORRECT, parse
from warp2.wise_men.book import QuestionBook
from warp2.wise_men.judges import Judges
from warp2.wise_men.rounds import WiseRound
from warp2.wise_men.tally import count

QUESTIONS = {"old-a": "What is 7 times 8?", "old-b": "Why is the sky blue?",
             "learner": "What is the capital of France?"}
# Intention (2026-10-09, fix 6.2): the learner's answer is a full sentence —
# only the best answer is taught now, and the training text skips any under
# ten characters (warp2/train/dataset.py), so a bare "56" would never reach it.
ANSWERS = {"old-a": "7 times 8 is 56.", "old-b": "It is 54.", "learner": "The answer is 56."}


class FakeFleet:
    """Intention: three models that answer by the prompt; votes favour the first item and say 56 is right."""

    def __init__(self) -> None:
        self.asked = []

    def names(self, kind: str = "") -> list:
        return sorted(QUESTIONS)

    def room_for_prompt(self, name: str) -> int:
        return 0

    def ask(self, name: str, prompt: str) -> str:
        self.asked.append((name, prompt[:30]))
        if prompt.startswith("You are one of several judges"):
            items = re.findall(r"^(\d+)\. (.*)$", prompt, flags=re.MULTILINE)
            scores = {"clear": {}, CORRECT: {}}
            for at, text in items:
                scores["clear"][at] = 1.0 if at == "1" else 0.2
                scores[CORRECT][at] = -1.0 if "54" in text else 0.8
            if name == "learner":
                scores["shiny"] = {at: 1.0 for at, _ in items}
            return "Here: " + json.dumps(scores)
        if prompt.startswith("Answer this question"):
            return ANSWERS[name]
        return QUESTIONS[name]


# Intention (2026-10-09, fix 6.2): the learner is marked `"learner": true`, the
# one rule training uses (warp2/train/learners.py is_learner); `trainable`
# alone no longer makes a learner.
ROSTER = [{"name": "old-a", "trainable": False}, {"name": "old-b", "legacy": True, "trainable": True},
          {"name": "learner", "trainable": True, "learner": True}]


def _round(tmp_path, fleet):
    """Intention: a round with a real store and ingestor, as the loop gives it."""
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    store = Store(state / "store.db")
    ingestor = TrainingBlockIngestor(state, store=store)
    return state, store, ingestor, (lambda: WiseRound(state, fleet, ROSTER, ingestor))


def test_who_is_legacy():
    """Intention: not trainable, or marked legacy, is a known point; legacy always counts 1."""
    judges = Judges(FakeFleet(), ROSTER)
    assert judges.legacy() == ["old-a", "old-b"]
    ledger = Ledger()
    ledger.add("tagging", "old-a", "*", 0.0)
    assert judges.weight("old-a", ledger) == 1.0
    assert judges.weight("learner", ledger) == 1.0
    ledger.add("tagging", "learner", "*", 0.0)
    assert judges.weight("learner", ledger) == 0.5


def test_a_ballot_keeps_only_real_votes():
    """Intention: bad item numbers, words and out-of-range scores are dropped or held to -1..1."""
    got = parse('ok {"Clear": {"1": 2, "9": 1, "x": 1}, "correct": {"2": -0.5}, "bad": 3}', 2)
    assert got == {"clear": {1: 1.0}, "correct": {2: -0.5}}


def test_one_models_pet_category_does_not_count():
    """Intention: a category needs more than half the vote weight; "correct" is always kept."""
    ballots = {"a": {"clear": {1: 1.0}}, "b": {"clear": {1: 0.0}}, "c": {"shiny": {1: 1.0}}}
    counted = count(ballots, {"a": 1.0, "b": 1.0, "c": 1.0}, 1)
    assert set(counted["categories"]) == {"clear"}
    assert counted["overall"][1] == 0.5


def test_a_whole_round(tmp_path):
    """Intention: five turns make one round — asked, judged, chosen, answered, weighed — and then it starts again."""
    fleet = FakeFleet()
    state, store, ingestor, make = _round(tmp_path, fleet)
    stages = [make().turn()["stage"] for _ in range(5)]
    assert stages == ["ask", "judge", "choose", "answer", "weigh"]
    assert make().at["stage"] == "ask"
    book = QuestionBook(state / "wise_men")
    assert len(book.questions) == 3
    assert all(CORRECT in row["categories"] for row in book.questions.values())
    assert "shiny" not in next(iter(book.questions.values()))["categories"]
    rounds = (state / "wise_men" / "rounds.jsonl").read_text(encoding="utf-8").splitlines()
    record = json.loads(rounds[-1])
    assert record["best_by"] == "learner"
    assert record["legacy"] == ["old-a", "old-b"]


def test_every_question_and_the_best_answer_is_a_block_and_the_good_ones_train(tmp_path):
    """Intention: every question and the best answer kept as weighted blocks; the "It is 54." answer is voted wrong and is not copied.

    Intention (2026-10-09, fix 6.2): only the best answer is a block now; the
    others are kept in rounds.jsonl (test_the_panel_counts_only_when_it_votes).
    """
    fleet = FakeFleet()
    state, store, ingestor, make = _round(tmp_path, fleet)
    for _ in range(5):
        make().turn()
    blocks = [b for b in ingestor.load_blocks() if b.domain == "chat"]
    kinds = sorted(b.subject for b in blocks)
    assert kinds.count("wise_men:question") == 3 and kinds.count("wise_men:answer") == 1
    examples = GroundTruthSynthesizer(tmp_path / "root", state, store=store)._kg_block_examples()
    copied = [row["response"] for row in examples]
    assert "It is 54." not in copied
    assert any("56" in text for text in copied)


def test_learner_trust_moves_and_legacy_trust_does_not(tmp_path):
    """Intention: the learner's votes stray (its pet category, its scores), so its trust is recorded; legacy keeps none."""
    fleet = FakeFleet()
    state, store, ingestor, make = _round(tmp_path, fleet)
    for _ in range(2):
        make().turn()
    ledger = Ledger(state / "wise_men")
    assert ledger.mean("tagging", "learner", "*")[1] == 1
    assert ledger.mean("tagging", "old-a", "*")[1] == 0


def test_no_models_runs_nothing(tmp_path):
    """Intention: with no fleet, the step says why and changes nothing."""
    state, store, ingestor, _ = _round(tmp_path, None)
    got = WiseRound(state, None, [], ingestor).turn()
    assert got["did"] == "no models to talk"
    assert not (state / "wise_men" / "round.json").exists()


def test_the_step_has_its_turn_after_the_old_chat_learning():
    """Intention: both are in the loop — the old one for the warp's own work, 3 wise men for chat."""
    from warp2.work.side.chat import ChatStep
    from warp2.work.side.turns import ORDER
    from warp2.work.side.wise_men import WiseMenStep
    assert ORDER.index(WiseMenStep) == ORDER.index(ChatStep) + 1
