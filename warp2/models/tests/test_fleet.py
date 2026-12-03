# WARP3/warp2/models/tests/test_fleet.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_fleet.py
#  Used by   : pytest.
#  Uses      : warp2/models/fleet.py, warp2/store/{store,tagnet}.py.
#  Description:
#    The fleet held to WARP's own measurements: the choice is by standing per
#    kind of work, never by size, and a model that does not answer in time is
#    ranked as unusable rather than as untried.
#  User intention (Andrew):
#    "find the best by use" — "well use and how well it did". One scoreboard,
#    the same one the tag network uses.
# ============================================================================
from __future__ import annotations

from warp2.models.fleet import Fleet
from warp2.store.store import Store
from warp2.store.tagnet import TagNet


def _fleet(tmp_path, deadlines=None):
    store = Store(tmp_path / "state", run="fleet", view_path=tmp_path / "view.sqlite3")
    return store, Fleet(TagNet(store), deadlines=deadlines)


def test_a_model_that_does_the_work_rises_and_one_that_does_not_falls(tmp_path):
    """THE WHOLE MECHANISM, AND IT IS THE ONE THAT ALREADY EXISTED.

    Intention: a model is a named way of producing an answer, judged by what it
    has actually produced. That is the same shape as a reading of the tag
    network, so it gets the same scoreboard rather than a second one that would
    have to be tuned all over again.
    """
    store, fleet = _fleet(tmp_path)
    fleet.enlist("good", ask=lambda prompt: "x", kinds=("build",))
    fleet.enlist("poor", ask=lambda prompt: "x", kinds=("build",))
    for _ in range(6):
        fleet.record("good", "build", answered=True, accepted=True)
        fleet.record("poor", "build", answered=True, accepted=False)
    standing = fleet.standing("build")
    assert [row["model"] for row in standing] == ["good", "poor"]
    assert standing[0]["weight"] > standing[1]["weight"]
    assert fleet.choose("build", stream="anything") in ("good", "poor")


def test_each_kind_of_work_has_its_own_scoreboard(tmp_path):
    """Intention: the model that writes a good test is not necessarily the one
    that repairs an artifact, and a single ranking would average those into a
    number that describes neither. Purposes are separate already."""
    store, fleet = _fleet(tmp_path)
    fleet.enlist("tester", ask=lambda p: "x", kinds=("build", "test"))
    fleet.enlist("builder", ask=lambda p: "x", kinds=("build", "test"))
    for _ in range(6):
        fleet.record("tester", "test", answered=True, accepted=True)
        fleet.record("tester", "build", answered=True, accepted=False)
        fleet.record("builder", "build", answered=True, accepted=True)
        fleet.record("builder", "test", answered=True, accepted=False)
    assert [r["model"] for r in fleet.standing("test")][0] == "tester"
    assert [r["model"] for r in fleet.standing("build")][0] == "builder"


def test_a_model_that_never_answers_is_ranked_as_unusable(tmp_path):
    """WARP'S BIGGEST MODEL, IN ONE TEST.

    Intention: it failed 97.3% of 110 attempts, and 98 of the recorded
    complaints were deadline overruns — on that hardware a big model did not
    answer worse, it mostly did not answer. A scoreboard that only reads the
    gate's verdict would rank it as untried rather than unusable.
    """
    store, fleet = _fleet(tmp_path)
    fleet.enlist("silent", ask=lambda p: "x", kinds=("build",))
    fleet.enlist("present", ask=lambda p: "x", kinds=("build",))
    for _ in range(6):
        fleet.record("silent", "build", answered=False, accepted=None)
        fleet.record("present", "build", answered=True, accepted=True)
    assert fleet.standing("build")[0]["model"] == "present"
    assert (fleet.tagnet.weight("silent", "work:build")
            < fleet.tagnet.weight("present", "work:build"))


def test_a_right_answer_that_arrives_too_late_is_worth_less_not_nothing(tmp_path):
    # Intention: it IS worth less; it is not worthless. Scored as a right
    # answer that came third rather than as a wrong one.
    from warp2.record.deadline import Deadlines
    deadlines = Deadlines(tmp_path / "deadlines.json")
    for _ in range(6):
        deadlines.observe("ask_model", 1.0)
    store, fleet = _fleet(tmp_path, deadlines=deadlines)
    fleet.enlist("quick", ask=lambda p: "x", kinds=("build",))
    fleet.enlist("slow", ask=lambda p: "x", kinds=("build",))
    for _ in range(6):
        fleet.record("quick", "build", answered=True, accepted=True, seconds=0.5)
        fleet.record("slow", "build", answered=True, accepted=True, seconds=60.0)
    assert fleet.standing("build")[0]["model"] == "quick"
    assert fleet.tagnet.weight("slow", "work:build") > 0


def test_a_model_that_does_not_do_this_kind_is_not_chosen_for_it(tmp_path):
    # Intention: declaring kinds is a narrowing, never a widening. A model that
    # declares none is willing to try anything.
    store, fleet = _fleet(tmp_path)
    fleet.enlist("only_tests", ask=lambda p: "x", kinds=("test",))
    fleet.enlist("anything", ask=lambda p: "x")
    assert fleet.names("build") == ["anything"]
    assert fleet.choose("build") == "anything"


def test_there_is_no_second_rung_when_there_is_only_one_model(tmp_path):
    """Intention: two rungs and no more — optimised longer cascades gave "no
    practically meaningful held-out gains" over a pair, and WARP's four-rung
    ladder moved its error rate 1.3 points across the whole climb."""
    store, fleet = _fleet(tmp_path)
    fleet.enlist("alone", ask=lambda p: "x", kinds=("build",))
    assert fleet.second("build", after="alone") == ""
    fleet.enlist("other", ask=lambda p: "x", kinds=("build",))
    assert fleet.second("build", after="alone") == "other"


def test_asking_a_model_that_is_not_here_is_an_error_not_a_silence(tmp_path):
    store, fleet = _fleet(tmp_path)
    try:
        fleet.ask("ghost", "hello")
    except KeyError as exc:
        assert "ghost" in str(exc)
    else:
        raise AssertionError("asking for a model that does not exist must not be quiet")


def test_severely_degraded_model_is_excluded_from_eligible_when_peers_exist(tmp_path):
    """A model that repeatedly fails is held back from eligible turns when capable peers exist."""
    store, fleet = _fleet(tmp_path)
    fleet.enlist("capable", ask=lambda p: "ok", kinds=("build",))
    fleet.enlist("failing", ask=lambda p: "fail", kinds=("build",))
    for _ in range(6):
        fleet.record("capable", "build", answered=True, accepted=True)
        fleet.record("failing", "build", answered=True, accepted=False)
    # failing has 6 trials and low performance (< 200)
    assert fleet.eligible("build") == ["capable"]
    assert fleet.choose("build") == "capable"

