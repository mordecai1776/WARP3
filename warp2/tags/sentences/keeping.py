# WARP3/warp2/tags/sentences/keeping.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/keeping.py
#  Used by   : warp2/work/side/sentence_roles.py (the turn that learns them
#              writes, and anything that tags reads), warp2/tags/sentences/
#              tests/.
#  Uses      : warp2/tags/sentences/places.py (Turn), warp2/tags/sentences/
#              roles.py (Roles), warp2/record/kept_file.py (read_kept,
#              write_kept - kept by the warp's own compression like every
#              other file of the record); numpy, pathlib.
#  Description:
#    THE ROLES KEPT, so a sentence can be tagged without learning them again.
#    What has to be kept is the roles themselves AND the way from a word's raw
#    neighbour counts to a place (places.Turn), because a word met later must
#    be put in the same space the roles were found in, not a space of its own.
#    Kept as one file through the warp's own kept-file path, so it is
#    compressed by function like the rest of the record and nothing new has to
#    be taught how to read it.
#  User intention (Andrew, 2026-12-01): the sentence parts, in the tag system.
#    His rule on the record: everything is kept through compression by
#    function. BUILD_LOG 2482.
# ============================================================================
"""The roles and the way to a place, kept in one file and read back."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from warp2.tags.sentences.places import Turn
from warp2.tags.sentences.roles import Roles

HOME = "sentence_roles"
FILE = "roles.json"


def where(state) -> Path:
    """Intention: the file the roles live in, beside the rest of what the warp keeps of itself."""
    return Path(state) / HOME / FILE


def written(roles: Roles, turn: Turn, said: dict | None = None) -> dict:
    """Intention: everything needed to tag a sentence again, as plain values - the roles, their middles, and the
    way from counts to a place. Numbers go out as lists because that is what a kept file holds."""
    return {"of_word": dict(roles.of_word),
            "middles": {name: middle.tolist() for name, middle in roles.middles.items()},
            "frame": list(turn.frame),
            "spread": turn.spread.tolist(),
            "middle": turn.middle.tolist(),
            "directions": turn.directions.tolist(),
            "said": dict(said or roles.said())}


def read_back(kept: dict) -> tuple:
    """Intention: the roles and the way, back from what was kept - or (None, None) when there is nothing kept."""
    if not isinstance(kept, dict) or not kept.get("of_word") or not kept.get("directions"):
        return None, None
    roles = Roles(kept["of_word"], {name: np.asarray(middle, dtype=np.float64)
                                    for name, middle in (kept.get("middles") or {}).items()})
    turn = Turn(kept.get("frame") or [], np.asarray(kept["spread"], dtype=np.float64),
                np.asarray(kept["middle"], dtype=np.float64),
                np.asarray(kept["directions"], dtype=np.float64))
    return roles, turn


def keep(state, roles: Roles, turn: Turn, said: dict | None = None) -> Path:
    """Intention: the roles written where they live; the path they went to."""
    from warp2.record.kept_file import write_kept
    path = where(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_kept(path, written(roles, turn, said))
    return path


def kept(state) -> tuple:
    """Intention: the roles and the way as they stand, or (None, None) when none have been found yet."""
    from warp2.record.kept_file import read_kept
    return read_back(read_kept(where(state), dict))
