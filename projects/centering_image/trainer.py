# WARP3/projects/centering_image/trainer.py
# Used by: experiment.py; reusable with model adapters implementing train_example.
# Uses: stdlib json, math, hashlib, pathlib.
# Description: Persistent accumulated training block with exposure-aware weighting.
# User intention: Train on all generated attempts, weighted against previous training.
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Protocol


class TrainableModel(Protocol):
    """Adapters supply their own update rule; the block owns evidence and exposure."""
    model_id: str
    def train_example(self, example: dict, weight: float) -> dict: ...
    def loss_example(self, example: dict) -> float: ...


class TrainingBlock:
    """Retain every example and its cumulative use for this specific model lineage."""
    def __init__(self, model_id, examples=None, rounds=0):
        self.model_id = model_id
        self.examples = examples or []
        self.rounds = rounds

    def add(self, tag, image_path, score, readers, sample=None, kind='attempt', tags=None,
            concept_scores=None, concept_tags=None, attached_datasets=None, preemptive_concepts=None,
            visual_operations=None):
        """Deduplicate identical evidence without resetting its previous exposure.

        User intention (Andrew, 2026-09-08):
        "It should add as many tags as it can for later training this should happen in the projects as well"
        """
        raw = Path(image_path).read_bytes()
        identity = hashlib.sha256(raw + tag['tag_id'].encode() + kind.encode()).hexdigest()
        found = next((e for e in self.examples if e['id'] == identity), None)
        if found:
            if tags and "tags" in found:
                found["tags"] = sorted(set(found["tags"] + list(tags)))
            if concept_scores:
                found.setdefault("concept_scores", {}).update(dict(concept_scores))
            if attached_datasets:
                found["attached_datasets"] = sorted(set(found.get("attached_datasets", []) + list(attached_datasets)))
            if preemptive_concepts:
                found["preemptive_concepts"] = sorted(set(found.get("preemptive_concepts", []) + list(preemptive_concepts)))
            if visual_operations:
                found.setdefault("visual_operations", {}).update(dict(visual_operations))
            return found
        if not 0 <= score <= 1:
            raise ValueError('Evidence score must be between zero and one')

        if visual_operations is None:
            try:
                from visual_operations import VisualOperationsAnalyzer
                visual_operations = VisualOperationsAnalyzer.analyze(image_path, tag.get('name', ''))
            except Exception:
                visual_operations = {}

        example = dict(id=identity, tag=tag, image_path=str(Path(image_path).resolve()),
                       score=score, readers=readers, sample=sample, kind=kind,
                       tags=list(tags) if tags else [],
                       concept_scores=dict(concept_scores) if concept_scores else {},
                       concept_tags=list(concept_tags) if concept_tags else [],
                       attached_datasets=list(attached_datasets) if attached_datasets else [],
                       preemptive_concepts=list(preemptive_concepts) if preemptive_concepts else [],
                       visual_operations=dict(visual_operations) if visual_operations else {},
                       presentations=0, trained_mass=0.0, loss_history=[])
        self.examples.append(example)
        return example

    def weights(self, model):
        """Analyze current loss and historical loss reduction per unit of training.

        90% of allocation follows current loss with a bounded plateau factor;
        10% is uniform coverage so low-loss examples are still rehearsed. A
        plateau increases attention at most twofold instead of monopolizing
        the block. This is an explicit experimental policy, not a guarantee
        against local minima.
        """
        import math
        raw = []
        for e in self.examples:
            loss = model.loss_example(e)
            if not math.isfinite(loss) or loss < 0:
                raise ValueError('Adapter loss must be finite and nonnegative')
            recent = e.get('loss_history', [])[-8:]
            spent = sum(h['weight'] for h in recent)
            gain = sum(max(0, h['before']-h['after']) for h in recent)/max(spent, 1e-12)
            plateau = loss/(loss+gain+1e-12) if recent else 0.0
            e['current_loss'] = loss
            e['gain_per_training_mass'] = gain
            e['plateau'] = plateau
            raw.append(loss*(1+plateau))
        total = sum(raw)
        n = len(raw)
        return [0.9*v/total + 0.1/n for v in raw] if total else ([1/n]*n if n else [])

    def train(self, model: TrainableModel, step_budget=8.0, cancel=None, progress=None):
        """Replay the entire accumulated block and account for actual completed updates."""
        if model.model_id != self.model_id:
            raise ValueError('Training exposure belongs to another model adapter')
        weights = self.weights(model)
        receipt = []
        for index, (example, share) in enumerate(zip(self.examples, weights)):
            if cancel and cancel():
                break
            weight = min(1.0, step_budget*share)
            before = example['trained_mass']
            loss_before = model.loss_example(example)
            result = model.train_example(example, weight)
            loss_after = model.loss_example(example)
            example['current_loss'] = loss_after
            example['weight_share'] = share
            example['presentations'] += 1
            example['trained_mass'] += weight
            example.setdefault('loss_history', []).append(dict(before=loss_before, after=loss_after, weight=weight))
            row = dict(example_id=example['id'], share=share, weight=weight,
                       prior_training_mass=before, trained_mass=example['trained_mass'],
                       loss_before=loss_before, loss_after=loss_after,
                       gain_per_training_mass=example['gain_per_training_mass'], plateau=example['plateau'], result=result)
            receipt.append(row)
            if progress:
                progress(index+1, len(self.examples), row)
        self.rounds += 1
        return receipt

    def save(self, path):
        """Preserve raw evidence and exposure with the corresponding model checkpoint."""
        Path(path).write_text(json.dumps(dict(model_id=self.model_id, rounds=self.rounds,
                                             examples=self.examples)), encoding='utf-8')

    @classmethod
    def load(cls, path):
        """Resume the block without pretending reused evidence is new evidence."""
        return cls(**json.loads(Path(path).read_text(encoding='utf-8')))
