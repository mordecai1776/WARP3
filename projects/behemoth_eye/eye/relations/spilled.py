# WARP3/projects/behemoth_eye/eye/relations/spilled.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/spilled.py
#  Used by   : eye/relations/gram.py (the pairwise sums of a Gram).
#  Uses      : numpy, torch; warp2/record/kept_file.py (write_kept); stdlib atexit, collections.abc, os, shutil,
#              tempfile, threading.
#  Description:
#    Tables that can leave memory and come back. A set of named tensors that is used like a dict. Told to `spill`,
#    it writes each tensor to a plain file of its own numbers (no packing of any kind) in a folder of this process
#    and drops them from memory; the next time any of them is touched they are read back, exactly as they were,
#    and the files are removed. It says whether it was touched since it was last asked, so only tables nobody is
#    using are let go - one in use stays. `busy` is held around any change made in place, so a table is never
#    written out half changed. While spilled, a block of a table can be read, and amounts added at places of it,
#    in the file itself (block, add_at - BUILD_LOG 2880), so a few numbers never bring every table back; and a new
#    name widens every table in its file (grow - BUILD_LOG 2913). `sizes` says
#    what each table is and whether it is in memory without bringing any back (BUILD_LOG 2883).
#  User intention (Andrew, 2026-11-26 20:36): "the ram use should be adaptive and all the models should all be
#    spread out like air llm it should not ever have to paws for ram"; 21:36: "The memory should be able to be
#    adaptive moment to moment"; 22:07: "Get all of it done and working".
# ============================================================================
"""Named tensors that can be written out of memory and read back when next touched."""
from __future__ import annotations

import atexit
import os
import shutil
import tempfile
import threading
from collections.abc import MutableMapping
from pathlib import Path

import numpy as np
import torch

from warp2.record.kept_file import write_kept

_FOLDER = {"path": None}
PREFIX = "warp_spilled_"
OWNER = "owner.pid"
# Intention (Andrew, 2026-12-10: "This is why we build in safeguards ... fix it"): spilling never takes the disk
# below this much free room. A spill that would is not made; the tables stay in memory.
DISK_RESERVE_BYTES = int(float(os.environ.get("WARP3_SPILL_DISK_RESERVE_GB", "10")) * (1 << 30))
# Intention (BUILD_LOG 2913): how many bytes of rows are copied at once when a spilled table is widened in its file.
SLICE_BYTES = 64 << 20


def _alive(pid: int) -> bool:
    """Intention: is that process still running (never signals it)."""
    try:
        import psutil
        return psutil.pid_exists(pid)
    except Exception:
        return True   # cannot tell: keep its folder


def _owners(folder: Path) -> list:
    """Intention: the processes a spill folder belongs to - its owner note, else the pids its tables were named by."""
    try:
        return [int((folder / OWNER).read_text().strip())]
    except (OSError, ValueError):
        pids = set()
        for sub in folder.iterdir() if folder.is_dir() else []:
            head = sub.name.split("_", 1)[0]
            if head.isdigit():
                pids.add(int(head))
        return sorted(pids)


def sweep_orphaned_spills(root: Path | None = None) -> int:
    """Intention: spill folders whose processes are all gone are taken away. atexit runs only on a clean exit, so a
    killed, crashed or restarted process left its whole folder behind for ever (48 GB by 2026-12-10). A folder with
    no owner known is left alone. Returns the bytes given back."""
    root = Path(root or tempfile.gettempdir())
    freed = 0
    for folder in root.glob(PREFIX + "*"):
        if not folder.is_dir() or folder == _FOLDER["path"]:
            continue
        owners = _owners(folder)
        if not owners or any(_alive(pid) for pid in owners):
            continue
        size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            freed += size
    return freed


def spill_folder() -> Path:
    """Intention: this process's own folder for what it spills, on the machine's own disk; made once and taken
    away when the process ends. Folders left by processes that ended without cleaning up are swept first."""
    if _FOLDER["path"] is None:
        try:
            sweep_orphaned_spills()
        except Exception:   # fault: ok sweeping old folders is a courtesy; this process's own folder is still made
            pass
        _FOLDER["path"] = Path(tempfile.mkdtemp(prefix=PREFIX))
        (_FOLDER["path"] / OWNER).write_text(str(os.getpid()))
        atexit.register(shutil.rmtree, _FOLDER["path"], True)
    return _FOLDER["path"]


def disk_has_room(needed: int, folder: Path | None = None) -> bool:
    """Intention: would writing `needed` bytes still leave the reserve free on the spill disk."""
    try:
        free = shutil.disk_usage(folder or tempfile.gettempdir()).free
    except OSError:   # fault: ok the room cannot be read: the spill goes ahead as it did before the reserve (BUILD_LOG 2872)
        return True
    return free - int(needed) >= DISK_RESERVE_BYTES


class SpilledTables(MutableMapping):
    """Intention: named tensors, in memory or spilled to files; touching any of them brings them all back."""

    _made = [0]

    def __init__(self, tables: dict | None = None) -> None:
        """Intention: the tables as given, in memory."""
        self._tables = dict(tables or {})
        self._where = None
        self._touched = True
        self.busy = threading.RLock()

    def _back(self) -> None:
        """Intention: read back what was spilled, exactly, and take the files away."""
        if self._where is None:
            return
        with self.busy:
            if self._where is None:
                return
            folder, said = self._where
            for name, (dtype, shape, device) in said.items():
                values = np.fromfile(folder / f"{name}.bin", dtype=np.dtype(dtype)).reshape(shape)
                self._tables[name] = torch.from_numpy(values).to(device)
            shutil.rmtree(folder, ignore_errors=True)
            self._where = None

    def __getitem__(self, name):
        """Intention: one table by name, brought back first if spilled."""
        self._touched = True
        self._back()
        return self._tables[name]

    def __setitem__(self, name, value) -> None:
        """Intention: put a table by name, the others brought back first if spilled."""
        self._touched = True
        self._back()
        self._tables[name] = value

    def __delitem__(self, name) -> None:
        """Intention: take a table away by name, the others brought back first if spilled."""
        self._touched = True
        self._back()
        del self._tables[name]

    def __iter__(self):
        """Intention: the names of the tables, brought back first if spilled."""
        self._touched = True
        self._back()
        return iter(list(self._tables))

    def __len__(self) -> int:
        """Intention: how many tables, without bringing them back."""
        return len(self._where[1]) if self._where is not None else len(self._tables)

    def sizes(self) -> list:
        """Intention (BUILD_LOG 2883; Codex 873): each table's name, shape, type, bytes and whether it is in memory now,
        read without bringing spilled tables back and without marking them touched - a measuring line must not change
        what it measures."""
        if self._where is not None:
            return [{"name": name, "shape": list(shape), "dtype": dtype, "in_memory": False,
                     "bytes": int(np.dtype(dtype).itemsize * int(np.prod(shape or [0])))}
                    for name, (dtype, shape, _device) in self._where[1].items()]
        return [{"name": name, "shape": list(t.shape), "dtype": str(t.dtype), "in_memory": True,
                 "bytes": int(t.element_size() * t.nelement())}
                for name, t in self._tables.items() if torch.is_tensor(t)]

    def bytes_idle(self) -> int:
        """Intention: the bytes in memory that nobody touched since this was last asked - what may be let go now.
        Asking marks them untouched, so a table in use (touched again by the next ask) is never let go."""
        if self._where is not None:
            return 0
        idle = not self._touched
        self._touched = False
        return sum(t.element_size() * t.nelement() for t in self._tables.values() if torch.is_tensor(t)) if idle else 0

    def spill(self) -> int:
        """Intention: every table written to a file of its own numbers and dropped from memory; the bytes let go.
        Nothing is spilled while a change is being made (`busy`)."""
        with self.busy:
            if self._where is not None or not self._tables:
                return 0
            needed = sum(t.element_size() * t.nelement() for t in self._tables.values() if torch.is_tensor(t))
            if not disk_has_room(needed):
                return 0   # safeguard: the disk is kept from filling; the tables stay in memory
            SpilledTables._made[0] += 1
            folder = spill_folder() / f"{os.getpid()}_{SpilledTables._made[0]}"
            folder.mkdir(parents=True, exist_ok=True)
            said, freed = {}, 0
            for name, table in self._tables.items():
                values = table.detach().cpu().numpy()
                values.tofile(folder / f"{name}.bin")
                said[name] = (str(values.dtype), list(values.shape), str(table.device))
                freed += values.nbytes
            write_kept(folder / "tables.json", said)   # whole or not at all: a reader never meets a torn note
            self._where = (folder, said)
            self._tables = {}
            return freed

    def _file(self, name: str, mode: str):
        """Intention: a spilled table's numbers, opened where they lie on disk (nothing read into memory yet)."""
        folder, said = self._where
        dtype, shape, _device = said[name]
        return np.memmap(folder / f"{name}.bin", dtype=np.dtype(dtype), mode=mode, shape=tuple(shape))

    def block(self, name: str, at: torch.Tensor) -> torch.Tensor:
        """The rows and columns `at` of a square table - and only those.

        Intention (BUILD_LOG 2880): READ IN PLACE WHILE SPILLED. Touching a spilled table read every table of the set
        back into memory (hundreds of MB each at 7,000 concepts) to use a few of its numbers, and the next let-go wrote
        them out again: measured 2026-12-11, a lesson turn's one look sat 13 of 34 sampled times in the relations'
        sums, and a turn took 15-25 minutes for one clip. While spilled, the few numbers are read from the file itself.
        """
        with self.busy:
            if self._where is None:
                self._touched = True
                table = self._tables[name]
                return table.index_select(0, at.to(table.device)).index_select(1, at.to(table.device))
            _folder, said = self._where
            idx = at.detach().cpu().numpy()
            values = np.array(self._file(name, "r")[np.ix_(idx, idx)])
            return torch.from_numpy(values).to(said[name][2])

    def add_at(self, name: str, flat: torch.Tensor, amounts: torch.Tensor) -> None:
        """Intention (BUILD_LOG 2880): amounts added at places of a table's flat numbers - in memory as before, or,
        while spilled, into the file itself (only those places are read and written); exactly the same sums."""
        with self.busy:
            if self._where is None:
                self._touched = True
                table = self._tables[name]
                table.view(-1).index_add_(0, flat.to(table.device), amounts.to(table.device, table.dtype))
                return
            mm = self._file(name, "r+")
            flat_mm = mm.reshape(-1)
            np.add.at(flat_mm, flat.detach().cpu().numpy(), amounts.detach().cpu().numpy().astype(flat_mm.dtype))
            mm.flush()
            del mm

    def grow(self, by: int) -> None:
        """Every square table made `by` rows and columns wider, the new places nought.

        Intention (BUILD_LOG 2913): GROWN WHERE THEY LIE. A new name widened the tables by asking for each of them,
        and asking for one brought every spilled table back into memory first: measured 2026-12-13, one dehydrated
        lesson with one new concept cost 2,593,988,608 bytes (four tables of ~12,700 names squared), took 325 s,
        and the step's child died at 148 MB of room (exit 3221225477, inside this widening). While spilled, each
        table is now widened file to file, a slice of rows at a time, so the memory it takes is one slice, not the
        tables. In memory it is widened as before. With no disk room for one table more, it is brought back and
        widened in memory, as before (the disk safeguard is kept).
        """
        by = int(by)
        if by <= 0:
            return
        with self.busy:
            if self._where is not None and not self._grow_in_files(by):
                self._back()
            if self._where is None:
                self._touched = True
                for name, table in list(self._tables.items()):
                    self._tables[name] = torch.nn.functional.pad(table, (0, by, 0, by))

    def _grow_in_files(self, by: int) -> bool:
        """Intention: each spilled table copied, a slice of rows at a time, into a wider file of its own that takes
        its place; the note of shapes written again whole. False, with nothing changed, when the disk has no room."""
        folder, said = self._where
        widest = max((int(np.dtype(d).itemsize) * (int(s[0]) + by) * (int(s[1]) + by) for d, s, _ in said.values()),
                     default=0)
        if not disk_has_room(widest, folder):
            return False
        for name, (dtype, shape, device) in list(said.items()):
            rows, cols = int(shape[0]), int(shape[1])
            kind = np.dtype(dtype)
            wider = folder / f"{name}.bin.wider"
            out = np.memmap(wider, dtype=kind, mode="w+", shape=(rows + by, cols + by))
            if rows and cols:
                old = np.memmap(folder / f"{name}.bin", dtype=kind, mode="r", shape=(rows, cols))
                step = max(1, SLICE_BYTES // max(1, cols * kind.itemsize))
                for at in range(0, rows, step):
                    end = min(rows, at + step)
                    out[at:end, :cols] = old[at:end]
                del old
            out.flush()
            del out
            os.replace(wider, folder / f"{name}.bin")
            said[name] = (dtype, [rows + by, cols + by], device)
        write_kept(folder / "tables.json", said)
        return True

    def spilled(self) -> bool:
        """Intention: are the tables out of memory now."""
        return self._where is not None

    def __del__(self) -> None:
        """Intention: tables let go of while spilled take their files with them (they were left on disk before)."""
        where = getattr(self, "_where", None)
        if where is not None:
            shutil.rmtree(where[0], ignore_errors=True)
