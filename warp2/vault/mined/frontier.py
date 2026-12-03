# WARP3/warp2/vault/mined/frontier.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/frontier.py
#  Used by   : warp2/vault/mined/dig.py; tests/.
#  Uses      : warp2/vault/mined/{rule,permutations}.py (starters, COUNT); warp2/record/kept_file.py.
#  Description:
#    HOW FAR THE MINING HAS GOT. One small file in the vault (frontier.json)
#    says the next starter to run: the seed size, the combination of settings
#    and the starter. Every starter of a seed size is run under one
#    combination, then the next combination; when every combination is done
#    the mining goes deeper. 0445x - the combinations are every permutation
#    of the rule (permutations.py), so the mining spends its time on new
#    permutations before it goes deeper. Deeper is two things, taken a level
#    at a time: a seed size one digit bigger, and a pass that carries each
#    run twice as many rows as the pass before (a pass keeps only the rows
#    past the one before it). Level n is every seed size d with pass
#    n - (d - 1): the smallest seeds get the deepest pass first. How deep the
#    mining may go at all is depth.py's to say (dig.py asks it and passes
#    over a group that is past the limit with `next_group`).
#    0650c - the frontier also says the next ROW of the starter it is at, so
#    a touch can run a few rows of a run and the next touch goes on from
#    there; a new starter begins at its first row.
#  User intention (Andrew, 2026-11-17 16:51): "one combination of settings at a time out to a
#    point of starter size and then move onto the next combination of
#    settings." (2026-11-20 04:35): "a limit on how deep things mine and
#    focus on new permutations". BUILD_LOG 0345v, 0445x.
# ============================================================================
"""Where the mining is up to: the next level, seed size, combination and starter to run."""
from __future__ import annotations

from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.vault.mined import yields
from warp2.vault.mined.permutations import COUNT
from warp2.vault.mined.rule import starters

NAME = "frontier.json"
KEYS = ("level", "digits", "setting", "starter", "row")


def read(home) -> dict:
    """Intention: the next starter to run (the very first one, when nothing has been mined). A frontier from before
    there were levels is taken at its seed size's first pass."""
    at = dict(read_kept(Path(home) / NAME, {"level": 0, "digits": 1, "setting": 0, "starter": 0}))
    at.setdefault("level", at["digits"] - 1)
    at.setdefault("row", 0)
    return at


def write(home, at: dict) -> None:
    """Intention: how far the mining has got, written whole (a place given with no row begins at the starter's first)."""
    out = {key: int(at.get(key, 0)) for key in KEYS}
    if at.get("priority"):
        out["priority"] = [int(s) for s in at["priority"]]
        out["prio_at"] = int(at.get("prio_at", 0))
    write_kept(Path(home) / NAME, out)


def pass_of(at: dict) -> int:
    """Intention: which pass this is for its seed size - nought is the first; each carries runs twice as far."""
    return at["level"] - (at["digits"] - 1)


def next_group(at: dict, home=None) -> dict:
    """Intention: the first starter of the next seed size of this level - or of the next level, begun at one digit;
    when `home` has yield feedback, high-value settings are explored first before the remaining sweep."""
    level, digits = at["level"], at["digits"] + 1
    if digits > level + 1:
        level, digits = level + 1, 1
    prio = yields.top(home, COUNT) if home is not None else []
    if prio:
        return {"level": level, "digits": digits, "setting": prio[0], "starter": 0, "row": 0,
                "priority": prio, "prio_at": 0}
    return {"level": level, "digits": digits, "setting": 0, "starter": 0, "row": 0}


def after(at: dict, home=None) -> dict:
    """Intention: the starter to run after this one - on through the seed size, then the next combination (high-yield
    settings first when present, then the remaining sweep without repeats), then the next seed size or level."""
    prio = list(at.get("priority", ()))
    prio_at = int(at.get("prio_at", len(prio)))
    setting, starter = at["setting"], at["starter"] + 1
    if starter < starters(at["digits"]):
        out = {"level": at["level"], "digits": at["digits"], "setting": setting, "starter": starter, "row": 0}
        if prio:
            out.update(priority=prio, prio_at=prio_at)
        return out
    if prio and prio_at + 1 < len(prio):
        return {"level": at["level"], "digits": at["digits"], "setting": prio[prio_at + 1], "starter": 0, "row": 0,
                "priority": prio, "prio_at": prio_at + 1}
    if prio and prio_at < len(prio):
        setting, prio_at = 0, len(prio)
    else:
        setting += 1
    skip = set(prio)
    while setting < COUNT and setting in skip:
        setting += 1
    if setting >= COUNT:
        return next_group(at, home=home)
    out = {"level": at["level"], "digits": at["digits"], "setting": setting, "starter": 0, "row": 0}
    if prio:
        out.update(priority=prio, prio_at=prio_at)
    return out
