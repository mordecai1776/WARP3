# WARP3/projects/behemoth_eye/pairs/node_birth.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/node_birth.py
#  Used by   : pairs/pop_source.py (as `reset_for_edits`), so pairs/pop_net.py
#              calls it after every growth edit.
#  Uses      : adaptive_layers trainer helpers (_reset_node_optimizer_state,
#              _zero_node_weights) through sys.path set by pop_source.
#  Description:
#    What happens to a node's weights and optimizer memory after the growth
#    controller edits the graph. A node that is ADDED or PUSHED keeps the
#    weights the edit just gave it and only has its optimizer memory cleared.
#    A node that is RETIRED is zeroed so its slot is clean for later.
#  User intention (Andrew, 2026-10-01): the pop pairs must actually learn —
#    the gray pictures and the master "not working" both came from networks
#    that had died. "When fixing loose ends, build the prevention into the
#    system so they cannot recur" (2026-09-18).
# ============================================================================
"""After a growth edit: new nodes keep their start, retired nodes are cleared."""
from __future__ import annotations

# Intention: THE BUG THIS REPLACES (measured 2026-10-01). The adaptive layers
# trainer's `_reset_optimizer_state_for_edit_events` called `_zero_node_weights`
# on every ADDED or PUSHED node, right after the edit had set its weights
# (`_create_node` copies its anchor; `_configure_connections_for_node` wires it
# to its source group). The node then had zero incoming weights, zero bias and
# a zero output column, so no gradient could ever reach it: it was born dead
# and stayed dead. Replayed on a fresh painter with six cat pictures: node
# L1_N0 was wired to 9 sources at batch 2511 and zeroed in the same step. The
# live painter had 93 of 165 nodes dead, all 3 entry nodes among them, and gave
# the same output for every input — the gray pictures.
GROWN = frozenset({"add_node", "push_node"})


# Intention: a grown node's output column starts at zero, so the node joins
# the answer with no effect and earns one by gradient (smooth, not a jump).
# Its incoming weights are NOT touched — they are what let gradient reach it.
def silence_output(model, node_id: str) -> None:
    """Zero only the classifier column that reads this node."""
    import torch
    from adaptive_layers.model import _parse_node_id
    level, index = _parse_node_id(node_id)
    bank = int(getattr(getattr(model, "backbone", model), "node_bank_size", 0))
    classifier = getattr(model, "classifier", None)
    column = level * bank + index
    if bank <= 0 or not isinstance(classifier, torch.nn.Linear) or column >= classifier.weight.shape[1]:
        return
    with torch.no_grad():
        classifier.weight[:, column].zero_()


# Intention: the one place a growth edit's events touch weights. New nodes get
# a clean optimizer memory, keep their incoming weights, and start silent.
def reset_for_edits(model, optimizer, events) -> None:
    """Clear optimizer memory for grown nodes; zero and clear retired ones."""
    from adaptive_layers.trainer import _reset_node_optimizer_state, _zero_node_weights
    for event in events or []:
        action = str(event.get("action", ""))
        node_id = str(event.get("node_id", ""))
        if action in GROWN and node_id:
            _reset_node_optimizer_state(model, optimizer, node_id)
            silence_output(model, node_id)
        retired = str(event.get("retired_node_id", ""))
        if retired:
            _zero_node_weights(model, retired)
            _reset_node_optimizer_state(model, optimizer, retired)
