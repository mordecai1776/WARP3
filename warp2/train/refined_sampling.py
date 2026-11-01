# WARP2/warp2/train/refined_sampling.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/refined_sampling.py
#  Used by   : warp2/train/block_pairs.py, warp2/train/training_blocks.py.
#  Uses      : warp2/util.py (now_iso, sha256_hex); stdlib dataclasses, json,
#              math, random.
#  Description:
#    Refined training history, movement scoring, repetitive data detection,
#    and stratified distribution sampling across training types and levels.
#  User intention (Andrew, 2026-09-26):
#    "We need to build out a system that refines the training down to what is
#    useful for improvement. This should take the current estamate of
#    improvement and the training data should get a tag that is updated that
#    has the history of training that can be used to give a score of sorts of
#    how much the data moves things and what it moves. This should give a sign
#    of repetive data to where we can take a swaft of all of the training
#    types and levels with a tested distribution that we can gather over time
#    by random sampeling to where we can use the least amount to get the most
#    stable and improveing training."
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Any

from warp2.util import now_iso
from warp2.record.swallowed import noted


@dataclass
class TrainingHistoryTag:
    """Carries the historical training trace of a block: movement magnitude, moved concepts, and saturation.

    Intention: tracks how many times the data has been trained, how much it moves things,
    what concepts it moves, its current utility score, and whether it has become repetitive.
    """

    train_count: int = 0
    last_trained_at: str = ""
    movement_magnitude: float = 0.0
    moved_concepts: list[str] = field(default_factory=list)
    cumulative_displacement: float = 0.0
    movement_score: float = 1.0
    is_repetitive: bool = False
    saturation_level: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        """Intention: serializable summary for block signals and KG facts."""
        return {
            "train_count": self.train_count,
            "last_trained_at": self.last_trained_at,
            "movement_magnitude": round(self.movement_magnitude, 4),
            "moved_concepts": self.moved_concepts,
            "cumulative_displacement": round(self.cumulative_displacement, 4),
            "movement_score": round(self.movement_score, 4),
            "is_repetitive": self.is_repetitive,
            "saturation_level": round(self.saturation_level, 4),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrainingHistoryTag:
        """Intention: instantiate from dictionary payload."""
        return cls(
            train_count=int(data.get("train_count", 0)),
            last_trained_at=str(data.get("last_trained_at", "")),
            movement_magnitude=float(data.get("movement_magnitude", 0.0)),
            moved_concepts=list(data.get("moved_concepts", [])),
            cumulative_displacement=float(data.get("cumulative_displacement", 0.0)),
            movement_score=float(data.get("movement_score", 1.0)),
            is_repetitive=bool(data.get("is_repetitive", False)),
            saturation_level=float(data.get("saturation_level", 0.0)),
        )


class TypeLevelClassifier:
    """Classifies training blocks into a (type, level) grid across modalities and complexity tiers.

    Intention: classifies every block by its training type (code, logic, visual, game, fleet, project)
    and difficulty level (1 to 4) so training can sample a balanced distribution across all levels.
    """

    @staticmethod
    def classify_type(block: Any) -> str:
        """Intention: identify the primary domain/modality type of the block."""
        dom = str(getattr(block, "domain", "") or "").lower()
        mod = str(getattr(block, "modality", "") or "").lower()
        if dom in ("code", "algorithms") or mod == "code":
            return "code"
        if dom in ("logic", "formal_reasoning") or mod == "logic":
            return "logic"
        if dom in ("visual", "images", "spatial") or mod in ("visual", "image", "spatial_3d"):
            return "visual"
        if dom in ("game", "games", "reinforcement") or mod == "action":
            return "game"
        if dom in ("fleet", "model_eval") or "fleet" in dom:
            return "fleet"
        if dom in ("project", "build") or "project" in dom:
            return "project"
        return "general"

    @staticmethod
    def classify_level(block: Any) -> int:
        """Intention: determine complexity level from 1 (basic) to 4 (expert/composite)."""
        feats = getattr(block, "features", {}) or {}
        signals = getattr(block, "signals", {}) or {}
        ops = signals.get("operations", [])
        op_count = len(ops) if isinstance(ops, list) else 0

        # Check explicit AST / code metrics
        ast_nodes = int(feats.get("ast_node_count", 0))
        branching = int(feats.get("branching_factor", 0))
        if ast_nodes > 80 or branching >= 6:
            return 4
        if ast_nodes > 40 or branching >= 3:
            return 3
        if ast_nodes > 12 or branching >= 2:
            return 2
        if 0 < ast_nodes <= 12 and branching <= 1:
            return 1

        # Check proof steps (logic)
        proof_steps = int(feats.get("proof_steps", 0))
        if proof_steps > 10:
            return 4
        if proof_steps > 5:
            return 3
        if proof_steps > 2:
            return 2
        if 0 < proof_steps <= 2:
            return 1

        # Check visual metrics
        pixels = int(feats.get("pixel_count", 0))
        if pixels > 500000:
            return 3
        if pixels > 200000:
            return 2
        if 0 < pixels <= 200000:
            return 1

        # Check positive payload
        pos = getattr(block, "positive", {}) or {}
        if isinstance(pos, str):
            lines = len(pos.splitlines())
            if lines > 30 or op_count > 6:
                return 4
            if lines > 15 or op_count > 3:
                return 3
            if lines > 5 or op_count > 1:
                return 2
            return 1

        if isinstance(pos, dict):
            if "level" in pos:
                try:
                    lvl = int(pos["level"])
                    return max(1, min(4, lvl))
                except (ValueError, TypeError):
                    pass
            if "proof_steps" in pos:
                try:
                    p = int(pos["proof_steps"])
                    if p > 10:
                        return 4
                    if p > 5:
                        return 3
                    if p > 2:
                        return 2
                    return 1
                except (ValueError, TypeError):
                    pass
            if "trajectory_length" in pos:
                try:
                    tl = int(pos["trajectory_length"])
                    if tl > 100:
                        return 4
                    if tl > 20:
                        return 3
                    if tl > 5:
                        return 2
                    return 1
                except (ValueError, TypeError):
                    pass
            if "code" in pos and isinstance(pos["code"], str):
                lines = len(pos["code"].splitlines())
                if lines > 30 or op_count > 6:
                    return 4
                if lines > 15 or op_count > 3:
                    return 3
                if lines > 5 or op_count > 1:
                    return 2
                return 1
            if "proof" in pos and isinstance(pos["proof"], str):
                steps = len(pos["proof"].splitlines())
                if steps > 8:
                    return 4
                if steps > 4:
                    return 3
                if steps > 2:
                    return 2
                return 1
            if "trajectory" in pos and isinstance(pos["trajectory"], list):
                length = len(pos["trajectory"])
                if length > 20:
                    return 4
                if length > 10:
                    return 3
                if length > 3:
                    return 2
                return 1

        complexity = float(feats.get("complexity_score", feats.get("complexity", 0.0)))
        if complexity >= 0.8:
            return 4
        if complexity >= 0.55:
            return 3
        if complexity >= 0.3:
            return 2
        return 1

    @classmethod
    def cell(cls, block: Any) -> tuple[str, int]:
        """Intention: returns the (type, level) coordinates for the block."""
        return cls.classify_type(block), cls.classify_level(block)


class RefinedDistributionSampler:
    """Maintains a tested distribution across training types and levels and samples minimal stable swaths.

    Intention: gathers training data over time by random sampling across all types and levels,
    weighting by movement score and deprioritizing repetitive data so the least amount of data
    produces the most stable and improving training.
    """

    def __init__(self, store: Any = None) -> None:
        """Intention: store allows asserting updated training history facts directly into the Knowledge Graph."""
        self.store = store
        self.classifier = TypeLevelClassifier()

    def get_or_create_history(self, block: Any) -> TrainingHistoryTag:
        """Intention: retrieve existing training history tag or initialize fresh."""
        signals = getattr(block, "signals", {})
        if isinstance(signals, dict) and "training_history" in signals:
            hist_data = signals["training_history"]
            if isinstance(hist_data, dict):
                return TrainingHistoryTag.from_dict(hist_data)
            if isinstance(hist_data, TrainingHistoryTag):
                return hist_data

        bid = getattr(block, "block_id", "")
        if self.store is not None and bid:
            try:
                facts = self.store.current(subject=f"block:{bid}")
                attrs = {f.get("attr"): f.get("value") for f in facts if f.get("attr")}
                if "train_count" in attrs:
                    return TrainingHistoryTag(
                        train_count=int(attrs.get("train_count", 0)),
                        last_trained_at=str(attrs.get("last_trained_at", "")),
                        movement_magnitude=float(attrs.get("movement_magnitude", 0.0)),
                        moved_concepts=[c.strip() for c in str(attrs.get("moved_concepts", "")).split(",") if c.strip()],
                        cumulative_displacement=float(attrs.get("cumulative_displacement", 0.0)),
                        movement_score=float(attrs.get("movement_score", 1.0)),
                        is_repetitive=str(attrs.get("is_repetitive", "False")).lower() in ("true", "1"),
                        saturation_level=float(attrs.get("saturation_level", 0.0)),
                    )
            except Exception as exc:
                noted("warp2/train/refined_sampling.py:RefinedDistributionSampler.get_or_create_history", exc)

        initial_score = float(getattr(block, "weight", 1.0))
        return TrainingHistoryTag(movement_score=max(0.1, min(1.0, initial_score)))

    def update_block_history(
        self,
        block: Any,
        movement_magnitude: float,
        moved_concepts: list[str] | None = None,
        gain: float = 0.0,
    ) -> TrainingHistoryTag:
        """Intention: update block training history, compute movement score, flag repetitive data, and persist to Store."""
        history = self.get_or_create_history(block)
        history.train_count += 1
        history.last_trained_at = now_iso()
        history.movement_magnitude = float(movement_magnitude)
        history.cumulative_displacement += float(movement_magnitude)

        if moved_concepts:
            for c in moved_concepts:
                if c not in history.moved_concepts:
                    history.moved_concepts.append(c)

        if history.train_count >= 3 and history.movement_magnitude < 0.05:
            history.saturation_level = min(1.0, history.saturation_level + 0.3)
        elif history.movement_magnitude >= 0.10:
            history.saturation_level = max(0.0, history.saturation_level - 0.3)

        history.is_repetitive = history.saturation_level >= 0.7 or (history.train_count >= 5 and history.movement_magnitude < 0.03)

        base_utility = max(0.05, min(1.0, history.movement_magnitude * 2.0 + max(0.0, gain * 3.0)))
        history.movement_score = max(0.01, min(1.0, base_utility * (1.0 - (0.85 * history.saturation_level))))

        if hasattr(block, "signals") and isinstance(block.signals, dict):
            block.signals["training_history"] = history.as_dict()
        if hasattr(block, "features") and isinstance(block.features, dict):
            block.features["movement_score"] = history.movement_score
            block.features["is_repetitive"] = 1.0 if history.is_repetitive else 0.0
            block.features["saturation_level"] = history.saturation_level

        bid = getattr(block, "block_id", "")
        if self.store is not None and bid:
            node_key = f"block:{bid}"
            try:
                self.store.assert_fact(node_key, "has", attr="train_count", value=str(history.train_count))
                self.store.assert_fact(node_key, "has", attr="last_trained_at", value=history.last_trained_at)
                self.store.assert_fact(node_key, "has", attr="movement_score", value=str(round(history.movement_score, 4)))
                self.store.assert_fact(node_key, "has", attr="is_repetitive", value=str(history.is_repetitive))
                if history.moved_concepts:
                    self.store.assert_fact(node_key, "has", attr="moved_concepts", value=",".join(history.moved_concepts[:10]))
            except Exception as exc:
                noted("warp2/train/refined_sampling.py:RefinedDistributionSampler.update_block_history", exc)

        return history

    def sample_swath(
        self,
        blocks: list[Any],
        count: int = 16,
        target_distribution: dict[tuple[str, int], float] | None = None,
        random_seed: int | None = None,
    ) -> list[Any]:
        """Intention: sample a minimal, diverse, non-repetitive swath of blocks across all types and levels."""
        if not blocks:
            return []
        if len(blocks) <= count:
            return list(blocks)

        rng = random.Random(random_seed)

        cells: dict[tuple[str, int], list[Any]] = {}
        histories: dict[str, TrainingHistoryTag] = {}
        for b in blocks:
            cell = self.classifier.cell(b)
            cells.setdefault(cell, []).append(b)
            bid = getattr(b, "block_id", str(id(b)))
            histories[bid] = self.get_or_create_history(b)

        active_cells = sorted(cells.keys())
        if not active_cells:
            return blocks[:count]

        # Precompute weights for each block in each cell
        cell_weights: dict[tuple[str, int], list[float]] = {}
        for cell in active_cells:
            weights = []
            for b in cells[cell]:
                bid = getattr(b, "block_id", str(id(b)))
                h = histories[bid]
                rep_factor = 0.05 if h.is_repetitive else 1.0
                w = max(0.01, h.movement_score * rep_factor * float(getattr(b, "weight", 1.0)))
                weights.append(w)
            cell_weights[cell] = weights

        chosen: list[Any] = []
        chosen_ids = set()

        # Stratified round-robin across all active cells for balanced distribution
        available_cells = list(active_cells)
        # Deterministic or random shuffle of cell order
        rng.shuffle(available_cells)

        while available_cells and len(chosen) < count:
            to_remove = []
            for cell in list(available_cells):
                if len(chosen) >= count:
                    break
                cell_blocks = cells[cell]
                weights = cell_weights[cell]
                unselected = [(b, w) for b, w in zip(cell_blocks, weights)
                              if getattr(b, "block_id", str(id(b))) not in chosen_ids]
                if not unselected:
                    to_remove.append(cell)
                    continue
                cand_blocks, cand_weights = zip(*unselected)
                try:
                    pick = rng.choices(cand_blocks, weights=cand_weights, k=1)[0]
                except ValueError:
                    pick = cand_blocks[0]
                pid = getattr(pick, "block_id", str(id(pick)))
                chosen_ids.add(pid)
                chosen.append(pick)
            for c in to_remove:
                if c in available_cells:
                    available_cells.remove(c)

        if len(chosen) < count:
            remaining = [b for b in blocks if getattr(b, "block_id", str(id(b))) not in chosen_ids]
            remaining_ranked = sorted(
                remaining,
                key=lambda b: (
                    not histories[getattr(b, "block_id", str(id(b)))].is_repetitive,
                    histories[getattr(b, "block_id", str(id(b)))].movement_score * float(getattr(b, "weight", 1.0))
                ),
                reverse=True
            )
            for r in remaining_ranked:
                chosen.append(r)
                if len(chosen) >= count:
                    break

        return chosen
