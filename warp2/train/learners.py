# WARP3/warp2/train/learners.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/learners.py
#  Used by   : warp2/work/loop.py (_training_turn — which model this round
#              trains), warp2/train/tests/test_learners.py,
#              warp2/wise_men/judges.py (is_learner — the one rule for who is
#              a learner).
#  Uses      : warp2/models/roster.py (read — entries marked "learner"),
#              warp2/train/runner.py (DEFAULT_BASE), warp2/train/finetune.py
#              (LoRATrainer._find_model_path — whether the weights are here),
#              warp2/train/lora.py (_safe_name), the store it is given.
#  Description:
#    The models that train. The default base (qwen3-1.7b) always does; any
#    roster entry marked `"learner": true` does too, when its weights are on
#    this machine. They take turns: each round goes to the learner that has
#    waited longest and has not yet trained on exactly this corpus. Each
#    learner other than the default keeps its own skill key
#    (gate_compliance__<model>), so its rounds, carry and readiness never mix
#    with another's; the held-out split is by artifact, so every learner is
#    judged on the same held-out jobs.
#  User intention (Andrew, 2026-10-08): "go ahead" on making one more model
#    trainable, so 3 wise men and the training check have two learners to
#    compare, with the rest as fixed legacy judges.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.util import now_iso


def is_learner(name: str, entry: dict | None) -> bool:
    """Whether this model is one that training trains: the default base, or a roster entry marked `"learner": true`.

    Intention (2026-10-09, fix 6.2, check E2): ONE RULE FOR WHO IS A LEARNER.
    The 3 wise men counted every `trainable` model as a learner, while
    training trains only these; a model counted as a learner that never
    trains had its vote weighed by a trust that nothing it learned could move.
    """
    from warp2.train.runner import DEFAULT_BASE, same_model
    # Intention: the default base by any spelling of its name (the roster
    # writes "qwen3:1.7b", the trainer "qwen3-1.7b"; runner.same_model).
    return same_model(name, DEFAULT_BASE) or bool((entry or {}).get("learner"))


class Learners:
    """Which models train, and whose turn it is."""

    def __init__(self, root, state_dir, store, roster=None) -> None:
        """Intention: the roster says who is marked; the store remembers turns and what each trained on."""
        from warp2.models.roster import read
        self.root, self.state_dir, self.store = Path(root), Path(state_dir), store
        self.roster = list(roster) if roster is not None else read(self.root)

    def names(self) -> list:
        """Intention: the default base first, then every roster entry marked a learner."""
        from warp2.train.runner import DEFAULT_BASE, same_model
        # Intention: the default base once, by any spelling of its name.
        marked = [str(e.get("name")) for e in self.roster
                  if isinstance(e, dict) and is_learner(str(e.get("name")), e)
                  and not same_model(e.get("name"), DEFAULT_BASE)]
        return [DEFAULT_BASE] + sorted(set(marked))

    def has_weights(self, name: str) -> bool:
        """Intention: a learner trains only when its weights are on this machine."""
        from warp2.train.finetune import LoRATrainer
        return LoRATrainer(self.state_dir, name)._find_model_path() is not None

    @staticmethod
    def skill_for(base: str, skill: str) -> str:
        """Intention: the default base keeps the skill's own name; any other learner gets its own key."""
        from warp2.train.lora import _safe_name
        from warp2.train.runner import DEFAULT_BASE
        return skill if base == DEFAULT_BASE else f"{skill}__{_safe_name(base)}"

    def _value(self, key: str, attr: str) -> str:
        """Intention: one remembered value, or ""."""
        rows = self.store.current(subject=f"training:{key}", attr=attr)
        return str(rows[0]["value"] or "") if rows else ""

    def next(self, skill: str, signature: str) -> tuple:
        """(base, skill key) for this round, or ("", "") when every learner already trained on this corpus.

        Intention: longest waiting first; one never given a turn goes before
        any that has had one.
        """
        ready = [n for n in self.names() if self.has_weights(n)]
        waiting = [n for n in ready if self._value(self.skill_for(n, skill), "attempted_examples") != signature]
        if not waiting:
            return "", ""
        base = min(waiting, key=lambda n: (self._value(self.skill_for(n, skill), "last_turn"), n))
        return base, self.skill_for(base, skill)

    def took_turn(self, key: str, signature: str) -> None:
        """Intention: this learner trained on this corpus, now."""
        self.store.assert_fact(f"training:{key}", "has", attr="attempted_examples", value=signature)
        self.store.assert_fact(f"training:{key}", "has", attr="last_turn", value=now_iso())
