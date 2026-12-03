# WARP3/warp2/capability/standing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/standing.py
#  Used by   : warp2/work/side/capability.py (the try step: a standing
#              re-measure every other turn); warp2/capability/tests/.
#  Uses      : warp2/capability/notes.py (TaskNotes - every try ever made);
#              warp2/capability/sample_digest.py (same_sample - BUILD_LOG 2522).
#  Description:
#    THE STANDING MEASURE. A try that gave a readable score (the Eye's share
#    right against what guessing the commonest would give) is kept as a pair -
#    this task on this dataset at this many examples - and RE-MEASURED AT THE
#    SAME SIZE on a cadence, so there is a LINE to read instead of a scattered
#    point. Measured 2026-11-30: 177 tries on file, 51 of them readable, and
#    nearly every one on a different dataset - so nothing could be said about
#    whether the Eye is getting better at anything, only about how it did once
#    on something.
#    THE CADENCE IS NOT A NUMBER. A standing re-measure is due when the last
#    try on file was not one: the turns alternate, one new thing then one thing
#    measured again, so the lines fill in at the rhythm the tries themselves
#    have. The pair taken is the one whose last measure is oldest.
#    This is not `staying.py`, which stays on a task while its score is still
#    RISING and doubles the examples. This keeps the size fixed and comes back
#    whether it rose or not, because a flat line is as much a measure as a
#    rising one.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - of the ways
#    to improve things, the first was a standing measure, because without a
#    line nothing else can be judged. 2026-11-17 09:24: he wants what is
#    covered, measured, not projections.
# ============================================================================
"""Tries that gave a readable score, re-measured at the same size, as a line."""
from __future__ import annotations

MARK = "standing"


def _readable(row: dict) -> bool:
    """Intention: a try whose numbers can be compared with another try's - a share right, what guessing would
    give, and how many examples it was asked for."""
    return (isinstance(row, dict) and row.get("right") is not None and row.get("guessing") is not None
            and bool(row.get("task")) and bool(row.get("dataset")) and bool(row.get("wanted")))


def pairs(notes) -> dict:
    """Intention: {(task, dataset, wanted): [the readable tries of it, oldest first]} - every line there is."""
    out: dict = {}
    for row in notes.rows():
        if _readable(row):
            out.setdefault((str(row["task"]), str(row["dataset"]), int(row["wanted"])), []).append(row)
    for line in out.values():
        line.sort(key=lambda row: str(row.get("when", "")))
    return out


def curve(notes, task: str, dataset: str, wanted: int) -> list:
    """Intention: one pair's line - (when, right, what guessing gives, how far behind the best standard) for each
    measure, oldest first. This is what says whether the Eye is getting better at this thing."""
    line = pairs(notes).get((str(task), str(dataset), int(wanted))) or []
    # Intention (Codex 729, BUILD_LOG 2522): each measure also says how many unseen examples it was scored on and
    # their digest (None on rows made before the digest was kept), so the line can tell a changed sample apart.
    return [{"when": str(row.get("when", "")), "right": float(row["right"]), "guessing": float(row["guessing"]),
             "behind_best": (row.get("rate") or {}).get("behind_best"), "unseen": row.get("unseen"),
             "digest": row.get("unseen_digest")} for row in line]


def rose(notes, task: str, dataset: str, wanted: int):
    """Intention: how much the pair's score has moved from its first measure to its last; None with one measure
    only, because a point is not a line."""
    line = curve(notes, task, dataset, wanted)
    if len(line) < 2:
        return None
    return round(line[-1]["right"] - line[0]["right"], 4)


def due(notes) -> dict | None:
    """Intention: the pair to measure again now, or None.

    A re-measure is due when the last try on file was not one, so the turns alternate between something new and
    something measured again. The pair taken is the one whose last measure is oldest, which fills every line
    rather than one.
    """
    every = pairs(notes)
    if not every:
        return None
    rows = notes.rows()
    if rows and rows[-1].get(MARK):
        return None
    task, dataset, wanted = min(every, key=lambda key: str(every[key][-1].get("when", "")))
    line = curve(notes, task, dataset, wanted)
    return {"task": task, "dataset": dataset, "wanted": wanted, "measures": len(line),
            "last_right": line[-1]["right"], "guessing": line[-1]["guessing"], "rose": rose(notes, task, dataset, wanted)}


def said(notes, task: str, dataset: str, wanted: int) -> str:
    """Intention: a pair's line in one sentence, for the record and the window."""
    line = curve(notes, task, dataset, wanted)
    if not line:
        return f"{task} on {dataset} at {wanted} examples has no readable measure yet"
    first, last = line[0], line[-1]
    since = first["when"][:10]   # fault: ok the date out of a stamp (2026-11-07T01:00:00) is ten letters long
    # Intention (Codex 729, BUILD_LOG 2522): the move says whether first and last were scored on the same unseen
    # examples, and how many each had, so a coarse comparison is never read as a matched one.
    from warp2.capability.sample_digest import same_sample
    moved = "" if len(line) < 2 else (f", moved {last['right'] - first['right']:+.3f} since {since}"
                                      f" ({same_sample(first, last)}; unseen {first['unseen']} then, {last['unseen']} now)")
    return (f"{task} on {dataset} at {wanted} examples: {last['right']:.3f} right against {last['guessing']:.3f} "
            f"for guessing, measured {len(line)} time(s){moved}")
