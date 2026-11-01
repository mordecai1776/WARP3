# WARP2/projects/behemoth_eye/pairs/tests/test_the_eye_owns_its_network_settings.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_the_eye_owns_its_network_settings.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs/pop_source.py (TESTED_RUN).
#  Description:
#    The settings every Eye network is built from live inside the Eye, so
#    cleaning up an old run folder of the adaptive layers project cannot stop
#    every network from building.
#  User intention (Andrew): the Eye must keep working. 2026-10-09, "ok lets get
#    it done" — fix 4.10 of claude/warp2_fix_plan_2026_10_09.md (check C12:
#    136 test failures came from that one file missing).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

EYE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EYE.parent))

from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.pop_source import TESTED_RUN  # noqa: E402


def test_the_settings_are_the_eyes_own_file():
    """Intention: inside projects/behemoth_eye, and there."""
    assert EYE in TESTED_RUN.resolve().parents and TESTED_RUN.is_file()


def test_pop_net_restores_when_adapted_grow_threshold_falls_below_birth_density():
    """Intention: factor_adaptation can lower grow_threshold to 0.300 while birth density is 77/191 (0.403); PopNet.restore still loads the saved network and its growth state."""
    net = PopNet("density_guard_test", classes=3, device="cpu")
    active_before = net.nodes()
    net.config.adaptive.grow_threshold = 0.3
    saved = net.kept()
    # Simulate an older checkpoint saved before _restorable_config ran on kept():
    saved["config"]["graph"]["initial_active_nodes"] = 77
    saved["config"]["graph"]["node_bank_size"] = 191
    saved["config"]["adaptive"]["grow_threshold"] = 0.3

    restored = PopNet.restore(saved, device="cpu")
    assert abs(restored.config.adaptive.grow_threshold - 0.3) < 1e-6
    assert restored.nodes() == active_before

