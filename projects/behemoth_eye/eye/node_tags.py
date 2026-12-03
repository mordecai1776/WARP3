# WARP3/projects/behemoth_eye/eye/node_tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/node_tags.py
#  Used by   : eye/concept_cycle.py (every time a pair fires on a look).
#  Uses      : pairs/node_reading.py (each node's output); eye/tags.py
#              (TagLayer.add with node=True); torch.
#  Description:
#    The connection layer between the Eye's parts. When a pair fires on a
#    place, its loudest nodes are put on that same place as node tags —
#    "cat#L0N12" with the node's output as its strength — so on the next cycle
#    every pair reading that place sees, through the tags it already reads,
#    not only that "cat" fired there but what the cat pair's nodes were doing.
#    The nodes connect through the tags on the data, so pixel tagging stays
#    as it is and nothing's input width changes. Node tags are not counted in
#    the pooled reading (activation layer, master), only by pairs reading a
#    place. Pairs learn to use them by being taught in context
#    (Eye.teach_in_context).
#  User intention (Andrew, 2026-10-01): "keep the image pixel tagging but we
#    might have to make a node connect system ... that allows it to connect as
#    it does in sort of a loop but keep node connections through something."
#    "we also need to try to keep it down to as little compute as we can."
# ============================================================================
"""A firing pair's loudest nodes put on the place it fired on."""
from __future__ import annotations

import torch

from ..pairs.node_reading import node_outputs


# Intention: WHICH NODES — the loud ones, by the pair's own measure at that
# place: a node goes down when the size of its output is above the average
# size of that pair's active nodes there. No count is set; a pair that is sure
# of one thing puts down few, one with many things going on puts down more —
# and only active nodes are ever read, which keeps the compute down.
# Intention (2026-10-02): ALL ROWS AT ONCE. Read one node at a time, this was
# where teaching one picture spent its minutes (measured on the live run);
# the same choice is now made for every row and level in one tensor step and
# brought off the GPU once.
def loud_rows(outputs: list, model) -> list:
    """For every row: the (level, node, output) of each active node louder than its pair's average there."""
    rows = outputs[0].shape[0] if outputs else 0
    found = [[] for _ in range(rows)]
    for level, out in enumerate(outputs):
        active = torch.where(model.active_mask[level] > 0.5)[0]
        if active.numel() == 0:
            continue
        values = out[:, active]
        size = values.abs()
        over = size > size.mean(dim=1, keepdim=True)
        row_at, column_at = torch.nonzero(over, as_tuple=True)
        picked = values[row_at, column_at]
        nodes = active[column_at]
        for row, node, value in zip(row_at.tolist(), nodes.tolist(), picked.tolist()):
            found[row].append((level, int(node), float(value)))
    return found


def loud(outputs: list, model, row: int) -> list:
    """(level, node, output) for each active node louder than its pair's average at this row."""
    return loud_rows([out[row:row + 1] for out in outputs], model)[0]


def put_nodes(tags, concept, name: str, inputs: torch.Tensor, where: list, looks: list, sides: dict,
              cycle: int, share: float = 1.0) -> int:
    """Put the pair's loud nodes on every place it fired on; returns how many node tags went down.

    Intention: one extra read of the pair's normal network over the looks it
    fired on (the pair has just read them, so the inputs are at hand). `share`
    scales the node tags' strength (Eye setting `node_tags`; 0 turns the layer
    off), so how much the connection layer speaks is a dial, not a switch.
    """
    model = concept.pair.normal.model
    rows = inputs[where].to(next(model.parameters()).device)
    outputs = node_outputs(model, rows.float())[1]
    put = 0
    for row, (i, nodes) in enumerate(zip(where, loud_rows(outputs, model))):
        side = sides[looks[i].side]
        for level, index, value in nodes:
            tags.add(f"{name}#L{level}N{index}", looks[i], side.shape, side.size, share * value,
                     f"node:{name}", cycle, node=True)
            put += 1
    return put
