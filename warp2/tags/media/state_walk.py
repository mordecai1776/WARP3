# WARP3/warp2/tags/media/state_walk.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/state_walk.py
#  Used by   : warp2/tags/media/door.py (MediaDoor.ingest_state_media),
#              warp2/tags/media/tests/test_state_pictures_are_kept_within_the_turn.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); (stdlib) os,
#              pathlib.
#  Description:
#    THE WALK OVER THE STATE'S PICTURES, AND THE PLACE IT HAS REACHED. The
#    pictures under the state folder are given out one at a time in a steady
#    order: collection by collection, and by name inside a collection. Only
#    names are read to make the order - no file is opened or measured until
#    it is its turn. WalkPlace keeps the last picture reached, so the next
#    turn carries on after it, and a turn never begins again at the first
#    file. There is no count here: how far one turn goes is the caller's
#    clock. BUILD_LOG 2210: the keeping walk takes in sound and video clips
#    too (MEDIA, and the sound_learning and video_learning collections);
#    the walk that sends originals to deep storage stays with pictures.
#  User intention (Andrew, 2026-11-12 19:22): "as you go keep an eye out for
#    things that can be refined or improved"; 19:44: "start on the
#    refinements". Project rule: no hard limits - the design is the limit, and
#    nothing is done in chunks. BUILD_LOG 1584.
# ============================================================================
"""The state's pictures in a steady order, one at a time, and the place the walk has reached."""
from __future__ import annotations

import os
from pathlib import Path

PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
# Intention (BUILD_LOG 2210; Andrew 2026-11-23: "it also had a universal import system for images"): the clips the
# keeping walk takes in beside the pictures - sound the Eye's sound head reads (WAV), and video its video head reads.
SOUNDS = (".wav",)
VIDEOS = (".mp4", ".webm", ".mov", ".avi", ".mkv", ".m4v")
MEDIA = PICTURES + SOUNDS + VIDEOS
# Intention: where the state keeps pictures - each a group name and its folder under the state folder.
ROOTS = (
    ("visual_needs", ("visual_learning", "needs")),
    ("real_world", ("visual_learning", "real_world")),
    ("visual_references", ("visual_learning", "references")),
    ("true_image_previews", ("visual_learning", "true_image", "previews")),
    ("local_datasets", ("datasets", "local")),
    ("curated_hub", ("curated_media", "hub")),
    ("curated_incoming", ("curated_media", "incoming")),
    ("image_references", ("images", "references")),
    # Intention (BUILD_LOG 1601c): the kept set - the pictures a person or the system confirmed, which the Eye learns
    # from (warp2/ask/media.py kept_home). It was never walked, so those pictures were never kept small and every
    # lesson on them opened a file.
    ("kept_images", ("images", "kept")),
    # Intention (BUILD_LOG 2210): the sound and video lessons' clips (warp2/ask/media_clips.py) - each source a
    # collection ("sound_clips:esc50", "video_clips:kinetics_mini"), taken in by the same walk as the pictures.
    ("sound_clips", ("sound_learning",)),
    ("video_clips", ("video_learning",)),
)
PLACE_FILE = "state_walk.json"


class StatePictures:
    """Intention: every picture under the state folder, in one steady order, read by name only - or, asked for
    (BUILD_LOG 2210), every kind of media the walk takes in (MEDIA: pictures, sound and video)."""

    def __init__(self, state, kinds: tuple = PICTURES) -> None:
        """Intention: the state folder the media are under, and the file endings walked (pictures unless asked:
        sending originals to deep storage is for pictures only)."""
        self.state = Path(state)
        self.kinds = tuple(kinds)

    def collections(self) -> list:
        """Intention: each collection as (its dataset name, its subject, its folder, whether folders inside it are
        walked too), in the order they are walked. A group with folders inside is one collection a folder, and the
        pictures lying loose beside those folders are a collection of their own under the group's name, so none is
        passed over; a group with no folders is one collection."""
        found = []
        for group, parts in ROOTS:
            root = self.state.joinpath(*parts)
            if not root.is_dir():
                continue
            inside = sorted(entry.name for entry in os.scandir(root) if entry.is_dir())
            found.append((group, group, root, not inside))
            found.extend((f"{group}:{name}", name, root / name, True) for name in inside)
        return found

    def names(self, folder, deep: bool = True) -> list:
        """Intention: the pictures (or the kinds asked for) in one collection by their path inside it, sorted; names
        only, nothing opened. With `deep` off, only the ones lying in the folder itself."""
        base = str(folder)
        found = []
        for where, folders, files in os.walk(base):
            inside = os.path.relpath(where, base).replace(os.sep, "/")
            lead = "" if inside == "." else inside + "/"
            found.extend(lead + name for name in files if name.lower().endswith(self.kinds))
            if not deep:
                folders.clear()
        found.sort()
        return found

    def after(self, place: dict | None):
        """Intention: each picture after `place`, as (dataset name, subject, folder, path inside the folder). With no
        place, or a place whose collection is no longer there, the walk begins at the first picture."""
        collections = self.collections()
        at = str((place or {}).get("collection") or "")
        last = str((place or {}).get("after") or "")
        begin = next((index for index, row in enumerate(collections) if row[0] == at), 0)
        resumed = begin < len(collections) and collections[begin][0] == at
        for index in range(begin, len(collections)):
            name, subject, folder, deep = collections[index]
            for inside in self.names(folder, deep):
                if resumed and index == begin and inside <= last:
                    continue
                yield name, subject, folder, inside


class WalkPlace:
    """Intention: the last picture the walk reached, kept beside the small forms so the next turn carries on."""

    def __init__(self, home) -> None:
        """Intention: the media small-form folder the place is kept in."""
        self.file = Path(home) / PLACE_FILE

    def read(self) -> dict:
        """Intention: the place kept, or nothing when the walk has not begun or has gone all the way round."""
        from warp2.record.kept_file import read_kept
        kept = read_kept(self.file, dict)
        return kept if isinstance(kept, dict) else {}

    def reached(self, collection: str, inside: str) -> None:
        """Intention: this picture is done; the next turn begins after it."""
        self._write({**self.read(), "collection": str(collection), "after": str(inside)})

    def went_round(self) -> None:
        """Intention: the last picture was reached; the next turn begins at the first again, and the round is counted."""
        self._write({"rounds": int(self.read().get("rounds", 0)) + 1})

    def _write(self, kept: dict) -> None:
        """Intention: the place written whole."""
        from warp2.record.kept_file import write_kept
        write_kept(self.file, kept, indent=1, sort_keys=True)
