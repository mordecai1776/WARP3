# WARP2/projects/behemoth_eye/eye/sound_head/reading.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/sound_head/reading.py
#  Used by   : sound_head/plug.py (reading, state, local), sound_head/tests.
#  Uses      : eye/errors/picture_reading.py (METADATA — the same room for
#              metadata numbers every head keeps); numpy, torch.
#  Description:
#    What a reading pair sees of a WHOLE sound (SoundWide): a fixed set of
#    numbers, worked out from the sound itself at any length and any rate,
#    each near -1..1 — the picture head's rings and quarters, for time and
#    frequency:
#      * part by part along the time (PARTS): the level and the share of
#        high against low in each part, against the whole — so a change
#        over time (an echo's tail, a cut off end, a gate) shows as parts
#        differing;
#      * band by band up the frequency (BANDS, octaves up from the top, so
#        no rate is set): the energy of each band against the whole — a
#        tilt, a lower rate, a hum show here;
#      * the sound's own level, its peak against its level (crest), how much
#        is at the ceiling (clipping), how much is nought (dropouts, a gate),
#        its offset, and the noise floor (its quietest part);
#      * the room kept for metadata (METADATA numbers and a flag), as the
#        picture reading keeps.
#    And the reading around a point of origin (SoundLocal): a sound is a
#    wave, so a sample is known by the wave it sits in — itself and its
#    neighbours by the sample and over the wave's own period there (the
#    zero-crossings around it), with where the sample is — one row per
#    origin, for the origin and value pairs. Simpler than the picture's
#    flower, and the shape of the modality.
#  User intention (Andrew, 2026-10-29): the picture head's shape "for each
#    modality", "keep the same format styles, like the same vibe".
# ============================================================================
"""What is read of a whole sound, and around one point of it."""
from __future__ import annotations

import numpy as np
import torch

from ..errors.picture_reading import METADATA

# Intention: the parts along the time, as shares of the length (the picture's rings, laid along time).
PARTS = ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0))
# Intention: the bands, each an octave, counted down from the top of what the rate can hold — so the same bands mean
# the same thing at any rate: the top octave, the one below, and so on.
BANDS = 6
# Intention: how many numbers in all: parts x 2, bands, six whole-sound numbers, metadata and its flag.
WIDTH = len(PARTS) * 2 + BANDS + 6 + METADATA + 1


def _ratio(value: float, against: float) -> float:
    """Intention: how a value stands against another, as a number near -1..1 (nought when equal)."""
    return float(np.tanh(3.0 * (value / (against + 1e-9) - 1.0)))


def _level(x: np.ndarray) -> float:
    """Intention: the root-mean-square level of some samples; nought for none."""
    return float(np.sqrt(np.mean(np.square(x)))) if x.size else 0.0


def _bands(mono: np.ndarray) -> np.ndarray:
    """Intention: the energy in each octave band down from the top, as shares of the whole energy (sum 1)."""
    spectrum = np.abs(np.fft.rfft(mono)) ** 2
    total = float(spectrum.sum()) + 1e-12
    top = len(spectrum)
    out = []
    hi = top
    for _ in range(BANDS):
        lo = max(1, hi // 2)
        out.append(float(spectrum[lo:hi].sum()) / total)
        hi = lo
    return np.array(out)


class SoundWide:
    """Intention: a sound (and its metadata, when there is any) as WIDTH numbers near -1..1."""

    def of(self, sound: np.ndarray, metadata=None) -> torch.Tensor:
        """Intention: (WIDTH,) — the parts along time, the bands, the whole sound's numbers, and the metadata room."""
        sound = np.asarray(sound, dtype=np.float64)
        mono = sound.mean(axis=0) if sound.ndim == 2 else sound
        n = mono.shape[-1]
        whole = _level(mono)
        whole_high = _level(np.diff(mono)) if n > 1 else 0.0
        out = []
        for a, b in PARTS:
            part = mono[int(a * n):max(int(a * n) + 1, int(b * n))]
            out.append(_ratio(_level(part), whole))
            out.append(_ratio(_level(np.diff(part)) if part.size > 1 else 0.0, whole_high))
        bands = _bands(mono) if n > 1 else np.zeros(BANDS)
        out += [float(np.tanh(3.0 * (b * BANDS - 1.0))) for b in bands]
        peak = float(np.max(np.abs(mono))) if n else 0.0
        out.append(float(np.tanh(whole * 4.0 - 1.0)))                          # the level itself
        out.append(float(np.tanh((peak / (whole + 1e-9)) / 4.0 - 1.0)) if n else 0.0)  # crest
        out.append(float(np.tanh(6.0 * np.mean(np.abs(mono) >= 0.98 * max(peak, 1e-9)) - 0.5)) if n else 0.0)  # at ceiling
        out.append(float(np.tanh(6.0 * np.mean(mono == 0.0) - 0.5)) if n else 0.0)   # nought
        out.append(float(np.tanh(4.0 * np.mean(mono))))                          # offset
        quietest = min((_level(mono[int(a * n):max(int(a * n) + 1, int(b * n))]) for a, b in PARTS), default=0.0)
        out.append(_ratio(quietest, whole))                                       # the noise floor
        room = list(metadata or [])[:METADATA]
        out += [float(v) for v in room] + [0.0] * (METADATA - len(room)) + [1.0 if metadata else 0.0]
        return torch.tensor(out, dtype=torch.float32)


# Intention (Andrew, 2026-10-29: "Giving sound a full flower is not the way to go. We need a simpler concept for it
# that more fits the modality."): a sound is a wave. A sample is known by the wave it sits in — itself and its
# neighbours one sample either side (how the wave is moving there), and the same over ONE PERIOD of that wave: the
# distance between the zero-crossings around the point is the wave's own length there, so the window follows the
# sound, and nothing is set here. How many channels are read (a mono sound is read as the same channel twice).
CHANNELS = 2


def period_at(mono: np.ndarray, where: np.ndarray) -> np.ndarray:
    """Intention: the length of the wave at each point — the gap between the zero-crossings before and after it; where
    there is no crossing on a side, the distance to that end of the sound; at least two samples."""
    mono = np.asarray(mono, dtype=np.float64)
    n = mono.shape[-1]
    sign = np.sign(mono)
    sign[sign == 0] = 1.0
    crossings = np.flatnonzero(sign[1:] != sign[:-1]) + 1
    where = np.asarray(where, dtype=np.float64).reshape(-1)
    if crossings.size == 0:
        return np.full(where.shape, float(max(2, n)))
    after = np.searchsorted(crossings, where, side="right")
    before = after - 1
    start = np.where(before >= 0, crossings[np.clip(before, 0, crossings.size - 1)], 0.0)
    end = np.where(after < crossings.size, crossings[np.clip(after, 0, crossings.size - 1)], float(n - 1))
    return np.maximum(2.0, end - start)


class SoundLocal:
    """Intention: rows for points of a sound — the wave at each point: itself and its neighbours, by the sample and by
    the wave's own period there, with where the point is."""

    def __init__(self) -> None:
        """Intention: how many numbers each point's row has: two widths × three points × the channels, and the place
        (where along the sound, and how long the wave is there as a share of the sound)."""
        self.width = 2 * 3 * CHANNELS + 3

    def rows(self, sound: np.ndarray, where: np.ndarray) -> torch.Tensor:
        """Intention: one row per point (where = (n,) sample positions) of a (channels, samples) sound."""
        sound = np.asarray(sound, dtype=np.float64)
        channels, n = sound.shape
        planes = [sound[min(c, channels - 1)] for c in range(CHANNELS)]
        where = np.asarray(where, dtype=np.float64).reshape(-1)
        period = period_at(sound.mean(axis=0), where)
        seen = []
        for step in (np.ones_like(where), period / 2.0):
            at = where[:, None] + step[:, None] * np.array([-1.0, 0.0, 1.0])[None, :]
            seen += [_read(p, at) for p in planes]
        seen = np.concatenate(seen, axis=1)
        t = (where - (n - 1) / 2.0) / max(1.0, (n - 1) / 2.0)
        place = np.stack([t, t * t, np.tanh(period / max(1.0, n) * 8.0)], axis=1)
        return torch.from_numpy(np.concatenate([seen, place], axis=1)).float()


def _read(signal: np.ndarray, where: np.ndarray) -> np.ndarray:
    """Intention: a channel read exactly between samples, nought outside the sound (the makers' `_read`, for rows)."""
    from .makers import _read as read_one
    return read_one(signal, where)
