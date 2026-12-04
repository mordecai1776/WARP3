# WARP3/projects/behemoth_eye/eye/door_count.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/door_count.py
#  Used by   : eye/warp_eye.py (WarpEye.piece counts every piece that comes through the warp's door; WarpEye.save
#              writes the count), eye/tests/test_every_piece_through_the_door_is_counted.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept), when the warp is beside the Eye; (stdlib) pathlib.
#  Description:
#    WHAT CAME THROUGH THE WARP'S DOOR TO THE EYE, COUNTED. The door (WarpEye.piece) takes the dehydrated form -
#    a formed tag - and anything else only when the caller says `not_dehydrated=True` "and be counted". Until
#    2026-12-03 nothing counted it, and the Eye's own teaching and reading (EyePart.learn, EyePart.read) said it
#    for every lesson of every part, so the rule guarded nothing and nobody could see that. This keeps, for each
#    kind of input, how many pieces came in dehydrated and how many did not, in door.json beside the Eye, added
#    to at every save. The number is the measure of Andrew's rule: it is met when "not_dehydrated" stops growing.
#  User intention (Andrew, 2026-12-01 21:46): "the eye should only be able to learn on dehydrated tags it should
#    only be able to run in that form". (2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND
#    GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS".
# ============================================================================
"""How many pieces came through the warp's door to the Eye dehydrated, and how many did not, by kind of input."""
from __future__ import annotations

from pathlib import Path

FILE = "door.json"
WAYS = ("dehydrated", "not_dehydrated")


class DoorCount:
    """The pieces this process has let through the door and not yet written down."""

    def __init__(self) -> None:
        """Intention: nothing through yet."""
        self.fresh = {way: {} for way in WAYS}

    def seen(self, modality: str, dehydrated: bool) -> None:
        """Intention: one piece through the door, by its kind of input and whether it came as a dehydrated tag."""
        mine = self.fresh[WAYS[0] if dehydrated else WAYS[1]]
        mine[str(modality)] = int(mine.get(str(modality), 0)) + 1

    def write(self, home) -> dict:
        """Intention: what was counted and not yet written is added to the kept totals beside the Eye; the totals
        as they now stand. With no folder (an Eye that is never saved) the count stays in this process."""
        if home is None:
            return self.fresh
        from warp2.record.kept_file import write_kept
        kept = read(home)
        for way in WAYS:
            for modality, many in self.fresh[way].items():
                kept[way][modality] = int(kept[way].get(modality, 0)) + int(many)
        write_kept(Path(home) / FILE, kept, indent=1, sort_keys=True)
        self.fresh = {way: {} for way in WAYS}
        return kept


def read(home) -> dict:
    """Intention: the kept totals for one Eye's folder; nothing counted yet reads as nothing through."""
    from warp2.record.kept_file import read_kept
    kept = read_kept(Path(home) / FILE, dict)
    return {way: {str(k): int(v) for k, v in dict(kept.get(way) or {}).items()} for way in WAYS}


def share_dehydrated(totals: dict):
    """Intention: of every piece through the door, the share that came dehydrated; None when none has come."""
    came = sum(totals[WAYS[0]].values())
    every = came + sum(totals[WAYS[1]].values())
    return came / every if every else None
