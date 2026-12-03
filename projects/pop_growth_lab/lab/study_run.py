# WARP3/projects/pop_growth_lab/lab/study_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/study_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.study_run <seconds> <seeds> [tasks]).
#  Uses      : lab/study.py, lab/shapes.py (build), lab/paths.py (hold), lab/rules (every_rule),
#              lab/path_run.py (task_named); stdlib json, sys, time, pathlib.
#  Description:
#    THE STUDY RUN. Each task and seed is taught in several KINDS and watched all the way (lab/study.py):
#      one_node        - one node, held: learning with nothing to grow into;
#      four_made       - four nodes side by side from the start, held: a fixed formation in which the inner
#                        things have to form;
#      two_and_one     - two below and one above from the start, held: the same with a level above;
#      the_eyes_own    - one node, left to the Eye's own growth and removals: the formation changes by itself;
#      grow_then_tidy  - one node, the lab's rule that grows where the loss pulls and then tidies.
#    AND EACH KIND UNDER A SETTING (Andrew 2026-11-27 18:41: "internal things that can be changed like learning
#    rate"): usual; the teaching step halved or doubled from the start, or part way; the pull toward nought taken
#    off; a quarter or four times the rows in a batch. The readings say each setting as it stood, and for a change
#    made part way the steps before it are set beside the steps after it.
#    Every reading is written (results/study.jsonl). Said as it goes: for each run where it ended, how jumpy its
#    compression was, and its biggest steps with what changed alongside. At the end: over all steps, what the size
#    of a step in bits goes with; and the same split by kind.
#  User intention (Andrew, 2026-11-27 18:12): "start looking for learning patterns and jumps in compression and
#    both of their associations with formations connections and node count".
# ============================================================================
"""Teach each task in several formations, watch every step, and say what the jumps came with."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .path_run import task_named
from .paths import hold
from .shapes import build
from .study import around, biggest_steps, goes_with, jumpiness, steps_of, watched
from .stuck import ROWS

RESULTS = Path(__file__).resolve().parents[1] / "results" / "study.jsonl"
READINGS = 64   # fault: ok how many readings a run is cut into - a measure's own grid; the stretch between comes from the time given
TASKS = ("2_corner", "3_band", "4_crossed", "2_corner/concept", "3_band/concept")


def _held(shape: tuple):
    """Intention: a kind made to a shape and held there - only teaching changes it."""
    def start(task, seed):
        net, number = build(task, seed, shape)
        hold(net)
        return net, number, None
    return start


def _eyes_own(task, seed):
    """Intention: one node, left to the Eye's own growth, removals and turns."""
    net, number = build(task, seed, (1,))
    net.growth_held = False
    del net._offer_removals                      # the network's own removals again (build held them)
    return net, number, None


def _grow_then_tidy(task, seed):
    """Intention: one node, held but for the lab's rule that grows where the loss pulls and then tidies."""
    from .rules import every_rule
    net, number = build(task, seed, (1,))
    rule = every_rule()["grow_then_tidy"]()
    rule.setup(net)
    return net, number, rule.turn


KINDS = {"one_node": _held((1,)), "four_made": _held((4,)), "two_and_one": _held((2, 1)),
         "the_eyes_own": _eyes_own, "grow_then_tidy": _grow_then_tidy}


def _speed(times: float):
    """Intention: the teaching step made this many times what it is (the lab's own speed move)."""
    def change(net) -> None:
        from .moves import keep_speed_on
        net.lab_speed = (getattr(net, "lab_speed", None) or 1.0) * times
        keep_speed_on(net)
    return change


def _no_shrink(net) -> None:
    """Intention: the pull of every weight back toward nought taken off."""
    for group in net.optimizer.param_groups:
        group["weight_decay"] = 0.0


# Intention: each setting - (the change, the reading it is made before as a share of the run, the rows a batch holds).
SETTINGS = {"usual": (None, 0.0, ROWS),
            "speed_half": (_speed(0.5), 0.0, ROWS), "speed_twice": (_speed(2.0), 0.0, ROWS),      # fault: ok a doubling either way
            "speed_half_midway": (_speed(0.5), 0.5, ROWS), "speed_twice_midway": (_speed(2.0), 0.5, ROWS),
            "no_shrink": (_no_shrink, 0.0, ROWS),
            "rows_quarter": (None, 0.0, ROWS // 4), "rows_four_times": (None, 0.0, ROWS * 4)}


def one_run(task, seed: int, kind: str, seconds: float, setting: str = "usual") -> dict:
    """Intention: one task, seed, kind and setting watched for the time given; the stretch between readings is
    sized from how long this network's first batches took at this setting's rows."""
    change, share, rows = SETTINGS[setting]
    net, number, turn = KINDS[kind](task, seed)
    change_at = int(round(share * READINGS))
    if change is not None and change_at == 0:
        change(net)
    # each stretch is ended by its time alone (lab/study.py watched): the run takes the time it was given
    readings = watched(net, task, seed, number, READINGS, None, turn, rows=rows,
                       change=change if change_at > 0 else None, change_at=change_at, slice_seconds=seconds / READINGS)
    return {"task": task.name, "seed": seed, "kind": kind, "setting": setting, "changed_at": change_at if change_at > 0 else None,
            "stretch": None, "slice_seconds": seconds / READINGS, "readings": readings}


def said_of(row: dict) -> list:
    """Intention: a run in a few lines - where it started and ended, how jumpy, and its biggest steps."""
    readings = row["readings"]
    first, last = readings[0], readings[-1]
    lines = [f"{row['task']} seed {row['seed']} {row['kind']} [{row.get('setting', 'usual')}]: right {first['right']:.3f} -> {last['right']:.3f}; bits {first['bits']:.3f} -> "
             f"{last['bits']:.3f}; shape {tuple(first['shape'])} -> {tuple(last['shape'])}; bits per weight {last['bits_per_weight']:.5f}; "
             f"jumpiness of bits {jumpiness(steps_of(readings, 'bits')):.3f} (smooth would be {1 / max(len(readings) - 1, 1):.3f})"]
    for step in biggest_steps(readings, "bits"):
        beside = ", ".join(f"{name} {change:+.2f}" for name, change in step["beside"].items() if change)
        lines.append(f"    at {step['at_batches']:>7} batches: bits {step['step']:+.4f} ({step['times_usual']:.1f} times usual), right "
                     f"{step['right'][0]:.3f} -> {step['right'][1]:.3f}; {beside or 'nothing else changed'}; most turned {step['turned_most'] or '-'} "
                     f"({step['turned']:.3f}), its share {step['its_share'][0]:.2f} -> {step['its_share'][1]:.2f}")
    if row.get("changed_at"):
        before, after = around(readings, row["changed_at"])
        lines.append(f"    the setting was changed at reading {row['changed_at']}: the usual step of bits before it {before:+.5f}, after it {after:+.5f}")
    return lines


def by_setting(rows: list) -> str:
    """Intention: each kind under each setting, the mean over its runs - how right and how compressed it ended, the
    bits saved for each weight, how jumpy its learning was, and how many rows it had seen at its biggest step."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    lines = [f"{'kind':16} {'setting':20} {'runs':>4} {'right':>6} {'bits':>6} {'bits/weight':>12} {'jumpiness':>10} {'rows at biggest step':>21}"]
    groups = {}
    for row in rows:
        groups.setdefault((row["kind"], row.get("setting", "usual")), []).append(row["readings"])
    for (kind, setting), runs in sorted(groups.items()):
        at = [biggest_steps(r, "bits", 1)[0]["at_batches"] for r in runs]
        seen = [next(x["rows_seen"] for x in r if x["batches"] == batches) for r, batches in zip(runs, at)]
        lines.append(f"{kind:16} {setting:20} {len(runs):>4} {mean([r[-1]['right'] for r in runs]):>6.3f} {mean([r[-1]['bits'] for r in runs]):>6.3f} "
                     f"{mean([r[-1]['bits_per_weight'] for r in runs]):>12.5f} {mean([jumpiness(steps_of(r, 'bits')) for r in runs]):>10.3f} {mean(seen):>21.0f}")
    return "\n".join(lines)


def ties(rows: list) -> str:
    """Intention: over all steps (and for each kind) what the size of a step in bits goes with."""
    lines = ["the size of a step in bits goes with (-1 to 1; 0 is no tie):"]
    for name, got in (("all kinds", rows), *((kind, [r for r in rows if r["kind"] == kind]) for kind in KINDS)):
        if got:
            tie = goes_with([r["readings"] for r in got])
            lines.append(f"  {name:16} " + "  ".join(f"{key} {value:+.2f}" for key, value in tie.items()))
    return "\n".join(lines)


def main(seconds: float, seeds: int, tasks=TASKS, say=print, kinds=tuple(KINDS), settings=("usual",)) -> list:
    """Intention: every task, seed, kind and setting, the time shared evenly; each run written and said; at the
    end what a step's size goes with, and each kind under each setting."""
    share, rows = seconds / (len(tasks) * seeds * len(kinds) * len(settings)), []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for name in tasks:
            task = task_named(name)
            for seed in range(1, seeds + 1):
                for kind, setting in ((kind, setting) for kind in kinds for setting in settings):
                    try:
                        row = one_run(task, seed, kind, share, setting)
                    except Exception as exc:  # fault: ok one run failing is said and the study goes on
                        say(f"{time.strftime('%H:%M:%S')} {name} seed {seed} {kind} [{setting}]: failed - {type(exc).__name__}: {exc}")
                        continue
                    row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    rows.append(row)
                    out.write(json.dumps(row) + "\n")
                    out.flush()
                    for line in said_of(row):
                        say(f"{time.strftime('%H:%M:%S')} {line}")
    say(ties(rows))
    say(by_setting(rows))
    return rows


if __name__ == "__main__":
    # words 3, 4, 5: the tasks, the kinds, the settings - commas between; "-" for all the tasks or kinds, "all" for
    # every setting
    word = lambda at: sys.argv[at] if len(sys.argv) > at and sys.argv[at] != "-" else None
    main(float(sys.argv[1]), int(sys.argv[2]), tuple(word(3).split(",")) if word(3) else TASKS,
         kinds=tuple(word(4).split(",")) if word(4) else tuple(KINDS),
         settings=tuple(SETTINGS) if word(5) == "all" else tuple(word(5).split(",")) if word(5) else ("usual",))
