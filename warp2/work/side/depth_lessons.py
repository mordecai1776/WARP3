# WARP3/warp2/work/side/depth_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/depth_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_depth_lessons.py.
#  Uses      : warp2/work/side/step.py, warp2/work/side/picture_child.py (DepthInChild), warp2/ask/visual.py (VisualLearning:
#              the picture Eye, loaded the way every picture step
#              does; its depth pair written by WarpEye.save_depth; answer_a_photo teaches its depth action, and save),
#              warp2/ask/depth_frames.py (HypersimFrames),
#              warp2/ask/thread.py (image_feed — what the Pictures tab shows), warp2/work/side/depth_rounds.py (each
#              phase written as it goes),
#              projects/behemoth_eye/eye/depth_painter.py (through the warp's
#              `depth`), projects/behemoth_eye/pairs/pop_net.py (its growth turns,
#              read by GrowthTurns), projects/behemoth_eye/eye/turn_clock.py (current — the
#              turn this process is inside), warp2/work/side/true_image_lessons.py (BESIDE_FRAMES);
#              numpy, PIL; (stdlib) json, random, time, pathlib, sys.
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
#  BUILD_LOG 2198 (2026-11-23, Codex 569): a turn's receipt (said["eye"])
#    names the Eye's home, whether its actions were saved, and its answer
#    counts before and after the turn.
#  BUILD_LOG 3049 (2026-12-18, Muse 3953): each fresh look is kept in visual_learning/fresh_looks.jsonl and
#    counted as a pile (warp2/work/side/fresh_pile.py).
#  BUILD_LOG 2883 (2026-12-11, Codex 873 / Muse 3576): each phase (loaded, train, save_depth, save_actions, save,
#    shown) writes one line as it goes to state/visual_learning/depth_rounds.jsonl (warp2/work/side/depth_rounds.py).
#  BUILD_LOG (2026-11-04): the set is still gone through in order (his word,
#    2026-10-25); every frame taught joins a pool and is taught again, picked
#    by how wrong it last was (ReplayPool), between new ones; a turn goes on for as long as its own clock leaves time
#    for one more frame at the measured time a frame takes (FrameTime), not a
#    set 150 s; and the drawing is measured on the named frame and the
#    BESIDE_FRAMES other never-taught frames, averaged.
#  User intention (Andrew, 2026-10-25): "just get it training on the
#    simplest things and making pictures I can see in the picture tab"; "have
#    the depth map as a action network pair"; "it should be just a matter of
#    matching values". BUILD_LOG 659.
#    2026-09-11: a mistake "goes into the training weighted to where it needs
#    to be". 2026-10-26: no set numbers — "any number must come from a
#    calculable source". 2026-11-04: "Let's do all 3 and work from there."
# ============================================================================
"""The Eye learning depth from exact depth maps, its drawings shown in the Pictures tab."""
from __future__ import annotations

import hashlib
import json
import random
import time
from pathlib import Path

import numpy as np

from warp2.work.side.step import Step

# Intention: how often a drawing is shown (new frames taught between drawings). How long a turn teaches is no longer
# a number here: it is the turn's own clock and the measured time a frame takes (FrameTime).
PREVIEW_EVERY = 10
# Intention (BUILD_LOG 675): untrained until its drawing is off by less than this share of a flat guess's error.
UNTRAINED_SHARE = 0.5
# Intention: a lesson's looks per level (the painter's `most`), so a full-size frame costs about the same as any other.
MOST_LOOKS = 256


def _answer_counts(warp) -> dict:
    """Intention: a copy of the Eye's answer counts per action (times, same, did), taken at one moment, so a later
    change to the Eye does not change it (Codex 569; BUILD_LOG 2198)."""
    answers = getattr(warp, "answers", None) or {}
    return {name: dict(counts) for name, counts in answers.items() if isinstance(counts, dict)}


def depth_in_metres(path) -> np.ndarray:
    """Intention: a Hypersim depth file (millimetres, 16-bit) in metres."""
    from warp2.tags.media import pictures
    with pictures.open_picture(path) as image:   # BUILD_LOG 1591c: from its small form first
        return np.asarray(image, dtype=np.float64) / 1000.0



def _checkpoint_sha(path: Path):
    """Intention: (2026-11-22) the hash of the depth pair the lesson was measured with. Since 2026-11-21 the pair
    is kept only in the Eye's book (no file), so it is read from there and hashed as torch would save it; an older
    file is hashed as it is. None when the pair is not kept at all."""
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    import io
    import torch
    from projects.behemoth_eye.eye.held_small.door import read_home
    kept = read_home(path)
    if kept is None:
        return None
    buffer = io.BytesIO()
    torch.save(kept, buffer)
    return hashlib.sha256(buffer.getvalue()).hexdigest()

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

        from warp2.tags.media import pictures
        with pictures.open_picture(photo_path) as image:   # BUILD_LOG 1586: from its small form first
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


def take_photo(warp, photo):
    """Intention: (BUILD_LOG 2845) read a photo through the Eye's door — as exact lossless `picture changes` bytes
    when the Eye is dehydrated-only (Andrew 2026-12-08: universal dehydration input), or as raw picture arrays on
    a legacy Eye."""
    arr, meta = warp.eye.heads.readers["picture"].read(str(photo))
    if getattr(warp, "dehydrated_only", False):
        from projects.behemoth_eye.eye.heads.picture_changes_reader import PICTURE_CHANGES
        from projects.behemoth_eye.eye.made_of.picture_changes import PictureForm
        hwc = np.moveaxis(np.asarray(arr), 0, -1) if np.asarray(arr).ndim == 3 else np.asarray(arr)
        form = PictureForm.write(hwc)
        return warp.eye.heads.take(PICTURE_CHANGES, *warp.eye.heads.readers[PICTURE_CHANGES].read(form))
    return warp.eye.heads.take("picture", arr, meta)


class DepthShape:
    """Intention: (Muse 3948, BUILD_LOG 3047): two numbers from the same two depth maps, kept beside each room's gap.

    signed_m is the mean drawn depth minus the mean true depth, sign kept (below zero: drawn too near).
    spread_ratio is the drawn map's spread over the true map's spread, each the mean distance from its own mean
    depth (the same measure as the flat guess). Fitting toward a middle depth shows as signs split by room depth
    with the ratio under 1; depth learning shows as signs near zero and the ratio rising toward 1.
    """

    @staticmethod
    def of(drawn: np.ndarray, exact: np.ndarray) -> dict:
        """Intention: {signed_m, spread_ratio}; the ratio is None for a room with no true spread."""
        true_spread = float(np.abs(exact - exact.mean()).mean())
        drawn_spread = float(np.abs(drawn - drawn.mean()).mean())
        return {"signed_m": round(float(drawn.mean() - exact.mean()), 3),
                "spread_ratio": round(drawn_spread / true_spread, 3) if true_spread > 0 else None}


class HeldApartAverage:
    """Intention: the depth drawing measured on the named never-taught frame AND the never-taught frames beside it.

    Intention (2026-11-04): the gap to a flat guess was read off one frame
    and jumped about. The frames beside it are the same fixed set the
    true-image lessons measure (HypersimFrames.held_apart_beside,
    BESIDE_FRAMES, BUILD_LOG 746), each the first frame of another
    validation scene, so the average covers several rooms. A frame that could
    not be had is said, not counted.
    """

    def measured(self, warp, frames, named_off: float, named_flat: float, named_frame: str = "",
                 named_shape: dict | None = None) -> dict:
        """Intention: each frame beside, and the average off and flat over the named one and those had."""
        from warp2.work.side.true_image_lessons import BESIDE_FRAMES
        offs, flats, beside = [float(named_off)], [float(named_flat)], []
        rows = frames.held_apart_beside(BESIDE_FRAMES)
        for photo, depth, name in rows:
            if photo is None:
                beside.append({"frame": str(name), "had": False, "read": False, "why": "not had"})
                continue
            # Intention (Muse 3944, BUILD_LOG 3043): a held frame whose form fails the size check stays in the set,
            # listed as not read with the reason, every turn - never dropped, so the set's count does not move.
            from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw
            try:
                taken = take_photo(warp, photo)
            except NotSmallerThanRaw as refused:
                beside.append({"frame": str(name), "had": True, "read": False, "why": f"size check: {refused}"})
                continue
            exact = depth_in_metres(depth)
            drawn = warp.depth.draw_depth(warp.eye, taken)
            off = round(float(np.abs(drawn - exact).mean()), 3)
            flat = round(float(np.abs(exact - exact.mean()).mean()), 3)
            offs.append(off)
            flats.append(flat)
            # Intention (Muse 3948, BUILD_LOG 3047): the signed mean gap and the spread ratio beside the gap.
            beside.append({"frame": str(name), "had": True, "read": True, "off_m": off, "flat_guess_m": flat,
                           "gap_m": round(off - flat, 3), **DepthShape.of(drawn, exact)})
        off_all, flat_all = round(float(np.mean(offs)), 3), round(float(np.mean(flats)), 3)
        # Intention (Muse 3944): the face says frames in the set, read, and not read with why; the averages are over
        # the frames read only, and say so.
        not_read = [{"frame": b["frame"], "why": b["why"]} for b in beside if not b["read"]]
        # Intention (Muse 3946, BUILD_LOG 3046): each room's gap on the face, against that room's own flat guess,
        # the named frame first - four gaps show what one average hides (one room better while three get worse).
        named = {"frame": str(named_frame) or "the named frame", "had": True, "read": True,
                 "off_m": round(float(named_off), 3), "flat_guess_m": round(float(named_flat), 3),
                 "gap_m": round(float(named_off) - float(named_flat), 3),
                 **(named_shape or {"signed_m": None, "spread_ratio": None})}
        return {"per_frame": [named] + beside,
                "flat_is": "each room's own: the mean distance from that room's own mean depth; "
                           "flat_guess_m_all is the mean of the read rooms' own flats",
                "shape_is": "signed_m: mean drawn depth minus mean true depth, metres, sign kept (below zero: drawn "
                            "too near); spread_ratio: drawn spread over true spread, each measured like the flat",
                "beside": beside, "frames_measured": len(offs), "frames_in_set": 1 + len(rows),
                "frames_read": len(offs), "frames_not_read": not_read, "averaged_over": "the frames read only",
                "off_m_all": off_all, "flat_guess_m_all": flat_all, "gap_m_all": round(off_all - flat_all, 3)}


class FreshHeldRoom:
    """Intention: (Muse 3950, BUILD_LOG 3048): the four held rooms are the same rooms every turn, so turns are looks
    at one set, not new samples. One more never-taught validation room, a different one each turn, is drawn and
    measured the same way (off, flat, gap, signed_m, spread_ratio) and kept apart under "fresh_look" - it is never
    taught and never counted in the held set's averages, so the old line keeps going unchanged.
    """

    def measured(self, warp, frames, turn: int) -> dict:
        """Intention: the fresh room's row, or read false with why."""
        from warp2.work.side.true_image_lessons import BESIDE_FRAMES
        if not hasattr(frames, "held_apart_fresh"):
            return {"read": False, "why": "these frames offer no fresh held room"}
        photo, depth, name = frames.held_apart_fresh(BESIDE_FRAMES, int(turn))
        if photo is None:
            return {"frame": str(name), "read": False, "why": str(name)}
        from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw
        try:
            taken = take_photo(warp, photo)
        except NotSmallerThanRaw as refused:
            return {"frame": str(name), "read": False, "why": f"size check: {refused}"}
        exact = depth_in_metres(depth)
        drawn = warp.depth.draw_depth(warp.eye, taken)
        off = round(float(np.abs(drawn - exact).mean()), 3)
        flat = round(float(np.abs(exact - exact.mean()).mean()), 3)
        # Intention (Muse 3955, BUILD_LOG 3050): the room's true mean depth kept whole, so the pile can be split
        # into deep and shallow rooms and re-cut later from the file alone.
        return {"frame": str(name), "read": True, "off_m": off, "flat_guess_m": flat, "gap_m": round(off - flat, 3),
                "true_mean_m": round(float(exact.mean()), 3),
                **DepthShape.of(drawn, exact), "is": "a different never-taught room each turn; not in the averages"}


class ReplayPool:
    """Intention: every frame taught, kept with how wrong the Eye last drew it, and taught again picked by that.

    Intention (Andrew, 2026-09-11: a mistake "goes into the training weighted
    to where it needs to be"): each frame was taught once and never again. A
    frame comes back with a chance in proportion to its last error in metres
    (the painter's own "off_m", measured before each lesson), so the frames it
    is most wrong on come back most, and one it now draws right almost never.
    The pool lives in progress.json ("pool": name -> photo, depth, off_m, times).
    """

    def __init__(self, progress: dict) -> None:
        """Intention: the pool inside the kept progress (made empty the first time)."""
        self.pool = progress.setdefault("pool", {})

    def add(self, name: str, photo, depth, off_m: float) -> None:
        """Intention: a frame just taught, with how wrong it was before that lesson."""
        self.pool[str(name)] = {"photo": str(photo), "depth": str(depth), "off_m": float(off_m), "times": 1}

    def taught_again(self, name: str, off_m: float) -> None:
        """Intention: a frame taught again — its error now is the one the next pick weighs."""
        kept = self.pool[str(name)]
        kept["off_m"], kept["times"] = float(off_m), int(kept.get("times", 1)) + 1

    def pick(self, rng: random.Random):
        """Intention: (name, photo path, depth path) drawn with a chance in proportion to each frame's last error, or
        None when the pool is empty or every frame is drawn exactly right."""
        # Intention (BUILD_LOG 1594c): a frame is in the pool while its pictures are there - file or small form.
        from warp2.tags.media import pictures
        names = [n for n, kept in self.pool.items()
                 if float(kept.get("off_m", 0.0)) > 0.0 and pictures.is_there(kept["photo"]) and pictures.is_there(kept["depth"])]
        if not names:
            return None
        name = rng.choices(names, weights=[float(self.pool[n]["off_m"]) for n in names], k=1)[0]
        return name, Path(self.pool[name]["photo"]), Path(self.pool[name]["depth"])


class FrameTime:
    """Intention: whether this turn has time for one more frame, from its own clock and the measured time a frame takes.

    Intention (Andrew, 2026-10-26: no set numbers): a turn taught for a set
    150 s, while a frame takes 2-3 minutes, so a turn of 4-7 minutes taught
    two. Now the turn's own clock (the one the step's door or its child
    opened) is read, and one more frame is started while the time left is at
    least the average a frame has taken (kept in progress.json as
    "seconds_per_frame"). With no clock open there is no measure of the turn,
    so only the first frame is taught, as before.
    """

    def __init__(self, progress: dict) -> None:
        """Intention: the measured average, kept in progress (none yet the first time)."""
        self.progress = progress

    def measured(self, seconds: float) -> None:
        """Intention: one frame's time folded into the running average."""
        kept = self.progress.setdefault("seconds_per_frame", {"mean": 0.0, "count": 0})
        count = int(kept["count"]) + 1
        kept["mean"] = float(kept["mean"]) + (float(seconds) - float(kept["mean"])) / count
        kept["count"] = count

    def one_more(self) -> bool:
        """Intention: True while the turn's time left covers one more frame at the average a frame has taken."""
        from projects.behemoth_eye.eye.turn_clock import current
        clock = current()
        left = clock.left() if clock is not None else None
        if left is None or clock.over():
            return False
        return left >= float((self.progress.get("seconds_per_frame") or {}).get("mean", 0.0))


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
        """Intention: the kept count and errors; a fresh start (nothing taught, nothing shown) only when there is no
        file - an unreadable one stops the step (warp2/record/kept_file.py)."""
        from warp2.record.kept_file import read_kept
        return read_kept(self._progress_file(), lambda: {"taught": 0, "shown_at": -1, "errors": []})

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
        # Intention (2026-11-04): read on the average over every never-taught frame drawn, when there is one.
        off = last.get("off_m_all", last.get("off_m", 1e9))
        flat = last.get("flat_guess_m_all", last.get("flat_guess_m", 0.0))
        return float(off) >= UNTRAINED_SHARE * float(flat)

    def child(self):
        """The turn as a child process can run it: the root, the state and the time it has.

        Intention: (Andrew, 2026-11-01, "if you see a problem fix it") the depth lessons load the picture model and the
        Eye. Run in the runner, the 06:05 turn took it from 1.7 to 6.1 GB, and it kept it (measured 2026-11-01). In a
        child of its own (warp2/work/side/picture_child.py), as practice_centering and learn_true_image run, that
        memory ends with the child. A stand-in with no state, or WARP3_DEPTH_INLINE=1, runs it here instead.
        """
        import os
        if os.environ.get("WARP3_DEPTH_INLINE") == "1" or getattr(self.shared, "state", None) is None:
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

    def _lesson(self, warp, photo, depth) -> tuple:
        """Intention: one frame drawn, then every pixel corrected by its error; (how far off the drawing was, seconds).

        Intention (Andrew, 2026-10-25: "per pixel correction weighted to
        error"; BUILD_LOG 666): the drawing comes before the lesson, so its
        error is how wrong the Eye was on this frame before being taught it.
        """
        began = time.monotonic()
        taken = take_photo(warp, photo)
        exact = depth_in_metres(depth)
        # Intention (BUILD_LOG 2883; Codex 873): this frame's own picture bytes, for the phase line after the lesson.
        from warp2.work.side.depth_rounds import frame_bytes
        self._frame_bytes = frame_bytes(taken, exact)
        done = warp.depth.correct_depth(warp.eye, taken, exact, most=MOST_LOOKS)
        # Intention (Andrew 2026-11-22 16:50: "we need to get the action side fixed"): the WARP made an exact depth map
        # of this photo, so the Eye's depth action is answered and taught that doing it was right here - before, it
        # was only ever taught rest and could never learn when to act.
        warp.answer_a_photo(taken, "depth")
        return float(done["off_m"]), time.monotonic() - began

    def body(self) -> dict:
        """Intention: new frames, the set gone through in order, with frames already taught taught again between them
        (picked by how wrong they were), for as long as the turn's clock leaves time for a frame (at least one new
        one); a drawing shown when one is due; the depth pair saved."""
        from warp2.ask.depth_frames import HypersimFrames
        from warp2.ask.visual import VisualLearning
        learning = VisualLearning(self.shared.root, self.shared.state)
        model = learning._model()
        warp = getattr(model, "warp", None)
        if warp is None or getattr(warp, "depth", None) is None:
            return {"taught": 0, "why": "the picture model has no Eye with a depth action pair"}
        frames, progress = HypersimFrames(self.shared.state), self._progress()
        # Intention (Codex 569; BUILD_LOG 2198): the Eye's answer counts as the turn found them, so the receipt can
        # tell what this turn's depth lessons added from what was already there.
        answers_before = _answer_counts(warp)
        # Intention (BUILD_LOG 2883; Codex 873 / Muse 3576): each phase written as it goes - nodes, tables, frame
        # bytes, memory and peak - so a child that dies still leaves the phase it reached.
        from warp2.work.side.depth_rounds import DepthRoundFiling
        filing, self._frame_bytes = DepthRoundFiling(self.shared.state, int(progress.get("taught", 0))), 0
        filing.phase("loaded", warp)
        pool, timing = ReplayPool(progress), FrameTime(progress)
        rng = random.Random(int(progress["taught"]) + int(progress.get("replayed", 0)))
        taught, again, new_turn, ran_out = [], [], True, False
        while not (taught or again) or timing.one_more():
            # Intention: new and taught-again frames take turns; when no new frame is left, every turn is a replay.
            picked = None if (new_turn and not ran_out) else pool.pick(rng)
            if picked is None and not ran_out:
                try:
                    # Intention (Andrew, 2026-10-25: "continue to go through the set normally"): new frames in order.
                    photo, depth, name = frames.next()
                except Exception as nothing:  # noqa: BLE001 - said below; a frame that cannot be got is none
                    ran_out = True
                    if taught or again:
                        continue
                    # Intention (BUILD_LOG 2431, widened in 2432): WITH NOTHING AT ALL TO LEARN THE STEP SAYS SO.
                    # It used to raise, which makes the turn a failure and grows the step's failure streak - for a
                    # machine that simply has no depth frames yet, or cannot reach the set's home to list them,
                    # neither of which is a fault of the step. Measured 2026-11-29: the frames are listed from the
                    # set's home on the web, so a machine kept offline (and every test) raised URLError here, not
                    # the LookupError this first caught - this is one of four steps the test that exists to run
                    # every step could never run.
                    from warp2.record.swallowed import noted
                    noted("warp2/work/side/depth_lessons.py:frames.next", nothing)
                    return {"taught": 0, "replayed": 0, "why": f"no depth frame could be got: {nothing}"}
                off_m, seconds = self._lesson(warp, photo, depth)
                filing.phase("train", warp, self._frame_bytes)
                taught.append(name)
                progress["taught"] += 1
                pool.add(name, photo, depth, off_m)
                # Intention: the drawing came before the lesson, so this is a frame it had not learned yet.
                progress.setdefault("before_lesson", []).append({"taught": progress["taught"], "off_m": off_m,
                                                                 "frame": name})
                progress["before_lesson"] = progress["before_lesson"][-500:]
            elif picked is not None:
                name, photo, depth = picked
                off_m, seconds = self._lesson(warp, photo, depth)
                filing.phase("train_again", warp, self._frame_bytes)
                pool.taught_again(name, off_m)
                again.append(name)
                progress["replayed"] = int(progress.get("replayed", 0)) + 1
            else:
                break
            timing.measured(seconds)
            new_turn = not new_turn
        said = {"taught": len(taught), "frames": taught, "taught_in_all": progress["taught"],
                "taught_again": len(again), "again": again,
                "seconds_per_frame": round(float(progress["seconds_per_frame"]["mean"]), 1)}
        # Intention: the depth pair is written at once (warp_eye.py save_depth); since 2026-11-22 each frame also
        # taught the Eye's actions (answer_a_photo), which live with the Eye's own parts, so the Eye is saved too -
        # when its save is due, else when this process ends (WarpEye.save holds it back until then).
        warp.save_depth()
        filing.phase("save_depth", warp)
        # Intention (Muse 2200; BUILD_LOG 2195): the actions taught by answer_a_photo, and their answers, written now
        # alone - the paced save below is held back and this child ends without writing it.
        actions_saved = False
        if (taught or again) and hasattr(warp, "save_actions"):
            actions_saved = bool(warp.save_actions())
            filing.phase("save_actions", warp)
        # Intention (Codex 569; BUILD_LOG 2198): the receipt names the Eye's home this turn wrote to and its answer
        # counts before and after, so depth persistence is seen apart from the draw counter.
        said["eye"] = {"home": str(getattr(warp, "home", None)), "actions_saved": actions_saved,
                       "answers_before": answers_before, "answers_after": _answer_counts(warp)}
        if taught:
            warp.save()
            filing.phase("save", warp)
        if progress["shown_at"] < 0 or progress["taught"] - progress["shown_at"] >= PREVIEW_EVERY:
            said["shown"] = self._show(warp, frames, progress)
            filing.phase("shown", warp)
        from warp2.record.kept_file import write_kept
        write_kept(self._progress_file(), progress)
        return said

    def _show(self, warp, frames, progress: dict) -> dict:
        """Intention: the frame kept apart drawn by the Eye, measured, and put in the Pictures tab."""
        from warp2.ask.thread import WARP, image_feed
        photo, depth, name = frames.held_apart()
        taken = take_photo(warp, photo)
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
        # Intention (2026-11-04): one frame made the number jump about (1.3 m, 0.5 m, 1.2 m apart in a row), so the
        # same never-taught frames the true-image lessons measure beside it are drawn too, and the average is kept.
        measured.update(HeldApartAverage().measured(warp, frames, off, flat, named_frame=str(name),
                                                     named_shape=DepthShape.of(drawn, exact)))
        # Intention (Muse 3950, BUILD_LOG 3048): one fresh never-taught room per drawing shown, kept apart.
        measured["fresh_look"] = FreshHeldRoom().measured(warp, frames, len(progress.get("errors", [])))
        # Intention (Muse 3953, BUILD_LOG 3049): every fresh look kept in order with its scene, counted as a pile.
        from warp2.work.side.fresh_pile import FreshPile
        measured["fresh_pile"] = FreshPile(Path(self.shared.state) / "visual_learning").added(
            measured["fresh_look"], progress["taught"])
        # Intention (Muse-608, BUILD_LOG 673): node count and whether the weights moved, in the same record as the gap.
        measured.update(WeightsSince(self._progress_file().parent).measured(warp.depth.pair.normal))
        # Intention (Muse-609, BUILD_LOG 677): whether growth could have fired yet, and whether it did, in the same record.
        measured.update(GrowthTurns().measured(warp.depth.pair.normal))
        # Intention (Muse-611, Codex-156; BUILD_LOG 682): explicit evaluator protocol,
        # dataset revision, input content hashes and scored checkpoint hash in the same record.
        photo_path = Path(photo) if photo else None
        depth_path = Path(depth) if depth else None
        checkpoint_path = Path(self.shared.state) / "models" / "eye" / "depth_action.pt"
        # Intention (BUILD_LOG 1594c): the files' own bytes, from the file or from the small form's packed bytes.
        from warp2.tags.media import pictures
        photo_raw = pictures.bytes_of(photo_path) if photo_path else None
        depth_raw = pictures.bytes_of(depth_path) if depth_path else None
        photo_sha = hashlib.sha256(photo_raw).hexdigest() if photo_raw is not None else None
        depth_sha = hashlib.sha256(depth_raw).hexdigest() if depth_raw is not None else None
        checkpoint_sha = _checkpoint_sha(checkpoint_path)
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
                  f"(near light, far dark). Off by {off} m on average; a flat guess is off by {flat} m. "
                  f"Over {measured['frames_measured']} never-taught frames: off by {measured['off_m_all']} m, "
                  f"a flat guess {measured['flat_guess_m_all']} m.",
            image=str(where), subject="depth")
        return measured
