# WARP3/projects/behemoth_eye/eye/picture_head/head_readings.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/head_readings.py
#  Used by   : picture_head/head.py (PictureHead.readings), picture_head/
#              tests/test_head_readings.py.
#  Uses      : eye/readings/ (ReadingShelf, Producer, ReadingsUse,
#              ReadingAid — the shared readings), picture_head/known.py,
#              picture_head/reality.py, picture_head/reality_gate.py,
#              eye/errors/makers.py (BY_NAME — each kind's true numbers),
#              eye/errors/lesson_well.py (to_size); numpy.
#  Description:
#    The picture head's readings, put on the shared shelf, and the head's
#    kinds as the first networks that use them.
#      * On the shelf: each taught kind's numbers ("kind: <kind>") and how
#        much its concept fires ("fires: <kind>"), "real" (the reality gate),
#        "temperature", "depth" (only where the Eye is given, as it draws
#        depth), "edges" and "taken as" (signs of a video frame,
#        readings/measures.py) — each known or unknown.
#      * Each kind is a user: taught each lesson what its own numbers
#        lacked from the readings it was given (and one more, in turn);
#        its activation layer taught which of them helped. Its own reading
#        is never given to it.
#      * `helper(kind)` is put on the kind's pair, so the numbers it
#        corrects pictures with have the readings' help added — only while
#        that help is measured to bring them nearer the truth.
#  User intention (Andrew, 2026-10-28): "we need to have it as a general data
#    system where all the networks can feed off of it ... anything can use and
#    can be trained to use if helpful through an activation system".
#    BUILD_LOG 882.
# ============================================================================
"""The head's readings on the shared shelf, and its kinds taught to use them where they help."""
from __future__ import annotations

import math

import numpy as np

from ..readings import Producer, ReadingAid, ReadingShelf, ReadingsUse
from ..readings.measures import EdgeMeasure, TakenAs
from ..readings.edge_bend import EdgeBend
from ..readings.light import Halos, LightSources
from ..readings.plumb_line import PlumbLine
from .known import halves, said

# Intention: the start of each kind's reading's name on the shelf, and of how much its concept fires (BUILD_LOG 883).
KIND = "kind: "
FIRES = "fires: "


class HeadReadings:
    """Intention: one head's producers on the shelf, the layer that chooses each kind's readings, and each kind's aid."""

    def __init__(self, head, kept: dict | None = None) -> None:
        """Intention: back as kept (the shelf's places, the layers, the aids); the Eye is given when it reads."""
        kept = kept or {}
        self.head = head
        self.eye = None
        self.shelf = ReadingShelf(kept.get("shelf"))
        self.use = ReadingsUse(head.device, kept.get("use"))
        self._aids_kept = dict(kept.get("aids", {}))
        self.aids: dict = {}
        self._state = ("", None)

    def offer_all(self) -> None:
        """Intention: every reading the head has now put on the shelf (a kind's once it has been taught)."""
        head = self.head
        for kind, part in sorted(head.parts.items()):
            if part.lessons > 0:
                self.shelf.offer(Producer(KIND + kind, part.numbers, self._kind_reader(part)))
                # Intention (Andrew, 2026-10-28 19:28: "different alterations that can happen"; BUILD_LOG 883): how
                # much each alteration's concept says it is there.
                if kind in head.book.pairs:
                    self.shelf.offer(Producer(FIRES + kind, ("fires",), self._fires_reader(kind)))
        # Intention (BUILD_LOG 883): measured from the picture itself — its edges, and signs it was a video frame.
        self.shelf.offer(Producer("edges", EdgeMeasure.numbers, EdgeMeasure().read))
        self.shelf.offer(Producer("taken as", TakenAs.numbers, TakenAs().read))
        # Intention (Andrew, 2026-10-28: "make sure we didnt throw out any babies in the bathwater"; BUILD_LOG 886): the
        # straight-line reading set aside in 876, back where any network can find whether it helps.
        self.shelf.offer(Producer("straight lines", PlumbLine.numbers, PlumbLine().read))
        # Intention (Andrew, 2026-10-28: "edges might need to be brought in to the lower form as well"; BUILD_LOG 892):
        # the lens read from long followed edges by the sub-equation, for any network that it helps.
        self.shelf.offer(Producer("edge bend", EdgeBend.numbers, EdgeBend().read))
        # Intention (Andrew, 2026-10-28: "We need to add light sources and halos"; "photogrammetry would not provide
        # the trueness of an image if it's not a real image"; BUILD_LOG 893): measured light — real pictures only.
        self.shelf.offer(Producer("light sources", LightSources.numbers, self._real_only(LightSources())))
        self.shelf.offer(Producer("halos", Halos.numbers, self._real_only(Halos())))
        self.shelf.offer(Producer("real", ("real",), self._real))
        self.shelf.offer(Producer("temperature", ("coolest", "middle", "warmest"), self._temperature))
        self.shelf.offer(Producer("depth", ("near", "middle", "far"), self._depth, cost=1.0))

    def state(self, picture):
        """Intention: the picture read whole (the head's own state of it), once per picture."""
        key = ReadingShelf.key(picture)
        if self._state[0] != key:
            self._state = (key, self.head.firing.state(picture))
        return self._state[1]

    def _kind_reader(self, part):
        """Intention: a kind's numbers as its reading pair says them (its own pair, never with any help added)."""
        def read(picture, told=None):
            value, sure = halves(part.reading, self.state(picture))
            return {n: said(v, s, True) for n, v, s in zip(part.numbers, value[0], sure[0])}
        return read

    def _fires_reader(self, kind: str):
        """Intention: how much a kind's concept says "is" over "is not" (-1..1), known once it has been taught."""
        def read(picture, told=None):
            concept = self.head.book.pairs[kind]
            if int(concept.pair.normal.batches) == 0:
                return {"fires": {"known": False, "sure": 0.0, "why": "never taught"}}
            return {"fires": said(self.head.firing.strength(concept, self.state(picture)), 1.0, True)}
        return read

    def _real_only(self, measure):
        """Intention (BUILD_LOG 893): a measure of the real world's light, said unknown in the head for pictures that
        are not real."""
        def read(picture, told=None):
            if not self.head.real:
                return {n: {"known": False, "sure": 0.0, "why": "not a real picture"} for n in measure.numbers}
            return measure.read(picture, told)
        return read

    def _real(self, picture, told=None) -> dict:
        """Intention: how much the gate says real, when it knows."""
        got = self.head.gate.read(picture)
        if not got.get("known"):
            return {"real": {"known": False, "sure": float(got.get("sure", 0.0)), "why": got.get("why", "not known")}}
        return {"real": said(got["strength"], got["sure"], True)}

    def _temperature(self, picture, told=None) -> dict:
        """Intention: the coolest, middle and warmest temperature, each as -1..1 of the head's scale, when known."""
        from .reality import _unit
        got = self.head.temperature.read(picture) if self.head.real else {"known": False, "why": "not a real picture"}
        names = ("coolest", "middle", "warmest")
        if not got.get("known"):
            return {n: {"known": False, "sure": float(got.get("sure", 0.0)), "why": got.get("why", "not known")} for n in names}
        return {n: said(float(_unit(np.array([got[f"{n} K"]]))[0]) * 2.0 - 1.0, got["sure"], True) for n in names}

    def _depth(self, picture, told=None) -> dict:
        """Intention: near, middle and far depth (squashed metres), where the Eye is given and its drawings agree."""
        names = ("near", "middle", "far")
        why = "no Eye here" if self.eye is None else ("not a real picture" if not self.head.real else "")
        got = {"known": False, "why": why} if why else self.head.depth.read(self.eye, picture)
        if not got.get("known"):
            return {n: {"known": False, "sure": float(got.get("sure", 0.0)), "why": got.get("why", "not known")} for n in names}
        return {n: said(math.tanh(got[f"{n} m"] / 10.0), got["sure"], True) for n in names}

    def others(self, kind: str) -> list:
        """Intention: the readings a kind may be given — all on the shelf but its own (its numbers and its firing)."""
        return sorted(n for n in self.shelf.producers if n not in (KIND + kind, FIRES + kind))

    def aid(self, kind: str, numbers) -> ReadingAid:
        """Intention: the kind's aid (born answering nought, or back as kept)."""
        if kind not in self.aids:
            self.aids[kind] = ReadingAid(kind, numbers, self.head.device, self._aids_kept.pop(kind, None))
        return self.aids[kind]

    def record(self, picture, eye=None) -> dict:
        """Intention: every reading of the picture (depth only when the Eye is given), as plain data for its record."""
        self.eye = eye if eye is not None else self.eye
        self.offer_all()
        names = [n for n in self.shelf.producers if n != "depth" or self.eye is not None]
        return self.shelf.run(picture, names).record()

    def teach(self, lesson) -> dict:
        """Intention: one lesson — the kind's aid measured and taught what its numbers lacked, from the readings given
        and one more in turn; its layer taught which of them helped."""
        from ..errors.lesson_well import to_size
        from ..errors.makers import BY_NAME
        kind = lesson.kind
        part = self.head.parts.get(kind)
        if part is None or kind not in BY_NAME:
            return {}
        self.offer_all()
        _, high, wide = lesson.truth.shape
        big = to_size(lesson.shown, high, wide)
        exact = np.zeros(len(part.numbers))
        given = np.clip(np.asarray(BY_NAME[kind].parameters(lesson.strength), dtype=np.float64), -1.0, 1.0)[:len(exact)]
        exact[:len(given)] = given
        lacking = exact - part.read_numbers(big, plain=True)
        state, names = self.state(big), self.others(kind)
        tried = self.use.to_try(kind, state, names)
        everything = self.shelf.run(big, tried)
        aid = self.aid(kind, part.numbers)
        helped = aid.helped(everything, tried, lacking)
        out = aid.teach(everything.row(tried), lacking)
        out.update(self.use.teach(kind, state, names, helped))
        self.head.changed = True
        return out

    def helper(self, kind: str):
        """Intention: what the kind's pair adds to its numbers — the given readings' help, only while it helps."""
        def aided(big, numbers):
            aid = self.aids.get(kind)
            if aid is None or not aid.helps():
                return numbers
            self.offer_all()
            names = self.others(kind)
            given = self.use.given(kind, self.state(big), names)
            if not given:
                return numbers
            row = self.shelf.run(big, given).row(given)
            return np.clip(np.asarray(numbers, dtype=np.float64) + aid.adds(row), -1.0, 1.0)
        return aided

    def kept(self) -> dict:
        """Intention: plain data to keep with the head."""
        aids = dict(self._aids_kept)
        aids.update({k: a.kept() for k, a in self.aids.items()})
        return {"shelf": self.shelf.kept(), "use": self.use.kept(), "aids": aids}
