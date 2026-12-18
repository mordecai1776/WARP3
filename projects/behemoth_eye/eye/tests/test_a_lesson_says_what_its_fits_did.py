# WARP3/projects/behemoth_eye/eye/tests/test_a_lesson_says_what_its_fits_did.py
# Pathway   : projects/behemoth_eye/eye/tests/test_a_lesson_says_what_its_fits_did.py
#
# Used by   : run_tests (PREFLIGHT), CHECK_FIXES.bat
# Uses      : projects/behemoth_eye/eye/lesson_look.py (Fits)
#
# Description: holds the law that a lesson hands back what its looks' fits did - how many looks fitted the label's
# concept, how many steps that took, and how many more of the kept rows it had right afterwards.
#
# User intention (Andrew, 2026-12-16): "an indication that the eye is training on all of the modalities", "but is it
# learning all of them". Nothing said whether a label's concept was fitted at all, so neither question could be
# answered from the outside. Now every lesson says it, in every modality.
from projects.behemoth_eye.eye.lesson_look import Fits


def test_a_lesson_that_fitted_nothing_says_so():
    """Intention: a check row, or a label with no pair yet, fits nothing - and that is said, not hidden."""
    fits = Fits()
    fits.saw(None)
    fits.saw(None)
    said = fits.said()
    assert said["looks"] == len(("one", "another")) and said["fitted"] == 0 and said["steps"] == 0
    assert said["rose"] == 0 and said["why"] == ""


def test_the_fits_of_a_lesson_are_added_up():
    """Intention: a lesson's looks say one thing together - the steps in all, and how much better the concept got.
    What it had right is a SHARE of the rows, so the lesson's is the mean of them, never their sum."""
    fits = Fits()
    fits.saw({"steps": 12, "right_before": 0.0, "right_after": 0.5, "why": "stopped rising", "node": {"steps": 2}})
    fits.saw({"steps": 8, "right_before": 0.5, "right_after": 1.0, "why": "the turn ended"})
    said = fits.said()
    assert said["fitted"] == len(("one", "another")) and said["steps"] == 20
    assert said["right_before"] == 0.25 and said["right_after"] == 0.75 and said["rose"] == 0.5
    assert said["nodes_fitted"] == 1 and said["why"] == "the turn ended"


def test_a_share_under_a_half_is_not_lost():
    """Intention (BUILD_LOG 3020): one row right of three is 0.3333, not nothing - the defect this test holds shut."""
    fits = Fits()
    fits.saw({"steps": 3, "right_before": 0.0, "right_after": 0.3333})
    assert fits.said()["right_after"] == 0.3333 and fits.said()["rose"] == 0.3333


def test_a_fit_that_says_nothing_about_its_steps_is_still_a_fit():
    """Intention: a fit with nothing in it counts as fitted and adds nothing - no number is guessed for it."""
    fits = Fits()
    fits.saw({})
    said = fits.said()
    assert said["fitted"] == 1 and said["steps"] == 0 and said["rose"] == 0
