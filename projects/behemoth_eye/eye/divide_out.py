# WARP3/projects/behemoth_eye/eye/divide_out.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/divide_out.py
#  Used by   : projects/behemoth_eye/eye/growing.py (grow - the first step of every growth round),
#              projects/behemoth_eye/eye/lesson_look.py (LessonLook - the rows of each labelled look kept here),
#              projects/behemoth_eye/eye/tests/test_a_base_concept_is_divided_out_of_a_concept.py.
#  Uses      : projects/behemoth_eye/pairs/node_reading.py (node_outputs, active), projects/behemoth_eye/eye/
#              step_room.py (machine_free, SHARE), projects/behemoth_eye/eye/eye.py (Eye.lesson, Eye._new_hidden,
#              Eye.prerequisites, Eye.growth); torch, math.
#  Description:
#    BASE CONCEPTS FOUND INSIDE A CONCEPT. Brought into the Eye from the lab (projects/pop_growth_lab/lab/divide.py,
#    where it was worked out and tested): a concept's network grows nodes as it learns, and a node can take up a
#    job that is a smaller concept of its own - a part of the concept, not the concept. Here, after a turn's looks:
#      LessonRows - the rows of each look a label was on are kept on the Eye for the turn (CPU, half size, only
#                   while they fit a share of the free memory), with which label they were;
#      PartScore  - how much a node's yes/no looks like a PART of the concept: one side of it pure, the other
#                   mixed (the lab's measure, unchanged);
#      PartNode   - the active node of the concept's own network whose yes/no on the turn's rows scores best;
#      DivideOut  - that node's yes/no made a hidden concept of the Eye the Eye's own way (Eye._new_hidden: a hidden
#                   pair that already fires on those rows is taught them instead of a new one being made), linked
#                   as a part of the concept (prerequisites), with a growth receipt. From then on it is a concept
#                   like the others: looked for in every look, merged or dropped by the growth round when it proves
#                   the same as another or never fires.
#    The rows kept are let go when the round takes them, so nothing is carried to the next turn.
#  User intention (Andrew, 2026-11-27 18:12): "The eye will treat that as a reason to remake the concept and devide
#    it out into a hidden concept pair"; (20:23): "It becomes something that can be tried everywhere, and is
#    treated like the ones in the eye". (2026-12-05 13:53): "it should also have a system to find more base
#    concepts of things and all the funtions of mergeing and droping that it had before". BUILD_LOG 2697.
# ============================================================================
"""A node that took up a part of a concept's job, divided out as a hidden concept and linked under it."""
from __future__ import annotations

import math

import torch


class LessonRows:
    """Intention: the rows of the turn's labelled looks, kept on the Eye until a growth round takes them."""

    ATTR = "turn_lesson_rows"
    # Intention (BUILD_LOG 2945): beside each look's rows, the state its activation node is asked on (eye/node_fit.py).
    STATES = "turn_lesson_states"

    @classmethod
    def keep(cls, eye, task: str, name: str, taken) -> bool:
        """Intention: a look's rows kept under its lesson (`task`) and its label (`name`), half size on the CPU -
        only while what is kept stays within the step's share of the free memory. Whether they were kept."""
        from .step_room import SHARE, machine_free
        held = getattr(eye, cls.ATTR, None)
        if held is None:
            held = {}
            setattr(eye, cls.ATTR, held)
        read = eye.lesson(taken)
        rows = read["inputs"].detach().to("cpu", torch.float16)
        size = sum(int(r.numel()) * r.element_size() for lesson in held.values() for _n, r in lesson)
        if size + int(rows.numel()) * rows.element_size() > SHARE * machine_free():
            return False
        held.setdefault(str(task), []).append((str(name), rows))
        # Intention (BUILD_LOG 2945): the state the label's activation node is asked on, from the same reading, kept
        # beside the rows - so the node is fitted on the very pieces its pair is (eye/node_fit.py). A reading with
        # no state (a stand-in Eye's) keeps none.
        if read.get("state") is not None:
            cls.keep_state(eye, task, name, read["state"])
        return True

    @classmethod
    def keep_state(cls, eye, task: str, name: str, state) -> None:
        """Intention (BUILD_LOG 2945): a look's state kept under its lesson and its label - one small row for a piece,
        held as long as the rows are."""
        held = getattr(eye, cls.STATES, None)
        if held is None:
            held = {}
            setattr(eye, cls.STATES, held)
        held.setdefault(str(task), []).append((str(name), state.detach().to("cpu", torch.float32)))

    @classmethod
    def states(cls, eye, task: str) -> list:
        """Intention: this lesson's kept states ([(label, state)]), none when nothing is kept."""
        return list((getattr(eye, cls.STATES, None) or {}).get(str(task)) or [])

    @classmethod
    def take(cls, eye) -> dict:
        """Intention: every lesson's kept rows ({task: [(label, rows)]}), let go from the Eye as they are taken -
        and the states kept beside them let go with them."""
        held = getattr(eye, cls.ATTR, None) or {}
        setattr(eye, cls.ATTR, {})
        setattr(eye, cls.STATES, {})
        return held


class PartScore:
    """Intention: how much a node's yes/no looks like a part of a concept (the lab's measure, lab/divide.py)."""

    @staticmethod
    def of(said: torch.Tensor, is_it: torch.Tensor) -> float:
        """Intention: a part of "A and B" is certain one way only - where A is not, the concept is not (that side is
        pure), and where A is, it may or may not be (that side is mixed). So: how much surer the purer side is
        than knowing nothing of the node, times how mixed the other side is in bits. 0 when the node says the same
        of every row, and 0 when it is certain both ways (then it IS the concept, or its opposite)."""
        said, is_it = said.bool(), is_it.bool()
        sides = []
        for side in (said, ~said):
            count = int(side.sum())
            if count == 0:
                return 0.0
            share = float(is_it[side].float().mean())
            mixed = 0.0 if share in (0.0, 1.0) else -(share * math.log2(share) + (1 - share) * math.log2(1 - share))
            sides.append((max(share, 1 - share), mixed))
        whole = float(is_it.float().mean())
        usual = max(whole, 1 - whole)
        if usual >= 1.0:
            return 0.0
        (pure_a, mixed_a), (pure_b, mixed_b) = sides
        return max(PartScore.surer(pure_a, usual) * mixed_b, PartScore.surer(pure_b, usual) * mixed_a)

    @staticmethod
    def surer(pure: float, usual: float) -> float:
        """Intention: 0 when no surer than knowing nothing, 1 when certain."""
        return max(pure - usual, 0.0) / (1 - usual)


class PartNode:
    """Intention: the active node of a concept's own network whose yes/no looks most like a part of it."""

    @staticmethod
    def find(concept, rows: torch.Tensor, is_it: torch.Tensor) -> tuple:
        """Intention: ((level, index), score, its yes/no on each row) - (None, 0.0, None) when no node is a part."""
        from ..pairs.node_reading import active, node_outputs
        net = concept.pair.normal
        model = net.model
        was = model.training
        model.train(False)
        try:
            outputs = node_outputs(model, concept.seen(rows.float()).to(net.device))[1]
        finally:
            model.train(was)
        best, score, says = None, 0.0, None
        for level in range(int(model.max_levels)):
            for index in active(model, level):
                said = outputs[level][:, index].float().cpu() > 0
                value = PartScore.of(said, is_it)
                if value > score:
                    best, score, says = (level, index), value, said
        return best, score, says


class NoRun:
    """Intention: what _new_hidden reads of a look's run when there was no single look - no first state to
    activate on (the activation is taught on the next look that fires it)."""

    first_state = None


class DivideOut:
    """Intention: each concept taught this turn searched for a node that is a part of it; that part made a hidden
    concept of the Eye and linked under the concept."""

    def __init__(self, eye) -> None:
        """Intention: the Eye whose concepts are searched."""
        self.eye = eye

    def run(self, expired=lambda: False) -> list:
        """Intention: the turn's kept rows taken; for each label with rows of its own and rows of others in the same
        lesson, its part divided out when one is found. The receipts, one a concept searched."""
        said = []
        for task, kept in LessonRows.take(self.eye).items():
            for name in sorted({n for n, _r in kept}):
                if expired():
                    return said
                said.append(self.one(name, kept))
        return said

    def one(self, name: str, kept: list) -> dict:
        """Intention: one concept searched on its rows (is) and its fellows' rows (is not)."""
        eye = self.eye
        concept = eye.concepts.pairs.get(eye.named(name))
        mine = [r for n, r in kept if n == name]
        others = [r for n, r in kept if n != name]
        if concept is None or not mine or not others:
            return {"concept": name, "divided": None, "why": "no rows of its own, or none of others, this turn"}
        rows = torch.cat([r.float() for r in mine + others])
        is_it = torch.tensor([True] * sum(len(r) for r in mine) + [False] * sum(len(r) for r in others))
        node, score, says = PartNode.find(concept, rows, is_it)
        if node is None:
            return {"concept": name, "divided": None, "why": "no node of it is a part of it"}
        device = concept.pair.normal.device
        members, rest = rows[says].to(device), rows[~says].to(device)
        why = f"divided out of {concept.name}: node {node[0]}.{node[1]} is a part of it (part score {score:.3g})"
        made = eye._new_hidden([concept.name], (), members, rest, NoRun(), why)
        part = made or self._firing(members)
        if part:
            eye.prerequisites.link(concept.name, [part])
        return {"concept": concept.name, "divided": part or None, "new": bool(made), "node": list(node),
                "score": round(score, 4)}

    def _firing(self, members: torch.Tensor) -> str:
        """Intention: the hidden concept that already fires on these rows (the one _new_hidden taught instead of
        making a new one); "" when none does."""
        point = self.eye.settings["fire_point"]
        for known in [p for p in self.eye.concepts.pairs.values() if p.kind == "hidden"]:
            if float(known.strength(members, aside=False).mean()) > point:
                return known.name
        return ""
