# WARP3/projects/behemoth_eye/eye/producer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/producer.py
#  Used by   : eye/eye.py (Eye.produce); eye/tests.
#  Uses      : eye/eye.py (see, previous actions); numpy.
#  Description:
#    Making output with action pairs. The Eye sees the prompt with its own
#    previous actions beside it, again and again; each time, the named
#    action pair's choice is one more step of the output. It stops when the
#    action rests (the situation says the output is done) or at the
#    caller's own limit. The steps become data a head's reader can write
#    (text, samples, pixels): `as_array` lays them out in a shape.
#  User intention (Andrew, 2026-09-19):
#    "the production will be handled by a action pair."
# ============================================================================
"""Output made step by step by an action pair."""
from __future__ import annotations

import numpy as np


def produce(eye, prompt, action: str, most: int) -> list:
    """Intention: the action's choices, one per look at the prompt, until it rests or the caller's limit is reached."""
    # Intention: one production is one instance: it starts with nothing
    # settled and no previous actions, and every step continues it, so the
    # steps already made settle together and are seen as previous actions.
    eye.new_instance()
    made = []
    for _ in range(int(most)):
        seen = eye.see(prompt, previous=True)
        step = [s for s in seen.actions if s["action"] == action]
        if not step:
            break
        made.append(step[0]["choice"])
    return made


def as_array(choices: list, dtype: str, shape: tuple = ()) -> np.ndarray:
    """The choices as data for a head: (channels, *axes) of the given type.

    Intention: choices are numbers written as words ("104", "0.5"). With
    no shape they are one channel of 1-D data; otherwise they fill `shape`.
    """
    values = np.array([float(c) for c in choices]).astype(np.dtype(dtype))
    return values.reshape(shape) if shape else values.reshape(1, -1)
