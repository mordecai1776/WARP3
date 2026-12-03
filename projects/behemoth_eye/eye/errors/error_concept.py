# WARP3/projects/behemoth_eye/eye/errors/error_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/error_concept.py
#  Used by   : warp2/work/side/true_image_lessons.py (the stage-1 step),
#              eye/errors/tests/test_error_concept.py.
#  Uses      : eye/errors/lens_bending.py (_read), eye/errors/lesson_well.py
#              (Lesson), eye/errors/unexplained.py (leftover), eye/ladder/
#              flower.py (offsets: the flower points), pairs/pop_pair.py
#              (PopPair), pairs/fronts.py (VECTOR); numpy, torch.
#  Description:
#    One kind of error as concept pairs, trained the way Andrew set out:
#    the negative is the error's POINT OF ORIGIN, the positive the correct,
#    perfect picture (BUILD_LOG 732). Each kind has two pairs, both the
#    Eye's pop pairs, both born answering nought (a newborn gives back what
#    was shown and says "no error"):
#      * the ORIGIN pair ("error:<kind>:origin") reads where the pixel is
#        (measured from the middle in half-diagonals, so no set resolution).
#        Its negative ("inverse") learns where the pixel came from (rows
#        and columns moved, up to MOVE half-diagonals); its positive
#        ("normal") learns that the true picture does not move;
#      * the SPLIT pair ("error:<kind>:split", BUILD_LOG 1003) reads the same
#        as the origin pair; its negative learns each colour's own origin
#        as its difference from the shared one — an error that moves the
#        colours apart (colour fringing: red out, blue in) has no one
#        origin. Born answering nought; a kind whose colours move together
#        is left as it was. Measured off to the side: fringing corrected went
#        from 2% worse than shown to 17% better over 60 lessons; lens
#        bending within 1.5 points of before.
#      * the COLOUR pair ("error:<kind>") reads the shown picture through a
#        flower of life around that point of origin (the three-flower
#        points of ladder/flower.py, the pixel itself now among them, at
#        three scales of the picture's own size). Its positive learns the
#        true colour there (truth minus what was read), its negative the
#        error's colour (what was read minus truth).
#    The corrected picture: each colour of the shown picture read at its
#    own point of origin, plus the positive's colour. The point of origin is taught by the result
#    (eye/errors/origin_step.py: a small, sure step towards where the pixel
#    came from); how far a pixel moved depends on where it is, what changed
#    depends on what is there — measured off to the side, the 1-node pair
#    learned the movement from where the pixel is and not from the flower.
#    How it did is a temperature, never a bar: `teach` first measures the
#    lesson it has not learned yet — how far what was shown is from the
#    truth (off_shown), the corrected picture (off_corrected), the
#    negative's own picture (off_error: read at the origin, less its
#    error), and how far the two colours disagree (off_split) — and hands
#    back what was left wrong (the leftover) for finding new errors.
#    Origin (kept from 708, not used): the lens-bending origin by Newton's
#    method; measured wrong for strong barrel bends (BUILD_LOG 732).
#  User intention (Andrew, 2026-10-26): "the positive should be the correct
#    image, perfect, and the other one, negative, should be a point of
#    origin, because the positives should all match, but the errors should
#    show their souls"; "I said it should be trained like that and we need to
#    cover all error types and we need to be able to sus out more"; "per
#    pixel correction weighted to error". Flower (muse-477, muse-551/552).
#    "yes to both lets get this thing working". BUILD_LOG 708, 714, 729.
# ============================================================================
"""An error learned as concept pairs: the negative its point of origin, the positive the true picture."""
from __future__ import annotations

import numpy as np
import torch

from ...pairs.fronts import VECTOR
from ...pairs.pop_pair import PopPair
from ..ladder.flower import offsets
from .lens_bending import _read, read_planes
from .lesson_well import Lesson, to_size
from .makers import BY_NAME
from .origin_step import OriginStep
from .picture_reading import WIDTH as PICTURE_WIDTH
from .picture_reading import PictureWide
from .unexplained import leftover

# Intention: how many flower points each pixel reads the shown picture at (three flowers share them).
POINTS = (5, 5)
# Intention: how far apart the flower's points are at each scale, in half-diagonals of the picture (0 = one pixel apart);
# the same flower read near, wider and wide, so an error that moves pixels far (a strong lens bend at the edges)
# is still in view, at every resolution alike.
SCALES = (0.0, 1.0 / 40.0, 1.0 / 12.0)
# Intention: colour channels read at each point; a grey picture reads its one channel in every colour's place.
CHANNELS = 3
# Intention: how many pixels are read at once, so a full-size frame never holds all its rows.
CHUNK = 16384
# Intention: Newton steps along the radius for the exact lens-bending origin (it settles in a handful).
NEWTON_STEPS = 30
# Intention: the weight a pixel the shown picture already has right still kept when pixels were picked by how wrong they
# were (not used since BUILD_LOG 732, when pixels are picked evenly; kept for anything that reads it).
FLOOR = 0.05
# Intention: which way of the pair is trained to what (the kept files say so, so an older pair is never read the wrong way).
DESIGN = ("negative the point of origin, positive the true picture; reading pair, origin pair (where the pixel is and "
          "the error's reading) and colour pair, born answering nought")
# Intention (BUILD_LOG 803): the designs a concept's colour pair can be carried on from (its colour pair read the same).
CARRIES_FROM = ("negative the point of origin, positive the true picture; origin pair and colour pair, born answering nought",)
# Intention (BUILD_LOG 803): how many recent lessons' readings are taught together each lesson (one picture is one row).
REPLAY = 64
# Intention (BUILD_LOG 803): times the reading pair goes over those rows each lesson — one picture-wide row is small, so
# a few rounds cost little and it learns the error's numbers in tens of lessons, not hundreds (measured: one round
# read barrel from pincushion right 75% after 150 lessons; a plain straight-line guess gets 95%).
READING_ROUNDS = 8
# Intention: the farthest a pixel can be said to have come from, in half-diagonals of the picture (an answer of 1).
MOVE = 0.5
# Intention (BUILD_LOG 789): the most pixels a lesson is measured on (an even grid over the picture).
MEASURE = 20000
# Intention: the smallest miss a pixel is counted by (so a pixel already right does not count without end).
PLAIN_FLOOR = 0.005
# Intention: steps walked towards the origin in one lesson, each checked again from where the last one ended (one step
# of at most 2 pixels taught it about 0.1 pixels in 60 lessons where the pixels had moved about 10).
WALK = 4
# Intention (BUILD_LOG 1003): the split pair's outputs — each colour's own origin as its difference from the shared one.
SPLIT_OUTPUTS = [f"{colour} {axis}" for colour in ("red", "green", "blue") for axis in ("rows", "columns")]


class Origin:
    """Intention: for a lens-bending strength k, where every pixel of the true picture sits in the bent picture (rows, columns moved)."""

    def __init__(self, strength: float) -> None:
        """Intention: the lens-bending strength k the origin is worked out for."""
        self.strength = float(strength)

    def field(self, high: int, wide: int) -> np.ndarray:
        """Intention: (2, high, wide) — how far each true pixel's origin is from itself, in pixels."""
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        uy, ux = (yy - (high - 1) / 2.0) / half, (xx - (wide - 1) / 2.0) / half
        wanted = np.hypot(uy, ux)
        r = self.radius(wanted)
        ratio = np.divide(r, wanted, out=np.ones_like(wanted), where=wanted > 0)
        return np.stack([(uy * ratio - uy) * half, (ux * ratio - ux) * half])

    def radius(self, wanted: np.ndarray) -> np.ndarray:
        """Intention: the radius r with r * (1 + k r^2) = wanted (Newton's method; the slope kept above nought)."""
        k, r = self.strength, np.array(wanted, dtype=np.float64)
        for _ in range(NEWTON_STEPS):
            slope = np.maximum(1.0 + 3.0 * k * r * r, 0.05)
            r = np.clip(r - (r * (1.0 + k * r * r) - wanted) / slope, 0.0, 4.0)
        return r


class FlowerReader:
    """Intention: rows for pixels — the shown picture read through the flower at each, and where the pixel is."""

    def __init__(self) -> None:
        """Intention: the flower's points, and how many numbers each pixel's row has."""
        # Intention (BUILD_LOG 732): the pixel itself first — none of the flower's points landed on it, so each
        # pixel was corrected without being seen.
        self.points = np.vstack([[0.0, 0.0], offsets(POINTS, 0.0)])
        self.width = len(self.points) * CHANNELS * len(SCALES) + 3

    def rows(self, picture: np.ndarray, where: np.ndarray) -> torch.Tensor:
        """Intention: one row per pixel (where = (n, 2) rows and columns) of a (channels, high, wide) picture."""
        channels, high, wide = picture.shape
        # Intention: sample the existing planes before repeating channels. A sparse
        # row chunk must not copy the whole picture each time it is read.
        planes = picture[:CHANNELS]
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        seen = []
        for scale in SCALES:
            step = max(1.0, half * scale)
            r = where[:, 0:1] + step * self.points[None, :, 0]
            c = where[:, 1:2] + step * self.points[None, :, 1]
            # Intention (BUILD_LOG 1000): the three channels read at once at the same places — (channels, n, points)
            # laid out as the channel-by-channel rows were: each channel's points, channel after channel.
            got = read_planes(planes, r, c)
            got = got[np.minimum(np.arange(CHANNELS), channels - 1)]
            seen.append(got.transpose(1, 0, 2).reshape(len(where), -1))
        seen = np.concatenate(seen, axis=1)
        y = (where[:, 0] - (high - 1) / 2.0) / half
        x = (where[:, 1] - (wide - 1) / 2.0) / half
        place = np.stack([y, x, y * y + x * x], axis=1)
        return torch.from_numpy(np.concatenate([seen * 2.0 - 1.0, place], axis=1)).float()


class ErrorConcept:
    """Intention: one kind of error as concept pairs — the negative its point of origin, the positive the true picture."""

    def __init__(self, kind: str = "lens bending", device: str = "") -> None:
        """Intention: the reading pair (the whole picture: this error's numbers), the origin pair (where the pixel is and
        the reading) and the colour pair (the flower at the origin), named for the error."""
        self.kind = str(kind)
        self.reader = FlowerReader()
        self.numbers = _numbers_of(self.kind)
        self.reading = PopPair(f"error:{self.kind}:reading", list(self.numbers), VECTOR, device, width=PICTURE_WIDTH)
        self.origin = PopPair(f"error:{self.kind}:origin", ["rows moved", "columns moved"], VECTOR, device,
                              width=3 + len(self.numbers))
        self.pair = PopPair(f"error:{self.kind}", ["red", "green", "blue"], VECTOR, device, width=self.reader.width)
        # Intention (BUILD_LOG 1003): each colour's own origin, as its difference from the shared one — an error that
        # moves the colours apart (colour fringing: red out, blue in) has no one origin, and the colour pair could
        # only half make up for it. Born answering nought, so a kind whose colours move together is as it was.
        self.split = PopPair(f"error:{self.kind}:split", SPLIT_OUTPUTS, VECTOR, device, width=3 + len(self.numbers))
        self.lessons = 0
        self.replay = []
        self._born_answering_nought()

    def _born_answering_nought(self) -> None:
        """Intention (BUILD_LOG 715): every network starts answering nought, so a newborn gives back exactly what was
        shown and says "no error"; only the last layer is zeroed, so every node still learns."""
        for net in (self.reading.normal, self.reading.inverse, self.origin.normal, self.origin.inverse,
                    self.pair.normal, self.pair.inverse, self.split.normal, self.split.inverse):
            with torch.no_grad():
                net.model.classifier.weight.zero_()
                net.model.classifier.bias.zero_()

    def _said(self, net, rows_of, where: np.ndarray) -> np.ndarray:
        """Intention: (n, outputs) — one network's answer (-1..1) for pixels, their rows made a chunk at a time."""
        out = []
        for start in range(0, len(where), CHUNK):
            rows = rows_of(where[start:start + CHUNK]).to(net.device)
            with torch.no_grad():
                out.append(torch.tanh(net.logits(rows)).float().cpu().numpy())
        return np.concatenate(out) if out else np.zeros((0, 3))

    def read_numbers(self, big: np.ndarray, metadata=None, plain: bool = False) -> np.ndarray:
        """Intention (BUILD_LOG 803): this error's numbers as the trained reading pair sees them in the whole picture
        (the pair's own answer, positive and negative together), each near -1..1.
        Intention (Andrew, 2026-10-28: "all the networks can feed off of it"; BUILD_LOG 882): with the shared readings'
        help added by the head's `helper` (only while it helps); `plain` gives the pair's own answer alone."""
        state = PictureWide().of(big, metadata).reshape(1, -1).to(self.reading.normal.device)
        with torch.no_grad():
            numbers = self.reading.read_values(state).float().cpu().numpy()[0]
        helper = getattr(self, "helper", None)
        return numbers if plain or helper is None else np.asarray(helper(big, numbers), dtype=numbers.dtype)

    def moved(self, big: np.ndarray, where: np.ndarray, numbers=None) -> np.ndarray:
        """Intention: (n, 2) — where the negative says each pixel came from, in pixels (rows, columns moved), reading where
        the pixel is and this error's numbers (as read from the picture, unless they are given)."""
        _, high, wide = big.shape
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        told = torch.tensor(self.read_numbers(big) if numbers is None else np.asarray(numbers), dtype=torch.float32)
        rows_of = lambda w: torch.cat([_place_rows(w, high, wide), told.reshape(1, -1).expand(len(w), -1)], dim=1)  # noqa: E731
        return self._said(self.origin.inverse, rows_of, where) * MOVE * half

    def split_by(self, big: np.ndarray, where: np.ndarray, numbers=None) -> np.ndarray:
        """Intention (BUILD_LOG 1003): (n, channels, 2) — how far each colour's origin is from the shared one, in pixels
        (rows, columns), read from where the pixel is and this error's numbers."""
        _, high, wide = big.shape
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        told = torch.tensor(self.read_numbers(big) if numbers is None else np.asarray(numbers), dtype=torch.float32)
        rows_of = lambda w: torch.cat([_place_rows(w, high, wide), told.reshape(1, -1).expand(len(w), -1)], dim=1)  # noqa: E731
        said = self._said(self.split.inverse, rows_of, where)
        return said.reshape(len(where), CHANNELS, 2) * MOVE * half

    def moved_by_channel(self, big: np.ndarray, where: np.ndarray, numbers=None) -> np.ndarray:
        """Intention (BUILD_LOG 1003): (channels, n, 2) — where each colour's pixel came from: the shared origin plus
        that colour's own difference."""
        numbers = self.read_numbers(big) if numbers is None else numbers
        shared = self.moved(big, where, numbers=numbers)
        return shared[None] + self.split_by(big, where, numbers=numbers).transpose(1, 0, 2)

    def answer(self, big: np.ndarray, where: np.ndarray) -> tuple:
        """Intention: for pixels, (what was read at the origin, the positive's colour, the negative's colour), each (n, 3).
        Intention (BUILD_LOG 1003): each colour read at its own origin; the flower is read round the shared one."""
        read, shared = self._read_at_origins(big, where)
        rows_of = lambda w: self.reader.rows(big, w)  # noqa: E731
        return read, self._said(self.pair.normal, rows_of, shared), self._said(self.pair.inverse, rows_of, shared)

    def _read_at_origins(self, big: np.ndarray, where: np.ndarray) -> tuple:
        """Intention (BUILD_LOG 1173): for pixels, (what was read at each colour's own origin (n, 3), the shared origin
        (n, 2)) — the part of `answer` both the whole answer and the positive alone need, worked out the same way."""
        numbers = self.read_numbers(big)
        shared = where + self.moved(big, where, numbers=numbers)
        each = where[None] + self.moved_by_channel(big, where, numbers=numbers)
        return _read_each_at_its_own(big, each), shared

    def _pictures(self, big: np.ndarray, where: np.ndarray | None = None, grid: tuple | None = None) -> tuple:
        """Intention: (3, high, wide) pictures — the corrected one (positive) and the negative's own error picture.
        Given `where` and its `grid` (rows, columns), the same for just those pixels, laid out as that grid."""
        _, high, wide = big.shape
        if where is None:
            where, grid = _every_pixel(high, wide), (high, wide)
        read, positive, negative = self.answer(big, where)
        shape = lambda x: x.T.reshape(CHANNELS, *grid)  # noqa: E731
        corrected = np.clip(shape(read + positive), 0.0, 1.0)
        shown = shape(np.stack([big[c][where[:, 0].astype(int), where[:, 1].astype(int)] for c in range(big.shape[0])], axis=1))
        return corrected, shown - np.clip(shape(read - negative), 0.0, 1.0), shape(positive + negative)

    def positive(self, big: np.ndarray) -> np.ndarray:
        """Intention: the true picture the pairs see in what was shown — read at each pixel's origin, plus the true colour (0..1).

        Intention (BUILD_LOG 1173): only the positive side is asked. This went through `_pictures`, which also ran the
        negative over every pixel — its flower rows made a second time and its network run — and then threw that
        half away. Measured on the warp (stack samples of lesson 25740, size 1/1): half the samples were in the colour
        pair's rows. The picture given back is exactly what `_pictures(big)[0]` gave."""
        _, high, wide = big.shape
        where = _every_pixel(high, wide)
        read, shared = self._read_at_origins(big, where)
        positive = self._said(self.pair.normal, lambda w: self.reader.rows(big, w), shared)
        return np.clip((read + positive).T.reshape(CHANNELS, high, wide), 0.0, 1.0)

    def negative(self, big: np.ndarray) -> np.ndarray:
        """Intention: the error the negative sees in what was shown (shown minus its own true picture, -1..1)."""
        return self._pictures(big)[1]

    def correct(self, shown: np.ndarray, high: int, wide: int) -> np.ndarray:
        """Intention: the true picture at its own size — what was shown brought to that size, then corrected."""
        return self.positive(to_size(shown, high, wide))

    def teach(self, lesson: Lesson, most: int = 4096, seed: int = 0, learn: bool = True) -> dict:
        """Intention: one lesson — measured first (it has not learned it yet), then both pairs taught at up to `most` pixels.

        Intention (Andrew, 2026-10-29: "the head should run and learn the same as the concept pair system"; BUILD_LOG 907): with `learn` False the lesson is only measured — nothing here changes — so another learner (a head part)
        can take the lesson while this concept stays frozen: one thing trains, the rest hold still.

        The point of origin by the result: WALK small, sure steps from where
        the negative now says each pixel came from (pixels counted by how
        sure the last step is). The colour at the origin it now gives: the
        positive the true colour, the negative the error's colour, each pixel
        counted so the squared error the network learns by acts like the
        plain error it is judged by. Pixels are picked evenly.
        """
        truth = np.asarray(lesson.truth, dtype=np.float64)
        _, high, wide = truth.shape
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        big = to_size(lesson.shown, high, wide)
        # Intention (Andrew, 2026-10-27: "sure do so"; BUILD_LOG 789): measured on an even grid of at most MEASURE
        # pixels, not every pixel — a 2K photo took 32 s a lesson at half size and 118 s at full size, nearly all of
        # it correcting and measuring every pixel. A grid (not scattered pixels) keeps the picture's shape, so what is
        # left wrong is still read by ring and scale. The held-apart pictures are still measured whole.
        rows, cols = _grid(high, wide, MEASURE)
        on = (rows[:, None], cols[None, :])
        where_measured = np.stack(np.meshgrid(rows, cols, indexing="ij"), axis=-1).reshape(-1, 2).astype(np.float64)
        corrected, error, split = self._pictures(big, where_measured, (len(rows), len(cols)))
        big_m, truth_m = big[:, on[0], on[1]], truth[:, on[0], on[1]]
        # Intention (Andrew, 2026-10-27: "we need to leave some parts unknown so we dont have it feed weird answers";
        # BUILD_LOG 822): what the error destroyed (a cut-off file's lost part, dead blocks) cannot be known — it is
        # measured on what is left, and the pair is taught to leave it as shown there, never to guess it.
        lost = BY_NAME[self.kind].lost(truth, lesson.strength) if self.kind in BY_NAME else None
        keep = np.ones((len(rows), len(cols)), dtype=bool) if lost is None else ~lost[on[0], on[1]]
        if not keep.any():
            keep = np.ones_like(keep)
        left = np.where(keep[None], corrected - truth_m, 0.0)
        said = {"off_shown": _off(big_m[:, keep], truth_m[:, keep]), "off_corrected": _off(corrected[:, keep], truth_m[:, keep]),
                "off_error": _off(error[:, keep], (big_m - truth_m)[:, keep]),
                "off_split": round(float(np.abs(split).mean()), 6),
                "leftover": leftover(left), "measured": int(keep.sum()), "lost": round(float(1.0 - keep.mean()), 4)}
        where = _every_pixel(high, wide)
        # Intention (BUILD_LOG 732): pixels picked evenly. Picked by how wrong they were, most came from the band a
        # strong bend pushes out of the picture, where no origin can be found, and the origin hardly moved.
        if most and len(where) > int(most):
            where = where[np.sort(np.random.default_rng(seed).choice(len(where), int(most), replace=False))]
        # Intention (BUILD_LOG 803): the reading pair taught this lesson's exact numbers (with the recent lessons', so it
        # is taught more than one picture at a time); measured first. The origin is taught with the exact numbers and
        # used with the reading, so it learns how each lens moves pixels, not one average lens.
        exact = np.clip(np.asarray(BY_NAME[self.kind].parameters(lesson.strength), dtype=np.float64)
                        if self.kind in BY_NAME else np.zeros(len(self.numbers)), -1.0, 1.0)
        said["reading_off"] = round(float(np.abs(self.read_numbers(big) - exact).mean()), 4)
        if not learn:
            said.update(taught=0, moved=0.0, lessons=self.lessons, strength=float(lesson.strength),
                        smaller_by=int(lesson.smaller_by), learned=False)
            return said
        self.replay = (self.replay + [(PictureWide().of(big), torch.tensor(exact, dtype=torch.float32))])[-REPLAY:]
        states, wanted = torch.stack([r[0] for r in self.replay]), torch.stack([r[1] for r in self.replay])
        for _ in range(READING_ROUNDS):
            taught_reading = self.reading.learn_values(states, wanted)["normal"]
        now = self.moved(big, where, numbers=exact)
        walked = now.copy()
        for _ in range(WALK):
            step, sure = OriginStep().step(big, truth, where, walked)
            walked = walked + step
        place = torch.cat([_place_rows(where, high, wide),
                           torch.tensor(exact, dtype=torch.float32).reshape(1, -1).expand(len(where), -1)], dim=1)
        wanted_move = torch.from_numpy(np.clip(walked / (MOVE * half), -1.0, 1.0)).float()
        taught_origin = self.origin.inverse.learn_values(place, wanted_move, weights=torch.from_numpy(sure / (sure.mean() + 1e-12)).float())
        taught_still = self.origin.normal.learn_values(place, torch.zeros(len(where), 2))
        # Intention (BUILD_LOG 1003): each colour walked on its own from its own origin (the shared one plus its
        # difference now); the split is taught each colour's walked place less the shared walked place, counted by
        # how sure the colour's own patches are. The negative learns the differences; the positive stays at nought.
        now_each = now[None] + self.split_by(big, where, numbers=exact).transpose(1, 0, 2)
        walked_each, sure_each = [], []
        for c in range(CHANNELS):
            w, sure_c = now_each[c].copy(), None
            for _ in range(WALK):
                step_c, sure_c = OriginStep().step(big[c:c + 1], truth[c:c + 1], where, w)
                w = w + step_c
            walked_each.append(w)
            sure_each.append(sure_c)
        differences = np.stack(walked_each, axis=1) - walked[:, None, :]
        # Intention: a colour's own walk is read from one plane's texture; its difference counts as far as that
        # colour is as sure as the colours are on average (the shared sureness is the three summed) — a flat colour
        # says nought, so a kind whose colours move together is left with little split, and a textured colour that
        # really moved apart counts whole.
        as_sure = np.clip(np.stack(sure_each, axis=1) / (sure[:, None] / CHANNELS + 1e-12), 0.0, 1.0)
        differences = differences * as_sure[:, :, None]
        wanted_split = torch.from_numpy(np.clip(differences / (MOVE * half), -1.0, 1.0).reshape(len(where), -1)).float()
        sure_split = np.mean(np.stack(sure_each), axis=0)
        taught_split = self.split.inverse.learn_values(place, wanted_split,
                                                       weights=torch.from_numpy(sure_split / (sure_split.mean() + 1e-12)).float())
        self.split.normal.learn_values(place, torch.zeros(len(where), CHANNELS * 2))
        at = where + now
        read = _read_each_at_its_own(big, where[None] + now_each)
        true_colour = np.stack([p[where[:, 0].astype(int), where[:, 1].astype(int)] for p in truth], axis=1)
        rows = self.reader.rows(big, at)
        colour = np.clip(true_colour - read, -1.0, 1.0)
        if lost is not None:
            colour[lost[where[:, 0].astype(int), where[:, 1].astype(int)]] = 0.0  # Intention: lost — left as shown.
        colour = torch.from_numpy(colour).float()
        taught_true = self.pair.normal.learn_values(rows, colour, weights=_plain_weights(self.pair.normal, rows, colour))
        taught_error = self.pair.inverse.learn_values(rows, -colour, weights=_plain_weights(self.pair.inverse, rows, -colour))
        self.lessons += 1
        # Intention (2026-11-07): a learn result has a loss; one without is a wrong shape and says so (KeyError), never 0.0.
        said.update(taught=int(len(where)), loss=float(taught_true["loss"]),
                    loss_error=float(taught_error["loss"]), loss_origin=float(taught_origin["loss"]),
                    loss_split=float(taught_split["loss"]),
                    split_px=round(float(np.abs(differences).mean()), 4),
                    loss_still=float(taught_still["loss"]), loss_reading=float(taught_reading["loss"]),
                    moved=round(float(np.abs(now).mean()), 4), lessons=self.lessons,
                    strength=float(lesson.strength), smaller_by=int(lesson.smaller_by))
        return said

    def kept(self) -> dict:
        """Intention: both pairs, the lesson count and how it is trained, so the concept comes back as it is (kept, never thrown away)."""
        return {"kind": self.kind, "lessons": self.lessons, "design": DESIGN, "pair": self.pair.kept(),
                "origin": self.origin.kept(), "reading": self.reading.kept(), "split": self.split.kept()}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "ErrorConcept":
        """Intention: built without its pairs, then the pairs put back from what was kept."""
        concept = cls.__new__(cls)
        concept.kind, concept.lessons = str(kept["kind"]), int(kept.get("lessons", 0))
        concept.reader = FlowerReader()
        concept.pair = PopPair.restore(kept["pair"], device)
        concept.origin = PopPair.restore(kept["origin"], device)
        concept.reading = PopPair.restore(kept["reading"], device)
        concept.numbers = tuple(concept.reading.classes)
        # Intention (BUILD_LOG 1003): a concept kept before the split had one starts it new, answering nought — every
        # pair it had is kept as it was.
        if kept.get("split"):
            concept.split = PopPair.restore(kept["split"], device)
        else:
            concept.split = PopPair(f"error:{concept.kind}:split", SPLIT_OUTPUTS, VECTOR, device,
                                    width=3 + len(concept.numbers))
            for net in (concept.split.normal, concept.split.inverse):
                with torch.no_grad():
                    net.model.classifier.weight.zero_()
                    net.model.classifier.bias.zero_()
        concept.replay = []
        return concept

    @classmethod
    def carried_from(cls, kept: dict, device: str = "") -> "ErrorConcept":
        """Intention (BUILD_LOG 803): a new concept for an older design, keeping what still reads the same — the colour
        pair, when the older design's colour pair read the flower this way — so nothing learned there is lost; the
        reading and origin pairs start new. Anything else starts new altogether."""
        concept = cls(str(kept.get("kind", "lens bending")), device)
        if isinstance(kept, dict) and kept.get("design") in CARRIES_FROM and kept.get("pair"):
            concept.pair = PopPair.restore(kept["pair"], device)
            concept.lessons = int(kept.get("lessons", 0))
        return concept

    @staticmethod
    def same_design(kept: dict) -> bool:
        """Intention: whether a kept concept was trained this way (older ones learned the error's colour, or the origin field)."""
        return isinstance(kept, dict) and kept.get("design") == DESIGN


def _numbers_of(kind: str) -> tuple:
    """Intention (BUILD_LOG 803): the names of a kind's exact numbers (from its maker), at least two."""
    maker = BY_NAME.get(kind)
    names = tuple(maker.readings) if maker is not None else ("strength", "how much")
    return names if len(names) >= 2 else names + ("how much",)


def _grid(high: int, wide: int, most: int) -> tuple:
    """Intention (BUILD_LOG 789): rows and columns of an even grid over the picture with at most `most` pixels (every
    pixel when the picture is that small), spread from edge to edge."""
    step = max(1, int(np.ceil(np.sqrt(high * wide / float(max(int(most), 1))))))
    return np.arange(step // 2, high, step), np.arange(step // 2, wide, step)


def _plain_weights(net, rows: torch.Tensor, wanted: torch.Tensor) -> torch.Tensor:
    """Intention (BUILD_LOG 732): each pixel counted by one over how far off it now is, so learning by squared error
    acts like the plain error the lessons are judged by. Measured: by squared error alone the colour went to the
    average shift of the few pixels that cannot be fixed (those pushed out of the picture), and the corrected picture
    got 60% worse than what was shown, even on the pictures it learned from."""
    with torch.no_grad():
        miss = (torch.tanh(net.logits(rows)) - wanted).abs().mean(dim=1)
    return 1.0 / miss.clamp_min(PLAIN_FLOOR)


def _read_each_at_its_own(big: np.ndarray, each: np.ndarray) -> np.ndarray:
    """Intention (BUILD_LOG 1003): (n, channels) — each colour read at its own origin; `each` is (channels, n, 2)."""
    return np.stack([read_planes(big[c:c + 1], each[c][:, 0], each[c][:, 1])[0] for c in range(big.shape[0])], axis=1)


def _place_rows(where: np.ndarray, high: int, wide: int) -> torch.Tensor:
    """Intention: where each pixel is — rows, columns and distance squared from the middle, in half-diagonals (no set resolution)."""
    half = 0.5 * float(np.hypot(high - 1, wide - 1))
    y = (where[:, 0] - (high - 1) / 2.0) / half
    x = (where[:, 1] - (wide - 1) / 2.0) / half
    return torch.from_numpy(np.stack([y, x, y * y + x * x], axis=1)).float()


def made_back(big: np.ndarray, origin: np.ndarray) -> np.ndarray:
    """Intention: every true pixel read from its origin in the shown picture (the exact lens-bending measure)."""
    _, high, wide = big.shape
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    return read_planes(big, yy + origin[0], xx + origin[1])


def _every_pixel(high: int, wide: int) -> np.ndarray:
    """Intention: (high * wide, 2) rows and columns of every pixel, row by row."""
    yy, xx = np.mgrid[0:high, 0:wide]
    return np.stack([yy.ravel(), xx.ravel()], axis=1).astype(np.float64)


def _off(picture: np.ndarray, truth: np.ndarray) -> float:
    """Intention: mean absolute difference, over every pixel and channel."""
    return round(float(np.abs(np.asarray(picture) - np.asarray(truth)).mean()), 6)
