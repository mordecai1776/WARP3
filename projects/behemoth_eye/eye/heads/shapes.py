# WARP3/projects/behemoth_eye/eye/heads/shapes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/shapes.py
#  Used by   : heads/readers.py, heads/registry.py, ladder/levels.py,
#              ladder/glimpse.py, ladder/looks.py, eye/adapters.py, tests.
#  Uses      : nothing.
#  Description:
#    The seven shapes data can come in: time alone, and 1-D, 2-D or 3-D space,
#    each with or without time. Data of a shape is an array of
#    (channels, *space, time?) of any size. Each shape also has its retina:
#    how many points one glimpse samples along each axis. A glimpse can sit
#    anywhere at any scale, so the retina is how finely the Eye looks, never
#    how much of the data it can take.
#  User intention (Andrew, 2026-09-19):
#    "max is 3d in time down to just 1d ... to 3d which will be actual 3d in
#    time. We need it to handle and be trained for every combination."
# ============================================================================
"""The seven shapes: time alone, and 1-D/2-D/3-D space with or without time."""
from __future__ import annotations

from dataclasses import dataclass

# Intention: points per axis in one glimpse. Every shape samples about the
# same number of points (64 to 81), so a glimpse costs the same whatever the
# shape. Time gets fewer points than space where both are present, because a
# glimpse moves through time by being placed again, not by being wider.
RETINA = {
    (0, True): (64,),
    (1, False): (64,),
    (1, True): (16, 4),
    (2, False): (8, 8),
    (2, True): (4, 4, 4),
    (3, False): (4, 4, 4),
    (3, True): (3, 3, 3, 3),
}


@dataclass(frozen=True)
class Shape:
    """How many axes of space, and whether there is a time axis after them.

    Intention: the only thing a head has to say about its data's shape. The
    data is then an array of (channels, *space, time?).
    """

    space: int
    timed: bool
    detail: tuple = ()

    def __post_init__(self) -> None:
        """Intention: only the seven shapes exist; anything else is an error, never guessed."""
        if (self.space, self.timed) not in RETINA:
            raise ValueError(f"no shape with {self.space} space axes and timed={self.timed}")
        if self.detail and len(self.detail) != self.axes:
            raise ValueError(f"{self.name()} needs a retina of {self.axes} axes, got {self.detail}")

    @property
    def axes(self) -> int:
        """Intention: how many axes the data has after its channel axis."""
        return self.space + (1 if self.timed else 0)

    @property
    def retina(self) -> tuple:
        """How many points one glimpse samples along each axis.

        Intention: the shape's own retina, unless a head says its data must
        be read point for point (`detail`) — the WARP's named-number records,
        whose values are separate names, not a picture to be seen coarsely.
        Only where needed (Andrew: adapters "only where needed").
        """
        return tuple(self.detail) if self.detail else RETINA[(self.space, self.timed)]

    def name(self) -> str:
        """Intention: the shape in the words a person would use."""
        if self.space == 0:
            return "time"
        return f"{self.space}-D" + (" in time" if self.timed else "")

    @classmethod
    def all(cls) -> list:
        """Intention: every shape, so each can be handled and trained."""
        return [cls(space, timed) for space, timed in RETINA]

    @classmethod
    def named(cls, name: str) -> "Shape":
        """Intention: a shape back from its name, as a metadata record stores it."""
        for shape in cls.all():
            if shape.name() == name:
                return shape
        raise ValueError(f"no shape named {name!r}")
