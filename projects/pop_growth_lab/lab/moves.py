# WARP3/projects/pop_growth_lab/lab/moves.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/moves.py
#  Used by   : lab/paths.py, lab/path_on_eye.py, tests.
#  Uses      : lab/grow.py (grow), lab/ways (every_way), lab/rules/base.py (shares, silence_cost, take_out),
#              behemoth_eye/pairs/node_reading.py (active); torch.
#  Description:
#    THE MOVES A PATH IS MADE OF. A path from one node to the least a task needs is a row of moves, each one
#    change to a taught network, with teaching between. The moves:
#      grow:<way>        - one node added the way named (every way in lab/ways that adds a node and needs no
#                          hand on the teaching after);
#      drop:least_share  - the node carrying least of the answer taken out (if the network's guard lets it go);
#      drop:by_silence   - the node whose silencing costs the probe least taken out;
#      sharpen           - no node: every node's incoming weights doubled, so each draws a sharper line;
#      open_all_wires    - no node: every node above level 0 connected to every node below it;
#      merge:two_alike   - the controller's own merge: the two groups of a level that fire most alike, joined;
#      pull:one_back     - the controller's own pull: a node pushed up a level taken back (a grow on the next
#                          level is the controller's push, so promoting is already a grow move);
#      add_skip          - LAB ONLY: a straight line from what the network reads to its answer, beside the nodes
#                          (the Eye's network has no such part; this shows whether it would be worth giving it one);
#      teach             - nothing changed, only the teaching that follows every move.
#      squash:<shape>    - LAB ONLY: every node squashes with another shape (bump, wave, softsign) - the lab
#                          gives this copy a forward of its own, the network's steps with the shape in tanh's place.
#      grow_every_direction:<way> - as many nodes at once as the loss's pull has directions (the guard lets in
#                          one a step; the first is judged, the rest are the thing under test);
#      tidy              - nodes taken out, cheapest to silence first, for as long as the guard lets them go;
#      drop:folded_into_all - a node's work handed to all its level's nodes together, then the node offered;
#      speed:twice / speed:half - no node: the teaching step doubled or halved from here on.
#  User intention (Andrew, 2026-11-27 14:21): "find the best path ... This could take a lot of paths"; 15:01:
#    "build it all now".
# ============================================================================
"""Every single change a path can make to a taught network, by name."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active

from .grow import grow
from .rules.base import fresh_picture, judged_edit, shares, silence_cost, take_out
from .ways import every_way


def _grow_with(way):
    """Intention: the move that adds one node this way."""
    return lambda net: bool(grow(net, way).get("grown"))


def _drop_least_share(net) -> bool:
    """Intention: offer the node with the least share of the answer for removal."""
    got = shares(net)
    return len(got) > 1 and take_out(net, *min(got, key=got.get))


def _drop_by_silence(net) -> bool:
    """Intention: offer the node whose silencing costs the probe least."""
    nodes = list(shares(net))
    return len(nodes) > 1 and take_out(net, *min(nodes, key=lambda node: silence_cost(net, *node)))


def _sharpen(net) -> bool:
    """Intention: every active node's incoming weights doubled - the same lines, drawn sharper."""
    with torch.no_grad():
        for level in range(int(net.model.max_levels)):
            rows = net.model.level_zero.weight if level == 0 else net.model.level_weights[level - 1]
            there = active(net.model, level)
            if there:
                rows[there] = rows[there] * 2
    return True


def _open_all_wires(net) -> bool:
    """Intention: every node above level 0 connected to every node of the level below; False when none is above."""
    opened = False
    with torch.no_grad():
        for level in range(1, int(net.model.max_levels)):
            lower = active(net.model, level - 1)
            for index in active(net.model, level):
                net.model.connection_mask[level - 1, index, lower] = 1.0
                net.model.connection_gates[level - 1][index][lower] = 0.0
                opened = True
    return opened


def _merge_two_alike(net) -> bool:
    """Intention: the two groups of one level whose nodes fire most alike on the probe joined into one - the
    controller's own merge, asked of the guard."""
    from adaptive_layers.group_graph import EditProposal
    from adaptive_layers.model import _parse_node_id
    from behemoth_eye.pairs.node_reading import node_outputs
    if not fresh_picture(net):
        return False
    _features, levels, _logits = node_outputs(net.model, net.probe.batches()[0][0])
    groups, best = list(net.model.last_graph_state.groups.values()), None
    for at, one in enumerate(groups):
        for other in groups[at + 1:]:
            if one.level != other.level or not one.node_ids or not other.node_ids:
                continue
            a = torch.stack([levels[one.level][:, _parse_node_id(n)[1]] for n in one.node_ids]).mean(0)
            b = torch.stack([levels[other.level][:, _parse_node_id(n)[1]] for n in other.node_ids]).mean(0)
            alike = float(torch.nn.functional.cosine_similarity(a, b, dim=0).abs())
            if best is None or alike > best[0]:
                best = (alike, one, other)
    if best is None:
        return False
    _alike, one, other = best
    return judged_edit(net, EditProposal(action="merge_groups", group_id=one.group_id, level=one.level, score=1.0,
                                         reason="lab_merge_two_alike", payload={"target_group_id": other.group_id}))


def _pull_one_back(net) -> bool:
    """Intention: a node that was pushed up a level pulled back (the controller's own pull) - the pushed node
    carrying least of the answer."""
    from adaptive_layers.group_graph import EditProposal
    from adaptive_layers.model import _parse_node_id
    if not fresh_picture(net):
        return False
    got = shares(net)
    pushed = [g for g in net.model.last_graph_state.groups.values() if g.pushed_node_id]
    if not pushed:
        return False
    group = min(pushed, key=lambda g: got.get(tuple(_parse_node_id(g.pushed_node_id)), 0.0))
    return judged_edit(net, EditProposal(action="pull_node", group_id=group.group_id, level=group.level, score=1.0,
                                         reason="lab_pull_least", payload={}))


def attach_skip(net, skip) -> None:
    """Intention (lab only - the Eye's network has no such part): a straight line from what the network reads to
    its answer, added beside the nodes' answer and taught with them."""
    net.lab_skip = skip
    usual = net.model._classify

    def with_skip(features, activations, level_active_indices):
        logits = usual(features, activations, level_active_indices)
        return logits + skip(features.float()).to(logits.dtype)
    net.model._classify = with_skip
    net.model._lab_skip_on = True
    net.optimizer.add_param_group({"params": list(skip.parameters())})


def keep_skip_on(net) -> None:
    """Intention: a move that rebuilt the network bigger left the lab's own parts behind (the skip, another
    squashing shape); they are put back on the new one."""
    skip = getattr(net, "lab_skip", None)
    if skip is not None and not getattr(net.model, "_lab_skip_on", False):
        attach_skip(net, skip)
    shape = getattr(net, "lab_squash", None)
    if shape is not None and getattr(net.model, "_lab_squash_on", None) != shape:
        attach_squash(net, shape)
    keep_speed_on(net)


def keep_speed_on(net) -> None:
    """Intention: the teaching speed a path chose is on this network's optimiser. Each group of weights keeps its
    own usual speed beside it (lab_base_lr), so setting the speed again changes nothing, a network given back
    with its optimiser comes back right, and a rebuilt network (a new optimiser at the usual speed) is set too."""
    speed = getattr(net, "lab_speed", None)
    if speed is None:
        return
    for group in net.optimizer.param_groups:
        group["lr"] = group.setdefault("lab_base_lr", group["lr"]) * speed


def _speed_times(times: float):
    """Intention: the move that teaches this much faster (or slower) from here on - a stalled node may only need
    another step size, not another node."""
    def move(net) -> bool:
        net.lab_speed = (getattr(net, "lab_speed", None) or 1.0) * times
        keep_speed_on(net)
        return True
    return move


def directions_in_the_pull(net, way) -> int:
    """Intention: how many nodes the loss is asking for at once on the way's level - the pull's strengths counted
    by how evenly they are shared ((sum)^2 / sum of squares): 1 when one direction has it all, n when n share it."""
    from .ways.base import pulls
    entries = net.probe.batches()
    values, _left, _right = pulls(net.model, entries, way.level(net.model, entries))
    if values is None or float(values.sum()) <= 0.0:
        return 1
    return max(1, int(round(float(values.sum() ** 2 / (values ** 2).sum()))))


def _grow_every_direction(way):
    """Intention: the move that adds as many nodes at once as the pull has directions (the guard lets in one a
    step; the band needed several side by side). The first is judged by the guard as every edit is; the others
    are the thing under test and are not, which is said here. One batch is taught between two nodes when the path
    gives one (the network reads its own nodes from a batch it has seen)."""
    def move(net) -> bool:
        wanted, grown = directions_in_the_pull(net, way), 0
        while grown < wanted and grow(net, way, judged=(grown == 0)).get("grown"):
            grown += 1
            one_batch = getattr(net, "lab_one_batch", None)
            if one_batch is not None and grown < wanted:
                one_batch()
        net.lab_grew_at_once = grown
        return grown > 0
    return move


def _tidy(net) -> bool:
    """Intention (grow, then tidy): nodes taken out one after another, the cheapest to silence first, for as long
    as the network's own guard lets them go; True when at least one went."""
    gone = 0
    while True:
        nodes = list(shares(net))
        if len(nodes) <= 1 or not take_out(net, *min(nodes, key=lambda node: silence_cost(net, *node))):
            break
        gone += 1
    return gone > 0


def fold_into_all(net, level: int, gone: int) -> bool:
    """Intention: before a node is taken out, what it gave is handed to ALL the other nodes of its level together:
    its output on the probe's batches is fitted as a sum of theirs and a constant (the smallest exact fit), and
    its outgoing weights - to the answer and to the level above - are shared out by that fit. Its own are then at
    nought, so the Eye's own fold (one stand-in node, pairs/compensate.py) has nothing left to move. False when
    it has no neighbour on its level."""
    from behemoth_eye.pairs.node_reading import node_outputs
    model = net.model
    others = [i for i in active(model, level) if i != gone]
    if not others:
        return False
    outputs = torch.cat([node_outputs(model, entry[0])[1][level].detach().double() for entry in net.probe.batches()])
    design = torch.cat([outputs[:, others], torch.ones(outputs.shape[0], 1, dtype=torch.float64, device=outputs.device)], dim=1)
    fit = (torch.linalg.pinv(design) @ outputs[:, gone:gone + 1]).squeeze(1)
    bank = int(model.node_bank_size)
    with torch.no_grad():
        answer, column = model.classifier.weight, level * bank + gone
        for share, other in zip(fit[:-1], others):
            answer[:, level * bank + other] += answer[:, column] * float(share)
        if model.classifier.bias is not None:
            model.classifier.bias += answer[:, column] * float(fit[-1])
        answer[:, column].zero_()
        if level + 1 < int(model.max_levels):
            above = model.level_weights[level]
            for share, other in zip(fit[:-1], others):
                above[:, other] += above[:, gone] * float(share)
            model.level_biases[level] += above[:, gone] * float(fit[-1])
            above[:, gone].zero_()
    return True


def _drop_folded_into_all(net) -> bool:
    """Intention: the node cheapest to silence, folded into all its neighbours, then offered to the guard; put
    back as it was when the guard says no."""
    nodes = list(shares(net))
    if len(nodes) <= 1:
        return False
    level, gone = min(nodes, key=lambda node: silence_cost(net, *node))
    model = net.model
    held = [model.classifier.weight, model.classifier.bias] + ([model.level_weights[level], model.level_biases[level]]
                                                               if level + 1 < int(model.max_levels) else [])
    was = [None if part is None else part.detach().clone() for part in held]
    if not fold_into_all(net, level, gone):
        return False
    if take_out(net, level, gone):
        return True
    with torch.no_grad():
        for part, before in zip(held, was):
            if part is not None:
                part.copy_(before)
    return False


# Intention: the squashing shapes a node can be given in the lab. tanh is the Eye's own. A bump says yes only near
# its line (one node can then draw a band); a wave says yes and no in turn along its direction; softsign is a
# tanh with slower sides.
SQUASHES = {"bump": lambda pre: 2 * torch.exp(-pre * pre) - 1, "wave": torch.sin,
            "softsign": torch.nn.functional.softsign}


def attach_squash(net, shape: str) -> None:
    """Intention (lab only): this copy's nodes squash with another shape. The network's own forward is tanh in its
    code, so the copy is given a forward of the lab's own - the same steps in the same order
    (behemoth_eye/pairs/signed_model.py forward), with the shape asked for where tanh stood. What reads the nodes
    from outside (the pulls, the shares) reads them with the same shape, inside the lab's process
    (lab/shaped_reading.py)."""
    from .shaped_reading import read_with_shapes
    squash, model = SQUASHES[shape], net.model
    model._lab_squash_fn = squash          # the readings follow the shape (lab/shaped_reading.py)
    read_with_shapes()

    def forward(inputs):
        features = model.features(inputs)
        pres, acts, there = [], [], []
        pre = torch.nn.functional.linear(features, model.level_zero.weight, model.level_zero.bias) * torch.sigmoid(model.node_gates[0])
        act = squash(pre)
        pres.append(pre)
        acts.append(act)
        there.append(torch.where(model.active_mask[0] > 0.5)[0])
        previous = act
        for level in range(1, model.max_levels):
            weight = model.level_weights[level - 1] * torch.sigmoid(model.connection_gates[level - 1])
            pre = torch.nn.functional.linear(previous, weight, model.level_biases[level - 1]) * torch.sigmoid(model.node_gates[level])
            act = squash(pre)
            pres.append(pre)
            acts.append(act)
            there.append(torch.where(model.active_mask[level] > 0.5)[0])
            previous = act
        if model.training and torch.is_grad_enabled():
            for act in acts:
                if act.requires_grad:
                    act.retain_grad()
            model.last_activations = acts
        if model.training:
            model._accumulate_epoch_metrics(pres, [a.abs() for a in acts], there)
        return model._classify(features, acts, there)
    model.forward = forward
    model._lab_squash_on = shape
    net.lab_squash = shape


def _squash_with(shape: str):
    """Intention: the move that gives every node this squashing shape (once; False when it has it already)."""
    def move(net) -> bool:
        if getattr(net, "lab_squash", None) == shape:
            return False
        attach_squash(net, shape)
        return True
    return move


def _add_skip(net) -> bool:
    """Intention: the skip added once, starting at nought so the answer does not change when it comes."""
    if getattr(net, "lab_skip", None) is not None:
        return False
    skip = torch.nn.Linear(int(net.model.level_zero.weight.shape[1]), int(net.model.classifier.weight.shape[0])).to(net.device)
    with torch.no_grad():
        skip.weight.zero_()
        skip.bias.zero_()
    attach_skip(net, skip)
    return True


def every_move() -> dict:
    """Intention: {name: move}; a move is called with the network and says whether it was made."""
    moves = {"teach": lambda net: True}
    for name, way in every_way().items():
        if getattr(way, "adds", True) and not hasattr(way, "during"):
            moves[f"grow:{name}"] = _grow_with(way)
    moves.update({"drop:least_share": _drop_least_share, "drop:by_silence": _drop_by_silence,
                  "sharpen": _sharpen, "open_all_wires": _open_all_wires,
                  "merge:two_alike": _merge_two_alike, "pull:one_back": _pull_one_back, "add_skip": _add_skip})
    moves.update({f"squash:{shape}": _squash_with(shape) for shape in SQUASHES})
    # the plan of 2026-11-27 15:57: several nodes at once, grow then tidy, a node folded into all, teaching speed
    ways = every_way()
    moves.update({f"grow_every_direction:{name}": _grow_every_direction(ways[name])
                  for name in ("heard_where_it_pulls", "as_now_where_it_picks") if name in ways})
    moves.update({"tidy": _tidy, "drop:folded_into_all": _drop_folded_into_all,
                  "speed:twice": _speed_times(2.0), "speed:half": _speed_times(0.5)})  # fault: ok a step of a doubling search; the path chooses how many times
    return moves
