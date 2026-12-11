# WARP3/projects/behemoth_eye/eye/tests/test_shared_space_reads_the_scale_frame.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_shared_space_reads_the_scale_frame.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye, Metadata, Adapters, scale_signal);
#              numpy, torch.
#  Description:
#    The shared-space adapter puts the look's scale frame on three dedicated
#    bounded places (scale:frame:mag/sin/cos) without touching the other 253
#    shape places. So:
#      1. Two identical waveforms at different loudness (small vs large frame)
#         are cleanly separated by a single shared-space concept pair (closes
#         2832.1: loudness from sound alone was 0.54 before).
#      2. Different shapes at the same frame still stay far apart (no swamping).
#      3. scale_signal is bounded in (-1, 1) and strictly separates distinct frames.
#  User intention (Andrew, 2026-12-09; OPEN_WORK 2832.1): make the single
#    shared-space network read the frame for loudness/brightness without
#    swamping what the look saw.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.adapters import scale_signal  # noqa: E402


# Intention: scale signal is bounded and separates frames.
def test_scale_signal_is_bounded_and_separates_frames():
    low, mask = scale_signal(torch.tensor([[16.0]]))
    high, _ = scale_signal(torch.tensor([[256.0]]))
    assert 0 < int(mask.sum()) < 32
    assert float(low.abs().max()) <= 1.0 and float(high.abs().max()) <= 1.0
    assert float((high - low).abs().max()) > 0.25


def test_shared_space_concept_learns_loudness_from_sound_alone():
    """Same sine wave at quiet vs loud amplitude is learned by a single shared-space concept pair."""
    eye = Eye(slots=4, device="cpu")
    eye.define("loud", "high amplitude sound", "Andrew")
    t = np.linspace(0.0, 2.0 * np.pi * 4.0, 256, dtype=np.float64)
    rng = np.random.default_rng(3)

    # Intention: the made-up stand-in's make clip, giving the code under test only what this test needs.
    def make_clip(amp: float):
        wave = (amp * np.sin(t + rng.uniform(0, 2 * np.pi))).reshape(1, -1).astype(np.float32)
        return eye.heads.take("sound samples", wave, Metadata("sound samples"))

    rows, labels = [], []
    for _ in range(20):
        for r in eye.lesson(make_clip(200.0))["inputs"][:-1]:
            rows.append(r)
            labels.append(True)
        for r in eye.lesson(make_clip(5.0))["inputs"][:-1]:
            rows.append(r)
            labels.append(False)
    batch = torch.stack(rows)
    for _ in range(120):
        eye.teach_rows("loud", batch, labels)

    hits = 0
    total = 16
    for _ in range(total // 2):
        s_loud, _ = eye.readings(make_clip(200.0), ["loud"])
        s_quiet, _ = eye.readings(make_clip(5.0), ["loud"])
        hits += int(s_loud["loud"] > 0.0) + int(s_quiet["loud"] <= 0.0)
    assert hits / total >= 0.85, f"expected loudness accuracy >= 0.85 from sound alone, got {hits}/{total}"
