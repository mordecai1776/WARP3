# WARP2/projects/behemoth_eye/eye/tasks.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tasks.py
#  Used by   : eye/eye.py (Eye.tasks), eye/warp_eye.py (EyePart — each part is
#              a task: made, read and taught through here), eye/keeping.py,
#              eye/hierarchy/summary.py (each task for the window),
#              eye/tests/test_tokens_and_tasks.py.
#  Uses      : eye/actions.py (ActionPair, ACTION_INPUT), eye/activation.py
#              (REST), eye/space.py (names_vector), pairs/pop_pair.py; torch;
#              (stdlib) math.
#  Description:
#    THE SMALLER ONES: A CONCEPT THING AND AN ACTION THING. The master is the
#    concept side, then the master network, then the action side. Each
#    smaller one — each part of the WARP's Eye, a task such as decide,
#    worth, judge or blocks — is just the two things, with no master between:
#      * its concept thing: its own concepts, read on the piece (with its
#        group, Eye.readings), and the concept of the task itself
#        ("task: <part>") — taught that this task's pieces are it and other
#        tasks' pieces are not; everything the task uses is kept under it
#        (`used`);
#      * its action thing: an action pair of its own that chooses among the
#        task's classes from what its concepts answered (the answers as one
#        place in the shared space), taught by what the WARP did.
#    PROVEN BEFORE IT ANSWERS: each time the task is taught, both are asked
#    first — the concepts' strongest class and the action thing's choice —
#    and each is counted right or wrong. The task answers with its action
#    thing only once that is surely right more often than its concepts are
#    (its rate less one standard error above theirs); until then its
#    concepts answer, as they always have.
#  User intention (Andrew, 2026-09-26): "the master should be the concept
#    thing then master network then action thing then the smaller ones
#    should be just the concept thing and the action thing." He chose: each
#    part's action thing is its own choice. "It should try to spawn new
#    concepts from the tokens they see ... to all be under the concept of
#    that task." "the action side should have all of the functions as the
#    concept side".
# ============================================================================
"""Each task: a concept thing and an action thing, the action thing answering once it is proven."""
from __future__ import annotations

import math

import torch

from .actions import ACTION_INPUT, ActionPair
from .activation import REST
from .space import SPACE_WIDTH, names_vector

# Intention: how a task's own concept is named.
TASK = "task: {}"


def concept_of(part: str) -> str:
    """Intention: the name of the concept of one task."""
    return TASK.format(part)


class Tasks:
    """Every task's concept, action thing, what it uses, and how each side has done."""

    def __init__(self, device: str = "") -> None:
        """Intention: no tasks until a part is made."""
        self.device = str(device)
        self.actions: dict = {}
        self.used: dict = {}
        self.record: dict = {}
        self.last_rows: dict = {}

    def ensure(self, eye, part: str, classes: list) -> None:
        """Intention: the task's own concept and its action thing, made the first time and widened when it gains classes."""
        name = concept_of(part)
        if name not in eye.concepts.pairs:
            eye.define(name, f"the WARP's task {part}: every piece it is given", "the WARP")
        wanted = [str(c) for c in classes if str(c) != REST]
        if not wanted:
            return
        action = self.actions.get(part)
        if action is None:
            from ..pairs.fronts import VECTOR
            from ..pairs.pop_pair import PopPair
            pair = PopPair(f"task action:{part}", [REST] + wanted, VECTOR, eye.device, width=ACTION_INPUT)
            self.actions[part] = ActionPair(concept_of(part), wanted, pair)
        else:
            action.pair.widen(wanted)
            action.choices = [c for c in action.pair.classes if c != REST]

    @staticmethod
    def state(strengths: dict) -> torch.Tensor:
        """Intention: what the action thing reads — the concepts' answers as one place in the shared space, and no steps taken yet."""
        return torch.cat([names_vector({n: float(v) for n, v in strengths.items()}), torch.zeros(SPACE_WIDTH)])

    def choose(self, part: str, strengths: dict) -> tuple:
        """Intention: the action thing's choice among the task's classes and how strongly — (REST, 0) with none made yet."""
        action = self.actions.get(part)
        if action is None:
            return REST, 0.0
        return action.choose(self.state(strengths).to(action.pair.normal.device))

    def note(self, part: str, names) -> None:
        """Intention: names the task used, counted — what sits under the task's concept."""
        mine = self.used.setdefault(part, {})
        for name in names:
            mine[str(name)] = mine.get(str(name), 0) + 1

    def teach(self, eye, part: str, strengths: dict, label: str, rows: torch.Tensor) -> None:
        """One taught example: both sides asked and counted first, then the action thing and the task's concept taught.

        Intention: the task's concept learns this piece as what it is and
        the last pieces of the other tasks as what it is not.
        """
        action = self.actions.get(part)
        if action is None or label not in action.choices:
            return
        prefix = f"{part}: "
        best = max(strengths, key=strengths.get) if strengths else ""
        by_concepts = best[len(prefix):] if best.startswith(prefix) else best
        by_action, _ = self.choose(part, strengths)
        seen = self.record.setdefault(part, {"times": 0, "concepts": 0, "action": 0})
        seen["times"] += 1
        seen["concepts"] += int(by_concepts == label)
        seen["action"] += int(by_action == label)
        action.learn(self.state(strengths).to(action.pair.normal.device).reshape(1, -1), [label])
        if rows is None or len(rows) == 0:
            return
        others = [r for p, r in self.last_rows.items() if p != part]
        inputs = torch.cat([rows] + [o.to(rows.device) for o in others]) if others else rows
        labels = [True] * len(rows) + [False] * sum(len(o) for o in others)
        eye.teach_rows(concept_of(part), inputs, labels)
        self.last_rows[part] = rows.detach()

    def proven(self, part: str) -> bool:
        """Intention: the action thing surely right more often than the task's concepts — its rate less one standard error above theirs."""
        seen = self.record.get(part)
        if not seen or seen["times"] < 2:
            return False
        n = seen["times"]
        rate = seen["action"] / n
        error = math.sqrt(max(rate * (1.0 - rate), 1.0 / n) / n)
        return rate - error > seen["concepts"] / n

    def kept(self) -> dict:
        """Intention: every task as plain data (rows are the Eye's reading, not kept)."""
        return {"actions": {p: {"choices": list(a.choices), "pair": a.pair.kept()} for p, a in self.actions.items()},
                "used": {p: dict(u) for p, u in self.used.items()},
                "record": {p: dict(r) for p, r in self.record.items()}}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "Tasks":
        """Intention: back as kept; an Eye saved before it had tasks starts with none."""
        from ..pairs.pop_pair import PopPair
        out = cls(device)
        kept = kept or {}
        for part, a in (kept.get("actions") or {}).items():
            out.actions[part] = ActionPair(concept_of(part), list(a["choices"]), PopPair.restore(a["pair"], device))
        out.used = {p: dict(u) for p, u in (kept.get("used") or {}).items()}
        out.record = {p: dict(r) for p, r in (kept.get("record") or {}).items()}
        return out
