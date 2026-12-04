# WARP3/warp2/store/parts_sent.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/parts_sent.py
#  Used by   : warp2/work/loop.py (after each unit is settled: every part of the KG that was in its context);
#              warp2/store/context.py (PartWeights: a part that helped before gets more room in the next slice);
#              tests.
#  Uses      : warp2/store/helped.py (Helped - the same running record, on boards of its own).
#  Description:
#    EVERY PART OF THE KG SENT TO THE COCKPIT HAS ITS OWN RECORD, BY MODEL. warp2/store/helped.py keeps a record
#    for the TAG that brought facts in, by kind of work. This keeps one for each THING whose facts were in the
#    context, on three boards: this kind of work; this model doing it; and this model doing it on this tag, when
#    the work names one. Each board answers: was this part given before (its uses before now), and did the work
#    go better with it in than that board's work goes on the whole (its lift).
#  User intention (Andrew, 2026-12-01): the cockpit "should have its own system for data it needs for each model
#    doing each tag that is tracked and recorded". (2026-12-03 21:47): "if the thing had been put in before and
#    did it help if it was in there, in all of the kg parts that are sent to the cockpit". BUILD_LOG 2601.
# ============================================================================
"""Whether each part of the KG sent to a model was given before, and whether it helped when it was in."""
from __future__ import annotations

HOME = "sent"
# Intention (BUILD_LOG 2610; Andrew 2026-12-04 00:49: "in that step they should judge anything new to the model in
# use"): a part given to a model for the FIRST time is marked on the part, for the judge of everything new
# (warp2/work/side/turn_judge.py) to read; the judge's verdict is written beside it.
NEW_TO = "new_to:"
JUDGED_NEW_TO = "judged_new_to:"
WAITING = "waiting"


def boards(kind: str, model: str = "", tag: str = "") -> tuple:
    """Intention: the boards one use is recorded on, narrowest first - the model on the tag, the model, the kind."""
    kind_board = f"{HOME}:{kind or 'any'}"
    model_board = f"{kind_board}@{model}" if model else ""
    tag_board = f"{model_board}#{tag}" if model and tag else ""
    return tuple(board for board in (tag_board, model_board, kind_board) if board)


def shares_of(items) -> dict:
    """Intention: each thing's share of the context, from the weight of its own lines in the slice."""
    held: dict = {}
    for item in items or ():
        thing = str(item.get("subject") or "")
        if thing:
            held[thing] = held.get(thing, 0.0) + float(item.get("weight") or 0.0)
    total = sum(held.values())
    return {thing: weight / total for thing, weight in held.items()} if total > 0 else {}


def model_of(done) -> str:
    """Intention: the model that did the work, read from its own answer; no answer names no model."""
    if not isinstance(done, dict):
        return ""
    answer = done.get("value")
    if not isinstance(answer, dict):
        return ""
    return str(answer.get("model") or "")


class PartWeights:
    """Intention (BUILD_LOG 2606; Andrew 2026-12-03 21:47: "did it help if it was in there"): THE RECORD IS USED, NOT
    ONLY KEPT. When a context is built, a part that helped this kind of work before is given more room and one
    that hurt less - by the same smooth factor a tag is (helped.py `factor`: a half to twice, 1 when nothing is
    known). The parts with a record are asked for once, so a slice does not ask the store about every line."""

    def __init__(self, helped, kind: str, model: str = "") -> None:
        """Intention: the board read - this kind of work, or this model doing it when the model is known."""
        from warp2.store.helped import _outcome_attr
        self.helped, self.board = helped, boards(kind, model)[0]
        wanted = _outcome_attr(self.board)
        self.known = {str(thing) for thing, attr in helped.store.attributed_like(wanted) if attr == wanted}

    def factor(self, thing: str) -> float:
        """Intention: how much more or less room this part gets; 1 for a part never sent before."""
        if thing not in self.known:
            return 1.0
        return float(self.helped.factor(thing, self.board))


class PartsSent:
    """Intention: the record of the KG parts a model was given, kept in the KG on the parts themselves."""

    def __init__(self, helped) -> None:
        """Intention: nothing held here; the record is the helped record's, on this file's boards."""
        self.helped = helped

    def unit(self, item: dict, sliced, done, passed: bool) -> dict:
        """Intention: one settled unit of the loop's work, read as it is handed over - only work a doer attempted
        with a context counts; a unit set down before any context was built taught nothing."""
        if not isinstance(sliced, dict) or sliced.get("items") is None:
            return {}
        return self.record(str(item.get("kind") or ""), model_of(done), passed, sliced["items"],
                           tag=str(item.get("tag") or ""))

    def record(self, kind: str, model: str, passed: bool, items, tag: str = "") -> dict:
        """Intention: one settled unit folded into every part's record on every board it belongs to; what was
        counted. `given_before` is how many of the parts had been given on the narrowest board before now."""
        shares = shares_of(items)
        if not shares:
            return {"parts": 0, "given_before": 0, "boards": [], "new_to_the_model": 0}
        on = boards(kind, model, tag)
        before = sum(1 for thing in shares if self.helped.outcome(thing, on[0])[1] > 0)
        new = self.mark_new(kind, model, passed, shares)
        for board in on:
            self.helped.unit(board, bool(passed), shares)
        return {"parts": len(shares), "given_before": before, "boards": list(on), "new_to_the_model": new}

    def mark_new(self, kind: str, model: str, passed: bool, shares: dict) -> int:
        """Intention: every part this model is given for the first time is marked on the part - with the kind of
        work and how it went - so the judge of everything new reads it. With no model named nothing is marked."""
        if not model:
            return 0
        board = boards(kind, model)[0]
        new = [thing for thing in sorted(shares) if self.helped.outcome(thing, board)[1] <= 0]
        went = "passed" if passed else "failed"
        for thing in new:
            self.helped.store.assert_fact(thing, "has", attr=f"{NEW_TO}{model}", value=f"{WAITING}|{kind or 'any'}|{went}")
        return len(new)

    def says(self, thing: str, kind: str, model: str = "", tag: str = "") -> dict:
        """Intention: what a person reads about one part on the narrowest board asked for - how often it was
        given, how the work went with it in, and how much better that is than the board's work on the whole."""
        said = self.helped.says(thing, boards(kind, model, tag)[0])
        return {**said, "given_before": said["uses"] > 0}
