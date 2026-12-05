# WARP3/warp2/train/tests/test_learned_weight.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_learned_weight.py
#  Used by   : pytest.
#  Uses      : warp2/train/{learned_weight,round_ledger,example_features}.py,
#              warp2/train/mistakes.py, warp2/store/store.py.
#  Description:
#    The trained weigher on code rounds: neutral until a round has finished,
#    taught only from the items a round leaned on, and it moves the weights
#    once it has been taught.
#  User intention (Andrew, 2026-09-13 / 2026-09-18):
#    "THE WEIGHTING MUST BE A TRAINED MODEL" — fed by the blocks and the
#    model's own flaws.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.store.store import Store
from warp2.train.example_features import ExampleFeatures
from warp2.train.learned_weight import LearnedWeight
from warp2.train.mistakes import Mistakes
from warp2.train.round_ledger import RoundLedger


def _examples():
    """Intention: two verified examples in different folders."""
    return [{"kind": "test", "artifact": "projects/a/one.py", "test": "projects/a/tests/test_one.py",
             "response": "def test_one():\n    assert True\n", "verified_at": "2026-09-17T00:00:00+00:00"},
            {"kind": "test", "artifact": "projects/b/two.py", "test": "projects/b/tests/test_two.py",
             "response": "def test_two():\n    assert True\n", "verified_at": "2026-09-17T00:00:00+00:00"}]


def _ready():
    """Intention: skip where the Eye's pair cannot be imported."""
    from warp2.train.weigher import Weigher
    if not Weigher("code").ready:
        pytest.skip("no Eye pair on this machine")


def test_untaught_it_changes_nothing(tmp_path):
    """Intention: until a round has finished, every example counts one."""
    _ready()
    store = Store(tmp_path / "store")
    got = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    assert got["taught"] == 0
    assert got["weights"] == pytest.approx([1.0, 1.0])


def test_only_the_items_a_round_leaned_on_are_credited(tmp_path):
    """Intention: an item the round barely counted did not decide it."""
    ledger = RoundLedger(tmp_path)
    ledger.started("gate", 1, "tiny", "live", [{"tags": ["folder:a"]}, {"tags": ["folder:b"]}], [1.6, 0.4])
    ledger.ended("gate", 1, "promoted")
    ledger.started("gate", 2, "tiny", "live", [{"tags": ["folder:c"]}], [1.0])
    lessons = ledger.lessons()
    assert lessons == [({"tags": ["folder:a"]}, 1.0, "tiny")]


def test_once_taught_the_weights_move(tmp_path):
    """Intention: folder a's examples were in graduating rounds, folder b's in failing ones."""
    _ready()
    store = Store(tmp_path / "store")
    features = ExampleFeatures(store, Mistakes(store))
    a, b = (features.of(one, "tiny") for one in _examples())
    ledger = RoundLedger(tmp_path)
    # Intention (BUILD_LOG 2650): TAUGHT UNTIL ITS READINGS ARE USED. Since 2026-10-03 (Andrew: "Code weigher
    # decision") the weigher changes no weight until it ranks lessons it had not yet learned from better than chance,
    # so the 24 lessons this test gave could never move a weight (1.0 against 1.0). Rounds are now added a batch at a
    # time and only the new lessons are taught, as on the live run, until the readings are used. MEASURED 2026-12-04:
    # used after 960 lessons (209 s), 1.044 against 0.956; twice that is the most allowed.
    got, n, taught = {}, 0, 0
    for _look in range(120):  # fault: ok twice the 60 looks of 16 lessons measured 2026-12-04
        for _ in range(8):  # fault: ok eight rounds each way is one batch of sixteen lessons
            ledger.started("gate", 2 * n, "tiny", "live", [a], [1.0])
            ledger.ended("gate", 2 * n, "promoted")
            ledger.started("gate", 2 * n + 1, "tiny", "live", [b], [1.0])
            ledger.ended("gate", 2 * n + 1, "not_promoted")
            n += 1
        got = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
        taught += got["taught"]
        assert sum(got["weights"]) == pytest.approx(2.0)
        if got["used"]:
            break
        assert got["weights"] == pytest.approx([1.0, 1.0])   # not used yet: nothing is moved
    assert taught == 2 * n
    assert got["used"] and got["weights"][0] > got["weights"][1]


def test_an_own_flaw_is_marked(tmp_path):
    """Intention: an example whose file was refused for this model's own flaw says so."""
    store = Store(tmp_path / "store")
    tally = Mistakes(store)
    tally.note("projects/a/one.py", "placeholder marker present: path/to/")
    store.assert_fact("projects/a/one.py", "has", attr="last_complaint",
                      value="placeholder marker present: path/to/")
    classify = lambda text: {"node_id": "problem:placeholder"} if "placeholder" in text else {}
    item = ExampleFeatures(store, tally, flaws=["placeholder marker present"],
                           classify=classify).of(_examples()[0], "tiny")
    assert "own_flaw" in item["tags"] and "problem:problem:placeholder" in item["tags"]


def _graduating_and_failing(tmp_path, store, rounds: int):
    """Intention: folder a's examples in graduating rounds, folder b's in failing ones."""
    features = ExampleFeatures(store, Mistakes(store))
    a, b = (features.of(one, "tiny") for one in _examples())
    ledger = RoundLedger(tmp_path)
    for n in range(rounds):
        ledger.started("gate", 2 * n, "tiny", "live", [a], [1.0])
        ledger.ended("gate", 2 * n, "promoted")
        ledger.started("gate", 2 * n + 1, "tiny", "live", [b], [1.0])
        ledger.ended("gate", 2 * n + 1, "not_promoted")
    return ledger, a, b


def test_a_second_run_teaches_only_the_new_lessons(tmp_path):
    """Intention (2026-10-02): the kept weigher is taught only what it has not had — the same answers, none of the work again."""
    _ready()
    store = Store(tmp_path / "store")
    ledger, a, b = _graduating_and_failing(tmp_path, store, 6)
    first = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    assert first["taught"] == 12 and first["had"] == 0
    again = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    assert again["taught"] == 0 and again["had"] == 12
    assert again["weights"] == pytest.approx(first["weights"])
    ledger.started("gate", 99, "tiny", "live", [a], [1.0])
    ledger.ended("gate", 99, "promoted")
    more = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    assert more["taught"] == 1 and more["had"] == 12


def test_a_record_that_no_longer_begins_the_same_rebuilds_it(tmp_path):
    """Intention: when the lessons it had are not the record's first lessons any more, it starts over from all of them."""
    _ready()
    store = Store(tmp_path / "store")
    _graduating_and_failing(tmp_path, store, 3)
    LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    (tmp_path / "training" / "round_ledger.jsonl").unlink()
    _graduating_and_failing(tmp_path, store, 2)
    got = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    assert got["had"] == 0 and got["taught"] == 4


def test_a_weigher_that_ranks_no_better_than_chance_leaves_the_weights(tmp_path):
    """Intention (Andrew, 2026-10-03): taken out of the weighting until it can do the job — every example the same lesson, so nothing can be ranked."""
    _ready()
    store = Store(tmp_path / "store")
    features = ExampleFeatures(store, Mistakes(store))
    a, _ = (features.of(one, "tiny") for one in _examples())
    ledger = RoundLedger(tmp_path)
    for n in range(6):
        ledger.started("gate", n, "tiny", "live", [a], [1.0])
        ledger.ended("gate", n, "promoted" if n % 2 else "not_promoted")
    got = LearnedWeight(tmp_path, store, Mistakes(store)).over(_examples(), "tiny")
    assert got["taught"] == 6 and got["used"] is False
    assert got["weights"] == [1.0, 1.0] and "not used yet" in got["said"]
