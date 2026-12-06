# WARP3/projects/behemoth_eye/pairs/coverage_map.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/coverage_map.py
#  Used by   : projects/behemoth_eye/pairs/tests/test_the_coverage_map_shows_what_is_known.py. Next: the deep-thought
#              odd job (claude/deep_thought_in_quiet_time_2026_12_06.md) reads `least_known` to choose where to go.
#  Uses      : pairs/node_reading.py (node_outputs, active - what every node does on some inputs); torch.
#  Description:
#    THE MAP OF WHAT IS KNOWN AND WHAT IS NOT, ONE BINARY NODE AT A TIME. Every node of a pop network is a cut
#    through the space: its tanh answer says which side a row is on, and how far from zero it is says how sure the
#    node is. Read over some rows, the nodes together give:
#      - each row's REGION: the sides it falls on at every node (the cells the cuts make), and each region's share
#        of the rows - the probability of that part of the space;
#      - each row's SURENESS: how far, on average, the nodes are from undecided on it (0 none decided, 1 all sure);
#      - KNOWN: the mean sureness over the rows - how much of what was read the network has decided on;
#      - LEAST KNOWN: the rows ordered from least sure, and within that from the thinnest region - where the deep
#        work should go first;
#      - each node's own reading: the share of rows on its positive side and how sure it is.
#    Nothing here is a set number: no cut-off for "known", only orderings and shares read from the rows themselves.
#  User intention (Andrew, 2026-12-06 00:14): "My original concepts were from a single binary nodal level ... The
#    point is to map out the entire space and its probabilities in a way that can be done in a reasonable amount of
#    time"; (01:18) "map out that space to the point where we would know what we don't know"; (01:23) "As long as we
#    can cover all the spaces, we're good. If we can get that coverage, to go from chunked to smooth, we're fine."
# ============================================================================
"""What a pop network's nodes know: regions, their shares, and where it is least sure."""
from __future__ import annotations

import torch

from .node_reading import active, node_outputs


class NodeAnswers:
    """Intention: the answers of a network's ACTIVE nodes on some rows, as one rows x nodes table, with each
    column's place (level, index) - retired slots left out so they do not count as undecided nodes."""

    def __init__(self, table: torch.Tensor, places: list) -> None:
        """Intention: hold the table and where each column's node sits."""
        self.table = table
        self.places = places

    @classmethod
    def of(cls, model, inputs: torch.Tensor) -> "NodeAnswers":
        """Intention: read every active node of `model` on `inputs` the way its own forward does."""
        _features, levels, _logits = node_outputs(model, inputs)
        columns, places = [], []
        for level, outputs in enumerate(levels):
            for index in active(model, level):
                columns.append(outputs[:, index])
                places.append((level, index))
        rows = int(inputs.shape[0])
        table = torch.stack(columns, dim=1) if columns else torch.zeros(rows, 0)
        return cls(table.detach().float().cpu(), places)


class Regions:
    """Intention: the cells the nodes' cuts make - each row's side at every node - and each cell's share."""

    def __init__(self, table: torch.Tensor) -> None:
        """Intention: each row's code (its side at every node) and each code's share of the rows."""
        sides = (table > 0).to(torch.uint8)
        self.codes = [bytes(row.tolist()) for row in sides]
        counts: dict = {}
        for code in self.codes:
            counts[code] = counts.get(code, 0) + 1
        total = max(len(self.codes), 1)
        self.shares = {code: count / total for code, count in counts.items()}

    def share_of_row(self, row: int) -> float:
        """Intention: the probability of the region this row falls in."""
        return self.shares[self.codes[row]]


class CoverageMap:
    """Intention: what the nodes know over these rows - sureness per row, the known share, the regions, the least-
    known rows first, and each node's own reading."""

    def __init__(self, answers: NodeAnswers) -> None:
        """Intention: each row's sureness (mean distance of its node answers from undecided) and the regions."""
        self.answers = answers
        table = answers.table
        rows = int(table.shape[0])
        self.sureness = table.abs().mean(dim=1) if table.shape[1] else torch.zeros(rows)
        self.regions = Regions(table)

    @classmethod
    def of(cls, model, inputs: torch.Tensor) -> "CoverageMap":
        """Intention: the map of one network (a PopNet's `model`) on some rows."""
        return cls(NodeAnswers.of(model, inputs))

    def known(self) -> float:
        """Intention: how much of what was read the nodes have decided on, 0 to 1 - the mean sureness."""
        return float(self.sureness.mean()) if self.sureness.numel() else 0.0

    def least_known(self) -> list:
        """Intention: the rows from least sure to most; among equally sure rows the thinner region first."""
        rows = range(int(self.sureness.numel()))
        return sorted(rows, key=lambda row: (float(self.sureness[row]), self.regions.share_of_row(row)))

    def nodes(self) -> list:
        """Intention: each active node's reading - its place, the share of rows on its positive side, its sureness."""
        table = self.answers.table
        out = []
        for column, (level, index) in enumerate(self.answers.places):
            answers = table[:, column]
            out.append({"level": level, "index": index, "positive": float((answers > 0).float().mean()),
                        "sure": float(answers.abs().mean())})
        return out

    def summary(self) -> dict:
        """Intention: the map in a line a person or the record can read."""
        return {"rows": int(self.sureness.numel()), "nodes": len(self.answers.places),
                "regions": len(self.regions.shares), "known": round(self.known(), 4)}


def pair_map(pair, inputs: torch.Tensor) -> dict:
    """Intention: both sides of a concept pair - the network trained on the thing and the one trained on what is
    not it - each mapped on the same rows."""
    return {"normal": CoverageMap.of(pair.normal.model, inputs), "inverse": CoverageMap.of(pair.inverse.model, inputs)}
