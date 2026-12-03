# WARP3/warp2/tags/media/originals.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/originals.py
#  Used by   : warp2/work/side/keep_kg_small.py (each turn, after the state's
#              pictures are kept small), warp2/tags/media/pictures.py
#              (file_of - an original brought back for a part that copies it),
#              warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py.
#  Uses      : warp2/tags/media/door.py (MediaDoor - the small form),
#              warp2/tags/media/state_walk.py (StatePictures, WalkPlace - the
#              walk and its kept place), warp2/tags/media/pictures.py
#              (SentNames), warp2/tags/dehydrated/deep_storage.py (sha256_of),
#              projects/behemoth_eye/eye/heads/readers.py (PictureReader),
#              warp2/record/kept_file.py; warp2/util.py (atomic_write_bytes);
#              (stdlib) hashlib, shutil, time, pathlib.
#  Description:
#    THE ORIGINAL FILE OF A PICTURE KEPT SMALL GOES TO DEEP STORAGE, so the
#    small form is the only thing in the warp and the picture is not on the
#    disk twice. Where deep storage is, and which collections may send, are
#    kept in <media_small>/deep_storage.json ({"folder": ..., "ready": [...]}).
#    One original is sent like this, and any step that fails leaves it where
#    it is:
#      1. it must be kept small, and the small form must give back the very
#         picture the file gives (every pixel);
#      2. it is copied to deep storage under the same path it has under the
#         state folder, and the copy's sha256 must be the file's;
#      3. its name is written in the list of what was sent from its folder
#         (pictures.py reads that list, so the folder still says what it has);
#      4. only then is the file taken out of the warp.
#    Nothing is deleted anywhere: the original lives in deep storage, and
#    bring_back puts it where it was.
#    1653c (Andrew 2026-11-15 00:56: "if we have the old files ... in exact
#    forms we can free up at least disk space removing the originals"): a
#    picture whose small form holds the file's VERY BYTES (the same sha256,
#    read now) is taken out of the warp with no copy - deep storage is on the
#    same disk, so a copy frees nothing - and bring_back makes the file again
#    from those bytes. A picture kept as its pixels alone is sent as before.
#    A COLLECTION SENDS ONLY WHEN IT IS SAID TO BE READY - when every part of
#    the warp that lists or opens its pictures does so through pictures.py.
#    A collection not on the list keeps its files, and the result says so.
#    How far one turn goes is its seconds; the next turn carries on after the
#    last picture reached (its own place, deep_walk.json).
#  User intention (Andrew, 2026-11-12 09:38): "The small form of the kg should
#    be the only thing there and not in deep storage"; 2026-10-30: the KG must
#    take raw binary data, and the storage system must never delete anything
#    it stores; 2026-11-12 20:05, on the refinements: "Let's get to all of
#    it". BUILD_LOG 1586.
# ============================================================================
"""A kept picture's original file sent to deep storage, checked there before it leaves the warp, and brought back."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

PLACE = "deep_storage.json"
WALK_PLACE = "deep_walk.json"
ORIGINALS = "media_originals"


class MediaOriginals:
    """Intention: for one media door and its state folder - where originals go, which collections send, the sending."""

    def __init__(self, door, state) -> None:
        """Intention: the small form's door, and the state folder the pictures are under."""
        self.door = door
        self.state = Path(state)
        self.place = Path(door.home) / PLACE

    def _kept(self) -> dict:
        """Intention: what is kept about deep storage, or nothing."""
        from warp2.record.kept_file import read_kept
        kept = read_kept(self.place, dict)
        return kept if isinstance(kept, dict) else {}

    def folder(self):
        """Intention: where the originals go, or None when no deep storage has been said."""
        said = str(self._kept().get("folder") or "")
        return Path(said) / ORIGINALS if said else None

    def ready(self) -> list:
        """Intention: the collections whose pictures are read through the small form everywhere, so may send."""
        return [str(name) for name in self._kept().get("ready") or []]

    def set(self, folder=None, ready=None) -> None:
        """Intention: deep storage's folder, or the collections that may send, kept; what is not given stays."""
        from warp2.record.kept_file import write_kept
        kept = self._kept()
        if folder is not None:
            kept["folder"] = str(folder)
        if ready is not None:
            kept["ready"] = sorted({str(name) for name in ready})
        write_kept(self.place, kept, indent=1, sort_keys=True)

    def where(self, picture) -> Path | None:
        """Intention: where this picture's original is (or would be) in deep storage - the same path it has under
        the state folder."""
        folder = self.folder()
        picture, state = Path(picture).resolve(), self.state.resolve()
        if folder is None or not picture.is_relative_to(state):
            return None
        return folder / picture.relative_to(state)

    def send(self, picture) -> str:
        """Intention: one original sent; "" when it was, or why it stays where it is. (1653c) When the small form
        holds the file's very bytes, the original is taken out of the warp with no copy made - nothing of it is lost,
        and the disk is freed (Andrew 2026-11-15 00:56); only a picture kept as its pixels alone goes to deep storage."""
        from warp2.tags.dehydrated.deep_storage import sha256_of
        from warp2.tags.media.pictures import SentNames
        picture = Path(picture)
        to = self.where(picture)
        if to is None:
            return "no deep storage has been said" if self.folder() is None else "it is not under the state folder"
        if not picture.is_file():
            return "the file is not there"
        if not self.door.has(picture):
            return "it is not kept small yet"
        if self._very_bytes_kept(picture):
            SentNames(self.door.home).add(picture)
            try:
                picture.unlink()
            except FileNotFoundError:  # fault: ok another process took it out a moment ago - it is out, and listed
                return ""
            except OSError as err:
                SentNames(self.door.home).take_out(picture)
                return f"its very bytes are kept but it could not be taken out of the warp ({type(err).__name__}: {err})"
            return ""
        if not self._small_form_is_the_picture(picture):
            return "the small form does not give back the same picture"
        try:
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(picture, to)
            same = sha256_of(to) == sha256_of(picture)
        except OSError as err:
            return f"it could not be copied to deep storage ({type(err).__name__}: {err})"
        if not same:
            return "the copy in deep storage is not the same as the file"
        SentNames(self.door.home).add(picture)
        try:
            picture.unlink()
        except OSError as err:
            SentNames(self.door.home).take_out(picture)
            return f"it is in deep storage but could not be taken out of the warp ({type(err).__name__}: {err})"
        return ""

    def _kept_bytes(self, picture: Path):
        """Intention (1653c): the file's very bytes as the small form holds them, or None when it holds the pixels
        alone (or the record cannot be read)."""
        from warp2.record.kept_file import read_kept
        from warp2.tags.media.door import _tuple_place
        kept = read_kept(self.door.item_file(picture), None)
        if not isinstance(kept, dict) or not kept.get("codec_place"):
            return None
        return self.door.book.at(_tuple_place(kept["codec_place"])).tobytes()

    def _very_bytes_kept(self, picture: Path) -> bool:
        """Intention (1653c): whether the small form gives back this file's very bytes - the same sha256 - read now."""
        import hashlib
        from warp2.tags.dehydrated.deep_storage import sha256_of
        held = self._kept_bytes(picture)
        if held is None:
            return False
        try:
            return hashlib.sha256(held).hexdigest() == sha256_of(picture)
        except OSError:  # fault: ok a file gone or in use this moment is not shown to be the same; it is tried again
            return False

    def _small_form_is_the_picture(self, picture: Path) -> bool:
        """Intention: whether the small form, read alone, gives every value the picture reader gives from the file."""
        import numpy as np
        from projects.behemoth_eye.eye.heads.readers import PictureReader
        from warp2.tags.media import pictures
        got = pictures.read_small(picture, counted=False)
        if got is None:
            return False
        try:
            from_file = np.asarray(PictureReader().read_file(picture)[0])
        except (OSError, ValueError):  # fault: ok - a file the reader cannot read is not shown to be the same picture, so it stays
            return False
        small = np.asarray(got[0])
        return small.shape == from_file.shape and bool(np.array_equal(small, from_file))

    def bring_back(self, picture) -> bool:
        """Intention: the original put back where it was - from deep storage, or (1653c) made from the very bytes the
        small form holds when it was taken out with no copy; whether it is there now."""
        from warp2.tags.media.pictures import SentNames
        from warp2.util import atomic_write_bytes
        picture = Path(picture)
        if picture.is_file():
            return True
        at = self.where(picture)
        if at is not None and at.is_file():
            picture.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(at, picture)
        else:
            held = self._kept_bytes(picture) if self.door.has(picture) else None
            if held is None:
                return False
            picture.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(picture, held)
        SentNames(self.door.home).take_out(picture)
        return True

    def send_ready(self, seconds: float | None = None, clock=time.monotonic) -> dict:
        """Intention: {"sent", "left_waiting", "not_ready", "why"} - the originals of the ready collections sent, one at
        a time, as far as the seconds go; the next call carries on after the last picture reached."""
        from warp2.record.kept_file import read_kept, write_kept
        from warp2.tags.media.state_walk import StatePictures
        began = clock()
        said = {"sent": 0, "stayed": 0, "why": "", "round_done": True, "ready": self.ready()}
        walk = StatePictures(self.state)
        said["not_ready"] = sorted({name for name, _s, _f, _d in walk.collections()} - set(said["ready"]))
        if self.folder() is None:
            return {**said, "why": "no deep storage has been said"}
        if not said["ready"]:
            return {**said, "why": "no collection is read through the small form everywhere yet, so none sends"}
        place_file = Path(self.door.home) / WALK_PLACE
        place = read_kept(place_file, dict)
        reached = None
        for name, _subject, folder, inside in walk.after(place if isinstance(place, dict) else {}):
            if seconds is not None and clock() - began >= float(seconds):
                said["round_done"] = False
                break
            reached = (name, inside)
            if name not in said["ready"]:
                continue
            why = self.send(Path(folder) / inside)
            if why:
                said["stayed"] += 1
                said["why"] = why
            else:
                said["sent"] += 1
        if said["round_done"]:
            write_kept(place_file, {}, indent=1)
        elif reached is not None:
            write_kept(place_file, {"collection": reached[0], "after": reached[1]}, indent=1, sort_keys=True)
        return said
