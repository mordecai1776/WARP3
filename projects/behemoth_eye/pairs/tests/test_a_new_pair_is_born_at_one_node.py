# WARP3/projects/behemoth_eye/pairs/tests/test_a_new_pair_is_born_at_one_node.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_a_new_pair_is_born_at_one_node.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs/pop_config.toml, pairs/pop_net.py (PopNet).
#  Description:
#    Every new pop network is born with ONE active node and grows only to
#    what it needs. The old setting (77) made every network start huge.
#  User intention (Andrew): muse-470, 2026-10-23 ~23:11 CDT: "It's supposed to
#    start with one!"; muse-480 "it starts at one now"; muse-540 "It should
#    never start off with more than a single node." BUILD_LOG 583.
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

CONFIG = EYE / "pairs" / "pop_config.toml"


def _birth_count_in_file() -> int:
    """Intention: read the number straight from the file, no parser needed."""
    for line in CONFIG.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("initial_active_nodes"):
            return int(line.split("=", 1)[1].strip())
    raise AssertionError("initial_active_nodes is missing from pop_config.toml")


def test_the_birth_setting_is_one_node():
    """Intention: the live setting says one node at birth (it said 77)."""
    assert _birth_count_in_file() == 1


def test_a_new_pair_starts_with_one_active_node_per_side():
    """Intention: a network built from the live settings has exactly one active node."""
    net = PopNet("born_at_one_test", classes=3, kind=VECTOR, device="cpu")
    assert net.nodes() == 1


def test_a_one_node_pair_can_still_learn():
    """Intention: starting at one node must not break learning."""
    torch.manual_seed(0)
    net = PopNet("born_at_one_learns", classes=3, kind=VECTOR, device="cpu")
    x = torch.randn(16, net.width)
    t = torch.softmax(torch.randn(16, 3), dim=1)
    for _ in range(5):
        out = net.learn(x, t)
    assert isinstance(out, dict)
    assert net.nodes() >= 1
