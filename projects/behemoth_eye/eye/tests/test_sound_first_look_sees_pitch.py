# WARP3/projects/behemoth_eye/eye/tests/test_sound_first_look_sees_pitch.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_sound_first_look_sees_pitch.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye, Metadata, ladder/looks.py);
#              numpy, torch.
#  Description:
#    A long sound clip (4096 samples at 16 kHz) previously got only a single
#    64-point whole-clip look (Nyquist ~125 Hz), aliasing away audible pitch
#    (2832.4). With `detail_first_looks`, pure time-axis sounds longer than
#    the retina also get a sample-rate (step=1.0) local look around their
#    peak-energy sample (and a geometric-midpoint look for very long clips),
#    so a single concept pair separates high pitch (1760 Hz) from low pitch
#    (220 Hz) cleanly on unseen clips.
#  User intention (Andrew, 2026-12-09; OPEN_WORK 2832.4): remove the 64-point
#    first-look pitch ceiling on sound.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.looks import detail_first_looks  # noqa: E402


# Intention: detail first looks adds sample rate look for long sounds.
def test_detail_first_looks_adds_sample_rate_look_for_long_sounds():
    time_shape = Shape(0, True)
    short = detail_first_looks("data", 0, (64,), time_shape)
    assert len(short) == 1
    medium = detail_first_looks("data", 0, (1024,), time_shape, peak=500.0)
    assert len(medium) == 2 and medium[-1].step == (1.0,)
    long_clip = detail_first_looks("data", 0, (44100,), time_shape, peak=10000.0)
    assert len(long_clip) == 3 and long_clip[-1].step == (1.0,)


def test_sound_concept_separates_high_and_low_pitch_on_long_clip():
    """220 Hz vs 1760 Hz on a 4096-sample clip at 16 kHz is cleanly learned through the multi-scale first look."""
    eye = Eye(slots=4, device="cpu")
    eye.define("high_pitch", "high frequency tone", "Andrew")
    sr = 16000.0
    t = np.arange(4096, dtype=np.float64) / sr
    rng = np.random.default_rng(19)

    # Intention: the made-up stand-in's make tone, giving the code under test only what this test needs.
    def make_tone(hz: float):
        phase = rng.uniform(0.0, 2.0 * np.pi)
        wave = np.sin(2.0 * np.pi * hz * t + phase).reshape(1, -1).astype(np.float32)
        return eye.heads.take("sound samples", wave, Metadata("sound samples", rates={"time": sr}))

    rows, labels = [], []
    for _ in range(16):
        hi_in = eye.lesson(make_tone(1760.0))["inputs"]
        lo_in = eye.lesson(make_tone(220.0))["inputs"]
        # Use the fine-scale (step=1.0) look row (the last data look: index 2 on 4096 samples).
        rows.append(hi_in[2])
        labels.append(True)
        rows.append(lo_in[2])
        labels.append(False)
    batch = torch.stack(rows)
    for _ in range(80):
        eye.teach_rows("high_pitch", batch, labels)

    hits, total = 0, 16
    for _ in range(total // 2):
        hi_row = eye.lesson(make_tone(1760.0))["inputs"][2:3]
        lo_row = eye.lesson(make_tone(220.0))["inputs"][2:3]
        s_hi = float(eye.concepts.pairs["high_pitch"].strength(hi_row)[0])
        s_lo = float(eye.concepts.pairs["high_pitch"].strength(lo_row)[0])
        hits += int(s_hi > 0.0) + int(s_lo <= 0.0)
    assert hits / total >= 0.85, f"expected pitch accuracy >= 0.85 on 4096-sample clips, got {hits}/{total}"
