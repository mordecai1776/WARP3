# WARP2/warp2/ui/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/__init__.py
#  Used by   : warp2/run.py, callers.
#  Uses      : warp2.ui.snapshot, warp2.ui.observer.
#  Description:
#    Package entrypoint for UI and observer cockpit.
#  User intention (Andrew):
#    Headless snapshot is always importable; GUI cockpit launches on desktop.
# ============================================================================
from __future__ import annotations

from warp2.ui.snapshot import ObserverSnapshot

try:
    from warp2.ui.observer import ObserverWindow, launch_cockpit
except Exception:  # pragma: no cover
    ObserverWindow = None  # type: ignore
    launch_cockpit = None  # type: ignore

__all__ = ["ObserverSnapshot", "ObserverWindow", "launch_cockpit"]
