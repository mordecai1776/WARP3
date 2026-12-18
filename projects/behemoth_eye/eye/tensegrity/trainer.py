# WARP3/projects/behemoth_eye/eye/tensegrity/trainer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tensegrity/trainer.py
#  Used by   : tensegrity/__init__.py, eye/eye.py, eye/warp_eye.py.
#  Uses      : tensegrity/{counts,influence,level,groups,field_map,
#              objective}.py; torch.
#  Description:
#    One round of tensegrity training on a small set. Everything it does is
#    written into one map of what each training does to the whole
#    (field_map.py), and every decision is made from that map:
#      1. checkpoint; measure every example's loss, and every watched
#         example's (never trained on);
#      2. singles — for each count in 1, 2, 3, 5, 10, 20 ...: train each
#         example that many times (real steps) from the checkpoint and put
#         its change on every example, and on every watched one, into the
#         map; stop when the pattern is clear and more trains no longer
#         help (or at the caller's limit);
#      3. groups — group sizes 2, 3, 5 ... ordered by the measured pull,
#         measured the same way; then the groups of the best grouping are
#         grouped again by the pull between them, level after level, until
#         two groups can no longer be made ("until it stops");
#      4. level training — each way of cutting the set (singles, each
#         grouping) is planned from the map, starting from every unit
#         together with each kind brought to one level; every amount the
#         plan picks that was never measured is measured, fresh from the
#         checkpoint, and it plans again, until its weights are filled from
#         measurements (the resolution it needs). Then it is tried for real
#         from the checkpoint, with plain training as the comparison. Every
#         result goes back into the map: what the map predicted, what
#         happened, and what training together did that training alone
#         did not;
#      5. level training tested for real: every example together, each kind
#         brought to one level, at 1, 2, 3, 5 ... trains, each fresh from
#         the checkpoint, until one more amount no longer gets closer to
#         the goal; then halfway amounts around the best, finer and finer,
#         until neither side is better;
#      6. the map, now corrected by those results, plans again for the way
#         of cutting that did best; the new plan is tried and put into the
#         map, and so on, until the corrected map has nothing better to
#         offer than what was already tried, or a re-planned plan tried
#         for real does not beat the best real result — "until it stops";
#      7. the best real result is kept (closest to the goal: every example
#         answered right, each kind counted equally; then the lowest loss),
#         or it stays as it was if nothing got closer.
#    The concept's last round (`prior`) carries in: the level amount its map
#    found best is tested first.
#    The round returns the map read back as knowledge (`analysis`): what
#    each example's training does to itself, to each kind, to the watched
#    examples, how it grows with more trains, and how far training together
#    differs from training alone.
#  User intention (Andrew, 2026-09-19): see claude/tensegrity_training.md —
#    "You need to map how things change and use that to see what each
#    training does the the whole that is the entire point."
# ============================================================================
"""One round of tensegrity training, driven by the map."""
from __future__ import annotations

import torch

from .counts import pattern
from .field_map import InfluenceMap
from .groups import cut, order_by_pull, unit_pull
from .influence import alike, clear, measure
from .level import balance, plan
from .objective import right, score, undecided
from .trainable import TrainingBudgetExpired


def _find_field(trainable, base, the_map: InfluenceMap, units: list, most: int) -> tuple:
    """Every unit measured at more and more trains, into the map, with the likeness trail.

    Intention: counts go up the pattern until the pattern of what pulls
    what is clear AND more trains no longer help: the best any unit does
    for the set at this count is no closer to the goal than at the count
    before. The caller's `most` is the only other end.
    """
    likeness, before, count, best_before = [], None, 0, None
    value = _value(the_map)
    for count in pattern():
        if most and count > most:
            break
        table, watched = measure(trainable, base, units, count)
        for u, unit in enumerate(units):
            the_map.record_unit(unit, count, table[u], watched[u])
        best_now = min(value(the_map.start + row) for row in table)
        per_train = table / count
        if before is not None:
            likeness.append(alike(per_train, before))
            if clear(likeness) and best_now >= best_before:
                break
        before, best_before = per_train, best_now
    return likeness, count


def _value(the_map: InfluenceMap):
    """Intention: the score of a set of losses, toward this set's goal."""
    return lambda losses: score(losses, the_map.kinds, the_map.point)


def _kinds_of(units: list, kinds: torch.Tensor) -> list:
    """Intention: each unit's kind — the kind most of its examples are."""
    return [int(torch.mode(kinds[torch.tensor(u)]).values) for u in units]


def _label(level: int, size: int) -> str:
    """Intention: how a way of cutting the set was made, in plain words."""
    return f"groups of {size}" if level == 1 else f"level {level}: groups of {size} groups"


class Tensegrity:
    """Runs rounds; `most` is the caller's own limit on trains per unit (0 for none but the pattern)."""

    def __init__(self, most: int = 0) -> None:
        """Intention: no limit but the pattern itself unless the caller sets one."""
        self.most = int(most)
        self.kept = None

    def _groups(self, trainable, base, the_map, singles: list, cuts: list) -> list:
        """Groups, then groups of groups, until it stops; each way of cutting is added to `cuts`.

        Intention: at each level every group size of the pattern is
        measured while it still makes at least two groups; the grouping
        whose plan the map rates best becomes the next level's units,
        ordered by the pull between them. The units shrink by at least half
        a level, so it always stops.
        """
        value = _value(the_map)
        tried, level, units = [], 1, singles
        rows = torch.stack([the_map.field(u)[min(the_map.field(u))] for u in singles])
        pull = unit_pull(rows, singles)
        while True:
            best = None
            order = order_by_pull(pull)
            for size in pattern():
                if size < 2:
                    continue
                if len(units) // size < 2:
                    break
                grouped = [sum((units[i] for i in g), []) for g in cut(order, size)]
                like, clear_at = _find_field(trainable, base, the_map, grouped, self.most)
                fields = [the_map.field(u) for u in grouped]
                _, _, predicted = plan(the_map.start, grouped, fields, the_map.predicted, value,
                                       _kinds_of(grouped, the_map.kinds))
                cuts.append({"by": _label(level, size), "units": grouped})
                tried.append({"level": level, "size": size, "clear_at": clear_at, "likeness": like})
                if best is None or predicted < best[1]:
                    best = (grouped, predicted)
            if best is None:
                return tried
            units = best[0]
            rows = torch.stack([the_map.field(u)[min(the_map.field(u))] for u in units])
            pull = unit_pull(rows, units)
            level += 1

    def _resolve(self, trainable, base, the_map, units: list) -> tuple:
        """A plan for one way of cutting the set, measured at the resolution it needs.

        Intention: the plan is made from the map; every amount it chose that
        was never measured for that unit (a part-count between two measured
        ones) is then measured, fresh from the checkpoint, into the map, and
        the plan is made again from what is now known — until every amount
        it chooses has been measured, or measuring more finely stops
        improving what the map says the plan will do. The weights are then
        filled from measurements, not guesses (Andrew: "do enough testing to
        get enough data to get a knowlage enough to fill the weights").
        """
        value = _value(the_map)
        kinds = _kinds_of(units, the_map.kinds)
        before, measured = None, 0
        while True:
            weights, _, predicted = plan(the_map.start, units, [the_map.field(u) for u in units],
                                         the_map.predicted, value, kinds)
            todo: dict = {}
            for unit, w in zip(units, weights):
                if w > 0 and float(w) not in the_map.field(unit):
                    todo.setdefault(float(w), []).append(unit)
            if not todo or (before is not None and not predicted < before):
                return weights, predicted, measured
            for amount, some in todo.items():
                table, watched = measure(trainable, base, some, amount)
                for u, unit in enumerate(some):
                    the_map.record_unit(unit, amount, table[u], watched[u])
                measured += len(some)
            before = predicted

    def _level(self, trainable, base, the_map, singles: list, prior: float = 0.0) -> list:
        """Level training tested for real, amount by amount, then at finer resolution.

        Intention: every example trained together, each kind brought to one
        level, at 1, 2, 3, 5, 10 ... trains — each amount trained fresh from
        the checkpoint and put into the map as it really came out, until
        one more amount no longer gets closer to the goal (or the caller's
        limit). Then around the best amount, the halfway amounts to its
        neighbours are tested too, and again around whichever is better,
        until neither side is better. Measured 2026-09-19: the map's sum of
        single trainings missed training all together by about 16 times
        the real change, so this move is measured, not added up.
        """
        share = balance(_kinds_of(singles, the_map.kinds))
        tried: dict = {}

        def test(amount: float) -> dict:
            if amount not in tried:
                tried[amount] = self._try(trainable, base, the_map, f"level training x{amount:g}",
                                          singles, [amount * b for b in share])
                tried[amount]["level_amount"] = float(amount)
            return tried[amount]

        best = None
        if prior > 0:
            # Intention: the last round's map found this amount best; it is
            # tested first, so the map carries from round to round.
            test(float(prior))
            best = float(prior)
        for count in pattern():
            if self.most and count > self.most:
                break
            got = test(float(count))
            if best is not None and not got["score"] < tried[best]["score"]:
                break
            best = float(count) if best is None or got["score"] < tried[best]["score"] else best
        while True:
            known = sorted([0.0] + list(tried))
            at = known.index(best)
            sides = [(known[at - 1] + best) / 2.0] if at > 0 else []
            sides += [(best + known[at + 1]) / 2.0] if at + 1 < len(known) else []
            better = [a for a in sides if a not in tried and a > 0 and test(a)["score"] < tried[best]["score"]]
            if not better:
                return [tried[a] for a in sorted(tried)]
            best = min(better, key=lambda a: tried[a]["score"])

    def _try(self, trainable, base, the_map, by: str, units: list, weights: list) -> dict:
        """Intention: one plan trained for real from the checkpoint, and its result put into the map."""
        trainable.restore(base)
        which, each = [], []
        for unit, w in zip(units, weights):
            which += unit
            each += [w] * len(unit)
        trainable.train(which, each)
        after, watched = trainable.losses(), trainable.watched_losses()
        trial = the_map.record_trial(by, units, weights, after - the_map.start,
                                     watched - the_map.watched_start)
        trial["score"] = _value(the_map)(after)
        if self.kept is None or trial["score"] < self.kept[0]:
            # Intention: only the best model so far is copied — one copy,
            # however many plans are tried.
            self.kept = (trial["score"], trainable.checkpoint())
        trainable.trials = getattr(trainable, "trials", 0) + 1
        return trial

    def run(self, trainable, prior: dict = None) -> dict:
        """Intention: a timed-out trial restores its starting model, never a half-tested candidate."""
        from .trainable import TrainingBudgetExpired
        self._base = None
        try:
            return self._run(trainable, prior)
        except TrainingBudgetExpired:
            if self._base is not None:
                trainable.restore(self._base)
            raise
        finally:
            self._base = None
            self.kept = None

    def _run(self, trainable, prior: dict = None) -> dict:
        """Intention: one round on the trainable's set; it ends trained by the best real result, and says what the map learned."""
        base = trainable.checkpoint()
        self._base = base
        self.kept = None
        start = trainable.losses()
        kinds = trainable.kinds()
        the_map = InfluenceMap(start, trainable.watched_losses(), kinds, trainable.watched_kinds(),
                               undecided(trainable.classes()))
        value = _value(the_map)
        n = len(trainable)
        singles = [[i] for i in range(n)]
        likeness, clear_at = _find_field(trainable, base, the_map, singles, self.most)
        pull = torch.stack([the_map.field(u)[min(the_map.field(u))] for u in singles])
        cuts = [{"by": "singles", "units": singles}]
        groups_tried = self._groups(trainable, base, the_map, singles, cuts)
        results = []
        resolved = 0
        refined = 0
        level_best = float((prior or {}).get("level_best", 0.0))
        try:
            for c in cuts:
                weights, _, measured = self._resolve(trainable, base, the_map, c["units"])
                resolved += measured
                if any(w > 0 for w in weights) and not the_map.tried(c["units"], weights):
                    results.append((c, self._try(trainable, base, the_map, c["by"], c["units"], weights)))
            results.append((cuts[0], self._try(trainable, base, the_map, "plain", singles, [1.0] * n)))
            level_tried = self._level(trainable, base, the_map, singles, float((prior or {}).get("level_best", 0.0)))
            results += [(cuts[0], t) for t in level_tried]
            level_best = min(level_tried, key=lambda t: t["score"])["level_amount"]
            refined = 0
            while True:
                best_cut, best = min(results, key=lambda r: r[1]["score"])
                units = best_cut["units"]
                weights, predicted, measured = self._resolve(trainable, base, the_map, units)
                resolved += measured
                if the_map.tried(units, weights) or not predicted < best["score"]:
                    break
                refined += 1
                got = self._try(trainable, base, the_map, f"{best_cut['by']}, re-planned from the map ({refined})",
                                units, weights)
                results.append((best_cut, got))
                if not got["score"] < best["score"]:
                    # Intention: the map promised better and the real training
                    # did not bear it out. What happened is now in the map; the
                    # round stops here rather than chase a promise the
                    # measurements do not keep.
                    break
        except TrainingBudgetExpired:
            if not results:
                raise
            level_best = float((prior or {}).get("level_best", 0.0))
        stayed = value(start)
        _, best = min(results, key=lambda r: r[1]["score"])
        if best["score"] < stayed:
            trainable.restore(self.kept[1])
            chosen, final = best["by"], trainable.losses()
        else:
            trainable.restore(base)
            chosen, final = "none — nothing got closer to the goal than staying as it was", start
        point = the_map.point
        knowledge = {"examples": n, "watched": int(the_map.watched_start.numel()),
                "start": [float(v) for v in start], "clear_at": clear_at, "likeness": likeness,
                "pull": [[float(v) for v in row] for row in pull], "groups": groups_tried,
                "plans": [{"by": t["by"], "weights": t["weights"], "score": list(t["score"]),
                           "predicted": list(value(start + t["predicted"])),
                           "right": right(start + t["actual"], kinds, point)}
                          for _, t in results],
                "re_planned": refined, "resolved": resolved, "level_best": level_best,
                "map": the_map.analysis(),
                "chosen": chosen, "goal_before": stayed[0], "goal_after": value(final)[0],
                "loss_before": stayed[1], "loss_after": value(final)[1],
                "right_before": right(start, kinds, point), "right_after": right(final, kinds, point),
                "final": [float(v) for v in final]}
        self.kept = None
        return knowledge
