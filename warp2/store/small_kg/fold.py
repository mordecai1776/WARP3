# WARP3/warp2/store/small_kg/fold.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/fold.py
#  Used by   : warp2/work/side/keep_kg_small.py (each turn, after the record's
#              closed segments are held small).
#  Uses      : warp2/store/small_kg/{layout,names}.py, warp2/record/detached.py
#              (started outside the turn, one at a time).
#  Description:
#    THE RECORD FOLDED IN AS IT GROWS. When the record holds small a segment
#    the small KG's build has not folded in yet, a new build is started in a
#    process of its own (python -m warp2.store.small_kg.build), outside the
#    turn - it takes minutes, the turn takes seconds - with what it says
#    written to state/diagnostics/small_kg_build.log as it goes. Only one runs
#    at a time; while it runs, the warp reads the newer segments from the lane
#    as before (edge.py), and turns to the new build when it is in use.
#  User intention (Andrew, 2026-11-15 13:24): "It should unfold parts of that as
#    needed as it's going, so everything's in its smallest form until it's
#    about to be used." (13:26): "it's a growing system."
# ============================================================================
"""Start a build of the small KG when the record holds small more than the build has folded in."""
from __future__ import annotations

from pathlib import Path

from warp2.store.small_kg.layout import read_layout, record_home
from warp2.store.small_kg.names import read_json


def behind(store_dir) -> list:
    """Intention: the segments the record holds small that the build in use has not folded in, oldest first."""
    done = read_json(record_home(store_dir) / "done.json", {})
    through = str(read_layout(store_dir).get("through") or "")
    return sorted(name for name in done if name > through)


def start_fold(root, state) -> dict:
    """Intention: a build started when the record is ahead of the small KG and none is running; what was done."""
    from warp2.record.detached import start_once
    from warp2.store.store import store_home
    waiting = behind(store_home(Path(state)))
    if not waiting:
        return {"started": False, "why": "the small KG holds every segment held small", "waiting": 0}
    started = start_once("small_kg_build", "warp2.store.small_kg.build", [Path(state)], root, state)
    return {**started, "waiting": len(waiting)}
