# WARP3/warp2/vault/mined/shifts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/shifts.py
#  Used by   : warp2/pieces_book/vault_way.py; tests/.
#  Uses      : numpy.
#  Description:
#    THE SHIFTS DONE TO A MADE NUMBER, EACH ABLE TO BE UNDONE. A shift is a
#    kind and how far: left as it is; its digits turned round by so many
#    places; its digits backwards; moved up by so many bits; times a small
#    number; taken from the next power of ten. `shifted` does one to a
#    number (the reader's side: a whole number in, a whole number out).
#    `undone` is the writer's side: for a whole array of wanted numbers it
#    gives the numbers that this shift would turn into them, and which of
#    them have one (a shift that could not have given the wanted number -
#    a turn that would need a leading nought, an odd number moved up a bit -
#    has none). `every` lists each kind with each distance it can have.
#    A new kind is one more entry in KINDS.
#  User intention (Andrew, 2026-11-20 05:45): "we need to look for all ways a number can be created
#    to include the adjustments and shifts that can be done." (2026-11-17
#    05:09): all of the shifts must be reversible. BUILD_LOG 0600z.
# ============================================================================
"""Shifts of a made number that can be undone: what each does, and what number each would have come from."""
from __future__ import annotations

import numpy as np

TEN = 10
# Intention: the most digits a number is turned or reversed at - one fewer than a machine whole number can hold,
# so a turned number always fits.
DIGITS = len(str(np.iinfo(np.int64).max)) - 1
BITS = np.iinfo(np.int64).bits - 2  # fault: ok a field has two bits fewer than a machine whole number (cut.TOP)
SAME, TURN, BACK, UP, TIMES, FROM_TEN = range(6)  # fault: ok the six kinds, numbered as they are listed in KINDS


def _digits(v: np.ndarray) -> np.ndarray:
    """Intention: how many digits each whole number (above nought) has."""
    count = np.ones(v.shape, dtype=np.int64)
    for d in range(1, DIGITS + 1):
        count += v >= TEN ** d
    return count


def _power(d: np.ndarray) -> np.ndarray:
    """Intention: ten to each of these (as whole numbers)."""
    return np.array(TEN, dtype=np.int64) ** np.clip(d, 0, DIGITS)


def _un_same(v, far):
    """Intention: left as it is - every number comes from itself."""
    return v.copy(), np.ones(v.shape, dtype=bool)


def _un_turn(v, far):
    """Intention: the number whose digits, with its first `far` moved to the end, give v - there is one when v is
    longer than `far` digits and its last `far` digits do not begin with a nought."""
    d = _digits(v)
    low, high = v % TEN ** far, v // TEN ** far
    ok = (d > far) & (d <= DIGITS) & (low >= TEN ** (far - 1))
    return np.where(ok, low * _power(d - far) + high, 0), ok


def _un_back(v, far):
    """Intention: v's digits backwards - the number that, written backwards, gives v (v must not end in nought)."""
    out, rest = np.zeros(v.shape, dtype=np.int64), v.copy()
    ok = (v % TEN != 0) & (_digits(v) <= DIGITS)
    for _ in range(DIGITS):
        live = rest > 0
        out = np.where(live & ok, out * TEN + rest % TEN, out)
        rest = rest // TEN
    return out, ok


def _un_up(v, far):
    """Intention: v moved down by `far` bits - there is one when those bits of v are all nought."""
    return v >> far, (v & ((1 << far) - 1)) == 0


def _un_times(v, far):
    """Intention: v divided by `far` - there is one when it divides."""
    return v // far, v % far == 0


def _un_from_ten(v, far):
    """Intention: the number that, taken from the next power of ten above it, gives v."""
    out = _power(_digits(v)) - v
    ok = (_digits(v) < DIGITS) & (out > 0)
    return out, ok & (_digits(np.maximum(out, 1)) == _digits(v))


def shifted(kind: int, far: int, u: int) -> int:
    """Intention: the shift done to one number (the reader's side)."""
    text = str(u)
    if kind == SAME:
        return u
    if kind == TURN:
        return int(text[far:] + text[:far])
    if kind == BACK:
        return int(text[::-1])
    if kind == UP:
        return u << far
    if kind == TIMES:
        return u * far
    if kind == FROM_TEN:
        return TEN ** len(text) - u
    raise ValueError(f"there is no shift of kind {kind}")


# Intention: each kind as (how its wanted numbers are traced back, the distances it can have).
KINDS = {
    SAME: (_un_same, (0,)),
    TURN: (_un_turn, tuple(range(1, DIGITS))),
    BACK: (_un_back, (0,)),
    UP: (_un_up, tuple(range(1, BITS))),
    TIMES: (_un_times, tuple(range(3, TEN, 2))),  # fault: ok the odd small numbers; times two, four and eight are bits moved up
    FROM_TEN: (_un_from_ten, (0,)),
}


def every() -> list:
    """Intention: every shift there is, as (kind, how far)."""
    return [(kind, far) for kind, (_, fars) in KINDS.items() for far in fars]


def undone(kind: int, far: int, wanted: np.ndarray) -> tuple:
    """Intention: (the numbers this shift would turn into the wanted ones, which of the wanted have one)."""
    return KINDS[kind][0](np.asarray(wanted, dtype=np.int64), far)
