# WARP3/projects/behemoth_eye/eye/tests/test_the_eye_explores_to_grow_its_trees.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_eye_explores_to_grow_its_trees.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/tree_trials.py (Trials); eye/tree_explore.py (Explorer); eye/fed.py (Fed);
#              eye/dependencies.py (Dependencies); eye/relations/gram.py (Gram.company); the Eye, its web head and
#              WarpEye (a real look, and the trials kept through a save); torch.
#  Description:
#    The Eye explores outside its trees to grow them (BUILD_LOG 2925). Checked: a link is on trial from the piece
#    it fired on and judged only on later pieces; it is proven when the concept fires with the name there and not
#    without, and dropped on a miss; a concept that fires everywhere proves nothing; what exploring pays falls
#    with drops and never reaches nothing; a trial whose name does not come back between two saves is let go; the
#    trials come back as kept; the explorer picks those waiting on a
#    trial, then the closest with the thinnest tree, then the next in turn - never one already asked; a proven
#    link makes the trees ask the concept; who ran together is read from the sums; and a real look reads some
#    concepts quietly without them firing, and its trials are kept through a save.
#  User intention (Andrew, 2026-12-13 16:17): "does it explore the rest of the concepts to see if it can grow its
#    tree" (16:20): "lets get it done".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.dependencies import Dependencies  # noqa: E402
from behemoth_eye.eye.fed import Fed  # noqa: E402
from behemoth_eye.eye.relations.gram import Gram  # noqa: E402
from behemoth_eye.eye.tree_explore import Explorer  # noqa: E402
from behemoth_eye.eye.tree_trials import Trials  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB, WarpEye  # noqa: E402


def _quiet(trials: Trials, many: int) -> None:
    """Intention: other concepts read quietly that did not fire - what quiet reads usually do."""
    for i in range(many):
        trials.saw(f"other{i}", {"q"}, False, {})


def test_a_link_is_on_trial_from_its_piece_and_proven_on_a_later_one():
    """Intention: "big" fires where "large" is: on trial, not yet in the tree. Read again with "large" there, it
    fires again - and quiet reads usually do not - so the link is proven, with how much "large" was there."""
    trials = Trials()
    first = trials.saw("big", {"large"}, True, {"large": 1.0})
    assert first == {"proven": [], "dropped": []} and ("large", "big") in trials.links
    assert trials.waiting(["large"]) == ["big"] and trials.waiting(["small"]) == []
    _quiet(trials, 3)
    second = trials.saw("big", {"large"}, True, {"large": 1.0})
    assert second["proven"] == [("large", 2.0)] and trials.proven == 1
    assert ("large", "big") not in trials.links and trials.waiting(["large"]) == []


def test_a_trial_that_misses_is_dropped_and_may_be_met_again():
    """Intention: read again with the name there and not firing, its rate falls below its own error: dropped."""
    trials = Trials()
    trials.saw("big", {"blue"}, True, {"blue": 1.0})
    again = trials.saw("big", {"blue"}, False, {})
    assert again["dropped"] == ["blue"] and trials.dropped == 1 and not trials.links
    trials.saw("big", {"blue"}, True, {"blue": 1.0})
    assert ("blue", "big") in trials.links


def test_a_concept_that_fires_everywhere_proves_nothing():
    """Intention: it fires with the name there no more than without - its links are dropped, never proven."""
    trials = Trials()
    for under in ("a", "b", "a", "b", "a", "b"):
        ended = trials.saw("loud", {under}, True, {under: 1.0})
        assert ended["proven"] == []
    assert trials.proven == 0 and trials.dropped >= 2


def test_a_trial_whose_name_does_not_come_back_between_two_saves_is_let_go():
    """Intention: never read again, it waits through one save and is let go at the next - not counted as dropped;
    a trial that was read again stays."""
    trials = Trials()
    trials.saw("big", {"rare"}, True, {"rare": 1.0})
    trials.saw("wide", {"common"}, True, {"common": 1.0})
    for other in ("o1", "o2", "o3"):
        trials.saw(other, {"q"}, True, {})
    trials.saw("wide", {"common", "other"}, True, {"common": 1.0, "other": 1.0})
    assert ("common", "wide") in trials.links and trials.links[("common", "wide")][0] == 2
    assert trials.let_go_unreturned() == 0 and ("rare", "big") in trials.links
    back = Trials.restore(trials.kept())
    assert back.let_go_unreturned() == 2 and set(back.links) == {("common", "wide")} and back.dropped == 0
    assert back.waiting(["rare"]) == []


def test_only_what_was_there_as_much_as_usual_and_is_not_already_a_link_goes_on_trial():
    """Intention: a name barely there, a name not on the piece, the concept itself and a link the tree has are
    not put on trial."""
    trials = Trials()
    trials.saw("big", {"large", "faint", "known"}, True,
               {"large": 1.0, "faint": 0.01, "known": 1.0, "big": 1.0, "elsewhere": 1.0},
               known=lambda under: under == "known")
    assert set(trials.links) == {("large", "big")}


def test_what_exploring_pays_falls_with_drops_and_never_to_nothing():
    """Intention: every trial dropped, exploring still pays something; a proven one raises it."""
    trials = Trials()
    assert trials.pay() == 1.0
    for i in range(20):  # fault: ok twenty stand-in trials
        trials.saw(f"c{i}", {"x"}, True, {"x": 1.0})
        trials.saw(f"c{i}", {"x"}, False, {})
    low = trials.pay()
    assert 0.0 < low < 0.1 and trials.dropped == 20
    trials.proven += 1
    assert trials.pay() > low


def test_the_trials_come_back_as_kept():
    """Intention: links, reads and counts are the same after keeping and restoring."""
    trials = Trials()
    trials.saw("big", {"large"}, True, {"large": 1.0})
    trials.saw("big", {"blue"}, True, {"blue": 0.5})
    _quiet(trials, 2)
    back = Trials.restore(trials.kept())
    assert back.links == trials.links and back.read == trials.read and back.all == trials.all
    assert back.under == trials.under and back.over == trials.over and back.pay() == trials.pay()
    assert Trials.restore(None).links == {}


def _pair(kind: str) -> SimpleNamespace:
    """Intention: what the gate reads of a pair."""
    return SimpleNamespace(kind=kind, holds={})


def _explorer(company=None) -> tuple:
    """Intention: an explorer over eight token pairs and three concepts with trees of different sizes."""
    pairs = {f"t{i}": _pair("synthetic") for i in range(8)}
    pairs.update({"c1": _pair("concept"), "c2": _pair("concept"), "c3": _pair("concept")})
    deps = Dependencies()
    deps.saw("c1", {"t5": 1.0, "t6": 1.0})
    deps.saw("c3", {"t7": 1.0})
    deps.saw("c2", {"t4": 1.0, "t5": 1.0, "t6": 1.0})
    fed = Fed(SimpleNamespace(pairs=pairs), deps)
    fed.askable({"t1"})
    return Explorer(fed, Trials(), deps, company), deps, fed


def test_the_explorer_picks_the_waiting_then_the_closest_thinnest_then_the_next_in_turn():
    """Intention: with one asked and exploring paying in full, two new ones: the closest with the thinnest tree
    (c3, one feeder) and the next concept above the tokens in turn; a concept waiting on a trial under what is here
    comes first; none is one already asked, done or retired - and never a token's own pair (BUILD_LOG 2929)."""
    explorer, _, _ = _explorer(lambda name: ["t6", "c1", "c2", "c3"] if name == "t1" else [])
    explorer.trials.saw("c2", {"t1"}, True, {"t1": 1.0})
    explorer.trials.saw("t7", {"t1"}, True, {"t1": 1.0})
    waiting, new = explorer.pick(["t1"], {"t1"}, set(), {"t0"}, asked_now=1)
    assert waiting == ["c2"] and new == ["c3", "c1"]
    again_waiting, again = explorer.pick(["t1"], {"t1"}, {"c2", "c3", "c1"}, {"t0"}, asked_now=1)
    assert again_waiting == [] and again == []


def test_the_turn_goes_through_every_pair():
    """Intention: with nobody close, pick after pick takes each concept above the tokens once before any twice."""
    explorer, _, fed = _explorer()
    met = []
    for _ in range(len(fed.above)):
        met += explorer.pick([], set(), set(), asked_now=0)[1]
    assert sorted(met) == sorted(fed.above) == ["c1", "c2", "c3"]


def test_a_proven_link_makes_the_trees_ask_the_concept():
    """Intention: before, a piece with "t1" does not ask c3; a trial of t1 under c3 proven and kept, it does - and
    the link is written at no less than c3's usual weight."""
    explorer, deps, fed = _explorer()
    assert "c3" not in fed.askable({"t1"})
    explorer.trials.saw("c3", {"t1"}, True, {"t1": 0.2})
    _quiet(explorer.trials, 3)
    ended = explorer.trials.saw("c3", {"t1"}, True, {"t1": 0.2})
    assert explorer.keep("c3", ended["proven"]) == [["t1", "c3"]]
    assert deps.weights[("t1", "c3")] >= 1.0 and "c3" in fed.askable({"t1"})


def test_who_ran_together_is_read_from_the_sums():
    """Intention: a name's company is every name written together with it, never itself, never a stranger."""
    gram = Gram("cpu")
    gram.add(["a", "b"], torch.randn(2, 3))
    gram.add(["c", "a"], torch.randn(2, 3))
    gram.add(["d", "e"], torch.randn(2, 3))
    assert sorted(gram.company("a")) == ["b", "c"] and gram.company("d") == ["e"] and gram.company("zz") == []


def test_a_real_look_reads_some_concepts_quietly_and_the_trials_are_kept(tmp_path):
    """Intention: the Eye has met six tokens; a look at a piece with two of them reads other concepts quietly
    (counted in its trials) without any of them being tagged as fired on the piece; saved and opened again, the
    trials are as they were."""
    warp = WarpEye(tmp_path / "eye")
    eye = warp.eye

    def piece(tokens):
        """Intention: a web piece with these tokens on it."""
        data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
        return eye.heads.take(WEB, data, meta)

    for name in ("w0", "w1", "w2", "w3", "w4", "w5"):
        eye.see(piece([name]))
    # Intention: a concept above the tokens that stands on w0 - not fed by a piece with w3 and w5, so it is tried.
    eye.define("pet", "a pet", "test")
    eye.concept_dependencies.saw("pet", {"w0": 1.0})
    before = eye.tree_trials.all[0]
    eye.see(piece(["w3", "w5"]))
    assert eye.tree_trials.all[0] > before, "the look read concepts outside their trees"
    warp.save(force=True)
    back = WarpEye(tmp_path / "eye")
    assert back.eye.tree_trials.all == eye.tree_trials.all and back.eye.tree_trials.links == eye.tree_trials.links
    assert back.eye.concept_cycle.explorer.trials is back.eye.tree_trials
