# WARP3/projects/behemoth_eye/eye/tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tags.py
#  Used by   : eye/concept_cycle.py, eye/eye.py, synthetic/converging.py.
#  Uses      : eye/space.py, eye/overlap.py (also its CUT_WEIGHT temperature
#              and CutGuard, BUILD_LOG 641), ladder/looks.py, heads/shapes.py; numpy, torch;
#              (stdlib) dataclasses.
#  Description:
#    The tag layer over one piece of data. The data is never changed; tags
#    sit on places over it. A tag says which concept, how strongly (-1..1),
#    where (any real-valued place, so between points and past the ends too —
#    the hidden places), over how much, and who put it there: a pair as the
#    Eye saw it, or a person. What a look sees of the tags is every tag
#    weighted by how much it overlaps the look, smoothly — so what was tagged
#    before is fed back in with the data.
#  User intention (Andrew, 2026-09-19):
#    "It should treat text like a image with all of the tokens being pixels
#    that can be tagged with data when it sees it." "the concept of the
#    hidden part of the sentence or data should be a thing that can be tagged
#    into as well such and the hidden or implied I."
# ============================================================================
"""Tags on places over the data, and what a look sees of them."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch

from .heads.shapes import Shape
from .ladder.looks import Look, is_hidden_place
from . import overlap as overlap_rules
from .overlap import SideOverlap, cut_weights
from .space import SPACE_WIDTH, _name_place, names_vector


@dataclass(slots=True)
class Tag:
    """One concept on one place.

    Intention: `by` is the pair's name or the person's; `hidden` is true
    when the place is not a point of the data.
    """

    name: str
    side: str
    center: tuple
    span: tuple
    strength: float
    by: str
    hidden: bool
    cycle: int
    look: str
    node: bool = False

    def as_dict(self) -> dict:
        """Intention: the tag as plain data, for whoever reads what the Eye saw."""
        # All fields are scalars or immutable coordinate tuples. Sharing those
        # values avoids duplicating two tuples for every exported node tag.
        return {"name": self.name, "side": self.side, "center": self.center,
                "span": self.span, "strength": self.strength, "by": self.by,
                "hidden": self.hidden, "cycle": self.cycle, "look": self.look,
                "node": self.node}


def _overlap(centers: np.ndarray, spans: np.ndarray, center, span) -> np.ndarray:
    """How much each tag overlaps one place, from 1 (the same) down smoothly toward 0.

    Intention: per axis, a Gaussian of the distance measured in their joint
    half-width, multiplied over the axes — no edge where a tag stops counting.
    """
    reach = (spans + np.asarray(span)) / 2.0
    distance = (centers - np.asarray(center)) / np.maximum(reach, 1e-12)
    return np.exp(-0.5 * (distance ** 2).sum(axis=1))


def _looks_at_once(names: int, tags: int = 0, axes: int = 1) -> int:
    """Intention (Codex245): fit both per-name totals and the worst-case look/tag candidate workspace in the
    existing quarter-share. Many dense tags can share one name; counting names alone admitted 874 million pairs.
    Coordinate temporaries, scalar weights, candidate indices and sort copies are counted by their dtypes;
    at least one look remains readable, as on the original one-look path.
    """
    from .step_room import SHARE, machine_free
    room = float(SHARE) * float(machine_free()) / 4.0
    pair_bytes = ((4 * max(1, int(axes)) + 4) * np.dtype(np.float64).itemsize
                  + 8 * np.dtype(np.intp).itemsize + np.dtype(bool).itemsize)
    row_bytes = (max(1, int(names)) * np.dtype(np.float64).itemsize
                 + max(0, int(tags)) * pair_bytes + SPACE_WIDTH * np.dtype(np.float32).itemsize)
    return max(1, int(room // row_bytes))


def _read_many(looks: list, span: tuple, shape, grouped, overlap) -> list | None:
    """The readings of many looks of one side and one span, together — each (vector, present) exactly as `_reading`
    gives it.

    Intention (BUILD_LOG 944): the pairs (look, tag, weight) come from `contributing_many` in look order then tag
    order — the order the one-look read sums in; each name's total is summed in float64 in that order (np.add.at,
    unbuffered), then every name's total is put into the shared space in name order, cast to float32 as
    `names_vector` casts — so the vector is the one-look vector, number for number, and `present` is the one-look
    `present` (every name of the side with its total). The cut guard (BUILD_LOG 641) still takes its one look in
    GUARD_EVERY, read exactly, as before.
    """
    names, indices, strengths = grouped
    count = len(looks)
    heres = np.array([look.center for look in looks], dtype=np.float64)
    found = overlap.contributing_many(heres, span)
    if found is None:
        return None
    look_idx, members, weights = found
    totals = np.zeros((count, len(names)), dtype=np.float64)
    np.add.at(totals, (look_idx, indices[members]), weights * strengths[members])
    for i, look in enumerate(looks):
        if overlap_rules.GUARD.due():
            exact = np.zeros(len(names), dtype=np.float64)
            np.add.at(exact, indices, overlap.weights(look.center, look.span(shape)) * strengths)
            overlap_rules.GUARD.add(totals[i], exact)
    places = np.fromiter((_name_place(str(n))[0] for n in names), dtype=np.intp, count=len(names))
    signs = np.fromiter((_name_place(str(n))[1] for n in names), dtype=np.float64, count=len(names))
    out = np.zeros((count, SPACE_WIDTH), dtype=np.float32)
    rows = np.arange(count, dtype=np.intp)
    finite = np.isfinite(totals).all(axis=1) & (np.abs(totals) <= np.finfo(np.float32).max).all(axis=1)
    with np.errstate(over="ignore", invalid="ignore"):
        for j in range(len(names)):
            # Intention: name by name, in name order, every look at once — the one-look read's collision order.
            np.add.at(out, (rows[finite], places[j]), (signs[j] * totals[finite, j]).astype(np.float32))
    readings = []
    for i in range(count):
        present = dict(zip(names, map(float, totals[i])))
        if not finite[i]:
            readings.append((names_vector(present), present))
            continue
        readings.append((torch.from_numpy(out[i].copy()), present))
    return readings


def _reading(mine, centers, spans, look, shape, grouped=None, overlap=None) -> tuple:
    """Intention: the original overlap and ordered strength sum, over prepared coordinate arrays.

    `overlap` (eye/overlap.py, BUILD_LOG 597) gives the same weights bit for
    bit, faster; without it the weights come from _overlap as before.
    """
    if not mine:
        return torch.zeros(SPACE_WIDTH), {}
    # Intention (BUILD_LOG 610): only the tags whose weight is not exactly 0.0
    # are summed — the same weights, in the same order, so the same numbers.
    near = None
    if grouped is not None and overlap is not None and overlap.skips_zeros:
        near = overlap.contributing(look.center, look.span(shape))
    if near is not None:
        names, indices, strengths = grouped
        idx, weights = near
        total = np.zeros(len(names), dtype=np.float64)
        np.add.at(total, indices[idx], weights * strengths[idx])
        if overlap_rules.GUARD.due():
            # Intention (BUILD_LOG 641): now and then the same look read with no cut, to measure what the cut changed.
            exact = np.zeros(len(names), dtype=np.float64)
            np.add.at(exact, indices, overlap.weights(look.center, look.span(shape)) * strengths)
            overlap_rules.GUARD.add(total, exact)
        present = dict(zip(names, map(float, total)))
        return names_vector(present), present
    if overlap is None:
        weights = _overlap(centers, spans, look.center, look.span(shape))
    else:
        weights = overlap.weights(look.center, look.span(shape))
    # Intention (BUILD_LOG 641): the same temperature as the batch read, so a one-look read gives the same numbers.
    weights = cut_weights(weights)
    if grouped is None:
        present: dict = {}
        for tag, w in zip(mine, weights):
            present[tag.name] = present.get(tag.name, 0.0) + float(w) * tag.strength
    else:
        names, indices, strengths = grouped
        total = np.zeros(len(names), dtype=np.float64)
        # Unbuffered indexed addition keeps each name's original observation
        # order, including cancellation and negative/zero contributions. Do
        # not use a tree reduction, which changes floating-point association.
        np.add.at(total, indices, weights * strengths)
        present = dict(zip(names, map(float, total)))
    return names_vector(present), present


class TagLayer:
    """Every tag on one piece of data, by side."""

    def __init__(self) -> None:
        """Intention: a new piece starts with no tags; nothing from another piece is left on it."""
        self.tags: list = []
        # Intention (2026-10-02): THE TAGS A LOOK READS, BY SIDE, kept as they
        # are added. Node tags can far outnumber the rest and no look reads
        # them, so every look scanning the whole list made teaching one picture
        # slower the more nodes fired.
        self._seen: dict = {}
        # Labels and spans recur at every node on a look. Share them within
        # this piece only, so the cache disappears when the piece does.
        self._labels: dict = {}
        self._spans: dict = {}
        # Intention (BUILD_LOG 2924): the names given with the piece before anything looks - its own tokens and a
        # person's tags, never a pair's line (every pair's line is put on every piece). What the bottom of every
        # tree is fed by (eye/fed.py).
        self.given: set = set()

    def add(self, name: str, look: Look, shape: Shape, size: tuple, strength: float,
            by: str, cycle: int, node: bool = False) -> Tag:
        """Intention: a pair (or a person) tags the place a look was at; `node` marks a pair's node put on the place (the connection layer, eye/node_tags.py)."""
        tag = Tag(str(name), look.side, tuple(look.center), look.span(shape), float(strength),
                  str(by), is_hidden_place(look, shape, size), int(cycle), look.key(), bool(node))
        self._keep(tag)
        return tag

    def _keep(self, tag: Tag) -> None:
        """Intention: every tag goes in the list; a tag a look can read also goes in its side's index."""
        tag.name = self._labels.setdefault(tag.name, tag.name)
        tag.by = self._labels.setdefault(tag.by, tag.by)
        tag.look = self._labels.setdefault(tag.look, tag.look)
        tag.span = self._spans.setdefault(tag.span, tag.span)
        self.tags.append(tag)
        if not tag.node:
            self._seen.setdefault(tag.side, []).append(tag)

    def add_by_person(self, name: str, side: str, center, span, strength: float, by: str,
                      shape: Shape, size: tuple, look: str = "") -> Tag:
        """A person's tag, on any place they choose — a point, between points, or past an end.

        Intention: a person can tag and define concepts, hidden ones too;
        their tag is on the piece before the Eye looks, so it is seen with
        the data from the first cycle. Tag-tokens come in the same way (`by`
        "token", `look` "token"): a tag given with the data is the data's own
        token on its own place.
        """
        center = tuple(float(c) for c in center)
        span = tuple(float(s) for s in span)
        step = tuple(s / r for s, r in zip(span, shape.retina))
        look_name = look
        look = Look(str(side), 0, center, step, 0)
        tag = Tag(str(name), str(side), center, span, float(strength), str(by),
                  is_hidden_place(look, shape, size), 0, str(look_name or f"person:{by}"))
        self._keep(tag)
        if not str(by).endswith(" line"):
            self.given.add(tag.name)
        return tag

    def seen_by(self, look: Look, shape: Shape, leave_out: set = frozenset()) -> tuple:
        """What one look sees of the tags: a vector in the shared space, and who is in it.

        Intention: each tag counts by its strength times how much it
        overlaps the look. `leave_out` names concepts not to count (a pair
        is never fed its own tags back as evidence for itself).
        """
        # Intention: node tags are for the master, not the small pairs — they
        # were never taught with them and are held still (Eye.freeze_small).
        mine = [t for t in self._seen.get(look.side, ()) if t.name not in leave_out]
        if not mine:
            return torch.zeros(SPACE_WIDTH), {}
        centers = np.array([t.center for t in mine], dtype=np.float64)
        spans = np.array([t.span for t in mine], dtype=np.float64)
        return _reading(mine, centers, spans, look, shape)

    def on_place(self, look: Look, shape: Shape, leave_out: set = frozenset()) -> dict:
        """Intention (BUILD_LOG 2927): who is on one place by its own token or by having fired there ({name: how
        much}) - never by a line. A token's line runs along its whole row and column so a joining is read with
        both its tokens; it is not the token being on every place of them, so it is not what a concept taught
        there rests on (Eye.teach_looks)."""
        mine = [t for t in self._seen.get(look.side, ())
                if t.name not in leave_out and (t.by == "token" or t.by.startswith("pair:"))]
        if not mine:
            return {}
        centers = np.array([t.center for t in mine], dtype=np.float64)
        spans = np.array([t.span for t in mine], dtype=np.float64)
        return _reading(mine, centers, spans, look, shape)[1]

    def seen_by_many(self, looks: list, shapes: dict, pace_callback=None) -> list:
        """Intention: read a batch without rebuilding the same side's coordinate arrays for every look.

        Intention (BUILD_LOG 944): the looks of one side and one span are read TOGETHER (`_read_many`) — one pass of
        numpy over every (look, tag) pair instead of one call per look — when the side can skip zeros (as every
        finite side can); the same numbers, in the same order, as the one-look read. Looks a side cannot read that
        way are read one at a time as before.
        """
        packed, readings = {}, [None] * len(looks)
        by_span: dict = {}
        done, since, step = 0, 0, None
        for idx, look in enumerate(looks):
            if look.side not in packed:
                mine = self._seen.get(look.side, ())
                names = tuple(dict.fromkeys(tag.name for tag in mine))
                positions = {name: i for i, name in enumerate(names)}
                grouped = (names,
                    np.fromiter((positions[tag.name] for tag in mine), dtype=np.intp, count=len(mine)),
                    np.fromiter((tag.strength for tag in mine), dtype=np.float64, count=len(mine)))
                centers = np.array([t.center for t in mine], dtype=np.float64)
                spans = np.array([t.span for t in mine], dtype=np.float64)
                # Intention (BUILD_LOG 597): the batch's overlap reader saves the
                # reach per look size and splits big sides over the cores.
                # Intention (BUILD_LOG 610): zero weights may be skipped only when every strength is finite.
                overlap = SideOverlap(centers, spans, bool(np.isfinite(grouped[2]).all())) if mine else None
                packed[look.side] = (mine, centers, spans, grouped, overlap)
            mine, centers, spans, grouped, overlap = packed[look.side]
            if mine and overlap is not None and overlap.skips_zeros:
                by_span.setdefault((look.side, tuple(look.span(shapes[look.side]))), []).append(idx)
            else:
                readings[idx] = _reading(mine, centers, spans, look, shapes[look.side], grouped, overlap)
                # Intention (BUILD_LOG 2831): looks read one at a time (a side whose tags are all of different sizes,
                # since 2026-11-06) report their progress too, at the same allowance as a batch, so the paced capture
                # and the out-of-time stop still reach a long one-at-a-time read.
                done += 1
                if pace_callback is not None:
                    if step is None:
                        step = _looks_at_once(len(grouped[0]), len(mine), centers.shape[1] if centers.ndim == 2 else 1)
                    since += 1
                    if since >= step and done < len(looks):
                        pace_callback(done, len(looks))
                        since, step = 0, None
        for (side, span), members in by_span.items():
            mine, centers, spans, grouped, overlap = packed[side]
            # Intention (Codex245): the allowance can change as memory moves; advance by exactly what was read.
            chunk_start = 0
            while chunk_start < len(members):
                count = _looks_at_once(len(grouped[0]), len(mine), centers.shape[1])
                chunk = members[chunk_start:chunk_start + count]
                together = _read_many([looks[i] for i in chunk], span, shapes[side], grouped, overlap)
                if together is None:   # the side cannot be read together after all: one look at a time, as before
                    together = [_reading(mine, centers, spans, looks[i], shapes[side], grouped, overlap) for i in chunk]
                for idx, reading in zip(chunk, together):
                    readings[idx] = reading
                chunk_start += len(chunk)
                done += len(chunk)
                if pace_callback is not None and done < len(looks):
                    pace_callback(done, len(looks))
        # The arrays belong to this call only. A later batch sees any tags
        # added or changed since, without a persistent cache to invalidate.
        return readings

    def node_pooled(self) -> torch.Tensor:
        """Intention: every node tag on the piece at once — the connection layer as the master reads it, scaled like `pooled`."""
        total: dict = {}
        counted = [tag for tag in self.tags if tag.node]
        for tag in counted:
            total[tag.name] = total.get(tag.name, 0.0) + tag.strength
        return names_vector(total) / max(len(counted), 1) if total else torch.zeros(SPACE_WIDTH)

    def pooled(self) -> torch.Tensor:
        """Intention: every concept tag on the piece at once — what the activation layer and the master read.

        Node tags (the connection layer) are left out here: they are for the
        pairs reading a place, and counting them would thin every concept's
        share of the pooled reading by how many nodes were put down.
        """
        total: dict = {}
        counted = [tag for tag in self.tags if not tag.node]
        for tag in counted:
            total[tag.name] = total.get(tag.name, 0.0) + tag.strength
        return names_vector(total) / max(len(counted), 1) if total else torch.zeros(SPACE_WIDTH)
