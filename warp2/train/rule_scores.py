# WARP3/warp2/train/rule_scores.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/rule_scores.py
#  Used by   : warp2/work/truth.py (the level a unit is set down at),
#              warp2/work/reopen.py (has any model risen past it),
#              warp2/train/tests/test_code_front.py.
#  Uses      : warp2/train/outputs.py (the gate's grade of every write a model
#              made: passed, and the faults named), warp2/train/code_front.py,
#              warp2/work/side/progress.py (smoothed).
#  Description:
#    HOW GOOD EACH MODEL IS AT EACH OF THE GATE'S RULES, read from the record
#    of its writes. A write the gate took is 0 error on every rule; a write
#    it refused is 1 on each rule its complaint named and 0 on the rest (the
#    gate names every rule a write breaks). Smoothed the record's way, in
#    order. From that: a model's level on a set of rules (1 - its mean
#    error), the best level any model has on them, and each model's worst
#    rule by worst times front (what it should practise first).
#  User intention (Andrew, 2026-10-29): the hybrid — a unit set down as
#    learned from comes back "only when a model's score on that kind rises",
#    and the gate's rules are the front for code, simplest first.
# ============================================================================
"""Each model's error on each of the gate's rules, from the gate's grades of its writes."""
from __future__ import annotations

from warp2.train.code_front import RULE_ORDER, code_front, rules_of
from warp2.train.worst_first import Candidate, WorstFirst


class RuleScores:
    """Intention: per model, per rule, the smoothed error; read once from the outputs record."""

    def __init__(self, outputs) -> None:
        """Intention: keep the outputs record; nothing is read until a score is asked for."""
        self.outputs = outputs
        self._errors: dict | None = None

    def _read(self) -> None:
        """Intention: read the gate's grades once: per model, per rule, a refused write is 1 on each rule it names and 0 on the rest, a taken write 0 on every rule, smoothed."""
        from warp2.train.outputs import GRADED, KEPT
        from warp2.work.side.progress import smoothed
        if self._errors is not None:
            return
        rows = self.outputs.rows() if self.outputs is not None else []
        model_of = {str(r.get("id")): str(r.get("model") or "") for r in rows if r.get("e") == KEPT}
        errors = {}
        for row in rows:
            if row.get("e") != GRADED or str(row.get("how") or "") != "gate":
                continue
            model = model_of.get(str(row.get("id")), "")
            if not model or "passed" not in row:
                continue
            failed = set(rules_of("\n".join(row.get("faults") or []))) if not row.get("passed") else set()
            mine = errors.setdefault(model, {})
            for rule in RULE_ORDER:
                mine[rule] = smoothed(mine.get(rule), 1.0 if rule in failed else 0.0)
        self._errors = errors

    def models(self) -> list:
        """Intention: the models the gate has graded, by name."""
        self._read()
        return sorted(self._errors)

    def error(self, model: str, rule: str) -> float | None:
        """Intention: a model's smoothed error on one rule; None when it was never graded."""
        self._read()
        return self._errors.get(str(model), {}).get(str(rule))

    def level(self, model: str, rules) -> float | None:
        """Intention: 1 - the mean error over these rules; None when none of them was ever graded for this model."""
        known = [self.error(model, r) for r in rules]
        known = [e for e in known if e is not None]
        if not known:
            return None
        return max(0.0, min(1.0, 1.0 - sum(known) / len(known)))

    def best_level(self, rules) -> tuple:
        """Intention: (model, level) of the model best at these rules; (None, None) when no model was graded."""
        best = (None, None)
        for model in self.models():
            level = self.level(model, rules)
            if level is not None and (best[1] is None or level > best[1]):
                best = (model, level)
        return best

    def worst_rule(self, model: str) -> str | None:
        """Intention: the rule this model should practise first — worst times front (never graded = as bad as it gets)."""
        self._read()
        pool = [Candidate(rule, self.error(model, rule), float("inf")) for rule in RULE_ORDER]
        return WorstFirst(code_front()).pick(pool)
