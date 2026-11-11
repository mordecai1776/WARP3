# WARP2/projects/behemoth_eye/eye/small_device.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/small_device.py
#  Used by   : eye/concepts.py (where new concept pairs are made),
#              eye/keeping.py (where saved concept pairs are read back).
#  Uses      : pairs (PopPair, VECTOR, targets), eye/concepts.py
#              (IS, IS_NOT, CONCEPT_INPUT); torch; (stdlib) time.
#  Description:
#    Where the Eye's small concept pairs live: on the graphics card or on the
#    processor, whichever this machine measures as faster for them. Measured
#    once a sitting by teaching a fresh concept pair the same steps on each,
#    never set by hand.
#  User intention (Andrew, 2026-11-08 09:55: "take a look and look for
#    possible improvements"; 08:41: "in training, what works is what should
#    happen"). Measured on this PC (BUILD_LOG 1431): a real concept pair (1-2
#    nodes) takes 20-25 ms a learn step on the card and 5.5-6.8 ms on the
#    processor, and 3 ms against 0.6 ms to read; a whole tensegrity round on
#    a test concept 41.7 s against 16.2 s. A network this small spends the
#    card's time starting work, not doing it.
# ============================================================================
"""Where the small concept pairs are taught and read: the faster device, measured."""
from __future__ import annotations

import time

import torch

_CHOSEN: dict = {}


def _seconds_a_step(device: str, steps: int) -> float:
    """Intention: how long one learn step of a fresh concept pair takes on `device`, after a few to warm up."""
    from ..pairs import PopPair, targets
    from ..pairs.fronts import VECTOR
    from .concepts import CONCEPT_INPUT, IS, IS_NOT
    torch.manual_seed(0)
    pair = PopPair("small device probe", [IS, IS_NOT], VECTOR, device, width=CONCEPT_INPUT)
    labels = torch.tensor([i % 2 for i in range(steps)])
    inputs = torch.randn(len(labels), CONCEPT_INPUT) + labels[:, None].float()
    spreads = targets.normal(labels, 2)
    for _ in range(3):
        pair.normal.learn(inputs, spreads)
    if str(device).startswith("cuda"):
        torch.cuda.synchronize()
    began = time.perf_counter()
    for _ in range(steps):
        pair.normal.learn(inputs, spreads)
    if str(device).startswith("cuda"):
        torch.cuda.synchronize()
    return (time.perf_counter() - began) / steps


def small_device(device: str, timer=None) -> str:
    """The device the small concept pairs use when the Eye is on `device`.

    Intention: off the card nothing changes. On the card, each is timed once a
    sitting on the same steps and the faster is kept (`timer(device)` gives the
    seconds a step; the measuring above unless a caller supplies its own).
    """
    device = str(device)
    if not device.startswith("cuda") or not torch.cuda.is_available() and timer is None:
        return device
    if device not in _CHOSEN or timer is not None:
        measure = timer or (lambda d: _seconds_a_step(d, 16))
        card, processor = measure(device), measure("cpu")
        chosen = "cpu" if processor < card else device
        if timer is not None:
            return chosen
        _CHOSEN[device] = chosen
    return _CHOSEN[device]
