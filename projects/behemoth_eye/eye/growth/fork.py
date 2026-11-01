# WARP2/projects/behemoth_eye/eye/growth/fork.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/growth/fork.py
#  Used by   : growth/cycle.py.
#  Uses      : (stdlib) copy.
#  Description:
#    A saved copy of the parts a change will touch, so the change can be
#    undone exactly: the concept pairs named, the concept activation layer,
#    which pairs exist, which are retired, the aliases and the settings.
#  User intention (the Eye's knowledge): creation cycle — "fork the affected
#    part ... commit or roll back".
# ============================================================================
"""Forking the parts a change touches, and putting them back."""
from __future__ import annotations

import copy


class Fork:
    """The touched parts as they were."""

    def __init__(self, eye, touched: list) -> None:
        """Intention: copies taken before anything changes."""
        self.names = list(self.pairs_present(eye))
        self.pairs = {n: copy.deepcopy(eye.concepts.pairs[n]) for n in touched if n in eye.concepts.pairs}
        self.touched = list(touched)
        self.activation = copy.deepcopy(eye.concept_activation.pair)
        self.retired = set(eye.concept_activation.retired)
        self.aliases = dict(eye.aliases)
        self.settings = dict(eye.settings)

    @staticmethod
    def pairs_present(eye) -> list:
        """Intention: which concept-side pairs exist right now."""
        return list(eye.concepts.pairs)

    def undo(self, eye) -> None:
        """Intention: every touched part back exactly; anything the change added is taken out."""
        for name in list(eye.concepts.pairs):
            if name not in self.names:
                del eye.concepts.pairs[name]
        for name, pair in self.pairs.items():
            eye.concepts.pairs[name] = pair
        eye.concept_activation.pair = self.activation
        eye.concept_activation.retired = set(self.retired)
        eye.aliases = dict(self.aliases)
        eye.settings.clear()
        eye.settings.update(self.settings)
