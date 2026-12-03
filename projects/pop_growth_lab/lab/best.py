# WARP3/projects/pop_growth_lab/lab/best.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/best.py
#  Used by   : lab/refine_run.py; meant for the Eye's pair-making to read (results/BEST.json), tests.
#  Uses      : lab/settings.py (born_config, _changed) when a network is to be born from it; stdlib json, time, pathlib.
#  Description:
#    THE LAB'S CURRENT BEST, IN ONE PLACE. results/BEST.json holds the settings of a concept pair's network that
#    the lab has shown to be more right with less, each with what showed it. It starts empty: empty means "the
#    Eye's own settings are the best known". A run that proves a setting writes it here with `put`; a later run
#    that proves a better value writes over it and the one before is kept in the file's own history. `config`
#    gives a new network's config with the best settings set, or None when there are none.
#    Only settings go here that were better on every seed and every task tried, by the lab's measure (more right,
#    no more weights, no more work). What showed it is written beside each, so a reader can see how sure it is.
#  User intention (Andrew, 2026-11-27 22:51): "have the internals of the eyes concept pairs update with the
#    current best from the lab".
# ============================================================================
"""The lab's current best settings for a concept pair's network, kept in one file."""
from __future__ import annotations

import json
import time
from pathlib import Path

BEST = Path(__file__).resolve().parents[1] / "results" / "BEST.json"


def read(path: Path | None = None) -> dict:
    """Intention: {"settings": {name: {"value", "shown_by", "when"}}, "history": [...]} - empty when none yet."""
    path = BEST if path is None else Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fault: ok no file yet, or one being written: nothing is known to be better than the Eye's own
        return {"settings": {}, "history": []}


def put(name: str, value, shown_by: str, path: Path | None = None) -> dict:
    """Intention: write a proven setting; the value it replaces goes into the history, never thrown away."""
    path = BEST if path is None else Path(path)
    held = read(path)
    if name in held["settings"]:
        held["history"].append({"setting": name, **held["settings"][name]})
    held["settings"][name] = {"value": value, "shown_by": str(shown_by), "when": time.strftime("%Y-%m-%d %H:%M:%S")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(held, indent=1), encoding="utf-8")
    if path == REAL_BEST:       # the real best only (never a test's own file): the Eye is told, so its next new pair is born with it
        to_the_eye(held)
    return held


REAL_BEST = BEST    # the lab's own file as it is when the lab is read; a test may point BEST elsewhere, never this
EYE_COPY = Path(__file__).resolve().parents[3] / "state" / "models" / "eye" / "lab_best.json"


def to_the_eye(held: dict, where: Path | None = None) -> None:
    """Intention: the best written where the Eye reads it when a concept pair is born
    (behemoth_eye/pairs/best_settings.py). Written whole beside and then put in place, so the Eye never reads
    half a file."""
    where = EYE_COPY if where is None else Path(where)
    if not where.parent.is_dir():
        return                                  # no Eye here (a test's folder): nothing to tell
    beside = where.with_name(where.name + ".writing")
    beside.write_text(json.dumps(held, indent=1), encoding="utf-8")
    beside.replace(where)


def config(task, path: Path | None = None):
    """Intention: the config a new network for this task is born with, every best setting set on it - None when
    the lab has none yet (the Eye's own settings are then the best known)."""
    settings = read(path)["settings"]
    if not settings:
        return None
    from .settings import _changed, born_config
    made = born_config(task)
    for name, held in settings.items():
        made = _changed(made, name, held["value"])
    return made
