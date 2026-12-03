# WARP3/projects/behemoth_eye/eye/relations/link.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/link.py
#  Used by   : eye/eye.py (Eye.concept_link — fed after every cascade that is
#              not quiet), eye/keeping.py, eye/hierarchy/summary.py (for the
#              window), eye/tests/test_merging.py.
#  Uses      : (stdlib) math.
#  Description:
#    HOW ALIKE THE MASTER'S ACTIVATION LAYER AND EACH SMALL MODEL ARE. For
#    every name, each cycle of every cascade gives two answers: the
#    activation layer's (is this here — relations: ActivationLayer.signed)
#    and the name's own pair's (how strongly it answered on that cycle's
#    looks). Their running correlation over cycles is the name's link: 1,
#    the layer already knows what the model will say; 0, it does not; below
#    0, they disagree. It is measured first, so that what is done with it —
#    the layer standing in for a model it agrees with, or each teaching the
#    other where they part — can be proven against it.
#  User intention (Andrew, 2026-09-26): "we also need to link the small
#    models and the masters activation layers somehow to take advantage of
#    how similar they are."
# ============================================================================
"""The link between the activation layer and each small model: how alike their answers are, name by name."""
from __future__ import annotations

import math


class Link:
    """Running sums, per name, of the layer's answer and the model's answer together."""

    def __init__(self) -> None:
        """Intention: nothing measured yet."""
        self.sums: dict = {}

    def saw(self, layer: dict, model: dict) -> None:
        """Intention: one cycle — the layer's answer and the model's mean answer, for every name both gave one for."""
        for name in set(layer) & set(model):
            x, y = float(layer[name]), float(model[name])
            s = self.sums.setdefault(str(name), [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            s[0] += 1.0
            s[1] += x
            s[2] += y
            s[3] += x * x
            s[4] += y * y
            s[5] += x * y

    def of(self, name: str) -> dict:
        """Intention: one name's link — the correlation, the cycles it rests on, and whether it stands (beyond 1/√cycles)."""
        s = self.sums.get(str(name))
        if not s or s[0] < 2:
            return {"link": 0.0, "cycles": int(s[0]) if s else 0, "stands": False}
        n, sx, sy, sxx, syy, sxy = s
        cov = sxy / n - (sx / n) * (sy / n)
        vx, vy = sxx / n - (sx / n) ** 2, syy / n - (sy / n) ** 2
        r = cov / math.sqrt(vx * vy) if vx > 1e-12 and vy > 1e-12 else 0.0
        r = max(-1.0, min(1.0, r))
        return {"link": r, "cycles": int(n), "stands": abs(r) > 1.0 / math.sqrt(n)}

    def all(self) -> dict:
        """Intention: every name's link."""
        return {name: self.of(name) for name in self.sums}

    def rename(self, old: str, new: str) -> None:
        """Intention: a graduated pair keeps its link under its new name."""
        if str(old) in self.sums and str(new) not in self.sums:
            self.sums[str(new)] = self.sums.pop(str(old))

    def kept(self) -> dict:
        """Intention: the sums as plain data."""
        return {k: list(v) for k, v in self.sums.items()}

    @classmethod
    def restore(cls, kept: dict) -> "Link":
        """Intention: back as kept."""
        link = cls()
        link.sums = {str(k): [float(x) for x in v] for k, v in (kept or {}).items()}
        return link
