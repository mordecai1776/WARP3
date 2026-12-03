# WARP3/projects/behemoth_eye/eye/tests/test_node_counts_carry_birth.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_node_counts_carry_birth.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/node_counts.py (no torch needed).
#  Description:
#    The capture's per-pair node counts carry each side's BIRTH count (from
#    the network's own birth receipt) next to its current mask count, and a
#    side with no receipt says unknown (None), never a guess.
#  User intention (Andrew): every model is born at one node (muse-540);
#    muse-541 asked that the proof be checkable from the receipt itself,
#    per side. BUILD_LOG 586.
# ============================================================================
from types import SimpleNamespace
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "birth_count_test", Path(__file__).parents[1] / "node_counts.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Mask:
    """Intention: the smallest stand-in for a torch mask: `> 0.5`, `.sum().item()`."""

    def __init__(self, values):
        self.values = values

    def __gt__(self, threshold):
        return Mask([value > threshold for value in self.values])

    def sum(self):
        return SimpleNamespace(item=lambda: sum(self.values))


class Concept:
    """Intention: a concept whose pair is resident; counting must never load it."""

    def __init__(self, resident):
        self.resident = resident

    def peek_pair(self):
        return self.resident


def _net(mask, birth=None):
    """Intention: one side with a current mask and, if given, a birth receipt."""
    net = SimpleNamespace(model=SimpleNamespace(active_mask=Mask(mask)))
    if birth is not None:
        net.birth = birth
    return net


def test_each_side_reports_its_birth_count_apart_from_its_current_mask():
    """Intention: grown since birth — current 3, born 1 — and both are shown."""
    pair = SimpleNamespace(normal=_net([1.0, 1.0, 1.0], {"active_nodes": 1, "read": "at_birth"}),
                           inverse=_net([1.0], {"active_nodes": 1, "read": "at_birth"}))
    rows = module.resident_node_counts(SimpleNamespace(pairs={"cat": Concept(pair)}))
    assert rows["cat"]["normal_born_nodes"] == 1
    assert rows["cat"]["inverse_born_nodes"] == 1
    assert rows["cat"]["normal_active_nodes"] == 3


def test_a_side_without_a_receipt_says_unknown_not_its_current_count():
    """Intention: no receipt -> None, even though the current mask is readable."""
    pair = SimpleNamespace(normal=_net([1.0, 1.0]),
                           inverse=_net([1.0], {"active_nodes": None, "read": "saved_before_birth_receipts"}))
    rows = module.resident_node_counts(SimpleNamespace(pairs={"cat": Concept(pair)}))
    assert rows["cat"]["normal_born_nodes"] is None
    assert rows["cat"]["inverse_born_nodes"] is None
    assert rows["cat"]["complete"] is True
