# WARP3/warp2/number_mine/biggest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/biggest.py
#  Used by   : warp2/number_mine/run.py; tests.
#  Uses      : stdlib math, os.
#  Description:
#    THE BLOWOUT POINT. A run is carried on until reading its full block gives as many digits as
#    the biggest file in the warp has. This finds that file and says its size in digits.
#  User intention (Andrew, 2026-11-17 10:51 and 17:35):
#    "start with one digit and go until reading the full block is the size of the biggest file in
#    the warp." (10:51) and, on a run stopped at 18 digits: "you made it stop when it was still
#    small" (17:35).
# ============================================================================
"""The biggest file in the warp, and its size counted in digits: how far every run is carried."""
from __future__ import annotations

import math
import os


def digits_of(size_bytes: int) -> int:
    """Intention: a file of this many bytes, written as one number, has this many digits."""
    return int(size_bytes * 8 * math.log10(2)) + 1


def biggest_file(root) -> tuple:
    """Intention: (bytes, path) of the biggest file under the warp."""
    best = (0, "")
    for folder, names, files in os.walk(root):
        names[:] = [n for n in names if n not in (".git", "__pycache__")]
        for name in files:
            try:
                size = os.path.getsize(os.path.join(folder, name))
            except OSError:
                continue
            if size > best[0]:
                best = (size, os.path.join(folder, name))
    return best
