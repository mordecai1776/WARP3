# WARP3/projects/behemoth_eye/eye/tests/test_owed_birth_rows_and_practice_carry.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_owed_birth_rows_and_practice_carry.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye, MasterPractice, UsedByMaster,
#              MasterCarry); torch.
#  Description:
#    Verifies:
#      1. `Eye.retrain_owed_birth` settles owed hidden and synthetic pairs from
#         their kept `hidden_birth` / `synthetic_birth` rows and records payment
#         in `used_by_master` (closes 2799 & 2801).
#      2. `MasterPractice.practice(..., carry_gate=...)` trains `MasterCarry` on
#         kept carry contexts and round-trips through `kept()` / `restore()`.
#  User intention (Andrew, 2026-12-09): unblock training and close wiring gaps.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.master_carry import MasterCarry  # noqa: E402
from behemoth_eye.eye.master_practice import MasterPractice  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, identity  # noqa: E402
from behemoth_eye.eye.used_by_master import UsedByMaster  # noqa: E402


# Intention: owed hidden and synthetic pairs are paid from birth rows.
def test_owed_hidden_and_synthetic_pairs_are_paid_from_birth_rows():
    eye = Eye(slots=4, device="cpu")
    hid = eye.concepts.add_hidden(["piece 1"])
    syn = eye.concepts.add_synthetic("tok_x", "warp")
    eye.concept_activation.join(hid.name)
    eye.concept_activation.join(syn.name)
    eye.used_by_master = UsedByMaster({
        hid.name: {"used": 2, "owed": 1, "retrained": 0},
        syn.name: {"used": 1, "owed": 1, "retrained": 0},
    })

    width = hid.pair.normal.width
    torch.manual_seed(21)
    pos = torch.ones(3, width)
    neg = -torch.ones(3, width)
    eye.hidden_birth.record(hid.name, pos, neg)
    eye.synthetic_birth.record(syn.name, pos, neg, by="warp", piece="piece 1")
    assert set(eye.used_by_master.owed([hid.name, syn.name])) == {hid.name, syn.name}

    paid = eye.retrain_owed_birth()
    paid_paths = {row["name"]: row["path"] for row in paid}
    assert paid_paths == {hid.name: "hidden_birth", syn.name: "synthetic_birth"}
    assert eye.used_by_master.owed([hid.name, syn.name]) == []


# Intention: master practice trains carry gate and persists contexts.
def test_master_practice_trains_carry_gate_and_persists_contexts():
    eye = Eye(slots=4, device="cpu")
    mp = MasterPractice()
    gate = MasterCarry(device="cpu")
    settled = torch.zeros(4, SPACE_WIDTH)
    base_pooled = torch.zeros(SPACE_WIDTH)
    candidates = [
        {"name": "cue_a", "strength": 1.0, "fired": True},
        {"name": "cue_b", "strength": 1.0, "fired": False},
    ]
    wanted_a = torch.tanh(identity("cue_a"))
    wanted_b = torch.tanh(identity("cue_b"))
    m_in = torch.cat([settled.reshape(-1), base_pooled])

    for i in range(6):
        w = wanted_a if i % 2 == 0 else wanted_b
        lbl = "a" if i % 2 == 0 else "b"
        mp.add(m_in, w, lbl, carry_context={"settled": settled, "base_pooled": base_pooled, "candidates": candidates})

    restored = MasterPractice.restore(mp.kept())
    assert len(restored.carry_contexts) == 6
    res = restored.practice(eye.master, patience=2, carry_gate=gate)
    assert res["carry_taught"] > 0
