# WARP3/warp2/tags/media/clips.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/clips.py
#  Used by   : projects/behemoth_eye/eye/heads/readers.py (SoundSamplesReader.read - small_clip),
#              projects/behemoth_eye/eye/heads/video.py (VideoReader.read - small_clip),
#              warp2/work/side/media_lessons.py (MediaLessons - keep_clip, is_small),
#              warp2/tags/media/door.py (MediaDoor.keep_file - clip_modality, keep_clip_file: the keeping walk takes
#              clips in, BUILD_LOG 2210),
#              warp2/tags/media/tests/test_sound_and_video_are_kept_small.py.
#  Uses      : warp2/tags/media/pictures.py (small_home_of, _door - the one door for a small-form folder),
#              warp2/tags/media/door.py (MediaDoor.keep_media, read_media, has), projects/behemoth_eye/eye/heads/
#              metadata.py (Metadata.from_dict), heads/readers.py (SoundSamplesReader) and heads/video.py
#              (VideoReader) - to read a clip's file, warp2/tags/media/state_walk.py (SOUNDS, VIDEOS),
#              warp2/record/kept_file.py (write_kept); (stdlib) os, pathlib.
#  Description:
#    SOUND AND VIDEO CLIPS IN THE DEHYDRATED FORM - the same door the pictures go through (MediaDoor, in
#    <state>/store/media_small). A clip is kept once, after it is first read from its file: video as its frames
#    through time (a base frame, each frame told by its change from the base, a time tag a frame, and the
#    Flower-of-Life signature), sound as its samples with their rate and length. After that the Eye's heads read the
#    clip from the small form, not from its file, as the picture head does (BUILD_LOG 1587). Read back it is the
#    same array, value for value, and the same record that was said beside it.
#    small_clip: (array, record) from the small form, or None when the clip is not kept (or its file changed since).
#    keep_clip: a clip read from its file kept in the small form, with its label as its subject.
#    is_small: whether a clip is kept small.
#    BUILD_LOG 2210 (Andrew 2026-11-23: "it also had a universal import system for images"): clips come in by the
#    same import the pictures do - the keeping walk over the state (MediaDoor.ingest_state_media) takes them in
#    (keep_clip_file), says each in the knowledge graph and joins it to its collection's dataset; and a clip kept as
#    a lesson first opened it leaves the same note a picture kept on opening leaves (as_opened/), so the next keeping
#    turn says it and joins it too.
#    clip_modality: the head a file is for ("sound samples", "video"), or None when it is not a clip.
#    keep_clip_file: a clip file read by its head and kept - what the walk calls.
#  User intention (Andrew, 2026-11-23: "warp2 has a system to make images dehydrated tags" - to: the new sound and
#    video lessons kept their clips as raw files; they must go through the dehydrated media system too; and Andrew,
#    2026-11-13 00:08: "Everything should be dehydrated and everything should run from that").
# ============================================================================
"""Sound and video clips kept in, and read from, the dehydrated media form."""
from __future__ import annotations

import os
from pathlib import Path


def _door_of(path):
    """Intention: the one door of the small-form folder of the state the clip is in, or None when it is in none."""
    from warp2.tags.media.pictures import _door, small_home_of
    home = small_home_of(path)
    return _door(home) if home is not None else None


def is_small(path) -> bool:
    """Intention: whether this clip is kept in the small form."""
    door = _door_of(path)
    return door is not None and door.has(path)


def small_clip(path):
    """Intention: (the clip's array, the record kept beside it) read from the small form; None when it is not kept
    small, or its file was changed since it was kept (the door's stamp check) - then its file is read."""
    door = _door_of(path)
    if door is None or not door.has(path):
        return None
    got = door.read_media(path)
    if got is None:
        return None
    from projects.behemoth_eye.eye.heads.metadata import Metadata
    arr, kept = got
    said = kept.get("meta") or {}
    if not isinstance(said, dict) or "modality" not in said:
        return None
    return arr, Metadata.from_dict(said)


def clip_modality(path):
    """Intention: the Eye's head a file is for, by its ending - "sound samples" (WAV), "video" - or None."""
    from warp2.tags.media.state_walk import SOUNDS, VIDEOS
    name = str(path).lower()
    if name.endswith(SOUNDS):
        return "sound samples"
    if name.endswith(VIDEOS):
        return "video"
    return None


def _kept_in(door, path, data, meta, subject: str) -> dict:
    """Intention: one clip kept through the door: video through time at its own frames a second, sound with its
    sample rate, the whole record beside it."""
    rates = dict(getattr(meta, "rates", {}) or {})
    timed = meta.modality == "video"
    return door.keep_media(meta.modality, data, meta.as_dict(), media_id=str(Path(path)), subject=str(subject),
                           timed=timed, fps=float(rates.get("frames_per_second", 0.0)) if timed else 0.0,
                           sample_rate=int(rates.get("sample_rate", 0) or 0), source_path=Path(path))


def keep_clip_file(door, path, subject: str = "") -> dict:
    """Intention (BUILD_LOG 2210): a clip's file read by the Eye's head for it and kept - what the keeping walk does
    for a clip it reaches. An ending no head reads is an error the walk counts."""
    modality = clip_modality(path)
    if modality == "video":
        from projects.behemoth_eye.eye.heads.video import VideoReader
        reader = VideoReader()
        # Intention: a process that loaded the video head before 2209 has no read_file; its read is the file then.
        data, meta = getattr(reader, "read_file", reader.read)(path)
    elif modality == "sound samples":
        from projects.behemoth_eye.eye.heads.readers import SoundSamplesReader
        data, meta = SoundSamplesReader().read(path)
    else:
        raise ValueError(f"{path}: not a clip the Eye's heads read")
    return _kept_in(door, path, data, meta, subject)


def keep_clip(path, data, meta, subject: str = "") -> dict | None:
    """Intention: a clip read from its file kept small, with what was said beside it. None when the clip is in no
    state with a small-form folder. BUILD_LOG 2210: when it lies in a collection the keeping walk takes in, a note is
    left (as_opened/) as for a picture kept on opening, so the next keeping turn says it in the knowledge graph and
    joins it to its collection's dataset; the clip itself keeps its label as its subject, and is said with it."""
    door = _door_of(path)
    if door is None:
        return None
    manifest = _kept_in(door, path, data, meta, subject)
    from warp2.tags.media.door import AS_OPENED
    from warp2.tags.media.pictures import _collection_of
    where = _collection_of(path, door.home)
    if where is not None:
        from warp2.record.kept_file import write_kept
        notes = door.home / AS_OPENED
        notes.mkdir(parents=True, exist_ok=True)
        write_kept(notes / (door.item_file(path).stem + ".json"),
                   {"file": os.path.abspath(str(path)), "collection": str(where[0]), "subject": str(where[1])})
    return manifest
