# WARP3/projects/behemoth_eye/eye/heads/metadata.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/metadata.py
#  Used by   : heads/readers.py, heads/registry.py, eye/eye.py, heads/tests.
#  Uses      : heads/shapes.py; numpy; (stdlib) dataclasses, json.
#  Description:
#    The metadata side of every head. Every piece of data carries a record:
#    what modality it is, its shape and true size, its value type, its rates
#    (sample rate, frame rate, spacing), and its ORIGIN — where it came from,
#    what made it, how it was made, and what it was made from. The record is
#    open: anything else can be added under `extra` without changing this
#    file. It becomes data exactly like any other (1-D: its bytes), so the Eye
#    reads it through the same ladder, and turns back into the same record.
#  User intention (Andrew, 2026-09-19):
#    "There should also be a side of each for metadata that will also be
#    treated like that." "make sure that we build in systems to have
#    metadata for all of it so we can add in origins for sounds".
# ============================================================================
"""Metadata records with origins, and their bytes as 1-D data."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

import numpy as np

from .shapes import Shape

# Intention: metadata is a line of bytes, so it is 1-D.
METADATA_SHAPE = Shape(1, False)


@dataclass
class Origin:
    """Where a piece of data came from.

    Intention: `source` is where it was found (a file, a web address, a
    microphone). `maker` is what made it — "a dog barking", "a camera", "the
    Eye itself". `how` is captured, generated, derived or unknown.
    `derived_from` names what it was made from, so a chain of origins can be
    followed back. `extra` holds anything else about its origin.
    """

    source: str = ""
    maker: str = ""
    how: str = "unknown"
    place: str = ""
    when: str = ""
    device: str = ""
    licence: str = ""
    derived_from: list = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class Metadata:
    """Everything known about one piece of data, besides the data itself.

    Intention: `rates` holds the numbers that tie data to the world — sample
    rate, frame rate, pixel spacing, the time it starts at — so two
    modalities of the same moment can be lined up. `extra` is open.
    """

    modality: str
    shape: str = ""
    size: list = field(default_factory=list)
    dtype: str = ""
    rates: dict = field(default_factory=dict)
    units: str = ""
    origin: Origin = field(default_factory=Origin)
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        """Intention: plain data, in a fixed key order, so the same record is always the same bytes."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Metadata":
        """Intention: a record back from plain data; unknown keys go to `extra`, never dropped."""
        data = dict(data)
        origin_data = dict(data.pop("origin", {}) or {})
        known_origin = set(Origin.__dataclass_fields__)
        origin = Origin(**{k: v for k, v in origin_data.items() if k in known_origin})
        origin.extra.update({k: v for k, v in origin_data.items() if k not in known_origin})
        known = set(cls.__dataclass_fields__) - {"origin"}
        made = cls(**{k: v for k, v in data.items() if k in known}, origin=origin)
        made.extra.update({k: v for k, v in data.items() if k not in known})
        return made

    def as_bytes(self) -> bytes:
        """Intention: the record as canonical JSON in UTF-8 — the same record, the same bytes."""
        return json.dumps(self.as_dict(), sort_keys=True, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")

    def as_array(self) -> np.ndarray:
        """Intention: the metadata side of a head — its bytes as one channel of 1-D data."""
        return np.frombuffer(self.as_bytes(), dtype=np.uint8).reshape(1, -1).copy()

    @classmethod
    def from_array(cls, data) -> "Metadata":
        """Intention: the exact record back from its bytes."""
        raw = np.asarray(data, dtype=np.uint8).reshape(-1).tobytes()
        return cls.from_dict(json.loads(raw.decode("utf-8")))
