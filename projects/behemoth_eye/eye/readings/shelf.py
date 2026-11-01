# WARP2/projects/behemoth_eye/eye/readings/shelf.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/shelf.py
#  Used by   : readings/use.py, readings/aid.py, eye/picture_head/
#              head_readings.py, readings/tests/test_readings.py.
#  Uses      : numpy, torch.
#  Description:
#    The shelf every reading is put on.
#      * Producer: one reading — a name, the names of its numbers, and how
#        it is read from a picture (each number said known or unknown, as
#        picture_head/known.py says them).
#      * ReadingShelf: the producers, each given fixed places in a WIDTH
#        row when it is first offered (kept, so a network fed the row never
#        changes width and never finds a reading moved). Each reading runs
#        once per picture: asked again for the same picture, the kept
#        answer is given. A reading that cannot be read says unknown, why.
#      * ReadingSet: one picture's readings — as a plain record, and as the
#        WIDTH row (each number's value where known, and 1 / 0 for known),
#        with only the readings a network is given filled in.
#  User intention (Andrew, 2026-10-28): "It should be something that's ran
#    and then anything can use". BUILD_LOG 882.
# ============================================================================
"""The shelf of shared readings: each run once per picture, each in fixed places of one row."""
from __future__ import annotations

import time
import zlib

import numpy as np
import torch

# Intention: the row every network fed readings is given — two places (value, known) for each number (room for every
# kind's numbers and firing, and the measures — BUILD_LOG 883).
WIDTH = 512
# Intention: how many pictures' readings are kept (the newest), so asking again does not run them again.
KEPT_PICTURES = 8


class Producer:
    """Intention: one shared reading — its name, its numbers, and how it is read."""

    def __init__(self, name: str, numbers, read, cost: float = 0.0) -> None:
        """Intention: `read(picture, told)` gives {number: {"known", "sure", "value" when known, "why" when not}}."""
        self.name, self.numbers, self.read, self.cost = str(name), tuple(str(n) for n in numbers), read, float(cost)


class ReadingSet:
    """Intention: one picture's readings, as a record and as the fixed row."""

    def __init__(self, said: dict, places: dict) -> None:
        """Intention: `said` by reading then number; `places` where each reading sits in the row."""
        self.said, self.places = dict(said), dict(places)

    def names(self) -> list:
        """Intention: the readings read for this picture."""
        return sorted(self.said)

    def known(self, name: str) -> bool:
        """Intention: whether any number of the reading is known."""
        return any(one.get("known") for one in self.said.get(name, {}).values())

    def row(self, given=None) -> torch.Tensor:
        """Intention: (WIDTH,) — for each given reading (all, when None) each number's value where known and 1 for
        known; everything else 0, so a reading not given looks exactly like one not known."""
        out = torch.zeros(WIDTH)
        for name in (self.names() if given is None else given):
            if name not in self.said or name not in self.places:
                continue
            start = int(self.places[name][0])
            for i, one in enumerate(self.said[name].values()):
                if one.get("known"):
                    out[start + 2 * i] = float(np.clip(one.get("value", 0.0), -1.0, 1.0))
                    out[start + 2 * i + 1] = 1.0
        return out

    def record(self) -> dict:
        """Intention: plain data for a piece's record, so every network reading the record sees them."""
        return {name: {n: dict(one) for n, one in said.items()} for name, said in sorted(self.said.items())}


class ReadingShelf:
    """Intention: the producers, their places in the row, and the newest pictures' readings."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: places back as kept (so nothing moves across a restart); no producers until offered."""
        kept = kept or {}
        self.places = {str(k): [int(v[0]), int(v[1])] for k, v in dict(kept.get("places", {})).items()}
        self.no_room: list = list(kept.get("no_room", []))
        self.producers: dict = {}
        self.seconds: dict = {str(k): float(v) for k, v in dict(kept.get("seconds", {})).items()}
        self._pictures: dict = {}

    def offer(self, producer: Producer) -> bool:
        """Intention: a producer put on the shelf, given places at the end of the row the first time it is offered —
        False (and noted) when the row has no room left for it."""
        self.producers[producer.name] = producer
        if producer.name in self.places:
            return True
        start = max([s + n for s, n in self.places.values()], default=0)
        need = 2 * len(producer.numbers)
        if start + need > WIDTH:
            if producer.name not in self.no_room:
                self.no_room.append(producer.name)
            return False
        self.places[producer.name] = [start, need]
        return True

    @staticmethod
    def key(picture) -> str:
        """Intention: the same picture gives the same key (its shape and a checksum of its values)."""
        p = np.ascontiguousarray(np.asarray(picture, dtype=np.float32))
        return f"{p.shape}:{zlib.crc32(p.tobytes()):08x}"

    def run(self, picture, names=None, told=None) -> ReadingSet:
        """Intention: the asked readings (every one, when None) of a picture — each run once for it; a reading that
        fails says unknown and why, so nothing waits on it."""
        key = self.key(picture)
        have = self._pictures.pop(key, {})
        for name in (sorted(self.producers) if names is None else names):
            producer = self.producers.get(name)
            if producer is None or name in have:
                continue
            began = time.perf_counter()
            try:
                have[name] = {n: dict(one) for n, one in dict(producer.read(picture, told)).items()}
            except Exception as exc:  # one reading that cannot be read must not stop the others
                have[name] = {n: {"known": False, "sure": 0.0, "why": f"could not be read: {exc}"[:160]}
                              for n in producer.numbers}
            spent = time.perf_counter() - began
            self.seconds[name] = round(spent if name not in self.seconds else 0.9 * self.seconds[name] + 0.1 * spent, 4)
        self._pictures[key] = have
        while len(self._pictures) > KEPT_PICTURES:
            self._pictures.pop(next(iter(self._pictures)))
        wanted = set(have) if names is None else {n for n in names if n in have}
        return ReadingSet({n: have[n] for n in wanted}, self.places)

    def kept(self) -> dict:
        """Intention: the places (and what found no room, and what each costs) to keep."""
        return {"places": {k: list(v) for k, v in self.places.items()}, "no_room": list(self.no_room),
                "seconds": dict(self.seconds)}
