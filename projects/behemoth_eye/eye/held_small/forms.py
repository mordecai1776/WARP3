# WARP2/projects/behemoth_eye/eye/held_small/forms.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/forms.py
#  Used by   : eye/held_small/book.py (TensorBook - every tensor is packed
#              and read through its form), eye/held_small/tests/.
#  Uses      : numpy.
#  Description:
#    THE FORMS A TENSOR CAN BE KEPT IN. Each form packs a tensor's values to
#    bytes and reads them back EXACTLY. Every kept tensor says which form it
#    is in, so new forms are added here without touching what is already
#    kept:
#      0  whole       - the values as they are (in use now).
#    The slot for what the second measurement decides (Andrew 2026-11-11
#    16:03-16:43): a tensor as a shared BASE plus its small exact difference
#    (a base the system makes itself, down to a point of resolution, with
#    outliers on their own), and a tensor as CHUNKS it shares with others (any
#    size, any shape, close enough counted). A form that leans on another
#    tensor names it in `needs`, and the book hands it over when reading.
#  User intention (Andrew, 2026-11-11 16:53): "yes and get something in for
#    when the other part is done". BUILD_LOG 1535; BUILD_LOG 1547 (one copy fewer on
#    the way back).
# ============================================================================
"""The forms a tensor can be kept in: exact packing and reading back, by number."""
from __future__ import annotations

import numpy as np


class Whole:
    """Intention: the tensor's values as they are - nothing leaned on."""

    number = 0

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: the bytes kept for this tensor."""
        return np.ascontiguousarray(values).tobytes()

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: the same values back, bit for bit. Bytes that can be written on are used as they are (the book
        reads each tensor into its own); bytes that cannot are copied, so what is handed back can always be changed."""
        values = np.frombuffer(kept, dtype=np.dtype(dtype)).reshape(shape)
        return values if values.flags.writeable else values.copy()


class Forms:
    """Intention: the forms by their number; a number nobody knows is said, never guessed at."""

    def __init__(self) -> None:
        """Intention: the forms in use."""
        self.known = {Whole.number: Whole()}

    def add(self, form) -> None:
        """Intention: a new form joins under its own number; a number already taken is refused."""
        if form.number in self.known:
            raise ValueError(f"form {form.number} is already {type(self.known[form.number]).__name__}")
        self.known[form.number] = form

    def of(self, number: int):
        """Intention: the form for a number."""
        if int(number) not in self.known:
            raise KeyError(f"no form {number} is known here: this book was written by newer code")
        return self.known[int(number)]
