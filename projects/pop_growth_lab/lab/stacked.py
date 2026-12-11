# WARP3/projects/pop_growth_lab/lab/stacked.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/stacked.py
#  Used by   : lab/stacked_run.py; tests/test_a_raw_concept_reads_its_modality_concepts.py.
#  Uses      : lab/modalities.py (MODALITIES, POOL, in_turn, road), lab/cost.py (weights_in_use); the Eye's own
#              heads and looks (behemoth_eye/eye/concept_cycle.py sides_of, first_looks, line_of; ladder/looks.py children - rung
#              by rung, BUILD_LOG 2843), its pair
#              (behemoth_eye/pairs/pop_pair.py); torch, numpy.
#  Description:
#    A CONCEPT AS A CONCEPT IN EACH MODALITY, AND ONE RAW CONCEPT ABOVE THEM. The same thing is met in several
#    modalities at once: an instance is one pair of numbers shown as text, a picture, a sound and a 3-D volume, and
#    any of those may be there or not. Two ways of answering whether an instance is the concept:
#      stacked - each modality's own concept pair says how sure it is. IT READS ONLY ITS OWN MODALITY: what that
#                modality's head sees of the piece (its looks, rung by rung down to where every point is seen - the rows the
#                head gives its own adapter),
#                before anything is put into the space all modalities share - so it is as wide as that modality
#                is, not as wide as the shared space (Andrew 2026-12-07 22:53). The raw
#                concept's pair reads only those few numbers - one answer and one "it was there" a modality -
#                and answers for the instance;
#      one     - one network taught on every modality (the way the lab has had since 2026-11-27 17:02); for an
#                instance it answers each piece there and the answers are averaged.
#    Both are read on instances never shown, with every set of modalities there (all four, each alone, each two,
#    each three), and weighed by the weights they use.
#  User intention (Andrew, 2026-12-07 16:14): "We need all modalities to feed into concepts in that modality and then
#    into a higher pair for the raw concept because I don't think their size will allow for us to have them all go
#    into one and keep the system small." (2026-11-27 17:02 he had said the lab and the Eye should use one network a
#    concept, not one a modality; this measures the two side by side.)
# ============================================================================
"""A raw concept read from concepts in each modality, beside one network over every modality."""
from __future__ import annotations

import itertools

import numpy as np
import torch

from .cost import weights_in_use
from .modalities import MODALITIES, POOL, road

NAMES = tuple(MODALITIES)


def rungs_of(sides: dict) -> list:
    """The looks rung by rung, from the first looks down to the rung whose looks see every point.

    Intention (BUILD_LOG 2843, closes 2832.4): a first look reads a whole channel through the retina, so a sound
    of more samples than the retina's points is seen coarser than it is (pitch 0.70 in the lab). The Eye's cascade
    looks closer by halving; here every look whose step is still wider than one point is halved, rung by rung, and
    the looking stops where each look sees every point it covers. Nothing is set: the data's size and the retina
    decide how many rungs there are.
    """
    from behemoth_eye.eye.concept_cycle import first_looks
    from behemoth_eye.eye.ladder.looks import children
    rungs, looks = [], list(first_looks(sides))
    while looks:
        rungs.append(looks)
        wider = [look for look in looks if max(float(s) for s in look.step) > 1.0]
        looks = [child for look in wider
                 for child in children(look, sides[look.side].shape, sides[look.side].ladder.most_rungs(look.channel))]
    return rungs


def own_row(modality: str, data) -> torch.Tensor:
    """Intention: what one modality's own head sees of a piece - the rows its looks give that modality's adapters,
    rung by rung down to where every point is seen (rungs_of): each rung's rows a side at a time, as their mean and
    their spread from look to look (a side's rows are one width; sides of a piece can differ, as each has its own
    adapter), the rungs and sides joined in order - and nothing from the shared space."""
    from behemoth_eye.eye.concept_cycle import line_of, sides_of
    from behemoth_eye.eye.heads.metadata import Metadata
    taken = road().heads.take(modality, np.asarray(data), Metadata(modality))
    sides = sides_of(taken)
    parts = []
    for looks in rungs_of(sides):
        by_side = {}
        for look in looks:
            by_side.setdefault(look.side, []).append(line_of(sides[look.side], look))
        for name in sorted(by_side):
            rows = np.stack(by_side[name])
            # Intention (BUILD_LOG 2843): the rung's rows averaged AND how much they differ from look to look - a
            # wave's pitch is in how its looks differ (each look holds a different part of a cycle), which an
            # average of them cancels; measured, the average alone read pitch from a sound at 0.73.
            parts += [rows.mean(axis=0), rows.std(axis=0)]
    return torch.as_tensor(np.concatenate(parts), dtype=torch.float32)


class ModalityConcept:
    """Intention: a concept in ONE modality - taught and read only on that modality's own rows (own_row); its pair
    as wide as that modality's rows."""

    def __init__(self, rung, modality: str, pool: int = POOL) -> None:
        """Intention: the rung's concept, in one modality; its width found from one piece."""
        base, at, turn = rung.name.partition("@")
        self.rung, self.modality, self.pool, self.classes = rung, modality, int(pool), 2
        self.name = f"{base}/concept[{modality} own]{at}{turn}"
        self.width = int(own_row(modality, MODALITIES[modality](0.0, 0.0, np.random.default_rng(0))).numel())
        self._made = {}

    def network(self, name: str, device: str = ""):
        """Intention: the Eye's concept pair, as wide as this modality's own rows."""
        from behemoth_eye.eye.concepts import IS, IS_NOT
        from behemoth_eye.pairs.fronts import VECTOR
        from behemoth_eye.pairs.pop_pair import PopPair
        return PopPair(f"concept:{name}", [IS, IS_NOT], VECTOR, device, width=self.width).normal

    def pieces(self, seed: int, shown: bool) -> tuple:
        """Intention: (rows, spread) for the taught pool or the pool never shown - all in this modality; made once."""
        key = (int(seed), bool(shown))
        if key not in self._made:
            count = self.pool if shown else max(1, self.pool // 4)
            numbers, plain = self.rung.batch(count, (int(seed) + 1) * (1 if shown else -1))
            draw = np.random.default_rng(abs(int(seed)) * 2 + int(shown))
            rows = [own_row(self.modality, MODALITIES[self.modality](float(a), float(b), draw))
                    for a, b in numbers[:, :2].tolist()]
            said = plain.argmax(1) == self.rung.classes - 1
            self._made[key] = (torch.stack(rows), torch.stack([said.float(), (~said).float()], dim=1))
        return self._made[key]

    def batch(self, rows: int, seed: int) -> tuple:
        """Intention: as the lab's concepts batch - the pool never shown for a seed below nought, else `rows` of the
        taught pool picked by the seed."""
        run_seed = abs(int(seed)) // 1_000_003                                   # fault: ok lab/stuck.py batch_seed's own stride
        inputs, spread = self.pieces(run_seed, seed >= 0)
        if seed < 0:
            return inputs, spread
        pick = torch.randint(0, inputs.shape[0], (int(rows),), generator=torch.Generator().manual_seed(int(seed)))
        return inputs[pick], spread[pick]


def strength(net, rows: torch.Tensor) -> torch.Tensor:
    """Intention: how much more a concept pair says "is" than "is not" for each row (read only)."""
    was = net.model.training
    net.model.train(False)
    try:
        with torch.no_grad():
            said = net.logits(rows.to(net.device)).float().cpu()
    finally:
        net.model.train(was)
    return said[:, 0] - said[:, 1]


class Instances:
    """Intention: instances of a concept - one pair of numbers each, made into a piece in every modality, with
    whether the concept is there. Each piece is kept two ways: its own modality's rows (what a modality's concept
    reads) and its place in the shared space (what the one network reads)."""

    def __init__(self, task, count: int, seed: int) -> None:
        """Intention: `count` instances drawn by the seed from the concept's own rule."""
        numbers, plain = task.rung.batch(int(count), int(seed))
        draw = np.random.default_rng(abs(int(seed)) + 7)
        made = {name: [MODALITIES[name](float(a), float(b), draw) for a, b in numbers[:, :2].tolist()] for name in NAMES}
        self.own = {name: torch.stack([own_row(name, data) for data in made[name]]) for name in NAMES}
        self.shared = {name: torch.stack([road().place(name, data) for data in made[name]]) for name in NAMES}
        self.is_it = torch.as_tensor(plain.argmax(1) == task.rung.classes - 1)

    def said_by(self, nets: dict, own: bool = True) -> torch.Tensor:
        """Intention: [instances, modalities] - each network's strength on each modality's piece, read from the
        modality's own rows (a modality's concept) or from the shared space (the one network)."""
        rows = self.own if own else self.shared
        return torch.stack([strength(nets[name], rows[name]) for name in NAMES], dim=1)


def every_set() -> list:
    """Intention: every set of modalities that can be there - each alone, each two, each three, all four."""
    return [tuple(s) for size in range(1, len(NAMES) + 1) for s in itertools.combinations(range(len(NAMES)), size)]


def raw_inputs(said: torch.Tensor, there: tuple) -> torch.Tensor:
    """Intention: what the raw concept reads for a set there - each modality's answer (nought when it is not there)
    and a one where it is there."""
    mask = torch.zeros(len(NAMES))
    mask[list(there)] = 1.0
    return torch.cat([said * mask, mask.expand(said.shape[0], -1)], dim=1)


class RawPair:
    """Intention: the raw concept's pair - "is" / "is not" read from the modality concepts' answers alone; taught
    until its loss stops falling."""

    def __init__(self) -> None:
        """Intention: two answers from an answer and a "there" for each modality."""
        torch.manual_seed(0)
        self.model = torch.nn.Linear(2 * len(NAMES), 2)

    def weights(self) -> int:
        """Intention: the weights it reads with."""
        return sum(p.numel() for p in self.model.parameters())

    def teach(self, said: torch.Tensor, is_it: torch.Tensor) -> int:
        """Intention: taught on every set of modalities there for every taught instance, until a step no longer
        lowers the loss by a thousandth of itself; how many steps it took."""
        rows = torch.cat([raw_inputs(said, there) for there in every_set()])
        target = (~is_it).long().repeat(len(every_set()))          # 0 is "is", as the pairs answer
        optim = torch.optim.LBFGS(self.model.parameters(), max_iter=20)
        last, steps = None, 0
        while True:
            def loss_now():
                """Intention: the loss on every row, with its slope, for the step."""
                optim.zero_grad()
                loss = torch.nn.functional.cross_entropy(self.model(rows), target)
                loss.backward()
                return loss
            loss = float(optim.step(loss_now).detach())
            steps += 1
            if last is not None and last - loss < last / 1000:
                return steps
            last = loss

    def right(self, said: torch.Tensor, is_it: torch.Tensor, there: tuple) -> float:
        """Intention: the share of instances it names right with this set of modalities there."""
        with torch.no_grad():
            answer = self.model(raw_inputs(said, there)).argmax(1) == 0
        return float((answer == is_it).float().mean())

    def strength(self, said: torch.Tensor, there: tuple) -> torch.Tensor:
        """Intention: signed "is minus is not" answer for each instance with this set of modalities there."""
        with torch.no_grad():
            logits = self.model(raw_inputs(said, there))
        return logits[:, 0] - logits[:, 1]


def master_inputs(said: torch.Tensor, raw_said: torch.Tensor, there: tuple) -> torch.Tensor:
    """Every activated pair's answer and activation bit for the master: all active modality pairs plus the raw pair.

    Intention (Andrew, 2026-12-08; closes 2832.2): every activated pair feeds
    the master — each modality pair that was present contributes (strength, 1)
    and absent ones (0, 0), followed by the activated raw concept pair
    (raw_strength, 1).
    """
    mask = torch.zeros(len(NAMES), dtype=said.dtype, device=said.device)
    mask[list(there)] = 1.0
    n = said.shape[0]
    raw_col = raw_said.reshape(n, 1).to(said.device)
    raw_active = torch.ones((n, 1), dtype=said.dtype, device=said.device)
    return torch.cat([said * mask, mask.expand(n, -1), raw_col, raw_active], dim=1)


class MasterPair:
    """The master reading every activated pair (every active modality pair + the raw pair) through the Eye's own PopPair.

    Intention (Andrew, 2026-12-08; closes 2832.2): built on PopPair (starting
    at one node), taught on every modality subset until cross-entropy stops
    falling by a thousandth of itself.
    """

    # Intention: one PopPair as wide as every pair's IS/IS_NOT plus the raw pair's, started small as every pair is.
    def __init__(self, device: str = "") -> None:
        from behemoth_eye.eye.concepts import IS, IS_NOT
        from behemoth_eye.pairs.fronts import VECTOR
        from behemoth_eye.pairs.pop_pair import PopPair
        self.width = 2 * (len(NAMES) + 1)
        self.pair = PopPair("master:stacked", [IS, IS_NOT], VECTOR, device, width=self.width)

    def weights(self) -> int:
        """Intention: weights in use by the master's pop pair."""
        return weights_in_use(self.pair.normal) + weights_in_use(self.pair.inverse)

    # Intention: the master's input rows: what every pair said, beside the raw pair's strength for the same things.
    def _rows(self, said: torch.Tensor, raw: RawPair, there: tuple) -> torch.Tensor:
        return master_inputs(said, raw.strength(said, there), there)

    def teach(self, said: torch.Tensor, raw: RawPair, is_it: torch.Tensor) -> int:
        """Teach the master from every activated pair across all modality subsets until loss settles."""
        sets = every_set()
        rows = torch.cat([self._rows(said, raw, there) for there in sets], dim=0)
        is_vec = is_it.float().repeat(len(sets))
        spread = torch.stack([is_vec, 1.0 - is_vec], dim=1)
        last, steps = None, 0
        while True:
            self.pair.learn_soft(rows, spread, holdable=[False] * rows.shape[0])
            with torch.no_grad():
                logits = self.pair.normal.logits(rows.to(self.pair.normal.device)).float().cpu()
                loss = float(torch.nn.functional.cross_entropy(logits, (~is_it).long().repeat(len(sets))))
            steps += 1
            if last is not None and abs(last - loss) < last / 1000.0:
                return steps
            last = loss

    def right(self, said: torch.Tensor, raw: RawPair, is_it: torch.Tensor, there: tuple) -> float:
        """Intention: share of instances the master names right when fed every activated pair for `there`."""
        rows = self._rows(said, raw, there).to(self.pair.normal.device)
        with torch.no_grad():
            answer = self.pair.normal.logits(rows).float().cpu().argmax(1) == 0
        return float((answer == is_it).float().mean())


def one_right(said: torch.Tensor, is_it: torch.Tensor, there: tuple) -> float:
    """Intention: the one network's share right with a set there - its answers on the pieces there, averaged."""
    answer = said[:, list(there)].mean(1) > 0
    return float((answer == is_it).float().mean())


def compared(nets: dict, one, raw: RawPair, held: Instances, master: MasterPair | None = None) -> dict:
    """Intention: all ways on the instances never shown - right with all there, with one there (the mean over the
    four), over every set; and each way's weights."""
    stacked_said, one_said = held.said_by(nets), held.said_by({name: one for name in NAMES}, own=False)
    sets = every_set()
    singles = [s for s in sets if len(s) == 1]
    every = tuple(range(len(NAMES)))
    mean = lambda values: sum(values) / len(values)
    out = {
        "stacked": {"all_there": raw.right(stacked_said, held.is_it, every),
                    "one_there": mean([raw.right(stacked_said, held.is_it, s) for s in singles]),
                    "every_set": mean([raw.right(stacked_said, held.is_it, s) for s in sets]),
                    "by_modality": {NAMES[s[0]]: raw.right(stacked_said, held.is_it, s) for s in singles},
                    "weights": sum(weights_in_use(nets[name]) for name in NAMES) + raw.weights()},
        "one": {"all_there": one_right(one_said, held.is_it, every),
                "one_there": mean([one_right(one_said, held.is_it, s) for s in singles]),
                "every_set": mean([one_right(one_said, held.is_it, s) for s in sets]),
                "by_modality": {NAMES[s[0]]: one_right(one_said, held.is_it, s) for s in singles},
                "weights": weights_in_use(one)}}
    if master is not None:
        out["master"] = {
            "all_there": master.right(stacked_said, raw, held.is_it, every),
            "one_there": mean([master.right(stacked_said, raw, held.is_it, s) for s in singles]),
            "every_set": mean([master.right(stacked_said, raw, held.is_it, s) for s in sets]),
            "by_modality": {NAMES[s[0]]: master.right(stacked_said, raw, held.is_it, s) for s in singles},
            "weights": sum(weights_in_use(nets[name]) for name in NAMES) + raw.weights() + master.weights(),
        }
    return out
