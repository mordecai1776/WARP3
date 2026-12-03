# WARP3/warp2/tags/media/pictures.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/pictures.py
#  Used by   : warp2/tags/media/originals.py (SentNames - what was sent from a
#              folder), warp2/ask/all_pictures.py (pictures_in, open_picture),
#              warp2/work/side/true_image_lessons.py and depth_lessons.py
#              (open_picture), warp2/work/side/picture_needs.py (file_of),
#              warp2/work/side/keep_kg_small.py (read_counts, write_counts),
#              warp2/ask/depth_frames.py and all_pictures.py (is_there),
#              warp2/work/side/depth_lessons.py (is_there, bytes_of),
#              warp2/ask/visual.py, picture_round.py, concept_worth.py,
#              subconcept_tries.py, eye_trainer.py, blender_held_apart.py,
#              blank.py, dedup.py, image_triage.py, warp2/train/weigher.py,
#              dataset_curator.py, warp2/work/side/asked.py and
#              projects/behemoth_eye/eye/picture_files.py (is_there,
#              bytes_of - BUILD_LOG 1596c), warp2/app/parts/thumbs.py,
#              warp2/app/pages/pictures.py, warp2/ask/window.py, image_asks.py,
#              media.py (BUILD_LOG 1597c),
#              projects/behemoth_eye/eye/heads/readers.py (read_small - the
#              Eye's picture head), warp2/tags/media/originals.py (read_small),
#              warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py.
#  Uses      : warp2/tags/media/door.py (read only when a file is not on the
#              disk, so a part that only opens files pays nothing for it),
#              warp2/tags/media/originals.py (bring_back, for file_of),
#              warp2/record/kept_file.py; PIL; (stdlib) hashlib, io, os,
#              pathlib.
#  Description:
#    THE ONE WAY TO LIST AND OPEN THE STATE'S PICTURES, WHETHER THE FILE IS IN
#    THE WARP OR ITS ORIGINAL WENT TO DEEP STORAGE.
#      open_picture(path)  - a PIL picture, from the small form first: what
#                            is trained on is what the tags hold. A NEW
#                            picture in a folder the warp keeps is KEPT SMALL
#                            AS IT IS FIRST OPENED (BUILD_LOG 1610c) by a part
#                            that already carries the Eye's reader; any other
#                            picture not kept small is opened from its file.
#                            Anything that is not a path (an open file, bytes
#                            in memory) is opened as before.
#      read_small(path)    - the picture and what was said beside it, from
#                            the small form, for the Eye's picture head.
#      read_counts(home)   - how many pictures were opened each way, so "is
#                            training reading the tags" is a number.
#      is_there(path)      - whether there is such a picture, file or small.
#                            A picture kept small whose file is gone is there
#                            only when its original was SENT to deep storage;
#                            one that was removed is not (BUILD_LOG 1610c).
#      moved(was, now)     - a picture's file was moved inside the warp: its
#                            small form goes with it (BUILD_LOG 1606c).
#      bytes_of(path)      - the file's own bytes, from the file or the book.
#      where_file_is(path) - where the file is now (the warp or deep
#                            storage), for a person's own viewer.
#      file_of(path)       - a real file for a part that must copy it: the
#                            file, or its original brought back.
#      pictures_in(folder) - the pictures of a folder by name: the files that
#                            are there, and the ones whose originals were sent.
#      SentNames           - the list, kept a folder at a time under
#                            <media_small>/sent/, of the names sent from it.
#    A part of the warp that uses these three sees the same pictures before
#    and after the originals leave.
#  User intention (Andrew, 2026-11-12 23:38): "We need to get all training
#    that we can get done through dehydrated tags."; 09:38: "The small form
#    ... should be the only thing there"; 2026-10-30: data kept as files
#    outside the KG is "where we start, not where we end". BUILD_LOG 1586.
# ============================================================================
"""Listing and opening the state's pictures the same way whether the file is there or only its small form is."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
SENT = "sent"
SMALL = ("store", "media_small")


def small_home_of(path) -> Path | None:
    """Intention: the media small-form folder of the state folder this path is under, or None when it is under none."""
    for above in Path(path).resolve().parents:
        home = above.joinpath(*SMALL)
        if home.is_dir():
            return home
    return None


class SentNames:
    """Intention: for one media small-form folder, the names sent to deep storage from each folder of pictures."""

    def __init__(self, home) -> None:
        """Intention: the media small-form folder."""
        self.dir = Path(home) / SENT

    def _file(self, folder) -> Path:
        """Intention: where one folder's list is kept - by the folder's place in its state folder, so the list is the
        same one wherever the warp's folder is (2026-11-23).

        Measured that night: the lists were named by the folder's whole path, so after the move to WARP3 not one
        of them was found - every picture gone to deep storage read as removed (59 of 60 confirmed references
        sampled), and the 32,893 references the picture steps learn from were all passed over. A list written
        before is found by the place its own "folder" names (`_written_before`); it is kept, never moved."""
        place = self._place(folder)
        if place is None:
            return self._whole_path_file(folder)
        named = self.dir / (hashlib.blake2b(("place:" + place).encode("utf-8"), digest_size=10).hexdigest() + ".json")
        if named.is_file():
            return named
        return self._written_before().get(place, named)

    def _whole_path_file(self, folder) -> Path:
        """Intention: the list named by the folder's whole path - for a folder outside the state folder, and the
        name every list had before 2026-11-23."""
        key = hashlib.blake2b(str(Path(folder).resolve()).lower().encode("utf-8"), digest_size=10).hexdigest()
        return self.dir / f"{key}.json"

    def _place(self, folder):
        """Intention: the folder's place inside the state folder this small-form folder belongs to (lower case,
        forward slashes), or None when it is not inside it."""
        state = self.dir.parent.parent.parent
        try:
            return Path(folder).resolve().relative_to(state.resolve()).as_posix().lower()
        except ValueError:  # fault: ok - outside the state folder is what None says; the whole path names its list
            return None

    def _written_before(self) -> dict:
        """Intention: {place: list file} for the lists named by a whole path - read once a process, by the "folder"
        each list says it holds, its place taken as the part after a "state" folder."""
        found = _BEFORE.get(str(self.dir))
        if found is None:
            from warp2.record.kept_file import read_kept
            found = {}
            for listed in (sorted(self.dir.glob("*.json")) if self.dir.is_dir() else []):
                kept = read_kept(listed, dict)
                place = _state_place(kept.get("folder", "")) if isinstance(kept, dict) else None  # fault: ok - no folder named, no place
                if place is not None:
                    found.setdefault(place, listed)
            _BEFORE[str(self.dir)] = found
        return found

    def of(self, folder) -> list:
        """Intention: the names sent from this folder, sorted."""
        from warp2.record.kept_file import read_kept
        kept = read_kept(self._file(folder), dict)
        return sorted(kept.get("names") or []) if isinstance(kept, dict) else []

    def add(self, picture) -> None:
        """Intention: this picture's name joins its folder's list."""
        self._write(Path(picture).parent, set(self.of(Path(picture).parent)) | {Path(picture).name})

    def take_out(self, picture) -> None:
        """Intention: this picture's name leaves its folder's list (its file is back)."""
        self._write(Path(picture).parent, set(self.of(Path(picture).parent)) - {Path(picture).name})

    def has(self, picture) -> bool:
        """Intention (BUILD_LOG 1610c): whether this picture is among the ones SENT from its folder - what tells a
        picture gone to deep storage from one that was removed. The folder's list is read again only when its file
        has changed."""
        listed = self._file(Path(picture).parent)
        if not listed.is_file():
            return False
        # Intention (BUILD_LOG 2224): the stamp is the time AND the size - on Windows a list written again within one
        # clock tick (about 15 ms) keeps its time, and the name just added was not seen (found by the tests run on
        # the PC; they passed on Linux).
        found = listed.stat()
        stamp = (found.st_mtime_ns, found.st_size)
        seen = _SENT_SEEN.get(str(listed))
        if seen is None or seen[0] != stamp:
            seen = _SENT_SEEN[str(listed)] = (stamp, frozenset(self.of(Path(picture).parent)))
        return Path(picture).name in seen[1]

    def _write(self, folder, names: set) -> None:
        """Intention: one folder's list written whole."""
        from warp2.record.kept_file import write_kept
        listed = self._file(folder)
        write_kept(listed, {"folder": str(Path(folder).resolve()), "names": sorted(names)}, indent=1)
        _SENT_SEEN.pop(str(listed), None)   # Intention (BUILD_LOG 2224): what this process wrote is read again, never stale


# Intention (BUILD_LOG 1610c): each folder's list of sent names as this process last read it, with its file's stamp.
_SENT_SEEN: dict = {}
# Intention (2026-11-23): for each sent-names folder, the lists written under a whole path, by the place they hold.
_BEFORE: dict = {}


def in_this_state(path, state) -> str:
    """Intention (2026-11-23): a path written under another warp's state folder (WARP2's, before the move), named
    under this state folder instead - the whole state folder moved, so the same place is the same thing. A path
    already under this state folder, or under no state folder, is given back as it was."""
    text = str(path)
    if not text:
        return text
    try:
        Path(text).resolve().relative_to(Path(state).resolve())
        return text
    except (ValueError, OSError):
        pass
    place = _state_place(text)
    if place is None:
        return text
    parts = [part for part in text.replace("\\", "/").split("/") if part]
    lowered = [part.lower() for part in parts]
    at = len(lowered) - 1 - lowered[::-1].index("state")
    return str(Path(state).joinpath(*parts[at + 1:]))


def _state_place(folder: str):
    """Intention (2026-11-23): the part of a written folder path after its last "state" folder (lower case, forward
    slashes) - the same place in any warp's state folder; None when it names no state folder."""
    parts = [part for part in str(folder).replace("\\", "/").split("/") if part]
    lowered = [part.lower() for part in parts]
    if "state" not in lowered:
        return None
    at = len(lowered) - 1 - lowered[::-1].index("state")
    return "/".join(lowered[at + 1:])


def _door(home):
    """Intention: the door this process already has for a small-form folder, however its path was spelled - one book,
    one door."""
    from warp2.tags.media.door import MEDIA_DOORS, media_door_of
    door = next((open_door for open_door in MEDIA_DOORS.values() if Path(open_door.home).resolve() == home), None)
    return door if door is not None else media_door_of(home)


def _small(path):
    """Intention: (the door, its manifest) for a picture that is kept small, or None."""
    home = small_home_of(path)
    if home is None:
        return None
    from warp2.record.kept_file import read_kept
    door = _door(home)
    if not door.has(path):
        return None
    # Intention (BUILD_LOG 1610c): A PICTURE THAT WAS REMOVED IS NOT THERE. A small form without its file is a
    # picture only when its original was SENT to deep storage (the list of sent names says so). Before this a
    # picture deleted after it was kept small went on being "there" for ever.
    if not Path(path).is_file() and not SentNames(home).has(path):
        return None
    kept = read_kept(door.item_file(path), dict)
    # Intention: a file changed since it was kept is not what the small form holds; the file is read, and the
    # next keeping turn takes it in again.
    from warp2.tags.media.door import _stamp_of
    if kept.get("stamp") and Path(path).is_file() and _stamp_of(Path(path)) != kept.get("stamp"):
        return None
    return door, kept


def is_there(path) -> bool:
    """Intention (BUILD_LOG 1594c): whether there is such a picture - its file in the warp, or its small form. A part
    that asked `is_file()` before fetching, drawing or listing a picture asks this, so a picture whose original went
    to deep storage is not fetched again and not passed over."""
    return Path(path).is_file() or _small(path) is not None


def moved(was, now) -> bool:
    """Intention (BUILD_LOG 1606c): a picture's file was moved inside the warp from `was` to `now`: its small form
    goes with it (warp2/tags/media/door.py `moved`), so the place it left no longer says a picture is there and the
    picture where it now lies is read small at once. Whether there was a small form to take along."""
    home = small_home_of(now)
    return home is not None and _door(home).moved(was, now)


def _collection_of(path, home):
    """Intention (BUILD_LOG 1610c): (dataset name, subject) of the collection this picture lies in, AS THE KEEPING WALK
    NAMES IT (warp2/tags/media/state_walk.py: a group's folder is a collection, each folder inside it one of its
    own), or None when it lies in no folder the walk keeps."""
    from warp2.tags.media.state_walk import ROOTS
    state, resolved = Path(home).resolve().parent.parent, Path(path).resolve()
    for group, parts in ROOTS:
        root = state.joinpath(*parts)
        if root in resolved.parents:
            inside = resolved.relative_to(root).parts
            return (f"{group}:{inside[0]}", inside[0]) if len(inside) > 1 else (group, group)
    return None


def _kept_as_opened(path):
    """A NEW PICTURE IS KEPT SMALL AS IT IS FIRST OPENED (BUILD_LOG 1610c); (the door, its record) or None.

    Intention: a picture not kept small yet used to be read from its file by every lesson until the keeping walk
    reached it - about twice a day - and what the steps open is mostly new pictures (measured live 2026-11-13: 76
    from files, 0 from the small form, since the start). Now a picture in a folder the walk keeps is kept the first
    time it is opened, so it is read from its file ONCE - to be kept - and from the small form after. Only by a
    part that already carries the Eye's reader (keeping reads the picture with it): a part that only shows pictures
    does not load the Eye for this, it opens the file as before and the walk keeps the picture at its turn. The
    same for a picture whose file was written again since it was kept. Trouble keeping it is noted, and the file
    is opened as before."""
    import sys
    home = small_home_of(path)
    if home is None or "projects.behemoth_eye.eye.heads.readers" not in sys.modules:
        return None
    if not str(path).lower().endswith(PICTURES) or not Path(path).is_file():
        return None
    where = _collection_of(path, home)
    if where is None or str(path) in _NOT_KEPT:
        return None
    try:
        _door(home).keep_as_opened(path, collection=where[0], subject=where[1])
    except Exception as trouble:  # fault: ok - a picture that cannot be kept is opened from its file as it always was
        from warp2.record.swallowed import noted
        noted("warp2/tags/media/pictures.py:_kept_as_opened", trouble)
        _NOT_KEPT.add(str(path))   # said once; this process does not try that picture again at every opening
        return None
    _KEPT_NOW[home] = _KEPT_NOW.get(home, 0) + 1
    return _small(path)


def bytes_of(path):
    """Intention (BUILD_LOG 1594c): the picture file's own bytes, for a part that hashes them: from the file when it
    is in the warp; else from the small form when its packed bytes are kept there (the very bytes the file had);
    else (BUILD_LOG 1596c) from its original in deep storage - a picture whose file was larger than its pixels is kept
    small as pixels only, and its file's bytes are then only there; None when there is none of these."""
    path = Path(path)
    if path.is_file():
        return path.read_bytes()
    found = _small(path)
    if found is None:
        return None
    door = found[0]
    if found[1].get("codec_place"):
        from warp2.tags.media.door import _tuple_place
        return door.book.at(_tuple_place(found[1]["codec_place"])).tobytes()
    from warp2.tags.media.originals import MediaOriginals
    at = MediaOriginals(door, Path(door.home).parent.parent).where(path)
    return at.read_bytes() if at is not None and at.is_file() else None


def where_file_is(path):
    """Intention (BUILD_LOG 1597c): where this picture's file is now, WITHOUT moving it - in the warp, else its original
    where it lies in deep storage; None when there is neither. For a part that hands the file to something outside
    the warp (a person's own viewer): it is shown from where it is, and nothing is brought back to be shown.
    (1653c) A picture taken out with no copy - the book holds its very bytes - is handed over as a copy for viewing
    in the machine's own temporary folder, outside the warp: nothing comes back into the warp to be shown."""
    path = Path(path)
    if path.is_file():
        return path
    found = _small(path)
    if found is None:
        return None
    from warp2.tags.media.originals import MediaOriginals
    door = found[0]
    at = MediaOriginals(door, Path(door.home).parent.parent).where(path)
    if at is not None and at.is_file():
        return at
    held = bytes_of(path)
    if held is None:
        return None
    import tempfile
    from warp2.util import atomic_write_bytes
    shown = Path(tempfile.gettempdir()) / "warp2_shown" / hashlib.sha256(held).hexdigest()[:16] / path.name
    if not shown.is_file():
        shown.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(shown, held)
    return shown


def file_of(path):
    """Intention: a real file for this picture, for a part that must have the file itself (to copy it): the path
    when its file is there; its original brought back from deep storage when it was sent; None when there is neither."""
    if not str(path):
        return None
    path = Path(path)
    if path.is_file():
        return path
    found = _small(path)
    if found is None:
        return None
    from warp2.tags.media.originals import MediaOriginals
    door = found[0]
    return path if MediaOriginals(door, Path(door.home).parent.parent).bring_back(path) else None


def open_picture(source):
    """Intention: a PIL picture, FROM ITS SMALL FORM FIRST. A picture that is kept small is opened from the tensor
    book - its own packed bytes when those are kept, else its pixels - whether or not its file is still in the warp,
    so what is trained on is what the tags hold. One that is not kept small yet (or whose file changed since) is
    opened from its file as it always was. Which way each one came is counted (read_counts)."""
    from PIL import Image
    if not isinstance(source, (str, os.PathLike)):
        return Image.open(source)
    found = _small(source)
    if found is None:
        found = _kept_as_opened(source)
    if found is None:
        opened = Image.open(source)   # a missing file gives the same error it always gave
        _count(source, "from_files")
        return opened
    door, kept = found
    if kept.get("codec_place"):
        # Intention (BUILD_LOG 1653c): straight from the pixels when the book keeps them so (door.codec_picture).
        opened = door.codec_picture(kept["codec_place"])
    else:
        import numpy as np
        array = np.asarray(door.read_media(source)[0])
        opened = Image.fromarray(array[0] if array.shape[0] == 1 else np.moveaxis(array, 0, -1))
    _count(source, "from_small")
    return opened


def read_small(path, counted: bool = True):
    """Intention: (the picture as channels-first values, what was said beside it when it was kept) from the small
    form, for the Eye's picture head; None when it is not kept small (or changed since), and then its file is read.
    Counted either way unless told not to (a check is not a lesson). A picture kept before the whole record was
    kept (BUILD_LOG 1587) is said to be what it is - the captured picture - as its file would say."""
    found = _small(path)
    if found is None:
        found = _kept_as_opened(path)
    got = found[0].read_picture(path) if found is not None else None
    if counted:
        _count(path, "from_small" if got is not None else "from_files")
    if got is not None and got[1].origin.how == "media_small":
        got[1].origin.how = "captured"
    return got


# Intention: how many pictures this process opened each way and has not written down yet, by small-form folder.
_NOT_WRITTEN: dict = {}
# Intention (BUILD_LOG 1601c): and, of the ones opened from files, how many from each folder, by small-form folder.
_FILES_FROM: dict = {}
# Intention (BUILD_LOG 1610c): and how many pictures this process kept small as it first opened them, not written yet.
_KEPT_NOW: dict = {}
# Intention (BUILD_LOG 1610c): the pictures this process tried to keep at opening and could not (noted at the time).
_NOT_KEPT: set = set()
_LAST_WRITE = [0.0]
COUNTS = "read_counts.json"


def _count(source, way: str) -> None:
    """Intention: one picture opened this way. The counts are added to the kept totals at most once a second (a
    lesson opens many pictures; a write for each would cost more than the reading)."""
    import time
    home = small_home_of(source)
    if home is None:
        return
    mine = _NOT_WRITTEN.setdefault(home, {"from_small": 0, "from_files": 0})
    mine[way] += 1
    if way == "from_files":
        # Intention (BUILD_LOG 1601c): WHICH FOLDERS are still opened from files, counted - so the lessons that do not
        # read the small form yet are found by their number, not by reading every step's code.
        folders = _FILES_FROM.setdefault(home, {})
        named = _folder_said(source, home)
        folders[named] = folders.get(named, 0) + 1
    if time.monotonic() - _LAST_WRITE[0] >= 1.0:
        _LAST_WRITE[0] = time.monotonic()
        write_counts()


def _folder_said(source, home) -> str:
    """Intention (BUILD_LOG 1601c): the folder a picture lies in, said from the state folder with forward slashes
    ("visual_learning/needs/cat") - one name for it however the path was spelled; a folder outside the state keeps
    its own path."""
    folder = Path(source).resolve().parent
    try:
        return folder.relative_to(Path(home).resolve().parent.parent).as_posix()
    except ValueError:  # fault: ok - a folder that is not under the state folder has no name from it; it keeps its own
        return folder.as_posix()


def files_from(home) -> dict:
    """Intention (BUILD_LOG 1601c): {folder said from the state folder: how many pictures were opened from FILES
    there} as kept for one small-form folder - the places that do not read the small form yet, by their number."""
    from warp2.record.kept_file import read_kept
    kept = read_kept(Path(home) / COUNTS, dict)   # no file yet is no count yet; the file is written as one record
    return {str(name): int(many) for name, many in kept.get("files_from", {}).items()}


def write_counts() -> None:
    """Intention: what this process counted and has not written is added to each folder's kept totals - and
    (BUILD_LOG 1601c) the folders its file reads came from, to theirs."""
    from warp2.record.kept_file import write_kept
    for home, mine in list(_NOT_WRITTEN.items()):
        folders = _FILES_FROM.pop(home, {})
        kept_now = _KEPT_NOW.pop(home, 0)
        if not (mine["from_small"] or mine["from_files"] or folders or kept_now):
            continue
        kept = read_counts(home)
        named = files_from(home)
        for name, many in folders.items():
            named[name] = int(named.get(name, 0)) + int(many)
        write_kept(Path(home) / COUNTS, {**{way: int(kept[way]) + int(mine[way]) for way in mine}, "files_from": named,
                                         "kept_as_opened": kept_as_opened(home) + int(kept_now)},
                   indent=1, sort_keys=True)
        _NOT_WRITTEN[home] = {"from_small": 0, "from_files": 0}


def kept_as_opened(home) -> int:
    """Intention (BUILD_LOG 1610c): how many pictures were kept small as they were first opened, as kept for one
    small-form folder; nought when none has been."""
    from warp2.record.kept_file import read_kept
    kept = read_kept(Path(home) / COUNTS, dict)   # no file yet is no count yet; the file is written as one record
    return int(kept.get("kept_as_opened") or 0)


def read_counts(home) -> dict:
    """Intention: {"from_small", "from_files"} - how many pictures have been opened each way, as kept for one
    small-form folder; noughts when none has been counted."""
    from warp2.record.kept_file import read_kept
    kept = read_kept(Path(home) / COUNTS, dict)
    return {way: int(kept.get(way, 0)) for way in ("from_small", "from_files")}


def pictures_in(folder, deep: bool = False) -> list:
    """Intention: the pictures of a folder as paths, sorted by name - the files there, and the ones whose originals
    were sent (named in the small form's list). With `deep`, the folders inside it too."""
    folder = Path(folder)
    found = set()
    if folder.is_dir():
        for where, inside, files in os.walk(folder):
            found.update(Path(where) / name for name in files if name.lower().endswith(PICTURES))
            if not deep:
                inside.clear()
    home = small_home_of(folder / "x")
    if home is not None and (home / SENT).is_dir():
        sent = SentNames(home)
        if not deep:
            found.update(folder / name for name in sent.of(folder))
        else:
            from warp2.record.kept_file import read_kept
            base = folder.resolve()
            for listed in (home / SENT).glob("*.json"):
                kept = read_kept(listed, dict)
                other = Path(str(kept.get("folder") or base))
                if other.is_relative_to(base):
                    found.update(folder / other.relative_to(base) / name for name in kept.get("names") or [])
    return sorted(found)
