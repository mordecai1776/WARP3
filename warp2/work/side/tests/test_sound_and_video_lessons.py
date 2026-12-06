# WARP3/warp2/work/side/tests/test_sound_and_video_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_sound_and_video_lessons.py
#  Used by   : pytest.
#  Uses      : warp2/ask/media_clips.py (SoundClips, VideoClips), warp2/work/side/media_lessons.py (MediaLessons),
#              projects/behemoth_eye/eye/heads/video.py (VideoReader), projects/behemoth_eye/eye/warp_eye.py (EyeBook),
#              ffmpeg (to make a small clip, skipped where there is none); numpy; (stdlib) io, json, shutil, subprocess,
#              wave.
#  Description:
#    Real-shaped sound and video reach the Eye: the sources list their clips with the labels taken in turn and hold
#    a split apart; the video head reads a clip as (3, height, width, time), a frame a second; a turn of sound
#    lessons and a turn of video lessons each teach the Eye's part for them, read one held clip, and save.
#  User intention (Andrew, 2026-11-23 10:57, "suere").
# ============================================================================
from __future__ import annotations

import io
import shutil
import subprocess
import wave

import numpy as np
import pytest

from warp2.ask.media_clips import SoundClips, VideoClips

CSV = ("filename,fold,target,category,esc10,src_file,take\n"
       "1-a.wav,1,0,dog,True,a,A\n1-b.wav,1,1,rain,True,b,A\n2-c.wav,2,0,dog,True,c,A\n"
       "5-d.wav,5,0,dog,True,d,A\n5-e.wav,5,1,rain,True,e,A\n")


def _wav(pitch: float) -> bytes:
    """Intention: a short mono WAV - a tone, so the two labels sound different."""
    rate = 8000
    t = np.arange(rate // 4) / rate
    samples = (np.sin(2 * np.pi * pitch * t) * 12000).astype(np.int16)
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(rate)
        sound.writeframes(samples.tobytes())
    return out.getvalue()


def _sound_clips(state):
    """Intention: ESC-50 as a stand-in: its CSV, and a tone for each clip (dog low, rain high)."""
    return SoundClips(state, fetch=lambda url: _wav(200.0 if "dog" in url or url.endswith(("a.wav", "c.wav", "d.wav"))
                                                   else 1800.0),
                      text=lambda url: CSV)


def test_the_sound_list_holds_fold_five_apart_and_takes_labels_in_turn(tmp_path):
    clips = _sound_clips(tmp_path / "state")
    assert [row[1] for row in clips.listed("taught")] == ["1-a.wav", "1-b.wav", "2-c.wav"]
    assert [row[1] for row in clips.listed("held")] == ["5-d.wav", "5-e.wav"]
    assert clips.labels() == ["dog", "rain"]
    path, label, name = clips.next()
    assert path.is_file() and (label, name) == ("dog", "1-a.wav")
    assert _sound_clips(tmp_path / "state").next()[2] == "1-b.wav"


def _mp4(path, colour: str) -> bytes:
    """Intention: a two-second clip of one colour, made by ffmpeg."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s=32x24:d=2:r=5",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path.read_bytes()


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="no ffmpeg here")


@needs_ffmpeg
def test_the_video_head_reads_frames_through_time(tmp_path):
    from projects.behemoth_eye.eye.heads.video import VideoReader
    clip = tmp_path / "c.mp4"
    _mp4(clip, "red")
    data, meta = VideoReader().read(clip)
    assert data.shape[0] == 3 and data.shape[1:3] == (24, 32) and data.shape[3] >= 2
    assert meta.modality == "video" and data[0].mean() > data[2].mean()


def _video_clips(state, tmp_path):
    """Intention: Kinetics-mini as a stand-in: two labels, a clip each to teach and one each held apart."""
    made = {"red": _mp4(tmp_path / "r.mp4", "red"), "blue": _mp4(tmp_path / "b.mp4", "blue")}
    tree = {"train": [{"type": "directory", "path": "train/archery"}, {"type": "directory", "path": "train/bowling"}],
            "val": [{"type": "directory", "path": "val/archery"}, {"type": "directory", "path": "val/bowling"}]}
    for part in ("train", "val"):
        tree[f"{part}/archery"] = [{"type": "file", "path": f"{part}/archery/a.mp4"}]
        tree[f"{part}/bowling"] = [{"type": "file", "path": f"{part}/bowling/b.mp4"}]
    return VideoClips(state, get=lambda url: tree[url.split("/tree/main/", 1)[1]],
                      fetch=lambda url: made["red" if "archery" in url else "blue"])


@needs_ffmpeg
def test_video_clips_are_listed_from_the_hub_folders(tmp_path):
    clips = _video_clips(tmp_path / "state", tmp_path)
    assert [row[2] for row in clips.listed("taught")] == ["archery", "bowling"]
    assert [row[1] for row in clips.listed("held")] == ["val_archery_a.mp4", "val_bowling_b.mp4"]


@pytest.mark.parametrize("kind", ["sound", "video"])
def test_a_turn_of_lessons_teaches_the_eye_s_part_and_reads_a_held_clip(tmp_path, kind):
    if kind == "video" and (shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None):
        pytest.skip("no ffmpeg here")
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    state = tmp_path / "state"
    clips = _sound_clips(state) if kind == "sound" else _video_clips(state, tmp_path)
    part, modality = ("sounds: esc50", "sound samples") if kind == "sound" else ("videos: kinetics_mini", "video")
    book = EyeBook(state, device="cpu")
    with turn(30.0):
        said = MediaLessons(state, clips, part, modality, "progress.json", as_web_tags=True).body(book)
    assert said["taught"] >= 1 and said["classes"] == 2
    assert said["held_checked"]["label"] in ("dog", "rain", "archery", "bowling")
    # Intention (BUILD_LOG 2463): held clips are read while the turn has time for one more, so one or more are
    # read and the share right is made of as many answers as the machine could give.
    # Intention (BUILD_LOG 2697): the door takes the dehydrated form only, and a lesson is the Eye's own look - the
    # clip's label is the Eye's concept, no flat part.
    assert said["held_read"] >= 1 and said["held_checked_this_turn"] >= 1 and part not in book.warp.parts
    assert book.warp.eye.named(f"{part}: {said['clips'][0]['label']}") in book.warp.eye.concepts.pairs
    assert said["held_read"] <= len(clips.held_apart(said["classes"]))
    assert (clips.home / "progress.json").is_file()


# Intention (BUILD_LOG 2472): THE FIRST CLIP OF A TURN IS NOT WHAT A CLIP COSTS. Measured on the live machine
# 2026-11-30: the first `learn` on the sound part took 184.6 s and the next 17.8 s; on the video part 36.0 s then
# 8.5 s - the first pays for the part being made ready in that child process. The old pace was a flat lifetime
# mean over every clip, first ones included (513 s for sound, 336 s for video), so a turn of ~700 s asked for
# half of itself to teach a clip that takes eighteen seconds, and taught exactly one. These tests hold the pace
# to the clips themselves.

def test_the_warm_up_is_measured_apart_from_the_clips():
    """Intention: a turn's first measurement is the warm-up's; only the clips after it make the clip pace."""
    from warp2.work.side.media_lessons import ClipTime
    progress = {}
    timing = ClipTime(progress, "seconds_per_clip")
    timing.measured(184.6, warming=True)
    timing.measured(17.8)
    timing.measured(18.2)
    assert progress["seconds_per_clip_warming"] == {"n": 1, "mean": 184.6}
    assert progress["seconds_per_clip"]["n"] == 2
    assert round(progress["seconds_per_clip"]["mean"], 1) == 18.0
    assert round(timing.pace(), 1) == 18.0


def test_this_turn_s_clips_are_the_pace_once_there_are_any():
    """Intention: the kept lifetime mean only stands in until this turn has measured a clip of its own."""
    from warp2.work.side.media_lessons import ClipTime
    progress = {"seconds_per_clip": {"n": 11, "mean": 513.2}}
    timing = ClipTime(progress, "seconds_per_clip")
    assert round(timing.pace(), 1) == 513.2
    timing.measured(17.8)
    assert round(timing.pace(), 1) == 17.8


def test_with_nothing_but_a_warm_up_the_warm_up_is_the_pace():
    """Intention: on the very first turn nothing else is known, so getting ready is what one more is held to."""
    from warp2.work.side.media_lessons import ClipTime
    progress = {}
    timing = ClipTime(progress, "seconds_per_clip")
    timing.measured(184.6, warming=True)
    assert round(timing.pace(), 1) == 184.6


def test_the_held_reads_have_a_pace_of_their_own():
    """Intention: a held clip is read, not taught, and the two paces never borrow each other's seconds."""
    from warp2.work.side.media_lessons import ClipTime
    progress = {}
    lessons, held = ClipTime(progress, "seconds_per_clip"), ClipTime(progress, "seconds_per_held")
    lessons.measured(184.6, warming=True)
    lessons.measured(17.8)
    held.measured(0.9, warming=True)
    held.measured(0.9)
    assert round(lessons.pace(), 1) == 17.8
    assert round(held.pace(), 1) == 0.9
    assert progress["seconds_per_clip"]["n"] == 1 and progress["seconds_per_held"]["n"] == 1


def test_a_turn_with_the_time_teaches_more_than_one_clip():
    """Intention (the whole point of 2471): a turn long against the pace teaches many clips, not one."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from warp2.work.side.media_lessons import ClipTime
    progress = {"seconds_per_clip": {"n": 1, "mean": 0.0}}
    with turn(30.0):
        timing = ClipTime(progress, "seconds_per_clip")
        taught = []
        while not taught or timing.one_more():
            timing.measured(0.0, warming=not taught)
            taught.append(1)
            if len(taught) > 3:
                break
    assert len(taught) > 1
