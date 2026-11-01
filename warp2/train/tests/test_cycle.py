# WARP2/warp2/train/tests/test_cycle.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_cycle.py
#  Used by   : pytest.
#  Uses      : warp2/train/cycle.py, warp2/store/store.py.
#  Description:
#    That a round only runs when something has actually moved, that one corpus
#    gets a bounded number of rounds, and that only a benchmark-proved adapter
#    is ever carried into the next round.
#  User intention (Andrew, 2026-09-12):
#    "we need to get this cycle continual."
#
#    The run these tests were written against trained five times for five
#    nearly identical losses and spent 153 of 170 minutes doing it.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.cycle import Cycle, fingerprint, weight_print


def _corpus(count: int, tail: str = "a") -> list:
    return [{"kind": "code", "instruction": f"do {n}", "response": f"pass  # {n}{tail}"}
            for n in range(count)]


def _ones(count: int) -> list:
    return [1.0] * count


# -- the fingerprints ---------------------------------------------------------

def test_the_same_corpus_in_any_order_has_the_same_name():
    """Ordering is the batcher's business, not a reason to retrain."""
    one = _corpus(4)
    assert fingerprint(one) == fingerprint(list(reversed(one)))


def test_different_material_has_a_different_name():
    assert fingerprint(_corpus(4)) != fingerprint(_corpus(4, tail="b"))


def test_weights_are_not_part_of_the_corpus_name():
    """The corpus is what the model READS. Weights are asked separately."""
    heavy = [{**one, "weight": 3.0} for one in _corpus(3)]
    assert fingerprint(_corpus(3)) == fingerprint(heavy)


def test_an_hour_of_decay_is_not_a_new_round():
    """THE ROUNDING IS THE MECHANISM.

    The time reading has a 72-hour half-life, so weights slide by roughly a
    thousandth an hour on their own. Calling that new is how five identical
    rounds happened.
    """
    settled = [1.0, 0.87, 1.42]
    drifted = [0.999, 0.8703, 1.4204]
    assert weight_print(settled) == weight_print(drifted)


def test_a_mistake_landing_on_a_file_is_a_new_round():
    """A mistake multiplies its file's weight by up to four. That must show."""
    assert weight_print([1.0, 1.0, 1.0]) != weight_print([1.0, 1.0, 3.5])


# -- whether the round is worth paying for ------------------------------------

def test_the_first_round_is_always_new(tmp_path):
    cycle = Cycle(Store(tmp_path / "state"))
    worth = cycle.worth_it("gate_compliance", _corpus(3), _ones(3))
    assert worth["train"] is True
    assert worth["new_corpus"] is True
    assert worth["round"] == 1


def test_an_empty_corpus_buys_nothing(tmp_path):
    cycle = Cycle(Store(tmp_path / "state"))
    assert cycle.worth_it("gate_compliance", [], [])["train"] is False


def test_the_identical_round_is_refused(tmp_path):
    """THE WHOLE POINT. Same examples, same weights, nothing to learn."""
    cycle = Cycle(Store(tmp_path / "state"))
    examples, weights = _corpus(3), _ones(3)
    first = cycle.worth_it("gate_compliance", examples, weights)
    cycle.note("gate_compliance", first["print"], "held", "", first["weight_print"])
    again = cycle.worth_it("gate_compliance", examples, weights)
    assert again["train"] is False
    assert "nothing has changed" in again["why"]


def test_new_material_buys_a_round_and_resets_the_count(tmp_path):
    cycle = Cycle(Store(tmp_path / "state"))
    was = cycle.worth_it("gate_compliance", _corpus(3), _ones(3))
    cycle.note("gate_compliance", was["print"], "held", "", was["weight_print"])
    now = cycle.worth_it("gate_compliance", _corpus(4), _ones(4))
    assert now["train"] is True
    assert now["new_corpus"] is True
    assert now["round"] == 1


def test_a_moved_weight_buys_a_round_on_the_same_corpus(tmp_path):
    """ANDREW'S RULE. A mistake changes the weight, not the text.

    Blocking on the text alone would delete the whole weighted-retraining
    design, so it is asked about both halves.
    """
    cycle = Cycle(Store(tmp_path / "state"))
    examples = _corpus(3)
    was = cycle.worth_it("gate_compliance", examples, [1.0, 1.0, 1.0])
    cycle.note("gate_compliance", was["print"], "held", "", was["weight_print"])
    now = cycle.worth_it("gate_compliance", examples, [0.6, 0.6, 2.8])
    assert now["train"] is True
    assert now["new_corpus"] is False
    assert now["new_weights"] is True
    assert now["round"] == 2


def test_one_corpus_runs_out_of_rounds(tmp_path):
    """arXiv 2607.04691: 95% of the gain inside 4-7 iterations.

    Past the cap the machine is paying full price for the last few percent
    while the work queue waits, so it needs new material rather than another
    pass over the old.
    """
    cycle = Cycle(Store(tmp_path / "state"), cap=3)
    examples = _corpus(3)
    for round_no in range(1, 4):
        worth = cycle.worth_it("gate_compliance", examples,
                               [1.0, 1.0, 1.0 + round_no])
        assert worth["train"] is True, worth["why"]
        assert worth["round"] == round_no
        cycle.note("gate_compliance", worth["print"], "held", "",
                   worth["weight_print"])
    spent = cycle.worth_it("gate_compliance", examples, [1.0, 1.0, 9.0])
    assert spent["train"] is False
    assert "had its 3 rounds" in spent["why"]


def test_new_material_reopens_a_spent_corpus(tmp_path):
    cycle = Cycle(Store(tmp_path / "state"), cap=2)
    examples = _corpus(3)
    for bump in (2.0, 3.0):
        worth = cycle.worth_it("gate_compliance", examples, [1.0, 1.0, bump])
        cycle.note("gate_compliance", worth["print"], "held", "",
                   worth["weight_print"])
    assert cycle.worth_it("gate_compliance", examples, [1.0, 1.0, 4.0])["train"] is False
    assert cycle.worth_it("gate_compliance", _corpus(5), _ones(5))["train"] is True


# -- where the round starts from ----------------------------------------------

def test_with_nothing_proved_the_round_starts_from_the_base(tmp_path):
    """STaR's rule, and the default: train from the original model."""
    cycle = Cycle(Store(tmp_path / "state"))
    start = cycle.start_from("gate_compliance", "qwen3-1.7b")
    assert start["carry_from"] == ""
    assert start["base_model"] == "qwen3-1.7b"


def test_only_a_promoted_adapter_is_carried(tmp_path):
    """PROMOTED MEANS THE BENCHMARK PASSED, not that the trainer finished.

    That external signal is the difference between Think-Prune-Train, which
    carries weights and climbs, and the unguarded loop arXiv 2607.07663 says
    collapses by default.
    """
    cycle = Cycle(Store(tmp_path / "state"))
    worth = cycle.worth_it("gate_compliance", _corpus(3), _ones(3))
    cycle.note("gate_compliance", worth["print"], "held", "/ckpt/one",
               worth["weight_print"])
    assert cycle.start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == ""

    later = cycle.worth_it("gate_compliance", _corpus(4), _ones(4))
    cycle.note("gate_compliance", later["print"], "promoted", "/ckpt/two",
               later["weight_print"])
    assert cycle.start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == "/ckpt/two"


def test_an_unproved_round_breaks_the_lineage(tmp_path):
    cycle = Cycle(Store(tmp_path / "state"))
    good = cycle.worth_it("gate_compliance", _corpus(3), _ones(3))
    cycle.note("gate_compliance", good["print"], "promoted", "/ckpt/one",
               good["weight_print"])
    assert cycle.carried("gate_compliance") == 1
    bad = cycle.worth_it("gate_compliance", _corpus(4), _ones(4))
    cycle.note("gate_compliance", bad["print"], "held", "/ckpt/two",
               bad["weight_print"])
    assert cycle.carried("gate_compliance") == 0
    assert cycle.start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == ""


def test_the_lineage_starts_over_at_the_carry_cap(tmp_path):
    """Think-Prune-Train peaked at three rounds on Gemma-2B and stopped."""
    cycle = Cycle(Store(tmp_path / "state"), carry_cap=2)
    for count in (3, 4):
        worth = cycle.worth_it("gate_compliance", _corpus(count), _ones(count))
        cycle.note("gate_compliance", worth["print"], "promoted",
                   f"/ckpt/{count}", worth["weight_print"])
    assert cycle.carried("gate_compliance") == 2
    assert cycle.start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == ""

    worth = cycle.worth_it("gate_compliance", _corpus(5), _ones(5))
    stood = cycle.note("gate_compliance", worth["print"], "promoted",
                       "/ckpt/5", worth["weight_print"])
    assert stood["carried"] == 0


def test_a_carry_cap_of_zero_never_carries(tmp_path):
    """The straight STaR/ReST-EM arm, switchable without a code change."""
    cycle = Cycle(Store(tmp_path / "state"), carry_cap=0)
    worth = cycle.worth_it("gate_compliance", _corpus(3), _ones(3))
    cycle.note("gate_compliance", worth["print"], "promoted", "/ckpt/one",
               worth["weight_print"])
    assert cycle.start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == ""


def test_it_says_where_the_cycle_stands(tmp_path):
    cycle = Cycle(Store(tmp_path / "state"), cap=4)
    worth = cycle.worth_it("gate_compliance", _corpus(3), _ones(3))
    cycle.note("gate_compliance", worth["print"], "promoted", "/ckpt/one",
               worth["weight_print"])
    says = cycle.says("gate_compliance")
    assert says["rounds"] == 1
    assert says["rounds_left"] == 3
    assert says["carrying"] == "/ckpt/one"


def test_no_store_means_no_opinion(tmp_path):
    """A caller with no record still gets a round, and nothing is written."""
    cycle = Cycle(None)
    assert cycle.worth_it("gate_compliance", _corpus(3), _ones(3))["train"] is True
    assert cycle.note("gate_compliance", "abc", "promoted", "/ckpt")["round"] == 0


def test_a_round_that_beat_its_start_is_carried_with_its_score(tmp_path):
    """Andrew, 2026-09-23: it should not stop until it passes. A round that
    passed more benchmark jobs than the model it started from is built on,
    even before it passes all of them — and its score is what the next round
    must beat."""
    cycle = Cycle(Store(tmp_path / "state"))
    cycle.note("gate_compliance", "p1", "not_promoted", "/adapters/a1", "w1",
               improved=True, rate=0.333)
    start = cycle.start_from("gate_compliance", "qwen3-1.7b")
    assert start["carry_from"] == "/adapters/a1"
    assert start["carried_rate"] == 0.333


def test_a_round_that_did_not_beat_its_start_breaks_the_lineage(tmp_path):
    """Intention: carrying what the check did not back is the collapse dynamic."""
    cycle = Cycle(Store(tmp_path / "state"))
    cycle.note("gate_compliance", "p1", "not_promoted", "/adapters/a1", "w1", improved=True, rate=0.333)
    cycle.note("gate_compliance", "p2", "not_promoted", "/adapters/a2", "w2", improved=False, rate=0.0)
    assert cycle.start_from("gate_compliance", "qwen3-1.7b")["carry_from"] == ""
