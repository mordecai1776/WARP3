# WARP3/projects/behemoth_eye/eye/tests/test_master_carry_learns_what_to_carry.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_master_carry_learns_what_to_carry.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye, Metadata, MasterCarry,
#              growth/fork.py, keeping.py, training/stages.py); numpy, torch.
#  Description:
#    Verifies the learned master-carry gate (`MasterCarry`):
#      1. Starts at one node (PopPair) with neutral ~0.5 carry weights so
#         nothing is dropped prematurely.
#      2. Leave-one-out learning (`learn_from_master`) raises the carry weight
#         of a helpful activated pair and lowers the carry weight of a harmful
#         distractor pair.
#      3. `Eye.see` + `teach_master` wires candidates/weights end-to-end, and
#         `Fork.undo` + `save`/`load` preserve the learned gate.
#  User intention (Andrew, 2026-12-09): "ok lets also build a system to learn
#    what it needs to carry to the master network"
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.growth.fork import Fork  # noqa: E402
from behemoth_eye.eye.keeping import load, save  # noqa: E402
from behemoth_eye.eye.master_carry import MasterCarry  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, identity  # noqa: E402
from behemoth_eye.eye.training.stages import teach_master  # noqa: E402


class _EchoMaster:
    """Stand-in master that echoes the pooled carry slice directly, so leave-one-out credit is exact."""

    # Intention: the made-up stand-in's read, giving the code under test only what this test needs.
    def read(self, inputs: torch.Tensor) -> torch.Tensor:
        return torch.tanh(inputs[:, -SPACE_WIDTH:])


# Intention: master carry learns to keep helpful and drop harmful pairs.
def test_master_carry_learns_to_keep_helpful_and_drop_harmful_pairs():
    gate = MasterCarry(device="cpu")
    # Born with one node (Andrew's rule).
    assert gate.pair.normal.nodes() == 1
    candidates = [
        {"name": "helpful_cue", "strength": 1.0, "fired": True},
        {"name": "harmful_noise", "strength": 1.0, "fired": False},
    ]
    w0 = gate.weights_for(candidates)
    assert 0.35 < w0["helpful_cue"] < 0.65 and 0.35 < w0["harmful_noise"] < 0.65

    master = _EchoMaster()
    settled = torch.zeros(4, SPACE_WIDTH)
    base_pooled = torch.zeros(SPACE_WIDTH)
    # Target aligns with helpful_cue and opposes harmful_noise.
    wanted = torch.tanh(identity("helpful_cue") - identity("harmful_noise"))

    for _ in range(150):
        res = gate.learn_from_master(master, settled, base_pooled, candidates, wanted)
        assert res["taught"] == 2

    w1 = gate.weights_for(candidates)
    assert w1["helpful_cue"] > w1["harmful_noise"] + 0.15, (
        f"expected helpful_cue carried much more than harmful_noise, got {w1}"
    )
    assert gate.learned_counts["helped"] > 0 and gate.learned_counts["hurt"] > 0


# Intention: master carry end to end fork and persistence.
def test_master_carry_end_to_end_fork_and_persistence(tmp_path):
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "high light", "Andrew")
    eye.settings["activation_point"] = -10.0
    eye.settings["fire_point"] = -10.0
    eye.settings["rerun_max"] = 1

    pic = np.full((3, 16, 16), 200, dtype=np.uint8)
    taken = eye.heads.take("picture", pic, Metadata("picture"))
    seen = eye.see(taken)
    assert seen.carry_candidates and "bright" in seen.carry_weights

    fork = Fork(eye, ["bright"])
    before_counts = dict(eye.master_carry.learned_counts)
    said = teach_master(eye, seen)
    assert "master_carry" in said
    fork.undo(eye)
    assert eye.master_carry.learned_counts == before_counts

    # Persist and restore.
    teach_master(eye, seen)
    after_counts = dict(eye.master_carry.learned_counts)
    path = tmp_path / "eye.pt"
    save(eye, path)
    loaded = load(path, device="cpu")
    assert loaded.master_carry.learned_counts == after_counts
    assert loaded.master_carry.weights_for(seen.carry_candidates) == eye.master_carry.weights_for(seen.carry_candidates)
