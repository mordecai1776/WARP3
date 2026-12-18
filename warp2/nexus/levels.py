# WARP3/warp2/nexus/levels.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/levels.py
#  Used by   : warp2/nexus/{family,control,here}.py, warp2/nexus/tests/.
#  Uses      : stdlib dataclasses.
#  Description:
#    The levels a machine can stand at, from the nexus layers plan Andrew
#    approved (muse-99, go in muse-103): a golem (a light warp on a phone or
#    device, not a nexus) below; the personal nexus (Layer 0, the person's
#    own machine, where his intention is law); extension nexuses (Layer 1,
#    bigger machines serving Layer 0 — a home server, the stronger PC); and
#    higher nexuses (Layer 2 and up). Levels are numbers so they can layer as
#    deep as they come; the names are only the first ones.
#  User intention (Andrew, 2026-11-04 00:01): "the system recognizes levels of
#    control. The nexuses should be able to layer in levels."
# ============================================================================
"""The levels a machine stands at, and its standing: whose family, which level."""
from __future__ import annotations

from dataclasses import dataclass

# Intention: a golem stands below the person's own nexus; the nexus layers count up from it (muse-99).
GOLEM, PERSONAL, EXTENSION, HIGHER = -1, 0, 1, 2
_NAMES = {"golem": GOLEM, "personal": PERSONAL, "extension": EXTENSION, "higher": HIGHER}


def level_named(said) -> int:
    """Intention: a level from its name, or a layer's own number for layers above the named ones."""
    if isinstance(said, int):
        return said
    text = str(said).strip().lower()
    if text in _NAMES:
        return _NAMES[text]
    return int(text)


def name_of(level: int) -> str:
    """Intention: a level said in words."""
    for name, number in _NAMES.items():
        if number == level:
            return name
    return f"layer {level}"


@dataclass(frozen=True)
class Standing:
    """A machine's place: its name, its own key, its family (the owner key's public half), and its level."""

    machine: str
    key: str
    family: str
    level: int

    def is_nexus(self) -> bool:
        """Intention: every level from the personal nexus up is a nexus; a golem is not."""
        return self.level >= PERSONAL
