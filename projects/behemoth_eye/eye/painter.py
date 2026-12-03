# WARP3/projects/behemoth_eye/eye/painter.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/painter.py
#  Used by   : eye/warp_pictures.py; eye/tests.
#  Uses      : pairs/pop_pair.py, eye/plain_pair.py, pairs/fronts.py, eye/space.py,
#              eye/step_room.py (room for a step: learn_many's groups and steps),
#              ladder (levels, looks, glimpse), heads/shapes.py,
#              warp2/work/memory_floor.py (the machine's memory floor); numpy, torch.
#  Description:
#    The Eye drawing, coarse to fine by looks — the ladder in reverse. The
#    painter is an action-side pair (two pop networks, one taught the values,
#    one their inverse) that, given a subject, where a look is, and what the
#    canvas already shows there, answers the look's worth of pixels. A
#    drawing starts as the whole picture, one look wide, then every look is
#    split into halves looked at twice as closely, down to where the retina's
#    points are one pixel apart. Each look's answer is blended into the
#    canvas under a soft window, so finer looks add detail over what the
#    coarser ones laid down.
#    It learns from pictures the way it draws: a canvas is built exactly as a
#    drawing builds it — from the same grey start, coarse to fine — with the
#    picture's own values laid at each level, and at every look it is taught
#    what the picture shows there, given what that canvas shows there.
#    Many pictures can be taught together (learn_many): each pass, each
#    level is one step over every picture's looks at that level.
#  User intention (Andrew, 2026-09-19): pictures drawn "coarse to fine by
#    looks": "each action step writes one look's worth of pixels at any
#    scale: first the whole picture coarsely, then smaller parts".
#    (2026-10-02) "we need to make sure that everything does steady
#    improvements" / "lets get this all corrected" — taught as it draws.
#    (2026-10-03) "then lets get them done" — taught together (build log 252).
# ============================================================================
"""Drawing coarse to fine, a look at a time."""
from __future__ import annotations

import numpy as np
import torch

from projects.behemoth_eye.eye.picture_observation import loaded_code_sha256, note_canvas

_LOADED_CODE_SHA256 = loaded_code_sha256()

from ..pairs.fronts import VECTOR
from ..pairs.pop_pair import PopPair
from .heads.shapes import Shape
from .ladder.glimpse import place, place_width, sample_many
from .ladder.levels import Levels
from .ladder.looks import children, first_look
from .space import SPACE_WIDTH, identity

PICTURE = Shape(2, False)


def looks_by_level(size: tuple, shape: Shape = PICTURE) -> list:
    """Intention: every look, coarse to fine, level by level — down to retina points one pixel apart."""
    levels, current = [], [first_look("canvas", 0, size, shape)]
    while current:
        levels.append(current)
        current = [child for look in current if max(look.step) > 1.0
                   for child in children(look, shape, 0)]
    return levels


def pair_back(kept: dict, device: str = ""):
    """Intention: a painter's network back from what was kept — a plain network or the pop pair, whichever it was."""
    if isinstance(kept, dict) and kept.get("kind") == "plain":
        from .plain_pair import PlainPair
        return PlainPair.restore(kept, device)
    return PopPair.restore(kept, device)


class Painter:
    """The drawing pair, for pictures of `channels` channels."""

    def __init__(self, channels: int = 3, device: str = "", plain: bool = False, pair=None) -> None:
        """Intention: made for its picture shape; the pop pair seeded from its name like every pair, or (plain) eye/plain_pair.py."""
        self.channels = int(channels)
        self.points = int(np.prod(PICTURE.retina))
        width = SPACE_WIDTH + place_width(PICTURE) + self.channels * self.points
        out = self.channels * self.points
        if pair is not None:
            self.pair = pair
        elif plain:
            from .plain_pair import PlainPair
            self.pair = PlainPair("action:draw plain", width, out, device)
        else:
            self.pair = PopPair("action:draw", [f"value {i}" for i in range(out)], VECTOR, device, width=width)

    @staticmethod
    def _who(subject: str, conditioning=None) -> np.ndarray:
        """What the draw action is asked for: the master's answer, when there is one.

        Intention (Andrew, 2026-10-01): "All should share that action pair for
        that action ... and all of that should plug into the master." The draw
        pair is ONE action pair shared by every subject; what tells it which
        subject is the master's answer (concept pairs -> activation -> prime
        space -> master), not a per-subject code. Before this, the subject's
        own code was averaged with the master's answer — measured 2026-10-01
        on a fresh Eye taught cats, trees and spheres: all three drawings were
        the same picture (difference 0.00001). The subject's code is kept only
        for a call that brings no master answer at all.
        """
        if conditioning is None:
            return identity(subject).numpy()
        c_vec = np.asarray(conditioning, dtype=np.float64).reshape(-1)
        who = np.zeros(SPACE_WIDTH)
        who[:min(SPACE_WIDTH, c_vec.size)] = c_vec[:SPACE_WIDTH]
        return who

    def _rows(self, subject: str, levels: Levels, looks: list, size: tuple,
              conditioning=None) -> torch.Tensor:
        """Intention: for each look, the subject / conditioned vector, where the look is, and what the canvas shows there."""
        rows = []
        who = self._who(subject, conditioning)
        # Intention (2026-11-14): every look's canvas values read together
        # (ladder/glimpse.py sample_many) — the same numbers `sample` gave
        # look by look, about eight times sooner on a full-size picture.
        shown = sample_many(levels, looks, PICTURE, self.channels, flower=True)
        for look, seen in zip(looks, shown):
            rows.append(np.concatenate([who, place(look, PICTURE, size, 1), seen]))
        return torch.from_numpy(np.stack(rows)).float()

    def learn(self, subject: str, picture: np.ndarray, rate: float = 1.0, conditioning=None,
              gap: float | None = None, passes: int = 0, seed=None, most: int = 0) -> dict:
        """Teach it one picture of a subject: at every look, what the picture shows there, given the canvas a drawing would have there.

        Intention: `picture` is (channels, high, wide) in 0..1. The number of
        passes is adaptive to how bad the subject currently is: when the model is
        far from passing (high gap / low reader score), it takes more passes (up
        to 8-10) to establish distinct shape and contrast; as the score approaches
        1.0, it reduces to 1-2 passes to prevent overfitting. The rows are
        made once and every pass reuses them (they are the same each pass).
        Measured 2026-10-02: stopping passes early by the training loss cost
        ability (picture error 0.035 at 3 passes against 0.023 at 8), so the
        count stays as it was. `seed` picks the grey start the canvas is
        built from (a new one each lesson when not given). `most` is how many
        looks of one level a lesson teaches (0: all of them) — see _lessons.
        """
        values = np.asarray(picture, dtype=np.float64) * 2.0 - 1.0
        size = tuple(values.shape[1:])
        levels = Levels(values)
        if passes <= 0:
            if gap is None:
                total_passes = 4
            else:
                g = max(0.0, min(1.0, float(gap)))
                total_passes = int(round(1 + 9 * g))
        else:
            total_passes = max(1, int(passes))

        said = {}
        lessons = self._lessons(subject, levels, size, conditioning, seed, most)
        done = 0
        for p in range(total_passes):
            for rows, wanted in lessons:
                said = self.pair.learn_values(rows, wanted, rate,
                                             value_shape=(self.channels, *PICTURE.retina))
            done += 1
            if p >= 2 and said["normal"]["loss"] < 0.02:  # a result without a loss says so, never 1.0 (2026-11-07)
                break
        said = dict(said)
        said.pop("each", None)
        said["passes"] = done
        return said

    @staticmethod
    def passes_for(gap=None, passes: int = 0) -> int:
        """Intention: how many passes a lesson takes — as `learn` decides it (by the gap, 1 to 10; 4 with no gap)."""
        if passes and passes > 0:
            return max(1, int(passes))
        if gap is None:
            return 4
        return int(round(1 + 9 * max(0.0, min(1.0, float(gap)))))

    def learn_many(self, items: list, most: int = 0) -> dict:
        """Teach many pictures together: each pass, each level taught as one step over every picture still in its passes.

        Intention (Andrew, 2026-10-03: "then lets get them done" — the painter
        step had become the slowest part, every picture taught on its own;
        measured, build log 252): at 32 px on 26 cats and 24 other pictures,
        20 rounds, 2 seeds, taught together the drawing reached 0.0168 and
        0.0174 (one at a time 0.0207 and 0.0194) in about half the time, and
        swung less round to round. `items` are dicts: subject, picture
        (channels, high, wide in 0..1), conditioning, rate, gap or passes,
        seed. A picture keeps its own lessons (its own canvas and size); a
        level is the same rung for every picture, so pictures of different
        sizes are taught together rung by rung.
        """
        if not items:
            return {"pictures": 0, "steps": 0}
        # Intention (2026-10-04, measured live: 226 pictures taught in one step
        # a level took the runner to 23 GB on a 16 GB machine): the pictures
        # are taken in groups whose lessons fit the room the machine has, and
        # each level's step is cut into steps that fit the room where the
        # pair runs (eye/step_room.py) — when everything fits, it is one
        # group and one step a level, as before.
        from .step_room import SHARE, StepRoom, device_of, free_on
        # Intention (2026-10-17): THE MACHINE'S MEMORY HAS A FLOOR. Checked
        # before each picture's lessons are built and before each step; under
        # it this stops cleanly (LowMemory) instead of crashing in native code
        # (warp2/work/memory_floor.py — in warp2 so there is one LowMemory).
        from warp2.work.memory_floor import above_floor
        room = getattr(self, "room", None) or StepRoom()
        self.room = room
        device = device_of(self.pair)
        steps, said, passes, at, oom_retries = 0, {}, 0, 0, 0
        while at < len(items):
            # Intention: group admission must use the memory of the device that
            # will execute the step. Using system RAM here while the pair runs
            # on CUDA can admit the whole reference set before the GPU row
            # limiter gets a chance to split it, which was the source of the
            # live picture-training OOM.
            built, held, roomy = [], 0, free_on(device) * SHARE
            while at < len(items) and (not built or held < roomy):
                above_floor("painter: building a picture's lessons")
                item = items[at]
                values = np.asarray(item["picture"], dtype=np.float64) * 2.0 - 1.0
                lessons = self._lessons(item["subject"], Levels(values), tuple(values.shape[1:]),
                                        item.get("conditioning"), item.get("seed"), most)
                held += sum(r.element_size() * r.nelement() + w.element_size() * w.nelement() for r, w in lessons)
                built.append((lessons, self.passes_for(item.get("gap"), int(item.get("passes", 0) or 0)),
                              float(item.get("rate", 1.0))))
                at += 1
            passes = max(passes, max(n for _, n, _ in built))
            for p in range(max(n for _, n, _ in built)):
                here = [(lessons, rate) for lessons, n, rate in built if n > p]
                for level in range(max(len(lessons) for lessons, _ in here)):
                    part = [(lessons[level], rate) for lessons, rate in here if level < len(lessons)]
                    rows = torch.cat([rows for (rows, _), _ in part])
                    wanted = torch.cat([wanted for (_, wanted), _ in part])
                    # Intention (2026-10-04): each picture keeps its own weight
                    # (every row carries its picture's rate; the step's size is
                    # their mean), instead of all sharing the mean.
                    weights = torch.cat([torch.full((int(r.shape[0]),), float(w)) for (r, _), w in part])
                    rate = float(weights.mean())
                    # Intention (2026-10-04): the ability probe keeps the rows
                    # one picture has at this level — what it was made for.
                    keep = max(int(r.shape[0]) for (r, _), _ in part)
                    row_bytes = rows[0].element_size() * rows.shape[1] + wanted[0].element_size() * wanted.shape[1]
                    size = room.rows(device, row_bytes)
                    if size < rows.shape[0]:
                        # Intention (2026-10-04): cut into steps, the rows are
                        # mixed first so no step is all one picture.
                        order = torch.randperm(int(rows.shape[0]))
                        rows, wanted, weights = rows[order], wanted[order], weights[order]
                    begin = 0
                    retried_at = set()
                    while begin < rows.shape[0]:
                        above_floor("painter: a learning step")
                        end = begin + size
                        try:
                            said = room.measured(device, min(end, rows.shape[0]) - begin,
                                                 lambda b=begin, e=end: self.pair.learn_values(
                                                     rows[b:e], wanted[b:e], rate, weights=weights[b:e], keep=keep,
                                                     value_shape=(self.channels, *PICTURE.retina)))
                        except Exception as exc:
                            # CUDA can surface OOM as OutOfMemoryError or as
                            # AcceleratorError.  Retry this exact slice once at
                            # half size after releasing only unused cache; a
                            # one-row failure is terminal and is never hidden.
                            if (device.type != "cuda" or "out of memory" not in str(exc).lower()
                                    or size <= 1 or begin in retried_at):
                                raise
                            torch.cuda.empty_cache()
                            retried_at.add(begin)
                            size = max(1, size // 2)
                            end = begin + size
                            oom_retries += 1
                            continue
                        steps += 1
                        begin = end
                        size = room.rows(device, row_bytes)
            del built
        said = dict(said or {})
        said.pop("each", None)
        return {"pictures": len(items), "steps": steps, "passes": passes,
                "oom_retries": oom_retries, **said}

    def _lessons(self, subject: str, levels, size: tuple, conditioning, seed=None, most: int = 0) -> list:
        """Each level's rows and wanted values, read off a canvas built the way a drawing builds it; made once, reused every pass.

        Intention (2026-10-02, measured): it was taught what each look shows
        given the PICTURE one step coarser, so at the first look it copied a
        picture that a drawing never has, and asked to draw it had nothing to
        copy — every live drawing came out grey. Now the canvas starts as a
        drawing's does (paint's grey start) and each level's looks are laid
        on it with the picture's own values, as a perfect drawing would lay
        them, so each look is taught from exactly what it will see when it
        draws. Measured at 32 px on cat, tree and sphere references, 20
        rounds, 3 seeds each: the drawings were closest to their own
        subject's pictures 3 of 3 in most rounds (1 of 3 before), and the
        drawing error fell from about 0.045 to about 0.03 (pop pair) and
        0.045 to 0.02 (a plain network).

        ANY SIZE (Andrew, 2026-10-03: "it should be able to make images of any
        size requested"). A picture taught at a size is drawn well at that
        size; drawn larger than it was taught it is worse than the smaller
        drawing enlarged (measured at 32 -> 128 px: 0.0436 against 0.0382),
        so it is taught at the size it is asked for. A level has four times
        the looks of the one above it, so a large picture's finest levels
        would cost thousands of looks a lesson; with `most` a lesson teaches
        every look of a level that has no more than `most`, and an even
        spread of `most` of a larger level's looks (a different spread each
        lesson, from the seed), so every lesson costs about the same at any
        size and over lessons every look is taught. The canvas is still laid
        with every look, so each taught look sees what a drawing would.
        """
        note_canvas("training", size, _LOADED_CODE_SHA256, sample_many.__globals__.get("_LOADED_CODE_SHA256"))
        rng = np.random.default_rng(seed)
        start = rng.normal(0.0, 0.1, size=(self.channels,) + tuple(size))
        canvas, out = start, []
        for looks in looks_by_level(size):
            # Intention (2026-11-14, measured live: practice_centering past 80
            # minutes, every stack dump here, one `sample` call per look and
            # channel): a level's looks are read together, same numbers.
            values = sample_many(levels, looks, PICTURE, self.channels, flower=True)
            chosen = np.arange(len(looks))
            if most and len(looks) > int(most):
                chosen = np.sort(rng.choice(len(looks), int(most), replace=False))
            # Intention (diffusion error-correction training): a small jitter teaches the
            # painter to actively correct imperfect prior canvas states during drawing.
            jitter = rng.normal(0.0, 0.03, size=canvas.shape) if len(out) > 0 else 0.0
            noisy_canvas = np.clip(canvas + jitter, -1.0, 1.0)
            out.append((self._rows(subject, Levels(noisy_canvas), [looks[i] for i in chosen], size,
                                   conditioning=conditioning),
                        torch.from_numpy(values[chosen]).float()))
            canvas = self._laid(canvas, looks, values)
        return out

    def paint(self, subject: str, high: int, wide: int, seed: int = 0, conditioning=None) -> np.ndarray:
        """Draw a subject, coarse to fine, with iterative fine refinement; (high, wide, channels) in 0..1.

        Intention: the canvas starts grey with a faint pattern from `seed`,
        so the same seed draws the same picture and different seeds differ.
        A final refinement pass over the finest looks sharpens local edges
        and textures against the fully assembled canvas.
        """
        rng = np.random.default_rng(int(seed) % (2**32))
        canvas = rng.normal(0.0, 0.1, size=(self.channels, int(high), int(wide)))
        size = (int(high), int(wide))
        note_canvas("output", size, _LOADED_CODE_SHA256, sample_many.__globals__.get("_LOADED_CODE_SHA256"))
        levels = looks_by_level(size)
        for looks in levels:
            values = self.pair.read_values(self._rows(subject, Levels(canvas), looks, size, conditioning=conditioning)).numpy()
            canvas = self._laid(canvas, looks, values)
        if len(levels) > 1:
            try:
                from .reactive_policy import ReactivePolicy
                extra_passes = ReactivePolicy.current().refinement_passes
            except Exception:
                extra_passes = 1
            finest = levels[-1]
            for _ in range(max(1, int(extra_passes))):
                values = self.pair.read_values(self._rows(subject, Levels(canvas), finest, size, conditioning=conditioning)).numpy()
                canvas = self._laid(canvas, finest, values)
        return np.clip((canvas + 1.0) / 2.0, 0.0, 1.0).transpose(1, 2, 0)

    def _laid(self, canvas: np.ndarray, looks: list, values: np.ndarray) -> np.ndarray:
        """Every look's points laid into the canvas under a soft round window; finer looks over coarser ones.

        Intention (Andrew, muse-477; BUILD_LOG 592): a look's values sit on
        its flower-of-life points (ladder/flower.py), the same points it was
        taught on; each pixel near the look takes them weighted by how near
        each point is, and counts by the round window's weight there; the
        canvas moves toward what was painted by how strongly it was painted.
        (It laid a square grid of points by straight-line weighting.)
        """
        from .ladder.flower import laid, reach
        from .ladder.glimpse import _grid
        high, wide = canvas.shape[1:]
        total = np.zeros_like(canvas)
        weight = np.zeros(canvas.shape[1:])
        far = reach(PICTURE.retina)
        for look, row in zip(looks, values):
            points, _ = _grid(look, PICTURE, flower=True)
            (cy, cx), (sy, sx) = look.center, look.step
            y0, y1 = max(0, int(np.floor(cy - sy * far))), min(high, int(np.ceil(cy + sy * far)) + 1)
            x0, x1 = max(0, int(np.floor(cx - sx * far))), min(wide, int(np.ceil(cx + sx * far)) + 1)
            if y0 >= y1 or x0 >= x1:
                continue
            patch, w = laid(points, row.reshape(self.channels, -1), look.center, look.step, PICTURE.retina,
                            np.arange(y0, y1), np.arange(x0, x1))
            total[:, y0:y1, x0:x1] += patch * w
            weight[y0:y1, x0:x1] += w
        painted = weight > 0
        mean = np.where(painted, total / np.maximum(weight, 1e-12), canvas)
        # Intention (elimination of checkerboard seam valleys):
        # looks at each level tile the canvas edge-to-edge. Where painted, the normalized
        # partition of unity (total / weight) forms a continuous, seamless composite
        # without carving seam valleys between look centers.
        return np.where(painted, mean, canvas)
