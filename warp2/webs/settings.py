# WARP3/warp2/webs/settings.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/settings.py
#  Used by   : warp2/webs/{use_links,use_webs,meaning_webs,order,builder}.py.
#  Uses      : stdlib json, random; warp2/webs/home.py (folder), warp2/webs/setting_costs.py (price).
#  Description:
#    The webs' settings, each learned from the work that used it (Thompson
#    sampling). Every setting has values to try. Each turn one value of each
#    is drawn in proportion to how likely it is to be the best, from how the
#    work went while it was in force. A value Andrew sets by hand in
#    state/webs/settings_set.json is where it starts: it counts as if it had
#    already worked a few times, and the work can still move it.
#      vigilance   — how closely a thing must match a web to join it (ART)
#      iceberg     — the least share of things a meaning web must hold (FCA)
#      strengthen  — how far a link moves toward the outcome of each unit
#      fade        — how much every link fades each settled unit
#      resolution  — how fine the use webs are cut (Leiden)
#      given_lead  — how much given knowledge leads before done work has a record
#      name_bar    — how much a web may change and still keep its name (never
#                    stricter than the vigilance; BUILD_LOG 1271, muse-1261)
#    A setting whose wrong draw cannot be undone (name_bar: a split name sticks)
#    is not drawn: it takes the value with the best record so far, and moves
#    only when the record shows a better one (BUILD_LOG 1273, muse-1263).
#  User intention (Andrew, 2026-09-24): "settings that can be set and learn
#    from actions".
# ============================================================================
from __future__ import annotations

import json
import random

from warp2.webs.home import folder

# Intention: the values each setting may take, low to high. A grid, not a
# bound: a value set by hand that is not on it is added to it.
CANDIDATES = {
    "vigilance": (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9),
    "iceberg": (0.005, 0.01, 0.02, 0.05, 0.1),
    "strengthen": (0.05, 0.1, 0.2, 0.4),
    "fade": (0.001, 0.003, 0.01, 0.03),
    "resolution": (0.5, 1.0, 1.5, 2.0),
    "given_lead": (0.2, 0.35, 0.5, 0.65, 0.8),
    # Intention (BUILD_LOG 1271, muse-1261 / claude-350, 2026-11-05): the name-keeping bar is its own setting.
    # Joining (vigilance) is a membership call; keeping a name is an identity call. Tied together, a strict
    # vigilance draw (0.7) renamed 189 of 332 meaning webs in one turn and 2.3 million rows were written again.
    # Forgiving and narrow: it starts at 0.3 and can only move between 0.2 and 0.4.
    "name_bar": (0.2, 0.3, 0.4),
}

# Intention: the value used when nothing has been tried yet — the middle one.
START = {name: values[len(values) // 2] for name, values in CANDIDATES.items()}

# Intention (BUILD_LOG 1273, muse-1263 / claude-351, 2026-11-06): settings whose wrong value cannot be undone
# next turn. A fresh draw is fine for the vigilance (a wrong draw only changes what joins this one turn), but a
# wrong name_bar draw splits a web's name, and the new ids and rewritten rows stay. So these take the
# best-found-so-far value and move only when the record shows a better one.
KEEP_BEST = frozenset({"name_bar"})


def _read(path, empty):
    """Intention: a small json file, or `empty` when it is missing or torn."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty


def _write(path, data) -> None:
    """Intention: a small json file written whole."""
    from warp2.util import atomic_write_bytes
    atomic_write_bytes(path, json.dumps(data, indent=1, sort_keys=True).encode("utf-8"))


def by_hand(state_dir) -> dict:
    """Intention: what Andrew set, {name: value}; nothing when he set nothing."""
    got = _read(folder(state_dir) / "settings_set.json", {})
    return {k: float(v) for k, v in got.items() if k in CANDIDATES} if isinstance(got, dict) else {}


def record(state_dir) -> dict:
    """{name: {value: [worked, did not]}}, with a hand-set value counted as having worked.

    Intention: the hand-set value starts ahead by as many as there are values
    to try, so it leads until the work says otherwise — a start, not a lock.
    """
    got = _read(folder(state_dir) / "settings.json", {})
    counts = {name: {str(v): [1.0, 1.0] for v in values} for name, values in CANDIDATES.items()}
    for name, values in (got if isinstance(got, dict) else {}).items():
        if name in counts and isinstance(values, dict):
            for value, pair in values.items():
                counts[name][str(value)] = [float(pair[0]), float(pair[1])]
    for name, value in by_hand(state_dir).items():
        pair = counts[name].setdefault(str(value), [1.0, 1.0])
        pair[0] += len(counts[name])
    return counts


def choose(state_dir, rng: random.Random | None = None) -> dict:
    """Intention: one value of each setting drawn for this turn, and kept as the one being tried."""
    rng = rng or random.Random()
    from warp2.webs import setting_costs
    prices = setting_costs.price(state_dir)
    chosen = {}
    for name, values in record(state_dir).items():
        if name in KEEP_BEST:
            chosen[name] = _best_so_far(values, _in_force(state_dir, name))
            continue
        # Intention (BUILD_LOG 2918, Muse 3716): each draw is priced by the hours its turns took, a temperature
        # not a bar, so a value whose turns run many times the median is rarely drawn again.
        cost = prices.get(name, {})
        chosen[name] = float(max(values, key=lambda v: rng.betavariate(*values[v])
                                 * cost.get(v, cost.get("_untimed", 1.0))))
    _write(folder(state_dir) / "tried.json", chosen)
    return chosen


def _best_so_far(values: dict, now: float) -> float:
    """Intention: the value with the best record so far; on a tie the value in force now stays, so it moves only
    when the record shows a better one (BUILD_LOG 1273, muse-1263)."""
    def mean(v):
        """Intention: the recorded successful share for this candidate value."""
        return values[v][0] / sum(values[v])
    here = str(float(now))
    top = max(values, key=lambda v: (round(mean(v), 9), v == here))
    return float(top)


def value(state_dir, name: str) -> float:
    """Intention: the value in force now — the one being tried, else a hand-set one, else the start."""
    return _in_force(state_dir, name)


def _in_force(state_dir, name: str) -> float:
    """Intention: the value in force now — the one being tried, else a hand-set one, else the start."""
    tried = _read(folder(state_dir) / "tried.json", {})
    if isinstance(tried, dict) and name in tried:
        return float(tried[name])
    return float(by_hand(state_dir).get(name, START[name]))


def name_bar(state_dir, vigilance: float) -> float:
    """Intention: the share a web must keep to keep its name — the name_bar in force, never above the vigilance.

    (BUILD_LOG 1271, muse-1261.) A web that only drifted keeps its name even when this turn's join bar is strict,
    so later lookups do not chase a new name and its rows are not written again under a new id.
    """
    return min(float(vigilance), _in_force(state_dir, "name_bar"))


def learn(state_dir, outcome: float) -> None:
    """Intention: how the work went (0 to 1) counted for each value that was in force."""
    tried = _read(folder(state_dir) / "tried.json", {})
    if not isinstance(tried, dict) or not tried:
        return
    got = _read(folder(state_dir) / "settings.json", {})
    got = got if isinstance(got, dict) else {}
    outcome = max(0.0, min(1.0, float(outcome)))
    for name, v in tried.items():
        pair = got.setdefault(name, {}).setdefault(str(float(v)), [1.0, 1.0])
        pair[0] += outcome
        pair[1] += 1.0 - outcome
    _write(folder(state_dir) / "settings.json", got)


def best(state_dir) -> dict:
    """Intention: for the cockpit — each setting's value with the best record so far, and its mean."""
    out = {}
    for name, values in record(state_dir).items():
        top = max(values, key=lambda v: values[v][0] / sum(values[v]))
        out[name] = {"value": float(top), "mean": round(values[top][0] / sum(values[top]), 3)}
    return out
