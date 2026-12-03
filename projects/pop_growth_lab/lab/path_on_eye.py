# WARP3/projects/pop_growth_lab/lab/path_on_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/path_on_eye.py
#  Used by   : lab/path_run.py (after the search), by hand, tests.
#  Uses      : lab/real.py (RealStuck, biggest_pairs), lab/moves.py (every_move), lab/paths.py (hold, teach),
#              lab/measure.py (unseen); stdlib json, time, pathlib.
#  Description:
#    A PATH WALKED ON THE EYE'S OWN PAIRS. The lab's tasks are made up; before a path is put into the Eye it has
#    to help on the Eye's own rows. Each kept pair (read only) is taught its own held-back rows twice from the
#    same saved network: once walking the path's moves with a stretch of teaching after each, once with the same
#    teaching and no moves. Written to results/path_on_eye.jsonl and said: what each gets right on the rows held
#    out, and how many pairs the path did better, the same and worse on.
#  User intention (Andrew, 2026-11-27 00:50): "once it is done we can have it change all of the eye networks to
#    that form" - only after it is shown here.
# ============================================================================
"""Walk a path of moves on real kept pairs and set it beside the same teaching with no moves."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .measure import unseen
from .moves import every_move
from .paths import hold, teach

RESULTS = Path(__file__).resolve().parents[1] / "results" / "path_on_eye.jsonl"
PAIRS = 12    # fault: ok how many of the Eye's biggest pairs a path is walked on; a check's own size
STRETCH = 8   # fault: ok batches of a pair's own rows after each move; the pairs hold only a few hundred rows


def walk(stuck, path: list, moves: dict, stretch: int) -> dict:
    """Intention: one pair, the path and the plain teaching from the same saved network; what each gets right."""
    out = {}
    for name, steps in (("path", path), ("taught_only", ["teach"] * len(path))):
        net = stuck.again()
        hold(net)
        made, taught = [], 0
        for move in steps:
            made.append(bool(moves[move](net)))
            taught = teach(net, stuck.task, stuck.seed, taught, stretch)
        seen = unseen(net, stuck.task, stuck.seed)
        out[name] = {"right": seen["right"], "loss": seen["loss"], "nodes": net.nodes(), "moves_made": made}
    return out


def walk_on_pairs(path: list, state, most: int = PAIRS, stretch: int = STRETCH, say=print) -> list:
    """Intention: the path on the Eye's biggest kept pairs; each said and written; the count of better, same, worse."""
    from .real import RealStuck, biggest_pairs
    eye_home, moves, rows = Path(state) / "models" / "eye", every_move(), []
    if not path:
        say("no path to walk on the Eye's pairs")
        return rows
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        for seed, (stem, _nodes) in enumerate(biggest_pairs(eye_home, most), 1):
            stuck = RealStuck(eye_home, stem, seed)
            if not stuck.usable:
                continue
            try:
                got = walk(stuck, path, moves, stretch)
            except Exception as exc:  # fault: ok one pair failing is said and the walk goes on
                say(f"{time.strftime('%H:%M:%S')} {stuck.task.name}: failed - {type(exc).__name__}: {exc}")
                continue
            row = {"pair": stuck.task.name, "path": path, **got, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            out.flush()
            say(f"{time.strftime('%H:%M:%S')} {stuck.task.name}: path {got['path']['right']:.3f} ({got['path']['nodes']} nodes), "
                f"taught only {got['taught_only']['right']:.3f} ({got['taught_only']['nodes']} nodes)")
    better = sum(1 for r in rows if r["path"]["right"] > r["taught_only"]["right"])
    worse = sum(1 for r in rows if r["path"]["right"] < r["taught_only"]["right"])
    say(f"path {' > '.join(path)} on the Eye's own pairs: better on {better}, the same on {len(rows) - better - worse}, worse on {worse} of {len(rows)}")
    return rows
