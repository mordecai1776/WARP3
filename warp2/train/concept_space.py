# WARP2/warp2/train/concept_space.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/concept_space.py
#  Used by   : warp2/train/training_blocks.py, warp2/train/block_pairs.py,
#              warp2/train/block_analyzer.py.
#  Uses      : warp2/util.py (now_iso, sha256_hex); numpy (the pair table); stdlib base64, copy, dataclasses,
#              json, math.
#  Description:
#    Empirical concept space mapping and minimal training block reduction:
#    takes a single saved state of a learner, trains each candidate item
#    multiple times and in combinations from that baseline, maps the resulting
#    concept space shifts and accuracy improvements, weights the training
#    block by measured impact, and cuts the block down to the least needed.
#  User intention (Andrew, 2026-09-26):
#    "it should be done from training results it is to map out the concept
#    space the training is doing and the concept space that the a model
#    improves by through looking at the results of traing each thing several
#    time and then with others in combinations from a single saved stated
#    for each to map out what they will do to said model to weight the
#    training block and find out what things make the most to improve it.
#    Its sould use all of that to make the training blocks. This should
#    also cut that block down to the least needed with this."
# ============================================================================
from __future__ import annotations

import copy
from dataclasses import dataclass, field
import json
import math
from typing import Any, Callable

from warp2.util import now_iso, sha256_hex
from warp2.record.swallowed import noted

SPACE_WIDTH = 256


@dataclass
class ConceptDelta:
    """The measured concept space and performance shift from training one item from a saved state.

    Intention: records the empirical shift in accuracy, loss, and concept
    activation coordinates across repeated trials from an identical baseline.
    """

    item_id: str
    trials: int
    baseline_score: float
    mean_score: float
    gain: float
    concept_shift: list[float] = field(default_factory=list)
    synergies: dict[str, float] = field(default_factory=dict)
    interferences: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Intention: serializable summary for block signals and KG facts."""
        return {
            "item_id": self.item_id,
            "trials": self.trials,
            "baseline_score": round(self.baseline_score, 4),
            "mean_score": round(self.mean_score, 4),
            "gain": round(self.gain, 4),
            "concept_shift_norm": round(math.sqrt(sum(x * x for x in self.concept_shift)), 4) if self.concept_shift else 0.0,
            "synergies": {k: round(v, 4) for k, v in self.synergies.items()},
            "interferences": self.interferences,
        }

    def summary(self, key_of: dict) -> dict[str, Any]:
        """What a block keeps of one item: its own numbers, and its pairs in brief.

        Intention (2026-10-02, measured): as_dict kept every pair keyed by the
        other item's whole id — a model prompt of kilobytes — so a block of
        2,691 items kept millions of prompts and one block line reached
        2.6 GB, filling the machine's memory wherever blocks were read. Here
        the pairs are said in brief (the mean, the best and worst partner by
        short key, how many interfere); every pair's number is kept once, in
        the block's pair table (pair_table).
        """
        values = list(self.synergies.values())
        best = max(self.synergies, key=self.synergies.get) if values else ""
        worst = min(self.synergies, key=self.synergies.get) if values else ""
        return {
            "item_id": self.item_id,
            "trials": self.trials,
            "baseline_score": round(self.baseline_score, 4),
            "mean_score": round(self.mean_score, 4),
            "gain": round(self.gain, 4),
            "concept_shift_norm": round(math.sqrt(sum(x * x for x in self.concept_shift)), 4) if self.concept_shift else 0.0,
            "pairs": len(values),
            "pair_gain_mean": round(sum(values) / len(values), 4) if values else 0.0,
            "best_with": key_of.get(best, ""),
            "worst_with": key_of.get(worst, ""),
            "interferes_with": len(set(self.interferences)),
        }


def short_key(item_id: Any) -> str:
    """Intention: a short, stable name for an item — its id may be a whole prompt."""
    return sha256_hex(str(item_id).encode("utf-8"))[:12]


def pair_table(deltas: dict) -> dict[str, Any]:
    """Every pair's combined gain, once: a square table in half precision, as one base64 string, with the items' short keys in order.

    Intention: the whole concept-space map kept (Andrew, 2026-09-26: "map out
    the concept space the training is doing"), in a form whose size is two
    bytes a pair — 2,691 items is about 19 MB of text, one string, instead of
    gigabytes of dictionaries. A pair never tried is NaN.
    """
    import base64
    import numpy as np
    order = list(deltas)
    where = {item: i for i, item in enumerate(order)}
    table = np.full((len(order), len(order)), np.nan, dtype=np.float16)
    for i, item in enumerate(order):
        for other, value in deltas[item].synergies.items():
            j = where.get(other)
            if j is not None:
                table[i, j] = value
    return {"keys": [short_key(item) for item in order], "dtype": "float16", "shape": [len(order), len(order)],
            "combo_gain": base64.b64encode(table.tobytes()).decode("ascii")}


def read_pair_table(table: dict):
    """Intention: the pair table back as a numpy array (rows and columns in `keys` order)."""
    import base64
    import numpy as np
    raw = base64.b64decode(table["combo_gain"])
    return np.frombuffer(raw, dtype=np.dtype(table.get("dtype", "float16"))).reshape(table["shape"])


class ProxyConceptLearner:
    """A lightweight concept-space learner used to simulate and map training results from a saved state.

    Intention: provides reproducible gradient/step simulation over 256-dimensional
    concept space representations, allowing single-state saved rollouts and
    combination trials on any candidate data before permanent recording.
    """

    def __init__(self, width: int = SPACE_WIDTH) -> None:
        """Intention: dimension of the concept space projection."""
        self.width = int(width)
        self.weights = [0.0] * self.width

    def save_state(self) -> list[float]:
        """Intention: copy the current concept space weights as the baseline state."""
        return list(self.weights)

    def restore_state(self, saved: list[float]) -> None:
        """Intention: restore concept space weights back to the saved state."""
        self.weights = list(saved)

    def _hash_feat(self, text: str) -> list[int]:
        """Intention: hash token string deterministically into active concept coordinates."""
        import hashlib
        h = hashlib.sha256(str(text).encode("utf-8")).digest()
        return [b % self.width for b in h[:16]]

    def learn(self, input_data: Any, target_data: Any = None) -> None:
        """Intention: learn one item by updating concept space weights."""
        feats = self._hash_feat(str(input_data))
        target_sign = 1.0 if str(target_data).lower() not in ("wrong", "defect", "fail", "0", "negative") else -1.0
        for f in feats:
            self.weights[f] += 0.1 * target_sign
            self.weights[f] = max(-5.0, min(5.0, self.weights[f]))

    def score(self, input_data: Any, target_data: Any = None) -> float:
        """Intention: score probability/confidence of correct classification in concept space."""
        feats = self._hash_feat(str(input_data))
        val = sum(self.weights[f] for f in feats) / len(feats)
        target_sign = 1.0 if str(target_data).lower() not in ("wrong", "defect", "fail", "0", "negative") else -1.0
        dot = val * target_sign
        return 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, dot))))

    def evaluate_probe(self, probe_set: list[dict[str, Any]]) -> float:
        """Intention: evaluate accuracy over a probe set."""
        if not probe_set:
            return 0.5
        scores = [self.score(p.get("input", p.get("ask", "")), p.get("target", p.get("answer", ""))) for p in probe_set]
        return sum(scores) / len(scores) if scores else 0.5

    def concept_vector(self) -> list[float]:
        """Intention: the 256-dimensional concept space representation vector."""
        return list(self.weights)


class ConceptSpaceMapper:
    """Maps how training moves the concept space and cuts training blocks down to the least needed.

    Intention: executes repeated training trials from a single saved baseline state,
    evaluates single items and combinations against a concept probe set, maps
    the resulting changes in concept space, and isolates the minimal sufficient
    subset of items that yields maximum improvement.
    """

    def __init__(self, space_width: int = SPACE_WIDTH) -> None:
        """Intention: space_width aligns with the shared concept space width."""
        self.space_width = int(space_width)

    def save_state(self, learner: Any) -> Any:
        """Intention: snapshot the learner's complete state before any trials run."""
        if hasattr(learner, "save_state") and callable(learner.save_state):
            return learner.save_state()
        if hasattr(learner, "state_dict") and callable(learner.state_dict):
            return copy.deepcopy(learner.state_dict())
        if hasattr(learner, "copy") and callable(learner.copy):
            return learner.copy()
        if hasattr(learner, "weights"):
            return copy.deepcopy(getattr(learner, "weights"))
        return copy.deepcopy(learner)

    def restore_state(self, learner: Any, saved_state: Any) -> None:
        """Intention: restore the learner back to the identical baseline state."""
        if hasattr(learner, "restore_state") and callable(learner.restore_state):
            learner.restore_state(saved_state)
        elif hasattr(learner, "load_state_dict") and callable(learner.load_state_dict):
            learner.load_state_dict(copy.deepcopy(saved_state))
        elif hasattr(learner, "weights") and isinstance(saved_state, dict):
            learner.weights = copy.deepcopy(saved_state)

    def evaluate_probe(self, learner: Any, probe_set: list[dict[str, Any]]) -> float:
        """Intention: evaluate accuracy/score of the learner across a concept probe set."""
        if not probe_set:
            return 0.5
        if hasattr(learner, "evaluate_probe") and callable(learner.evaluate_probe):
            return float(learner.evaluate_probe(probe_set))
        if hasattr(learner, "score") and callable(learner.score):
            scores = [float(learner.score(p.get("input", p.get("ask", "")), p.get("target", p.get("answer", "")))) for p in probe_set]
            return sum(scores) / len(scores) if scores else 0.0

        # Default rule for PopPair or classifier: compare prediction against target
        hits = 0
        total = 0
        for probe in probe_set:
            x = probe.get("input", probe.get("ask", ""))
            y = probe.get("target", probe.get("answer", ""))
            if hasattr(learner, "forward") and callable(learner.forward):
                try:
                    pred = learner.forward(x)
                    if hasattr(pred, "argmax"):
                        pred = pred.argmax().item()
                    if str(pred) == str(y):
                        hits += 1
                except Exception as exc:
                    noted("warp2/train/concept_space.py:ConceptSpaceMapper.evaluate_probe", exc)
            elif hasattr(learner, "predict") and callable(learner.predict):
                try:
                    if str(learner.predict(x)) == str(y):
                        hits += 1
                except Exception as exc:
                    noted("warp2/train/concept_space.py:ConceptSpaceMapper.evaluate_probe", exc)
            total += 1
        return hits / max(1, total)

    def measure_concept_vector(self, learner: Any, probe_set: list[dict[str, Any]]) -> list[float]:
        """Intention: map out the concept activation coordinates across the concept space."""
        vec = [0.0] * self.space_width
        if hasattr(learner, "concept_vector") and callable(learner.concept_vector):
            raw = learner.concept_vector()
            if hasattr(raw, "tolist"):
                raw = raw.tolist()
            return [float(x) for x in raw[:self.space_width]]

        # Derive pseudo-projection from probe responses across space width
        for i, probe in enumerate(probe_set):
            idx = i % self.space_width
            x = probe.get("input", probe.get("ask", ""))
            val = len(str(x)) % 10 / 10.0
            vec[idx] = (vec[idx] + val) / 2.0
        return vec

    def _train_one(self, learner: Any, item: Any) -> None:
        """Intention: apply a single training step on the given item."""
        if hasattr(learner, "learn") and callable(learner.learn):
            if isinstance(item, dict):
                learner.learn(item.get("input", item.get("ask", "")), item.get("target", item.get("answer", "")))
            elif hasattr(item, "positive"):
                learner.learn(item.positive, item.negative)
            else:
                learner.learn(item)
        elif hasattr(learner, "train_step") and callable(learner.train_step):
            learner.train_step(item)
        elif hasattr(learner, "teach") and callable(learner.teach):
            learner.teach(item)

    def evaluate_item(
        self,
        learner: Any,
        saved_state: Any,
        item: Any,
        probe_set: list[dict[str, Any]],
        repeats: int = 3,
    ) -> ConceptDelta:
        """Intention: train on one item several times from the single saved state and measure the delta."""
        item_id = str(item.get("id", item.get("name", getattr(item, "block_id", "item"))))
        self.restore_state(learner, saved_state)
        base_score = self.evaluate_probe(learner, probe_set)
        base_vec = self.measure_concept_vector(learner, probe_set)

        scores: list[float] = []
        vec_shifts: list[list[float]] = []

        for _ in range(max(1, int(repeats))):
            self.restore_state(learner, saved_state)
            self._train_one(learner, item)
            sc = self.evaluate_probe(learner, probe_set)
            scores.append(sc)
            v = self.measure_concept_vector(learner, probe_set)
            vec_shifts.append([cur - base for cur, base in zip(v, base_vec)])

        mean_sc = sum(scores) / len(scores)
        gain = mean_sc - base_score

        # Average the concept vector shift across trials
        avg_shift = [
            sum(shift[k] for shift in vec_shifts) / len(vec_shifts)
            for k in range(min(len(base_vec), self.space_width))
        ]

        # Reset back to saved state
        self.restore_state(learner, saved_state)

        return ConceptDelta(
            item_id=item_id,
            trials=repeats,
            baseline_score=base_score,
            mean_score=mean_sc,
            gain=gain,
            concept_shift=avg_shift,
        )

    def evaluate_combinations(
        self,
        learner: Any,
        saved_state: Any,
        items: list[Any],
        probe_set: list[dict[str, Any]],
        individual_deltas: dict[str, ConceptDelta] | None = None,
    ) -> dict[tuple[str, str], float]:
        """Intention: test combinations from the single saved state to detect synergies and interference."""
        synergies: dict[tuple[str, str], float] = {}
        if len(items) < 2:
            return synergies

        deltas = individual_deltas or {
            str(it.get("id", it.get("name", getattr(it, "block_id", i)))): self.evaluate_item(learner, saved_state, it, probe_set, repeats=2)
            for i, it in enumerate(items)
        }

        # Pairwise combination evaluation
        for i in range(len(items)):
            id_i = str(items[i].get("id", items[i].get("name", getattr(items[i], "block_id", i))))
            gain_i = deltas[id_i].gain
            for j in range(i + 1, len(items)):
                id_j = str(items[j].get("id", items[j].get("name", getattr(items[j], "block_id", j))))
                gain_j = deltas[id_j].gain

                # Train both from the single saved state
                self.restore_state(learner, saved_state)
                self._train_one(learner, items[i])
                self._train_one(learner, items[j])
                combo_sc = self.evaluate_probe(learner, probe_set)
                base_sc = deltas[id_i].baseline_score
                combo_gain = combo_sc - base_sc

                # Synergy is excess gain above independent sum
                synergy = combo_gain - (gain_i + gain_j)
                synergies[(id_i, id_j)] = synergy
                deltas[id_i].synergies[id_j] = combo_gain
                deltas[id_j].synergies[id_i] = combo_gain

                # If combination worsens performance significantly, record interference
                if combo_gain < max(gain_i, gain_j) - 0.05:
                    deltas[id_i].interferences.append(id_j)
                    deltas[id_j].interferences.append(id_i)

        self.restore_state(learner, saved_state)
        return synergies

    def cut_to_least_needed(
        self,
        learner: Any,
        saved_state: Any,
        items: list[Any],
        probe_set: list[dict[str, Any]],
        target_ratio: float = 0.95,
    ) -> list[Any]:
        """Intention: cut candidate items down to the minimal subset that achieves max concept space improvement."""
        if not items:
            return []
        if len(items) == 1:
            return items

        # 1. Evaluate all single items from the saved state
        deltas = {}
        for it in items:
            iid = str(it.get("id", it.get("name", getattr(it, "block_id", "it"))))
            deltas[iid] = self.evaluate_item(learner, saved_state, it, probe_set, repeats=2)

        # 2. Sort items by positive concept gain (highest impact first)
        ranked = sorted(items, key=lambda it: deltas[str(it.get("id", it.get("name", getattr(it, "block_id", "it"))))].gain, reverse=True)

        # Filter out purely negative/destructive elements (gain < 0)
        viable = [
            it for it in ranked
            if deltas[str(it.get("id", it.get("name", getattr(it, "block_id", "it"))))].gain >= 0.0
        ]
        if not viable:
            viable = [ranked[0]]  # Keep best available if all negative

        # 3. Greedy subset expansion to find the least needed
        self.restore_state(learner, saved_state)
        base_score = self.evaluate_probe(learner, probe_set)

        # Train on full viable set to find benchmark peak
        for it in viable:
            self._train_one(learner, it)
        max_score = self.evaluate_probe(learner, probe_set)
        max_gain = max_score - base_score

        if max_gain <= 0.0:
            self.restore_state(learner, saved_state)
            return [viable[0]]

        threshold_gain = max_gain * float(target_ratio)
        current_set: list[Any] = []
        current_gain = 0.0

        for it in viable:
            trial_set = current_set + [it]
            self.restore_state(learner, saved_state)
            for selected in trial_set:
                self._train_one(learner, selected)
            score = self.evaluate_probe(learner, probe_set)
            gain = score - base_score
            # Monotone submodular selection: accept if marginal gain is non-negative
            if not current_set or gain >= current_gain:
                current_set = trial_set
                current_gain = gain
            if current_gain >= threshold_gain:
                break  # Cut achieved: target ratio of max gain achieved

        self.restore_state(learner, saved_state)
        return current_set or [viable[0]]

    def make_training_block(
        self,
        learner: Any,
        candidate_items: list[Any],
        probe_set: list[dict[str, Any]],
        domain: str,
        subject: str,
        intent: str,
    ) -> Any:
        """Intention: run trials from saved state, cut down to least needed, weight by empirical gain, and build block."""
        from warp2.train.training_blocks import UniversalTrainingBlock

        saved_state = self.save_state(learner)

        # 1. Map single items
        deltas = {}
        for it in candidate_items:
            iid = str(it.get("id", it.get("name", getattr(it, "block_id", "it"))))
            deltas[iid] = self.evaluate_item(learner, saved_state, it, probe_set, repeats=3)

        # 2. Evaluate combinations
        self.evaluate_combinations(learner, saved_state, candidate_items, probe_set, individual_deltas=deltas)

        # 3. Cut down to least needed
        minimal_items = self.cut_to_least_needed(learner, saved_state, candidate_items, probe_set)

        # 4. Measure total gain achieved by the minimal set
        self.restore_state(learner, saved_state)
        base_score = self.evaluate_probe(learner, probe_set)
        for it in minimal_items:
            self._train_one(learner, it)
        final_score = self.evaluate_probe(learner, probe_set)
        net_gain = final_score - base_score
        self.restore_state(learner, saved_state)

        # 5. Derive empirical weight
        # Bounded weight: base 1.0 + empirical gain multiplier
        derived_weight = max(0.1, min(8.0, 1.0 + (net_gain * 5.0)))

        # 6. Build the minimal block
        bid = sha256_hex(f"concept_mapped:{subject}:{now_iso()}".encode())[:16]
        pos_footprint = {
            "items": [it if isinstance(it, dict) else str(it) for it in minimal_items],
            "item_count": len(minimal_items),
            "original_count": len(candidate_items),
            "net_gain": round(net_gain, 4),
        }
        neg_boundary = {
            "flaw": "pruned_ineffective_or_interfering_subsets",
            "pruned_items": [
                str(it.get("id", getattr(it, "block_id", "item")))
                for it in candidate_items if it not in minimal_items
            ],
        }
        signals = {
            "concept_space_map": {iid: d.as_dict() for iid, d in deltas.items()},
            "net_gain": round(net_gain, 4),
            "cut_ratio": round(len(minimal_items) / max(1, len(candidate_items)), 3),
        }
        features = {
            "concept_space_gain": float(net_gain),
            "minimal_item_count": float(len(minimal_items)),
            "compression_ratio": float(len(minimal_items) / max(1, len(candidate_items))),
        }

        block = UniversalTrainingBlock(
            block_id=bid,
            domain=domain,
            subject=subject,
            intent=f"{intent} [Pruned {len(candidate_items)} -> {len(minimal_items)} items; Gain: +{net_gain:.2%}]",
            positive=pos_footprint,
            negative=neg_boundary,
            weight=derived_weight,
            features=features,
            signals=signals,
            provenance={"empirical_training_mapped": True, "saved_state_baseline": True},
        )
        return block
