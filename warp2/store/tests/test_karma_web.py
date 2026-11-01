# WARP2/warp2/store/tests/test_karma_web.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_karma_web.py
#  Used by   : pytest.
#  Uses      : warp2/store/karma.py, warp2/train/mistakes.py,
#              warp2/store/store.py, warp2/store/webs.py.
#  Description:
#    The Karma Web reads the mistake tally: a refusal pulls, a later build or
#    proof balances it, and it keeps no record of its own.
#  User intention (Andrew, 2026-09-15 / 2026-09-18):
#    "if you pull something pulls on you" — and fold it into the tally.
# ============================================================================
from __future__ import annotations

from warp2.store.karma import KarmaWeb
from warp2.store.store import Store
from warp2.store.webs import WebFormer
from warp2.train.mistakes import Mistakes


def test_nothing_refused_is_at_rest(tmp_path):
    """Intention: an empty tally is equilibrium, not an error."""
    web = KarmaWeb(Store(tmp_path / "store"))
    assert web.net_strain() == 0.0 and web.equilibrium_ratio() == 1.0


def test_a_refusal_pulls_and_the_same_reason_pulls_harder(tmp_path):
    """Intention: the same lesson not landing is worse than one refusal."""
    store = Store(tmp_path / "store")
    tally = Mistakes(store)
    tally.note("projects/p/rules.py", "uses names it never imports: Grid")
    store.assert_fact("projects/p/rules.py", "has", attr="last_complaint",
                      value="uses names it never imports: Grid")
    once = KarmaWeb(store, tally).net_strain()
    tally.note("projects/p/rules.py", "uses names it never imports: Grid")
    twice = KarmaWeb(store, tally).net_strain()
    assert 0.0 < once < twice < 1.0


def test_a_build_after_the_refusal_balances_it(tmp_path):
    """Intention: put right after being refused is balanced."""
    store = Store(tmp_path / "store")
    tally = Mistakes(store)
    tally.note("projects/p/a.py", "placeholder marker present")
    store.assert_fact("projects/p/a.py", "has", attr="built_by", value="codegemma:2b")
    web = KarmaWeb(store, tally)
    assert web.net_strain() == 0.0
    assert web.equilibrium_ratio() == 1.0 and len(web.balanced_tensions()) == 1


def test_a_proof_from_before_the_refusal_does_not_balance_it(tmp_path):
    """Intention: the order in the record decides, not that a proof exists."""
    store = Store(tmp_path / "store")
    store.assert_fact("projects/p/a.py", "has", attr="verified_by", value="old test")
    tally = Mistakes(store)
    tally.note("projects/p/a.py", "placeholder marker present")
    assert len(KarmaWeb(store, tally).active_tensions()) == 1


def test_it_writes_nothing_of_its_own(tmp_path):
    """Intention: folded into the tally means one record, not two."""
    store = Store(tmp_path / "store")
    Mistakes(store).note("projects/p/a.py", "x")
    KarmaWeb(store).threads()
    assert not store.current(attr="karma_tension")


def test_webformer_still_names_the_karma_web():
    """Intention: the cockpit's web list still has it."""
    assert any(w["name"] == "karma" for w in WebFormer().list_webs())


def test_every_negative_stamp_carries_an_appeal_path_and_an_overturned_stamp_balances_karma_and_mints_bad_stamp(tmp_path):
    """Intention (Andrew, 2026-10-18): every negative stamp carries an appeal path; a stamp that fails re-test is marked as a bad stamp, balances karma tension on the target, and mints a new bad_stamp error type."""
    store = Store(tmp_path / "store")
    tally = Mistakes(store)
    noted = tally.note(
        "projects/p/good.py",
        "false refusal on valid syntax",
        stamped_by="judge:qwen2.5:1.5b",
        appeal_check="pytest projects/p/tests/test_good.py",
    )
    store.assert_fact("projects/p/good.py", "has", attr="last_complaint",
                      value="false refusal on valid syntax")
    assert noted["appeal_check"] == "pytest projects/p/tests/test_good.py"

    web = KarmaWeb(store, tally)
    active = web.active_tensions()
    assert len(active) == 1
    assert active[0].appeal_check == "pytest projects/p/tests/test_good.py"
    assert active[0].as_dict()["appeal_check"] == "pytest projects/p/tests/test_good.py"

    # Appeal that upholds the stamp leaves tension active and records 0 bad stamps.
    upheld = tally.appeal("projects/p/good.py", passed=False)
    assert upheld["overturned"] is False and upheld["status"] == "upheld"
    assert tally.bad_stamps("judge:qwen2.5:1.5b") == 0
    assert web.net_strain() > 0.0

    # Appeal where the work passes re-test overturns the negative stamp, marks it a bad_stamp,
    # balances KarmaWeb without rewriting the target, and mints a variant error type in the store.
    overturned = tally.appeal("projects/p/good.py", passed=True,
                              by="pytest projects/p/tests/test_good.py")
    assert overturned["overturned"] is True
    assert overturned["status"] == "bad_stamp"
    assert overturned["stamper"] == "judge:qwen2.5:1.5b"
    assert overturned["bad_stamps"] == 1
    assert overturned["error_type"].startswith("problem:contract:gate:bad_stamp:")
    assert tally.bad_stamps("judge:qwen2.5:1.5b") == 1
    assert tally.bad_stamps("judge:qwen2.5:1.5b", "false refusal on valid syntax") == 1
    assert web.net_strain() == 0.0
    assert web.equilibrium_ratio() == 1.0
    assert store.current(subject=overturned["error_type"], attr="tier")[0]["value"] == "variant"

