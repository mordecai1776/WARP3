# WARP2/projects/behemoth_eye/eye/picture_head/reality.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/reality.py
#  Used by   : picture_head/head.py (PictureHead.reality), picture_head/
#              through.py.
#  Uses      : eye/depth_painter.py (through the Eye's depth action pair, its
#              own file and lessons left as they are), eye/errors/
#              error_concept.py (FlowerReader), eye/errors/lesson_well.py
#              (to_size), picture_head/known.py, pairs/pop_pair.py; numpy,
#              torch.
#  Description:
#    What the head reads of the real world in a picture, each known or
#    unknown (picture_head/known.py):
#      * DEPTH — the Eye's depth action pair draws the depth map, twice from
#        two starting canvases; where the two agree within KNOWN_SPREAD
#        (of its log scale) the depth is known. Said as the share known and
#        the near, middle and far distances over what is known. Drawn at
#        LONGEST on its longest side (0.5 s at 48 x 64 per drawing,
#        measured), the full map on asking (`depth_map`).
#      * TEMPERATURE — the temperature of the materials, its own pair, read
#        at each place of the picture through the flower (as the colour pair
#        reads). It is taught only from pictures with measured temperatures
#        (`teach`); until it has been, every temperature is said unknown —
#        none is guessed.
#  User intention (Andrew, 2026-10-27): "Make sure things like depth and
#    temperature are in there as well" — as reality readings; "There should
#    also be something for those when they are unknown". BUILD_LOG 820.
# ============================================================================
"""Depth and temperature, read by the head, each known or unknown."""
from __future__ import annotations

import math

import numpy as np
import torch

from ...pairs.fronts import VECTOR
from ...pairs.pop_pair import PopPair
from .known import halves, said

# Intention: the longest side the depth is drawn at when a picture comes through.
LONGEST = 64
# Intention: two drawings that differ by more than this share of the depth scale at a pixel leave its depth unknown.
KNOWN_SPREAD = 0.05
# Intention: the temperatures kept between, in kelvin (deep cold to a flame), on a log scale.
COLDEST, HOTTEST = 50.0, 3000.0
# Intention: the most places a temperature is read at for one picture (an even grid).
PLACES = 1024


def small(picture: np.ndarray, longest: int) -> np.ndarray:
    """Intention: the picture brought to `longest` on its longest side (itself when it is not bigger)."""
    from ..errors.lesson_well import to_size
    picture = np.asarray(picture, dtype=np.float64)
    _, high, wide = picture.shape
    if max(high, wide) <= longest:
        return picture
    share = longest / float(max(high, wide))
    return to_size(picture, max(1, round(high * share)), max(1, round(wide * share)))


class DepthReality:
    """Intention: the depth in a picture, from the Eye's own depth action pair, known where its drawings agree."""

    def __init__(self, source=None) -> None:
        """Intention: `source` gives the Eye's depth pair (or None when the Eye has none)."""
        self.source = source

    def read(self, eye, picture: np.ndarray) -> dict:
        """Intention: the share of the picture whose depth is known, and its near, middle and far metres there."""
        painter = self.source() if callable(self.source) else None
        if painter is None:
            return said(0.0, 0.0, False, "the Eye has no depth pair here")
        from ..depth_painter import depth_to_unit
        first, second = self._two(eye, painter, small(picture, LONGEST))
        known = np.abs(depth_to_unit(first) - depth_to_unit(second)) <= KNOWN_SPREAD
        out = {"known": bool(known.any()), "known share": round(float(known.mean()), 4),
               "sure": round(float(1.0 - min(1.0, np.abs(depth_to_unit(first) - depth_to_unit(second)).mean()
                                             / KNOWN_SPREAD / 4.0)), 4)}
        if known.any():
            metres = ((first + second) / 2.0)[known]
            out.update({"near m": round(float(np.percentile(metres, 5)), 3),
                        "middle m": round(float(np.median(metres)), 3),
                        "far m": round(float(np.percentile(metres, 95)), 3)})
        else:
            out["why"] = "its two drawings disagree everywhere"
        return out

    def depth_map(self, eye, picture: np.ndarray, longest: int = 0) -> dict:
        """Intention: on asking — the depth map in metres (at `longest`, or the picture's own size), and where it is known."""
        painter = self.source() if callable(self.source) else None
        if painter is None:
            return {"metres": None, "known": None, "why": "the Eye has no depth pair here"}
        from ..depth_painter import depth_to_unit
        first, second = self._two(eye, painter, small(picture, longest) if longest else picture)
        return {"metres": (first + second) / 2.0,
                "known": np.abs(depth_to_unit(first) - depth_to_unit(second)) <= KNOWN_SPREAD}

    @staticmethod
    def _two(eye, painter, picture: np.ndarray) -> tuple:
        """Intention: the depth pair's two drawings of the picture, from two starting canvases."""
        from ..heads import Metadata
        taken = eye.heads.take("picture", np.asarray(picture, dtype=np.float32), Metadata("picture"))
        return painter.draw_depth(eye, taken, seed=0), painter.draw_depth(eye, taken, seed=1)


class TemperatureReality:
    """Intention: the temperature of the materials at each place of a picture — its own pair, unknown until taught."""

    def __init__(self, device: str = "", pair: PopPair | None = None, lessons: int = 0) -> None:
        """Intention: born answering nought and untaught, so every temperature is unknown until pictures with measured
        temperatures teach it."""
        from ..errors.error_concept import FlowerReader
        self.reader = FlowerReader()
        self.pair = pair or PopPair("reality:temperature", ["temperature", "unused"], VECTOR, device,
                                    width=self.reader.width)
        self.lessons = int(lessons)
        if pair is None:
            for net in (self.pair.normal, self.pair.inverse):
                with torch.no_grad():
                    net.model.classifier.weight.zero_()
                    net.model.classifier.bias.zero_()

    def read(self, picture: np.ndarray) -> dict:
        """Intention: the share of places whose temperature is known, and its coolest, middle and warmest there."""
        if self.lessons == 0:
            return said(0.0, 0.0, False, "never taught: no picture with measured temperatures yet")
        value, sure = self._at(np.asarray(picture, dtype=np.float64))
        known = sure >= 0.75
        out = {"known": bool(known.any()), "known share": round(float(known.mean()), 4),
               "sure": round(float(sure.mean()), 4)}
        if known.any():
            kelvin = _kelvin(value[known])
            out.update({"coolest K": round(float(np.percentile(kelvin, 5)), 1),
                        "middle K": round(float(np.median(kelvin)), 1),
                        "warmest K": round(float(np.percentile(kelvin, 95)), 1)})
        else:
            out["why"] = "its two halves disagree everywhere"
        return out

    def teach(self, picture: np.ndarray, kelvin: np.ndarray) -> dict:
        """Intention: one picture with its measured temperatures (kelvin, the picture's size) taught at its places."""
        picture = np.asarray(picture, dtype=np.float64)
        where = _places(*picture.shape[1:])
        rows = self.reader.rows(picture, where)
        unit = _unit(np.asarray(kelvin, dtype=np.float64)[where[:, 0].astype(int), where[:, 1].astype(int)])
        wanted = torch.from_numpy(np.stack([unit * 2.0 - 1.0, np.zeros_like(unit)], axis=1)).float()
        self.lessons += 1
        return self.pair.learn_values(rows, wanted)["normal"]

    def _at(self, picture: np.ndarray) -> tuple:
        """Intention: the pair's temperature (0..1 of its scale) and sureness at an even grid of places."""
        rows = self.reader.rows(picture, _places(*picture.shape[1:]))
        value, sure = halves(self.pair, rows)
        return (value[:, 0] + 1.0) / 2.0, sure[:, 0]

    def kept(self) -> dict:
        """Intention: the pair and how many pictures taught it."""
        return {"pair": self.pair.kept(), "lessons": self.lessons}

    @classmethod
    def restore(cls, kept: dict | None, device: str = "") -> "TemperatureReality":
        """Intention: back as it was kept (nothing kept: new and untaught)."""
        if not kept:
            return cls(device)
        return cls(device, PopPair.restore(kept["pair"], device), int(kept.get("lessons", 0)))


def _places(high: int, wide: int) -> np.ndarray:
    """Intention: an even grid of at most PLACES places, as (rows, columns) floats."""
    step = max(1, int(math.ceil(math.sqrt(high * wide / PLACES))))
    yy, xx = np.mgrid[0:high:step, 0:wide:step]
    return np.stack([yy.ravel(), xx.ravel()], axis=1).astype(np.float64)


def _unit(kelvin: np.ndarray) -> np.ndarray:
    """Intention: kelvin to 0..1 on a log scale between COLDEST and HOTTEST."""
    k = np.clip(kelvin, COLDEST, HOTTEST)
    return np.log(k / COLDEST) / math.log(HOTTEST / COLDEST)


def _kelvin(unit: np.ndarray) -> np.ndarray:
    """Intention: 0..1 of the scale back to kelvin."""
    return COLDEST * np.exp(np.clip(unit, 0.0, 1.0) * math.log(HOTTEST / COLDEST))
