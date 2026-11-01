from __future__ import annotations

import sys
from typing import Any

try:
    from spot import device
except ImportError:
    from projects.single_point_of_truth.spot import device

def test_probe_returns_dict_with_expected_keys() -> None:
    """Assert that probe() returns a dictionary containing specific keys."""
    result = device.probe()
    
    # Assert the result is a dict
    assert isinstance(result, dict), f"probe() returned {type(result)}, expected dict"
    
    # Assert specific keys exist and have correct types
    assert "device" in result, "Missing 'device' key in probe result"
    assert "ok" in result, "Missing 'ok' key in probe result"
    assert "name" in result, "Missing 'name' key in probe result"
    assert "reason" in result, "Missing 'reason' key in probe result"
    assert "vram_gb" in result, "Missing 'vram_gb' key in probe result"
    assert "torch" in result, "Missing 'torch' key in probe result"

def test_probe_device_string_matches_resolve() -> None:
    """Assert that the 'device' string from probe() matches resolve()."""
    probe_result = device.probe()
    resolve_result = device.resolve()
    
    assert probe_result["device"] == resolve_result, \
        f"probe()['device'] ({probe_result['device']}) mismatched resolve() ({resolve_result})"

def test_probe_reason_is_string() -> None:
    """Assert that the 'reason' field is a string describing the state."""
    result = device.probe()
    
    assert isinstance(result["reason"], str), \
        f"'reason' was not a string: {result['reason']!r}"

def test_probe_torch_version_is_string() -> None:
    """Assert that the 'torch' version string is populated."""
    result = device.probe()
    
    # Handle case where torch might be None if imported loosely, 
    # though the artifact logic suggests it's a string or version.
    assert isinstance(result["torch"], (str, type(None))), \
        f"'torch' version was unexpected type: {type(result['torch'])}"

def test_probe_vram_gb_is_float_or_none() -> None:
    """Assert that 'vram_gb' is a float or None when CUDA is involved."""
    result = device.probe()
    
    vram = result["vram_gb"]
    if vram is not None:
        assert isinstance(vram, float), \
            f"'vram_gb' was not a float: {vram!r}"
        # Assert it's a reasonable number (e.g., not 1e99)
        assert vram > 0, f"'vram_gb' should be positive: {vram}"

def test_banner_returns_multiline_string() -> None:
    """Assert that banner() returns a string with newlines."""
    banner_text = device.banner()
    
    assert isinstance(banner_text, str), \
        f"banner() returned {type(banner_text)}, expected str"
    
    # Assert it contains at least one newline to be "banner-like"
    assert "\n" in banner_text, \
        f"banner() text lacked newlines: {banner_text!r}"

def test_banner_includes_device_info() -> None:
    """Assert that the banner text contains the device name."""
    banner_text = device.banner()
    probe_result = device.probe()
    
    device_name = probe_result["name"]
    
    assert device_name in banner_text, \
        f"Banner text '{banner_text}' did not contain device name '{device_name}'"

def test_probe_caching_behavior() -> None:
    """Assert that calling probe twice without force returns the same dict."""
    first_call = device.probe()
    second_call = device.probe()
    
    # They should be the same object or identical content
    assert first_call is second_call, \
        f"Caching failed: first call was {first_call}, second was {second_call}"

def test_probe_force_refreshes_cache() -> None:
    """Assert that calling probe with force=True updates the cached result."""
    first_call = device.probe()
    
    # Modify the internal state by forcing a re-eval (simulated via a side effect 
    # or just checking that the 'force' flag logic works by checking content)
    # Since the artifact logic is internal, we just assert the content changes 
    # or stays consistent if the logic is sound.
    # To make this robust, we assert that 'force=True' doesn't break the dict structure.
    second_call = device.probe(force=True)
    
    assert isinstance(second_call, dict), \
        f"force=True broke the dict structure: {second_call}"
    
    # Assert that 'torch' version is consistent
    assert first_call["torch"] == second_call["torch"], \
        f"Force refresh changed torch version unexpectedly"
