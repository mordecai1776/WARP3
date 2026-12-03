# WARP3/projects/pop_growth_lab/lab/path_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/path_run.py
#  Used by   : by hand: python -m pop_growth_lab.lab.path_run <seconds> <seeds> [task] [state for the Eye's pairs]; tests.
#  Uses      : lab/tasks.py (LADDER), lab/dials.py (at), lab/shapes.py (SHAPES, made), lab/stuck.py (Stuck),
#              lab/measure.py (unseen), lab/paths.py (State, search, hold), lab/path_on_eye.py; stdlib json, sys, time, pathlib.
#  Description:
#    THE BEST PATH FROM ONE NODE TO THE LEAST THE TASK NEEDS. For a task one node cannot do, each seed:
#      1. THE TARGET: every shape is made and taught whole; the least shape that does as well as the best is the
#         least the task needs, and what it gets right is the mark to reach.
#      2. THE START: a real pop network held at one node, taught until it stops getting better.
#      3. THE SEARCH: paths of moves from that network (lab/paths.py), the best few kept at each step.
#    Said and written (results/paths.jsonl): the target, the start, the best paths - each move with the right
#    answers and nodes after it - and how the best path stands to the target: as right? as few nodes?
#    Then, when a state folder is given, the best path of each seed is walked on the Eye's own kept pairs beside
#    the same teaching with no moves (lab/path_on_eye.py).
#    The task: a rung of the ladder by name ("2_corner" when none is given - the first rung where one node fell
#    short, 88-90% right, in the ladder run of 2026-11-27), or a dial at a turn ("corner_opens@0.5").
#  User intention (Andrew, 2026-11-27 14:21 and 15:01: "build it all now").
# ============================================================================
"""Find the least a task needs, start at one node, and search the paths between."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from .dials import at
from .measure import unseen
from .paths import State, hold, search
from .shapes import SHAPES, made
from .stuck import Stuck
from .tasks import LADDER

RESULTS = Path(__file__).resolve().parents[1] / "results" / "paths.jsonl"
STEPS = 4  # fault: ok how many moves deep a path is searched; a run's own size - the time given is shared over them
KEEP = 2   # fault: ok how many states are carried on at each step (the best, and one back-up)


def task_named(name: str):
    """Intention: a rung of the ladder by its name, or a dial at a turn ("dial@turn")."""
    if "@" in name:
        dial, turn = name.split("@")
        return at(dial, float(turn))
    if name.endswith("/concept"):
        from .modalities import as_concept
        return as_concept(task_named(name.rsplit("/", 1)[0]))
    return {task.name: task for task in LADDER}[name]


def target_of(task, seed: int, seconds: float, shapes=SHAPES) -> dict:
    """Intention: every shape made and taught; the best, and the least shape as good as the best."""
    rows = [made(task, seed, shape, seconds / len(shapes)) for shape in shapes]
    return {"rows": rows, "best": max(rows, key=lambda r: (r["right"], -r["nodes"]))}


def least_as_good(rows: list, same: float) -> dict:
    """Intention: the smallest shape within `same` of the best."""
    best = max(r["right"] for r in rows)
    return min((r for r in rows if r["right"] >= best - same), key=lambda r: (r["nodes"], len(r["shape"])))


def over_the_seeds(targets: list) -> tuple:
    """Intention: (each shape once, its right the mean over the seeds; how much the best shape differs between
    its own seeds). Two shapes are as good as each other when they are closer than the best one is to itself from
    seed to seed. (Before, the widest gap of ANY shape was used: one unsteady shape made every shape count as
    good as the best, and one node was named the target on the corner at 0.90 against 0.996.)"""
    by_shape, first = {}, {}
    for target in targets:
        for row in target["rows"]:
            by_shape.setdefault(tuple(row["asked"]), []).append(row["right"])
            first.setdefault(tuple(row["asked"]), row)
    rows = [{**first[shape], "right": sum(got) / len(got), "seeds": got} for shape, got in by_shape.items()]
    best = max(rows, key=lambda r: (r["right"], -r["nodes"]))
    return rows, max(best["seeds"]) - min(best["seeds"])


def carry_over(path: list, moves: dict, seed: int, start_time: float, stretch: int, say) -> list:
    """Intention (does the best path carry over?): the same moves walked, unchanged, from a one-node start on the
    other rungs - the ladder's and the harder ones - beside the same teaching with no moves."""
    from .paths import teach
    from .tasks import HARDER
    rows = []
    for task in (*LADDER, *HARDER):
        stuck = Stuck(task, seed, start_time, one_node=True)
        got = {}
        for name, steps in (("path", path), ("taught_only", ["teach"] * len(path))):
            net = stuck.again()
            hold(net)
            taught = stuck.batches
            for move in steps:
                moves[move](net)
                taught = teach(net, task, seed, taught, stretch)
            got[name] = {"right": unseen(net, task, seed)["right"], "nodes": net.nodes()}
        rows.append({"task": task.name, **got})
        say(f"{time.strftime('%H:%M:%S')}   carried to {task.name}: path {got['path']['right']:.3f} ({got['path']['nodes']} nodes), "
            f"taught only {got['taught_only']['right']:.3f}")
    return rows


def main(seconds: float, seeds: int, task_name: str = "2_corner", state=None, say=print, steps: int = STEPS,
         keep: int = KEEP) -> list:
    """Intention: the target, the start and the search for each seed; the path a taught chooser walks; whether the
    best path carries over to the other rungs; then the best paths on the Eye's own pairs; the guard's refusals."""
    from .chooser import Chooser, read_choices, walk
    from .grow import REFUSED
    from .moves import every_move
    STEPS_NOW, KEEP_NOW = int(steps), int(keep)
    task, moves, out_rows = task_named(task_name), every_move(), []
    share = seconds / seeds
    # a third of a seed's time for the target, a small part for the start, the rest for the search
    target_time, start_time = share / 4, share / 16
    # the rest: the search, then (a quarter of it again each) the eased search on a dial and the carry-over
    search_time = (share - target_time - start_time) / 2
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    targets = [target_of(task, seed, target_time) for seed in range(1, seeds + 1)]
    # as good as each other: closer than the best shape is to itself from seed to seed
    shapes_over_seeds, same = over_the_seeds(targets)
    for row in shapes_over_seeds:
        say(f"{time.strftime('%H:%M:%S')} target {task.name} shape {tuple(row['asked'])}: right {row['right']:.3f} over {len(row['seeds'])} seeds")
    # Andrew 2026-11-27 17:31: no close scores - nothing counts as "the same"; the mark is the most right made shape
    same = 0.0
    least = least_as_good(shapes_over_seeds, same)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed, target in enumerate(targets, 1):
            began = time.monotonic()
            stuck = Stuck(task, seed, start_time, one_node=True)
            net = stuck.again()
            hold(net)
            seen = unseen(net, task, seed)
            start = State(net, [], seen["right"], seen["loss"], stuck.batches)
            spent = max(time.monotonic() - began, 1e-9)
            stretch = max(1, int(stuck.batches * (search_time / (STEPS_NOW * KEEP_NOW * len(moves))) / spent))
            say(f"{time.strftime('%H:%M:%S')} seed {seed}: one node gets {start.right:.3f}; the most right made shape is "
                f"{tuple(least['shape'])} at {least['right']:.3f}; searching {STEPS_NOW} moves deep, {stretch} batches after each move")
            # continuing: the search goes past its planned depth while it is still getting more right, inside this
            # seed's whole share of the time
            reached = search(start, task, seed, stretch, STEPS_NOW, KEEP_NOW, same, say, go_on_until=began + share)
            best = reached[0]
            # Andrew 2026-11-27 17:31: not a close score - more right with less. The paths nothing beats (for what
            # they cost to run and to teach, nothing is more right), cheapest first; whether the most right one was
            # still getting more right at its last move; and the most right MADE shape that took no more work.
            from .cost import frontier
            ahead = frontier(reached)
            say(f"{time.strftime('%H:%M:%S')} seed {seed} AHEAD (nothing is more right for less), cheapest first:")
            for state in ahead:
                say(f"    right {state.right:.3f}  nodes {state.nodes}  weights {state.weights}  work {state.spent}  "
                    f"{' > '.join(s['move'] for s in state.steps) or '(the start)'}")
            rising = best.steps[-1]["gain"] if best.steps else 0.0
            for_less = [r for r in targets[seed - 1]["rows"] if r["spent"] <= best.spent]
            made_best = max(for_less, key=lambda r: r["right"]) if for_less else None
            say(f"{time.strftime('%H:%M:%S')} seed {seed} the most right path: {best.right:.3f} with {best.weights} weights, work {best.spent}; "
                f"its last move gained {rising:+.3f} ({'still rising' if rising > 0 else 'not rising'}); the most right made shape "
                f"for no more work: " + ("none" if made_best is None else f"{tuple(made_best['asked'])} at {made_best['right']:.3f} - the path is "
                                         f"{'ahead' if best.right > made_best['right'] else 'behind' if best.right < made_best['right'] else 'level'}"))
            # the mark reached: the first step of the best path at which it was as right as the least shape, and its cost
            first = next((s for s in best.steps if s["right"] >= least["right"] - same), None)
            # teaching that starts simple (a dial only): the same search, the dial turned up a step at a time
            eased = None
            if "@" in task.name:
                dial, turn = task.name.split("@")
                rising = lambda depth: at(dial, float(turn) * depth / STEPS_NOW)
                eased = search(start, task, seed, stretch, STEPS_NOW, 1, same, None, task_at=rising)[0]
                say(f"{time.strftime('%H:%M:%S')} seed {seed} eased in (the dial turned up step by step): "
                    f"{' > '.join(s['move'] for s in eased.steps)} -> right {eased.right:.3f} with {eased.nodes} nodes")
            # a chooser taught from every move the searches have tried so far, walking one move a step
            chosen = walk(Chooser().fit(read_choices()), start, task, seed, stretch, STEPS_NOW, moves)
            say(f"{time.strftime('%H:%M:%S')} seed {seed} the chooser's path: {' > '.join(s['move'] for s in chosen.steps) or '(none)'} "
                f"-> right {chosen.right:.3f} with {chosen.nodes} nodes ({len(chosen.steps)} moves tried, the search tried many times that)")
            # was it the path, or only the size? a fresh network made to the path's last shape, taught as many batches
            fresh = None
            if best.steps:
                try:
                    fresh = made(task, seed, best.shape, 0.0, batches=best.taught)
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} a fresh network of the path's shape {best.shape}, taught the same "
                        f"{best.taught} batches, gets {fresh['right']:.3f}; the path got {best.right:.3f}")
                except Exception as exc:  # fault: ok the comparison failing is said and the run goes on
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} the fresh network of shape {best.shape} failed - {type(exc).__name__}: {exc}")
            carried = carry_over([s["move"] for s in best.steps], moves, seed, start_time, stretch, say) if best.steps else []
            row = {"task": task.name, "seed": seed, "same": same, "one_node": start.said(), "least_shape": least,
                   "best_path": best.said(), "next_paths": [s.said() for s in reached[1:6]], "stretch": stretch,
                   "as_right_as_least": best.right >= least["right"] - same, "nodes_over_least": best.nodes - least["nodes"],
                   "kept_least": min((s["kept"] for s in best.steps), default=1.0), "mark_reached_at": first,
                   "eased": None if eased is None else eased.said(), "chooser": chosen.said(), "carried": carried,
                   "fresh_at_found_shape": fresh, "ahead": [state.said() for state in ahead], "last_move_gain": rising,
                   "made_for_no_more_work": made_best,
                   "refused": dict(REFUSED),
                   "when": time.strftime("%Y-%m-%d %H:%M:%S")}
            out_rows.append(row)
            out.write(json.dumps(row) + "\n")
            out.flush()
            say(f"{time.strftime('%H:%M:%S')} seed {seed} BEST PATH: {' > '.join(s['move'] for s in best.steps) or '(none)'} -> right "
                f"{best.right:.3f} with {best.nodes} nodes; the most right made shape {tuple(least['shape'])} gets {least['right']:.3f}; "
                f"as right: {row['as_right_as_least']}; nodes over the least: {row['nodes_over_least']}; the least of its old "
                f"skills kept after a move: {row['kept_least']:.3f}; reached the mark at: "
                f"{'never' if first is None else str(first['batches']) + ' batches'}")
    say("the guard's refusals, by reason:")
    for reason, count in REFUSED.most_common():
        say(f"  {count:>5}  {reason}")
    if state:
        from .path_on_eye import walk_on_pairs
        for row in out_rows:
            walk_on_pairs([s["move"] for s in row["best_path"]["steps"]], state, say=say)
    return out_rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "2_corner",
         sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else None,
         steps=int(sys.argv[5]) if len(sys.argv) > 5 else STEPS, keep=int(sys.argv[6]) if len(sys.argv) > 6 else KEEP)
