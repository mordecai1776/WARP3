# WARP2/warp2/work/side/repair_temperature.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/repair_temperature.py
#  Used by   : warp2/work/side/self_repair.py (SelfRepair — the before
#              snapshot when a repair is offered, the after record on each
#              turn of the repaired step, the rank of a repair offered again).
#  Uses      : nothing (plain numbers in, plain numbers out).
#  Description:
#    How well a repair of a broken side step is holding, as a temperature
#    between 0 (cold: worse than before) and 1 (warm: better), 0.5 meaning
#    no change seen. It reads the step after the repair against the step's
#    own history before the break, with the untouched steps as the drift
#    candle:
#      clean  - turns that ended "ok" AND stepped past no error, out of all
#               turns since (an "ok" won with a try/except is not clean);
#      gain   - the step's measured learning progress since, against before,
#               less what the other steps drifted by over the same time;
#      time   - its seconds per turn since, against before.
#    The temperature is the mean of the parts that have evidence. There is
#    no pass mark: a colder repair is ranked higher when it is offered again.
#  User intention (Andrew, 2026-10-16, approved direction packet): no solid
#    bars, only adaptive temperatures; reality and history are the judges.
#    Fix 7.8 had a repair "proven" when its step next ended "ok", which a
#    try/except can fake (open item b).
# ============================================================================
from __future__ import annotations

import math

# Intention: the smallest progress scale a gain difference is read against,
# so a step whose progress was near zero is not swung to 0 or 1 by noise.
GAIN_FLOOR = 0.05


class RepairTemperature:
    """Before, after and the temperature between them, as plain dicts.

    Intention: no state of its own. The dicts live in the store on the repair
    item, so the reading survives a restart and anyone can recompute it.
    """

    @staticmethod
    def before(gain, seconds, others) -> dict:
        """The step as it was when it broke: its smoothed gain and seconds, and the others' mean gain.

        Intention: None stays None — a step never measured has no history to
        compare against, and that part of the temperature is left out.
        """
        return {"gain": _num(gain), "seconds": _num(seconds), "others": _num(others)}

    @staticmethod
    def observe(after: dict | None, ok: bool, gain, seconds, stepped_past: int, others) -> dict:
        """One more turn of the repaired step added to the running record since the repair.

        Intention: sums and counts only, so the record is exact and small.
        """
        got = dict(after or {})
        got["turns"] = int(got.get("turns", 0)) + 1
        got["clean"] = int(got.get("clean", 0)) + (1 if ok and int(stepped_past) == 0 else 0)
        got["stepped_past"] = int(got.get("stepped_past", 0)) + max(0, int(stepped_past))
        for name, value in (("gain", gain), ("seconds", seconds), ("others", others)):
            value = _num(value)
            if value is not None:
                got[name + "_sum"] = float(got.get(name + "_sum", 0.0)) + value
                got[name + "_n"] = int(got.get(name + "_n", 0)) + 1
        return got

    @staticmethod
    def reading(before: dict | None, after: dict | None) -> dict:
        """The temperature and the parts it came from.

        Intention: clean is (clean + 1) / (turns + 2), so with no turns it is
        0.5 and one turn moves it only part way. Gain and time are 0.5 when
        nothing changed and lean warm or cold smoothly (tanh, 1/(1+r)); each
        is left out when there is no before or no after to read.
        """
        before, after = dict(before or {}), dict(after or {})
        turns = int(after.get("turns", 0))
        parts = {"clean": (int(after.get("clean", 0)) + 1) / (turns + 2)}
        gain_now, others_now = _mean(after, "gain"), _mean(after, "others")
        if before.get("gain") is not None and gain_now is not None:
            drift = 0.0
            if before.get("others") is not None and others_now is not None:
                drift = others_now - float(before["others"])
            moved = (gain_now - float(before["gain"])) - drift
            scale = max(abs(float(before["gain"])), abs(gain_now), GAIN_FLOOR)
            parts["gain"] = 0.5 + 0.5 * math.tanh(moved / scale)
        seconds_now = _mean(after, "seconds")
        if before.get("seconds") and seconds_now is not None and seconds_now >= 0.0:
            parts["time"] = 1.0 / (1.0 + seconds_now / float(before["seconds"]))
        temperature = sum(parts.values()) / len(parts)
        return {"temperature": round(temperature, 4),
                "parts": {k: round(v, 4) for k, v in parts.items()},
                "turns": turns, "stepped_past": int(after.get("stepped_past", 0))}

    @staticmethod
    def pressed_rank(rank: float, temperature) -> float:
        """The rank of a repair offered again, pressed up when its last one ran cold.

        Intention: rank ** (0.25 + 1.5 t). At 0.5 the rank is unchanged; a
        cold repair rises toward 1 and a warm one sinks, smoothly, and the
        result stays below 1 so a person's request still outranks it.
        """
        rank = min(max(float(rank), 0.0), 0.999999)
        if temperature is None:
            return rank
        t = min(max(float(temperature), 0.0), 1.0)
        return rank ** (0.25 + 1.5 * t)


# Intention: a number or None, whatever was stored.
def _num(value):
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


# Intention: the mean of one measure since the repair, None when none was taken.
def _mean(after: dict, name: str):
    n = int(after.get(name + "_n", 0))
    return float(after.get(name + "_sum", 0.0)) / n if n else None
