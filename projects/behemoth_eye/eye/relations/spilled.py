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
#    written out half changed.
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


def spill_folder() -> Path:
    """Intention: this process's own folder for what it spills, on the machine's own disk; made once and taken
    away when the process ends."""
    if _FOLDER["path"] is None:
        _FOLDER["path"] = Path(tempfile.mkdtemp(prefix="warp_spilled_"))
        atexit.register(shutil.rmtree, _FOLDER["path"], True)
    return _FOLDER["path"]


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
        self._touched = True
        self._back()
        return self._tables[name]

    def __setitem__(self, name, value) -> None:
        self._touched = True
        self._back()
        self._tables[name] = value

    def __delitem__(self, name) -> None:
        self._touched = True
        self._back()
        del self._tables[name]

    def __iter__(self):
        self._touched = True
        self._back()
        return iter(list(self._tables))

    def __len__(self) -> int:
        return len(self._where[1]) if self._where is not None else len(self._tables)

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

    def spilled(self) -> bool:
        """Intention: are the tables out of memory now."""
        return self._where is not None
