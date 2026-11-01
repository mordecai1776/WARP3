# WARP2/projects/behemoth_eye/pairs/tests/test_a_network_keeps_its_birth_receipt.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_a_network_keeps_its_birth_receipt.py
#  Used by   : pytest; CHECK_FIXES.bat (needs torch).
#  Uses      : projects/behemoth_eye/pairs/pop_net.py (PopNet).
#  Description:
#    A new pop network records how many active nodes it had at birth; the
#    receipt survives growth and a save/restore; a network saved before
#    receipts existed comes back with an honest unknown.
#  User intention (Andrew): every model is born at one node (muse-540); the
#    proof must be checkable from the receipt itself (muse-541). BUILD_LOG 586.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

EYE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EYE.parent))
sys.path.insert(0, str(EYE.parents[1]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402


def test_a_new_network_carries_a_birth_receipt_of_one():
    """Intention: the receipt is read from the network at birth — one node."""
    net = PopNet("birth_receipt_new", classes=3, kind=VECTOR, device="cpu")
    assert net.birth == {"active_nodes": 1, "read": "at_birth"}


def test_the_receipt_survives_learning_and_a_save_and_restore():
    """Intention: growth changes the mask, never the birth receipt."""
    torch.manual_seed(0)
    net = PopNet("birth_receipt_kept", classes=3, kind=VECTOR, device="cpu")
    x = torch.randn(16, net.width)
    t = torch.softmax(torch.randn(16, 3), dim=1)
    for _ in range(5):
        net.learn(x, t)
    back = PopNet.restore(net.kept(), device="cpu")
    assert back.birth == {"active_nodes": 1, "read": "at_birth"}


def test_a_network_saved_before_receipts_comes_back_unknown():
    """Intention: no guess from the config or the mask for an old save."""
    net = PopNet("birth_receipt_old", classes=3, kind=VECTOR, device="cpu")
    kept = net.kept()
    kept.pop("birth")
    back = PopNet.restore(kept, device="cpu")
    assert back.birth["active_nodes"] is None
    assert back.birth["read"] == "saved_before_birth_receipts"
