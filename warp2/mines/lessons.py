# WARP3/warp2/mines/lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/lessons.py
#  Used by   : warp2/work/side/mine_lessons.py (the warp's own step);
#              warp2/mines/tests/.
#  Uses      : warp2/mines/compression/{home,dig}.py (the compression mine's
#              readings); projects/pop_growth_lab/results/mine.jsonl (the lab's
#              readings, read as a file - the lab is not imported here);
#              projects/behemoth_eye/eye/heads (WEB) and the Eye's own
#              train_set, through the WarpEye handed in;
#              warp2/record/kept_file.py (read_kept, write_kept).
#  Description:
#    A PART OF THE EYE LEARNS FROM BOTH MINES. Each mine reads one change at a
#    time against the current best and keeps every reading for ever:
#      * the lab's mine - a setting of the Eye's own concept pairs;
#      * the compression mine - a knob of the way the warp writes what it
#        writes.
#    Both say the same thing in the end: THIS CHANGE, ON THIS THING, CAME OUT
#    BETTER OR IT DID NOT. One part of the Eye ("mines: a change that comes
#    out better") is taught exactly that, from both mines together: the piece
#    is the change (which mine, what was turned, which way, by how much), and
#    whether it is the concept is whether it won. So what the mines find is
#    INSIDE the Eye, not only in their records - and the Eye can be asked
#    about a change before a mine spends a reading on it.
#    Where it got to is kept (state/mines/taught.json), so each reading is
#    taught once and a turn of any length carries on where the last ended.
#    Readings are never thrown away, so the lessons can always be taught
#    again from the start if the part is ever rebuilt.
#    A lesson that runs out of the turn's time before one round is done
#    teaches nothing and marks nothing taught; the next lesson holds half as
#    many readings, and one that finishes may hold twice as many (BUILD_LOG
#    2485) - the size is found by measuring, and kept in taught.json.
#    AS CONCEPTS (BUILD_LOG 2707): "won" and "lost" are the Eye's concepts and each reading a whole look with its
#    outcome on it (teach; projects/behemoth_eye/eye/lesson_look.py), so the Eye's own system breaks the readings
#    into hidden concepts and builds up to the outcome.
#  User intention (Andrew, 2026-11-29 15:19): "we need to get a part of the eye
#    learning on both of them to internalize their results to the eye in case
#    we need them in the future." BUILD_LOG 2428.
# ============================================================================
"""A part of the Eye taught what both mines have found: which changes come out better."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

# Intention: the part of the Eye that holds what the mines found, and what it means. One part for both mines, with
# the mine named in every piece, so what is learned about turning one kind of thing can carry to the other.
NAME = "mines: a change that comes out better"
WHAT_IT_IS = ("whether a change a mine reads against the current best comes out better than the best - of a "
              "setting of the Eye's pairs (the lab's mine) or of the way the warp writes what it writes (the "
              "compression mine)")
TAUGHT = "taught.json"
LAB_READINGS = ("projects", "pop_growth_lab", "results", "mine.jsonl")


def _lab_rows(root) -> list:
    """Intention: the lab's mine's readings as changes - which setting, which way it moved, and whether it won."""
    path = Path(root)
    for part in LAB_READINGS:
        path = path / part
    if not path.is_file():
        return []
    out = []
    for at, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines()):
        try:
            row = json.loads(line)
        except ValueError:  # fault: ok a half-written line is passed over, never thrown away
            continue
        if row.get("kind") not in ("reading", "best", "won"):
            continue
        # Intention (BUILD_LOG 2434): a row that does not say WHAT WAS TURNED teaches nothing - the lab writes one
        # for the best as it stands ("kind": "best") with the reading but no setting. Measured 2026-11-29: 8 of
        # the lab's 354 rows were like that, and each made a piece saying only "lab: changed".
        if not str(row.get("setting") or "").strip():
            continue
        said = str(row.get("said") or "")
        out.append({"mine": "lab", "setting": str(row.get("setting") or ""), "said": said,
                    "to": row.get("value"), "from": _from_said(said), "won": bool(row.get("better")),
                    "on": str(row.get("key") or ""), "when": str(row.get("when") or ""), "at": at})
    return out


def _from_said(said: str):
    """Intention: the value a reading moved FROM, out of the line the lab writes ("x: 2.94 x 0.5 -> 1.47")."""
    if "->" not in said or ":" not in said:
        return None
    try:
        return float(said.split(":", 1)[1].strip().split()[0])
    except (ValueError, IndexError):  # fault: ok a line that does not say a number says None, and the piece says so
        return None


def _compression_rows(state) -> list:
    """Intention: the compression mine's readings as changes - which knobs, from what to what, and whether it won.
    A reading may have moved SEVERAL knobs at once (BUILD_LOG 2436): every one it moved is said, so what the Eye
    is taught is the whole change and not a part of it. One change a reading, so where it got to stays true."""
    from warp2.mines.compression.dig import rows as readings
    from warp2.mines.compression.home import mine_home
    out = []
    for at, row in enumerate(readings(mine_home(state))):
        if row.get("kind") not in ("won", "lost"):
            continue
        moves = [{"setting": str(move.get("setting") or ""), "from": move.get("from"), "to": move.get("to")}
                 for move in (row.get("moved") or []) if move.get("setting")]
        if not moves and row.get("knob"):
            moves = [{"setting": str(row["knob"]), "from": row.get("best"), "to": row.get("value")}]
        if not moves:
            continue
        out.append({"mine": "compression", "setting": "+".join(move["setting"] for move in moves),
                    "moves": moves,
                    "said": ", ".join(f"{move['setting']}: {move['from']} -> {move['to']}" for move in moves),
                    "from": moves[0]["from"], "to": moves[0]["to"], "won": row.get("kind") == "won",
                    "on": str(row.get("on") or ""), "when": str(row.get("when") or ""), "at": at})
    return out


def rows_of(root, state) -> list:
    """Intention: every reading of both mines, as changes, oldest first within each mine."""
    return _lab_rows(root) + _compression_rows(state)


def which_way(row: dict) -> str:
    """Intention: which way the change moved and how far, in words - up, down, or by no amount that can be read.
    The size is said as the ratio, because what counts is how far a setting moved, not what it is measured in.
    A change that moved several things at once (BUILD_LOG 2436) says each of them, in the order they moved, so
    the Eye is taught the shape of the whole move."""
    moves = row.get("moves") or []
    if len(moves) > 1:
        return ", ".join(_one_way(move) for move in moves)
    return _one_way(row)


def _one_way(row: dict) -> str:
    """Intention: one thing's move in words - the ratio it moved by, or its new way when it is not a number."""
    was, now = row.get("from"), row.get("to")
    try:
        was, now = float(was), float(now)
    except (TypeError, ValueError):
        # Intention: a way is not a number, so there is no ratio to give - it is taught as the way it became
        # ("to ratio", "to varint"), which is what a way move is.
        return f"to {now}" if isinstance(now, str) and now else "changed"
    if was == 0 or now == was:
        return "changed"
    share = now / was
    way = "up" if share > 1 else "down"
    return f"{way} by {share:.3g}" if share > 1 else f"{way} by {1 / share:.3g}"


def said(row: dict) -> list:
    """Intention: one reading as a web of tags for the Eye: the change itself, with the mine, the thing turned and
    the way it moved held inside it. No number is given as a word: the way it moved carries the size."""
    return [{"name": "a change a mine read", "weight": 1.0,
             "says": f"{row['mine']}: {row['setting']} {which_way(row)}",
             "why": row.get("said") or "",
             "holds": [{"name": str(row["mine"]), "weight": 1.0, "holds": []},
                       {"name": str(row["setting"]) or "a setting with no name", "weight": 1.0, "holds": []},
                       {"name": which_way(row), "weight": 1.0, "holds": []}]
             # Intention (BUILD_LOG 2436): a change that moved several things holds each of them on its own as
             # well as the whole, so the Eye can see both "these two together" and each one's own way.
             + [{"name": f"{move['setting']} {_one_way(move)}", "weight": 1.0, "holds": []}
                for move in (row.get("moves") or []) if len(row.get("moves") or []) > 1]}]


def where_it_got_to(state) -> dict:
    """Intention: how many readings of each mine have been taught - so each is taught once."""
    held = read_kept(Path(state) / "mines" / TAUGHT, dict) or {}
    return {"lab": int(held.get("lab", 0)), "compression": int(held.get("compression", 0))}


def keep_where_it_got_to(state, at: dict) -> None:
    """Intention: where it got to, kept; the folder is made when the first lesson is taught. What a lesson was
    last measured to fit (`fits`, BUILD_LOG 2485) is kept beside it, never dropped by this write."""
    home = Path(state) / "mines"
    home.mkdir(parents=True, exist_ok=True)
    kept = {"lab": int(at.get("lab", 0)), "compression": int(at.get("compression", 0))}
    fits = at.get("fits", lesson_fits(state))
    if fits:
        kept["fits"] = int(fits)
    write_kept(home / TAUGHT, kept, indent=1)


def lesson_fits(state) -> int:
    """Intention (BUILD_LOG 2485): how many readings the last turn showed one lesson can hold inside a turn's
    clock - 0 when no turn has measured it yet, and then only the room decides."""
    held = read_kept(Path(state) / "mines" / TAUGHT, dict) or {}
    return int(held.get("fits", 0) or 0)


def _keep_fits(state, fits: int) -> None:
    """Intention: what a lesson fits, kept beside where it got to - nothing else in the file changes."""
    keep_where_it_got_to(state, {**where_it_got_to(state), "fits": max(1, int(fits))})


def waiting(root, state) -> list:
    """Intention: the readings not taught yet, oldest first - what the next lesson is made of."""
    at = where_it_got_to(state)
    return [row for row in rows_of(root, state) if int(row["at"]) >= at.get(row["mine"], 0)]


WON, LOST = "won", "lost"


def teach(warp, root, state, seconds: float = 0.0, limit: int = 1, most: int = 0) -> dict:
    """Intention: the readings not taught yet, each looked at by the whole Eye with whether it won on it, and where
    it got to kept.

    BUILD_LOG 2707 (Andrew 2026-12-05: "The eye works of of fucking concepts not god dam classes and the concepts
    should feed into bigger concepts"): "won" and "lost" are concepts of the Eye under the whole (NAME, made the
    first time with what it is written down); each reading is a look with its outcome on it (eye/lesson_look.py),
    so the Eye makes its own hidden concepts from the readings and builds up to the outcome. It used to be one
    yes/no trained by train_set. A turn looks at readings while it has time - always the first - and only the
    readings looked at are marked taught; the rest wait. What a turn got through is kept as what the next lesson
    is offered (`fits`), doubled when a lesson was got through whole; `most` (the room) still caps it. `limit` is
    kept for callers; a look has no rounds. Right before and right after are read by quiet looks on the readings
    looked at. The Eye's growth round (base concepts divided out, merging, dropping) runs after, in the time left.
    """
    from projects.behemoth_eye.eye.heads import WEB  # noqa: F401 - the door's form, named for readers of this file
    from projects.behemoth_eye.eye.lesson_look import LessonGrowth, LessonSet, TurnLeft
    from projects.behemoth_eye.eye.turn_clock import turn
    eye = warp.eye
    rows = waiting(root, state)
    fits = lesson_fits(state)
    cap = min(int(most), fits) if (most and fits) else (int(most) or fits)
    if cap:
        rows = rows[:cap]
    if not rows:
        return {"taught": 0, "won": 0, "lost": 0, "waiting": 0, "where": where_it_got_to(state)}
    if eye.named(NAME) not in eye.concepts.pairs:
        eye.concepts.define(NAME, WHAT_IT_IS, "the mines")
    lessons = LessonSet(warp)
    outcome = {True: WON, False: LOST}
    with turn(float(seconds) if seconds else None):
        looked, before = [], []
        for row in TurnLeft.each(rows):
            # Intention: each reading answered by a quiet look just before it is taught - what the Eye knew of it.
            before.append(lessons.right(NAME, [([said(row)], outcome[bool(row["won"])])], [WON, LOST]))
            looked.append((row, lessons.look(NAME, [said(row)], outcome[bool(row["won"])], [WON, LOST])))
        asked = [([said(row)], outcome[bool(row["won"])]) for row, _said in looked]
        right_after = lessons.right(NAME, asked, [WON, LOST])
        grew = LessonGrowth(eye).round()
    done = [row for row, _said in looked]
    at = where_it_got_to(state)
    at["fits"] = max(1, len(done) * 2 if len(done) == len(rows) else len(done))
    for row in done:
        at[row["mine"]] = max(int(at.get(row["mine"], 0)), int(row["at"]) + 1)
    keep_where_it_got_to(state, at)
    return {"taught": len(done), "offered": len(rows), "won": sum(1 for row in done if row["won"]),
            "lost": sum(1 for row in done if not row["won"]),
            "waiting": len(waiting(root, state)), "where": at,
            "new_concepts": sum(s["new_concepts"] for _r, s in looked), "made": sum(len(s["made"]) for _r, s in looked),
            "right_before": sum(before) / len(before) if before else None, "right_after": right_after, "grew": grew, "part": NAME,
            "taught_as": "looks with the outcome on them"}
