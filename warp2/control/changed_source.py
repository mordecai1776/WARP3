# WARP3/warp2/control/changed_source.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/changed_source.py
#  Used by   : warp2/run.py (_Reload.asked, when it ends a sitting because the source changed),
#              warp2/control/tests/test_a_source_change_says_what_it_touched.py.
#  Uses      : (stdlib) json, sys, time, pathlib; warp2/record/swallowed.py (a failed write is said, never fatal).
#  Description:
#    WHAT A SOURCE CHANGE TOUCHED, MEASURED. The runner leaves and starts again whenever a file of its package
#    changes - about seven minutes each time, and whatever step was open is cut. On 2026-12-03 that happened four
#    times in twelve hours. A restart is only NEEDED when a file this process has already loaded changed: a file
#    not yet loaded is read new at its first import, and child processes (odd jobs, isolated steps) always load
#    new. Whether that would save restarts depends on how many changes touch only unloaded files, which nobody
#    has measured. This writes one line for each such ending - which changed files were loaded here and which
#    were not - to state/diagnostics/source_changes.jsonl. It changes nothing about when the runner restarts.
#    A restart is also what sends changed code through the start gate; any rule built on this must keep that.
#  User intention (Andrew, 2026-12-03 16:03): "anything we can do to make thing better".
# ============================================================================
"""Which changed source files this process had loaded, written down at each restart for a source change."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

RECORD = ("diagnostics", "source_changes.jsonl")


def changed(before: tuple, now: tuple) -> list:
    """Intention: the files that differ between two fingerprints of the source - changed, added or gone."""
    was, is_now = {row[0]: row for row in before}, {row[0]: row for row in now}
    return sorted(name for name in set(was) | set(is_now) if was.get(name) != is_now.get(name))


def loaded_files(root: Path, modules=None) -> set:
    """Intention: the files under the source root that this process has imported, named as the fingerprint names
    them (relative, forward slashes)."""
    base, found = Path(root).resolve(), set()
    for module in list((sys.modules if modules is None else modules).values()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        try:
            found.add(Path(file).resolve().relative_to(base).as_posix())
        except ValueError:
            continue
    return found


def what_it_touched(root: Path, before: tuple, now: tuple, modules=None) -> dict:
    """Intention: one change, split into the files this process had loaded and the ones it had not."""
    names, held = changed(before, now), loaded_files(root, modules)
    loaded = [name for name in names if name in held]
    return {"changed": len(names), "loaded": loaded, "not_loaded": [name for name in names if name not in held],
            "restart_was_needed": bool(loaded)}


def write_down(state: Path, root: Path, before: tuple, now: tuple, modules=None) -> dict:
    """Intention: the line for this change kept in the record; the line itself given back. A record that cannot
    be written is said and the runner goes on - this is a measurement, never a reason to stay or to stop."""
    line = {"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **what_it_touched(root, before, now, modules)}
    path = Path(state).joinpath(*RECORD)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")
    except OSError as exc:
        from warp2.record.swallowed import noted
        noted("control.changed_source.write_down", exc)
    return line
