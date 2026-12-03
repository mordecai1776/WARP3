# WARP3/projects/behemoth_eye/eye/live_best.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/live_best.py
#  Used by   : eye/eye.py (Eye.train_set: offered after the pair is copied, settled after the training is judged);
#              eye/tests/test_a_living_pair_takes_the_labs_best_only_if_its_training_holds.py.
#  Uses      : pairs/best_settings.py (born, apply); (stdlib) hashlib, json, logging, time, pathlib.
#  Description:
#    A PAIR ALREADY ALIVE TAKES THE LAB'S BEST SETTINGS - AND KEEPS THEM ONLY IF ITS TRAINING HOLDS.
#    A new pair is born with the lab's proven settings (pairs/best_settings.py). The thousands already alive
#    would never get them. Here, when a living pair is about to be trained and can be judged (it has held-back
#    pieces), the proven settings it does not have yet are set on both its networks - AFTER the pair was copied
#    for the training's own keep-if-better check (eye/keep_if_better.py). So the training that follows is the
#    trial: if the held-back share falls past its noise the copy goes back, and the old settings with it
#    ("undone"); if it holds, the settings stay ("kept"). Each pair tries a given best once; what happened is a
#    line in <eye home>/lab_best_live.jsonl. When the lab proves something new, the best is a new one and is
#    tried once more.
#    WHAT IS SET LIVE: settings read while a network runs. The learning rate and the weight decay are also set
#    on the optimizer (each group scaled by new over old, so groups keep their own ratios). NOT set live:
#    settings that shape how a network is built ("graph.", "model.", "data.", the optimizer's and schedule's
#    kind) - those reach a pair only at birth. With nothing proven, or nothing new for this pair, nothing happens.
#    SAID PLAINLY: a setting set here is one the network's parts read from its config; if some part copied a
#    value when it was built, that part goes on with the old value. The trial judges harm, not whether every
#    part took the change.
#  User intention (Andrew, 2026-11-27 22:51): "We need to have the internals of the eyes concept pairs update
#    with the current best from the lab"; 2026-11-28 12:26: "keep building".
# ============================================================================
"""A living pair is given the lab's proven settings for one judged training; they stay only if it holds."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path

_LOG = logging.getLogger(__name__)

LEDGER = "lab_best_live.jsonl"
BUILT_IN = ("graph.", "model.", "data.", "train.optimizer", "train.scheduler", "train.amp", "train.compile")
ON_THE_OPTIMIZER = {"train.learning_rate": "lr", "train.weight_decay": "weight_decay"}

_TRIED: dict = {}      # {eye home: {pair name: the best's mark it has tried}} - read from the ledger once a process


def mark_of(settings: dict) -> str:
    """Intention: one best's mark - the same settings give the same mark."""
    return hashlib.sha256(json.dumps(settings, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def tried(home) -> dict:
    """Intention: which best each pair has already tried, read from the ledger once and kept for the process."""
    key = str(home)
    if key not in _TRIED:
        seen = {}
        try:
            for line in (Path(home) / LEDGER).read_text(encoding="utf-8").splitlines():  # fault: ok the ledger is this module's own append-only notes, read once a process to know what was tried
                row = json.loads(line)
                seen[row["pair"]] = row["mark"]
        except FileNotFoundError:  # fault: ok no ledger yet means no pair has tried anything - an empty record is the truth
            pass
        except (OSError, ValueError, KeyError) as exc:
            _LOG.warning("live best: the ledger could not be read: %s: %s", type(exc).__name__, exc)
        _TRIED[key] = seen
    return _TRIED[key]


def _fields(config) -> dict:
    """Intention: {setting name: its value now} for a network's config."""
    from ..pairs.best_settings import _fields as walk
    return {name: getattr(holder, field) for name, holder, field in walk(config)}


def offer(home, pair, settings: dict | None = None) -> dict | None:
    """Intention: set the proven settings this pair lacks on both its networks, for the training about to run.
    Returns what was offered ({"pair", "mark", "set": {name: [was, now]}}), or None when there is nothing to try
    (none proven, none that can be set live, the pair has them, or it has tried this best already). Call it
    AFTER the pair was copied for its keep-if-better check."""
    from ..pairs.best_settings import apply, born
    settings = born() if settings is None else dict(settings)
    live = {name: value for name, value in settings.items() if not name.startswith(BUILT_IN)}
    if not live:
        return None
    mark = mark_of(live)
    if tried(home).get(pair.name) == mark:
        return None
    changed = {}
    for net in (pair.normal, pair.inverse):
        now = _fields(net.config)
        new = {name: value for name, value in live.items() if name in now and now[name] != value}
        for name, value in new.items():
            changed[name] = [now[name], value]
            group_key = ON_THE_OPTIMIZER.get(name)
            if group_key and now[name]:
                for group in net.optimizer.param_groups:
                    group[group_key] = group[group_key] * (float(value) / float(now[name]))
        apply(net.config, new)
    if not changed:
        tried(home)[pair.name] = mark              # it has them already (born with them): nothing to try
        return None
    return {"pair": pair.name, "mark": mark, "set": changed}


def settle(home, offered: dict, gate: str) -> dict:
    """Intention: after the training was judged - `gate` is the training's own held-out verdict ("rolled_back":
    the copy went back, the old settings with it; anything else: the settings stayed). One line in the ledger;
    the pair has now tried this best."""
    done = "undone: the training with them fell on held-back pieces, the pair is as it was" if gate == "rolled_back" else "kept"
    line = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), **offered, "gate": gate, "done": done}
    tried(home)[offered["pair"]] = offered["mark"]
    try:
        with (Path(home) / LEDGER).open("a", encoding="utf-8") as out:
            out.write(json.dumps(line, default=str) + "\n")
    except OSError as exc:
        _LOG.warning("live best: the ledger could not be written for %s: %s: %s", offered["pair"], type(exc).__name__, exc)
    return line
