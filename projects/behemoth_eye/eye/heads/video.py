# WARP3/projects/behemoth_eye/eye/heads/video.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/video.py
#  Used by   : heads/registry.py (Heads - the video head among the first heads), warp2/work/side/video_lessons.py
#              (through the Eye's heads), heads/tests/test_the_video_head.py.
#  Uses      : heads/shapes.py (Shape - 2-D in time), heads/metadata.py (Metadata, Origin); ffmpeg and ffprobe found
#              on the machine (shutil.which); numpy; (stdlib) json, shutil, subprocess; warp2/tags/media/clips.py
#              (small_clip - a clip read from the small form first, BUILD_LOG 2209), when the warp is beside it.
#  Description:
#    THE VIDEO HEAD. A video comes in as pictures through time: (3 colour channels, height, width, time) - the
#    "2-D in time" shape the Eye already has a retina for (heads/shapes.py) - so the Eye looks at the change
#    between frames as it looks at a picture's change across space. Frames are read at the clip's own size, one
#    for each second the clip lasts (the clip's own length decides how many), so a long clip is not held whole
#    in memory. The file is decoded by ffmpeg; its size and length are read by ffprobe. An array already decoded
#    comes in as it is (`take_frames`).
#  User intention (Andrew, 2026-11-23 10:57, "suere" - to: a video reader, frames read as pictures plus the
#    change between frames over time, and a step that teaches from it).
# ============================================================================
"""The video head: pictures through time."""
from __future__ import annotations

import json
import shutil
import subprocess

import numpy as np

from .metadata import Metadata, Origin
from .shapes import Shape


class VideoTools:
    """Intention: where this machine's ffmpeg and ffprobe are; an error that says so when they are not."""

    @staticmethod
    def find(name: str) -> str:
        """Intention: the program's path, or an error naming it."""
        found = shutil.which(name)
        if not found:
            raise RuntimeError(f"the video head needs {name} on this machine")
        return found


class VideoProbe:
    """Intention: a video file's frame size and length, read by ffprobe."""

    @staticmethod
    def of(path) -> dict:
        """Intention: {"width", "height", "seconds", "rate"} of the file's first video stream."""
        said = subprocess.run([VideoTools.find("ffprobe"), "-v", "error", "-select_streams", "v:0",
                               "-show_entries", "stream=width,height,avg_frame_rate:format=duration", "-of", "json",
                               str(path)], capture_output=True, check=True)
        got = json.loads(said.stdout.decode("utf-8") or "{}")
        stream = (got.get("streams") or [{}])[0]
        top, _, bottom = str(stream.get("avg_frame_rate", "0/1")).partition("/")
        rate = float(top or 0) / float(bottom or 1) if float(bottom or 1) else 0.0
        return {"width": int(stream["width"]), "height": int(stream["height"]),
                "seconds": float((got.get("format") or {}).get("duration") or 0.0), "rate": rate}


class VideoReader:
    """Video as (3, height, width, time), one frame for each second of the clip."""

    modality, shape = "video", Shape(2, True)

    def read(self, path, origin: Origin | None = None) -> tuple:
        """Intention (BUILD_LOG 2209; Andrew 2026-11-23: "warp2 has a system to make images dehydrated tags"): THE
        SMALL FORM FIRST - a clip kept small is read from the tensor book (its frames through time, the same values)
        with the record said beside it; its file is decoded only when it is not kept small yet, or changed since. With
        no warp beside the Eye (the import fails) the file is decoded as before."""
        try:
            from warp2.tags.media.clips import small_clip
            small = small_clip(path)
        except ImportError:  # fault: ok - the Eye stands alone without the warp; it decodes files then
            small = None
        if small is not None and small[1].modality == self.modality:
            if origin is not None:
                small[1].origin = origin
            return small
        return self.read_file(path, origin)

    def read_file(self, path, origin: Origin | None = None) -> tuple:
        """Intention: the clip's frames at its own size, a frame a second, decoded by ffmpeg; with its record. Asked
        for by name where the file is the point."""
        probe = VideoProbe.of(path)
        width, height = probe["width"], probe["height"]
        raw = subprocess.run([VideoTools.find("ffmpeg"), "-v", "error", "-i", str(path), "-vf", "fps=1",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        each = width * height * 3
        count = len(raw) // each
        if count == 0:
            raise ValueError(f"{path}: no frame could be read")
        frames = np.frombuffer(raw[:count * each], dtype=np.uint8).reshape(count, height, width, 3)
        return self.take_frames(frames, origin or Origin(source=str(path), how="captured"),
                                {"frames_per_second": 1.0, "clip_rate": probe["rate"]})

    def take_frames(self, frames, origin: Origin | None = None, rates: dict | None = None) -> tuple:
        """Intention: frames given as (time, height, width, 3) put in the head's shape, with their record."""
        data = np.ascontiguousarray(np.transpose(np.asarray(frames, dtype=np.uint8), (3, 1, 2, 0)))
        return data, Metadata(self.modality, self.shape.name(), list(data.shape), str(data.dtype),
                              rates=dict(rates or {}), units="frame", origin=origin or Origin())
