# WARP3/warp2/mines/compression/space.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/space.py
#  Used by   : warp2/mines/compression/dig.py; the tests.
#  Uses      : warp2/mines/compression/knobs.py (KNOBS, FORMS, ladder,
#              means_anything).
#  Description:
#    THE PERMUTATION SPACE OF ONE FORM, AND HOW THE MINE WALKS IT. A point is
#    every knob of a form at a value; the best point is each of them at its
#    best. What the mine reads next is a point near the best:
#      1. ONE KNOB MOVED - every value on every knob's ladder. This is the
#         cheapest information there is: it says what that knob alone does.
#      2. SEVERAL MOVED TOGETHER - but only knobs whose own move has already
#         WON a reading. Two things that each help may help more together, or
#         less, and there is no way to know but to read it; two things that
#         each lost together are two losses. So the space opens where it has
#         earned it, in twos first, then threes, and so on as the wins come.
#      3. A knob that means nothing at a point is left out of it (the bands
#         of a set kept as varints are neither written nor read), so the same
#         bytes are never read twice under two names.
#    WHY NOT EVERY COMBINATION AT ONCE. Four knobs at a dozen values each is
#    twenty thousand points, and one reading is a minute: the mine would
#    spend a year on one form and never say anything. The walk reads what the
#    record has given it reason to read, and the space it is willing to enter
#    grows with every win, for ever. Nothing is thrown away: a point read is
#    kept, so it is never read again.
#  User intention (Andrew, 2026-11-18 02:41): "we need to try to cover as much
#    of the permutation space that we can at the start because we don't know
#    what will pay off ... It should however get faster over time as more
#    exceptions are found and we cover more data." 2026-11-29 18:06: "is the
#    compression mine looking with all permutations that have been said before
#    about it." BUILD_LOG 2436.
# ============================================================================
"""The points of one form worth reading next, nearest and cheapest first."""
from __future__ import annotations

from itertools import combinations

from warp2.mines.compression.knobs import FORMS, KNOBS, ladder, means_anything


def best_point(held: dict, form: str) -> dict:
    """Intention: the form's own knobs at their best - where the walk starts."""
    return {name: held[name] for name in FORMS[str(form)]["knobs"] if name in held}


def words(point: dict) -> str:
    """Intention: a point said in one word, the same way every time, so a point read once is known again."""
    return ",".join(f"{name}={point[name]}" for name in sorted(point))


def _with(point: dict, name: str, value) -> dict:
    """Intention: the point with one knob moved, and every knob that now means nothing left out."""
    moved = dict(point)
    moved[str(name)] = value
    return {key: moved[key] for key in moved if means_anything(key, moved)}


def won_values(seen: list) -> dict:
    """Intention: {knob: [the values of it that have won a reading]} - what the record says is worth trying with
    something else. A reading of several knobs at once counts for each knob it moved."""
    out: dict = {}
    for row in seen:
        if row.get("kind") != "won":
            continue
        for move in row.get("moved") or ([{"setting": row.get("knob"), "to": row.get("value")}]
                                         if row.get("knob") else []):
            name = str(move.get("setting") or "")
            if name in KNOBS and move.get("to") is not None and move["to"] not in out.setdefault(name, []):
                out[name].append(move["to"])
    return out


def singles(form: str, best: dict) -> list:
    """Intention: every point one knob away from the best, knob by knob in the order the form names them."""
    out = []
    for name in FORMS[str(form)]["knobs"]:
        if name not in best or not means_anything(name, best):
            continue
        for value in ladder(name, best[name]):
            out.append((_with(best, name, value), [name]))
    return out


def togethers(form: str, best: dict, won: dict) -> list:
    """Intention: every point where two or more knobs that have each won on their own are moved together, the
    smallest handful first. A knob is moved only to a value that won for it."""
    names = [name for name in FORMS[str(form)]["knobs"] if won.get(name) and name in best]
    out = []
    for how_many in range(2, len(names) + 1):
        for chosen in combinations(names, how_many):
            points = [dict(best)]
            for name in chosen:
                grown = []
                for point in points:
                    for value in won[name]:
                        grown.append(_with(point, name, value))
                points = grown
            for point in points:
                moved = [name for name in chosen if point.get(name) != best.get(name)]
                if len(moved) == how_many:
                    out.append((point, moved))
    return out


def to_read(form: str, best: dict, seen: list) -> list:
    """Intention: the points of this form worth reading next, cheapest information first - one knob moved, then
    the ones that have earned being moved together. A point is offered once."""
    out, said = [], set()
    for point, moved in singles(form, best) + togethers(form, best, won_values(seen)):
        key = words(point)
        if key == words(best) or key in said:
            continue
        said.add(key)
        out.append((point, moved))
    return out
