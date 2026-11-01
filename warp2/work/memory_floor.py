# WARP2/warp2/work/memory_floor.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/memory_floor.py
#  Used by   : projects/behemoth_eye/eye/painter.py (Painter.learn_many —
#              before each picture's lessons are built and before each
#              learning step); warp2/ask/until.py (catches LowMemory and ends
#              the part early, keeping where it got to).
#  Uses      : warp2/work/memory_gate.py (free_physical_bytes, free_commit_bytes,
#              MIN_FREE_MB —
#              the runner's own floor and its reading of free memory);
#              stdlib gc; torch when it is there.
#  Description:
#    The machine's free memory has a floor the picture work does not go
#    under. At each safe point the work checks; under the floor it first gives
#    back what it holds and does not need (Python's unused objects, the
#    graphics card's unused cache) and checks again; still under, it stops
#    with LowMemory — a clean stop the picture round turns into "more to do",
#    so the next turn picks up there. One floor for the whole warp: the same
#    setting the runner waits on between passes. Kept in warp2 so the picture
#    child (which imports the Eye as `behemoth_eye.eye`) and the round (which
#    imports it as `projects.behemoth_eye.eye`) share one LowMemory class.
#  User intention (Andrew, 2026-10-16: "yes" — give the picture maker a
#    memory limit). Measured that night: 22 native crashes (exit 0xC0000005),
#    in a different place each time; the last at 21:02 Chicago with about
#    1 GB free, the moment a second torch job started beside it.
# ============================================================================
from __future__ import annotations

import gc

from warp2.work import memory_gate


class LowMemory(Exception):
    """Free memory stayed under the floor after giving back what could be given back.

    Intention: a clean stop at a safe point, said in plain words — never a
    crash in the middle of native code. Its words never say "out of memory",
    so the card's own out-of-memory retry (painter.py) does not mistake it.
    """


def give_back() -> None:
    """Intention: what is held and not needed returned — unreachable Python objects, and the card's unused cache."""
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:  # Intention: giving back is a courtesy; failing at it must not stop the work.
        return


def _free_now() -> int | None:
    """The smaller of free RAM and free commit (None when neither can be read).

    Intention (2026-10-17, BUILD_LOG 302): either running out crashes the
    picture work in native code, so the floor is kept against whichever is
    shorter. Measured: three crashes in an hour with 3 GB of RAM free and
    commit nearly gone.
    """
    known = [one for one in (memory_gate.free_physical_bytes(), memory_gate.free_commit_bytes())
             if one is not None]
    return min(known) if known else None


def above_floor(where: str, free=None) -> int | None:
    """Free bytes now (None when the machine cannot say); raises LowMemory when they stay under the floor.

    Intention: `free` is how free memory is read (the runner's own reading
    when not given), so a test can say what the machine has. A machine that
    cannot report its memory is never stopped on a guess.
    """
    read = free if free is not None else _free_now
    floor = int(memory_gate.MIN_FREE_MB) * 2 ** 20
    have = read()
    if floor <= 0 or have is None or have >= floor:
        return have
    give_back()
    have = read()
    if have is not None and have < floor:
        raise LowMemory(f"{where}: {have / 2 ** 20:.0f} MB free, under the floor of {memory_gate.MIN_FREE_MB} MB")
    return have
