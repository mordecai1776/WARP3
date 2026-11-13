# WARP2/projects/behemoth_eye/eye/held_small/door.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/door.py
#  Used by   : eye/keeping.py (every place a pair file is written, and the
#              place one is read back; the Eye's own file), eye/warp_eye.py
#              (the Eye's other torch files), eye/held_small/whole.py,
#              eye/held_small/tests/.
#  Uses      : eye/held_small/book.py (TensorBook), pair_form.py (PairForm);
#              (stdlib) struct, os, logging, pathlib.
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
from pathlib import Path

from .book import TensorBook
from .pair_form import PairForm

SMALL = "pairs_small"
PAIRS_FOLDER = "pairs"   # the folder the Eye keeps its pair files in, beside its own files (eye/keeping.py PAIRS)
STAMP = struct.Struct("<QQ")
SAID = logging.getLogger(__name__)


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
            self.read_file += 1
            return None
        self.read_small += 1
        return saved

    def close(self) -> None:
        """Intention: the book let go."""
        if self.form is not None:
            self.form.book.close()
            self.form = None


DOORS: dict = {}


def door_of(pairs) -> PairDoor:
    """Intention: one door for each pairs folder in this process."""
    key = str(Path(pairs))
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
