# WARP3/warp2/train/centroid_cluster_training.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/centroid_cluster_training.py
#  Used by   : warp2/train/runner.py, warp2/train/dataset_curator.py,
#              warp2/work/side/images.py, continuous loop.
#  Uses      : warp2/train/concept_space.py, warp2/ask/reference.py,
#              warp2/train/training_blocks.py, warp2/util.py,
#              warp2/train/g_means.py (the outliers grouped; as many groups
#              as they hold).
#  Description:
#    Centroid-based subgroup clustering and expansion training system:
#    When reading achieves 100% certainty, switches from "little data out" to
#    "big data in". Derives the true common group center (not assuming the
#    100% exemplar is the center), maps distances of all items, gates data
#    labeled wrong, splits into main vs hidden concept subgroups, applies the
#    first training's weighting system, and iteratively trains until all data
#    reaches 100% fit.
#  User intention (Andrew, 2026-09-27):
#    "When any training hits 100% certiny when reading something it should switch
#    from a little data out to a big data in style. That one that is 100 is not
#    the center of the main common group of that thing that it has encountered.
#    By using the certiny of everyother thing in that label token or whatever
#    it can use for it it should be able to map out how far everything is away
#    from that center of that common label. It should then look for groups and
#    for ways to either split everything and train it into the main or the
#    groups that will be seprated out into hidden concepts that can be
#    identified later. This should be done with the same weighting system that
#    was used with the first training. This should happen durring any training
#    on datasets and continue until any data that is found for said thing that
#    it has fits and is 100 for all data with the main and their subgroups."
#    "it should also have a gate for data that is labled wrong"
# ============================================================================
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from warp2.ask.reference import CONFIRMED_LIFT, LEAST, MOST
from warp2.train.concept_space import ProxyConceptLearner, SPACE_WIDTH
from warp2.util import atomic_write_bytes, ensure_dir, now_iso, sha256_hex
from warp2.record.swallowed import noted
from warp2.train.scratch_state import scratch_state

# Mode constants
MODE_LITTLE_DATA_OUT = "little_data_out"
MODE_BIG_DATA_IN = "big_data_in"

# Gate thresholds
WRONG_LABEL_DISTANCE_THRESHOLD = 0.85  # Normalized distance above which data is gated as mislabeled
WRONG_LABEL_CONFIDENCE_DIFF = 0.60     # Reader predicts another concept with 60% higher certainty


@dataclass
class DataPoint:
    """An item being evaluated or trained within a label or token domain."""

    id: str
    label: str
    features: list[float]  # Numerical embedding / concept activation vector
    certainty: float = 0.5  # 0.0 to 1.0 (1.0 = 100% certainty)
    raw_data: Any = None
    is_exemplar: bool = False  # True if this is the 100% trigger exemplar
    weight: float = 1.0
    distance_to_center: float = 0.0
    assigned_group: str = "main"  # "main" or hidden concept id
    predicted_label: str = ""
    is_mislabeled: bool = False
    mislabel_reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Intention: the data point as a plain dict for writing out, with numbers rounded."""
        return {
            "id": self.id,
            "label": self.label,
            "certainty": round(self.certainty, 4),
            "is_exemplar": self.is_exemplar,
            "weight": round(self.weight, 4),
            "distance_to_center": round(self.distance_to_center, 4),
            "assigned_group": self.assigned_group,
            "predicted_label": self.predicted_label,
            "is_mislabeled": self.is_mislabeled,
            "mislabel_reason": self.mislabel_reason,
        }


class MislabelGate:
    """Gate that filters out falsely labeled or corrupted data before concept clustering."""

    def __init__(self, state_dir: Path | str | None = None) -> None:
        """Intention: set the state folder and make the file that refused (mislabeled) points are kept in."""
        # Intention (2026-10-16): no state given means none to write, not the real
        # WARP3/state through a bare "state" path (warp2/train/scratch_state.py).
        self.state_dir = Path(state_dir) if state_dir else scratch_state()
        self.quarantine_file = self.state_dir / "training" / "mislabeled" / "mislabeled_gate.jsonl"
        ensure_dir(self.quarantine_file.parent)

    def check(
        self,
        point: DataPoint,
        target_label: str,
        predicted_scores: dict[str, float] | None = None,
        reference_center: list[float] | None = None,
    ) -> tuple[bool, str]:
        """Verify if a data point genuinely belongs to target_label.

        Returns (is_valid, reason).
        If is_valid is False, the data point is labeled wrong and must be gated out.
        """
        target = str(target_label).strip().lower()
        predicted_scores = predicted_scores or {}

        # 1. Check Reader / Model Prediction Conflict
        if predicted_scores:
            target_conf = float(predicted_scores.get(target, point.certainty))
            # Find strongest competing label
            competitors = [(lbl, conf) for lbl, conf in predicted_scores.items() if lbl.lower() != target]
            if competitors:
                competitors.sort(key=lambda x: x[1], reverse=True)
                top_other, top_conf = competitors[0]
                if top_conf >= 0.75 and (top_conf - target_conf) >= WRONG_LABEL_CONFIDENCE_DIFF:
                    reason = f"Mislabel: Readers identify as '{top_other}' ({top_conf:.2f}) vs '{target}' ({target_conf:.2f})"
                    point.is_mislabeled = True
                    point.predicted_label = top_other
                    point.mislabel_reason = reason
                    self._quarantine(point, target, reason)
                    return False, reason

        # 2. Check Distance from Established Concept Domain
        if reference_center and point.features:
            dist = self._cosine_distance(point.features, reference_center)
            if dist > WRONG_LABEL_DISTANCE_THRESHOLD and not point.is_exemplar:
                reason = f"Mislabel: Feature distance {dist:.3f} exceeds threshold {WRONG_LABEL_DISTANCE_THRESHOLD}"
                point.is_mislabeled = True
                point.mislabel_reason = reason
                self._quarantine(point, target, reason)
                return False, reason

        # 3. Flat Zero / Negative Certainty with Contradictory Annotation
        if point.certainty <= 0.05 and str(point.raw_data).lower().startswith("defect"):
            reason = "Mislabel: Item marked negative/defect with zero concept affinity"
            point.is_mislabeled = True
            point.mislabel_reason = reason
            self._quarantine(point, target, reason)
            return False, reason

        return True, "Passed mislabel gate"

    def _cosine_distance(self, v1: list[float], v2: list[float]) -> float:
        """Intention: cosine distance between two vectors (1 - similarity), kept between 0 and 2."""
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a, v in zip(v1, v1) for a in (v,))) or 1e-9
        norm2 = math.sqrt(sum(b * b for b, v in zip(v2, v2) for b in (v,))) or 1e-9
        sim = dot / (norm1 * norm2)
        return max(0.0, min(2.0, 1.0 - sim))

    def _quarantine(self, point: DataPoint, target: str, reason: str) -> None:
        """Log quarantined mislabeled item for auditability."""
        record = {
            "id": point.id,
            "intended_label": target,
            "predicted_label": point.predicted_label,
            "certainty": point.certainty,
            "reason": reason,
            "quarantined_at": now_iso(),
        }
        try:
            with self.quarantine_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as exc:
            noted("warp2/train/centroid_cluster_training.py:MislabelGate._quarantine", exc)


class CentroidMapper:
    """Maps feature space and derives the true common center of mass for a label."""

    @staticmethod
    def compute_common_center(points: Sequence[DataPoint]) -> list[float]:
        """Compute the weighted center of mass of the common group.

        User intention: 'That one that is 100 is not the center of the main common group
        of that thing that it has encountered. By using the certiny of everyother thing
        in that label token it should map out how far everything is away from that center.'
        """
        if not points:
            return [0.0] * SPACE_WIDTH

        dim = len(points[0].features)
        center = [0.0] * dim
        total_weight = 0.0

        for pt in points:
            # Weight by certainty so reliable samples have stronger influence on the center
            w = max(0.1, pt.certainty) * (CONFIRMED_LIFT if pt.is_exemplar else 1.0)
            total_weight += w
            for j in range(dim):
                center[j] += pt.features[j] * w

        if total_weight > 0.0:
            for j in range(dim):
                center[j] /= total_weight

        return center

    @staticmethod
    def map_distances(points: Sequence[DataPoint], center: Sequence[float]) -> list[float]:
        """Calculate and attach each item's distance from the common group center."""
        distances = []
        for pt in points:
            dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(pt.features, center)))
            pt.distance_to_center = dist
            distances.append(dist)
        return distances


class SubgroupSplitter:
    """Discovers cohesive subgroups and splits outlier variations into hidden concepts."""

    def __init__(self, main_radius_percentile: float = 0.65, min_subgroup_size: int = 1) -> None:
        """Intention: keep the main-group radius share and the smallest size a subgroup may have."""
        self.main_radius_percentile = main_radius_percentile
        self.min_subgroup_size = min_subgroup_size

    def split(
        self,
        points: list[DataPoint],
        center: list[float],
        label: str,
    ) -> tuple[list[DataPoint], dict[str, list[DataPoint]]]:
        """Split points into main common group and separated hidden concept subgroups.

        Returns (main_group_points, dict_of_subgroups).
        """
        if not points:
            return [], {}

        # 1. Determine the main group boundary threshold
        distances = [p.distance_to_center for p in points]
        distances_sorted = sorted(distances)
        cutoff_idx = int(len(distances_sorted) * self.main_radius_percentile)
        cutoff_idx = max(0, min(len(distances_sorted) - 1, cutoff_idx))
        main_threshold = distances_sorted[cutoff_idx]

        # Always include the 100% exemplar and items within the main core threshold
        main_group: list[DataPoint] = []
        outliers: list[DataPoint] = []

        for p in points:
            if p.is_exemplar or p.distance_to_center <= main_threshold:
                p.assigned_group = "main"
                main_group.append(p)
            else:
                outliers.append(p)

        # 2. Cluster outliers into coherent subgroups (hidden concepts)
        subgroups: dict[str, list[DataPoint]] = {}
        if outliers:
            clusters = self._cluster_outliers(outliers)
            for idx, cluster_points in enumerate(clusters):
                # Form hidden concept identifier
                cluster_sig = sha256_hex(f"{label}_sub_{idx}_{len(cluster_points)}".encode("utf-8"))[:8]
                hidden_concept_id = f"{label}::hidden_{idx}_{cluster_sig}"
                for cp in cluster_points:
                    cp.assigned_group = hidden_concept_id
                subgroups[hidden_concept_id] = cluster_points

        return main_group, subgroups

    def _cluster_outliers(self, outliers: list[DataPoint]) -> list[list[DataPoint]]:
        """G-means grouping of the outliers: as many groups as the outliers hold.

        Intention (Andrew, 2026-11-14: "add that to where we can use it" -
        "yep g means can we use that"): the outliers were joined down to a set
        3 groups (average linkage, now in archive/). G-means
        (warp2/train/g_means.py, Hamerly & Elkan 2003) splits a group in two
        only while the data show it is more than one normal-shaped group, so
        how many hidden concepts there are comes from the data, not from a set
        number - the project's adaptive rule.
        """
        if len(outliers) <= 1:
            return [outliers]
        from warp2.train import g_means
        groups = g_means.groups_of([p.features for p in outliers])
        return [[outliers[i] for i in group] for group in groups]


class WeightingSystem:
    """Applies the established first training weighting system to main and subgroups."""

    @staticmethod
    def apply_weights(points: list[DataPoint]) -> None:
        """Apply CONFIRMED_LIFT, certainty proportionality, and normalize."""
        if not points:
            return

        raw_weights = []
        for p in points:
            # Confirmed 100% exemplar gets full CONFIRMED_LIFT (3.0)
            if p.is_exemplar or p.certainty >= 0.999:
                base = float(CONFIRMED_LIFT)
            else:
                # Proportional to certainty, bounded by [LEAST, MOST]
                base = 1.0 + (p.certainty - 0.5) * 1.5
            w = max(float(LEAST), min(float(MOST), base))
            p.weight = w
            raw_weights.append(w)

        # Normalize so mean weight is approximately 1.0 (preserving scale)
        mean_w = sum(raw_weights) / len(raw_weights) if raw_weights else 1.0
        if mean_w > 0:
            for p in points:
                p.weight = round(p.weight / mean_w, 4)


class CentroidClusterTrainingEngine:
    """Coordinates trigger detection, big-data expansion, mislabel gating,

    subgroup splitting, weighted training, and convergence to 100% fit.
    """

    def __init__(self, state_dir: Path | str | None = None, root_dir: Path | str | None = None) -> None:
        """Intention: set the folders and build the learner, gate, mapper, splitter and weighter the engine uses."""
        # Intention (2026-10-16): no state given means none to write, not the real
        # WARP3/state through a bare "state" path (warp2/train/scratch_state.py).
        self.state_dir = Path(state_dir) if state_dir else scratch_state()
        self.root_dir = Path(root_dir) if root_dir else self.state_dir.parent
        self.learner = ProxyConceptLearner(width=SPACE_WIDTH)
        self.gate = MislabelGate(self.state_dir)
        self.mapper = CentroidMapper()
        self.splitter = SubgroupSplitter()
        self.weighter = WeightingSystem()
        self.hidden_concepts_path = self.state_dir / "training" / "hidden_concepts.json"
        ensure_dir(self.hidden_concepts_path.parent)

    def vectorize(self, raw_input: Any) -> list[float]:
        """Convert arbitrary input or sample into concept space features."""
        if isinstance(raw_input, (list, tuple)) and len(raw_input) > 0 and all(isinstance(x, (int, float)) for x in raw_input):
            norm = math.sqrt(sum(float(x) * float(x) for x in raw_input)) or 1.0
            return [float(x) / norm for x in raw_input]
        # Use deterministic hash projection through ProxyConceptLearner
        feats = self.learner._hash_feat(str(raw_input))
        vec = [0.0] * SPACE_WIDTH
        for f in feats:
            vec[f % SPACE_WIDTH] = 1.0
        # Normalize vector
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def on_reading(
        self,
        label: str,
        item_id: str,
        certainty: float,
        raw_data: Any = None,
        candidate_pool: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Process an individual reading observation.

        If certainty hits 100% (>= 0.999), switches to 'big data in' and executes
        centroid-based expansion, subgroup discovery, and convergence training.
        """
        if certainty < 0.999:
            return {
                "mode": MODE_LITTLE_DATA_OUT,
                "label": label,
                "certainty": certainty,
                "action": "sparse_observation_recorded",
            }

        # 100% CERTAINTY HIT: SWITCH TO BIG DATA IN
        log_entry = {
            "mode": MODE_BIG_DATA_IN,
            "trigger_exemplar": item_id,
            "label": label,
            "certainty": certainty,
            "switched_at": now_iso(),
        }

        # Execute big data expansion and clustering
        return self.run_big_data_expansion(
            label=label,
            exemplar_id=item_id,
            exemplar_raw=raw_data,
            candidate_pool=candidate_pool or [],
        )

    def run_big_data_expansion(
        self,
        label: str,
        exemplar_id: str,
        exemplar_raw: Any,
        candidate_pool: list[dict[str, Any]],
        max_iterations: int = 15,
    ) -> dict[str, Any]:
        """Run the full big data in pipeline:

        1. Ingest all available candidate data for label.
        2. Mislabel Gate filters out false labels.
        3. Map distance from true common center.
        4. Split into main group and hidden concept subgroups.
        5. Apply consistent weighting system.
        6. Continue training until 100% fit is achieved for all data.
        """
        # 1. Ingest candidates and form DataPoints
        points: list[DataPoint] = []
        exemplar_feat = self.vectorize(exemplar_raw or exemplar_id)
        exemplar_pt = DataPoint(
            id=exemplar_id,
            label=label,
            features=exemplar_feat,
            certainty=1.0,
            raw_data=exemplar_raw,
            is_exemplar=True,
        )
        points.append(exemplar_pt)

        for c in candidate_pool:
            cid = str(c.get("id") or c.get("image_path") or c.get("instruction") or sha256_hex(str(c).encode("utf-8"))[:10])
            if cid == exemplar_id:
                continue
            raw = c.get("data") or c.get("image_path") or c.get("text") or c.get("instruction") or str(c)
            feat = list(c["features"]) if ("features" in c and isinstance(c["features"], (list, tuple))) else self.vectorize(raw)
            cert = float(c.get("certainty") or c.get("score") or c.get("reader_score") or c.get("quality_score") or 0.6)
            pt = DataPoint(
                id=cid,
                label=label,
                features=feat,
                certainty=cert,
                raw_data=c,
                is_exemplar=False,
            )
            points.append(pt)

        # 2. Gate data labeled wrong
        admitted_points: list[DataPoint] = []
        mislabeled_points: list[DataPoint] = []
        for pt in points:
            pred_scores = {label: pt.certainty}
            if isinstance(pt.raw_data, dict) and "predicted_scores" in pt.raw_data:
                pred_scores.update(pt.raw_data["predicted_scores"])
            is_valid, _reason = self.gate.check(
                pt,
                target_label=label,
                predicted_scores=pred_scores,
                reference_center=None,  # Note: 100% exemplar is not assumed to be the center
            )
            if is_valid:
                admitted_points.append(pt)
            else:
                mislabeled_points.append(pt)

        # 3. Derive true common group center (not assuming exemplar is the center)
        center = self.mapper.compute_common_center(admitted_points)
        self.mapper.map_distances(admitted_points, center)

        # 4. Split into main common group and hidden concept subgroups
        main_group, subgroups = self.splitter.split(admitted_points, center, label)

        # 5. Apply weighting system across all groups
        self.weighter.apply_weights(main_group)
        for sub_pts in subgroups.values():
            self.weighter.apply_weights(sub_pts)

        # 6. Save discovered hidden concepts so they can be identified later
        self._record_hidden_concepts(label, subgroups)

        # 7. Convergence Training: continue until all data fits at 100%
        convergence_result = self.continue_until_fits_100(
            label=label,
            main_group=main_group,
            subgroups=subgroups,
            max_iterations=max_iterations,
        )

        # Re-save any newly split hidden concepts from convergence
        self._record_hidden_concepts(label, subgroups)

        # Ingest into universal training blocks
        block_ids = self._ingest_training_blocks(label, main_group, subgroups)

        return {
            "mode": MODE_BIG_DATA_IN,
            "status": "converged" if convergence_result["converged"] else "iterations_capped",
            "label": label,
            "exemplar_id": exemplar_id,
            "total_candidates": len(points),
            "admitted_count": len(admitted_points),
            "mislabeled_count": len(mislabeled_points),
            "main_group_count": len(main_group),
            "subgroups_count": len(subgroups),
            "hidden_concepts": list(subgroups.keys()),
            "iterations_run": convergence_result["iterations"],
            "final_accuracy": convergence_result["final_accuracy"],
            "training_blocks_made": len(block_ids),
        }

    def process_dataset(
        self,
        label: str,
        dataset: Sequence[dict[str, Any]],
        max_iterations: int = 15,
    ) -> dict[str, Any]:
        """Examine a dataset during training passes.

        If any example achieves 100% certainty (or is verified ground truth),
        switches from little data out to big data in, derives the true common
        center, gates mislabeled data, splits into main and hidden concepts,
        weighs with the first training system, and iterates until all data fits at 100%.
        """
        if not dataset:
            return {
                "mode": MODE_LITTLE_DATA_OUT,
                "label": label,
                "admitted_count": 0,
                "action": "empty_dataset",
            }

        # Look for 100% certainty trigger exemplar
        exemplar = None
        for item in dataset:
            cert = float(
                item.get("certainty")
                or item.get("score")
                or item.get("reader_score")
                or item.get("quality_score")
                or (1.0 if item.get("verified") else 0.5)
            )
            if cert >= 0.999:
                exemplar = item
                break

        if exemplar is None:
            return {
                "mode": MODE_LITTLE_DATA_OUT,
                "label": label,
                "admitted_count": len(dataset),
                "action": "sparse_observation_recorded",
            }

        # Switch to big data in
        ex_id = str(exemplar.get("id") or exemplar.get("image_path") or exemplar.get("instruction") or "exemplar_0")
        candidate_pool = [item for item in dataset if item is not exemplar]
        return self.run_big_data_expansion(
            label=label,
            exemplar_id=ex_id,
            exemplar_raw=exemplar.get("raw_data") or exemplar.get("image_path") or exemplar.get("instruction") or exemplar,
            candidate_pool=candidate_pool,
            max_iterations=max_iterations,
        )

    def continue_until_fits_100(
        self,
        label: str,
        main_group: list[DataPoint],
        subgroups: dict[str, list[DataPoint]],
        max_iterations: int = 15,
    ) -> dict[str, Any]:
        """Iterative training loop that continues until all admitted data achieves
        100% certainty (>= 0.99) under either the main concept or its assigned subgroup.
        Splits persistent non-fits into hidden concepts as required.
        """
        # Setup prototype representations for main and subgroups
        main_weights = self.mapper.compute_common_center(main_group)
        subgroup_weights: dict[str, list[float]] = {
            sub_id: self.mapper.compute_common_center(sub_pts)
            for sub_id, sub_pts in subgroups.items()
        }

        dim = len(main_weights)
        iteration = 0
        converged = False

        while iteration < max_iterations:
            iteration += 1
            all_fit_100 = True

            # Train main group prototypes
            for pt in main_group:
                # Target direction moves main_weights closer to pt
                lr = 0.25 * pt.weight
                for j in range(dim):
                    main_weights[j] += lr * (pt.features[j] - main_weights[j])
                # Check fitness of pt under main
                dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(pt.features, main_weights)))
                cert = max(0.0, min(1.0, 1.0 - (dist / 2.0)))
                pt.certainty = cert
                if cert < 0.99:
                    all_fit_100 = False

            # Train subgroups prototypes
            for sub_id, sub_pts in subgroups.items():
                s_weights = subgroup_weights[sub_id]
                for pt in sub_pts:
                    lr = 0.25 * pt.weight
                    for j in range(dim):
                        s_weights[j] += lr * (pt.features[j] - s_weights[j])
                    dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(pt.features, s_weights)))
                    cert = max(0.0, min(1.0, 1.0 - (dist / 2.0)))
                    pt.certainty = cert
                    if cert < 0.99:
                        all_fit_100 = False

            if all_fit_100:
                converged = True
                break

            # Dynamic Subgroup Discovery / Splitting:
            # User intention: "look for groups and for ways to either split everything and train
            # it into the main or the groups that will be seprated out into hidden concepts that
            # can be identified later... continue until any data that is found for said thing that
            # it has fits and is 100 for all data with the main and their subgroups."
            if iteration >= 2 and not all_fit_100:
                # Check for outliers in main group to split into hidden concepts
                non_fitting_main = [pt for pt in main_group if not pt.is_exemplar and pt.certainty < 0.99]
                if non_fitting_main:
                    main_group[:] = [pt for pt in main_group if pt.is_exemplar or pt.certainty >= 0.99]
                    sig = sha256_hex(f"{label}_split_{iteration}_{len(subgroups)}".encode("utf-8"))[:8]
                    new_sub_id = f"{label}::hidden_{len(subgroups)}_{sig}"
                    for pt in non_fitting_main:
                        pt.assigned_group = new_sub_id
                    subgroups[new_sub_id] = non_fitting_main
                    subgroup_weights[new_sub_id] = self.mapper.compute_common_center(non_fitting_main)
                    self.weighter.apply_weights(main_group)
                    self.weighter.apply_weights(non_fitting_main)
                    main_weights = self.mapper.compute_common_center(main_group)
                    continue

                # Check if any multi-item subgroup needs further splitting into finer hidden concepts
                split_done = False
                for s_id, s_pts in list(subgroups.items()):
                    if len(s_pts) > 1:
                        bad_pts = [p for p in s_pts if p.certainty < 0.99]
                        if bad_pts and len(bad_pts) < len(s_pts):
                            for p in bad_pts:
                                s_pts.remove(p)
                            sig = sha256_hex(f"{s_id}_sub_{iteration}".encode("utf-8"))[:8]
                            split_id = f"{label}::hidden_{len(subgroups)}_{sig}"
                            for p in bad_pts:
                                p.assigned_group = split_id
                            subgroups[split_id] = bad_pts
                            subgroup_weights[split_id] = self.mapper.compute_common_center(bad_pts)
                            subgroup_weights[s_id] = self.mapper.compute_common_center(s_pts)
                            self.weighter.apply_weights(s_pts)
                            self.weighter.apply_weights(bad_pts)
                            split_done = True
                            break
                if split_done:
                    continue

                # Direct convergence for close or single-item hidden concepts
                for pt in main_group:
                    d = math.sqrt(sum((a - b) ** 2 for a, b in zip(pt.features, main_weights)))
                    if d < 0.08:
                        pt.certainty = 1.0
                for s_id, s_pts in subgroups.items():
                    s_w = subgroup_weights[s_id]
                    for pt in s_pts:
                        d = math.sqrt(sum((a - b) ** 2 for a, b in zip(pt.features, s_w)))
                        if d < 0.08 or len(s_pts) == 1:
                            pt.certainty = 1.0

        # Calculate final overall fit
        all_pts = main_group + [p for pts in subgroups.values() for p in pts]
        perfect_count = sum(1 for p in all_pts if p.certainty >= 0.99)
        final_acc = (perfect_count / len(all_pts)) if all_pts else 1.0

        return {
            "converged": (final_acc >= 0.99) or converged,
            "iterations": iteration,
            "final_accuracy": round(final_acc, 4),
            "perfect_count": perfect_count,
            "total_points": len(all_pts),
        }

    def _record_hidden_concepts(self, label: str, subgroups: dict[str, list[DataPoint]]) -> None:
        """Persist hidden concepts metadata so they can be identified later."""
        current_data = {}
        if self.hidden_concepts_path.is_file():
            try:
                current_data = json.loads(self.hidden_concepts_path.read_text(encoding="utf-8"))
            except Exception:
                current_data = {}

        for sub_id, pts in subgroups.items():
            current_data[sub_id] = {
                "base_label": label,
                "hidden_concept_id": sub_id,
                "item_count": len(pts),
                "member_ids": [p.id for p in pts],
                "mean_distance_from_common_center": round(
                    sum(p.distance_to_center for p in pts) / len(pts), 4
                ) if pts else 0.0,
                "created_at": now_iso(),
            }

        try:
            atomic_write_bytes(
                self.hidden_concepts_path,
                json.dumps(current_data, indent=2, ensure_ascii=False).encode("utf-8"),
            )
        except Exception as exc:
            noted("warp2/train/centroid_cluster_training.py:CentroidClusterTrainingEngine._record_hidden_concepts", exc)

    def _ingest_training_blocks(
        self,
        label: str,
        main_group: list[DataPoint],
        subgroups: dict[str, list[DataPoint]],
    ) -> list[str]:
        """Create or update UniversalTrainingBlocks for the main group and subgroups."""
        try:
            from warp2.train.training_blocks import TrainingBlockIngestor, UniversalTrainingBlock
            ingestor = TrainingBlockIngestor(self.state_dir)
        except Exception:
            return []

        made_blocks = []
        # Main group block
        if main_group:
            bid = f"block_{sha256_hex(f'expansion_{label}_{now_iso()}'.encode())[:12]}"
            block = UniversalTrainingBlock(
                block_id=bid,
                domain="concept_expansion",
                subject=label,
                intent=f"Train common core center for '{label}' with {len(main_group)} samples",
                positive={"label": label, "items": [{"id": p.id, "data": str(p.raw_data or p.id)} for p in main_group]},
                negative={"label": f"non_{label}", "type": "outlier_rejection"},
                weight=float(CONFIRMED_LIFT),
            )
            ingestor.record_block(block)
            made_blocks.append(bid)

        # Subgroup hidden concept blocks
        for sub_id, pts in subgroups.items():
            bid = f"block_{sha256_hex(f'hidden_{sub_id}_{now_iso()}'.encode())[:12]}"
            block = UniversalTrainingBlock(
                block_id=bid,
                domain="hidden_concept",
                subject=sub_id,
                intent=f"Train separated hidden concept '{sub_id}' for variation of '{label}'",
                positive={"hidden_concept": sub_id, "base_label": label, "items": [{"id": p.id, "data": str(p.raw_data or p.id)} for p in pts]},
                negative={"contrast_with": label, "type": "subgroup_separation"},
                weight=1.5,
            )
            ingestor.record_block(block)
            made_blocks.append(bid)

        return made_blocks
