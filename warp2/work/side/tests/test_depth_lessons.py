# WARP3/warp2/work/side/tests/test_depth_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_depth_lessons.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/ask/depth_frames.py, warp2/work/side/depth_lessons.py,
#              warp2/ask/thread.py, projects/behemoth_eye/eye/warp_pictures.py;
#              numpy, PIL.
#  Description:
#    The exact frames are listed once, fetched one at a time, and the place
#    in the list is kept across a restart; one validation frame is kept
#    apart. The step teaches the Eye's depth pair, draws the frame kept
#    apart, puts the drawing (photo | exact | the Eye's) in the Pictures
#    tab's feed with how far off it is, and keeps what it measured.
#  User intention (Andrew, 2026-10-25): "just get it training on the
#    simplest things and making pictures I can see in the picture tab".
#    BUILD_LOG 659.
# ============================================================================
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.ask.depth_frames import HypersimFrames  # noqa: E402


def _png(array) -> bytes:
    out = io.BytesIO()
    Image.fromarray(array).save(out, format="PNG")
    return out.getvalue()


class FakeHub:
    """Intention: two train scenes of two frames and one validation scene, 24 x 32 pixels, red near and blue far."""

    def __init__(self):
        self.fetched = []

    def get(self, url):
        if url.endswith("/train"):
            return [{"type": "directory", "path": "train/ai_b"}, {"type": "directory", "path": "train/ai_a"}]
        if url.endswith("/val"):
            return [{"type": "directory", "path": "val/ai_v"}]
        names = ["rgb_cam_00_fr0000.png", "depth_plane_cam_00_fr0000.png",
                 "rgb_cam_00_fr0001.png", "depth_plane_cam_00_fr0001.png", "rgb_cam_00_fr0002.png"]
        return [{"type": "file", "path": f"x/{n}"} for n in names]

    def fetch(self, url):
        self.fetched.append(url)
        if "depth_plane" in url:
            mm = np.full((24, 32), 6000, dtype=np.uint16)
            mm[:, :16] = 1000
            return _png(mm)
        rgb = np.zeros((24, 32, 3), dtype=np.uint8)
        rgb[:, :16] = (220, 30, 30)
        rgb[:, 16:] = (30, 30, 220)
        return _png(rgb)


def test_frames_go_on_one_at_a_time_and_keep_their_place(tmp_path):
    """Intention: only frames with both a photo and its depth; the place survives a new reader (a restart)."""
    hub = FakeHub()
    frames = HypersimFrames(tmp_path, get=hub.get, fetch=hub.fetch)
    got = [frames.next()[2] for _ in range(2)]
    assert got == ["ai_a frame 0000", "ai_a frame 0001"]
    again = HypersimFrames(tmp_path, get=hub.get, fetch=hub.fetch)
    assert again.next()[2] == "ai_b frame 0000"
    photo, depth, name = again.held_apart()
    assert "val" in str(photo) and "never taught" in name and depth.is_file()


def test_the_step_teaches_draws_and_shows_the_depth_in_the_pictures_tab(tmp_path, monkeypatch):
    """Intention: a turn teaches frames, draws the frame kept apart, and the Pictures feed gets the picture."""
    from warp2.ask import depth_frames
    from warp2.ask.thread import image_feed
    from warp2.work.side import depth_lessons
    from behemoth_eye.eye.warp_pictures import EyePictures
    hub = FakeHub()
    monkeypatch.setattr(depth_frames.HypersimFrames, "__init__",
                        lambda self, state, get=None, fetch=None: HypersimFrames.__init__.__wrapped__(self, state, hub.get, hub.fetch)
                        if hasattr(HypersimFrames.__init__, "__wrapped__") else _init(self, state, hub))
    # (2026-11-04: no set turn time any more; with no turn clock open, one new frame is taught.)
    model = EyePictures(tmp_path / "state", device="cpu")
    saved = []

    class Learning:
        def __init__(self, root, state):
            pass

        def _model(self):
            return model

        def _checkpoint(self, m):
            saved.append(m)

    import warp2.ask.visual as visual
    monkeypatch.setattr(visual, "VisualLearning", Learning)
    step = depth_lessons.DepthLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state"))
    said = step.body()
    assert said["taught"] == 1, said
    # Intention (2026-11-22): the depth pair is kept only in the Eye's book since 2026-11-21 (no file), so it is
    # read back from there.
    from behemoth_eye.eye.held_small.door import read_home
    assert read_home(model.warp.home / "depth_action.pt") is not None, "the depth pair is written at once"
    shown = said["shown"]
    assert Path(shown["image"]).is_file()
    with Image.open(shown["image"]) as image:
        assert image.size == (3 * 32, 24)
    feed = image_feed(tmp_path / "state").recent(5)
    assert feed and feed[-1]["image"] == shown["image"] and feed[-1]["subject"] == "depth"
    from warp2.ask.media import list_created_images
    made = list_created_images(tmp_path / "state")
    assert made and made[0]["image_path"] == shown["image"] and made[0]["subject"] == "depth", "it shows in the Pictures page's Made gallery"
    kept = json.loads((tmp_path / "state" / "visual_learning" / "real_world" / "hypersim" / "progress.json").read_text())
    assert kept["taught"] == 1 and kept["errors"][-1]["off_m"] == shown["off_m"]
    # Intention (BUILD_LOG 669): the gap to a flat guess and the held-apart frame are kept.
    assert kept["errors"][-1]["gap_m"] == round(shown["off_m"] - shown["flat_guess_m"], 3)
    assert "never taught" in kept["errors"][-1]["frame"]
    assert kept["before_lesson"][-1]["taught"] == 1 and kept["before_lesson"][-1]["off_m"] > 0
    # Intention (Muse-608, BUILD_LOG 673): nodes and weight movement sit beside the gap.
    first = kept["errors"][-1]
    assert first["nodes"] >= 1 and first["weights"] > 0 and first["weights_moved"] is None
    # Intention (Muse-609, BUILD_LOG 677): growth turns had, and nodes grown, sit beside them.
    assert first["growth_turns"] == 0 and first["growth_could_fire"] is False and first["next_growth_turn_at_steps"] > 0
    assert first["grown_since_loaded"] >= 0
    # Intention (Muse-611, Codex-156; BUILD_LOG 682): explicit evaluator protocol and content hashes.
    assert first["evaluator_protocol"] == "hypersim_held_apart_mae_v1"
    # Intention: an unpinned main branch is a source ref, not a known dataset revision.
    assert first["dataset_revision"] is None
    assert first["dataset_source"] == "omrastogi/Hypersim-Processed"
    assert first["dataset_ref"] == "main"
    assert isinstance(first["photo_sha256"], str) and len(first["photo_sha256"]) == 64
    assert isinstance(first["depth_sha256"], str) and len(first["depth_sha256"]) == 64
    assert isinstance(first["checkpoint_sha256"], str) and len(first["checkpoint_sha256"]) == 64
    assert (tmp_path / "state" / "visual_learning" / "real_world" / "hypersim" / "weights_at_last_drawing.npy").is_file()


def _init(self, state, hub):
    """Intention: the reader with the fake hub (used by the step test)."""
    self.home = Path(state) / "visual_learning" / "real_world" / "hypersim"
    self.get, self.fetch = hub.get, hub.fetch
    self.place_file = self.home / "place.json"


def test_depth_is_untrained_until_it_draws_closer_than_a_flat_guess(tmp_path):
    """Intention (BUILD_LOG 671): no drawing yet, or one no closer than a flat guess, is untrained; closer is not."""
    from warp2.work.side import depth_lessons
    step = depth_lessons.DepthLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state"))
    assert step.untrained()
    file = step._progress_file()
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"taught": 3, "shown_at": 3, "errors": [{"off_m": 2.9, "flat_guess_m": 1.9}]}))
    assert step.untrained()
    # (BUILD_LOG 675, Andrew's OK: untrained until off by less than half a flat guess.)
    file.write_text(json.dumps({"taught": 13, "shown_at": 13, "errors": [{"off_m": 1.2, "flat_guess_m": 1.9}]}))
    assert step.untrained(), "better than flat but not by half is still untrained"
    file.write_text(json.dumps({"taught": 23, "shown_at": 23, "errors": [{"off_m": 0.9, "flat_guess_m": 1.9}]}))
    assert not step.untrained()


def test_weights_moved_is_measured_between_drawings(tmp_path):
    """Intention (Muse-608, BUILD_LOG 673): unchanged weights read 0, changed weights read above 0, a new size is said."""
    import torch
    from warp2.work.side.depth_lessons import WeightsSince

    class Net:
        def __init__(self, n):
            self.model, self.batches = torch.nn.Linear(n, 1), 7

    net, since = Net(3), WeightsSince(tmp_path)
    assert since.measured(net)["weights_moved"] is None
    assert since.measured(net)["weights_moved"] == 0.0
    with torch.no_grad():
        net.model.weight.add_(1.0)
    got = since.measured(net)
    assert got["weights_moved"] > 0 and got["steps"] == 7 and got["weights"] == 4
    assert since.measured(Net(5))["weights_resized"] is True


# Intention (Muse-609, BUILD_LOG 677): the module constant GrowthTurns reads, for the fake network below.
BATCHES_PER_EPOCH = 500


def test_growth_turns_say_whether_growth_could_fire(tmp_path):
    """Intention (Muse-609, BUILD_LOG 677): before the first epoch's end no growth turn; after it, one; grown nodes are counted."""
    from warp2.work.side.depth_lessons import GrowthTurns

    class Net:
        def __init__(self, batches, epoch, events=()):
            self.batches, self.epoch, self.events = batches, epoch, list(events)

    early = GrowthTurns().measured(Net(198, 1))
    assert early == {"epoch": 1, "growth_turns": 0, "next_growth_turn_at_steps": 500,
                     "growth_could_fire": False, "grown_since_loaded": 0}
    later = GrowthTurns().measured(Net(640, 2, [{"type": "edit_applied", "action": "add_node"},
                                               {"type": "grown_where_it_helps", "node": "1:0"},
                                               {"type": "edit_applied", "action": "remove_node"}]))
    assert later["growth_turns"] == 1 and later["next_growth_turn_at_steps"] == 1000
    assert later["growth_could_fire"] is True and later["grown_since_loaded"] == 2
