# WARP3/projects/pop_growth_lab/lab/settings.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/settings.py
#  Used by   : lab/settings_run.py, lab/shapes.py (build with a config), tests.
#  Uses      : behemoth_eye/pairs/pop_net.py (PopNet and the config every pop network is born with), pairs/fronts.py
#              (VECTOR); stdlib copy, dataclasses.
#  Description:
#    EVERY SETTING THE NETWORK HAS, FOUND BY ITSELF. A pop network is born from one config (pairs/pop_config.toml,
#    read into nested parts: data, model, train, adaptive, graph, grouping, signals, growth_penalty, automation,
#    factor_adaptation). Nothing here lists those by hand: the parts and their fields are walked, so a setting
#    added to the network tomorrow is in the study tomorrow.
#      all_settings(config) - every field as {"part.field": value}, whatever it holds;
#      variants(config)     - for every field, the config again with only that field changed: a number halved and
#                             doubled (a whole number never below one; a number that is nought, which has no
#                             size to halve, is turned on at a first value); a yes/no flipped; a list or table of
#                             numbers halved and doubled as a whole; a word swapped for each other word it is
#                             known to take. A word with no known other is said as not varied, with the word.
#      network_with(...)    - the task's network born from a given config (a concept task's as the Eye's concept
#                             pair's "is" network is born).
#    Left out, each said: the run's own name, seed and device, and where files go - they are not the network's.
#  User intention (Andrew, 2026-11-27 18:53): "lets get them all in there then. I will leave it to you how it is
#    done as long as we cover all the variables".
# ============================================================================
"""Every setting of the pop network, walked from its own config, and each one changed alone."""
from __future__ import annotations

import copy
import dataclasses

# Intention: what is not the network's own - the run's name, its seed and device, and where its files go.
NOT_THE_NETWORKS = ("experiment_name", "seed", "device", "output.root", "output.save_every", "data.root",
                    "train.warm_start_checkpoint")
# Intention: the other words a word-setting is known to take (read from adaptive_layers' own code).
OTHER_WORDS = {"train.optimizer": ("adamw", "sgd"), "train.scheduler": ("cosine", "none")}
FIRST_ON = 0.1   # fault: ok a first value for a number that is nought - it has no size of its own to halve or double


def _walk(thing, prefix: str = ""):
    """Intention: every field under a config, as (name with its part, the object holding it, the field's name)."""
    for field in dataclasses.fields(thing):
        value, name = getattr(thing, field.name), f"{prefix}{field.name}"
        if dataclasses.is_dataclass(value):
            yield from _walk(value, f"{name}.")
        else:
            yield name, thing, field.name


def all_settings(config) -> dict:
    """Intention: every setting as plain data, by "part.field"."""
    out = {}
    for name, holder, field in _walk(config):
        value = getattr(holder, field)
        out[name] = list(value) if isinstance(value, tuple) else copy.deepcopy(value)
    return out


def _scaled(value, times: float):
    """Intention: a number (or every number in a list or table) made `times` as big; a whole number stays whole
    and never under one; a number at nought is turned on at the first value (doubling) or left (halving)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return max(1, int(round(value * times))) if value else (1 if times > 1 else 0)
    if isinstance(value, float):
        return value * times if value else (FIRST_ON if times > 1 else 0.0)
    if isinstance(value, (list, tuple)):
        return type(value)(_scaled(item, times) for item in value)
    if isinstance(value, dict):
        return {key: _scaled(item, times) for key, item in value.items()}
    return value


def _changed(config, name: str, value):
    """Intention: a copy of the config with this one setting at this value."""
    made = copy.deepcopy(config)
    for found, holder, field in _walk(made):
        if found == name:
            setattr(holder, field, value)
            return made
    raise KeyError(name)


def variants(config) -> tuple:
    """Intention: ([(what was changed, the changed config)], [what was not varied and why]) - every setting changed
    alone, each way it can be."""
    made, left = [], []
    for name, value in all_settings(config).items():
        if name in NOT_THE_NETWORKS:
            left.append(f"{name} = {value!r}: not the network's own")
        elif isinstance(value, bool):
            made.append((f"{name}: {value} -> {not value}", _changed(config, name, not value)))
        elif isinstance(value, str):
            others = [word for word in OTHER_WORDS.get(name, ()) if word != value]
            for word in others:
                made.append((f"{name}: {value} -> {word}", _changed(config, name, word)))
            if not others:
                left.append(f"{name} = {value!r}: a word with no other known word to take")
        else:
            for times, said in ((0.5, "halved"), (2.0, "doubled")):   # fault: ok half and double: a first look either way of where it stands
                new = _scaled(value, times)
                if new != value:
                    made.append((f"{name}: {value!r} {said} -> {new!r}", _changed(config, name, new)))
            if _scaled(value, 0.5) == value and _scaled(value, 2.0) == value:
                left.append(f"{name} = {value!r}: nothing in it to scale")
    return made, left


def born_config(task, device: str = "cpu"):
    """Intention: the config this task's network is born with now (a copy, free to change)."""
    return copy.deepcopy(network_with(task, "lab settings look", device, None).config)


def network_with(task, name: str, device: str, config):
    """Intention: the task's network born from `config` (None: the config every pop network is born with). A
    concept task's network is born as the Eye's concept pair's "is" network is (pairs/pop_pair.py)."""
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_net import PopNet
    given = {} if config is None else {"config": copy.deepcopy(config)}
    if hasattr(task, "network"):
        return PopNet(f"concept:{name}:normal", 2, VECTOR, device, width=task.width, **given)
    return PopNet(name, task.classes, VECTOR, device, width=task.width, **given)
