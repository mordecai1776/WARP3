# WARP3/warp2/models/tests/test_harvest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_harvest.py
#  Used by   : pytest.
#  Uses      : warp2/models/harvest.py, warp2/store/store.py.
#  Description:
#    Holds the harvest to the one thing it exists for: being able to say no.
#  User intention (Andrew):
#    The models should get better at the work by doing it. WARP trained 2.0 GB
#    of adapters on 402 rows that were 82% examples of failing, with 20 rows
#    bound to a verified artifact, and its last harvest recorded
#    {"failed": 132, "passed": 1} while marking four skills "ready".
# ============================================================================
from __future__ import annotations

from warp2.models.harvest import (ATTEMPTED, Harvest, LEAST_POSITIVE,
                                  LEAST_PROVEN, PROVEN)
from warp2.store.store import Store
from warp2.util import sha256_hex


def _store(tmp_path):
    return Store(tmp_path / "state")


def _passed(store, artifact: str, asked: str = "hold the number at one"):
    store.assert_fact(artifact, "has", attr="verified_by", value="t.py")
    store.assert_fact(artifact, "has", attr="verified_bytes",
                      value=f"{sha256_hex(artifact.encode())}:{sha256_hex(b't')}")
    store.assert_fact(artifact, "has", attr="verified_at", value="2026-08-29T00:00:00+00:00")
    store.assert_fact(artifact, "has", attr="asked_for", value=asked)


def _failed(store, artifact: str, asked: str = "hold the number at one"):
    store.assert_fact(artifact, "has", attr="outcome_note", value="the check never passed")
    store.assert_fact(artifact, "has", attr="asked_for", value=asked)


def test_an_empty_tree_has_nothing_to_learn_from_and_says_so(tmp_path):
    """Intention: the honest starting answer, and the one WARP3 is at."""
    weighed = Harvest(_store(tmp_path)).weigh()
    assert weighed["enough"] is False
    assert weighed["proven"] == 0
    assert "NOT ENOUGH TO LEARN FROM" in weighed["says"]
    assert Harvest(_store(tmp_path)).dataset()["rows"] == []


def test_proven_means_hash_bound_and_nothing_else_counts(tmp_path):
    """Intention: `verified_bytes` names which bytes passed which test, so an
    example is either tied to a receipt anyone can re-check or it is an
    attempt. WARP called 402 rows a training set when 20 were tied to
    anything."""
    store = _store(tmp_path)
    _passed(store, "pkg/a.py")
    _failed(store, "pkg/b.py")
    store.assert_fact("pkg/c.py", "has", attr="kind", value="file")   # neither

    found = Harvest(store).gather()
    assert [one["artifact"] for one in found["proven"]] == ["pkg/a.py"]
    assert [one["artifact"] for one in found["attempted"]] == ["pkg/b.py"]
    assert found["proven"][0]["kind"] == PROVEN
    assert found["attempted"][0]["kind"] == ATTEMPTED


def test_a_set_that_is_mostly_failure_is_refused(tmp_path):
    """Intention: WARP's was 82% negative — a faithful mirror of its gate's
    15.8% acceptance — and at that share a model learns what this gate rejects
    rather than what good work looks like. That is a dataset that COPIES the
    failures, so it is asked with them counted as taught."""
    store = _store(tmp_path)
    for index in range(int(LEAST_PROVEN) + 5):
        _passed(store, f"pkg/good{index}.py")
    for index in range(400):
        _failed(store, f"pkg/bad{index}.py")

    weighed = Harvest(store).weigh(taught_attempts=400)
    assert weighed["enough"] is False
    assert weighed["share_taught"] < float(LEAST_POSITIVE)
    assert any("what this gate rejects" in why for why in weighed["because"])


def test_many_failures_do_not_block_training_on_what_passed(tmp_path):
    """Intention: Andrew, 2026-09-24 — train on the accepted ones. The dataset
    copies only proven work, so a world where most tries fail still has enough
    to learn from once there are enough proven examples; the failures are kept
    for the gate to tell the model, never taught as good."""
    store = _store(tmp_path)
    for index in range(int(LEAST_PROVEN) + 5):
        _passed(store, f"pkg/good{index}.py")
    for index in range(400):
        _failed(store, f"pkg/bad{index}.py")

    weighed = Harvest(store).weigh()
    assert weighed["share_proven"] < float(LEAST_POSITIVE)
    assert weighed["share_taught"] == 1.0
    assert not any("what this gate rejects" in why for why in weighed["because"])


def test_too_few_proven_examples_is_refused_however_clean_they_are(tmp_path):
    """Intention: twenty is what WARP had; it is not a training set. A perfect
    100% positive share of five examples is still five examples."""
    store = _store(tmp_path)
    for index in range(5):
        _passed(store, f"pkg/good{index}.py")
    weighed = Harvest(store).weigh()
    assert weighed["share_proven"] == 1.0
    assert weighed["enough"] is False
    assert any("fewest worth having" in why for why in weighed["because"])


def test_the_prompt_it_would_train_on_is_compared_to_the_one_it_serves(tmp_path):
    """Intention: WARP fine-tuned on prompts averaging 164 characters and
    served inputs averaging 74,000 — a 450x mismatch that no surface ever
    computed, and that makes 2.0 GB of adapters irrelevant whatever the data
    was. It is one comparison and it costs nothing."""
    store = _store(tmp_path)
    for index in range(int(LEAST_PROVEN) + 5):
        _passed(store, f"pkg/good{index}.py", asked="tiny")

    reaping = Harvest(store, served=80_000)
    sizes = reaping.sizes()
    assert sizes["harvested"] == 4 and sizes["served"] == 80_000
    assert sizes["gap"] == 20000.0
    weighed = reaping.weigh()
    assert weighed["enough"] is False
    assert any("not about the same task" in why for why in weighed["because"])


def test_when_there_is_enough_it_hands_over_a_set_that_keeps_the_failures(tmp_path):
    """Intention: the attempts are KEPT and weighted against, not discarded.
    They are real evidence of what does not work — they simply may not be the
    bulk of what a model is shown."""
    store = _store(tmp_path)
    asked = "hold the number at one, and say why in the header"
    for index in range(int(LEAST_PROVEN) + 20):
        _passed(store, f"pkg/good{index}.py", asked=asked)
    for index in range(10):
        _failed(store, f"pkg/bad{index}.py", asked=asked)

    made = Harvest(store, served=len(asked)).dataset()
    assert made["enough"] is True
    assert made["says"] == "there is enough proven work here to learn from"
    weights = [row["weight"] for row in made["rows"]]
    assert weights.count(1.0) == int(LEAST_PROVEN) + 20
    assert weights.count(-1.0) == 10


def test_a_refusal_comes_back_in_the_same_shape_as_an_answer(tmp_path):
    """Intention: a caller must not be able to get a dataset by not reading the
    verdict. WARP's harvest wrote train.jsonl regardless and let a downstream
    run decide, and the downstream run always decided yes."""
    store = _store(tmp_path)
    _passed(store, "pkg/only.py")
    made = Harvest(store).dataset()
    assert set(made) >= {"enough", "because", "says", "rows"}
    assert made["enough"] is False and made["rows"] == []
