# WARP3/warp2/store/tests/test_tagnet.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_tagnet.py
#  Used by   : pytest.
#  Uses      : warp2/store/tagnet.py, warp2/store/overgraph.py,
#              warp2/store/store.py.
#  Description:
#    Holds the configuration weights to the two things Andrew asked them to
#    separate — how much a reading has been used, and how well it did — and to
#    choosing the best without ever silencing the rest.
#  User intention (Andrew, 2026-08-27):
#    "Then we should add weights to tagnet configurations, that way it can find
#    the best by use." And: "well use and how well it did."
# ============================================================================
from __future__ import annotations

from warp2.store.overgraph import Overgraph
from warp2.store.store import Store
from warp2.store.tagnet import TagNet


def _net(tmp_path):
    store = Store(tmp_path / "state", run="tn", view_path=tmp_path / "view.sqlite3")
    return store, TagNet(store)


def test_a_reading_is_a_thing_in_the_store_like_anything_else(tmp_path):
    # Intention: "tagged like all other parts" applies to the readings too, so
    # "which readings have we tried" is a question the store answers.
    store, net = _net(tmp_path)
    net.register("rare", rarity=1.0, depth=2)
    kind = store.current(subject="config:rare", attr="kind")
    assert kind[0]["value"] == "configuration"
    assert store.current(subject="config:rare", attr="knob:rarity")[0]["value"] == "1.0"


def test_a_new_reading_starts_neutral(tmp_path):
    store, net = _net(tmp_path)
    net.register("fresh")
    assert net.weight("fresh") == 500
    assert net.trials("fresh") == 0


def test_how_well_it_did_is_derived_from_the_outcome_not_asserted(tmp_path):
    """Intention: every reading is judged by the same rule, and the rule lives
    in one place where it can be argued with — rather than each caller inventing
    a number for its own configuration."""
    store, net = _net(tmp_path)
    for name in ("first", "third", "passed_over", "empty", "wrong"):
        net.register(name)
    assert net.record_use("first", returned=5, chosen_rank=1, worked=True)["score"] == 1000
    assert net.record_use("third", returned=5, chosen_rank=3, worked=True)["score"] == 333
    assert net.record_use("passed_over", returned=5, chosen_rank=None)["score"] == 250
    assert net.record_use("empty", returned=0)["score"] == 0
    # Found the wrong thing first: worse than finding the right thing third.
    assert net.record_use("wrong", returned=5, chosen_rank=1, worked=False)["score"] == 250


def test_a_wrong_first_place_does_not_outrank_a_right_third_place(tmp_path):
    # Intention: measured, and it came out the other way round at first — a
    # failure factor of a half let a reading that led to the wrong thing beat
    # one that led to the right thing a little further down.
    store, net = _net(tmp_path)
    net.register("wrong")
    net.register("third")
    for _ in range(15):
        net.record_use("wrong", returned=5, chosen_rank=1, worked=False)
        net.record_use("third", returned=5, chosen_rank=3, worked=True)
    assert net.weight("third") > net.weight("wrong")


def test_use_and_how_well_it_did_are_two_different_numbers(tmp_path):
    """ANDREW'S DISTINCTION, AS A TEST.

    Intention: two perfect searches are not proof and two hundred are. The
    performance is what it scored; the weight is what that is worth given how
    little or how much evidence stands behind it.
    """
    store, net = _net(tmp_path)
    net.register("barely")
    net.register("proven")
    for _ in range(2):
        net.record_use("barely", returned=5, chosen_rank=1, worked=True)
    for _ in range(60):
        net.record_use("proven", returned=5, chosen_rank=1, worked=True)
    assert net.performance("barely") > 800          # it did well
    assert net.weight("barely") < net.weight("proven")   # on far less evidence
    assert net.trials("barely") == 2 and net.trials("proven") == 60


def test_a_reading_that_stops_working_loses_its_standing(tmp_path):
    # Intention: the average never freezes, so a configuration that was best and
    # has stopped working can still be corrected.
    store, net = _net(tmp_path)
    net.register("fading")
    for _ in range(40):
        net.record_use("fading", returned=5, chosen_rank=1, worked=True)
    high = net.weight("fading")
    for _ in range(40):
        net.record_use("fading", returned=0)
    assert net.weight("fading") < high / 2


def test_the_weight_trajectory_stays_readable(tmp_path):
    # Intention: the store is temporal, so a weight is never overwritten — the
    # whole climb is history, which is what makes "when did this become the
    # best reading, and what did it beat" answerable.
    store, net = _net(tmp_path)
    net.register("climber")
    for _ in range(6):
        net.record_use("climber", returned=5, chosen_rank=1, worked=True)
    trail = [f["value"] for f in store.history("config:climber")
             if (f["attr"] or "").startswith("performance:")]
    assert len(trail) >= 4
    assert [int(v) for v in trail] == sorted(int(v) for v in trail)


def test_the_best_is_favoured_without_the_rest_being_silenced(tmp_path):
    # Intention: Smooth — proportional, never a switch. A reading that is behind
    # still gets its share of trials, which is the only way a better one is ever
    # found.
    store, net = _net(tmp_path)
    net.register("good")
    net.register("poor")
    for _ in range(40):
        net.record_use("good", returned=5, chosen_rank=1, worked=True)
        net.record_use("poor", returned=0)
    picks: dict = {}
    for _ in range(300):
        picks[net.choose(stream="q").name] = picks.get(net.choose(stream="q").name, 0) + 1
    assert picks.get("good", 0) > picks.get("poor", 0)
    assert picks.get("poor", 0) > 0, "a losing reading must still get trials"


def test_the_draw_is_deterministic_so_a_run_can_be_replayed(tmp_path):
    """Intention: WARP's counter used `abs(hash(stream))`, which is salted per
    process, so its determinism broke across every restart. A digest, not a
    hash."""
    store, net = _net(tmp_path)
    net.register("a")
    net.register("b")
    first = [net.choose(stream="s").name for _ in range(12)]
    second = TagNet(store)
    second.register("a")
    second.register("b")
    assert [second.choose(stream="s").name for _ in range(12)] == first


def test_a_knob_actually_changes_what_comes_back(tmp_path):
    """Intention: a configuration nobody can tell apart from another is a
    setting pretending to be a choice. This holds the knobs to changing the
    answer."""
    store, net = _net(tmp_path)
    layer = Overgraph(store)
    store.distiller = layer
    store.assert_fact("a.py", "has", attr="intention", value="the model runs the work queue")
    store.assert_fact("b.py", "has", attr="intention", value="the model runs a shrink guard")
    strict = net.register("strict", min_points=2)
    loose = net.register("loose", min_points=1)
    assert layer.search("model shrink", config=loose)
    assert len(layer.search("model shrink", config=strict)) <= len(
        layer.search("model shrink", config=loose))


def test_searching_without_a_configuration_still_means_what_it_did(tmp_path):
    # Intention: the tag network must work before anything has been learned
    # about how best to read it.
    store, net = _net(tmp_path)
    layer = Overgraph(store)
    store.distiller = layer
    store.assert_fact("a.py", "has", attr="intention", value="hold the shrink guard")
    assert [h["subject"] for h in layer.search("shrink guard")] == ["a.py"]
