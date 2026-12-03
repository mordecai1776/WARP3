# WARP3/warp2/work/side/true_image_choice.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/true_image_choice.py
#  Used by   : warp2/work/side/true_image_lessons.py (body: which kind this
#              turn teaches; competence); warp2/work/side/tests/
#              test_true_image_choice.py; design/tests/test_andrews_design.py.
#  Uses      : warp2/train/front.py, warp2/train/worst_first.py,
#              warp2/work/side/progress.py (smoothed — the record's own
#              smoothing); (stdlib) math, time.
#  Description:
#    WHICH KIND OF ERROR THE WELL TEACHES THIS TURN. Before, the well was a
#    ladder: 19 kinds x 4 sizes x their strengths, and it moved only on a
#    pass streak at full size. After three days it stood on kind 1 of 19,
#    size 1 of 4 — the ladder was a gate on every kind behind it. Now each
#    turn picks its kind by worst times front (warp2/train/worst_first.py):
#    - the front is the kinds in the order light travels (lens bending
#      first), the well's own KINDS;
#    - a kind's error is its lessons' off_corrected / off_shown (1: no
#      better than what it was shown), smoothed the way the record smooths
#      every reading (progress.smoothed), over its kept rows in order; rows
#      with nothing to see or from the not-real head are left out; a kind
#      never taught has no error — as bad as it gets, so it is tried;
#    - its wait is the time since its last lesson.
#    THE HEAD LEARNS THE SAME WAY (Andrew, 2026-10-29: "the head should run
#    and learn the same as the concept pair system"; BUILD_LOG 907): the
#    learners in the pool are every kind's true-picture concept, every kind's
#    head concept ("head:<kind>" — its is / is-not pair, right behind its
#    kind in the front) and the head's activation layer ("head:activation",
#    last — it chooses among the kinds, so it stands behind them all). A head
#    learner's error is the share of its recent answers that were wrong,
#    smoothed the same way. The lesson goes to ONE learner; the others are
#    measured and held still (learn=False in their teach).
#    Each kind keeps ITS OWN place in the ladder (progress["places"][kind]):
#    sizes and strengths still go up on a pass within the kind, and a kind
#    that has passed every step keeps its last step and keeps training. The
#    pass is a reading, never a gate on the kinds behind it. The one
#    `progress["place"]` kept before is the chosen kind's, so `untrained()`
#    and the window read it as before; a progress file from before has its
#    place filed under its kind the first time it is read.
#    ITS SIZE RUNG AND STREAK ARE ITS OWN TOO (BUILD_LOG 1072): the rung
#    (1/8, 1/4, 1/2, full) and the pass streak are kept under the kind with
#    its place and put back when the kind is chosen again. Before, they were
#    one number for all kinds: a climb one kind earned was handed to the
#    next kind chosen, and any kind's step pass or set-aside sent every kind
#    back to the smallest size (861 of the 1000 kept lessons at rung 0,
#    2026-11-02).
#  User intention (Andrew, 2026-10-29): "set up the trainer to train the most
#    basic concepts first ... That way it learns the most basic concepts and
#    folds out from there"; "we need to not block it from learning higher
#    concepts just because it hasn't proven something. The fact that it
#    hasn't proven something shouldn't be a barrier ... it shouldn't be a
#    problem if we learn off of fake things and refine them down later."
# ============================================================================
"""Which kind of error the true-image well teaches this turn: worst times front, nothing gated."""
from __future__ import annotations

import math
import time

from warp2.train.front import Front
from warp2.train.worst_first import Candidate, WorstFirst


HEAD = "head:"
ACTIVATION = HEAD + "activation"


def head_of(kind: str) -> str:
    """Intention: the head concept learner of a kind."""
    return HEAD + str(kind)


def kind_of_learner(learner: str):
    """Intention: the kind a learner belongs to (None for the activation layer)."""
    learner = str(learner)
    if learner == ACTIVATION:
        return None
    return learner[len(HEAD):] if learner.startswith(HEAD) else learner


def learner_of_row(row: dict) -> str:
    """Intention: who learned a kept row — its `learner`, or (rows from before 904) the kind's concept."""
    return str(row.get("learner") or row.get("kind"))


class KindErrors:
    """Intention: each kind's error from the kept rows — off_corrected / off_shown, smoothed in order; None when never taught."""

    @staticmethod
    def counts(row: dict) -> bool:
        """Intention: a lesson row of the real head with something to see and a shown distance to measure against."""
        if not isinstance(row, dict) or row.get("why") not in (None, "lesson", "recheck"):
            return False
        if row.get("head") == "not real" or row.get("nothing_to_see"):
            return False
        shown = row.get("off_shown")
        return isinstance(shown, (int, float)) and not isinstance(shown, bool) and float(shown) > 0.0

    def of(self, results: list, kinds) -> dict:
        """Intention: per kind, the smoothed share of the shown error that was left after correcting (0 to 1), from the rows that count."""
        from warp2.work.side.progress import smoothed
        errors = {str(k): None for k in kinds}
        for row in results or []:
            if not self.counts(row):
                continue
            kind = str(row.get("kind"))
            if kind not in errors:
                continue
            corrected = row.get("off_corrected")
            if not isinstance(corrected, (int, float)) or isinstance(corrected, bool):
                continue
            ratio = float(corrected) / float(row["off_shown"])
            if math.isnan(ratio):
                continue
            errors[kind] = smoothed(errors[kind], max(0.0, min(1.0, ratio)))
        return errors


class HeadErrors:
    """Intention: each head learner's error — the share of its answers that were wrong (right_shown and right_truth both
    needed), smoothed in order; None when it never answered."""

    @staticmethod
    def wrong(answer) -> float | None:
        """Intention: 1 when a head's answer was not right on both the shown picture and the truth, 0 when it was, None when it was not asked."""
        if not isinstance(answer, dict) or "right_shown" not in answer or "right_truth" not in answer:
            return None
        return 0.0 if (answer.get("right_shown") and answer.get("right_truth")) else 1.0

    def of(self, results: list, kinds) -> dict:
        """Intention: per head concept and for the activation, the smoothed share of wrong answers, real heads only."""
        from warp2.work.side.progress import smoothed
        errors = {head_of(k): None for k in kinds}
        errors[ACTIVATION] = None
        for row in results or []:
            if not isinstance(row, dict) or row.get("head") == "not real":
                continue
            mine = head_of(str(row.get("kind")))
            wrong = self.wrong(row.get("head_concept"))
            if mine in errors and wrong is not None:
                errors[mine] = smoothed(errors[mine], wrong)
            wrong = self.wrong(row.get("activation"))
            if wrong is not None:
                errors[ACTIVATION] = smoothed(errors[ACTIVATION], wrong)
        return errors


class KindWaits:
    """Intention: seconds since each learner's last lesson (by who learned the row); never taught is forever."""

    def of(self, results: list, learners, now: float | None = None) -> dict:
        """Intention: per learner, seconds since its last lesson (by who learned the row); never taught is forever."""
        now = time.time() if now is None else float(now)
        last = {}
        for row in results or []:
            if isinstance(row, dict) and isinstance(row.get("at"), (int, float)) and not isinstance(row.get("at"), bool):
                who = learner_of_row(row)
                last[who] = max(last.get(who, -math.inf), float(row["at"]))
        return {str(k): (max(0.0, now - last[str(k)]) if str(k) in last else math.inf) for k in learners}


class KindChoice:
    """Intention: the learner this turn teaches (a kind's concept, a kind's head concept, or the activation layer), the kind
    its lessons come from, and each kind's own place in the ladder."""

    def __init__(self, kinds) -> None:
        """Intention: the kinds, the learners in ladder order (each kind, its head right behind it, the activation last), and their fronts."""
        self.kinds = tuple(str(k) for k in kinds)
        # Intention (BUILD_LOG 907): the front — each kind, then its head concept right behind it; the activation last.
        self.learners = tuple(name for k in self.kinds for name in (k, head_of(k))) + (ACTIVATION,)
        self.front = Front(self.learners)
        self.kind_front = Front(self.kinds)

    def errors(self, progress: dict) -> dict:
        """Intention: every learner's smoothed error from the true-image results: the kinds' and the heads'."""
        results = progress.get("results") or []
        errors = KindErrors().of(results, self.kinds)
        errors.update(HeadErrors().of(results, self.kinds))
        return errors

    def candidates(self, progress: dict, now: float | None = None) -> list:
        """Intention: every learner — never gated — with its error and its wait."""
        errors = self.errors(progress)
        waits = KindWaits().of(progress.get("results") or [], self.learners, now)
        return [Candidate(k, errors[k], waits[k]) for k in self.learners]

    def weights(self, progress: dict, now: float | None = None) -> dict:
        """Intention: a reading — each learner's weight this turn."""
        return WorstFirst(self.front).weights(self.candidates(progress, now))

    def choose(self, progress: dict, now: float | None = None) -> str:
        """Intention: the learner to teach now."""
        return WorstFirst(self.front).pick(self.candidates(progress, now))

    def choose_kind(self, progress: dict, now: float | None = None) -> str:
        """Intention: among the kinds' concepts only (for the activation layer, whose lessons must come from some kind)."""
        pool = [c for c in self.candidates(progress, now) if c.name in self.kind_front]
        return WorstFirst(self.kind_front).pick(pool)

    def kind_for(self, learner: str, progress: dict, now: float | None = None) -> str:
        """Intention: the kind whose lessons this learner takes — its own, or for the activation the kinds' own pick."""
        kind = kind_of_learner(learner)
        return kind if kind is not None else self.choose_kind(progress, now)

    @staticmethod
    def head_learn(learner: str) -> str:
        """Intention: what the head learns from a lesson of this learner — see PictureHead.teach(learn=)."""
        learner = str(learner)
        if learner == ACTIVATION:
            return "activation"
        return "concept" if learner.startswith(HEAD) else "none"

    @staticmethod
    def concept_learns(learner: str) -> bool:
        """Intention: whether the kind's true-picture concept learns (it is the learner) or is only measured."""
        return not str(learner).startswith(HEAD)

    def competence(self, progress: dict) -> float | None:
        """Intention: 1 - the mean error of the learners measured, for the side turns' worst-times-front; None when none is."""
        errors = [e for e in self.errors(progress).values() if e is not None]
        if not errors:
            return None
        return max(0.0, min(1.0, 1.0 - sum(errors) / len(errors)))

    def places(self, progress: dict) -> dict:
        """Intention: each kind's kept place; a file from before the kinds had their own files its one place under its kind."""
        places = progress.get("places")
        if not isinstance(places, dict):
            places = {}
            kept = progress.get("place")
            if isinstance(kept, dict):
                at = int(kept.get("kind", 0))
                if 0 <= at < len(self.kinds):
                    places[self.kinds[at]] = kept
            progress["places"] = places
        return places

    def place_for(self, progress: dict, kind: str, kept):
        """Intention: the kind's own place (kept.place_of), or the start of its ladder — and its own rung and streak
        put back as the turn's (BUILD_LOG 1072)."""
        places = self.places(progress)
        KindLadder().put_back(progress, kind, self.kinds, places)
        if kind in places:
            return kept.place_of(places[kind])
        from projects.behemoth_eye.eye.errors.lesson_well import Place
        return Place(kind=self.kinds.index(kind), size=0, strength=0, frames=0, passed=[])

    def keep(self, progress: dict, place, kept) -> None:
        """Intention: the place written twice — as the one place (read as before) and under its kind."""
        row = kept.kept_of(place)
        KindLadder().file(progress, row)
        progress["place"] = row
        self.places(progress)[self.kinds[int(place.kind)]] = row


class KindLadder:
    """Intention (BUILD_LOG 1072; Andrew, 2026-10-29: each kind keeps its own place — "the ladder orders sizes and
    strengths WITHIN a kind"): a kind's size rung and pass streak, kept with its place and put back when it is chosen."""

    def put_back(self, progress: dict, kind: str, kinds, places: dict) -> None:
        """Intention: the chosen kind's own rung and streak made the turn's. A kind with none kept takes the one rung
        and streak from before only if they were its (the kind of the one place kept before); any other starts small."""
        mine = places.get(kind) if isinstance(places.get(kind), dict) else {}
        if "rung" in mine:
            progress["rung"], progress["streak"] = int(mine["rung"]), int(mine.get("streak", 0))
        elif self._owner(progress, kinds) != kind:
            progress["rung"], progress["streak"] = 0, 0

    @staticmethod
    def file(progress: dict, row: dict) -> None:
        """Intention: the turn's rung and streak filed in the kind's kept row, beside its place."""
        row["rung"], row["streak"] = int(progress.get("rung", 0) or 0), int(progress.get("streak", 0) or 0)

    @staticmethod
    def _owner(progress: dict, kinds) -> str | None:
        """Intention: the kind the one rung and streak belonged to — the kind of the one place kept last."""
        kept = progress.get("place")
        if not isinstance(kept, dict):
            return None
        at = int(kept.get("kind", -1))
        return kinds[at] if 0 <= at < len(kinds) else None
