# WARP2/projects/behemoth_eye/eye/sound_head/tests/test_sound_makers_are_exact.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/sound_head/tests/test_sound_makers_are_exact.py
#  Used by   : pytest (warp2/run_tests.py).
#  Uses      : eye/sound_head/makers.py, eye/sound_head/reading.py, eye/sound_head/showing.py.
#  Description: every sound maker makes a sound of the same shape, the same every time, different from the truth at
#    every strength; the ones that move samples say how far; the ones that destroy say where; the whole-sound reading
#    is a fixed width at any length and tells a bent sound from its truth (BUILD_LOG 941).
#  User intention (Andrew, 2026-10-26): "we need to cover all error types"; 2026-10-29: "for each modality".
# ============================================================================
"""The sound makers, exact."""
import numpy as np
import pytest

from projects.behemoth_eye.eye.sound_head import makers
from projects.behemoth_eye.eye.sound_head.reading import WIDTH, SoundLocal, SoundWide
from projects.behemoth_eye.eye.sound_head.showing import shown_at, sizes


def _true(n=6000):
    t = np.linspace(0.0, 1.0, n)
    return np.stack([0.4 * np.sin(2 * np.pi * 50 * t) + 0.2 * np.sin(2 * np.pi * 700 * t),
                     0.3 * np.sin(2 * np.pi * 120 * t)])


@pytest.mark.parametrize("maker", makers.MAKERS, ids=[m.name for m in makers.MAKERS])
def test_each_maker_is_exact_same_shaped_and_changes_the_sound(maker):
    true = _true()
    for strength in maker.strengths:
        made = maker.make(true, strength)
        assert made.shape == true.shape and np.all(np.isfinite(made))
        assert np.array_equal(made, maker.make(true, strength)), f"{maker.name} is not the same twice"
        assert len(maker.parameters(strength)) == len(maker.readings)
        lost = maker.lost(true, strength)
        assert lost is None or (lost.shape == true.shape[1:] and lost.dtype == bool)
        # Intention: a maker changes the sound — unless it is one that destroys and this sound has nothing for it
        # to destroy (clipping at 0.9 on a sound that never reaches 0.9), and then it says so: nothing lost.
        nothing_to_destroy = lost is not None and not lost.any()
        assert nothing_to_destroy or not np.allclose(made, true), f"{maker.name} at {strength} changed nothing"


def test_the_movers_say_how_far_in_samples_and_the_rest_say_none():
    n = 6000
    assert makers.Echo().moves(0.1, n) == 600
    assert makers.Speed().moves(0.1, n) == round((2 ** 0.1 - 1) * n)
    assert makers.WrongRate().moves(-0.5, n) == round((1 - 2 ** -0.5) * n)
    assert makers.Hiss().moves(0.1, n) is None and makers.Clipping().moves(0.5, n) is None


def test_the_destroyers_say_exactly_where():
    true = _true()
    gone = makers.CutOff().lost(true, 0.1)
    assert gone.sum() == 600 and gone[-1] and not gone[0]
    made = makers.CutOff().make(true, 0.1)
    assert np.all(made[:, gone] == 0.0) and np.array_equal(made[:, ~gone], true[:, ~gone])
    clipped = makers.Clipping().lost(true, 0.3)
    assert clipped.any() and np.all(np.abs(makers.Clipping().make(true, 0.3)) <= 0.3)


def test_the_whole_sound_reading_is_one_width_at_any_length_and_tells_a_change():
    wide = SoundWide()
    short, long = _true(1000), _true(48000)
    assert wide.of(short).shape == (WIDTH,) == wide.of(long).shape
    assert torch_all_near(wide.of(long))
    plain = wide.of(long).numpy()
    for maker in (makers.ToneTilt(), makers.CutOff(), makers.Offset(), makers.LowerRate()):
        bent = wide.of(maker.make(long, maker.strengths[0])).numpy()
        assert not np.allclose(bent, plain, atol=1e-3), f"{maker.name} is invisible to the reading"
    with_meta = wide.of(long, metadata=[0.5, -0.5]).numpy()
    assert with_meta[-1] == 1.0 and plain[-1] == 0.0 and with_meta[-13] == 0.5


def torch_all_near(t):
    """Intention: every number near -1..1."""
    return bool((t.abs() <= 1.0 + 1e-6).all())


def test_the_local_reading_is_the_wave_at_the_point():
    """Intention (Andrew: a simpler concept that fits sound): one row per point — the sample and its neighbours by the
    sample and by the wave's own period there — and where it is; the period follows the sound, no scale is set."""
    from projects.behemoth_eye.eye.sound_head.reading import period_at
    local = SoundLocal()
    n = 8000
    t = np.arange(n) / n
    pure = np.stack([np.sin(2 * np.pi * 40 * t)])          # 40 waves: a period of 200 samples
    periods = period_at(pure[0], np.array([1000.0, 4000.0]))
    assert np.allclose(periods, 100.0, atol=2.0), "the gap between zero-crossings is half the wave (the sign flips twice a wave)"
    rows = local.rows(pure, np.array([0.0, 3999.5, 7999.0])).numpy()
    assert rows.shape == (3, local.width)
    assert rows[0, -3] < rows[1, -3] < rows[2, -3], "the place runs from the start to the end"
    assert abs(rows[1, -3]) < 1e-6, "the middle is nought"
    slow = np.stack([np.sin(2 * np.pi * 4 * t)])
    assert period_at(slow[0], np.array([4000.0]))[0] > periods[0], "a slower wave is read over a longer window"


def test_a_sound_is_shown_smaller_first_and_last_at_its_own_length():
    """Intention: the ladder 1/8, 1/4, 1/2, own; the truth untouched; a short sound skips the rungs too short for
    the local reading's window."""
    true = _true(8000)
    ladder = sizes(true)
    assert ladder[-1] == 8000 and all(a < b for a, b in zip(ladder, ladder[1:]))
    assert shown_at(true, ladder[0]).shape == (2, ladder[0])
    assert np.array_equal(shown_at(true, 8000), true)
    short = np.stack([np.sin(2 * np.pi * 2 * np.arange(40) / 40)])   # two waves in 40 samples: 10 samples a half-wave
    assert sizes(short) == (10, 20, 40), "shown smaller only while the longest wave keeps two samples"
