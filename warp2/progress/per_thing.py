# WARP3/warp2/progress/per_thing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/per_thing.py
#  Used by   : run by hand or by a tool:
#              python -m warp2.progress.per_thing <state>;
#              warp2/progress/tests/.
#  Uses      : the record itself (state/journals/continuous.jsonl) and nothing
#              else - every step already says how long it took and how much it
#              learned, so this reads, it does not measure again.
#  Description:
#    WHAT A THING LEARNED COSTS, STEP BY STEP. For each learning step: how long
#    its turns take, how many things one turn learns, and the seconds that
#    makes per thing. Whatever the learning rate is, it is multiplied by this,
#    so the worst row here is the best thing to fix.
#    HOW MANY THINGS A TURN LEARNED is read from what each step already says of
#    itself - the examples it trained, the clips it taught, the lessons it
#    taught, the tags it taught. A step that says nothing of the kind is left
#    out rather than guessed at.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - of the ways
#    to improve things, counting the seconds a thing learned costs, because
#    measured 2026-11-30 one train_eye turn was 1,214 seconds for 15 examples
#    and one learn_sounds turn 970 seconds for 20 clips.
# ============================================================================
"""What one thing learned costs each step, read from the record the steps already keep."""
from __future__ import annotations

import json
from pathlib import Path

# Intention: where in a step's own words the count of things it learned is - the first of these that is there is
# taken. Nothing is guessed: a step that says none of them is left out of the table.
COUNTS = ("trained_examples", "taught", "taught_in_all", "held_read", "words_taught", "clips", "read")


def _things(value) -> float | None:
    """Intention: how many things one turn learned, from the step's own words; None when it did not say."""
    if not isinstance(value, dict):
        return None
    for name in COUNTS:
        if name not in value:
            continue
        said = value[name]
        if isinstance(said, bool):
            continue
        if isinstance(said, (int, float)):
            return float(said)
        if isinstance(said, list):
            return float(len(said))
        if isinstance(said, dict):
            numbers = [v for v in said.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if numbers:
                return float(sum(numbers))
    return None


def rows(state, bytes_back: int = 4 * 1024 * 1024) -> list:
    """Intention: a row for each step that says how much it learned - its turns, its seconds, its things, and the
    seconds one thing cost. Read from the tail of the record, since what a step costs now is what matters."""
    path = Path(state) / "journals" / "continuous.jsonl"
    if not path.is_file():
        return []
    with path.open("rb") as handle:
        handle.seek(max(0, path.stat().st_size - int(bytes_back)))
        raw = handle.read().decode("utf-8", "replace")
    seen: dict = {}
    for line in raw.splitlines()[1:]:
        try:
            said = json.loads(line)
        except ValueError:  # fault: ok - a half-read first or last line of the tail is passed over
            continue
        things = _things(said.get("value"))
        if not said.get("verb") or things is None or float(said.get("seconds") or 0) <= 0:
            continue
        row = seen.setdefault(str(said["verb"]), {"verb": str(said["verb"]), "turns": 0, "seconds": 0.0,
                                                  "things": 0.0})
        row["turns"] += 1
        row["seconds"] += float(said["seconds"])
        row["things"] += things
    out = []
    for row in seen.values():
        row["seconds_a_turn"] = round(row["seconds"] / row["turns"], 1)
        row["things_a_turn"] = round(row["things"] / row["turns"], 2)
        row["seconds_a_thing"] = round(row["seconds"] / row["things"], 1) if row["things"] else None
        out.append(row)
    return sorted(out, key=lambda row: -(row["seconds_a_thing"] or 0))


def said(state) -> str:
    """Intention: the table in plain lines, worst first - what to read when deciding what to fix."""
    lines = ["seconds a thing | step | turns | seconds a turn | things a turn"]
    for row in rows(state):
        lines.append(f"{str(row['seconds_a_thing']):>15} | {row['verb']:<28} | {row['turns']:>5} | "
                     f"{row['seconds_a_turn']:>14} | {row['things_a_turn']}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    print(said(sys.argv[1] if len(sys.argv) > 1 else "state"), flush=True)
