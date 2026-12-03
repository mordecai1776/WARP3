# WARP3/warp2/control/tests/test_stall_load_keeps_unknown_measurements.py
# Pathway   : warp2/control/tests/test_stall_load_keeps_unknown_measurements.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/control/stall_trial.py; stdlib sys, types.
# Description: A load reader that fails keeps its reason and unknown values, rather than an empty measurement.
# User intention: Andrew's worker rules require missing measurements and read errors to be explicit.
"""A synthetic trial must distinguish unavailable load readings from measured numbers."""
import sys
from types import SimpleNamespace

import pytest

from warp2.control import stall_trial


def test_missing_psutil_and_unavailable_loadavg_are_explicit(monkeypatch):
    """Intention: platforms with neither reader retain unknown values and both causes."""
    monkeypatch.setitem(sys.modules, "psutil", None)
    def unavailable():
        """Intention: simulate Windows lacking a load-average reading."""
        raise OSError("load average unavailable")
    monkeypatch.setattr(stall_trial.os, "getloadavg", unavailable, raising=False)
    got = stall_trial.load()
    assert got["cpu_percent"] is None and got["free_mb"] is None and got["loadavg"] is None
    assert len(got["errors"]) == 2
    assert "psutil" in got["errors"][0] and "load average unavailable" in got["errors"][1]


def test_fallback_keeps_load_average_without_inventing_ram_or_cpu(monkeypatch):
    """Intention: fallback is a distinct measured quantity, not a CPU percentage or RAM value."""
    monkeypatch.setitem(sys.modules, "psutil", None)
    monkeypatch.setattr(stall_trial.os, "getloadavg", lambda: (1., 2., 3.), raising=False)
    got = stall_trial.load()
    assert got["loadavg"] == [1., 2., 3.]
    assert got["cpu_percent"] is None and got["free_mb"] is None
    assert len(got["errors"]) == 1


def test_failed_second_read_preserves_successful_cpu_measurement(monkeypatch):
    """Intention: one unavailable measurement does not erase another that was actually taken."""
    def no_memory():
        """Intention: a permitted reading fails with its stated OS reason."""
        raise OSError("memory reading denied")
    module = SimpleNamespace(cpu_percent=lambda interval: 23., virtual_memory=no_memory, Error=OSError)
    monkeypatch.setitem(sys.modules, "psutil", module)
    monkeypatch.setattr(stall_trial.os, "getloadavg", lambda: (1., 2., 3.), raising=False)
    got = stall_trial.load()
    assert got["cpu_percent"] == 23. and got["free_mb"] is None
    assert got["loadavg"] == [1., 2., 3.]
    assert any("memory reading denied" in why for why in got["errors"])


def test_unexpected_reader_bug_is_not_reported_as_missing_dependency(monkeypatch):
    """Intention: coding failures propagate instead of being silently replaced by another quantity."""
    def broken(interval):
        """Intention: simulate a bug rather than an unavailable OS measurement."""
        raise ValueError("broken reader")
    monkeypatch.setitem(sys.modules, "psutil", SimpleNamespace(cpu_percent=broken, Error=OSError))
    with pytest.raises(ValueError, match="broken reader"):
        stall_trial.load()
