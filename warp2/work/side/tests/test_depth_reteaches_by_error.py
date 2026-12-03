# WARP3/warp2/work/side/tests/test_depth_reteaches_by_error.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_depth_reteaches_by_error.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py (ReplayPool,
#              FrameTime, HeldApartAverage, DepthLessonsStep),
#              warp2/ask/depth_frames.py (HypersimFrames),
#              projects/behemoth_eye/eye/turn_clock.py (turn); numpy, PIL.
#  Description:
#    The depth lessons go through the set in order, as before; every frame
#    taught is taught again, picked by how wrong it last was; a turn goes on
#    while its own clock leaves time for one more frame at the measured time a
#    frame takes (one frame with no clock); the drawing is measured on the
#    never-taught frames beside the named one too, and averaged.
#  User intention (Andrew):
#    2026-09-11: a mistake "goes into the training weighted to where it needs
#    to be". 2026-10-26: "any number must come from a calculable source".
#    2026-11-04: "Let's do all 3 and work from there."
# ============================================================================
from __future__ import annotations

import io
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.ask.depth_frames import HypersimFrames  # noqa: E402
from warp2.work.side.depth_lessons import (FrameTime, HeldApartAverage, ReplayPool,  # noqa: E402
                                           DepthLessonsStep)


def _png(array) -> bytes:
    """Intention: an image as PNG bytes."""
    out = io.BytesIO()
    Image.fromarray(array).save(out, format="PNG")
    return out.getvalue()


class Hub:
    """Intention: train scenes ai_a (3 frames) and ai_b (1 frame); validation scenes ai_v, ai_w, ai_x; 8 x 8 pixels."""

    FRAMES = {"ai_a": 3, "ai_b": 1, "ai_v": 1, "ai_w": 1, "ai_x": 1}

    def get(self, url):
        """Intention: the hub's tree listing for a split or a scene."""
        if url.endswith("/train"):
            return [{"type": "directory", "path": "train/ai_b"}, {"type": "directory", "path": "train/ai_a"}]
        if url.endswith("/val"):
            return [{"type": "directory", "path": f"val/{s}"} for s in ("ai_v", "ai_w", "ai_x")]
        scene = url.split("?")[0].rsplit("/", 1)[-1]
        names = []
        for i in range(self.FRAMES[scene]):
            names += [f"rgb_cam_00_fr{i:04d}.png", f"depth_plane_cam_00_fr{i:04d}.png"]
        return [{"type": "file", "path": f"x/{n}"} for n in names]

    def fetch(self, url):
        """Intention: a red-and-blue photo, or a depth of 1 m and 6 m halves."""
        if "depth_plane" in url:
            mm = np.full((8, 8), 6000, dtype=np.uint16)
            mm[:, :4] = 1000
            return _png(mm)
        rgb = np.zeros((8, 8, 3), dtype=np.uint8)
        rgb[:, :4] = (220, 30, 30)
        return _png(rgb)


def _frames(tmp_path):
    """Intention: the Hypersim reader over the fake hub."""
    hub = Hub()
    return HypersimFrames(tmp_path, get=hub.get, fetch=hub.fetch)


def test_a_frame_comes_back_by_how_wrong_it_was(tmp_path):
    """Intention: the frame drawn most wrong comes back most; a frame drawn exactly right never does."""
    for name in ("p", "d"):
        (tmp_path / name).write_bytes(b"x")
    progress = {"taught": 0}
    pool = ReplayPool(progress)
    pool.add("wrong", tmp_path / "p", tmp_path / "d", 9.0)
    pool.add("close", tmp_path / "p", tmp_path / "d", 1.0)
    pool.add("right", tmp_path / "p", tmp_path / "d", 0.0)
    rng = random.Random(0)
    picks = [pool.pick(rng)[0] for _ in range(1000)]
    assert picks.count("right") == 0
    assert picks.count("wrong") > 7 * picks.count("close")
    pool.taught_again("wrong", 0.5)
    assert progress["pool"]["wrong"] == {"photo": str(tmp_path / "p"), "depth": str(tmp_path / "d"),
                                         "off_m": 0.5, "times": 2}
    assert ReplayPool({}).pick(rng) is None


def test_a_turn_goes_on_while_its_clock_has_time_for_a_frame():
    """Intention: no clock — no more; a clock with less time than a frame takes — no more; with more — one more."""
    from projects.behemoth_eye.eye.turn_clock import turn
    progress = {}
    timing = FrameTime(progress)
    assert not timing.one_more()
    timing.measured(30.0)
    timing.measured(50.0)
    assert progress["seconds_per_frame"] == {"mean": 40.0, "count": 2}
    with turn(10.0):
        assert not timing.one_more()
    with turn(100.0):
        assert timing.one_more()


def test_the_drawing_is_averaged_over_the_never_taught_frames_beside_it(tmp_path):
    """Intention: the named frame and the three beside it are averaged; each beside frame is said."""
    frames = _frames(tmp_path)

    class Heads:
        readers = {"picture": SimpleNamespace(read=lambda path: (path, {}))}

        @staticmethod
        def take(kind, data, meta):
            return data

    warp = SimpleNamespace(eye=SimpleNamespace(heads=Heads()),
                           depth=SimpleNamespace(draw_depth=lambda eye, taken: np.full((8, 8), 3.5)))
    got = HeldApartAverage().measured(warp, frames, named_off=1.0, named_flat=2.5)
    # Exact is 1 m and 6 m halves: drawing 3.5 m everywhere is off 2.5 m; a flat guess (the mean, 3.5 m) is off 2.5 m.
    assert [b["frame"] for b in got["beside"]] == ["ai_w frame 0000 (never taught)", "ai_x frame 0000 (never taught)"]
    assert got["frames_measured"] == 3
    assert got["off_m_all"] == round((1.0 + 2.5 + 2.5) / 3, 3)
    assert got["flat_guess_m_all"] == 2.5


def test_the_turn_teaches_new_and_again_frames_in_turn(tmp_path, monkeypatch):
    """Intention: inside a turn with time: new (the set in order), again, new, again ..."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from warp2.ask import depth_frames
    import warp2.ask.visual as visual
    hub = Hub()
    real_init = HypersimFrames.__init__
    monkeypatch.setattr(depth_frames.HypersimFrames, "__init__",
                        lambda self, state, get=None, fetch=None: real_init(self, state, hub.get, hub.fetch))
    lessons = []
    step = DepthLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state"))
    calls = {"n": 0}

    def lesson(warp, photo, depth):
        calls["n"] += 1
        lessons.append(Path(photo).parent.name + "/" + Path(photo).name)
        if calls["n"] >= 9:
            raise StopIteration
        return 2.0, 0.0

    monkeypatch.setattr(step, "_lesson", lesson)
    monkeypatch.setattr(step, "_show", lambda warp, frames, progress: {})
    # Intention: (BUILD_LOG 2199) a stand-in Eye with the save() the turn calls after teaching, as the real WarpEye has.
    warp = SimpleNamespace(depth=object(), save_depth=lambda: None, save=lambda: None)

    class Learning:
        def __init__(self, root, state):
            pass

        def _model(self):
            return SimpleNamespace(warp=warp)

    monkeypatch.setattr(visual, "VisualLearning", Learning)
    try:
        with turn(3600.0):
            step.body()
    except StopIteration:
        pass
    # new ai_a 0, again, new ai_a 1, again, new ai_a 2, again, new ai_b 0, again, ... - the set in its own order
    news = [lessons[i] for i in (0, 2, 4, 6)]
    assert news == ["ai_a/rgb_cam_00_fr0000.png", "ai_a/rgb_cam_00_fr0001.png",
                    "ai_a/rgb_cam_00_fr0002.png", "ai_b/rgb_cam_00_fr0000.png"]
    assert all(lessons[i] in news[:(i + 1) // 2] for i in (1, 3, 5, 7)), "each again is a frame already taught"
    assert len(lessons) == 9


def test_with_no_clock_one_new_frame_is_taught(tmp_path, monkeypatch):
    """Intention: no turn open, no measure of the turn: one new frame, as before."""
    from warp2.ask import depth_frames
    import warp2.ask.visual as visual
    hub = Hub()
    real_init = HypersimFrames.__init__
    monkeypatch.setattr(depth_frames.HypersimFrames, "__init__",
                        lambda self, state, get=None, fetch=None: real_init(self, state, hub.get, hub.fetch))
    step = DepthLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state"))
    monkeypatch.setattr(step, "_lesson", lambda warp, photo, depth: (2.0, 1.0))
    monkeypatch.setattr(step, "_show", lambda warp, frames, progress: {})
    # Intention: (BUILD_LOG 2199) a stand-in Eye with the save() the turn calls after teaching, as the real WarpEye has.
    warp = SimpleNamespace(depth=object(), save_depth=lambda: None, save=lambda: None)

    class Learning:
        def __init__(self, root, state):
            pass

        def _model(self):
            return SimpleNamespace(warp=warp)

    monkeypatch.setattr(visual, "VisualLearning", Learning)
    said = step.body()
    assert said["taught"] == 1 and said["taught_again"] == 0
    kept = json.loads(step._progress_file().read_text())
    assert list(kept["pool"]) == ["ai_a frame 0000"] and kept["seconds_per_frame"]["count"] == 1
