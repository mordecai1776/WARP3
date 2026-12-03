# WARP3/projects/behemoth_eye/eye/pair_sizes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/pair_sizes.py
#  Used by   : projects/behemoth_eye/eye/grown.py (Grown.nodes),
#              projects/behemoth_eye/eye/keeping.py (save, save_pairs, a pair put away - noted_when_kept),
#              projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_being_read_back.py,
#              projects/behemoth_eye/eye/tests/test_a_pair_is_sized_when_it_is_saved.py.
#  Uses      : projects/behemoth_eye/eye/held_small/door.py (SMALL, stamp_of), warp2/record/kept_file.py (read_kept,
#              write_kept - the note read and written whole), warp2/record/swallowed.py (noted); (stdlib) pathlib.
#  Description:
#    How many nodes a concept pair's two networks have, noted beside the pair, so the Eye can be sized
#    without reading every pair back. A note carries the stamp (size and time written) of what the pair
#    was read from - its file, or its small form when only that is kept - and is used only while that
#    stamp still matches; once the pair is written again the note is stale and the pair is read and
#    counted as before. Notes live in their own folder (pair_sizes/, beside pairs/ and pairs_small/),
#    never inside the tensor book. A note that cannot be written or read is only missed: the pair is
#    then read back, as before.
#  Why (2026-11-25, BUILD_LOG 2240): search_components_for_grown_concepts (child began 01:30 UTC) spent
#    20+ minutes in Grown.nodes reading back every one of the Eye's 4,469 pairs, twice (ComponentBook.saw
#    counted once in since() and once to note sizes), each read making room on the card and running the
#    collector first. The runner waits on that step.
#  Why (2026-11-30, BUILD_LOG 2452): a note was written only when a pair was read back to be sized, so every
#    save left the pair's note stale. Measured: 628 pairs were saved in one Eye save (16:56-16:59 UTC) and
#    all 628 notes went stale; the next survey (ComponentBook.saw in try_eye_on_tasks, "grown" 137-705 s a
#    turn) reads each of them back only to count it. Now whoever saves a pair notes its size at once.
#  User intention (Andrew, 2026-11-05 18:57): "where a concept pair has its positive or negative part
#    bigger than the average part, let's have it look for it then" - the sizes are the pairs' own; this
#    only remembers them while the pair is unchanged.
# ============================================================================
"""A concept pair's node counts, noted beside it while the pair is unchanged."""
from __future__ import annotations

from pathlib import Path

FOLDER = "pair_sizes"   # beside the Eye's pairs/ and pairs_small/ folders


class PairSizes:
    """Intention: the noted {normal, inverse} node counts of one pair file, kept only while the pair is unchanged."""

    def __init__(self, pair_path) -> None:
        """Intention: the pair's file (pairs/<name>.pt); its small form and its note are found from it."""
        from .held_small.door import SMALL
        self.pair_path = Path(pair_path)
        self.small_path = self.pair_path.parent.parent / SMALL / (self.pair_path.stem + ".tags")
        self.note_path = self.pair_path.parent.parent / FOLDER / (self.pair_path.stem + ".json")

    def stamp(self):
        """Intention: what the pair is now - the stamp of its file, or of its small form when only that is kept;
        None when neither is on disk (a pair never saved has no note to trust)."""
        from .held_small.door import stamp_of
        for path in (self.pair_path, self.small_path):
            if path.is_file():
                try:
                    return stamp_of(path).hex()
                except OSError:  # fault: ok - a file gone between the look and the stat has no stamp; it is read back
                    return None
        return None

    def read(self):
        """Intention: {"normal": n, "inverse": n} while the note's stamp matches the pair as it is now; else None."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        from warp2.record.swallowed import noted
        try:
            note = read_kept(self.note_path, None)
        except UnreadableKept as exc:
            noted("eye.pair_sizes.read", exc)   # an unreadable note is only missed; the pair is read back and counted
            return None
        if not isinstance(note, dict):
            return None
        now = self.stamp()
        if now is None or note.get("stamp") != now:
            return None
        sizes = note.get("sizes")
        if not isinstance(sizes, dict) or not sizes:
            return None
        if not all(side in ("normal", "inverse") and isinstance(n, int) for side, n in sizes.items()):
            return None
        return dict(sizes)

    def note(self, stamp, sizes: dict) -> bool:
        """Intention: the sizes counted from the pair read under `stamp` (taken BEFORE it was read), written whole;
        whether it was. No stamp, nothing noted."""
        if stamp is None or not sizes:
            return False
        from warp2.record.kept_file import write_kept
        from warp2.record.swallowed import noted
        try:
            write_kept(self.note_path, {"stamp": stamp, "sizes": {k: int(v) for k, v in sizes.items()}})
        except OSError as exc:
            noted("eye.pair_sizes.note", exc)   # an unwritten note is only missed; the pair is read back next time
            return False
        return True


def sizes_of(pair) -> dict:
    """Intention: {"normal": n, "inverse": n} of a pair in hand, counted the way Grown.nodes counts one; a side that
    cannot say its size is left out."""
    sizes = {}
    for side in ("normal", "inverse"):
        count = getattr(getattr(pair, side, None), "nodes", None)
        if callable(count):
            try:
                sizes[side] = int(count())
            except Exception:  # noqa: BLE001 — a network that cannot say its size is left out, as in Grown.nodes
                continue
    return sizes


def noted_when_kept(target, pair) -> bool:
    """Intention (BUILD_LOG 2452): right after `pair` was kept for `target` (its pairs/<name>.pt), its sizes are noted
    under the stamp the pair has on disk now, so the next sizing of the Eye need not read it back. Whether it was.
    A note that cannot be made is only missed: the pair is read back and counted then, as before."""
    sizes = sizes_of(pair)
    if not sizes:
        return False
    note = PairSizes(target)
    return note.note(note.stamp(), sizes)
