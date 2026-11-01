# WARP2/projects/behemoth_eye/eye/sound_head/showing.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/sound_head/showing.py
#  Used by   : the sound head's lessons (coming); sound_head/tests.
#  Uses      : sound_head/makers.py (_read), sound_head/reading.py
#              (period_at — the wave's length at a point); numpy.
#  Description:
#    How a sound is shown for a lesson: the ladder of lengths, smallest
#    first, the last its own — the rate made 1/8, 1/4, 1/2, then its own
#    (as a picture is shown 1/8, 1/4, 1/2, full) — the truth always at its
#    own rate; a rung is skipped when it would leave the sound's longest
#    wave fewer than two samples — the wave would be gone — worked out from
#    the sound itself (no number set here). `shown_at` reads exactly between
#    the samples; the truth is never touched.
#  User intention (Andrew, 2026-10-26: "then lets do that and have a system
#    for it" — the size ladder; 2026-10-29: the same shape for each modality).
# ============================================================================
"""How a sound is shown for a lesson: the length ladder."""
from __future__ import annotations

import numpy as np

from .makers import _read
from .reading import period_at

# Intention: the same rungs the picture's size ladder has (errors/training_size.FACTORS), as rate factors.
FACTORS = (8, 4, 2, 1)


def longest_wave(sound: np.ndarray) -> float:
    """Intention: the longest period in the sound (the widest gap between zero-crossings), in samples — what one wave
    needs to still be a wave when the sound is shown smaller."""
    sound = np.asarray(sound, dtype=np.float64)
    mono = sound.mean(axis=0) if sound.ndim == 2 else sound
    n = mono.shape[-1]
    return float(period_at(mono, np.arange(n, dtype=np.float64)).max()) if n else 2.0


def sizes(sound: np.ndarray) -> tuple:
    """Intention: the lengths a sound is shown at, smallest first, the last its own — a rung skipped when it would
    leave the sound's longest wave fewer than two samples (the wave would no longer be there to read)."""
    n = int(np.asarray(sound).shape[-1])
    wave = longest_wave(sound)
    out = []
    for factor in FACTORS:
        length = max(1, n // factor)
        if factor == 1 or wave / factor >= 2.0:
            out.append(length)
    return tuple(out)


def shown_at(sound: np.ndarray, length: int) -> np.ndarray:
    """Intention: the sound at `length` samples — read exactly between its samples (a lower rate), the truth untouched."""
    sound = np.asarray(sound, dtype=np.float64)
    n = sound.shape[-1]
    if int(length) == n:
        return np.array(sound)
    where = np.linspace(0.0, n - 1, int(length))
    return np.stack([_read(channel, where) for channel in sound])
