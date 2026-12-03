# WARP3/projects/pop_growth_lab/lab/concept_world.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/concept_world.py
#  Used by   : lab/plug_run.py, lab/divide.py, lab/divide_run.py, lab/merge.py, lab/merge_run.py, lab/forms.py,
#              lab/forms_run.py, tests.
#  Uses      : lab/modalities.py (ConceptRung: a rule as a concept the Eye's concept pair learns from text,
#              pictures, sound and 3-D down the Eye's own road), lab/tasks.py (Task); behemoth_eye/eye/space.py
#              (names_vector, SPACE_WIDTH), eye/node_tags.py (loud_rows), pairs/node_reading.py (node_outputs); torch.
#  Description:
#    A SMALL WORLD OF CONCEPTS MADE OF CONCEPTS, AND ONE CONCEPT GOING INTO ANOTHER THE EYE'S WAY.
#    THE WORLD: every concept is a rule on the same two hidden numbers, and each says which lower concepts it
#    is truly made of - so what the lab divides out or plugs in can be checked against the truth:
#      lower  - a_high, b_high, a_mid (one line or one band each);
#      middle - corner (a_high and b_high), crossed (a_high the same as b_high), band_and_b (a_mid and b_high);
#      upper  - corner_or_band (corner, or band_and_b).
#    Every concept is a concept pair, taught from all four modalities together (lab/modalities.py).
#    THE PLUG: in the Eye a pair that fires on a place puts its name there as a tag at its strength, and its
#    loud nodes there as node tags ("name#L0N3" at the node's output); every pair reading that place then reads
#    those through the half of its input kept for tags (eye/concept_cycle.py, eye/tags.py, eye/node_tags.py).
#    Learned.tags_for does the same for the lab: where the lower concept fires (strength above nought, the Eye's
#    own fire point) its name and its loud nodes go into the tag half, by the Eye's own names_vector and
#    loud_rows. Plugged is a concept whose rows carry its lower concepts' tags. Nothing's input width changes.
#    SAID PLAINLY: a lower concept's strength here is its "is" network's own (is less is-not); the Eye also
#    weighs in the pair's inverse network. A piece is one whole look, so a tag counts in full.
#  User intention (Andrew, 2026-11-27 20:11): "the eye should have ALL concepts as concept pairs and have concepts
#    that feed into it ... The point is to have concepts use other concepts in order to work to take load off of
#    their concept pair." 20:23: "They should go in the same way the eye puts in the networks into each other."
# ============================================================================
"""Layered concepts with known parts, and a lower concept put into a higher one as the Eye's tags do."""
from __future__ import annotations

import torch

from .modalities import ConceptRung
from .tasks import Task

WIDTH = 8   # fault: ok how wide the made-up numbers are; every rule reads the first two


def _a_high(x):
    return (x[:, 0] > 0).long()


def _b_high(x):
    return (x[:, 1] > 0).long()


def _a_mid(x):
    return (x[:, 0].abs() < x[:, 0].abs().median()).long()


def _corner(x):
    return (_a_high(x) & _b_high(x)).long()


def _crossed(x):
    return (_a_high(x) == _b_high(x)).long()


def _band_and_b(x):
    return (_a_mid(x) & _b_high(x)).long()


def _corner_or_band(x):
    return (_corner(x) | _band_and_b(x)).long()


# Intention: each concept - its rule, and the lower concepts it is truly made of (none: it is a lowest one).
WORLD = {"a_high": (_a_high, ()), "b_high": (_b_high, ()), "a_mid": (_a_mid, ()),
         "corner": (_corner, ("a_high", "b_high")), "crossed": (_crossed, ("a_high", "b_high")),
         "band_and_b": (_band_and_b, ("a_mid", "b_high")),
         "corner_or_band": (_corner_or_band, ("corner", "band_and_b"))}


def levels() -> list:
    """Intention: the world's concepts in the order they can be taught - a concept after everything it is made of."""
    done, order = set(), []
    while len(order) < len(WORLD):
        for name, (_rule, parts) in WORLD.items():
            if name not in done and all(part in done for part in parts):
                done.add(name)
                order.append(name)
    return order


def concept(name: str, pool: int | None = None, mix: dict | None = None) -> ConceptRung:
    """Intention: a world concept alone - nothing plugged into it; `mix` is how much it is met in each modality."""
    rung = Task(name, WIDTH, 2, WORLD[name][0])
    return ConceptRung(rung, mix=mix) if pool is None else ConceptRung(rung, pool=pool, mix=mix)


class Learned:
    """Intention: a concept that has been taught - its name, the task it was taught on, and its network - able to
    say, for the rows it reads, what it would put on the place as the Eye's tags."""

    def __init__(self, name: str, task, net, opposite: bool = False) -> None:
        """Intention: hold the three. `opposite`: this name is answered by a network taught the opposite concept
        (two concepts merged into one pair, lab/merge.py) - it fires where that network says "is not"."""
        self.name, self.task, self.net, self.opposite = str(name), task, net, bool(opposite)

    def rows_like(self, rows: torch.Tensor, seed: int, shown: bool, asker) -> torch.Tensor:
        """Intention: the rows this concept reads for the asker's pieces - the asker's own places (the same
        pieces by the same road), with the tag half as THIS concept's own lower concepts would fill it for them."""
        from behemoth_eye.eye.space import SPACE_WIDTH
        mine = rows.clone()
        mine[:, -SPACE_WIDTH:] = 0.0
        for lower in getattr(self.task, "lowers", []):
            mine[:, -SPACE_WIDTH:] += lower.tags_for(lower.rows_like(mine, seed, shown, asker))
        return mine

    def tags_for(self, rows: torch.Tensor) -> torch.Tensor:
        """Intention: for each row, the tag half this concept adds - its name at its strength and its loud nodes
        at their outputs, only where it fires (strength above nought); nought elsewhere."""
        from behemoth_eye.eye.node_tags import loud_rows
        from behemoth_eye.eye.space import SPACE_WIDTH, names_vector
        from behemoth_eye.pairs.node_reading import node_outputs
        model = self.net.model
        was = model.training
        model.train(False)
        try:
            with torch.no_grad():
                given = rows.to(self.net.device).float()
                _features, outputs, logits = node_outputs(model, given)
                chance = torch.softmax(logits.float(), dim=1)
                strength = (chance[:, 0] - chance[:, 1]).cpu()            # is less is-not, -1..1
                strength = -strength if self.opposite else strength       # an opposite name: is-not less is
                nodes = loud_rows(outputs, model)
        finally:
            model.train(was)
        out = torch.zeros(rows.shape[0], SPACE_WIDTH)
        for row in range(rows.shape[0]):
            if float(strength[row]) > 0.0:                                # the Eye's own fire point
                said = {self.name: float(strength[row])}
                said.update({f"{self.name}#L{level}N{index}": value for level, index, value in nodes[row]})
                out[row] = names_vector(said)
        return out


class Plugged(ConceptRung):
    """Intention: a concept whose rows carry the tags of the lower concepts plugged into it - the same pieces, the
    same road, the tag half filled as the Eye's cascade would have filled it."""

    def __init__(self, rung, lowers: list, pool: int | None = None, mix: dict | None = None) -> None:
        """Intention: the concept's own rule, and the taught lower concepts (each a Learned) feeding it; `mix` is
        how much this concept is met in each modality (a lower concept may have been taught in another mix)."""
        if pool is None:
            super().__init__(rung, mix=mix)
        else:
            super().__init__(rung, pool=pool, mix=mix)
        self.lowers, self._with_tags = list(lowers), {}
        base, at, turn = self.name.partition("@")
        self.name = f"{base}+{'+'.join(lower.name for lower in self.lowers)}{at}{turn}"

    def pieces(self, seed: int, shown: bool) -> tuple:
        """Intention: the concept's own pieces with each lower concept's tags added into the tag half; a lower
        concept reads its own rows of the same pieces (which carry what was plugged into IT)."""
        from behemoth_eye.eye.space import SPACE_WIDTH
        key = (int(seed), bool(shown))
        if key not in self._with_tags:
            inputs, spread, names = super().pieces(seed, shown)
            inputs = inputs.clone()
            for lower in self.lowers:
                # the lower concept reads THIS concept's pieces (they may come by modalities in another mix than
                # the one it was taught in), with what was plugged into it filled in the same way
                inputs[:, -SPACE_WIDTH:] += lower.tags_for(lower.rows_like(inputs, seed, shown, self))
            self._with_tags[key] = (inputs, spread, names)
        return self._with_tags[key]


def plugged(name: str, lowers: list, pool: int | None = None, mix: dict | None = None) -> Plugged:
    """Intention: a world concept with these taught lower concepts plugged in."""
    return Plugged(Task(name, WIDTH, 2, WORLD[name][0]), lowers, pool, mix)
