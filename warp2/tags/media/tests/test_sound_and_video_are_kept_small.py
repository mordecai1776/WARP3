# WARP3/warp2/tags/media/tests/test_sound_and_video_are_kept_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_sound_and_video_are_kept_small.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/media/clips.py (keep_clip, small_clip, is_small), warp2/tags/media/door.py (media_home),
#              projects/behemoth_eye/eye/heads/readers.py (SoundSamplesReader), projects/behemoth_eye/eye/heads/video.py
#              (VideoReader), warp2/work/side/media_lessons.py (ClipReading); ffmpeg (video, skipped where there is
#              none); numpy; (stdlib) io, shutil, subprocess, wave.
#  Description:
#    Sound and video go through the dehydrated media form the pictures go through: a clip read from its file is kept
#    small, and the heads then read it from the small form - the same values and the same record - even with its
#    file gone; a clip changed since it was kept is read from its file; a lesson reads each clip from its file once
#    and from the small form after that, counted. BUILD_LOG 2210: the keeping walk over the state - the import the
#    pictures come in by - takes sound and video in too, says each in the knowledge graph and joins it to its
#    collection's dataset as a sound or video dataset; a clip a lesson kept is joined by the next keeping turn,
#    said with its label; the walk that sends originals to deep storage still walks pictures only.
#  User intention (Andrew, 2026-11-23: "warp2 has a system to make images dehydrated tags"; "it also had a universal
#    import system for images"). BUILD_LOG 2209, 2210.
# ============================================================================
"""Intention: sound and video clips are kept in, and read from, the dehydrated form."""
from __future__ import annotations

import io
import shutil
import subprocess
import wave

import numpy as np
import pytest

from warp2.tags.media.clips import is_small, keep_clip, small_clip
from warp2.tags.media.door import media_home


def _state(tmp_path):
    """Intention: a state folder with its small-form folder, as the warp's state has."""
    state = tmp_path / "state"
    media_home(state).mkdir(parents=True)
    return state


def _wav(path, pitch: float) -> None:
    """Intention: a short stereo WAV of a tone, written where a lesson keeps its clips."""
    rate = 8000
    t = np.arange(rate // 4) / rate
    tone = (np.sin(2 * np.pi * pitch * t) * 12000).astype(np.int16)
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(2), sound.setsampwidth(2), sound.setframerate(rate)
        sound.writeframes(np.stack([tone, tone // 2], axis=1).tobytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(out.getvalue())


def test_a_sound_is_kept_small_and_read_back_the_same_without_its_file(tmp_path):
    from projects.behemoth_eye.eye.heads.readers import SoundSamplesReader
    state = _state(tmp_path)
    clip = state / "sound_learning" / "esc50" / "clips" / "1-a.wav"
    _wav(clip, 300.0)
    data, meta = SoundSamplesReader().read(clip)
    assert not is_small(clip) and meta.origin.how == "captured"
    kept = keep_clip(clip, data, meta, subject="dog")
    assert kept["modality"] == "sound samples" and kept["subject"] == "dog" and is_small(clip)
    assert ["subject", "dog"] in kept["dehydrated"] and kept["time_tags"][0]["rate"] == 8000
    clip.unlink()
    again, said = SoundSamplesReader().read(clip)
    assert np.array_equal(again, data) and again.dtype == data.dtype
    assert said.as_dict() == meta.as_dict()


def test_a_sound_changed_since_it_was_kept_is_read_from_its_file(tmp_path):
    from projects.behemoth_eye.eye.heads.readers import SoundSamplesReader
    state = _state(tmp_path)
    clip = state / "sound_learning" / "clips" / "b.wav"
    _wav(clip, 300.0)
    data, meta = SoundSamplesReader().read(clip)
    keep_clip(clip, data, meta)
    _wav(clip, 1500.0)
    assert small_clip(clip) is None
    assert not np.array_equal(SoundSamplesReader().read(clip)[0], data)


def test_a_clip_outside_any_state_is_not_kept(tmp_path):
    from projects.behemoth_eye.eye.heads.readers import SoundSamplesReader
    clip = tmp_path / "loose" / "c.wav"
    _wav(clip, 300.0)
    data, meta = SoundSamplesReader().read(clip)
    assert keep_clip(clip, data, meta) is None and not is_small(clip)


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="no ffmpeg here")


@needs_ffmpeg
def test_a_video_is_kept_through_time_and_read_back_the_same_without_its_file(tmp_path):
    from projects.behemoth_eye.eye.heads.video import VideoReader
    state = _state(tmp_path)
    clip = state / "video_learning" / "clips" / "a.mp4"
    clip.parent.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=32x24:d=3:r=5",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    data, meta = VideoReader().read(clip)
    kept = keep_clip(clip, data, meta, subject="archery")
    assert kept["timed"] and len(kept["frame_places"]) == data.shape[-1] and kept["flower"]
    assert [tag["frame"] for tag in kept["time_tags"]] == list(range(data.shape[-1]))
    clip.unlink()
    again, said = VideoReader().read(clip)
    assert np.array_equal(again, data) and said.as_dict() == meta.as_dict()


def test_a_lesson_reads_a_clip_from_its_file_once_then_from_the_small_form(tmp_path):
    from projects.behemoth_eye.eye.heads.readers import SoundSamplesReader
    from warp2.work.side.media_lessons import ClipReading
    state = _state(tmp_path)
    clip = state / "sound_learning" / "esc50" / "clips" / "1-a.wav"
    _wav(clip, 300.0)
    progress: dict = {}
    reading = ClipReading(SoundSamplesReader(), progress)
    first = reading.read(clip, "dog")
    second = reading.read(clip, "dog")
    assert np.array_equal(first, second)
    assert progress["read"] == {"from_small": 1, "from_files": 1, "kept_small": 1}


class _Facts:
    """Intention: a stand-in knowledge graph that keeps what is said to it."""

    def __init__(self) -> None:
        self.said = []

    def assert_fact(self, subject, relation, attr=None, value=None, **_rest):
        self.said.append((subject, relation, attr, value))


def test_the_keeping_walk_takes_in_sound_beside_pictures(tmp_path):
    from PIL import Image
    from warp2.tags.media.door import MediaDoor
    from warp2.tags.media.state_walk import StatePictures
    state = _state(tmp_path)
    _wav(state / "sound_learning" / "esc50" / "clips" / "1-a.wav", 300.0)
    _wav(state / "sound_learning" / "esc50" / "clips" / "1-b.wav", 900.0)
    folder = state / "visual_learning" / "references"
    folder.mkdir(parents=True)
    Image.fromarray(np.zeros((6, 8, 3), dtype=np.uint8)).save(folder / "p.png")
    door, facts = MediaDoor(media_home(state)), _Facts()
    said = door.ingest_state_media(state, record_kg=facts)
    assert said["pictures_kept"] == 3 and said["failed"] == 0
    assert is_small(state / "sound_learning" / "esc50" / "clips" / "1-a.wav")
    assert door.read_dataset("sound_clips:esc50")["modality"] == "sound samples"
    assert door.read_dataset("sound_clips:esc50")["count"] == 2
    assert door.read_dataset("visual_references")["modality"] == "picture"
    clip_facts = [value for _s, _r, attr, value in facts.said if attr == "dehydrated_media" and "modality" in value]
    assert len(clip_facts) == 2 and {value["modality"] for value in clip_facts} == {"sound samples"}
    names = [inside for _n, _s, _f, inside in StatePictures(state).after({})]
    assert names == ["p.png"]


@needs_ffmpeg
def test_the_keeping_walk_takes_in_video(tmp_path):
    from warp2.tags.media.door import MediaDoor
    state = _state(tmp_path)
    clip = state / "video_learning" / "kinetics_mini" / "clips" / "a.mp4"
    clip.parent.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=32x24:d=2:r=5",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    door = MediaDoor(media_home(state))
    assert door.ingest_state_media(state)["pictures_kept"] == 1
    assert door.read_dataset("video_clips:kinetics_mini")["modality"] == "video"
    assert small_clip(clip)[0].shape[0] == 3


def test_a_clip_a_lesson_kept_is_joined_by_the_next_keeping_turn_with_its_label(tmp_path):
    from projects.behemoth_eye.eye.heads.readers import SoundSamplesReader
    from warp2.tags.media.door import media_door_of
    state = _state(tmp_path)
    clip = state / "sound_learning" / "esc50" / "clips" / "1-a.wav"
    _wav(clip, 300.0)
    data, meta = SoundSamplesReader().read(clip)
    keep_clip(clip, data, meta, subject="dog")
    door, facts = media_door_of(media_home(state)), _Facts()
    said = door.ingest_state_media(state, record_kg=facts)
    assert said["joined_after_opening"] == 1 and said["pictures_kept"] == 0 and said["already_kept"] == 1
    kept = door.read_dataset("sound_clips:esc50")
    assert kept["modality"] == "sound samples" and kept["subject"] == "esc50" and kept["count"] == 1
    assert [value["subject"] for _s, _r, attr, value in facts.said if attr == "dehydrated_media"] == ["dog"]
