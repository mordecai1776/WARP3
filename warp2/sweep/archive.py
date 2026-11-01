# WARP2/warp2/sweep/archive.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/sweep/archive.py
#  Used by   : warp2/sweep/work_sweep.py.
#  Uses      : warp2/work/queue.py (reopen — the one writer of a unit's
#              state); stdlib shutil, time, pathlib.
#  Description:
#    A slop file taken out of the tree and made again: moved (never deleted)
#    to archive/_slop/<date>/<its path> (a folder the index sets aside), the store's claim that the loop built
#    it ended with the reason, and its build unit reopened so the make cycle
#    makes it from the start. An area whose file is gone is also found unbuilt
#    by the next derivation, so the file comes back either way.
#  User intention (Andrew, 2026-09-24): archive and remake — "old parts of code
#    if saved will be moved to their own folder."
# ============================================================================
from __future__ import annotations

import shutil
import time
from pathlib import Path


def archive_and_remake(root, store, queue, path: str, why: str) -> dict:
    """Intention: the file moved aside, its claims ended, its build reopened; what was done."""
    root = Path(root)
    source = root / path
    home = root / "archive" / "_slop" / time.strftime("%Y-%m-%d") / path
    home.parent.mkdir(parents=True, exist_ok=True)
    if home.exists():
        home = home.with_name(f"{home.stem}.{time.strftime('%H%M%S')}{home.suffix}")
    moved = False
    if source.is_file():
        shutil.move(str(source), str(home))
        moved = True
    ended = 0
    for fact in store.current(subject=path, attr="built_by"):
        store.invalidate(str(fact["key"]), reason=f"slop: {why}")
        ended += 1
    reopened = []
    for kind in ("build", "test"):
        item = f"work:{kind}:{path}"
        if store.current(subject=item, attr="state"):
            queue.reopen(item, why=f"slop swept out: {why}")
            reopened.append(item)
    store.assert_fact(path, "has", attr="swept_as_slop", value=str(why)[:300])
    return {"path": path, "moved_to": home.relative_to(root).as_posix() if moved else "",
            "claims_ended": ended, "reopened": reopened}
