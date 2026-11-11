# WARP2/warp2/seed/tests/test_a_phone_is_a_golem_however_strong.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/seed/tests/test_a_phone_is_a_golem_however_strong.py
#  Used by   : pytest.
#  Uses      : warp2/seed/bloom.py (is_phone, probe_hardware, fit_hardware).
#  Description:
#    A phone is fitted as a light warp however strong it is: the same
#    hardware that makes a home computer a nexus (16 GB, 8 cores, 100 GB
#    free) makes a phone a light warp, with the full graph and the model
#    panel left to its nexus. A machine is a phone when Android says so
#    itself, never from how strong or weak it is. The probe says which.
#  User intention (Andrew, 2026-11-10 00:37): "It's an S21 Ultra." And
#    2026-10-18: "The phone is the lightest warp; the home computer is its
#    Nexus." (BUILD_LOG 1492.)
# ============================================================================
from __future__ import annotations

from warp2.seed import bloom

STRONG = {"machine_id": "m", "ram_total_mb": 16384, "disk_free_gb": 100.0, "cpu_cores": 8, "gpu": {"available": False}}


def test_the_same_strong_hardware_is_a_nexus_at_home_and_a_light_warp_on_a_phone():
    """Intention: 16 GB and 8 cores: nexus on a home computer; light, three pairs, the full graph deferred, on a phone."""
    home = bloom.fit_hardware(dict(STRONG))
    assert home["tier"] == bloom.NEXUS_TIER and home["is_nexus"] is True and home["phone"] is False
    phone = bloom.fit_hardware(dict(STRONG, phone=True))
    assert phone["tier"] == bloom.LIGHT_TIER and phone["is_nexus"] is False and phone["phone"] is True
    assert phone["eye_mode"] == "light" and phone["max_active_pairs"] == 3
    assert "full_kg_view" in phone["deferred_to_nexus"] and "multi_party_llm_panel" in phone["deferred_to_nexus"]


def test_a_weak_phone_is_still_a_relay_and_a_weak_computer_is_not_called_a_phone():
    """Intention: being a phone never lifts a tier, and weakness never makes a machine a phone."""
    tiny = {"machine_id": "t", "ram_total_mb": 512, "disk_free_gb": 0.2, "cpu_cores": 1, "gpu": {"available": False}}
    assert bloom.fit_hardware(dict(tiny, phone=True))["tier"] == bloom.RELAY_TIER
    assert bloom.fit_hardware(dict(tiny))["phone"] is False


def test_a_machine_is_a_phone_when_android_says_so():
    """Intention: Android's own root, Termux's mark, or Python's Android level - and nothing else."""
    assert bloom.is_phone(environ={}, has_android_level=False) is False
    assert bloom.is_phone(environ={"ANDROID_ROOT": "/system"}, has_android_level=False) is True
    assert bloom.is_phone(environ={"TERMUX_VERSION": "0.118"}, has_android_level=False) is True
    assert bloom.is_phone(environ={}, has_android_level=True) is True


def test_the_probe_says_whether_this_machine_is_a_phone(tmp_path):
    """Intention: the profile carries it, so the fit and the record both have it."""
    profile = bloom.probe_hardware(tmp_path)
    assert profile["phone"] is bloom.is_phone()
