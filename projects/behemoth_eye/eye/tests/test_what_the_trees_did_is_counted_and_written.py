# WARP3/projects/behemoth_eye/eye/tests/test_what_the_trees_did_is_counted_and_written.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_what_the_trees_did_is_counted_and_written.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/tree_tally.py (TreeTally); eye/tree_explore.py (Explorer.room); eye/tree_trials.py (Trials);
#              the Eye, its web head and WarpEye (real looks; trees.json at a save); warp2/record/kept_file.py.
#  Description:
#    What the trees did is counted, and exploring is held to its measure of time (BUILD_LOG 2929). Checked: a
#    cascade's cycles, asked, ran, fired and quiet reads are added up and come back as kept; exploring's room is
#    the cascade's own pair seconds times what exploring pays; with no room a real look still makes exactly one
#    quiet read, and with room it makes more; and a save writes the counts, the trials and the chain lessons
#    beside the Eye.
#  User intention (Andrew, 2026-12-13 19:44): "continue". (2026-12-13 11:21): "only a few should be tought or
#    fire at any given time".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.tree_explore import Explorer  # noqa: E402
from behemoth_eye.eye.tree_tally import TreeTally  # noqa: E402
from behemoth_eye.eye.tree_trials import Trials  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB, WarpEye  # noqa: E402


def test_a_cascade_is_added_to_the_counts_and_they_come_back_as_kept():
    """Intention: two cycles (one a second pass), what they asked, ran and fired, and one cycle of exploring."""
    run = SimpleNamespace(
        cycles=[{"asked": 5, "activated": ["a", "b"], "fired": ["a"]}],
        rerun_cycles=[{"asked": 2, "activated": ["c"], "fired": []}],
        explored=[{"read": 3, "fired": ["x"], "proven": [["a", "x"]], "dropped": 2, "seconds": 0.5}],
        pair_seconds=1.5)
    tally = TreeTally()
    tally.look(run)
    tally.joined(2)
    assert tally.counts == {"looks": 1, "cycles": 2, "asked": 7, "ran": 3, "fired": 1, "quiet_reads": 3,
                            "quiet_fired": 1, "links_proven": 1, "links_dropped": 2, "joined_made": 2,
                            "pair_seconds": 1.5, "explore_seconds": 0.5}
    assert TreeTally.restore(tally.kept()).counts == tally.counts and TreeTally.restore(None).counts["looks"] == 0


def test_exploring_has_the_cascades_own_pair_seconds_times_what_it_pays():
    """Intention: paying in full, as long as the pairs took; with every trial so far dropped, a small part of it."""
    trials = Trials()
    explorer = Explorer(SimpleNamespace(order=[]), trials, None)
    assert explorer.room(4.0) == 4.0 and explorer.room(0.0) == 0.0
    trials.dropped = 3
    assert explorer.room(4.0) == 1.0


def _piece(eye, tokens):
    """Intention: a web piece with these tokens on it."""
    data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
    return eye.heads.take(WEB, data, meta)


def test_with_no_room_a_look_still_makes_one_quiet_read_and_with_room_more(monkeypatch):
    """Intention: the Eye knows eight tokens and three concepts above them; a look at two tokens that feed none of
    the three, with no room for exploring, reads exactly one of them quietly; with all the room it could want it
    reads more than one."""
    eye = Eye(slots=2, device="cpu")
    for name in ("w0", "w1", "w2", "w3", "w4", "w5", "w6", "w7"):
        eye.see(_piece(eye, [name]))
    # Intention: three concepts above the tokens, each standing on a token that is not on the piece looked at.
    for concept, token in (("pet", "w0"), ("toy", "w1"), ("den", "w2")):
        eye.define(concept, concept, "test")
        eye.concept_dependencies.saw(concept, {token: 1.0})
    explorer = eye.concept_cycle.explorer
    monkeypatch.setattr(explorer, "room", lambda pair_seconds: 0.0)
    before = eye.tree_tally.counts["quiet_reads"]
    eye.see(_piece(eye, ["w3", "w5"]))
    assert eye.tree_tally.counts["quiet_reads"] - before == 1
    monkeypatch.setattr(explorer, "room", lambda pair_seconds: float("inf"))
    before = eye.tree_tally.counts["quiet_reads"]
    eye.see(_piece(eye, ["w3", "w5"]))
    assert eye.tree_tally.counts["quiet_reads"] - before > 1
    assert eye.tree_tally.counts["looks"] == 10 and eye.tree_tally.counts["asked"] > 0


def test_a_save_writes_what_the_trees_did_beside_the_eye(tmp_path):
    """Intention: trees.json carries the counts, the trials and the chain lessons, and they are kept with the Eye."""
    from warp2.record.kept_file import read_kept
    warp = WarpEye(tmp_path / "eye")
    eye = warp.eye
    eye.see(_piece(eye, ["fur", "paw"]))
    eye.see(_piece(eye, ["fur", "paw"]))
    eye.chain_turns.took("pet", False)
    warp.save(force=True)
    shape = read_kept(tmp_path / "eye" / "trees.json", None)
    assert shape["did"]["looks"] == 2 and shape["did"] == eye.tree_tally.kept()
    assert set(shape["trials"]) == {"open", "proven", "dropped", "pays", "quiet_reads", "quiet_fired"}
    assert shape["chain_lessons"] == {"concepts": 1, "held": 1, "free": 0}
    assert WarpEye(tmp_path / "eye").eye.tree_tally.counts == eye.tree_tally.counts
