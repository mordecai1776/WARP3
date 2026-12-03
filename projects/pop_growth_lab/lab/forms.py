# WARP3/projects/pop_growth_lab/lab/forms.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/forms.py
#  Used by   : lab/subgroups.py, lab/forms_run.py, tests.
#  Uses      : lab/modalities.py (ConceptRung), lab/tasks.py (Task), lab/concept_world.py (WIDTH), lab/merge.py
#              (said, UPPER_QUARTER); torch.
#  Description:
#    A CONCEPT THAT COMES IN SEVERAL FORMS, MET IN A MISLEADING ORDER. The concept is "any of its forms"; each
#    form is a region of the same two hidden numbers, with a name a person would use for it:
#      corner     - both numbers high (a quarter of all pieces);
#      low_band   - the first number near the middle, the second low (a quarter);
#      far_corner - both numbers well low (one piece in sixteen: the rare form).
#    `meet` says which forms have been met so far. Pieces of a form not yet met are WITHHELD from the teaching -
#    not shown at all, as data not yet seen is (they are not called "is not"). The pieces never shown always
#    hold every form: the measure is the whole true concept, so it shows what a small early sample misses.
#  User intention (Andrew, 2026-11-27 20:11): "There are a lot of real world things that look different in small
#    groups but change and it becomes clear that the usual form is different and there are times when there will
#    be several subgroups and we just see one."
# ============================================================================
"""A concept of several named forms, whose forms arrive over time."""
from __future__ import annotations

import torch

from .concept_world import WIDTH
from .merge import UPPER_QUARTER, said
from .modalities import ConceptRung
from .tasks import Task

# Intention: each form by the name a person would use, and where it lies. No two overlap.
FORMS = {"corner": lambda x: (x[:, 0] > 0) & (x[:, 1] > 0),
         "low_band": lambda x: (x[:, 0].abs() < UPPER_QUARTER) & (x[:, 1] < 0),
         "far_corner": lambda x: (x[:, 0] < -UPPER_QUARTER) & (x[:, 1] < -UPPER_QUARTER)}


def which_form(numbers: torch.Tensor, forms: dict) -> torch.Tensor:
    """Intention: for each row of numbers, the place of its form among the forms (below nought: none - "is not")."""
    out = torch.full((numbers.shape[0],), -1, dtype=torch.long)
    for at, rule in enumerate(forms.values()):
        out[rule(numbers)] = at
    return out


class Forms(ConceptRung):
    """Intention: the concept "any of these forms", taught from the forms met so far."""

    def __init__(self, pool: int | None = None, mix: dict | None = None, forms: dict | None = None) -> None:
        """Intention: every form is met unless `meet` says otherwise."""
        self.forms = dict(FORMS if forms is None else forms)
        rung = Task("forms", WIDTH, 2, lambda x: (which_form(x, self.forms) >= 0).long())
        if pool is None:
            super().__init__(rung, mix=mix)
        else:
            super().__init__(rung, pool=pool, mix=mix)
        self.met = tuple(self.forms)

    def meet(self, names) -> None:
        """Intention: from now the teaching holds these forms only."""
        self.met = tuple(name for name in self.forms if name in set(names))

    def whole(self, seed: int, shown: bool) -> tuple:
        """Intention: every piece of the pool, whatever has been met."""
        return super().pieces(seed, shown)

    def form_of(self, seed: int, shown: bool) -> torch.Tensor:
        """Intention: the form of every piece of the whole pool (below nought: "is not") - asked of the very
        numbers the pieces were made from."""
        count = self.whole(seed, shown)[0].shape[0]
        numbers, _plain = self.rung.batch(count, (int(seed) + 1) * (1 if shown else -1))
        return which_form(numbers, self.forms)

    def met_rows(self, seed: int) -> torch.Tensor:
        """Intention: which taught pieces the teaching holds now - every "is not", and the forms met."""
        form = self.form_of(seed, True)
        allowed = torch.tensor([name in self.met for name in self.forms], dtype=torch.bool)
        return torch.where((form < 0) | allowed[form.clamp(min=0)])[0]

    def pieces(self, seed: int, shown: bool) -> tuple:
        """Intention: the pieces never shown whole; the taught pieces without the forms not yet met."""
        rows, spread, came_by = self.whole(seed, shown)
        if not shown or len(self.met) == len(self.forms):
            return rows, spread, came_by
        keep = self.met_rows(seed)
        return rows[keep], spread[keep], [came_by[int(at)] for at in keep]


def right_by_form(net, task: Forms, seed: int) -> dict:
    """Intention: on the pieces never shown, the share right for each form apart and for "is not" - so a form
    not yet met, or one being lost, can be seen."""
    rows, spread, _came_by = task.whole(seed, False)
    right = said(net, rows).argmax(1) == spread.argmax(1)
    form = task.form_of(seed, False)
    out = {name: float(right[form == at].float().mean()) for at, name in enumerate(task.forms) if bool((form == at).any())}
    if bool((form < 0).any()):
        out["is not"] = float(right[form < 0].float().mean())
    return out
