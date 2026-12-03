# WARP3/warp2/tags/structure/lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/lessons.py
#  Used by   : warp2/work/side/dehydrated_lessons.py (the turn that runs it),
#              warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py.
#  Uses      : warp2/tags/structure/made_of.py (Made - the parts and the ways over them),
#              warp2/tags/structure/ways.py (TINY); projects/behemoth_eye/eye/heads.py (WEB - the head a row of
#              words is read through); warp2/record/kept_file.py (read_kept, write_kept - where it got to);
#              (stdlib) pathlib.
#  Description:
#    THE EYE TAUGHT ON THE DEHYDRATED FORM, AND THEN USED AS ONE MORE WAY IN IT.
#    Andrew, 2026-12-01 04:37: "lets get it in there and working and have the eye training on the dehydrated
#    form." His standing directive since 2026-11 was already this: train on the dehydrated tags of all past work.
#    WHAT IT LEARNS: given a part's KIND and what last stood in that kind, WHICH WAY THE MIXTURE WILL TRUST for
#    the next part. Three ways are on offer (plain, in its kind, after its kind's last) and the dehydration
#    already measures which of them wins each time, so every part read is a lesson with a right answer that cost
#    nothing to make. The Eye learns to call it before the fact.
#    WHY THAT IS THE USEFUL THING TO LEARN: once it can call it, the Eye IS one more way in the mixture, and the
#    mixture cannot lose by it - a way that earns no weight costs almost nothing (measured 2026-12-01: four of
#    seven ways were worse than plain and the mixture still came out level with its best). So a learning Eye makes
#    the record smaller and a failing Eye makes it no bigger. Nothing is risked and nothing is written.
#    EXACTNESS IS UNTOUCHED: the Eye only ever shifts a chance; every way remains a chance over the whole
#    alphabet, so anything it did not expect is still sayable and the bytes come back the same either way.
#  User intention (Andrew, 2026-12-01): "have the eye training on the dehydrated form"; and his rule from the
#    same night - nothing is an atom while it is made of smaller things that repeat. BUILD_LOG 2483.
# ============================================================================
"""The Eye taught which way the dehydration will trust, from the dehydrated form itself."""
from __future__ import annotations

from pathlib import Path

NAME = "dehydration: the way that will say the next part"
WHAT_IT_IS = ("Given the kind of the next part of a dehydrated thing and what last stood in that kind, which of "
              "the dehydration's ways will say it most cheaply. Taught from the dehydrated form itself, where "
              "every part read is a lesson whose right answer cost nothing to make. Once learned, the Eye is one "
              "more way in the mixture, and a way that earns no weight costs the record nothing.")
GOT_TO = "dehydrated_lessons.json"


def rows_of(made, things) -> list:
    """Intention: one lesson a part - what was known before it, and which way said it most cheaply.

    `made` is a Made over the stream, read fresh: for each part, each way's chance is asked BEFORE the part is
    learned from, so the lesson is what could have been known at the time and never what is known after.
    """
    out = []
    for thing in things:
        made.things += 1
        for kind, part in made.parts_of(thing):
            made.parts += 1
            fresh = made.first.new(part)
            says = made.says_for(kind, part, fresh=fresh)
            # Intention: the mixture is moved on by every part, lesson or not, so what `made.says()` reports at
            # the end is what reading this stream REALLY cost - the same number a plain `read` would have given.
            made.mixed.said(says)
            if fresh and made.step(kind, part) is None:
                # Intention: a part whose value nobody has met and whose step says nothing about it is no lesson
                # - no way could have said it, so there is no right answer to learn. It is still learned FROM,
                # so the next part's lesson is true to what was known by then.
                made.learned(kind, part)
                continue
            best = max(range(len(says)), key=lambda at: says[at])
            out.append({"kind": str(kind), "last": made.last.get(kind), "part": part,
                        "way": made.mixed.names[best], "chances": [round(say, 6) for say in says]})
            made.learned(kind, part)
    return out


def said(row: dict) -> list:
    """Intention: a lesson in the tag system's own form - ONE formed tag for the part being asked about, holding
    what was known before it and nothing of the answer.

    It is a formed tag and not plain words because the warp's door to the Eye (WarpEye.piece with WEB) turns
    formed tags into tag trees, which is how every other lesson in the warp reaches the Eye. Plain strings would
    be handed straight through unread.
    """
    return [{"name": f"the next part of kind {row['kind']}",
             "why": "which of the dehydration's ways will say it most cheaply",
             "holds": [{"name": f"kind {row['kind']}", "weight": 1.0, "holds": []},
                       # Intention: what last stood in this kind is the whole of the context the ways have, so it
                       # is the whole of the context the Eye is given - it learns from no more than they see.
                       {"name": f"after {row['last']}", "weight": 1.0, "holds": []}]}]


def where_it_got_to(state) -> dict:
    """Intention: how far through the stream the lessons have gone, kept so a turn carries on."""
    from warp2.record.kept_file import read_kept
    return read_kept(Path(state) / "structure" / GOT_TO, dict) or {}


def keep_where_it_got_to(state, at: dict) -> None:
    """Intention: where it got to, written."""
    from warp2.record.kept_file import write_kept
    home = Path(state) / "structure"
    home.mkdir(parents=True, exist_ok=True)
    write_kept(home / GOT_TO, at)


def teach(warp, rows: list, seconds: float = 0.0, limit: int = 1) -> dict:
    """Intention: the lessons taught to the Eye's own part for them, made the first time with what it is.

    One way is picked out as the thing to say yes to - the way that won most often in these rows - so the part is
    a yes/no the Eye can actually learn, in the same shape every other part of it is taught (train_set).
    """
    from projects.behemoth_eye.eye.heads import WEB
    eye = warp.eye
    if not rows:
        return {"taught": 0, "part": NAME, "why": "no lesson is waiting"}
    if eye.named(NAME) not in eye.concepts.pairs:
        eye.concepts.define(NAME, WHAT_IT_IS, "the dehydration")
    counts: dict = {}
    for row in rows:
        counts[row["way"]] = counts.get(row["way"], 0) + 1
    asked = max(counts.items(), key=lambda pair: pair[1])[0]
    pieces = [(warp.piece(said(row), WEB), row["way"] == asked) for row in rows]
    # Intention (BUILD_LOG 2514; measured live 2026-12-02 05:07 UTC, seq 23085): when the turn's time runs out
    # before the map's first round finishes, the Eye's train_set hands back TrainingBudgetExpired ("examples
    # retained") and leaves the fall-back to its caller, as chat_learning/lessons.py and mines/lessons.py already
    # do. Here it was not caught: the whole turn failed, nothing was taught, and where it got to was not moved on,
    # so the same segment would fail the same way every turn. Now the turn still teaches - the lessons as one
    # weighted block (the Eye's block_set), the same way every other out-of-time part is taught.
    try:
        taught = eye.train_set(NAME, pieces, limit=int(limit), seconds=float(seconds))
        how = "map"
    except Exception as exc:  # noqa: BLE001 - only the Eye's out-of-time is caught; anything else goes on up
        if not _ran_out_of_time(exc):
            raise
        taught = eye.block_set(NAME, pieces)
        how = "block, the turn's time ran out before the map's first round"
    return {"taught": len(rows), "part": NAME, "asked_about": asked,
            "each_way": dict(sorted(counts.items(), key=lambda pair: -pair[1])),
            "right_before": taught.get("right_before"), "right_after": taught.get("right_after"), "taught_as": how}


def _ran_out_of_time(exc: BaseException) -> bool:
    """Intention: the Eye's own "the turn's time ran out, the examples are kept" (TrainingBudgetExpired), known by
    its name so this file never imports the Eye's training (and torch) just to recognise it."""
    return any(kind.__name__ == "TrainingBudgetExpired" for kind in type(exc).__mro__)
