# WARP2/warp2/work/side/depth_lessons.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/depth_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_depth_lessons.py.
#  Uses      : warp2/work/side/step.py, warp2/work/side/picture_child.py (DepthInChild), warp2/ask/visual.py (VisualLearning:
#              the picture Eye, loaded the way every picture step
#              does; its depth pair written by WarpEye.save_depth), warp2/ask/depth_frames.py (HypersimFrames),
#              warp2/ask/thread.py (image_feed — what the Pictures tab shows),
#              projects/behemoth_eye/eye/depth_painter.py (through the warp's
#              `depth`), projects/behemoth_eye/pairs/pop_net.py (its growth turns,
#              read by GrowthTurns); numpy, PIL; (stdlib) json, time, pathlib, sys.
#  Description:
#    The Eye learning depth, on every turn this step is given: the next
#    exact Hypersim frames, each seen by the Eye at full size in full colour;
#    the depth action pair draws each one, then every pixel is corrected
#    toward the exact depth, weighted by its error (BUILD_LOG 666). How far
#    off each drawing was, before its lesson, is kept per frame. Every
#    PREVIEW_EVERY frames taught (and on its first turn), the Eye draws the
#    depth of the one frame kept apart, and the drawing goes to the Pictures
#    tab: the photo, the exact depth and the Eye's depth side by side, with
#    how far off it is in metres and how far a flat guess would be. What
#    was measured is kept in progress.json beside the frames.
#  User intention (Andrew, 2026-10-25): "just get it training on the
#    simplest things and making pictures I can see in the picture tab"; "have
#    the depth map as a action network pair"; "it should be just a matter of
#    matching values". BUILD_LOG 659.
# ============================================================================
"""The Eye learning depth from exact depth maps, its drawings shown in the Pictures tab."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np

from warp2.work.side.step import Step

# Intention: how long one turn teaches (frames are about 40 s each on the VM), and how often a drawing is shown.
TURN_SECONDS = 150.0
PREVIEW_EVERY = 10
# Intention (BUILD_LOG 675): untrained until its drawing is off by less than this share of a flat guess's error.
UNTRAINED_SHARE = 0.5
# Intention: a lesson's looks per level (the painter's `most`), so a full-size frame costs about the same as any other.
MOST_LOOKS = 256


def depth_in_metres(path) -> np.ndarray:
    """Intention: a Hypersim depth file (millimetres, 16-bit) in metres."""
    from PIL import Image
    with Image.open(path) as image:
        return np.asarray(image, dtype=np.float64) / 1000.0


class DepthPreview:
    """Intention: one picture for the Pictures tab — photo, exact depth, the Eye's depth — near light, far dark."""

    @staticmethod
    def grey(metres: np.ndarray, near: float, far: float) -> np.ndarray:
        """Intention: depth as grey on one scale for both maps (the exact map's own nearest and farthest)."""
        unit = (np.log(np.clip(metres, near, far)) - np.log(near)) / max(np.log(far) - np.log(near), 1e-9)
        return np.repeat(((1.0 - unit) * 255.0).astype(np.uint8)[..., None], 3, axis=2)

    def made(self, photo_path, exact: np.ndarray, drawn: np.ndarray, destination: Path) -> Path:
        """Intention: the three side by side, written as one PNG."""
        from PIL import Image
        with Image.open(photo_path) as image:
            photo = np.asarray(image.convert("RGB"))
        near, far = float(np.percentile(exact, 1)), float(np.percentile(exact, 99))
        joined = np.concatenate([photo, self.grey(exact, near, far), self.grey(drawn, near, far)], axis=1)
        destination.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(joined).save(destination)
        return destination


class WeightsSince:
    """Intention: how far the depth pair's weights moved since the last drawing of the frame kept apart.

    Intention (Muse-608, BUILD_LOG 673): with the gap to a flat guess, this
    shows whether a stuck gap is the pair (it did not change) or the
    lessons (it changed and still learned nothing). The weights at each
    drawing are kept beside progress.json, so the next drawing can compare.
    """

    def __init__(self, home: Path) -> None:
        """Intention: the file where weights at the last preview drawing are kept."""
        self.file = Path(home) / "weights_at_last_drawing.npy"

    @staticmethod
    def flat(network) -> np.ndarray:
        """Intention: every weight of the network, in one row of float32 numbers."""
        import torch
        with torch.no_grad():
            parts = [p.detach().float().reshape(-1).cpu() for p in network.model.parameters()]
        return torch.cat(parts).numpy() if parts else np.zeros(0, dtype=np.float32)

    def measured(self, network) -> dict:
        """Intention: weights moved (mean absolute change; None for a first drawing or when the size changed), steps trained, and the new weights kept."""
        now = self.flat(network)
        moved, resized = None, False
        try:
            before = np.load(self.file)
            if before.shape == now.shape:
                moved = round(float(np.abs(now - before).mean()), 6)
            else:
                resized = True
        except (OSError, ValueError):
            pass
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file, "wb") as out:
            np.save(out, now)
        return {"weights_moved": moved, "weights_resized": resized,
                "weights": int(now.size), "steps": int(getattr(network, "batches", 0))}


class GrowthTurns:
    """Intention: how many chances the depth pair has had to grow, and whether it grew, said beside the weights.

    Intention (Muse-609, BUILD_LOG 677): a pop network grows only at its
    turns (pairs/pop_net.py): edits after each batch from its second epoch
    on, and "grow where it helps" at the end of each epoch, every
    BATCHES_PER_EPOCH steps. So "nodes still 1" is read against how many
    growth turns it has had, not guessed after. Growth events are counted
    from the network's own events since it was loaded (they are not saved).
    """

    GROWN = ("add_node", "push_node")

    @staticmethod
    def per_epoch(network) -> int:
        """Intention: the network's own steps per epoch, read from the module that made it (0 when it says none)."""
        import sys
        module = sys.modules.get(type(network).__module__)
        return int(getattr(module, "BATCHES_PER_EPOCH", 0) or 0)

    def grown(self, network) -> int:
        """Intention: nodes the network grew since it was loaded — controller edits that add a node, and grown-where-it-helps."""
        count = 0
        for event in list(getattr(network, "events", []) or []):
            kind = event.get("type", "edit_applied")
            if kind == "edit_applied" and event.get("action") in self.GROWN:
                count += 1
            elif kind == "grown_where_it_helps":
                count += 1
        return count

    def measured(self, network) -> dict:
        """Intention: epoch, growth turns had, the step of the next one, whether growth could fire yet, and nodes grown since loaded."""
        steps, per = int(getattr(network, "batches", 0)), self.per_epoch(network)
        turns = steps // per if per > 0 else 0
        epoch = int(getattr(network, "epoch", 1))
        return {"epoch": epoch, "growth_turns": turns,
                "next_growth_turn_at_steps": (turns + 1) * per if per > 0 else None,
                "growth_could_fire": bool(turns > 0 or epoch > 1),
                "grown_since_loaded": self.grown(network)}


class DepthLessonsStep(Step):
    """Intention: teach the Eye's depth action pair exact frames; now and then show what it draws."""

    verb = "learn_depth"
    target = "eye:depth"
    produced = ("state:visual_learning",)
    learning = True

    def _progress_file(self) -> Path:
        """Intention: where the count of exact frames taught and the measured errors are kept."""
        return Path(self.shared.state) / "visual_learning" / "real_world" / "hypersim" / "progress.json"

    def _progress(self) -> dict:
        """Intention: the kept count and errors; a fresh start (nothing taught, nothing shown) when none is kept."""
        try:
            return json.loads(self._progress_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"taught": 0, "shown_at": -1, "errors": []}

    def untrained(self) -> bool:
        """Intention: still untrained while its last drawing of the frame kept apart is off by half a flat guess's error or more (or it has none yet).

        Intention (Andrew, 2026-10-26: "Set training as priaiorty if things
        are untrained"; BUILD_LOG 671): until then the depth lessons go before
        the machine's other work (turns.py `_untrained_first`).
        """
        shown = self._progress().get("errors") or []
        if not shown:
            return True
        last = shown[-1]
        # Intention (Andrew, 2026-10-26, "Yeah, that sounds good"; BUILD_LOG 675):
        # untrained until it is well past a flat guess — off by less than half of it.
        return float(last.get("off_m", 1e9)) >= UNTRAINED_SHARE * float(last.get("flat_guess_m", 0.0))

    def child(self):
        """The turn as a child process can run it: the root, the state and the time it has.

        Intention (Andrew, 2026-11-01, "if you see a problem fix it"): the depth lessons load the picture model and the
        Eye. Run in the runner, the 06:05 turn took it from 1.7 to 6.1 GB, and it kept it (measured 2026-11-01). In a
        child of its own (warp2/work/side/picture_child.py), as practice_centering and learn_true_image run, that
        memory ends with the child. A stand-in with no state, or WARP2_DEPTH_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP2_DEPTH_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.picture_child import DepthInChild
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        # Intention: the same time the turns would clock it with here (turns.py _turn_of), so moving it changes where
        # it runs, not how long it has.
        seconds = float(UNTRAINED_TURN_SECONDS) * float(getattr(self, "share", 1.0) or 1.0)
        return DepthInChild(self.shared.root, self.shared.state, seconds)

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye has the card and reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped (not saved: the child's save of the depth pair is the newer one)."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)

    def body(self) -> dict:
        """Intention: frames taught for this turn's time (at least one); a drawing shown when one is due; the depth pair saved."""
        from warp2.ask.depth_frames import HypersimFrames
        from warp2.ask.visual import VisualLearning
        learning = VisualLearning(self.shared.root, self.shared.state)
        model = learning._model()
        warp = getattr(model, "warp", None)
        if warp is None or getattr(warp, "depth", None) is None:
            return {"taught": 0, "why": "the picture model has no Eye with a depth action pair"}
        frames, progress = HypersimFrames(self.shared.state), self._progress()
        started, taught = time.monotonic(), []
        while not taught or time.monotonic() - started < TURN_SECONDS:
            photo, depth, name = frames.next()
            taken = warp.eye.heads.take("picture", *warp.eye.heads.readers["picture"].read(str(photo)))
            # Intention (Andrew, 2026-10-25: "per pixel correction weighted to
            # error ... continue to go through the set normally"; BUILD_LOG 666):
            # drawn first, then every pixel corrected by its error, once per frame.
            done = warp.depth.correct_depth(warp.eye, taken, depth_in_metres(depth), most=MOST_LOOKS)
            taught.append(name)
            progress["taught"] += 1
            # Intention: the drawing came before the lesson, so this is a frame it had not learned yet.
            progress.setdefault("before_lesson", []).append({"taught": progress["taught"], "off_m": done["off_m"]})
            progress["before_lesson"] = progress["before_lesson"][-500:]
        said = {"taught": len(taught), "frames": taught, "taught_in_all": progress["taught"]}
        # Intention: only the depth pair changed; it is written at once (warp_eye.py save_depth).
        warp.save_depth()
        if progress["shown_at"] < 0 or progress["taught"] - progress["shown_at"] >= PREVIEW_EVERY:
            said["shown"] = self._show(warp, frames, progress)
        file = self._progress_file()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(progress), encoding="utf-8")
        return said

    def _show(self, warp, frames, progress: dict) -> dict:
        """Intention: the frame kept apart drawn by the Eye, measured, and put in the Pictures tab."""
        from warp2.ask.thread import WARP, image_feed
        photo, depth, name = frames.held_apart()
        taken = warp.eye.heads.take("picture", *warp.eye.heads.readers["picture"].read(str(photo)))
        exact = depth_in_metres(depth)
        drawn = warp.depth.draw_depth(warp.eye, taken)
        off = round(float(np.abs(drawn - exact).mean()), 3)
        flat = round(float(np.abs(exact - exact.mean()).mean()), 3)
        where = Path(self.shared.state) / "visual_learning" / "depth_previews" / f"depth_{progress['taught']:06d}.png"
        DepthPreview().made(photo, exact, drawn, where)
        # Intention (Muse-604, Codex-153; BUILD_LOG 669): the gap to a flat guess
        # (below zero: the Eye beat flat) and which held-apart frame was drawn
        # are kept with each drawing, so the gap's slope can be read later.
        measured = {"taught": progress["taught"], "off_m": off, "flat_guess_m": flat,
                    "gap_m": round(off - flat, 3), "frame": str(name),
                    "nodes": int(warp.depth.pair.normal.nodes()), "image": str(where)}
        # Intention (Muse-608, BUILD_LOG 673): node count and whether the weights moved, in the same record as the gap.
        measured.update(WeightsSince(self._progress_file().parent).measured(warp.depth.pair.normal))
        # Intention (Muse-609, BUILD_LOG 677): whether growth could have fired yet, and whether it did, in the same record.
        measured.update(GrowthTurns().measured(warp.depth.pair.normal))
        # Intention (Muse-611, Codex-156; BUILD_LOG 682): explicit evaluator protocol,
        # dataset revision, input content hashes and scored checkpoint hash in the same record.
        photo_path = Path(photo) if photo else None
        depth_path = Path(depth) if depth else None
        checkpoint_path = Path(self.shared.state) / "models" / "eye" / "depth_action.pt"
        photo_sha = hashlib.sha256(photo_path.read_bytes()).hexdigest() if (photo_path and photo_path.is_file()) else None
        depth_sha = hashlib.sha256(depth_path.read_bytes()).hexdigest() if (depth_path and depth_path.is_file()) else None
        checkpoint_sha = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest() if (checkpoint_path and checkpoint_path.is_file()) else None
        # Intention: the loader resolves main without recording a commit; keep that
        # revision unknown rather than inventing provenance from a dataset label.
        from warp2.ask.depth_frames import DATASET
        measured.update({
            "evaluator_protocol": "hypersim_held_apart_mae_v1",
            "dataset_revision": None,
            "dataset_source": DATASET,
            "dataset_ref": "main",
            "photo_sha256": photo_sha,
            "depth_sha256": depth_sha,
            "checkpoint_sha256": checkpoint_sha,
        })
        progress["errors"].append(measured)
        progress["shown_at"] = progress["taught"]
        # Intention (Andrew, 2026-10-26: the pictures were not showing in the
        # Pictures tab; BUILD_LOG 675): the Pictures page's "Made" gallery reads
        # the image catalog, so each drawing goes there too, not only to the feed.
        from warp2.ask.media import record_image_catalog
        record_image_catalog(self.shared.state, {
            "id": where.stem, "subject": "depth", "image_path": str(where), "kind": "depth_preview",
            "taught": progress["taught"], "off_m": off, "flat_guess_m": flat, "time": time.time()})
        image_feed(self.shared.state).add(
            WARP, f"Depth after {progress['taught']} exact frames: photo | exact depth | the Eye's depth "
                  f"(near light, far dark). Off by {off} m on average; a flat guess is off by {flat} m.",
            image=str(where), subject="depth")
        return measured
