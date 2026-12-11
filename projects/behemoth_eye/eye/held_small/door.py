# WARP3/projects/behemoth_eye/eye/held_small/door.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/door.py
#  Used by   : eye/keeping.py (every place a pair file is written, and the
#              place one is read back; the Eye's own file), eye/warp_eye.py
#              (the Eye's other torch files), eye/held_small/whole.py,
#              eye/held_small/tests/.
#  Uses      : eye/held_small/book.py (TensorBook), pair_form.py (PairForm),
#              readback.py (keep_only's read-back proof, same.py's exact check,
#              and its one-line receipt, BUILD_LOG 2172), eye/own_temporary.py;
#              torch (only when a small form does not read back the same);
#              (stdlib) struct, os, time, logging, pathlib.
#  Description:
#    THE DOOR BETWEEN THE EYE'S PAIR FILES AND THE TENSOR BOOK. When a pair
#    file has been written, the same pair is kept small beside it
#    (<eye folder>/pairs_small/<same name>.tags), stamped with the pair
#    file's size and time. When a pair is read back, the small form is used
#    only if its stamp is the pair file's size and time now - so a pair file
#    written by anything that did not come through here is read from the
#    file, never from an older small form. The pair file stays the saved
#    copy: anything that goes wrong here is said in the log and the Eye
#    carries on from the file, exactly as before.
#    BUILD_LOG 1568: a small form that is replaced lets go of its tensors
#    (the book reuses their places), and a pair read from the book is used
#    only if its file was not written again while it was read.
#    BUILD_LOG 2396: a file kept ONLY small (no file to fall back on) waits out
#    another process's lock on the book before its read is given up.
#    BUILD_LOG 2871: it waits the same way on a page another process is still
#    writing (a short read) and on memory short for the moment.
#    BUILD_LOG 2739: keep_only's read-back compares one tensor at a time
#    (PairForm.back_checked), not a whole second copy of the pair.
#  User intention (Andrew, 2026-11-11 16:53): "yes and get something in for
#    when the other part is done"; 18:40: "the important thing is that ours
#    are faster than normal files"; 20:24, on the Eye loading from the book
#    with the pair files kept as the fallback: "lets go with you
#    recommendation". BUILD_LOG 1547.
# ============================================================================
"""A pair kept small beside its file when written, and read from the small form while that still matches the file."""
from __future__ import annotations

import logging
import os
import struct
import time
from pathlib import Path

from .book import TensorBook
from .pair_form import PairForm
from .readback import ReadBack

SMALL = "pairs_small"
PAIRS_FOLDER = "pairs"   # the folder the Eye keeps its pair files in, beside its own files (eye/keeping.py PAIRS)
STAMP = struct.Struct("<QQ")
SAID = logging.getLogger(__name__)
# Intention (BUILD_LOG 2396): how long a read of a file kept only small waits out another process's lock on the book,
# and how often it tries again. The longest hold measured in writer.log.jsonl was 263 s (2026-11-29).
ONLY_SMALL_LOCK_WAIT = 900.0
ONLY_SMALL_LOCK_PAUSE = 5.0


def passing(err) -> bool:
    """Intention (BUILD_LOG 2871): whether a failed read of the small form can come right by waiting - the book locked
    by another process (BUILD_LOG 2396), a page another process is still writing ("holds N of the M bytes": on
    2026-12-11 learn_sounds 02:41Z and learn_the_dehydrated_form 02:20Z broke "No such file eye.pt" this way while a
    picture child was writing the book), or memory short for the moment. Any other failure is not waited on."""
    if isinstance(err, MemoryError):
        return True
    text = str(err).lower()
    return "locked" in text or (isinstance(err, OSError) and " holds " in text and " bytes kept at " in text)


def stamp_of(target: Path) -> bytes:
    """Intention: what a pair file is now - its size and the time it was written."""
    now = os.stat(target)
    return STAMP.pack(now.st_size, now.st_mtime_ns)


class PairDoor:
    """Intention: one pairs folder's small form - its book opened the first time it is needed, then kept."""

    def __init__(self, pairs) -> None:
        """Intention: the Eye's pairs folder; the small form lives beside it."""
        self.small = Path(pairs).parent / SMALL
        self.form = None
        self.kept = 0
        self.read_small = 0
        self.read_file = 0
        self.locked_last = False

    def _form(self) -> PairForm:
        """Intention: the book, opened once."""
        if self.form is None:
            self.small.mkdir(parents=True, exist_ok=True)
            self.form = PairForm(TensorBook(self.small / "book"))
        return self.form

    def _beside(self, target: Path) -> Path:
        """Intention: where a pair file's small form is kept."""
        return self.small / (Path(target).stem + ".tags")

    def has(self, target) -> bool:
        """Intention: whether a small form is kept for `target`."""
        return self._beside(Path(target)).is_file()

    def keep(self, target, saved, named=None) -> bool:
        """Intention: the pair just written to `target`, kept small beside it and stamped; whether it was. `named`
        (BUILD_LOG 1570) is the name the file will have once it is moved into place, when it was written under a
        temporary one - the move keeps its size and time, so the stamp still matches afterwards."""
        target = Path(target)
        try:
            beside = self._beside(Path(named) if named is not None else target)
            form = self._form()
            old_tags = []
            if beside.is_file():
                with beside.open("rb") as handle:
                    handle.seek(STAMP.size)
                    old_tags = form.tags_from(handle)
            temporary = beside.with_name(beside.name + ".tmp")
            with temporary.open("wb") as handle:
                handle.write(stamp_of(target))
                form.small_into(saved, handle)
            os.replace(temporary, beside)
            if old_tags:
                # Intention (BUILD_LOG 1568): only once the new small form is on disk does the one it replaced stop
                # pointing at its tensors - so the book gives their places to the next of their size and does not
                # grow with every save. Stopped between the two, the book only keeps a little more than it needs.
                form.book.let_go(old_tags)
        except Exception as err:  # fault: ok - the pair file is the saved copy; the small form is only missed, and said
            SAID.warning("%s not kept small (%s: %s); it will be read from its file", target.name, type(err).__name__, err)
            return False
        self.kept += 1
        return True

    def read(self, target):
        """Intention: the pair's saved content from its small form, or None when the file must be read - no small
        form, one stamped for an older writing of the file, or one that cannot be read whole. When the original file
        is no longer on disk, the small form is the copy."""
        # Intention (BUILD_LOG 2396): a file kept ONLY small has no file to fall back on. When its book is locked by
        # another process's write (learn_true_image held it 263 s on 2026-11-29 00:53Z, past the book's 60 s wait, and
        # feed_concept_datasets then failed reading eye.pt "No such file"), the read waits the lock out instead.
        began = time.monotonic()
        while True:
            saved = self._read_once(target)
            if saved is not None or not self.locked_last or Path(target).is_file():
                return saved
            if time.monotonic() - began >= ONLY_SMALL_LOCK_WAIT:
                return saved
            SAID.warning("%s is kept only small and its book is locked; waiting to read it again", Path(target).name)
            time.sleep(ONLY_SMALL_LOCK_PAUSE)

    def _read_once(self, target):
        """Intention: one try at reading the small form (the body of read); `locked_last` says whether it failed
        because another process held the book's lock."""
        self.locked_last = False
        target = Path(target)
        beside = self._beside(target)
        try:
            if not beside.is_file():
                self.read_file += 1
                return None
            on_disk = target.is_file()
            with beside.open("rb") as handle:
                stamp = handle.read(STAMP.size)
                if len(stamp) != STAMP.size:
                    self.read_file += 1
                    return None
                if on_disk and stamp != stamp_of(target):
                    self.read_file += 1
                    return None
                saved = self._form().back(handle)
            if on_disk and stamp_of(target) != stamp:
                # Intention (BUILD_LOG 1568): the pair was written again while it was being read - a place read from
                # may have been given to another tensor meanwhile - so what was read is not used; the file is read.
                self.read_file += 1
                return None
        except Exception as err:  # fault: ok - the pair file is read instead, and it is said
            SAID.warning("%s not read from its small form (%s: %s); its file is read", target.name, type(err).__name__, err)
            self.locked_last = passing(err)
            self.read_file += 1
            return None
        self.read_small += 1
        return saved

    def keep_only(self, target, saved, named=None) -> dict:
        """Intention (Andrew 2026-11-21 19:10, "then do so" - the Eye run from its book alone; 2026-11-12: "The small
        form ... should be the only thing there"): the pair kept ONLY in its small form, stamped with the time it was
        kept - no file is written. Anything that goes wrong is raised: there is no file to fall back on. A plain file
        left at that name is taken away once the small form is on disk and read back the same, so an older file can
        never be read in its place; one that does not read back the same is kept as a whole file instead. `named` is the name it is kept under when `target` is a temporary one.
        BUILD_LOG 2536 (Codex 742 via Muse 2944: home dominates the Eye save): gives the seconds of its own stages -
        write (the small form into the book and its file), read_back (read again and checked), let_go (the old
        tags freed, the old file taken away) - and the small form's bytes, so the next save change aims at the
        stage that costs. Measuring only: nothing it does changed."""
        clock = time.monotonic
        began = clock()
        final = Path(named) if named is not None else Path(target)
        beside = self._beside(final)
        form = self._form()
        old_tags = []
        if beside.is_file():
            with beside.open("rb") as handle:
                handle.seek(STAMP.size)
                old_tags = form.tags_from(handle)
        # Intention (2026-11-22): a temporary name of this process's own (eye/own_temporary.py, BUILD_LOG 1638) - the
        # running warp and a one-off tool may keep the same pair at once.
        from ..own_temporary import own_temporary
        temporary = own_temporary(beside)
        placed: list = []   # BUILD_LOG 2739: the things put in the book, in order, for the one-at-a-time read-back
        with temporary.open("wb") as handle:
            handle.write(STAMP.pack(0, time.time_ns()))
            form.small_into(saved, handle, placed)
        wrote = clock()
        parts = {"write": round(wrote - began, 3), "bytes": temporary.stat().st_size}
        with temporary.open("rb") as handle:
            handle.seek(STAMP.size)
            # Intention (BUILD_LOG 2739): read back one tensor at a time against the saved one - the 14:59Z
            # learn_sounds child died of memory loading a whole second copy here.
            check = ReadBack(saved, form.back_checked(handle, placed))
        placed.clear()
        # Intention (Muse-2152, BUILD_LOG 2172): every save says the result of its read-back check in one line.
        check.keep(self.small, final.name)
        said = check.first
        checked = clock()
        parts["read_back"] = round(checked - wrote, 3)
        if said:
            # Intention (2026-11-22: nothing is thrown away): the small form did not read back the same, so it is not
            # used - the pair is written as a whole file the old way, and it is said. Nothing is lost.
            import torch
            temporary.unlink()
            SAID.warning("%s did not read back the same from its small form (%s); kept as a file", final.name, said)
            torch.save(saved, Path(target))
            self.read_file += 1
            parts["kept_as_file"] = round(clock() - checked, 3)
            return parts
        os.replace(temporary, beside)
        if old_tags:
            form.book.let_go(old_tags)
        if final.is_file():
            final.unlink()
        self.kept += 1
        parts["let_go"] = round(clock() - checked, 3)
        return parts

    def stamp(self, target):
        """Intention: what a kept thing is now - its file's size and time while it has a file, else its small form's
        own stamp (the time it was kept); None when neither is kept."""
        target = Path(target)
        if target.is_file():
            return stamp_of(target)
        beside = self._beside(target)
        if not beside.is_file():
            return None
        with beside.open("rb") as handle:
            return handle.read(STAMP.size)

    def holds(self, target) -> bool:
        """Intention: whether a pair is kept at all - as a file or as a small form."""
        return Path(target).is_file() or self.has(target)

    def close(self) -> None:
        """Intention: the book let go."""
        if self.form is not None:
            self.form.book.close()
            self.form = None


DOORS: dict = {}


IN_USE: list = [None]   # the folder whose book was used last


def let_go_others(key) -> None:
    """Intention (Clean, 2026-11-22: a test run opening many Eyes ran out of open files): only the book in use holds
    its page files open. When another folder's book is wanted, every other book lets its files go - a door opens
    its book again by itself the next time it is used (PairDoor._form) - and a door whose folder is gone is
    dropped. The Eye's pairs and its own files share one folder, so the running warp never switches."""
    for other in list(DOORS):
        if other == key:
            continue
        DOORS[other].close()
        if not os.path.isdir(os.path.dirname(other) or other):
            DOORS.pop(other)
    IN_USE[0] = key


def door_of(pairs) -> PairDoor:
    """Intention: one door for each pairs folder in this process."""
    # Intention (BUILD_LOG 1600c, the fault of 1599c looked for elsewhere): one door for one folder, however the
    # folder's path was spelled - a second spelling used to open a second door, with its own hold on the same book.
    key = os.path.abspath(str(pairs))
    if key != IN_USE[0]:
        let_go_others(key)
    if key not in DOORS:
        DOORS[key] = PairDoor(pairs)
    return DOORS[key]


def has_beside(target) -> bool:
    """Intention: whether a pair file has a small form beside it."""
    return door_of(Path(target).parent).has(target)


def keep_beside(target, saved) -> bool:
    """Intention: for the places a pair file is written - the same pair kept small beside it."""
    return door_of(Path(target).parent).keep(target, saved)


def read_beside(target):
    """Intention: for the place a pair file is read - its content from the small form, or None to read the file."""
    return door_of(Path(target).parent).read(target)


def has_home(target) -> bool:
    """Intention: whether one of the Eye's own files has a small form beside its pairs folder."""
    return door_of(Path(target).parent / PAIRS_FOLDER).has(target)


def keep_home(target, saved, named=None) -> bool:
    """Intention (BUILD_LOG 1570): for the Eye's own files beside its pairs folder (eye.pt, pending.pt, the heads and
    painters) - kept small in the same book as the pairs, so a tensor they share is kept once. `named` is the
    file's name once moved into place, when `target` is still its temporary one."""
    return door_of(Path(target).parent / PAIRS_FOLDER).keep(target, saved, named)


def read_home(target):
    """Intention (BUILD_LOG 1570): one of the Eye's own files from its small form, or None to read the file."""
    return door_of(Path(target).parent / PAIRS_FOLDER).read(target)


def keep_beside_only(target, saved) -> dict:
    """Intention (2026-11-21): a pair kept only small (no file); raised if it cannot be. BUILD_LOG 2743: gives
    keep_only's stage seconds and bytes, so a save can name the part that was slow."""
    return door_of(Path(target).parent).keep_only(target, saved)


def keep_home_only(target, saved, named=None) -> dict:
    """Intention (2026-11-21): one of the Eye's own files kept only small, in the same book as its pairs.
    BUILD_LOG 2536: gives keep_only's stage seconds and bytes, for the save line."""
    return door_of(Path(target).parent / PAIRS_FOLDER).keep_only(target, saved, named)


def kept_beside(target) -> bool:
    """Intention (2026-11-21): whether a pair is kept, as a file or small."""
    return door_of(Path(target).parent).holds(target)


def stamp_beside(target):
    """Intention (2026-11-21): a pair's stamp now - from its file, or from its small form."""
    return door_of(Path(target).parent).stamp(target)
