# WARP3/projects/behemoth_eye/eye/tree_read.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_read.py
#  Used by   : eye/concept_cycle.py (ConceptCycle.run - the rows a pair above the tokens is asked on);
#              eye/tests/test_a_pair_reads_its_own_tree_in_a_look.py.
#  Uses      : eye/space.py (names_vector - a name's place in the part of a row that carries the tags),
#              eye/tree_bottom.py (is_bottom), eye/chain_turns.py (chain_below); torch.
#  Description:
#    IN A LOOK A CONCEPT READS ITS OWN TREE (BUILD_LOG 2947). Every pair asked in a cycle read the same rows, and those rows carry
#    every tag on the piece: the tokens, and every concept that has fired - whether or not it has anything to do
#    with the pair being asked. A label's pair is fitted on the piece's tokens; asked a cycle after another label
#    fired, it read that label's tag, which it had never been taught with, and answered anything. Measured on
#    small Eyes (2026-12-14, _claude_scratch/node_fit_1214/final_seed1.jsonl): on pieces where the pair alone
#    said -0.98 ("not this"), the same pair fired at 0.95 one cycle after another label had fired there, and the
#    look named it. Here a pair above the tokens is asked on the rows with this taken off: its own tags, and the
#    tags of every concept above the tokens that is not under it in the trees. What is left is the piece's tokens
#    and what feeds the pair - smaller concepts feeding a bigger one, and nothing else. The tags' part of a row
#    is a sum over the names on the place, each at its own place in the shared space (space.names_vector), so
#    taking names off is exact; rows that carry none of them are handed back as they are. A token's own pair is
#    its token being there - it reads the rows as they are, as before. One reader is made for a cycle: which
#    concepts above the tokens are on which looks is worked out once, so a pair's rows cost only the few looks
#    that carry such a concept, not every look times every tag.
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other. That should narrow them down because they should form trees that funnel into bigger concepts."
#    "every concept is bore out of smaller and smaller concepts".
# ============================================================================
"""The rows a pair is asked on in a look: the piece's tokens and its own tree, nothing else."""
from __future__ import annotations

import torch

from .chain_turns import chain_below
from .space import names_vector
from .tree_bottom import is_bottom


class TreeRead:
    """One cycle's reader: for each pair asked, the rows without what is not its own tree."""

    def __init__(self, pairs: dict, under_of, seen: list) -> None:
        """Intention: the Eye's pairs; `under_of(name)` - what feeds one concept; and `seen` - for each look of the
        cycle, (its tags' vector, how much of each name is on it). Which looks carry a concept above the tokens is
        worked out here, once; a cycle with none costs nothing more."""
        self.pairs, self.under_of = pairs, under_of
        self.unit: dict = {}
        self.below: dict = {}
        bottom: dict = {}
        self.above: list = []
        for i, (_, who) in enumerate(seen):
            here = {}
            for other, amount in who.items():
                if not amount:
                    continue
                if other not in bottom:
                    bottom[other] = other not in pairs or is_bottom(pairs[other])
                if not bottom[other]:
                    here[other] = float(amount)
            if here:
                self.above.append((i, here))
        self.looks = len(seen)

    def _unit(self, name: str) -> torch.Tensor:
        """Intention: one name's place in the tags' part of a row, worked out once."""
        if name not in self.unit:
            self.unit[name] = names_vector({name: 1.0})
        return self.unit[name]

    def rows(self, name: str, inputs: torch.Tensor, wide: int) -> torch.Tensor:
        """Intention: `inputs` as this pair reads them. `wide` is how many of a row's first places are the look
        itself; the rest carry the tags. A token's pair, and a pair with nothing to take off on these looks, read
        `inputs` as they are (the same tensor)."""
        pair = self.pairs.get(name)
        if not self.above or pair is None or is_bottom(pair):
            return inputs
        if name not in self.below:
            self.below[name] = set(chain_below(name, self.under_of))
        mine, off = self.below[name], None
        for i, here in self.above:
            for other, amount in here.items():
                if other in mine:
                    continue
                if off is None:
                    off = torch.zeros(self.looks, inputs.shape[1] - wide, dtype=inputs.dtype)
                off[i] += amount * self._unit(other).to(inputs.dtype)
        if off is None:
            return inputs
        rows = inputs.clone()
        rows[:, wide:] -= off.to(inputs.device)
        return rows
