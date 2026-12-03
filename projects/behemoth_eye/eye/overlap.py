# WARP3/projects/behemoth_eye/eye/overlap.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/overlap.py
#  Used by   : eye/tags.py (TagLayer.seen_by_many).
#  Uses      : numpy; (stdlib) concurrent.futures, os.
#  Description:
#    How much every tag on a side overlaps one look, the same numbers as
#    tags._overlap, bit for bit, only faster: the reach for a look's span is
#    worked out once per batch instead of once per look, the arithmetic is
#    done in place, and a big tag list is split across the machine's cores
#    (numpy lets go of the interpreter lock for this work). Each tag's weight
#    depends only on that tag, so splitting the list cannot change a number.
#    (BUILD_LOG 610) A tag farther than ZERO_FROM joint half-widths from a
#    look on any one axis has a weight of exactly 0.0 in float64 (exp
#    underflows), so it adds nothing to the reading. `contributing` finds
#    only the tags that can add something — by span group, sorted on the
#    first axis — and works out their weights the same way. Skipping an exact
#    zero cannot change a sum, so the reading stays bit for bit the same.
#    (BUILD_LOG 625) The found tags are put back in their original order by
#    marking them on the whole list when they are many, not by sorting.
#    (BUILD_LOG 641) A temperature, CUT_WEIGHT: a tag counts for a look only
#    where its overlap weight is at least CUT_WEIGHT. This CHANGES the numbers
#    (by the far tags' tiny share), so it is an Eye change put in and judged
#    in place (Muse-583): the round's drawing error and reader score are the
#    verdict; CutGuard is the guard — now and then a look is also read with
#    no cut, and how far the reading moved, and whether its strongest concept
#    changed, is kept and written in the picture child's size lines with the
#    cut value. CUT_WEIGHT = 0.0 gives back the exact read of BUILD_LOG 610.
#  User intention (Andrew, 2026-10-16 standing grant; BUILD_LOG 597):
#    the warp should keep working and keep improving — a picture example must
#    not sit for half an hour in one tag read when the same answer can be had
#    several times faster.
# ============================================================================
"""Exact, faster tag-look overlap for a batch of looks over one side's tags."""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

# Intention: below this many tags one thread is quicker than handing out work.
SPLIT_FROM = 20_000
# Intention: past this many joint half-widths on any one axis, exp(-0.5*d*d)
# is exactly 0.0 in float64: 40*40/2 = 800 > 745.2, where exp underflows to 0.
ZERO_FROM = 40.0
# Intention: at most this many bytes of saved reaches per batch, so a side
# with millions of tags does not hold a copy of its spans for every look size.
REACH_BYTES = 256 * 1024 * 1024
# Intention (BUILD_LOG 625): when a look reaches at least 1/MARK_FROM of a
# side's tags, marking them on the whole list is quicker than sorting them
# (measured: equal near 1/70; at all 350,000 tags 3.9 ms against 43 ms).
MARK_FROM = 64
# Intention (BUILD_LOG 641): the tag-read temperature. A tag whose overlap
# weight for a look is below this does not count for that look. 0.0 = exact.
# 1e-6 keeps every tag within about 5.3 joint half-widths (was 40).
CUT_WEIGHT = 1e-6
# Intention (BUILD_LOG 641): one look in this many is also read with no cut, to measure what the cut changed.
GUARD_EVERY = 500

_POOL: ThreadPoolExecutor | None = None


def reach_in_half_widths(cut: float) -> float:
    """Intention: how many joint half-widths away on one axis a tag can sit and still weigh at least `cut`."""
    if cut <= 0.0:
        return ZERO_FROM
    return min(ZERO_FROM, math.sqrt(-2.0 * math.log(min(cut, 1.0))))


def cut_weights(weights: np.ndarray, cut: float | None = None) -> np.ndarray:
    """Intention: the same weights with every one below the temperature set to 0.0 (in place; the array is the read's own)."""
    cut = CUT_WEIGHT if cut is None else cut
    if cut > 0.0:
        weights[weights < cut] = 0.0
    return weights


class CutGuard:
    """What the tag-read temperature changed, measured on a sample of looks.

    Intention (BUILD_LOG 641, Muse-583): the guard beside the round's verdict
    — a silent change in what is read shows here even when the round numbers
    do not say so. Kept per process (one picture child) and read into its
    size lines; a guard that moves is a finding to report, not a rejection.
    """

    def __init__(self) -> None:
        """Intention: nothing checked yet."""
        self.calls = 0
        self.checked = 0
        self.top_changed = 0
        self.max_drift = 0.0
        self.drift_sum = 0.0

    def due(self) -> bool:
        """Intention: true for one read in GUARD_EVERY, only while a cut is on."""
        self.calls += 1
        return CUT_WEIGHT > 0.0 and (self.calls - 1) % GUARD_EVERY == 0

    def add(self, cut_total: np.ndarray, exact_total: np.ndarray) -> None:
        """Intention: keep how far one look's reading moved and whether its strongest concept changed."""
        self.checked += 1
        if len(exact_total):
            drift = float(np.max(np.abs(cut_total - exact_total)))
            self.max_drift = max(self.max_drift, drift)
            self.drift_sum += drift
            if int(np.argmax(np.abs(cut_total))) != int(np.argmax(np.abs(exact_total))):
                self.top_changed += 1

    def snapshot(self) -> dict:
        """Intention: the cut value with what it changed, for the size line (the record that goes with the round)."""
        return {"weight": CUT_WEIGHT, "reach_half_widths": reach_in_half_widths(CUT_WEIGHT),
                "reads": self.calls, "checked": self.checked, "top_changed": self.top_changed,
                "max_drift": self.max_drift,
                "mean_drift": self.drift_sum / self.checked if self.checked else 0.0}


GUARD = CutGuard()


def _workers() -> int:
    """Intention: one worker per core, kept to eight so the picture child leaves room for the rest of the warp."""
    return max(1, min(os.cpu_count() or 1, 8))


def _pool() -> ThreadPoolExecutor:
    """Intention: one shared pool for the process, made the first time a big side is read."""
    global _POOL
    if _POOL is None:
        _POOL = ThreadPoolExecutor(max_workers=_workers(), thread_name_prefix="tag-overlap")
    return _POOL


def _part(centers: np.ndarray, safe: np.ndarray, center: np.ndarray, out: np.ndarray) -> None:
    """Intention: tags._overlap's steps, in its order, over one slice of the tags, written into `out`."""
    distance = np.subtract(centers, center)
    np.divide(distance, safe, out=distance)
    np.square(distance, out=distance)
    total = distance.sum(axis=1)
    np.multiply(total, -0.5, out=total)
    np.exp(total, out=out)


def _fill(centers: np.ndarray, safe: np.ndarray, here: np.ndarray) -> np.ndarray:
    """Intention: every given tag's weight, as _part makes it, split over the cores when the list is big."""
    out = np.empty(len(centers), dtype=np.float64)
    count = len(centers)
    parts = _workers()
    if count < SPLIT_FROM or parts == 1:
        _part(centers, safe, here, out)
        return out
    step = -(-count // parts)
    jobs = [_pool().submit(_part, centers[i:i + step], safe[i:i + step], here, out[i:i + step])
            for i in range(0, count, step)]
    for job in jobs:
        job.result()
    return out


def in_tag_order(idx: np.ndarray, weights: np.ndarray, count: int) -> tuple:
    """The found tags and their weights, put back in the tags' original order.

    Intention (2026-10-25, BUILD_LOG 625): the same order the stable sort
    gave — every tag position appears at most once, so sorting them and
    marking them on a list of all `count` tags and reading the marks in
    order give the very same positions and weights. Sorting costs more and
    more per tag as a look reaches more of them (a deep cascade read ~170
    looks a second); the marks cost one pass over the side's tags. Few tags:
    sort; many: mark.
    """
    if len(idx) * MARK_FROM < count:
        order = np.argsort(idx, kind="stable")
        return idx[order], weights[order]
    marked = np.zeros(count, dtype=bool)
    placed = np.empty(count, dtype=weights.dtype)
    marked[idx] = True
    placed[idx] = weights
    where = np.flatnonzero(marked)
    return where, placed[where]


class SpanGroup:
    """The tags of one size on one side, sorted on the first axis.

    Intention: within one size the joint half-width for a look is one number
    per axis, so the tags that can reach the look sit in one window of the
    sorted first axis, and their weights share one divisor.
    """

    def __init__(self, span: np.ndarray, members: np.ndarray, centers: np.ndarray) -> None:
        """Intention: `members` are tag positions in their original order; the window is found on a sorted copy."""
        self.span = span
        order = np.argsort(centers[members, 0], kind="stable")
        self.members = members[order]
        self.centers = np.ascontiguousarray(centers[self.members])
        self.first = np.ascontiguousarray(self.centers[:, 0])

    def weigh(self, here: np.ndarray, look_span: np.ndarray) -> tuple:
        """The members that weigh at least the temperature for this look, and their weights as _part makes them.

        Intention: a member is left out when one axis alone puts it past the
        temperature's reach (BUILD_LOG 641; ZERO_FROM when the cut is 0.0),
        and then when its worked-out weight is below CUT_WEIGHT — the same
        test cut_weights makes, so a one-look read gives the same numbers.
        """
        safe = np.maximum((self.span + look_span) / 2.0, 1e-12)
        # a hair wider than the reach: extra members are dropped by their weight below.
        reach = reach_in_half_widths(CUT_WEIGHT) * 1.000001 * safe
        lo = int(np.searchsorted(self.first, here[0] - reach[0], side="left"))
        hi = int(np.searchsorted(self.first, here[0] + reach[0], side="right"))
        band, members = self.centers[lo:hi], self.members[lo:hi]
        if len(band) and len(here) > 1:
            keep = (np.abs(band[:, 1:] - here[1:]) <= reach[1:]).all(axis=1)
            band, members = band[keep], members[keep]
        band = np.ascontiguousarray(band)
        weights = _fill(band, np.broadcast_to(safe, band.shape), here)
        if CUT_WEIGHT > 0.0:
            keep = weights >= CUT_WEIGHT
            members, weights = members[keep], weights[keep]
        return members, weights


    def weigh_many(self, heres: np.ndarray, look_span: np.ndarray) -> tuple:
        """The members that weigh at least the temperature for MANY looks of one span at once — (look index, member,
        weight) for every pair, the weights as _part makes them.

        Intention (BUILD_LOG 944, measured 2026-10-29): `weigh` was asked once per look — 262,654 looks a picture,
        each a handful of small numpy calls — and a Blender scene sat 60+ minutes in the tag read. Here the window
        on the sorted first axis is found for every look in one searchsorted, the pairs are laid out with one
        repeat, and the same arithmetic as `_part` (subtract, divide, square, sum, × -0.5, exp) runs over all of
        them: the same numbers for every pair, in one pass.
        """
        safe = np.maximum((self.span + look_span) / 2.0, 1e-12)
        reach = reach_in_half_widths(CUT_WEIGHT) * 1.000001 * safe
        heres = np.asarray(heres, dtype=np.float64)
        lo = np.searchsorted(self.first, heres[:, 0] - reach[0], side="left")
        hi = np.searchsorted(self.first, heres[:, 0] + reach[0], side="right")
        counts = np.maximum(hi - lo, 0)
        total = int(counts.sum())
        if total == 0:
            return (np.zeros(0, dtype=np.intp), np.zeros(0, dtype=np.intp), np.zeros(0, dtype=np.float64))
        look_idx = np.repeat(np.arange(len(heres), dtype=np.intp), counts)
        starts = np.repeat(np.cumsum(counts) - counts, counts)
        offsets = np.repeat(lo, counts) + (np.arange(total, dtype=np.intp) - starts)
        band, members = self.centers[offsets], self.members[offsets]
        if heres.shape[1] > 1:
            keep = (np.abs(band[:, 1:] - heres[look_idx, 1:]) <= reach[1:]).all(axis=1)
            band, members, look_idx = band[keep], members[keep], look_idx[keep]
        distance = np.subtract(band, heres[look_idx])
        np.divide(distance, safe, out=distance)
        np.square(distance, out=distance)
        summed = distance.sum(axis=1)
        np.multiply(summed, -0.5, out=summed)
        weights = np.exp(summed, out=summed)
        if CUT_WEIGHT > 0.0:
            keep = weights >= CUT_WEIGHT
            look_idx, members, weights = look_idx[keep], members[keep], weights[keep]
        return look_idx, members, weights


class SideOverlap:
    """One side's tag places, read against many looks in one batch."""

    def __init__(self, centers: np.ndarray, spans: np.ndarray, finite_strengths: bool = False) -> None:
        """Intention: the arrays are the batch's own (TagLayer.seen_by_many builds them); nothing outlives the batch.

        `finite_strengths` says every tag strength is a finite number; only
        then is skipping a zero weight sure to change nothing (0 * inf is not 0).
        """
        self.centers, self.spans = centers, spans
        self._safe: dict = {}
        self._kept = 0
        self._finite = bool(finite_strengths)
        self._groups: list | None = None

    @property
    def skips_zeros(self) -> bool:
        """Intention: true when `contributing` may be used — finite numbers and few enough tag sizes."""
        return self._span_groups() is not None

    def _span_groups(self):
        """Intention: the side's tags by size, made the first time they are asked for; None when skipping is not safe."""
        if self._groups is None:
            ok = (self._finite and len(self.centers) > 0 and self.centers.ndim == 2
                  and bool(np.isfinite(self.centers).all()) and bool(np.isfinite(self.spans).all()))
            groups: list = []
            if ok:
                sizes, which = np.unique(self.spans, axis=0, return_inverse=True)
                which = np.asarray(which).reshape(-1)
                # Intention (2026-11-06): grouping by size is worth it whenever it saves tags - fewer sizes than tags;
                # a tag a size saves nothing, so the full read is used. No number.
                if len(sizes) < len(self.centers):
                    groups = [SpanGroup(sizes[g], np.flatnonzero(which == g), self.centers)
                              for g in range(len(sizes))]
                else:
                    ok = False
            self._groups = groups if ok else False
        return self._groups or None

    def contributing(self, center, span) -> tuple:
        """The tags that can add to this look's reading, in their original order, and their weights.

        Intention: every other tag's weight is exactly 0.0, so leaving it out
        of the sum changes nothing; the weights given are tags._overlap's own.
        Returns None when this look cannot be read this way (not finite).
        """
        groups = self._span_groups()
        here = np.asarray(center, dtype=np.float64)
        look_span = np.asarray(span, dtype=np.float64)
        if groups is None or not (np.isfinite(here).all() and np.isfinite(look_span).all()):
            return None
        found = [group.weigh(here, look_span) for group in groups]
        idx = np.concatenate([members for members, _ in found])
        weights = np.concatenate([w for _, w in found])
        return in_tag_order(idx, weights, len(self.centers))

    def contributing_many(self, centers, span) -> tuple | None:
        """The tags that can add to MANY looks' readings (all of one span), as (look index, tag position, weight),
        sorted by look and then by tag position — the order `in_tag_order` gives one look.

        Intention (BUILD_LOG 944): `contributing` for a whole batch in one pass per span group; None when this side
        cannot be read this way (not finite), as `contributing` answers None.
        """
        groups = self._span_groups()
        heres = np.asarray(centers, dtype=np.float64)
        look_span = np.asarray(span, dtype=np.float64)
        if groups is None or not (np.isfinite(heres).all() and np.isfinite(look_span).all()):
            return None
        found = [group.weigh_many(heres, look_span) for group in groups]
        look_idx = np.concatenate([f[0] for f in found])
        members = np.concatenate([f[1] for f in found])
        weights = np.concatenate([f[2] for f in found])
        # Intention: one key (look, then tag position) sorts the pairs in one pass — the order in_tag_order gives.
        order = np.argsort(look_idx.astype(np.int64) * (len(self.centers) + 1) + members.astype(np.int64), kind="stable")
        return look_idx[order], members[order], weights[order]

    def _safe_reach(self, span: tuple) -> np.ndarray:
        """Intention: the joint half-width for this look size, as tags._overlap makes it, saved for the next look of the same size."""
        safe = self._safe.get(span)
        if safe is None:
            safe = np.maximum((self.spans + np.asarray(span)) / 2.0, 1e-12)
            if self._kept + safe.nbytes <= REACH_BYTES:
                self._safe[span] = safe
                self._kept += safe.nbytes
        return safe

    def weights(self, center, span) -> np.ndarray:
        """How much each tag overlaps one place — equal, bit for bit, to tags._overlap.

        Intention: the same Gaussian, split over cores when the list is big.
        """
        safe = self._safe_reach(tuple(span))
        here = np.asarray(center, dtype=np.float64)
        return _fill(self.centers, safe, here)
