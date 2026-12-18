# WARP3/projects/behemoth_eye/eye/tests/test_a_flat_step_is_not_the_end_of_a_fit.py
# Pathway   : projects/behemoth_eye/eye/tests/test_a_flat_step_is_not_the_end_of_a_fit.py
#
# Used by   : run_tests (PREFLIGHT), CHECK_FIXES.bat
# Uses      : projects/behemoth_eye/eye/concept_blocks.py (_fitted)
#
# Description: holds the law that one step which does not lower the mean mistake no longer ends a fit - the fit goes
# on until every row is right, until it has been flat for as many steps in a row as the block has rows, or until the
# turn ends.
#
# User intention (Andrew's mastery-first directive, "repeat until mastered"): a concept is fitted until it has
# learned its rows, not until the first wobble. Measured 2026-12-16 (BUILD_LOG 3018, 3021): fits were ending after
# one or two steps with the concept right on none of the rows it had just been given.
from projects.behemoth_eye.eye.concept_blocks import _fitted


class Pair:
    """A stand-in pair whose answer follows a list given here - so a fit's stopping can be held to the law."""

    def __init__(self, says: list) -> None:
        """Intention: `says` is what the pair answers on every row, step by step; the last is kept for ever after."""
        self.says, self.steps = list(says), 0

    def strength(self, inputs, aside: bool = True):
        """Intention: what `says` holds for the steps taken so far, the right way round for the row it is asked on -
        a row of ones is one the concept IS, a row of zeros is one it is not - so every row can come out right."""
        import torch
        said = float(self.says[min(self.steps, len(self.says) - 1)])
        return torch.tensor([said if float(inputs.sum()) > 0.0 else -said])

    def learn_block(self, inputs, labels, weights, scale: bool = True) -> dict:
        """Intention: a step taken; nothing is learned here but the step itself."""
        self.steps += 1
        return {}


def block_of(sides: list) -> list:
    """Intention: a block of rows - each an Eye reading of one look - with what each one is; a row the concept IS
    is written as ones and one it is not as zeros, so a stand-in pair can answer each the right way round."""
    import torch
    return [({"inputs": torch.ones(1, 4) if is_it else torch.zeros(1, 4), "looks": 1}, is_it) for is_it in sides]


def test_a_flat_step_no_longer_ends_the_fit():
    """Intention: the mistake wobbles - a fit that stopped at the first wobble learned nothing."""
    # Intention: two flat steps, then better, then right - the old rule stopped at the first of them.
    pair = Pair([-1.0, -1.0, -1.0, 0.5, 0.9])
    said = _fitted(pair, "a concept", block_of([True, False, True, False]))
    # Intention: the old rule stopped at step one, the first flat step; now the fit runs past both of them and ends
    # where there is nothing left to learn.
    assert said["steps"] == len(("one", "two", "three")) and said["why"] == "every row right"


def test_a_fit_stops_once_every_row_is_right():
    """Intention: mastered is the end - nothing is stepped for the sake of stepping."""
    pair = Pair([0.9])
    said = _fitted(pair, "a concept", block_of([True, False]))
    assert said["steps"] == 1 and said["why"] == "every row right" and said["right_after"] == 1.0


def test_a_fit_that_never_moves_stops_after_as_many_flat_steps_as_rows():
    """Intention: the block's own size is the patience, so nothing is set and nothing runs away."""
    rows = [True, False, True, False]
    pair = Pair([0.0])
    said = _fitted(pair, "a concept", block_of(rows))
    assert said["steps"] == len(rows) and said["why"] == "flat for as many steps as the block has rows"

def test_a_fit_stops_as_soon_as_it_is_worse_than_it_started():
    """Intention (BUILD_LOG 3038): the pair keeps every step it takes, so a fit that has gone past where it began is
    stopped there - measured on a live sound lesson, 32 steps from 0.7046 of its rows right down to 0.5228."""
    # Intention: still wrong on every row, a little better, then well past where it began - and it would go on
    # getting worse if nothing stopped it.
    pair = Pair([-0.2, -0.1, -0.9, -0.9, -0.9])
    said = _fitted(pair, "a concept", block_of([True, False, True, False]))
    assert said["why"] == "it went worse than it started"
    assert said["steps"] == len(("one", "two"))
