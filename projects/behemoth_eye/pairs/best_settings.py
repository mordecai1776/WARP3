# WARP3/projects/behemoth_eye/pairs/best_settings.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/best_settings.py
#  Used by   : pairs/pop_net.py (PopNet built with `settings`), eye/concepts.py (a new concept pair is born with
#              them), eye/warp_eye.py (says where the file is); projects/pop_growth_lab/lab/best.py (writes the
#              file); pairs/tests/test_a_new_concept_pair_is_born_from_the_labs_best.py.
#  Uses      : (stdlib) dataclasses, json, logging, pathlib.
#  Description:
#    A NEW CONCEPT PAIR IS BORN WITH THE BEST SETTINGS THE LAB HAS PROVEN. The lab (projects/pop_growth_lab,
#    lab/mine.py) reads one changed setting at a time against the current best on the Eye's own pairs, and writes
#    what it proves to <eye home>/lab_best.json: {"settings": {"part.field": {"value": ...}}}. `born` reads that
#    file each time a pair is born, so the newest best is used with no restart. With no file, or none proven,
#    it gives nothing and the pair is born exactly as before. `apply` sets each named setting on a network's
#    config; a name the config does not have, or a file that cannot be read, is said in the log and passed over -
#    a pair is never stopped from being born. Pairs already alive are not touched here.
#  User intention (Andrew, 2026-11-27 22:51): "We need to have the internals of the eyes concept pairs update
#    with the current best from the lab".
# ============================================================================
"""The lab's proven settings, read when a concept pair is born."""
from __future__ import annotations

import dataclasses
import json
import logging
from pathlib import Path

_LOG = logging.getLogger(__name__)

SOURCE: Path | None = None    # where the lab's best is written; the Eye says it when it starts (eye/warp_eye.py)


def born(source: Path | None = None) -> dict:
    """Intention: {"part.field": value} of every proven setting - empty when there is no file or none proven."""
    source = SOURCE if source is None else source
    if source is None:
        return {}
    try:
        held = json.loads(Path(source).read_text(encoding="utf-8"))  # fault: ok a small file the lab writes whole and puts in place in one step (lab/best.py to_the_eye); read fresh at each birth so the newest best is used
        return {str(name): got["value"] for name, got in held.get("settings", {}).items()}
    except FileNotFoundError:  # fault: ok no file means the lab has proven nothing yet - the pair is born exactly as before, which is the meaning of "nothing given"
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        _LOG.warning("the lab's best settings could not be read from %s: %s: %s", source, type(exc).__name__, exc)
        return {}


def _fields(thing, prefix: str = ""):
    """Intention: every setting under a config, as (its name with its part, the object holding it, the field)."""
    for field in dataclasses.fields(thing):
        value, name = getattr(thing, field.name), f"{prefix}{field.name}"
        if dataclasses.is_dataclass(value):
            yield from _fields(value, f"{name}.")
        else:
            yield name, thing, field.name


def apply(config, settings: dict) -> list:
    """Intention: each named setting set on the config; the names that were set. A name the config lacks is
    said and passed over."""
    places = {name: (holder, field) for name, holder, field in _fields(config)}
    done = []
    for name, value in settings.items():
        if name not in places:
            _LOG.warning("the lab's best names a setting this network does not have: %s", name)
            continue
        holder, field = places[name]
        was = getattr(holder, field)
        setattr(holder, field, type(was)(value) if isinstance(was, tuple) and isinstance(value, list) else value)
        done.append(name)
    return done
