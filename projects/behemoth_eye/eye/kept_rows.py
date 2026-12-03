# WARP3/projects/behemoth_eye/eye/kept_rows.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/kept_rows.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all saves,
#              WarpEye.pending restores, EyePart.learn checks the width),
#              eye/tests/test_kept_rows_are_saved_and_reused.py.
#  Uses      : torch; eye/warp_eye.py (free_memory - the machine's free bytes).
#  Description:
#    The rows each kept example reads as, saved compact (half precision, on
#    the CPU) beside pending.pt in pending_rows.pt, so a restart reuses them
#    instead of reading the whole kept set again. On 2026-11-07 that re-read
#    took a train_pairs turn 3 h 24 min (12,236 s, 2.9x usual) after a
#    restart. Each part's saved rows are stamped with the reading they were
#    made under: the part's concept names. A part whose names changed gets
#    none back (its rows are read again, as before); EyePart.learn also reads
#    again any row whose width is not the width the Eye reads at now. An
#    example with no saved rows is read again as before. pending.pt itself is
#    unchanged, so taking this out loses nothing.
#    2026-11-08: a save carries over the rows already on disk for examples
#    this process holds none for (a picture child never reads the kept set),
#    so such a save no longer writes an empty rows file over the runner's.
#    2026-11-20: a row with a number too big for half precision (over 65,504)
#    is saved at full precision, not turned into infinity; a saved row that
#    is not all finite numbers (written so before this fix) is not given
#    back or carried over, so it is read again. Measured that day: the game
#    pair's held-back rows had +inf at place 455 on every "right" row, from
#    such a half copy, so its check sat at 50% (always one answer) since
#    2026-11-14.
#  User intention (Andrew): "Even if it failed it learned" (keep everything,
#    muse-503); compact suffices (muse-510). Decided by protocol under his
#    2026-10-24 ruling (Claude handoff 2026-11-07 21:55, BUILD_LOG entry for
#    this build).
# ============================================================================
from __future__ import annotations

import torch

FILE = "pending_rows.pt"
# Intention: bytes per number in the compact copy (half precision), read from torch, not set.
HALF_BYTES = torch.empty(0, dtype=torch.float16).element_size()


class KeptRows:
    """Intention: pack a kept set's rows to save, and put saved rows back on the examples they belong to."""

    def __init__(self, key, room=None) -> None:
        """Intention: `key(array, modality, label)` names an example (WarpEye._example_key); `room()` the free bytes.

        Andrew (2026-11-06): "never a hard cap anywhere" - no number limits the save; only the machine's free memory,
        measured at the save, does: the compact copies are made while they fit in it, newest first.
        """
        if room is None:
            # Intention: the same measure the kept set itself is fitted by (WarpEye._fit_in_memory).
            from .warp_eye import free_memory as room
        self.key, self.room = key, room

    def pack(self, pending: dict, classes: dict, before: dict | None = None) -> dict:
        """Intention: {part: {"stamp": its concept names, "rows": [(key, half rows)]}}, newest first, while they fit.

        `before` is the rows file as it is on disk now (2026-11-08). An example this process holds no rows for keeps
        the rows saved for it before, when its part's stamp still matches, so a process that never read the kept set
        (a picture child) does not write an empty file over the rows the runner saved ("keep everything").
        """
        out, used = {}, 0
        room = int(self.room() or 0)
        for part, items in pending.items():
            saved = []
            earlier = self._earlier(before, part, classes)
            for item in reversed(items):
                rows = item[4] if len(item) > 4 else None
                name = None
                if not isinstance(rows, torch.Tensor):
                    name = self.key(item[0], item[1], item[2]) if earlier else None
                    rows = earlier.get(name) if name is not None else None
                    if not isinstance(rows, torch.Tensor):
                        continue
                compact = compact_copy(rows)
                if compact is None:
                    continue
                size = compact.numel() * compact.element_size()
                if room > 0 and used + size > room:
                    continue
                name = name if name is not None else self.key(item[0], item[1], item[2])
                if name is None:
                    continue
                saved.append((name, compact))
                used += size
            if saved:
                out[str(part)] = {"stamp": list(classes.get(part, [])), "rows": saved}
        return out

    @staticmethod
    def _earlier(before: dict | None, part, classes: dict) -> dict:
        """Intention: the rows saved before for this part, by example key, only when its stamp is the part's names now."""
        held = (before or {}).get(str(part))
        if not held or list(held.get("stamp", [])) != list(classes.get(part, [])):
            return {}
        return dict(held.get("rows", []))

    def restore(self, pending: dict, stored: dict, classes: dict) -> int:
        """Intention: each example with no rows gets its saved rows back when its part's stamp matches; how many did."""
        back = 0
        for part, held in (stored or {}).items():
            items = pending.get(part)
            if not items or list(held.get("stamp", [])) != list(classes.get(part, [])):
                continue
            rows = dict(held.get("rows", []))
            for at, item in enumerate(items):
                if item[4] is not None:
                    continue
                found = rows.get(self.key(item[0], item[1], item[2]))
                # Intention (2026-11-20): a saved row that is not all finite numbers is not given back; it is read again.
                if isinstance(found, torch.Tensor) and bool(torch.isfinite(found).all()):
                    items[at] = item[:4] + (found.to(torch.float32),)
                    back += 1
        return back


def compact_copy(rows: torch.Tensor) -> torch.Tensor | None:
    """The rows as they are saved: half precision on the CPU when every number fits in it, else full precision; None
    when the rows themselves are not all finite numbers (nothing worth saving - they are read again).

    Intention (2026-11-20; "keep everything", compact suffices): half precision holds numbers up to 65,504 only; a
    bigger one became infinity in the copy, and the restored row taught and checked the pair with it. A row that does
    not fit is kept whole instead (rare, so the saving stays compact).
    """
    rows = rows.detach().to("cpu", torch.float32)
    if not bool(torch.isfinite(rows).all()):
        return None
    half = rows.to(torch.float16)
    return half if bool(torch.isfinite(half).all()) else rows


def needs_reading(rows, width: int) -> bool:
    """Intention: a kept example's rows must be read again when there are none or their width is not today's."""
    return rows is None or int(rows.size(-1)) != int(width)
