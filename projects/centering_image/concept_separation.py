# WARP2/projects/centering_image/concept_separation.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/concept_separation.py
#  Used by   : continuous loop, visual learning, dataset curator, readers.
#  Uses      : concept_terms (discover_known_datasets, tag_and_attach_concepts),
#              spaces (atomic).
#  Description:
#    Concept separation analytics, disentanglement scoring, and regular score
#    updating across training datasets and visual references.
#  User intention (Andrew, 2026-09-26):
#    "when ever data is got for a dataset or training it should have the models
#    try to see if can be attached to any known dataset. This should be done
#    with tags on the data. This should include things is does not have datasets
#    for to act as a preimptive measure. So if getting images for a cat and the
#    reader or readers see anything else in that image it should be tagged with
#    it with its cofidence score. This will act as data for later concept
#    sepration and these scores should be updated reguarly."
# ============================================================================
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from concept_terms import discover_known_datasets, tag_and_attach_concepts
from spaces import atomic

log = logging.getLogger(__name__)


class ConceptSeparationStore:
    """Retains multi-concept visual evidence per image to power concept separation and dataset attachment."""

    _instances: dict[str, "ConceptSeparationStore"] = {}

    def __init__(self, state_dir: Path | str | None = None) -> None:
        self.state_dir = Path(state_dir).resolve() if state_dir else Path("./state").resolve()
        self.store_path = self.state_dir / "centering_image" / "concept_separation.json"
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.records: dict[str, dict[str, Any]] = {}
        self.load()

    @classmethod
    def instance(cls, state_dir: Path | str | None = None) -> "ConceptSeparationStore":
        key = str(Path(state_dir).resolve()) if state_dir else "default"
        if key not in cls._instances:
            cls._instances[key] = cls(state_dir)
        return cls._instances[key]

    def record_observation(
        self,
        image_id: str,
        path: Path | str,
        subject: str,
        concept_scores: Mapping[str, float] | Sequence[dict[str, Any]],
        attached_datasets: Sequence[str] | None = None,
        preemptive_concepts: Sequence[str] | None = None,
        readers: Sequence[str] | None = None,
        save: bool = True,
    ) -> dict[str, Any]:
        """Record an observed image's detected concepts, confidence scores, and dataset attachments.

        Intention (Remy 2026-11-01): `save=False` lets a caller that records many at once write the store once at
        the end (update_all) - written per observation, the whole store was rewritten for every sample, and the
        practice turn's late dumps (05:49, 07:42) were inside that json.dump.
        """
        attached_info = tag_and_attach_concepts(
            concept_scores, state_dir=self.state_dir
        )
        record = {
            "id": str(image_id),
            "path": str(Path(path).resolve()) if path else "",
            "subject": str(subject).strip().lower(),
            "concept_scores": attached_info["concept_scores"],
            "concept_tags": attached_info["concept_tags"],
            "attached_datasets": attached_info["attached_datasets"] or list(attached_datasets or ()),
            "preemptive_concepts": attached_info["preemptive_concepts"] or list(preemptive_concepts or ()),
            "readers": list(readers or ()),
            "updated_at": time.time(),
        }
        self.records[str(image_id)] = record
        if save:
            self.save()
        return record

    def co_occurrences(self, concept_a: str, concept_b: str, threshold: float = 0.4) -> dict[str, Any]:
        """Measure how often and how strongly two concepts co-occur across all recorded data."""
        ca = " ".join(concept_a.lower().split())
        cb = " ".join(concept_b.lower().split())

        count_both = 0
        count_a_only = 0
        count_b_only = 0
        joint_confidences = []

        for rec in self.records.values():
            scores = rec.get("concept_scores", {})
            score_a = scores.get(ca, 0.0)
            score_b = scores.get(cb, 0.0)

            has_a = score_a >= threshold
            has_b = score_b >= threshold

            if has_a and has_b:
                count_both += 1
                joint_confidences.append(score_a * score_b)
            elif has_a:
                count_a_only += 1
            elif has_b:
                count_b_only += 1

        avg_joint = (
            round(sum(joint_confidences) / len(joint_confidences), 3)
            if joint_confidences
            else 0.0
        )
        return {
            "concept_a": ca,
            "concept_b": cb,
            "count_both": count_both,
            "count_a_only": count_a_only,
            "count_b_only": count_b_only,
            "joint_confidence": avg_joint,
        }

    def separation_score(self, concept_a: str, concept_b: str, threshold: float = 0.4) -> float:
        """Calculate separability between two concepts from 0.0 (completely entangled) to 1.0 (independent).

        Separability = (count_a_only + count_b_only) / (count_both + count_a_only + count_b_only)
        """
        co = self.co_occurrences(concept_a, concept_b, threshold=threshold)
        total = co["count_both"] + co["count_a_only"] + co["count_b_only"]
        if total == 0:
            return 1.0  # Unobserved together is treated as non-conflicted
        unentangled = co["count_a_only"] + co["count_b_only"]
        return round(unentangled / total, 3)

    def isolate_examples(
        self,
        target_concept: str,
        avoid_concepts: Sequence[str] | None = None,
        min_confidence: float = 0.5,
        max_avoid_confidence: float = 0.3,
    ) -> list[dict[str, Any]]:
        """Find clean training examples of target_concept where entangled avoid_concepts are absent."""
        tc = " ".join(target_concept.lower().split())
        avoids = [" ".join(a.lower().split()) for a in (avoid_concepts or ())]

        clean_examples = []
        for rec in self.records.values():
            scores = rec.get("concept_scores", {})
            if scores.get(tc, 0.0) < min_confidence:
                continue

            # Check avoid concepts
            has_avoid = any(scores.get(ac, 0.0) > max_avoid_confidence for ac in avoids)
            if not has_avoid:
                clean_examples.append(rec)

        # Sort by target concept confidence descending
        clean_examples.sort(key=lambda r: r.get("concept_scores", {}).get(tc, 0.0), reverse=True)
        return clean_examples

    def preemptive_dataset_proposals(
        self,
        min_count: int = 2,
        min_avg_confidence: float = 0.6,
    ) -> list[dict[str, Any]]:
        """Identify concepts that have frequent high-confidence preemptive tags and are ripe for dataset creation."""
        candidates: dict[str, list[dict[str, Any]]] = {}

        for rec in self.records.values():
            preemptives = rec.get("preemptive_concepts", [])
            scores = rec.get("concept_scores", {})
            for p in preemptives:
                conf = scores.get(p, 0.0)
                if conf >= 0.4:
                    candidates.setdefault(p, []).append({
                        "image_id": rec.get("id"),
                        "path": rec.get("path"),
                        "confidence": conf,
                    })

        proposals = []
        for concept, occurrences in candidates.items():
            if len(occurrences) >= min_count:
                avg_conf = sum(o["confidence"] for o in occurrences) / len(occurrences)
                if avg_conf >= min_avg_confidence:
                    proposals.append({
                        "concept": concept,
                        "sample_count": len(occurrences),
                        "avg_confidence": round(avg_conf, 3),
                        "suggested_dataset_name": f"curated_{concept.replace(' ', '_')}",
                        "samples": occurrences,
                    })

        proposals.sort(key=lambda p: (p["sample_count"], p["avg_confidence"]), reverse=True)
        return proposals

    def disentanglement_weights(
        self,
        example_concept_scores: Mapping[str, float],
        target_concept: str,
    ) -> float:
        """Compute training weight penalty if an example is contaminated with entangled concepts."""
        tc = " ".join(target_concept.lower().split())
        target_conf = example_concept_scores.get(tc, 0.0)
        if target_conf <= 0.0:
            return 0.1

        # Check other concepts in this sample and penalize if they are heavily entangled
        penalty = 0.0
        for other, conf in example_concept_scores.items():
            if other == tc or conf < 0.4:
                continue
            sep = self.separation_score(tc, other)
            if sep < 0.5:
                # Strong entanglement with another concept
                penalty += (1.0 - sep) * conf * 0.4

        weight = max(0.2, min(1.0, 1.0 - penalty))
        return round(weight, 3)

    def save(self) -> None:
        """Persist records atomically."""
        try:
            atomic(self.store_path, {"records": self.records, "saved_at": time.time()})
        except Exception as exc:
            log.warning("Could not persist concept separation store: %s", exc)

    def load(self) -> None:
        """Load records from disk."""
        if self.store_path.is_file():
            try:
                data = json.loads(self.store_path.read_text(encoding="utf-8"))
                self.records = data.get("records", {})
            except Exception as exc:
                log.warning("Could not read concept separation store: %s", exc)
                self.records = {}


class ConceptScoreUpdater:
    """Regularly updates concept scores, re-evaluates readers, and attaches data to new datasets."""

    @staticmethod
    def update_all(
        state_dir: Path | str | None = None,
        root_dir: Path | str | None = None,
        readers: Sequence[Any] | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        """Perform a comprehensive update pass across visual ledger references and curated datasets."""
        state_path = Path(state_dir).resolve() if state_dir else Path("./state").resolve()
        root_path = Path(root_dir).resolve() if root_dir else state_path.parent
        known_datasets = discover_known_datasets(state_path, root_path)

        store = ConceptSeparationStore.instance(state_path)
        updated_references = 0
        newly_attached = 0

        # 1. Update references in Visual Learning ledger
        ledger_file = state_path / "centering_image" / "ledger.json"
        if ledger_file.is_file():
            try:
                ledger_data = json.loads(ledger_file.read_text(encoding="utf-8"))
                refs = ledger_data.get("references", {})
                for ident, ref in refs.items():
                    scores = ref.get("concept_scores") or {}
                    # If scores are empty or missing, derive from existing tags
                    if not scores:
                        base_score = float(ref.get("reader_score", 0.8))
                        for t in ref.get("tags", []):
                            scores[t] = base_score
                    if scores:
                        attached_info = tag_and_attach_concepts(
                            scores, known_datasets=known_datasets
                        )
                        prev_attached = set(ref.get("attached_datasets", []))
                        curr_attached = set(attached_info["attached_datasets"])
                        if curr_attached - prev_attached:
                            newly_attached += len(curr_attached - prev_attached)

                        ref["concept_scores"] = attached_info["concept_scores"]
                        ref["concept_tags"] = attached_info["concept_tags"]
                        ref["attached_datasets"] = attached_info["attached_datasets"]
                        ref["preemptive_concepts"] = attached_info["preemptive_concepts"]
                        ref["tags"] = attached_info["tags"]

                        # Record in separation store
                        store.record_observation(
                            image_id=ident,
                            path=ref.get("path", ""),
                            subject=ref.get("subject", ""),
                            concept_scores=attached_info["concept_scores"],
                            attached_datasets=attached_info["attached_datasets"],
                            preemptive_concepts=attached_info["preemptive_concepts"],
                            save=False,
                        )
                        updated_references += 1

                atomic(ledger_file, ledger_data)
            except Exception as exc:
                log.warning("ConceptScoreUpdater error processing ledger: %s", exc)

        # 2. Update datasets in state/datasets/
        datasets_dir = state_path / "datasets"
        updated_datasets = 0
        if datasets_dir.is_dir():
            for d in datasets_dir.iterdir():
                if not d.is_dir():
                    continue
                manifest_file = d / "dataset_manifest.json"
                if manifest_file.is_file():
                    try:
                        mdata = json.loads(manifest_file.read_text(encoding="utf-8"))
                        topic = mdata.get("dataset_name", "").replace("curated_", "").replace("_", " ")
                        # Process train samples
                        for s in mdata.get("train_samples", []):
                            p = s.get("image_path")
                            if p and Path(p).is_file():
                                digest = hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                s_scores = s.get("concept_scores") or {topic: s.get("quality_score", 0.8)}
                                att = tag_and_attach_concepts(s_scores, known_datasets=known_datasets)
                                s["concept_scores"] = att["concept_scores"]
                                s["concept_tags"] = att["concept_tags"]
                                s["attached_datasets"] = att["attached_datasets"]
                                s["preemptive_concepts"] = att["preemptive_concepts"]
                                store.record_observation(
                                    image_id=digest,
                                    path=p,
                                    subject=topic,
                                    concept_scores=att["concept_scores"],
                                    attached_datasets=att["attached_datasets"],
                                    preemptive_concepts=att["preemptive_concepts"],
                                    save=False,
                                )
                        atomic(manifest_file, mdata)
                        updated_datasets += 1
                    except Exception as exc:
                        log.warning("ConceptScoreUpdater error processing dataset %s: %s", d.name, exc)

        store.save()
        return {
            "updated_references": updated_references,
            "updated_datasets": updated_datasets,
            "newly_attached": newly_attached,
            "total_records": len(store.records),
        }

    @staticmethod
    def update_step(root_dir: Path | str | None = None, state_dir: Path | str | None = None) -> dict[str, Any]:
        """A lightweight non-blocking score update step to maintain freshness during continuous loop runs."""
        try:
            return ConceptScoreUpdater.update_all(state_dir=state_dir, root_dir=root_dir)
        except Exception as exc:
            return {"status": "error", "error": str(exc)}
