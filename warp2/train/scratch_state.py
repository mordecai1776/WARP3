# WARP2/warp2/train/scratch_state.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/scratch_state.py
#  Used by   : warp2/train/centroid_cluster_training.py, projects/master/until.py,
#              projects/behemoth_eye/eye/warp_eye.py.
#  Uses      : tempfile, pathlib.
#  Description:
#    A throwaway state folder for work that was given no state folder. It
#    lives outside the tree, one per process, and is never the real state.
#  User intention (Andrew, 2026-09-18): "when fixing loose ends, build the
#    prevention into the system so they cannot recur" — a part with no state
#    folder wrote into WARP2/state through a bare "state" path.
# ============================================================================
from __future__ import annotations

import tempfile
from pathlib import Path

_HOME: list = []


# Intention: one scratch folder per process, made the first time it is asked for.
def scratch_state() -> Path:
    """Intention: where state goes when none was given — never the real tree."""
    if not _HOME:
        _HOME.append(Path(tempfile.mkdtemp(prefix="warp2_scratch_state_")))
    return _HOME[0]
