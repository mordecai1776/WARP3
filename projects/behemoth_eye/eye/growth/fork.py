# WARP3/projects/behemoth_eye/eye/growth/fork.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/fork.py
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
        # Intention (BUILD_LOG 2253): the pairs' detached activation nodes, and which pairs each side has, as they were.
        store = getattr(eye, "activation_nodes", None)
        self.nodes = store.kept() if store is not None else None
        self.own = {side: list(getattr(layer, "own", []) or [])
                    for side, layer in (("concepts", eye.concept_activation), ("actions", eye.action_activation))}
        self.aliases = dict(eye.aliases)
        self.same_concepts = {k: set(v) for k, v in getattr(eye, "same_concepts", {}).items()}
        self.concept_links = copy.deepcopy(getattr(eye, "concept_links", {"broader": {}, "opposite": {}, "senses": {}}))
        carry = getattr(eye, "master_carry", None)
        self.master_carry = carry.kept() if carry is not None else None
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
        if self.nodes is not None:
            from ..activation import NodeStore
            store = NodeStore.restore(self.nodes, eye.device)
            eye.activation_nodes = store
            for side, layer in (("concepts", eye.concept_activation), ("actions", eye.action_activation)):
                layer.store = store
                layer.own = list(self.own[side])
        eye.aliases = dict(self.aliases)
        eye.same_concepts = {k: set(v) for k, v in self.same_concepts.items()}
        eye.concept_links = copy.deepcopy(self.concept_links)
        if self.master_carry is not None:
            from ..master_carry import MasterCarry
            eye.master_carry = MasterCarry.restore(self.master_carry, eye.device)
        eye.settings.clear()
        eye.settings.update(self.settings)
