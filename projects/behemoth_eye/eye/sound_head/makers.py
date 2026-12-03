# WARP3/projects/behemoth_eye/eye/sound_head/makers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/sound_head/makers.py
#  Used by   : sound_head/plug.py (TRAVEL), sound_head/tests.
#  Uses      : eye/true_input/makers.py (Maker, Stage, Travel, seeded,
#              strongest_first); numpy; (stdlib) math.
#  Description:
#    Every kind of sound error, made exactly from a true sound, in the order
#    sound travels: the SOURCE (too quiet, too loud), the ROOM (echo,
#    reverberation, distance), the MICROPHONE (proximity, clipping, handling
#    rumble, hiss), the MAINS (hum), SAMPLING (a lower rate, fewer bits,
#    dropouts), PROCESSING (compression, a tone tilt, a speed change, a gate),
#    the FILE (cut off, lost blocks, a wrong rate, a level offset). A sound
#    is (channels, samples), signed, -1..1, at a rate the plug carries. Each
#    maker is arithmetic on the true sound, so each lesson's answer is exact;
#    where one needs randomness it is seeded from the strength. A strength
#    that moves samples in time (echo, speed, a wrong rate, dropouts) says
#    how far (`moves`, in samples), as the picture makers say in pixels. No
#    sample rate is set here: time is measured in shares of the sound's
#    length, and frequencies in shares of the rate (`of_rate`).
#  User intention (Andrew, 2026-10-26): "we need to cover all error types";
#    2026-10-29: the picture head's shape "for each modality".
# ============================================================================
"""Every kind of sound error, made exactly from a true sound."""
from __future__ import annotations

import math

import numpy as np

from ..true_input.makers import Maker, Stage, Travel, seeded


def _read(signal: np.ndarray, where: np.ndarray) -> np.ndarray:
    """Intention: a channel read exactly between samples (straight lines), nought outside the sound."""
    n = signal.shape[-1]
    lo = np.floor(where).astype(np.int64)
    frac = where - lo
    inside = (where >= 0.0) & (where <= n - 1)
    a = signal[np.clip(lo, 0, n - 1)]
    b = signal[np.clip(lo + 1, 0, n - 1)]
    return np.where(inside, a * (1.0 - frac) + b * frac, 0.0)


def _each(sound: np.ndarray, one) -> np.ndarray:
    """Intention: the same thing done to every channel."""
    return np.stack([one(np.asarray(channel, dtype=np.float64)) for channel in sound])


def _one_pole_low(signal: np.ndarray, share_of_rate: float) -> np.ndarray:
    """Intention: a gentle low-pass — each sample pulled toward the one before by a share worked out from the cut-off,
    given as a share of the rate (0 keeps everything, 0.5 is the top)."""
    share = max(1e-6, min(0.999999, float(share_of_rate)))
    a = math.exp(-2.0 * math.pi * share)
    try:
        from scipy.signal import lfilter
        return lfilter([1.0 - a], [1.0, -a], signal)
    except ImportError:
        # Intention: the same filter without scipy — a sample at a time; exact, only slower.
        out = np.empty_like(signal)
        last = 0.0
        for i, x in enumerate(signal):
            last = (1.0 - a) * x + a * last
            out[i] = last
        return out


def _one_pole_high(signal: np.ndarray, share_of_rate: float) -> np.ndarray:
    """Intention: what the low-pass takes away — the high part."""
    return signal - _one_pole_low(signal, share_of_rate)


# -- the source -------------------------------------------------------------

class Level(Maker):
    """Intention: the source too quiet or too loud — the sound scaled (signed: below 0 quieter, above louder)."""

    name, strengths = "level", (-0.75, -0.5, -0.25, 0.25, 0.5, 0.75)
    readings = ("strength", "how much", "gain")

    def make(self, true, strength):
        return np.asarray(true, dtype=np.float64) * (2.0 ** (2.0 * float(strength)))

    def parameters(self, strength):
        return (*super().parameters(strength), float(strength))


# -- the room ---------------------------------------------------------------

class Echo(Maker):
    """Intention: one reflection — the sound again, later and fainter; the delay a share of the length (strength),
    the reflection half as loud."""

    name, strengths = "echo", (0.02, 0.05, 0.1, 0.2)
    readings = ("strength", "how much", "delay")

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        n = true.shape[-1]
        delay = int(round(float(strength) * n))
        out = np.array(true)
        if 0 < delay < n:
            out[..., delay:] += 0.5 * true[..., :n - delay]
        return out

    def moves(self, strength, *size):
        return int(round(float(strength) * size[-1])) if size else None

    def parameters(self, strength):
        return (*super().parameters(strength), float(strength))


class Reverberation(Maker):
    """Intention: the room ringing — many fading reflections (an exponential tail over a share of the length)."""

    name, strengths = "reverberation", (0.05, 0.1, 0.2, 0.4)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        n = true.shape[-1]
        tail = max(1, int(round(float(strength) * n)))
        t = np.arange(tail, dtype=np.float64)
        kernel = np.exp(-6.0 * t / tail)
        kernel[0] = 1.0
        kernel[1:] *= 0.3
        kernel /= kernel.sum()
        size = n + tail - 1
        return _each(true, lambda ch: np.fft.irfft(np.fft.rfft(ch, size) * np.fft.rfft(kernel, size), size)[:n])


class Distance(Maker):
    """Intention: the source far away — quieter and duller (the highs lost first), the strength how far."""

    name, strengths = "distance", (0.25, 0.5, 0.75, 1.0)

    def make(self, true, strength):
        s = float(strength)
        cut = 0.45 * (1.0 - s) + 0.02
        return _each(np.asarray(true, dtype=np.float64), lambda ch: _one_pole_low(ch, cut)) * (1.0 - 0.6 * s)


# -- the microphone ----------------------------------------------------------

class Proximity(Maker):
    """Intention: the microphone too close — the lows swell (the low part added back)."""

    name, strengths = "proximity", (0.25, 0.5, 1.0)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        return true + float(strength) * _each(true, lambda ch: _one_pole_low(ch, 0.01))


class Clipping(Maker):
    """Intention: the microphone or the stage overdriven — everything past a ceiling flattened; what was past it is lost."""

    name, strengths = "clipping", (0.9, 0.7, 0.5, 0.3)

    def make(self, true, strength):
        return np.clip(np.asarray(true, dtype=np.float64), -float(strength), float(strength))

    def lost(self, true, strength):
        return np.any(np.abs(np.asarray(true, dtype=np.float64)) > float(strength), axis=0)


class HandlingRumble(Maker):
    """Intention: the microphone handled — a slow, low wobble added (seeded)."""

    name, strengths = "handling rumble", (0.05, 0.1, 0.2)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        n = true.shape[-1]
        noise = seeded(self.name, strength).standard_normal(n)
        rumble = _one_pole_low(noise, 0.002)
        rumble *= float(strength) / (np.max(np.abs(rumble)) or 1.0)
        return true + rumble[None, :]


class Hiss(Maker):
    """Intention: the microphone's own noise — white noise at this level (seeded)."""

    name, strengths = "hiss", (0.01, 0.03, 0.1)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        return true + float(strength) * seeded(self.name, strength).standard_normal(true.shape)


# -- the mains --------------------------------------------------------------

class Hum(Maker):
    """Intention: the mains heard — one steady tone at a low share of the rate (the plug says which share the mains
    is at that rate; here the tone's own share is the parameter), at this level."""

    name, strengths = "hum", (0.02, 0.05, 0.1)
    # Intention: the hum's frequency as a share of the rate; 50 or 60 Hz at common rates is near this. The plug may
    # set it from the rate it knows.
    share_of_rate = 60.0 / 44100.0

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        t = np.arange(true.shape[-1], dtype=np.float64)
        return true + float(strength) * np.sin(2.0 * math.pi * self.share_of_rate * t)[None, :]


# -- sampling ---------------------------------------------------------------

class LowerRate(Maker):
    """Intention: sampled at a lower rate and brought back — only every k-th sample kept, the rest drawn straight
    between them (what was between is lost to the fine detail)."""

    name, strengths = "lower rate", (8, 4, 2)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        k = max(1, int(strength))
        n = true.shape[-1]
        kept = np.arange(0, n, k, dtype=np.float64)
        where = np.arange(n, dtype=np.float64)
        return _each(true, lambda ch: np.interp(where, kept, ch[::k]))


class FewerBits(Maker):
    """Intention: fewer bits — every sample rounded to the nearest of 2**bits levels."""

    name, strengths = "fewer bits", (3, 4, 6, 8)

    def make(self, true, strength):
        levels = 2.0 ** int(strength) / 2.0
        return np.round(np.asarray(true, dtype=np.float64) * levels) / levels


class Dropouts(Maker):
    """Intention: samples lost on the way — stretches set to nought (seeded places); the strength the share lost."""

    name, strengths = "dropouts", (0.01, 0.03, 0.1)

    def _gone(self, n: int, strength: float) -> np.ndarray:
        gone = np.zeros(n, dtype=bool)
        rng = seeded(self.name, strength)
        length = max(1, int(round(0.01 * n)))
        count = max(1, int(round(float(strength) * n / length)))
        for start in rng.integers(0, max(1, n - length), size=count):
            gone[int(start):int(start) + length] = True
        return gone

    def make(self, true, strength):
        true = np.array(true, dtype=np.float64)
        gone = self._gone(true.shape[-1], strength)
        true[..., gone] = 0.0
        return true

    def lost(self, true, strength):
        return self._gone(np.asarray(true).shape[-1], strength)


# -- processing -------------------------------------------------------------

class Compression(Maker):
    """Intention: the loud made quieter and the quiet louder (a soft curve), the strength how hard."""

    name, strengths = "compression", (0.25, 0.5, 0.75)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        power = 1.0 - 0.7 * float(strength)
        return np.sign(true) * np.abs(true) ** power


class ToneTilt(Maker):
    """Intention: the tone tilted — the highs lifted and the lows lowered (above 0) or the other way (below)."""

    name, strengths = "tone tilt", (-0.75, -0.5, 0.5, 0.75)

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        low = _each(true, lambda ch: _one_pole_low(ch, 0.02))
        high = true - low
        s = float(strength)
        return low * (1.0 - s) + high * (1.0 + s)


class Speed(Maker):
    """Intention: played faster or slower (and so higher or lower) — the time axis scaled about the start, read
    exactly between samples; the end runs past the sound (lost) when faster, and is nought when slower."""

    name, strengths = "speed", (-0.2, -0.1, -0.05, 0.05, 0.1, 0.2)
    readings = ("strength", "how much", "factor")

    def make(self, true, strength):
        true = np.asarray(true, dtype=np.float64)
        n = true.shape[-1]
        factor = 2.0 ** float(strength)
        where = np.arange(n, dtype=np.float64) * factor
        return _each(true, lambda ch: _read(ch, where))

    def moves(self, strength, *size):
        return int(round(abs(2.0 ** float(strength) - 1.0) * size[-1])) if size else None

    def lost(self, true, strength):
        n = np.asarray(true).shape[-1]
        where = np.arange(n, dtype=np.float64) * 2.0 ** float(strength)
        return where > n - 1

    def parameters(self, strength):
        return (*super().parameters(strength), 2.0 ** float(strength) - 1.0)


class Gate(Maker):
    """Intention: a noise gate — everything quieter than a floor silenced (what was there is lost)."""

    name, strengths = "gate", (0.02, 0.05, 0.1)

    def make(self, true, strength):
        true = np.array(true, dtype=np.float64)
        true[np.abs(true) < float(strength)] = 0.0
        return true

    def lost(self, true, strength):
        return np.all(np.abs(np.asarray(true, dtype=np.float64)) < float(strength), axis=0)


# -- the file ---------------------------------------------------------------

class CutOff(Maker):
    """Intention: the file ends early — the last share nought (lost)."""

    name, strengths = "cut off", (0.05, 0.1, 0.25)

    def make(self, true, strength):
        true = np.array(true, dtype=np.float64)
        n = true.shape[-1]
        true[..., n - int(round(float(strength) * n)):] = 0.0
        return true

    def lost(self, true, strength):
        n = np.asarray(true).shape[-1]
        return np.arange(n) >= n - int(round(float(strength) * n))


class LostBlocks(Maker):
    """Intention: blocks of the file gone — whole stretches nought in seeded places, longer than dropouts."""

    name, strengths = "lost blocks", (0.05, 0.1, 0.2)

    def _gone(self, n: int, strength: float) -> np.ndarray:
        gone = np.zeros(n, dtype=bool)
        rng = seeded(self.name, strength)
        length = max(1, int(round(0.05 * n)))
        count = max(1, int(round(float(strength) * n / length)))
        for start in rng.integers(0, max(1, n - length), size=count):
            gone[int(start):int(start) + length] = True
        return gone

    def make(self, true, strength):
        true = np.array(true, dtype=np.float64)
        true[..., self._gone(true.shape[-1], strength)] = 0.0
        return true

    def lost(self, true, strength):
        return self._gone(np.asarray(true).shape[-1], strength)


class WrongRate(Maker):
    """Intention: the file says a rate it was not recorded at — the same samples played at the wrong speed; exactly
    the speed error, but born in the file, so its own kind (the two are told apart by the metadata side)."""

    name, strengths = "wrong rate", (-0.5, -0.25, 0.25, 0.5)
    readings = ("strength", "how much", "factor")

    def make(self, true, strength):
        return Speed().make(true, strength)

    def moves(self, strength, *size):
        return Speed().moves(strength, *size)

    def lost(self, true, strength):
        return Speed().lost(true, strength)

    def parameters(self, strength):
        return (*super().parameters(strength), 2.0 ** float(strength) - 1.0)


class Offset(Maker):
    """Intention: a level offset (DC) — every sample moved up or down by the strength."""

    name, strengths = "offset", (-0.2, -0.1, 0.1, 0.2)

    def make(self, true, strength):
        return np.asarray(true, dtype=np.float64) + float(strength)


# Intention: the way sound travels, stage by stage — the order the lesson well takes the kinds in.
TRAVEL = Travel((
    Stage("the source", (Level(),)),
    Stage("the room", (Echo(), Reverberation(), Distance())),
    Stage("the microphone", (Proximity(), Clipping(), HandlingRumble(), Hiss())),
    Stage("the mains", (Hum(),)),
    Stage("sampling", (LowerRate(), FewerBits(), Dropouts())),
    Stage("processing", (Compression(), ToneTilt(), Speed(), Gate())),
    Stage("the file", (CutOff(), LostBlocks(), WrongRate(), Offset())),
))
MAKERS = TRAVEL.makers()
BY_NAME = TRAVEL.by_name()
