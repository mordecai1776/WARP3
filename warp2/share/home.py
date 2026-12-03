# WARP3/warp2/share/home.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/home.py
#  Used by   : warp2/share/feed.py, warp2/work/side/share.py, warp2/share/tests/,
#              warp2/seed/{card,ways}.py.
#  Uses      : warp2/util.py (atomic_write_bytes), warp2/record/kept_file.py; stdlib hashlib, json, os,
#              pathlib, platform.
#  Description:
#    Where the shared public side lives and who this machine is in it. The
#    share folder is WARP3_SHARE_DIR; else the folder chosen when this warp
#    started from a seed by building on its maker (state/share/where.json,
#    ShareWhere - BUILD_LOG 1467); else beside the WARP3 folder
#    (APEX/WARP3_SHARE). In it each machine has its own
#    feed, feeds/<machine>/, with numbered chunk files and head.json. How far
#    this machine has written its own feed, and read each other machine's,
#    is kept in state/share/marks.json — this machine's own business.
#    The machine's name is the one its bloom recorded (state/seed/bloom.json),
#    else a short hash of the host's name.
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg ... So there needs to a lot of
#    communication." (BUILD_LOG 1155.)
# ============================================================================
"""The share folder, this machine's name in it, and how far each feed has been read."""
from __future__ import annotations

import hashlib
import json
import os
import platform
from pathlib import Path

# Intention: the setting that names the share folder; unset, it is beside the WARP3 folder.
SHARE_DIR_SETTING = "WARP3_SHARE_DIR"


class ShareWhere:
    """state/share/where.json: the share folder chosen when this warp started by building on its maker."""

    def __init__(self, state) -> None:
        """Intention: kept in this warp's own state."""
        self.path = Path(state) / "share" / "where.json"

    def folder(self) -> str:
        """Intention: the folder chosen; "" when none was."""
        from warp2.record.kept_file import read_kept
        return str(read_kept(self.path, {}).get("folder") or "")

    def keep(self, folder: str) -> None:
        """Intention: the folder written whole; "" keeps none."""
        from warp2.record.kept_file import write_kept
        write_kept(self.path, {"folder": str(folder)}, indent=1)


class ShareHome:
    """The share folder, this machine's feed in it, and this machine's marks."""

    def __init__(self, root, state, machine: str = "", share_dir=None) -> None:
        """Intention: the folder from the setting (or beside WARP3), the machine's name, and the marks file."""
        self.root, self.state = Path(root), Path(state)
        chosen = share_dir or os.environ.get(SHARE_DIR_SETTING, "") or (ShareWhere(state).folder() if state is not None else "")
        self.dir = Path(chosen) if chosen else self.root.parent / "WARP3_SHARE"
        self.machine = str(machine or self._machine_name())
        self.marks_path = self.state / "share" / "marks.json"

    def _machine_name(self) -> str:
        """Intention: the name the bloom recorded for this machine, else a short hash of the host's name."""
        try:
            said = json.loads((self.state / "seed" / "bloom.json").read_text(encoding="utf-8"))
            for holder in (said, said.get("plan") or {}, said.get("profile") or {}):
                if isinstance(holder, dict) and holder.get("machine_id"):
                    return str(holder["machine_id"])
        except (OSError, ValueError, AttributeError):
            pass
        return hashlib.sha256(platform.node().encode("utf-8")).hexdigest()[:16]

    @property
    def feeds(self) -> Path:
        """Intention: the folder every machine's feed is in."""
        return self.dir / "feeds"

    def feed_of(self, machine: str) -> Path:
        """Intention: one machine's feed folder."""
        return self.feeds / str(machine)

    def own_feed(self) -> Path:
        """Intention: this machine's feed folder."""
        return self.feed_of(self.machine)

    def peers(self) -> list:
        """Intention: every other machine with a feed in the share folder."""
        if not self.feeds.is_dir():
            return []
        return sorted(p.name for p in self.feeds.iterdir() if p.is_dir() and p.name != self.machine)

    def marks(self) -> dict:
        """Intention: how far this machine has written its feed and read each other's; {} at first."""
        try:
            return json.loads(self.marks_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def keep_marks(self, marks: dict) -> None:
        """Intention: the marks written whole, so a stop never leaves half of them."""
        from warp2.util import atomic_write_bytes
        self.marks_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.marks_path, json.dumps(marks, sort_keys=True).encode("utf-8"))
