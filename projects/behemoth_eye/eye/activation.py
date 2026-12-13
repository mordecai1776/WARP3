# WARP3/projects/behemoth_eye/eye/activation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/activation.py
#  Used by   : eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py (ActivationNodes, NodeStore), eye/keeping.py
#              (NodeStore - kept beside eye.pt), eye/readings/use.py, eye/errors/error_activation.py.
#  Uses      : pairs/pop_pair.py, pairs/fronts.py; torch.
#  Description:
#    The activation layer — an adaptive layer, not a concept pair. It takes
#    in all the data there is at that point and activates the networks; it
#    is trained to do only that. It is built from the same pop networks as
#    everything else in the Eye (a normal one and an inverse one), answering
#    with a share for every pair it can activate plus one for "rest" (none).
#    A pair is activated when its share is at least an even share, it has
#    not already fired in this cascade, and it is not "rest". When nothing is
#    activated, the loop that asked has settled.
#    The same layer is used in two places, as two instances:
#      * after the heads — it takes the continual input and lets it settle
#        into a conclusion, activating the concept side's pairs;
#      * on the action side — it activates the action pairs.
#    How continual input truly settles is still open: eye/NOTES.md, open §1.
#    (BUILD_LOG 2253; Andrew 2026-11-25 18:27-18:28): the Eye's two sides now
#    activate by the pairs' own DETACHED NODES (NodeStore, ActivationNodes) -
#    a single unit for each pair, not one layer over all of them - one store
#    holds both sides' nodes. (BUILD_LOG 2279; Andrew 2026-11-26 15:05): a side
#    reads only its own pairs' nodes - a concept has its node before the
#    master and none after it, where the master's order places it
#    (eye/master_order.py). The layer above stays for what still reads one (readings/use.py,
#    errors/error_activation.py) and as the nodes' teacher until they decide.
#  User intention (Andrew, 2026-09-19):
#    "That is not a concept pair that is a fucking adaptive layer ... That
#    layer just takes in all data at that point that is there and activates
#    the networks and it is trained to only do that." (2026-09-08) "that
#    loop should continue until that layer no longer activates".
# ============================================================================
"""The activation layer: what to activate next, from everything there is."""
from __future__ import annotations

import math

import torch

from ..pairs.fronts import VECTOR
from ..pairs.pop_pair import PopPair

REST = "(rest)"


class ActivationLayer:
    """One activation layer, for one side (concepts or actions)."""

    def __init__(self, role: str, width: int, device: str = "") -> None:
        """Intention: made with nothing to activate; its networks are built when the first pair joins."""
        self.role, self.width, self.device = str(role), int(width), str(device)
        self.pair = None
        self.retired: set = set()

    def join(self, name: str) -> None:
        """Intention: a new pair can now be activated; everything already learned is kept."""
        if self.pair is None:
            self.pair = PopPair(f"activation:{self.role}", [REST, str(name)], VECTOR,
                                self.device, width=self.width)
        else:
            self.pair.widen([str(name)])

    def rename(self, old: str, new: str) -> None:
        """Intention: a pair's new name keeps its place, so what was learned about it stays with it."""
        if self.pair is not None and str(old) in self.pair.classes:
            self.pair.classes[self.pair.classes.index(str(old))] = str(new)

    def shares(self, inputs: torch.Tensor) -> dict:
        """Intention: how much the layer gives each pair (and rest) for one state of everything."""
        if self.pair is None:
            return {}
        return self.pair.read(inputs.float().reshape(1, -1))[0]

    def activated(self, inputs: torch.Tensor, fired: set, point: float = 1.0) -> list:
        """The pairs to run now.

        Intention: at least an even share of the layer (times `point`, which
        starts at 1 and is moved only by a meta pair, through the creation
        cycle), not already fired in this cascade (a pair fires once per
        cascade), never "rest", and never a retired pair. The even share is
        the layer's own undecided point.
        """
        return self.pick(self.shares(inputs), fired, point)

    def fires(self, given: dict, name: str, point: float = 1.0) -> bool:
        """Intention: the rule `activated` states, for one pair, with no cap on how many may fire - for the parts a
        concept is made of (Andrew, 2026-11-05 19:07: "no limits on how many subnetworks a concept can have going
        into it. The activation system should be what determines whether it fires or not")."""
        if not given or name not in given or name == REST or name in self.retired:
            return False
        return float(given[name]) >= float(point) / len(given)

    def pick(self, given: dict, fired: set, point: float = 1.0) -> list:
        """Intention: from shares already read, the pairs to run now — the rule `activated` states."""
        if not given:
            return []
        even = float(point) / len(given)
        eligible = [name for name, share in given.items()
                    if name != REST and name not in fired and name not in self.retired and share >= even]
        # Intention (Andrew, 2026-11-05 19:11: "There should never be a hard cap anywhere ever"): every pair the
        # rule says, however many.
        return [name for name in eligible if name not in fired]

    def signed(self, given: dict, point: float = 1.0) -> dict:
        """Every pair's answer from the layer, -1..1, around its own undecided point.

        Intention: THE ACTIVATION SYSTEM, MINED. For one state the layer
        answers for every pair it knows, not only the ones it runs. At the
        middle of all its answers it is undecided (0); above it, "this is
        here" (up to 1); below it, "this is not" (down to -1) — the log of the
        share less the mean log share of all, squashed into -1..1. What the
        relations read, for every name at once, from what the layer already
        worked out. `point` is kept for the callers that pass it: it moves
        which pairs run, not what they say.
        """
        if not given:
            return {}
        # Intention: A RATIO, NOT A DIFFERENCE — AND WITHOUT WHAT THEY ALL
        # SHARE. Shares always add up to one, so their differences from the
        # even share always add up to nothing: read that way, any two halves
        # of the names are exact opposites (measured on the real Eye,
        # 2026-09-26: whole groups at -1.00, mixes a trillion strong). The log
        # of a share still carries one term every name has (the layer's total),
        # so every quiet name rose and fell with every other (548 real
        # concepts read exactly alike). Taking each log share less the mean of
        # them all (the centred log-ratio of compositional data) leaves each
        # name's own answer; tanh keeps it -1..1.
        tiny = torch.finfo(torch.float32).tiny
        kept = {name: share for name, share in given.items() if name != REST and name not in self.retired}
        if not kept:
            return {}
        logs = {name: math.log(max(float(share), tiny)) for name, share in given.items()}
        centre = sum(logs.values()) / len(logs)
        return {name: math.tanh(logs[name] - centre) for name in kept}

    def retire(self, name: str) -> None:
        """Intention: a retired pair is never activated again; its place is kept so nothing else shifts."""
        self.retired.add(str(name))

    def settle(self, inputs: torch.Tensor, name: str, point: float = 1.0, clock=None) -> int:
        """The layer taught that a state activates a pair, keeping every pair it already activates there.

        Intention: the state's target is shared evenly among everything it
        activates now and the new pair, so teaching one does not push the
        others out; it is taught again while the new pair's share still
        rises, and stops once the pair is activated or a step raises its
        share no more (as measured — no count is set). Measured 2026-09-20:
        taught once, new hidden pairs were never activated, never fired, and
        were retired — 40 made and 20 retired in 60 pieces.
        """
        if self.pair is None or str(name) not in self.pair.classes:
            return 0
        from .turn_clock import over
        wanted = set(self.activated(inputs, set(), point)) | {str(name)}
        spread = torch.zeros(1, len(self.pair.classes))
        for w in wanted:
            spread[0, self.pair.classes.index(w)] = 1.0 / len(wanted)
        state, before, steps = inputs.float().reshape(1, -1), self.shares(inputs).get(str(name), 0.0), 0
        while str(name) not in self.activated(inputs, set(), point):
            self.pair.learn_soft(state, spread, holdable=[False])
            steps += 1
            now = self.shares(inputs).get(str(name), 0.0)
            if now <= before:
                break
            # Intention (BUILD_LOG 1001; Remy 2026-11-01): a share that still rises by any amount kept this going for
            # minutes inside one look; at the turn's end (`clock`, the Eye's, or the process's own turn) it stops,
            # keeping what it was taught.
            if over(clock):
                break
            before = now
        return steps

    def learn(self, inputs: torch.Tensor, wanted: list) -> dict:
        """Intention: teach it which pair (or rest) a state of everything should activate."""
        if self.pair is None:
            return {}
        return self.pair.learn(inputs.float(), [str(w) for w in wanted])


class NodeStore:
    """Intention (BUILD_LOG 2253; Andrew 2026-11-25 18:27: "change the activation from a layer to single detached
    activation node for all concept network pair and have all networks be able to be used on both sides of the master
    network"): ONE ACTIVATION NODE FOR EACH PAIR, DETACHED - not part of the pair's own network and not one layer over
    them all. A node is a single unit: one weight for each place of what it reads, and a bias; its answer is how sure
    it is that its pair should fire now, 0..1, and it fires from the undecided middle up. Nodes never share an answer -
    no share is split among all the pairs - so a new pair takes nothing from the others, and teaching one node never
    moves another. The nodes are held side by side (a row each) only so that all of them are read in one step; each
    row is learned on its own.
    One store holds the nodes of both sides of the master (the same width is read on both, eye.py: state_width);
    each side reads only its own pairs' nodes (BUILD_LOG 2279)."""

    def __init__(self, width: int, device: str = "") -> None:
        """Intention: no nodes yet; room for them made as they come (doubling, so growing never copies much)."""
        self.width, self.device = int(width), str(device)
        self.names: list = []
        self.at: dict = {}
        self.w = torch.zeros(0, self.width)
        self.b = torch.zeros(0)
        self.taken = torch.zeros(0, dtype=torch.bool)      # the node decides for its pair (taught, or agrees)
        self.agree = torch.zeros(0, dtype=torch.int64)     # times it answered as the teacher did
        self.disagree = torch.zeros(0, dtype=torch.int64)
        # Intention (BUILD_LOG 2255): whether the node has answered as the teacher did on a "yes" and on a "no" - it
        # takes over only once it has shown both, or it would take over on the first easy "no" and lose every "yes"
        # the old layer had learned (measured on the live Eye: 4553 of 4554 nodes took over that way).
        self.said_yes = torch.zeros(0, dtype=torch.bool)
        self.said_no = torch.zeros(0, dtype=torch.bool)
        self.lessons = 0
        # Intention: every node reads a state as it differs from the states taught so far (their running mean) -
        # states of one Eye share most of what they hold, so read raw a "no" undoes the "yes" next to it.
        self.mean = torch.zeros(self.width)
        self.seen = 0
        # Intention: the bias is learned as one more input as large as the states usually differ (the running mean of
        # their squared difference from the mean) - so when states differ little (a 1x1 picture), a step is not almost
        # all bias, which a "yes" and a "no" next to each other would only flip back and forth.
        self.square = 0.0

    def _centred(self, state: torch.Tensor) -> torch.Tensor:
        """Intention: the state as it differs from the mean of the states taught so far."""
        return state.float().reshape(-1).cpu() - self.mean

    def __len__(self) -> int:
        """Intention: how many nodes."""
        return len(self.names)

    def _grow(self, more: int) -> None:
        """Intention: room for `more` nodes - doubled when it runs out."""
        need = len(self.names) + more
        if need <= self.w.shape[0]:
            return
        cap = max(need, 2 * self.w.shape[0], 1)
        for name, fill in (("w", 0.0), ("b", 0.0)):
            old = getattr(self, name)
            new = torch.full((cap,) + tuple(old.shape[1:]), fill, dtype=old.dtype)
            new[:old.shape[0]] = old
            setattr(self, name, new)
        for name, kind in (("taken", torch.bool), ("agree", torch.int64), ("disagree", torch.int64),
                           ("said_yes", torch.bool), ("said_no", torch.bool)):
            old = getattr(self, name)
            new = torch.zeros(cap, dtype=kind)
            new[:old.shape[0]] = old
            setattr(self, name, new)

    def add(self, name: str) -> None:
        """Intention: a node for a new pair - it starts AT its undecided middle, so an untaught pair is woken and
        read, as the old layer woke every pair at its even share before it was taught; teaching then moves it to one
        side (no number is set: the middle is the node's own)."""
        name = str(name)
        if name in self.at:
            return
        self._grow(1)
        k = len(self.names)
        self.names.append(name)
        self.at[name] = k
        self.w[k] = 0.0
        self.b[k] = 0.0        # sigmoid(0) = the undecided middle at point 1

    def rename(self, old: str, new: str) -> None:
        """Intention: a pair's new name keeps its node."""
        if str(old) in self.at and str(new) not in self.at:
            k = self.at.pop(str(old))
            self.names[k] = str(new)
            self.at[str(new)] = k

    def answers(self, state: torch.Tensor, names) -> dict:
        """Intention: each named node's answer for one state, 0..1, all read in one step."""
        rows = [self.at[n] for n in names if n in self.at]
        if not rows:
            return {}
        x = self._centred(state)
        idx = torch.tensor(rows)
        p = torch.sigmoid(self.w[idx] @ x + self.b[idx])
        return {self.names[k]: float(v) for k, v in zip(rows, p.tolist())}

    def teach(self, state: torch.Tensor, names, yes, point: float = 1.0, from_teacher: bool = False) -> int:
        """Intention: each named node taught whether its pair should fire on this state - only a node on the wrong
        side of its undecided point moves, and it moves exactly to halfway between that point and sure (yes) or
        between nothing and that point (no): the step is worked out from where it is (the normalised least-squares
        step), not set. From the teacher (the old layer), the agreement is counted, and a node that has agreed more
        than it disagreed, on a yes and on a no both, decides for its pair from then on; taught by the Eye itself, it
        decides at once. Gives how
        many moved."""
        rows = [self.at[n] for n in names if n in self.at]
        if not rows:
            return 0
        raw = state.float().reshape(-1).cpu()
        self.seen += 1
        self.mean += (raw - self.mean) / self.seen
        x = raw - self.mean
        self.square += (float(x @ x) - self.square) / self.seen
        idx = torch.tensor(rows)
        want = torch.as_tensor([bool(v) for v in (yes if isinstance(yes, (list, tuple)) else [yes] * len(rows))])
        undecided = min(max(float(point) / 2.0, 1e-6), 1.0 - 1e-6)
        logit = self.w[idx] @ x + self.b[idx]
        on_yes = torch.sigmoid(logit) >= undecided
        wrong = on_yes != want
        if from_teacher:
            self.agree[idx] += (~wrong).long()
            self.disagree[idx] += wrong.long()
            self.said_yes[idx] |= ~wrong & want
            self.said_no[idx] |= ~wrong & ~want
            self.taken[idx] |= ((self.agree[idx] > self.disagree[idx]) & self.said_yes[idx] & self.said_no[idx]
                                & ~wrong)
        else:
            self.taken[idx] = True
            self.lessons += 1
        if not bool(wrong.any()):
            return 0
        target_p = torch.where(want, torch.tensor((1.0 + undecided) / 2.0), torch.tensor(undecided / 2.0))
        target = torch.log(target_p / (1.0 - target_p))
        bias_in = self.square if self.square > 0.0 else 1.0     # the bias's input, squared
        step = (target - logit) / (float(x @ x) + bias_in)
        moving = idx[wrong]
        self.w[moving] += step[wrong].unsqueeze(1) * x.unsqueeze(0)
        self.b[moving] += step[wrong] * bias_in
        return int(wrong.sum())

    def fingerprint(self) -> tuple:
        """Intention: changes when anything was learned or added - for the save (keeping.py), not an identity."""
        n = len(self.names)
        return (n, self.lessons, int(self.agree[:n].sum()), int(self.disagree[:n].sum()), float(self.b[:n].sum()))

    def kept(self) -> dict:
        """Intention: the nodes as plain data and tensors."""
        n = len(self.names)
        return {"kind": "activation_nodes", "width": self.width, "names": list(self.names),
                "w": self.w[:n].clone(), "b": self.b[:n].clone(), "taken": self.taken[:n].clone(),
                "agree": self.agree[:n].clone(), "disagree": self.disagree[:n].clone(), "lessons": self.lessons,
                "said_yes": self.said_yes[:n].clone(), "said_no": self.said_no[:n].clone(),
                "mean": self.mean.clone(), "seen": self.seen, "square": self.square}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "NodeStore":
        """Intention: the nodes back as they were kept."""
        store = cls(int(kept["width"]), device)
        names = [str(n) for n in kept["names"]]
        store._grow(len(names))
        n = len(names)
        store.names, store.at = names, {name: k for k, name in enumerate(names)}
        for key in ("w", "b", "taken", "agree", "disagree"):
            getattr(store, key)[:n] = torch.as_tensor(kept[key])
        store.lessons = int(kept.get("lessons", 0))
        if kept.get("said_yes") is not None:
            store.said_yes[:n] = torch.as_tensor(kept["said_yes"])
            store.said_no[:n] = torch.as_tensor(kept["said_no"])
        elif store.lessons == 0:
            # Intention (BUILD_LOG 2255): kept before the both-sides rule and never taught by the Eye - every node
            # there took over on teacher "no"s alone; they wait on the teacher again, from their middle.
            store.taken[:n], store.agree[:n], store.disagree[:n] = False, 0, 0
            store.w[:n], store.b[:n] = 0.0, 0.0
        if kept.get("mean") is not None:
            store.mean = torch.as_tensor(kept["mean"]).float().clone()
            store.seen = int(kept.get("seen", 0))
            store.square = float(kept.get("square", 0.0))
        return store


class ActivationNodes(ActivationLayer):
    """Intention (BUILD_LOG 2253): one side's activation (concepts, or actions) by the pairs' own detached nodes
    (NodeStore) - the same calls as the layer it replaces, so every caller is unchanged.
    `among` names whose pairs this side may wake: its own. The layer this replaces (`pair`) is kept as a TEACHER: for a pair whose
    node does not decide yet, the old layer's answer is used, and the node is taught from it each time it is read, so
    what the Eye had learned is not lost while the nodes take over, one pair at a time. A new Eye has no teacher."""

    def __init__(self, role: str, width: int, device: str = "", store: NodeStore | None = None) -> None:
        """Intention: the side's own pairs joined here. (BUILD_LOG 2279: a side reads only its own pairs' nodes - the
        concepts have no node on the action side; the master's order places them there, eye/master_order.py.)"""
        super().__init__(role, width, device)
        self.store = store if store is not None else NodeStore(width, device)
        self.own: list = []
        # Intention (BUILD_LOG 2924): each pair has its own node, so a few can be asked without the rest - what the
        # cascade reads to know it may ask only the concepts the trees say are fed (eye/concept_cycle.py). The old
        # one layer splits its whole among every pair in one read and cannot.
        self.asks_some = True
        # Intention (BUILD_LOG 2924): the same names as a set, made again when their number changed or one was
        # renamed - so a few asked names are checked without going through every name.
        self._owned = None

    def among(self) -> list:
        """Intention: every pair this side may wake - its own."""
        return list(self.own)

    def join(self, name: str) -> None:
        """Intention: the pair gets its node (and the teacher, if there is one, learns its name as before)."""
        if self.pair is not None:
            super().join(name)
        self.store.add(name)
        if str(name) not in self.own:
            self.own.append(str(name))

    def rename(self, old: str, new: str) -> None:
        """Intention: the node, the teacher's place and this side's list follow the new name."""
        super().rename(old, new)
        self.store.rename(old, new)
        self.own = [str(new) if n == str(old) else n for n in self.own]
        self._owned = None

    def _teacher(self, inputs: torch.Tensor, names: list) -> dict:
        """Intention: the old layer's answer for the names whose node does not decide yet, as a node's answer (its
        own even share is the undecided middle) - and each of those nodes taught from it."""
        pair = self.pair
        if pair is None or not getattr(pair, "seen", 0):
            return {}
        waiting = [n for n in names if n in self.store.at and not bool(self.store.taken[self.store.at[n]])
                   and n in pair.classes]
        if not waiting:
            return {}
        shares = pair.read(inputs.float().reshape(1, -1))[0]
        n = len(shares)
        said = {name: min(1.0, float(shares[name]) * n / 2.0) for name in waiting}
        self.store.teach(inputs, waiting, [said[name] >= 0.5 for name in waiting], from_teacher=True)
        return said

    def shares(self, inputs: torch.Tensor, among=None) -> dict:
        """Intention: every pair this side may wake, with how sure its node is (0..1) - or the teacher, for a pair
        whose node does not decide yet. With `among` (BUILD_LOG 2924; Andrew 2026-12-13 13:53: "limit which ones are
        able to fire without previous concepts"), only those of this side's pairs are asked - the ones the trees say
        are fed now (eye/fed.py) - and no other node is read."""
        if among is None:
            names = self.among()
        else:
            if self._owned is None or len(self._owned) != len(self.own):
                self._owned = set(self.own)
            names = [n for n in among if n in self._owned]
        given = self.store.answers(inputs, names)
        given.update(self._teacher(inputs, names))
        return given

    def fires(self, given: dict, name: str, point: float = 1.0) -> bool:
        """Intention: the pair's node says yes - from its undecided middle (half of `point`) up; never a retired one."""
        if not given or name not in given or name == REST or name in self.retired:
            return False
        return float(given[name]) >= float(point) / 2.0

    def pick(self, given: dict, fired: set, point: float = 1.0) -> list:
        """Intention: every pair whose node says yes, not fired in this cascade, not retired - however many."""
        return [name for name in given if name not in fired and self.fires(given, name, point)]

    def signed(self, given: dict, point: float = 1.0) -> dict:
        """Intention: each node's answer around its own undecided middle, -1..1 - each pair's own, never one taken
        from another's (no shares to split)."""
        middle = float(point) / 2.0
        out = {}
        for name, p in given.items():
            if name == REST or name in self.retired:
                continue
            p = float(p)
            out[name] = (p - middle) / (1.0 - middle) if p >= middle else (p - middle) / middle
        return out

    def settle(self, inputs: torch.Tensor, name: str, point: float = 1.0, clock=None) -> int:
        """Intention: the pair's node taught that this state fires it - one exact step; no other node is moved."""
        if str(name) not in self.store.at:
            return 0
        return self.store.teach(inputs, [str(name)], True, point)

    def refuse(self, inputs: torch.Tensor, names: list) -> dict:
        """Intention: the named pairs' nodes taught that this state does NOT fire them - a node has no rest to lose
        to, so where its pair is not must be taught to it. Only a node that says yes here moves."""
        names = [str(n) for n in names if str(n) in self.store.at]
        moved = self.store.teach(inputs, names, False) if names else 0
        return {"nodes_taught": len(names), "nodes_moved": moved}

    def learn(self, inputs: torch.Tensor, wanted: list) -> dict:
        """Intention: the wanted pairs' nodes taught yes; every node that says yes here but is not wanted taught no
        ("rest" wanted: every node that says yes taught no). Each node moves alone."""
        wanted = [str(w) for w in wanted]
        given = self.store.answers(inputs, self.among())
        yes = [w for w in wanted if w != REST and w in self.store.at]
        no = [n for n, p in given.items() if p >= 0.5 and n not in set(yes)]
        moved = self.store.teach(inputs, yes, True) if yes else 0
        moved += self.store.teach(inputs, no, False) if no else 0
        return {"nodes_taught": len(yes) + len(no), "nodes_moved": moved}
