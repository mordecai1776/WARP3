# WARP3/warp2/webs/setting_costs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/setting_costs.py
#  Used by   : warp2/webs/builder.py (turn: settle, begin),
#              warp2/webs/settings.py (choose: price),
#              warp2/webs/tests/test_a_setting_pays_for_its_hours.py.
#  Uses      : stdlib json, math, os, statistics, time, datetime; warp2/webs/home.py (folder),
#              warp2/record/kept_file.py (read_kept, write_kept).
#  Description:
#    What each webs setting value has cost in seconds of turn time. The
#    settings learned only from how useful the links were, never from how
#    long a turn ran, so a value whose turns ran for hours was drawn as often
#    as a fast one. Now each turn's seconds are counted for every value that
#    was in force, and the draw is priced by them, with a temperature (the
#    median of the recent turns), not a bar: a value whose turns run at the
#    usual length pays nothing, one whose turns run many times it is rarely
#    drawn again.
#    A turn a restart cut is counted too, as a lower bound and named as cut,
#    so a cut never teaches that a slow value is cheap (Muse 3716).
#      begin  - the values in force and when the turn began, kept in an open note;
#      settle - at the next turn's start, the open turn counted: finished (the
#               part note says ended) or cut (its last sign of life);
#      price  - {setting: {value: factor 0..1}} for the draw.
#    Each counted turn also says who wrote its open note (the runner, or a hand
#    note written after the turn began - retrospective, never proof the runner
#    had the hook loaded), how big the webs file was (so a per-graph-size scale
#    can be tested on real history later), and what its last sign of life was.
#    Cut turns stay out of the usual-length scale (Muse 3719, BUILD_LOG 2919).
#    The supervisor, which stands outside the turn, keeps its own side note of
#    the step still open (supervisor_saw). A restart that rolls the webs write
#    journal back deletes the writer's best sign of life; the supervisor's note
#    survives. It is filed under its own names, never as the writer's proof,
#    and a cut turn's lower bound takes the later of the two with its source
#    named (bound_from) (Muse 3721, BUILD_LOG 2920). The side note carries the
#    turn's own mark (runner pid and turn start, from the runner's lane note),
#    so the cut record names whose bound it was (Muse 3723, BUILD_LOG 2921).
#    Each look also files the webs file's own modified time and the write
#    journal's size and time, and since when both have stayed the same look
#    after look (write_flat_since, write_flat_looks) - one part of the
#    flat-set reading of a turn that may have stopped (Muse 3725, BUILD_LOG 2923).
#  User intention (Andrew, 2026-09-24): "settings that can be set and learn
#    from actions"; (2026-10-24) temperatures, not bars.
# ============================================================================
from __future__ import annotations

import json
import math
import os
import statistics
import time
from datetime import datetime
from pathlib import Path

from warp2.webs.home import folder

# Intention: the files - the record of seconds, and the note of the turn now running.
RECORD = "setting_seconds.json"
OPEN = "setting_seconds_open.json"
# Intention: the supervisor's own side note (it never edits the open note the runner owns - two writers, one race).
SEEN = "setting_seconds_supervisor.json"
# Intention: how far apart the step's start and the turn's start may be and still be the same turn.
SAME_TURN_SECONDS = 600.0
# Intention: how many of the newest turns set the usual turn length the price is measured against.
RECENT_TURNS = 20


def _read(path: Path, empty):
    """Intention: a kept json file; `empty` only when there is none (an unreadable one stops, never replaced)."""
    from warp2.record.kept_file import read_kept
    return read_kept(path, empty)


def _write(path: Path, data) -> None:
    """Intention: a kept json file written whole."""
    from warp2.record.kept_file import write_kept
    write_kept(path, data, indent=1, sort_keys=True)


def _when(text) -> float | None:
    """Intention: an ISO time as seconds since the epoch, or None when it is not one."""
    try:
        return datetime.fromisoformat(str(text)).timestamp()
    except (TypeError, ValueError):  # fault: ok - not a time is said as None (no end known), never a number
        return None


# Intention: the files whose last change shows a turn was still working - its two step notes, and the webs
# database's open write journal (it exists only while a write is under way, and grows through the long meaning part,
# where the step notes stay still for hours).
ALIVE_SIGNS = ("part_now.json", "meaning_step_now.json", "webs.sqlite3-journal")


def _last_alive(state_dir) -> tuple[float, str]:
    """Intention: the last time a turn showed it was working, and which file showed it."""
    best = (0.0, "")
    for name in ALIVE_SIGNS:
        try:
            when = os.path.getmtime(folder(state_dir) / name)
        except OSError:
            continue
        if when > best[0]:
            best = (when, name)
    return best


def _graph_bytes(state_dir) -> int | None:
    """Intention: how big the webs database is now, filed beside a turn's seconds; None when there is none."""
    try:
        return os.path.getsize(folder(state_dir) / "webs.sqlite3")
    except OSError:  # fault: ok - no webs file is said as None (size unknown), never a number
        return None


def begin(state_dir, tried: dict, started: float) -> None:
    """Intention: the values in force this turn and when it began, kept until the next turn counts them."""
    _write(folder(state_dir) / OPEN, {"tried": {k: float(v) for k, v in tried.items()},
                                      "started": float(started), "closed": False, "by": "runner"})


def add(state_dir, tried: dict, seconds: float, cut: bool, marks: dict | None = None) -> None:
    """Intention: one turn's seconds counted for each value that was in force; a cut turn kept apart, as a lower
    bound. `marks` (who wrote the note, graph size, last sign of life) are filed beside the turn's seconds."""
    got = _read(folder(state_dir) / RECORD, {})
    got = got if isinstance(got, dict) else {}
    kind = "cut" if cut else "finished"
    for name, v in tried.items():
        cell = got.setdefault("values", {}).setdefault(name, {}).setdefault(str(float(v)),
                                                                           {"finished": [0.0, 0], "cut": [0.0, 0]})
        cell[kind][0] += float(seconds)
        cell[kind][1] += 1
    got.setdefault("turns", []).append({"seconds": round(float(seconds), 1), "cut": bool(cut), **(marks or {})})
    _write(folder(state_dir) / RECORD, got)


def supervisor_saw(state_dir, step: dict, now: float) -> None:
    """Intention: the supervisor's outside bound - the webs step was still open at `now`, this many seconds in -
    kept in its own note with the gap since its last look (the bound is only as tight as that gap). Not proof the
    writer was making progress: a hung part still counts up."""
    if not isinstance(step, dict) or step.get("verb") != "assemble_webs" or not step.get("since"):
        return
    path = folder(state_dir) / SEEN
    try:
        last = _read(path, {})
    except Exception:  # fault: ok - an unreadable side note is written fresh; it is the supervisor's own
        last = {}
    since = float(step["since"])
    gap = None
    if isinstance(last, dict) and last.get("since") == since and last.get("seen_at"):
        gap = round(float(now) - float(last["seen_at"]), 1)
    seen = {"since": since, "seen_at": float(now), "running_seconds": round(float(now) - since, 1),
            "gap_since_last_look": gap}
    seen.update(_turn_mark(state_dir))
    seen.update(_write_flat(state_dir, last if isinstance(last, dict) and last.get("since") == since else {}, now))
    _write(path, seen)


def _write_signs(state_dir) -> dict:
    """Intention (Muse 3725): the webs file's modified time and the write journal's size and modified time now;
    a missing file is said as None."""
    signs = {}
    for key, name in (("db_modified", "webs.sqlite3"), ("journal_modified", "webs.sqlite3-journal")):
        try:
            signs[key] = os.path.getmtime(folder(state_dir) / name)
        except OSError:  # fault: ok - no file is said as None (unknown), never a time
            signs[key] = None
    try:
        signs["journal_bytes"] = os.path.getsize(folder(state_dir) / "webs.sqlite3-journal")
    except OSError:  # fault: ok - no journal is said as None
        signs["journal_bytes"] = None
    return signs


def _write_flat(state_dir, last: dict, now: float) -> dict:
    """Intention (Muse 3725): the write signs now, and since when they have not moved across this turn's looks.
    Any move (or a first look) starts the clock again at `now`. Only the writing part of the flat set; CPU, web
    count and beat are read elsewhere."""
    signs = _write_signs(state_dir)
    same = bool(last) and all(last.get(k) == v for k, v in signs.items()) and last.get("write_flat_since")
    signs["write_flat_since"] = float(last["write_flat_since"]) if same else float(now)
    signs["write_flat_looks"] = int(last.get("write_flat_looks") or 1) + 1 if same else 1
    return signs


def _turn_mark(state_dir) -> dict:
    """Intention (Muse 3723, BUILD_LOG 2921): the turn's own mark in the side note - the runner's pid and the
    turn's start as the runner itself says them (state/lanes/continuous.now.json) - so a later cut record says
    whose bound it was without joining three reads. {} when the runner is not saying it runs assemble_webs."""
    try:
        now_file = Path(state_dir) / "lanes" / "continuous.now.json"
        doing = _read(now_file, {})
    except Exception:  # fault: ok - no readable runner note is no mark; the bound itself still stands
        return {}
    if not isinstance(doing, dict) or doing.get("doing") != "assemble_webs":
        return {}
    return {"turn_pid": doing.get("pid"), "turn_since": doing.get("since")}


def _supervisor_bound(state_dir, started: float) -> dict:
    """Intention: the supervisor's last look at this same turn, or {} when it saw another turn or none."""
    try:
        seen = _read(folder(state_dir) / SEEN, {})
    except Exception:  # fault: ok - no readable outside bound is said as none; the writer's signs still count
        return {}
    if not isinstance(seen, dict) or not seen.get("seen_at") or seen.get("since") is None:
        return {}
    if abs(float(seen["since"]) - started) > SAME_TURN_SECONDS or float(seen["seen_at"]) < started:
        return {}
    return seen


def settle(state_dir, now: float | None = None) -> dict | None:
    """Intention: the turn left open by the last builder counted once - finished when the part note says it ended,
    else cut, with its seconds up to its last sign of life (a lower bound). What was counted, or None."""
    note = _read(folder(state_dir) / OPEN, {})
    if not isinstance(note, dict) or note.get("closed") or not note.get("tried"):
        return None
    started = float(note.get("started") or 0.0)
    part = _read(folder(state_dir) / "part_now.json", {})
    ended = _when(part.get("ended")) if isinstance(part, dict) and part.get("finished") else None
    marks = {"note_by": str(note.get("by") or "hand"), "graph_bytes": _graph_bytes(state_dir)}
    if ended is not None and ended >= started:
        seconds, cut = ended - started, False
    else:
        alive, sign = _last_alive(state_dir)
        if not alive:
            alive, sign = (now if now is not None else time.time()), "settle time"
        marks["alive_from"] = sign
        bound, source = alive, f"writer: {sign}"
        seen = _supervisor_bound(state_dir, started)
        if seen:
            marks["supervisor_seen_at"] = float(seen["seen_at"])
            marks["supervisor_running_seconds"] = seen.get("running_seconds")
            marks["supervisor_gap_since_last_look"] = seen.get("gap_since_last_look")
            marks["supervisor_turn_pid"] = seen.get("turn_pid")
            marks["supervisor_turn_since"] = seen.get("turn_since")
            marks["supervisor_db_modified"] = seen.get("db_modified")
            marks["supervisor_write_flat_since"] = seen.get("write_flat_since")
            if float(seen["seen_at"]) > bound:
                bound, source = float(seen["seen_at"]), "supervisor"
        marks["bound_from"] = source
        seconds, cut = max(0.0, bound - started), True
    add(state_dir, note["tried"], seconds, cut, marks)
    note["closed"] = True
    _write(folder(state_dir) / OPEN, note)
    return {"seconds": round(seconds, 1), "cut": cut, **marks}


def price(state_dir) -> dict:
    """{setting: {value: factor}}: exp(-(mean seconds / recent median turn - 1)), and 1 for a value at or under it.

    Intention: a temperature, not a bar (Andrew, 2026-10-24). The scale is the median of the recent turns, so it
    follows how big the webs are now - old turns on a smaller graph do not make a value look cheap, and a value
    drawn mostly lately does not look dear only because the graph grew. A value whose turns run at the usual
    length pays nothing; one that runs many times it (vigilance 0.9: 19,325 s against ~3,000) is rarely drawn.
    A value never timed is priced as a usual turn. A cut turn counts at its lower bound for its own values, but not
    in the scale. Empty when no finished turn is recorded.
    """
    got = _read(folder(state_dir) / RECORD, {})
    # Intention: a cut turn is a lower bound, so it stays out of the scale - inside it would shrink the usual length
    # and make finished turns look dearer than they are (Muse 3719).
    turns = [t.get("seconds", 0.0) for t in (got.get("turns") or []) if not t.get("cut")] if isinstance(got, dict) \
        else []
    scale = statistics.median(turns[-RECENT_TURNS:]) if turns else 0.0
    if scale <= 0:
        return {}
    out = {}
    for name, values in (got.get("values") or {}).items():
        out[name] = {"_untimed": 1.0}
        for value, cell in values.items():
            total = cell["finished"][0] + cell["cut"][0]
            count = cell["finished"][1] + cell["cut"][1]
            if count:
                out[name][value] = math.exp(-max(0.0, (total / count) / scale - 1.0))
    return out


def seed_from_receipts(state_dir, journal: Path) -> int:
    """Intention: the finished turns already on the receipts (value.settings + value.seconds) counted once, so the
    price starts from the warp's history, not from nothing. How many turns were counted; nothing twice."""
    got = _read(folder(state_dir) / RECORD, {})
    if isinstance(got, dict) and got.get("seeded"):
        return 0
    count = 0
    with open(journal, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if "assemble_webs" not in line or '"settings"' not in line:
                continue
            try:
                value = json.loads(line).get("value")
            except ValueError:
                continue
            if not isinstance(value, dict) or not isinstance(value.get("settings"), dict):
                continue
            seconds = value.get("seconds")
            if not isinstance(seconds, dict) or not seconds:
                continue
            add(state_dir, value["settings"], sum(float(s) for s in seconds.values()), cut=False)
            count += 1
    got = _read(folder(state_dir) / RECORD, {})
    got = got if isinstance(got, dict) else {}
    got["seeded"] = count
    _write(folder(state_dir) / RECORD, got)
    return count
