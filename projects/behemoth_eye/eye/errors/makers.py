# WARP3/projects/behemoth_eye/eye/errors/makers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/makers.py
#  Used by   : eye/errors/lesson_well.py (KINDS, each lesson made),
#              eye/errors/tests/test_makers.py.
#  Uses      : eye/true_input/makers.py (Maker, seeded — the frame every
#              modality's makers share, BUILD_LOG 941), eye/errors/
#              lens_bending.py (Bender, _read); numpy, PIL.
#  Description:
#    Every kind of picture error, made exactly from a true picture, in the
#    order light travels — the lens, movement, the sensor, processing, the
#    file. Each maker has a name, its strengths (faintest first; signed ones
#    go both ways) and `make(true, strength)` -> the picture with that error.
#    Every maker is arithmetic on the true picture, so each lesson's answer
#    is exact. Pictures are channels first, 0..1. Where an error needs
#    randomness (noise), it is seeded from the strength, so the same lesson
#    is always the same.
#  User intention (Andrew, 2026-10-26): "we need to cover all error types";
#    "map out distortion ... treat it as a problem, an error"; "We need to
#    pass through all of the errors." BUILD_LOG 714.
# ============================================================================
"""Every kind of picture error, made exactly from a true picture."""
from __future__ import annotations

import io
import math
import zlib

import numpy as np
from PIL import Image

from ..true_input.makers import Maker as _Maker
from ..true_input.makers import seeded as _seeded_in_frame

from .lens_bending import Bender, _read, read_planes


class Maker(_Maker):
    """Intention: one kind of PICTURE error — the frame's Maker (true_input/makers.py, BUILD_LOG 941) with the
    picture's own extra: how far it moves a pixel. Pictures are channels first, 0..1."""

    def moves_px(self, strength: float, high: int, wide: int):
        """Intention (Andrew, 2026-10-28: "then lets do all of them" — count the bend in pixels; BUILD_LOG 876): the
        most this error moves any pixel of a high x wide picture, in pixels, or None for an error that moves no pixel
        (its strength is not a distance)."""
        return None

    def moves(self, strength: float, *size: int):
        """Intention: the frame's name for the same question — (high, wide) in pixels."""
        return self.moves_px(strength, *size) if len(size) == 2 else None


# Intention (BUILD_LOG 783): how far a real lens departs from one smooth bend — the second bend term as a share of the
# first, how far off the middle the bend's centre sits (half-diagonals), and the sideways tilt as a share of the bend.
SECOND = 0.6
OFF_CENTRE = 0.04
TILT = 0.15


# Intention (BUILD_LOG 835): how many real lenses nearest the main bend one is picked from, and the most the second term
# can be against the first (real lenses' k2/k1: 5% to 95% between -1.5 and 0.4, measured over 6,457 profiles).
NEAREST_LENSES = 20
RATIO_MOST = 2.0
# Intention (Andrew, 2026-10-28: "make sure we didnt throw out any babies in the bathwater"; "overkill is fine
# though"; BUILD_LOG 886): both lens shapes are kept — this share of strengths take a real lens's second term, the rest
# the wide spread from before 835 (measured: with real shapes alone every lens was milder and the steps were out of
# order — +0.10 moved pixels 16 px, -0.10 moved 55, where both moved about 69).
REAL_SHARE = 0.5


class RealLenses:
    """Intention (BUILD_LOG 835): real lenses' bend shapes — the Lensfun database's measured distortion profiles, each
    as (k1, k2) in this file's lens model (eye/errors/data/lensfun_shapes.json); read once."""

    FILE = __import__("pathlib").Path(__file__).with_name("data") / "lensfun_shapes.json"
    _kept = None

    @classmethod
    def shapes(cls):
        """Intention: (n, 2) k1, k2 of every real lens kept, or None when the file is not there."""
        if cls._kept is None:
            try:
                import json
                rows = json.loads(cls.FILE.read_text(encoding="utf-8"))["shapes"]
                cls._kept = np.array([[float(r[0]), float(r[1])] for r in rows if float(r[0])], dtype=np.float64)
            except (OSError, ValueError, KeyError):
                cls._kept = np.zeros((0, 2))
        return cls._kept if len(cls._kept) else None


# Intention (BUILD_LOG 803): how big each of the lens's numbers usually is, so its reading is near -1..1.
LENS_SCALES = (0.35, 2.0 * 0.35, OFF_CENTRE, OFF_CENTRE, TILT * 0.35, TILT * 0.35)  # (BUILD_LOG 835: real second terms reach twice the first)


class LensBending(Maker):
    """Intention: the lens bends the picture — barrel (in) or pincushion (out), with a real lens's second term, off-centre middle and tilt."""

    name = "lens bending"
    readings = ("main bend", "second bend", "middle down", "middle across", "tilt down", "tilt across")

    def lens(self, strength) -> tuple:
        """Intention (BUILD_LOG 803): the lens made at this strength — (k1, k2, middle down, middle across, p1, p2) —
        drawn from the strength itself, so the same strength is always the same lens."""
        k1 = float(strength)
        rng = np.random.default_rng(zlib.crc32(f"lens|{k1:.9f}".encode("utf-8")))
        k2 = k1 * rng.uniform(-SECOND, SECOND)
        # Intention (Andrew, 2026-10-28: "look for one online that was meant for it"; BUILD_LOG 835): the second term
        # as a real lens has it — from the Lensfun database's measured lenses with a main bend like this one (same
        # way, nearest in size), one picked by the strength; the uniform draw above only when the shapes are not kept.
        real = RealLenses.shapes()
        # Intention (BUILD_LOG 886): which shape this strength takes, from its own draw, so every other number of the
        # lens stays as it was.
        takes_real = np.random.default_rng(zlib.crc32(f"lens shape|{k1:.9f}".encode("utf-8"))).random() < REAL_SHARE
        if real is not None and k1 and takes_real:
            near = real[np.sign(real[:, 0]) == np.sign(k1)]
            if len(near):
                nearest = near[np.argsort(np.abs(np.abs(near[:, 0]) - abs(k1)))[:NEAREST_LENSES]]
                one = nearest[int(rng.integers(0, len(nearest)))]
                k2 = k1 * float(np.clip(one[1] / one[0], -RATIO_MOST, RATIO_MOST))
        cy, cx = rng.uniform(-OFF_CENTRE, OFF_CENTRE, 2)
        p1, p2 = abs(k1) * rng.uniform(-TILT, TILT, 2)
        return k1, float(k2), float(cy), float(cx), float(p1), float(p2)

    def moves_px(self, strength, high, wide):
        """Intention (BUILD_LOG 876): the most the lens moves a pixel — r (k1 r^2 + k2 r^4) at its largest from the
        middle to the corners, times the half-diagonal in pixels."""
        k1, k2 = self.lens(strength)[:2]
        r = np.linspace(0.0, 1.0, 21)
        return float(np.abs(r * (k1 * r * r + k2 * r ** 4)).max() * 0.5 * math.hypot(high - 1, wide - 1))

    def parameters(self, strength) -> tuple:
        """Intention (BUILD_LOG 803): the lens's exact numbers, each over how big it usually is."""
        return tuple(float(v) / scale for v, scale in zip(self.lens(strength), LENS_SCALES))
    strengths = (-0.02, 0.02, -0.05, 0.05, -0.1, 0.1, -0.2, 0.2, -0.35, 0.35)

    def make(self, true, strength):
        """Intention (Andrew, 2026-10-27: "Then lets correct it"; BUILD_LOG 783): a real lens, not one smooth bend —
        the main bend k1 = strength, a second term k2 r^4 (up to SECOND times k1, either way: against k1 it gives the
        moustache shape), the bend's centre off the middle (up to OFF_CENTRE half-diagonals), and a sideways tilt
        (tangential p1, p2, up to TILT times |k1|). The extras are drawn from the strength itself, so the same
        strength is always the same lens. Each pixel of the bent picture reads the true picture where the lens says."""
        k1, k2, cy, cx, p1, p2 = self.lens(strength)
        _, high, wide = true.shape
        half = 0.5 * math.hypot(high - 1, wide - 1)
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        y = (yy - (high - 1) / 2.0) / half - cy
        x = (xx - (wide - 1) / 2.0) / half - cx
        r2 = x * x + y * y
        radial = k1 * r2 + k2 * r2 * r2
        dx = x * radial + 2.0 * p1 * x * y + p2 * (r2 + 2.0 * x * x)
        dy = y * radial + p1 * (r2 + 2.0 * y * y) + 2.0 * p2 * x * y
        return read_planes(true, yy + dy * half, xx + dx * half)


class Defocus(Maker):
    """Intention: the lens out of focus — each pixel the average of a disk of radius strength * the half-diagonal / 100."""

    name = "defocus blur"
    strengths = (0.2, 0.5, 1.0, 2.0, 4.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        half = 0.5 * math.hypot(*true.shape[1:])
        return _disk_blur(true, strength * half / 100.0)


class ColourFringing(Maker):
    """Intention: each colour bent by a different amount — red out, blue in (or the other way)."""

    name = "colour fringing"
    strengths = (-0.002, 0.002, -0.005, 0.005, -0.01, 0.01, -0.02, 0.02)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        out = np.array(true, dtype=np.float64)
        for channel, scale in ((0, strength), (2, -strength)):
            out[channel] = _scaled_about_middle(true[channel], 1.0 + scale)
        return out


class Vignetting(Maker):
    """Intention: light falling off toward the edges (or brighter edges, the other way) — times 1 - strength * r^2."""

    name = "vignetting"
    strengths = (0.05, -0.05, 0.1, -0.1, 0.2, -0.2, 0.4, -0.4)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        return np.clip(true * (1.0 - strength * _radius_squared(*true.shape[1:]))[None], 0.0, 1.0)


class Flare(Maker):
    """Intention: light scattered in the lens — a wide glow from the bright parts added on."""

    name = "flare"
    strengths = (0.03, 0.06, 0.12, 0.25)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        bright = np.clip(true.mean(axis=0) - 0.7, 0.0, None) / 0.3
        glow = _disk_blur(bright[None], 0.15 * math.hypot(*true.shape[1:]))[0]
        return np.clip(true + strength * glow[None], 0.0, 1.0)


class LightHalo(Maker):
    """Intention (Andrew, 2026-10-28: "We need to add light sources and halos, and those need to be trained as well";
    BUILD_LOG 893): the halo round each light source — its own shape glowing tight round it (light caught in the lens
    and the sensor near the source), not flare's wide wash. How wide and how strong rise with the strength."""

    name = "light halo"
    strengths = (0.1, 0.2, 0.4, 0.8)

    def make(self, true, strength):
        """Intention: the light sources (the brightest parts) glow round their own shape, in their own colour."""
        true = np.asarray(true, dtype=np.float64)
        source = np.clip(true.max(axis=0) - 0.85, 0.0, None) / 0.15
        width = (0.006 + 0.02 * float(strength)) * math.hypot(*true.shape[1:])
        near = _disk_blur(source[None], width * 0.5)[0]
        far = _disk_blur(source[None], width)[0]
        glow = 0.6 * near + 0.4 * far
        colour = _disk_blur(true * source[None], width)
        tint = colour / np.maximum(_disk_blur(source[None], width), 1e-6)
        return np.clip(true + float(strength) * glow[None] * np.clip(tint, 0.0, 1.0), 0.0, 1.0)


class MotionBlur(Maker):
    """Intention: the camera moving while it looks — each pixel the average along a sideways line strength * width / 100 long (under two pixels, that much of a two-pixel line mixed in)."""

    name = "motion blur"
    strengths = (0.2, 0.5, 1.0, 2.0, 4.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        length = strength * true.shape[2] / 100.0
        if length < 2.0:
            return (1.0 - length / 2.0) * np.asarray(true, dtype=np.float64) + (length / 2.0) * _line_blur(true, 2)
        return _line_blur(true, int(round(length)))


class RollingShutter(Maker):
    """Intention: rows read one after another while moving — each row shifted sideways by strength * width * (row from the middle)."""

    name = "rolling shutter"
    strengths = (-0.005, 0.005, -0.01, 0.01, -0.02, 0.02, -0.05, 0.05)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        _, high, wide = true.shape
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        shift = strength * wide * (yy / max(high - 1, 1) - 0.5)
        return read_planes(true, yy, xx + shift)


class SensorNoise(Maker):
    """Intention: the sensor's noise — each value moved by a seeded normal spread of strength, brighter values a little more."""

    name = "sensor noise"
    strengths = (0.005, 0.01, 0.02, 0.04, 0.08)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        rng = np.random.default_rng(int(round(strength * 1e6)))
        spread = strength * (0.5 + np.sqrt(np.clip(true, 0.0, 1.0)))
        return np.clip(true + rng.normal(0.0, 1.0, true.shape) * spread, 0.0, 1.0)


class ColourMosaic(Maker):
    """Intention: one colour per sensor dot (the Bayer pattern), the others guessed from neighbours — mixed in by strength."""

    name = "colour mosaic"
    strengths = (0.25, 0.5, 1.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        return (1.0 - strength) * true + strength * _demosaicked(true)


class Clipping(Maker):
    """Intention: too much or too little light — the picture times 1 + strength (or darker), then cut off at 0 and 1."""

    name = "clipping"
    strengths = (0.1, -0.1, 0.25, -0.25, 0.5, -0.5, 1.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        return np.clip(true * (1.0 + strength), 0.0, 1.0)


class WhiteBalance(Maker):
    """Intention: the light's colour read wrong — red times 1 + strength, blue times 1 - strength."""

    name = "white balance"
    strengths = (0.03, -0.03, 0.08, -0.08, 0.15, -0.15, 0.3, -0.3)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        gains = np.array([1.0 + strength, 1.0, 1.0 - strength])[:, None, None]
        return np.clip(true * gains, 0.0, 1.0)


class ToneCurve(Maker):
    """Intention: the brightness curve bent — every value to the power 1 + strength."""

    name = "tone curve"
    strengths = (0.05, -0.05, 0.15, -0.15, 0.3, -0.3, 0.6, -0.4)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        return np.clip(true, 0.0, 1.0) ** (1.0 + strength)


class Sharpening(Maker):
    """Intention: sharpening's halos — the picture plus strength times its difference from a blur of it."""

    name = "sharpening halos"
    strengths = (0.25, 0.5, 1.0, 2.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        half = 0.5 * math.hypot(*true.shape[1:])
        return np.clip(true + strength * (true - _disk_blur(true, max(1.0, half / 300.0))), 0.0, 1.0)


# Intention (Andrew, 2026-10-27: "We also need something for scaling resolution"; "Then do so"; BUILD_LOG 821): every
# way a picture's resolution is changed, each its own kind (design/plans/RESOLUTION_AND_COMPRESSION_CONCEPTS.md, part
# 1). Strength is how many times smaller it was made, as a share of its own size (never a fixed pixel count).
RESIZE_FACTORS = (1.25, 1.5, 2.0, 3.0, 4.0, 8.0)
# Intention: Pillow's resampling filters by the name each kind goes by.
FILTERS = {"nearest": Image.NEAREST, "area": Image.BOX, "bilinear": Image.BILINEAR, "bicubic": Image.BICUBIC,
           "lanczos": Image.LANCZOS}
# Intention: the filters a picture is resized with (each its own resize kind and upscaled kind).
RESIZED = ("nearest", "bilinear", "bicubic", "lanczos")


def _resized(true: np.ndarray, factor: float, down: str, up: str) -> np.ndarray:
    """Intention: the picture made `factor` times smaller with one filter and back to its size with another."""
    _, high, wide = true.shape
    small = (max(1, int(round(wide / factor))), max(1, int(round(high / factor))))
    out = [np.asarray(Image.fromarray(p.astype(np.float32)).resize(small, FILTERS[down]).resize((wide, high), FILTERS[up]),
                      dtype=np.float64) for p in true]
    return np.clip(np.stack(out), 0.0, 1.0)


class Resize(Maker):
    """Intention: made smaller and back to its size with the same filter both ways; each filter its own kind (nearest:
    jagged steps and dropped lines; bilinear: blur and a little aliasing; bicubic: blur and thin halos; lanczos: sharp,
    ringing at edges). Made smaller by averaging ("area") is the start of every upscaled kind, so it is not a kind
    of its own here (averaged both ways is exactly "upscaled nearest" — measured)."""

    strengths = RESIZE_FACTORS

    def __init__(self, method: str) -> None:
        """Intention: one filter; the kind is named for it ("nearest resize" took the place of "resize jaggies")."""
        self.method = str(method)
        self.name = f"{self.method} resize"

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        return _resized(true, float(strength), self.method, self.method)


class Upscaled(Maker):
    """Intention: only made bigger — the true picture made small cleanly (averaged, as a smaller camera or file would
    hold it), then upscaled with one filter; each filter its own kind. It leaves detail that was never there, guessed."""

    strengths = RESIZE_FACTORS

    def __init__(self, method: str) -> None:
        """Intention: one upscaling filter."""
        self.method = str(method)
        self.name = f"upscaled {self.method}"

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        return _resized(true, float(strength), "area", self.method)


class ColourResolution(Maker):
    """Intention: colour kept at less resolution than brightness — 4:2:2 (colour halved across, strength 1) and 4:2:0
    (halved both ways, strength 2) — colour bleeding at edges."""

    name = "colour resolution"
    strengths = (1.0, 2.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        _, high, wide = true.shape
        pixels = (np.clip(true, 0.0, 1.0) * 255.0).transpose(1, 2, 0)
        ycc = np.asarray(Image.fromarray(np.round(pixels).astype(np.uint8)).convert("YCbCr"), dtype=np.float64)
        small = (max(1, wide // 2), max(1, high // 2) if strength >= 2.0 else high)
        for c in (1, 2):
            plane = Image.fromarray(ycc[..., c].astype(np.float32))
            ycc[..., c] = np.asarray(plane.resize(small, Image.BOX).resize((wide, high), Image.BILINEAR), dtype=np.float64)
        back = Image.fromarray(np.clip(np.round(ycc), 0, 255).astype(np.uint8), mode="YCbCr").convert("RGB")
        return np.asarray(back, dtype=np.float64).transpose(2, 0, 1) / 255.0


class SubPixelShift(Maker):
    """Intention: moved a fraction of a pixel and resampled — soft edges, the picture's phase moved; strength is the
    move down in pixels (across is half of it, the other way)."""

    name = "sub-pixel shift"
    strengths = (0.1, -0.1, 0.2, -0.2, 0.3, -0.3, 0.5, -0.5)
    readings = ("down", "across")

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        _, high, wide = true.shape
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        rows = np.clip(yy - float(strength), 0, high - 1)
        cols = np.clip(xx + 0.5 * float(strength), 0, wide - 1)
        return np.clip(read_planes(true, rows, cols), 0.0, 1.0)

    def parameters(self, strength: float) -> tuple:
        """Intention: the move down and across, each over the largest move."""
        return (float(strength) / 0.5, -0.5 * float(strength) / 0.5)


class ResizeChain(Maker):
    """Intention: two resizes with different filters, one after the other (a picture sized for one place, then
    another) — mixed patterns; strength is how many times smaller the first made it (the second, its square root)."""

    name = "resize chain"
    strengths = RESIZE_FACTORS

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        once = _resized(true, float(strength), "lanczos", "nearest")
        return _resized(once, math.sqrt(float(strength)), "area", "bicubic")


class Compression(Maker):
    """Intention: the file's lossy compression — blocks and smearing; strength is how much is thrown away (JPEG quality 100 - strength)."""

    name = "compression"
    strengths = (10.0, 30.0, 50.0, 70.0, 85.0, 95.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        pixels = (np.clip(true, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8).transpose(1, 2, 0)
        held = io.BytesIO()
        Image.fromarray(pixels).save(held, format="JPEG", quality=int(max(1, 100 - strength)))
        with Image.open(io.BytesIO(held.getvalue())) as back:
            return np.asarray(back.convert("RGB"), dtype=np.float64).transpose(2, 0, 1) / 255.0


# Intention (Andrew, 2026-10-27: "are corruption errors of different kinds if media in there as well?"; "We need to
# get that in there as well"; BUILD_LOG 822): the media itself going wrong after the file is made — each its own kind.
# Each is made the same way every time for the same strength (seeded from it), so a lesson can be made again.


def _seeded(name: str, strength: float) -> np.random.Generator:
    """Intention: the same random choices for the same kind and strength, every time (the frame's `seeded`)."""
    return _seeded_in_frame(name, strength)


class BrokenData(Maker):
    """Intention: bits flipped in the compressed file — everything after a flip decodes wrong (blocks moved, colour
    wrong from there on, streaks); strength is how many bytes of the picture's data are flipped."""

    name = "broken data"
    strengths = (1.0, 2.0, 4.0, 8.0, 16.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        from PIL import ImageFile
        pixels = (np.clip(true, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8).transpose(1, 2, 0)
        held = io.BytesIO()
        Image.fromarray(pixels).save(held, format="JPEG", quality=90)
        data = bytearray(held.getvalue())
        start = data.find(b"\xff\xda") + 12
        end = max(start + 1, len(data) - 2)
        rng = _seeded(self.name, strength)
        for at in sorted(rng.integers(start, end, size=max(1, int(round(float(strength)))))):
            data[int(at)] ^= 1 << int(rng.integers(0, 8))
            if data[int(at)] == 0xFF:
                data[int(at)] = 0xFE  # Intention: never a new marker, so the file still decodes to the end.
        before = ImageFile.LOAD_TRUNCATED_IMAGES
        ImageFile.LOAD_TRUNCATED_IMAGES = True
        try:
            with Image.open(io.BytesIO(bytes(data))) as back:
                out = np.asarray(back.convert("RGB"), dtype=np.float64).transpose(2, 0, 1) / 255.0
        finally:
            ImageFile.LOAD_TRUNCATED_IMAGES = before
        return out if out.shape == true.shape else np.full_like(true, 0.5)


class CutOff(Maker):
    """Intention: the file stops partway — everything below where it stopped is grey, as most readers show it; strength
    is the share of the picture lost."""

    name = "cut-off file"
    strengths = (0.05, 0.1, 0.25, 0.5)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        out = np.array(true, dtype=np.float64)
        out[:, self.lost(true, strength)] = 0.5
        return out

    def lost(self, true, strength):
        """Intention: everything below where the file stopped."""
        _, high, wide = np.shape(true)
        mask = np.zeros((high, wide), dtype=bool)
        mask[high - int(round(high * float(strength))):, :] = True
        return mask


class LostBlocks(Maker):
    """Intention: blocks lost in passing, filled from what was there before and dragged (as a video fills a lost block
    from the last frame); strength is the share of 16-pixel blocks lost."""

    name = "lost blocks"
    strengths = (0.02, 0.05, 0.1, 0.2, 0.3)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        out = np.array(true, dtype=np.float64)
        _, high, wide = out.shape
        size = max(2, min(16, high // 4, wide // 4))
        rows, cols = max(1, high // size), max(1, wide // size)
        rng = _seeded(self.name, strength)
        lost = rng.choice(rows * cols, size=max(1, int(round(rows * cols * float(strength)))), replace=False)
        drag = max(1, size // 2)
        for block in lost:
            r, c = (int(block) // cols) * size, (int(block) % cols) * size
            # Intention: filled from half a block up and to the left (down and to the right at the top or left edge),
            # never from itself.
            fr = r - drag if r >= drag else r + drag
            fc = c - drag if c >= drag else c + drag
            h, w = min(size, high - r, high - fr), min(size, wide - c, wide - fc)
            out[:, r:r + h, c:c + w] = true[:, fr:fr + h, fc:fc + w]
        return out


class RowSlip(Maker):
    """Intention: rows read with the wrong step — each row slipped a little further sideways than the one above, so the
    picture leans and wraps; strength is how many pixels each row slips, over the picture's height."""

    name = "row slip"
    strengths = (0.02, -0.02, 0.05, -0.05, 0.1, -0.1, 0.25, -0.25)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        _, high, wide = true.shape
        out = np.empty_like(np.asarray(true, dtype=np.float64))
        for r in range(high):
            out[:, r, :] = np.roll(true[:, r, :], int(round(r * float(strength) * wide / max(1, high))), axis=1)
        return out


class ChannelMixup(Maker):
    """Intention: the colours read in the wrong order — strength 1 red and blue swapped, 2 the colours turned one place
    (red read as green ...), 3 turned two places; the picture is otherwise whole."""

    name = "channel mixup"
    strengths = (1.0, 2.0, 3.0)
    ORDERS = {1: (2, 1, 0), 2: (1, 2, 0), 3: (2, 0, 1)}

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        order = self.ORDERS[min(3, max(1, int(round(float(strength)))))]  # a strength drawn between steps: the nearest
        return np.array(np.asarray(true, dtype=np.float64)[list(order)])


class DeadAreas(Maker):
    """Intention: blocks gone bad (a bad sector or bad memory) — some solid, some noise; strength is the share of the
    picture's 16-pixel blocks gone."""

    name = "dead areas"
    strengths = (0.01, 0.03, 0.08, 0.15, 0.25)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        out = np.array(true, dtype=np.float64)
        rng = _seeded(self.name + " fill", strength)
        for r, c, size in self._blocks(true, strength):
            part = out[:, r:r + size, c:c + size]
            part[...] = rng.random(part.shape) if rng.random() < 0.5 else rng.random((3, 1, 1))
        return out

    def lost(self, true, strength):
        """Intention: the blocks gone bad."""
        _, high, wide = np.shape(true)
        mask = np.zeros((high, wide), dtype=bool)
        for r, c, size in self._blocks(true, strength):
            mask[r:r + size, c:c + size] = True
        return mask

    def _blocks(self, true, strength) -> list:
        """Intention: the bad blocks as (row, column, size), the same for the same strength and size."""
        _, high, wide = np.shape(true)
        size = max(2, min(16, high // 4, wide // 4))
        rows, cols = max(1, high // size), max(1, wide // size)
        rng = _seeded(self.name, strength)
        picked = rng.choice(rows * cols, size=max(1, int(round(rows * cols * float(strength)))), replace=False)
        return [((int(b) // cols) * size, (int(b) % cols) * size, size) for b in picked]


class WrongWidth(Maker):
    """Intention: the file's size read wrong — its pixels laid out at a width off by a few, so the picture comes out
    in diagonal stripes; strength is how many pixels too wide (or narrow) it is read."""

    name = "wrong width"
    strengths = (1.0, -1.0, 2.0, -2.0, 4.0, -4.0, 8.0, -8.0)

    def make(self, true, strength):
        """Intention: this kind's error, as its class note says, on the true picture at this strength."""
        channels, high, wide = true.shape
        width = max(1, wide + int(round(float(strength))))
        out = []
        for plane in np.asarray(true, dtype=np.float64):
            flat = plane.reshape(-1)
            rows = int(math.ceil(flat.size / width))
            laid = np.full(rows * width, 0.5)
            laid[:flat.size] = flat
            laid = laid.reshape(rows, width)
            fitted = np.full((high, wide), 0.5)
            fitted[:min(high, rows), :min(wide, width)] = laid[:high, :wide]
            out.append(fitted)
        return np.stack(out)


# Intention: the order light travels — the lens, movement, the sensor, processing, the file — then the media going
# wrong after it (BUILD_LOG 822).
MAKERS = (LensBending(), Defocus(), ColourFringing(), Vignetting(), Flare(), LightHalo(), MotionBlur(), RollingShutter(),
          SensorNoise(), ColourMosaic(), Clipping(), WhiteBalance(), ToneCurve(), Sharpening(),
          *(Resize(method) for method in RESIZED), *(Upscaled(method) for method in RESIZED),
          ColourResolution(), SubPixelShift(), ResizeChain(), Compression(),
          BrokenData(), CutOff(), LostBlocks(), RowSlip(), ChannelMixup(), DeadAreas(), WrongWidth())
BY_NAME = {maker.name: maker for maker in MAKERS}


def _radius_squared(high: int, wide: int) -> np.ndarray:
    """Intention: each pixel's distance from the middle, squared, in half-diagonals."""
    half = 0.5 * math.hypot(high - 1, wide - 1)
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    return (((yy - (high - 1) / 2.0) / half) ** 2) + (((xx - (wide - 1) / 2.0) / half) ** 2)


def _scaled_about_middle(plane: np.ndarray, scale: float) -> np.ndarray:
    """Intention: a plane made bigger (scale > 1) or smaller about its middle, read exactly between pixels."""
    high, wide = plane.shape
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    cy, cx = (high - 1) / 2.0, (wide - 1) / 2.0
    return _read(plane, cy + (yy - cy) / scale, cx + (xx - cx) / scale)


def _sum_under(plane: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Intention: the kernel-weighted sum around every pixel, same size (FFT), counting only pixels inside the picture."""
    high, wide = plane.shape
    kh, kw = kernel.shape
    size = (high + kh - 1, wide + kw - 1)
    full = np.fft.irfft2(np.fft.rfft2(plane, size) * np.fft.rfft2(kernel, size), size)
    return full[kh // 2:kh // 2 + high, kw // 2:kw // 2 + wide]


def _blur_with(picture: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Intention: each channel averaged under the kernel, the edges counting only real pixels."""
    count = _sum_under(np.ones(picture.shape[1:]), kernel)
    return np.stack([_sum_under(p, kernel) for p in picture]) / np.maximum(count, 1e-12)[None]


def _disk_blur(picture: np.ndarray, radius: float) -> np.ndarray:
    """Intention: each pixel the average of a disk of `radius` pixels; under one pixel, that much of the one-pixel disk mixed in (so a faint blur on a small picture still blurs)."""
    picture = np.asarray(picture, dtype=np.float64)
    if radius <= 0.0:
        return np.array(picture)
    if radius < 1.0:
        return (1.0 - radius) * picture + radius * _blur_with(picture, np.array([[0.0, 1.0, 0.0], [1.0, 1.0, 1.0], [0.0, 1.0, 0.0]]))
    k = int(math.ceil(radius))
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    return _blur_with(np.asarray(picture, dtype=np.float64), (yy * yy + xx * xx <= radius * radius).astype(np.float64))


def _line_blur(picture: np.ndarray, length: int) -> np.ndarray:
    """Intention: each pixel the average of a sideways line `length` pixels long."""
    if length <= 1:
        return np.array(picture, dtype=np.float64)
    return _blur_with(np.asarray(picture, dtype=np.float64), np.ones((1, int(length))))


def _demosaicked(true: np.ndarray) -> np.ndarray:
    """Intention: the picture as a Bayer sensor sees it (RGGB, one colour per dot), each missing colour the average of its neighbours that have it."""
    _, high, wide = true.shape
    yy, xx = np.mgrid[0:high, 0:wide]
    masks = [((yy % 2 == 0) & (xx % 2 == 0)), ((yy + xx) % 2 == 1), ((yy % 2 == 1) & (xx % 2 == 1))]
    near = np.ones((3, 3))
    out = []
    for channel, mask in enumerate(masks):
        have = mask.astype(np.float64)
        total = _sum_under(true[channel] * have, near)
        count = _sum_under(have, near)
        out.append(np.where(mask, true[channel], total / np.maximum(count, 1e-12)))
    return np.clip(np.stack(out), 0.0, 1.0)
