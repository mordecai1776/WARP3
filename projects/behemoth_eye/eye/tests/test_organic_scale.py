# WARP2/projects/behemoth_eye/eye/tests/test_organic_scale.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_organic_scale.py
#  Description: Unit tests for OrganicScaleScheduler and its integration
#               into EyePictures._next_training_size.
# ============================================================================
import sys
from pathlib import Path
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.organic_scale import (
    BASE_RUNGS,
    EXTENDED_RUNGS,
    OrganicScaleScheduler,
)
from behemoth_eye.eye.warp_pictures import DRAWN, EyePictures, SIZE_SWEEP


def test_organic_scheduler_harmonic_breathing():
    sched = OrganicScaleScheduler()
    trials = {str(s): 1 for s in EXTENDED_RUNGS}
    errors = {str(s): 0.05 for s in EXTENDED_RUNGS}

    # Track sequence across 15 rounds
    sequence = [
        sched.choose_size(trials, errors, step=r, allow_extended=True)
        for r in range(1, 16)
    ]
    # Check that it visits coarse (32 or 48), mid (64 or 80), and fine (>= 96)
    coarse_found = any(s in (32, 48) for s in sequence)
    mid_found = any(s in (64, 80) for s in sequence)
    fine_found = any(s >= 96 for s in sequence)

    assert coarse_found, f"Should visit coarse rungs: {sequence}"
    assert mid_found, f"Should visit mid rungs: {sequence}"
    assert fine_found, f"Should visit fine rungs: {sequence}"


def test_organic_scheduler_reactive_blur_boost():
    sched = OrganicScaleScheduler()
    trials = {str(s): 1 for s in EXTENDED_RUNGS}
    errors = {str(s): 0.05 for s in EXTENDED_RUNGS}

    # Under blur, choices should be heavily weighted towards high resolutions
    blurry_health = {"high_freq": 0.04, "entropy": 0.80, "contrast_std": 0.25}
    blurry_sequence = [
        sched.choose_size(trials, errors, step=r, health=blurry_health, allow_extended=True)
        for r in range(1, 10)
    ]
    mean_blurry = np.mean(blurry_sequence)

    # Under normal condition
    normal_sequence = [
        sched.choose_size(trials, errors, step=r, allow_extended=True)
        for r in range(1, 10)
    ]
    mean_normal = np.mean(normal_sequence)

    assert mean_blurry >= mean_normal, f"Blurry mean {mean_blurry} should >= normal mean {mean_normal}"
    assert any(s >= 112 for s in blurry_sequence), f"Should reach 112+ on blur: {blurry_sequence}"


def test_organic_scheduler_reactive_uncertainty_dive():
    sched = OrganicScaleScheduler()
    trials = {str(s): 1 for s in EXTENDED_RUNGS}
    errors = {str(s): 0.05 for s in EXTENDED_RUNGS}

    # Under high uncertainty / boundary ambiguity, choices should dive into coarse rungs to ground silhouette
    uncertain_health = {"uncertainty": 0.50, "high_freq": 0.15, "entropy": 0.80}
    uncertain_sequence = [
        sched.choose_size(trials, errors, step=r, health=uncertain_health, allow_extended=True)
        for r in range(1, 10)
    ]
    mean_uncertain = np.mean(uncertain_sequence)

    normal_sequence = [
        sched.choose_size(trials, errors, step=r, allow_extended=True)
        for r in range(1, 10)
    ]
    mean_normal = np.mean(normal_sequence)

    assert mean_uncertain <= mean_normal, f"Uncertain mean {mean_uncertain} should <= normal mean {mean_normal}"
    assert any(s in (32, 48) for s in uncertain_sequence), f"Should dive to coarse: {uncertain_sequence}"


def test_organic_scheduler_curiosity_exploration():
    sched = OrganicScaleScheduler()
    trials = {str(s): 1 for s in BASE_RUNGS}
    errors = {str(s): s / 1000 for s in BASE_RUNGS}

    for i in range(30):
        s = sched.choose_size(trials, errors, step=6 + i, allow_extended=False)
        trials[str(s)] += 1
        errors[str(s)] = s / 1000

    # Ensure no scale in BASE_RUNGS is starved
    for side in BASE_RUNGS:
        assert trials[str(side)] > 1, f"Rung {side} was starved: {trials}"


def test_eye_pictures_integration():
    model = object.__new__(EyePictures)
    model.longest = DRAWN
    model.size_trials = {}
    model.size_errors = {}

    # 1. Initial sweep: visits each in SIZE_SWEEP in order
    for side in SIZE_SWEEP:
        assert model._next_training_size() == side
        model.record_size_error(side, side / 1000)

    # 2. Immediately after sweep, picks worst (128)
    assert model._next_training_size() == 128

    # 3. Next 30 rounds with organic scheduler
    for _ in range(30):
        side = model._next_training_size()
        model.record_size_error(side, side / 1000)
    assert all(model.size_trials[str(side)] > 1 for side in SIZE_SWEEP)

    # 4. Explicit requested size is always authoritative
    assert model._next_training_size(requested=256) == 256
    assert model._next_training_size(requested=512) == 512
