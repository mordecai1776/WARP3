# WARP3/projects/behemoth_eye/eye/own_temporary.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/own_temporary.py
#  Used by   : eye/warp_eye.py (_atomic), eye/save_pace.py (ChangedFiles._write_once);
#              eye/tests/test_two_saves_never_share_a_temporary_file.py.
#  Uses      : os, threading; pathlib.
#  Description:
#    The temporary name a file is written under before it is moved into
#    place, one of its own for each process and thread, so two saves of the
#    same file at once can never write into the same temporary file.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    Seen 2026-11-14 09:38 UTC (BUILD_LOG 1638): hierarchy.json was left with
#    one stray "}" after two saves wrote the shared "hierarchy.json.tmp" at
#    the same time, and train_pairs failed reading it.
# ============================================================================
"""One temporary file per writer, never shared."""
from __future__ import annotations

import os
import threading
from pathlib import Path


def own_temporary(path, ending: str = ".tmp") -> Path:
    """Intention: the temporary name beside `path` that only this process and thread write.

    It still ends in `ending` (".tmp", or ".pieces" for a file made as it goes), so anything that knows a
    temporary file by its ending still knows it.
    """
    path = Path(path)
    return path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}{ending}")
