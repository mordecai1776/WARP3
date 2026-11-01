# WARP2/warp2/train/synthetic_inflator.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/synthetic_inflator.py
#  Used by   : warp2/run.py, warp2/models/model_customizer.py,
#              warp2/train/dataset.py, warp2/ui/snapshot.py.
#  Uses      : warp2/train/training_blocks.py, warp2/util.py,
#              warp2/models/analysis.py.
#  Description:
#    Synthetic Data Inflation Engine operating over the Knowledge Graph
#    Training Web across all modalities (visual, video, spatial 3D, audio,
#    action, code, logic, text, graph, and multimodal). Generates targeted
#    synthetic contrastive training blocks to inflate sparse positive
#    footprints or reinforce negative boundary counter-examples, preventing
#    representation collapse and establishing exact decision surfaces.
#  User intention (Andrew, 2026-09-16):
#    "we need to make the training block a web in the kg as well so we can use
#    synthetic data when needed to inflate out positive or negative results
#    to be trained against."
#    "This should include data of all modalities."
# ============================================================================
from __future__ import annotations

import copy
import hashlib
import json
import random
from pathlib import Path
from typing import Any

from warp2.train.training_blocks import (
    ALL_MODALITIES,
    PotentialSpaceReducer,
    TrainingBlock,
    TrainingBlockIngestor,
    UniversalTrainingBlock,
    infer_modality_from_domain,
)
from warp2.util import ensure_dir, now_iso, sha256_hex


# ---------------------------------------------------------------------------
# All-Modality Canonical Defects & Fallacies for Negative Boundary Synthesis
# ---------------------------------------------------------------------------
MODALITY_DEFECT_CATALOG: dict[str, list[dict[str, str]]] = {
    "visual": [
        {
            "flaw": "amorphous_light_field_or_noise_void",
            "defect_type": "feature_collapse",
            "gold": "Defined coordinate-space contours, sharp contrast edges, centered subject geometry.",
            "bad": "Washed-out blurry field with zero edge gradients; white or noise void.",
        },
        {
            "flaw": "off_center_clipped_boundary",
            "defect_type": "framing_defect",
            "gold": "Subject centered in coordinate frame with balanced margins (0.15 margin padding).",
            "bad": "Subject positioned at (0.95, 0.95) with 60% of primary features clipped by viewport.",
        },
        {
            "flaw": "aliased_moire_noise",
            "defect_type": "sampling_artifact",
            "gold": "Smooth anti-aliased geometry with harmonic frequency falloff.",
            "bad": "High-frequency un-filtered checkerboard noise inducing severe visual aliasing.",
        },
        {
            "flaw": "zero_contrast_light_field",
            "defect_type": "dynamic_range_collapse",
            "gold": "Dynamic range balanced across 0.05 - 0.95 luminosity histogram.",
            "bad": "Entire image clamped to 0.50 luminosity with zero discriminatory features.",
        },
    ],
    "video": [
        {
            "flaw": "temporal_frame_stutter_or_drop",
            "defect_type": "temporal_discontinuity",
            "gold": "Smooth 30/60 fps inter-frame motion delta with consistent optical flow vectors.",
            "bad": "Erratic frame skips with 400ms freezes and sudden teleportation discontinuities.",
        },
        {
            "flaw": "reverse_temporal_sequence",
            "defect_type": "chronological_inversion",
            "gold": "Monotonically increasing timestamp sequence respecting physical causality.",
            "bad": "Frames out of chronological order; playback jumping backwards causing visual tearing.",
        },
        {
            "flaw": "motion_smear_artifact",
            "defect_type": "temporal_ghosting",
            "gold": "Crisp temporal shutter with motion blur constrained to instantaneous velocity vector.",
            "bad": "Severe ghosting trails from previous 5 frames lingering across screen.",
        },
    ],
    "spatial_3d": [
        {
            "flaw": "non_manifold_inverted_normals_or_holes",
            "defect_type": "topological_defect",
            "gold": "Watertight 2-manifold mesh with consistently oriented outward surface normals.",
            "bad": "Self-intersecting faces with inverted normals and open boundary holes.",
        },
        {
            "flaw": "degenerate_zero_area_faces",
            "defect_type": "geometric_degeneracy",
            "gold": "Well-conditioned triangles with minimum interior angle > 15 degrees.",
            "bad": "Collinear vertices creating zero-area sliver triangles crashing physics solvers.",
        },
        {
            "flaw": "vertex_explosion_floating_artifacts",
            "defect_type": "spatial_outlier",
            "gold": "Spatial vertices bounded strictly inside normalized unit bounding volume [-1, 1].",
            "bad": "Outlier vertices positioned at (1e5, 1e5, 1e5) exploding bounding hierarchy.",
        },
    ],
    "audio": [
        {
            "flaw": "digital_clipping_distortion_or_hiss",
            "defect_type": "amplitude_saturation",
            "gold": "Peak amplitude normalized to -1.0 dBFS with zero flat-topped clipping squares.",
            "bad": "Severe square-wave clipping with odd-harmonic digital hash across waveform.",
        },
        {
            "flaw": "phase_cancellation_comb_filtering",
            "defect_type": "phase_inversion",
            "gold": "Coherent stereo correlation (+0.8 to +1.0) with clean monophonic compatibility.",
            "bad": "180-degree inverted stereo channels causing complete destructive cancellation in mono.",
        },
        {
            "flaw": "broadband_dc_offset_hum",
            "defect_type": "dc_bias",
            "gold": "Zero DC component with mean waveform centered at 0.0V.",
            "bad": "+0.35 DC offset shifting entire signal and inducing continuous low-frequency hum.",
        },
    ],
    "action": [
        {
            "flaw": "wall_collision_out_of_bounds",
            "defect_type": "spatial_violation",
            "gold": "if 0 <= next_x < width and 0 <= next_y < height and grid[next_y][next_x] != WALL: move()",
            "bad": "move() without boundary check: player clips through wall into invalid void.",
        },
        {
            "flaw": "deadlock_no_legal_moves",
            "defect_type": "terminal_trap",
            "gold": "Evaluate forward tree to ensure at least one open legal escape tile remains.",
            "bad": "Greedily stepping into single-tile dead end box surrounded by hazards.",
        },
        {
            "flaw": "suicidal_move_into_hazard",
            "defect_type": "safety_violation",
            "gold": "Assign high negative utility (-1000) to hazard tiles; pathfind around them.",
            "bad": "Ignoring hazard distance weighting; moving directly into lethal spike or flame.",
        },
        {
            "flaw": "unreachable_goal_enclosed",
            "defect_type": "game_design_defect",
            "gold": "Generate maze with guaranteed connected BFS spanning tree between spawn and goal.",
            "bad": "Surrounding goal with 4 impassable perimeter walls with no key or doorway.",
        },
    ],
    "code": [
        {
            "flaw": "off_by_one_index_error",
            "defect_type": "boundary_overflow",
            "gold": "for i in range(len(items)): process(items[i])",
            "bad": "for i in range(len(items) + 1): process(items[i]) # IndexError on final step",
        },
        {
            "flaw": "unhandled_null_none_dereference",
            "defect_type": "null_safety",
            "gold": "if obj is not None and obj.value: return obj.value\nreturn default",
            "bad": "return obj.value # AttributeError when obj is None",
        },
        {
            "flaw": "infinite_recursion_missing_base_case",
            "defect_type": "termination_fault",
            "gold": "def solve(n):\n    if n <= 0: return 1\n    return n * solve(n - 1)",
            "bad": "def solve(n):\n    return n * solve(n - 1) # RecursionError: missing base case",
        },
        {
            "flaw": "mutable_default_argument",
            "defect_type": "state_leak",
            "gold": "def append_item(x, target=None):\n    if target is None: target = []\n    target.append(x)\n    return target",
            "bad": "def append_item(x, target=[]):\n    target.append(x) # Shared mutable state across calls",
        },
        {
            "flaw": "unhandled_empty_collection",
            "defect_type": "domain_precondition",
            "gold": "if not values:\n    return 0.0\nreturn sum(values) / len(values)",
            "bad": "return sum(values) / len(values) # ZeroDivisionError on empty input",
        },
    ],
    "logic": [
        {
            "flaw": "affirming_the_consequent",
            "defect_type": "formal_fallacy",
            "gold": "If P implies Q and P is true, then Q is true (Modus Ponens).",
            "bad": "If P implies Q and Q is true, erroneously concluding P is true.",
        },
        {
            "flaw": "denying_the_antecedent",
            "defect_type": "formal_fallacy",
            "gold": "If P implies Q and Q is false, then P is false (Modus Tollens).",
            "bad": "If P implies Q and P is false, erroneously concluding Q is false.",
        },
        {
            "flaw": "undistributed_middle",
            "defect_type": "syllogistic_fallacy",
            "gold": "All M are P; All S are M; Therefore All S are P.",
            "bad": "All P are M; All S are M; Erroneously concluding All S are P.",
        },
        {
            "flaw": "circular_reasoning",
            "defect_type": "grounding_fallacy",
            "gold": "Premise A -> Lemma B -> Proven Conclusion C.",
            "bad": "Premise A assumed true solely by assuming Conclusion C.",
        },
        {
            "flaw": "false_dilemma",
            "defect_type": "informal_fallacy",
            "gold": "Examine exhaustive set of possibilities {A, B, C, ...}.",
            "bad": "Arbitrarily forcing binary choice A or B while ignoring valid alternative C.",
        },
    ],
    "text": [
        {
            "flaw": "hallucination_or_unsupported_claim",
            "defect_type": "veracity_failure",
            "gold": "Strict factual fidelity anchored in verified knowledge facts or premise context.",
            "bad": "Fabricating non-existent entities, false citations, or counter-factual dates.",
        },
        {
            "flaw": "internal_contradiction",
            "defect_type": "coherence_failure",
            "gold": "Consistent premise assertions that remain invariant throughout the response text.",
            "bad": "Asserting 'X is always true' in paragraph 1 and 'X is never true' in paragraph 2.",
        },
        {
            "flaw": "tautological_repetition",
            "defect_type": "degeneracy",
            "gold": "Progressive exposition where each sentence introduces novel information.",
            "bad": "Restating the same clause in circular phrasing 4 times without advancing argument.",
        },
    ],
    "graph": [
        {
            "flaw": "contradictory_relation_or_orphan_cycle",
            "defect_type": "ontology_violation",
            "gold": "Consistent knowledge graph triples adhering to domain-range type constraints.",
            "bad": "Asserting contradictory triples (A is_a B) and (A disjoint_from B) simultaneously.",
        },
        {
            "flaw": "invalid_ontology_type_assignment",
            "defect_type": "type_error",
            "gold": "Assigning predicates valid for the declared schema class.",
            "bad": "Assigning physical spatial predicate 'has_color' to abstract mathematical relation.",
        },
    ],
    "multimodal": [
        {
            "flaw": "cross_modal_misalignment",
            "defect_type": "cross_modal_desync",
            "gold": "Textual prompt, visual rendering, and action policy depict identical state and intent.",
            "bad": "Text claims player is moving North while visual action vector moves player East into hazard.",
        },
        {
            "flaw": "audio_visual_asynchrony",
            "defect_type": "sensory_conflict",
            "gold": "Sound transient cue aligns within 20ms of visual impact event.",
            "bad": "Explosion sound triggers 2 seconds before visual projectile hits obstacle.",
        },
    ],
}

# Alias for backward compatibility
DOMAIN_DEFECT_CATALOG: dict[str, list[dict[str, str]]] = MODALITY_DEFECT_CATALOG


class TrainingWebInflator:
    """Synthetic Data Inflation Engine over the Knowledge Graph Training Web.

    Traverses the Training Web in the Knowledge Graph and generates synthetic
    contrastive training blocks across all modalities (visual, video, 3D, audio,
    action, code, logic, text, graph, and multimodal).
    """

    def __init__(
        self,
        ingestor: TrainingBlockIngestor | None = None,
        state_dir: Path | str | None = None,
        store: Any = None,
    ) -> None:
        """Intention: set up the state folder, store, block ingestor and reducer; refuses to run with no state folder."""
        # Intention: never the current folder. It fell back to cwd/warp_state,
        # which is wherever the process was started (found 2026-09-18).
        if not state_dir and ingestor is None:
            raise ValueError("TrainingWebInflator needs a state_dir or an ingestor")
        self.state_dir = Path(state_dir) if state_dir else Path(ingestor.state_dir)
        self.store = store
        self.ingestor = ingestor or TrainingBlockIngestor(self.state_dir, store=self.store)
        self.reducer = PotentialSpaceReducer()

    def _find_anchor_blocks(
        self,
        domain: str,
        concept: str,
        modality: str | None = None,
    ) -> list[TrainingBlock]:
        """Find existing real or prior synthetic blocks for a concept or domain/modality."""
        c = concept.strip().lower()
        # 1. Search in-memory index
        matched_bids = self.ingestor.concept_index.get(concept, [])
        blocks: list[TrainingBlock] = []
        if matched_bids:
            all_blocks = self.ingestor.load_blocks(domain=domain, modality=modality, limit=100)
            bid_set = set(matched_bids)
            blocks = [b for b in all_blocks if b.block_id in bid_set]

        # 2. Fallback: match concept substring in domain/modality blocks
        if not blocks:
            all_dom_blocks = self.ingestor.load_blocks(domain=domain, modality=modality, limit=50)
            blocks = [b for b in all_dom_blocks if c in b.subject.lower()]

        # 3. Fallback: match any block in modality or domain
        if not blocks and modality:
            blocks = self.ingestor.load_blocks(modality=modality, limit=5)
        if not blocks:
            blocks = self.ingestor.load_blocks(domain=domain, limit=5)

        return blocks

    def inflate_positives(
        self,
        domain: str,
        concept: str,
        count: int = 3,
        method: str = "web_analog",
        modality: str | None = None,
    ) -> list[TrainingBlock]:
        """Synthesize valid positive exemplars to inflate a sparse positive footprint across any modality."""
        dom = domain.strip().lower()
        mod = (modality or infer_modality_from_domain(dom)).strip().lower()
        anchors = self._find_anchor_blocks(dom, concept, modality=mod)
        anchor = anchors[0] if anchors else None
        parent_id = anchor.block_id if anchor else ""

        results: list[TrainingBlock] = []
        for i in range(count):
            bid = sha256_hex(f"synth:pos:{dom}:{mod}:{concept}:{i}:{now_iso()}".encode())[:16]

            # Modality/domain-specific positive synthesis
            pos_data, neg_data, feat_dict, payload = self._synthesize_positive_variant(
                dom, concept, i, anchor, modality=mod
            )

            feat_dict["synthetic:inflated"] = 1.0
            feat_dict["synthetic:positive"] = 1.0
            feat_dict[f"domain:{dom}"] = 1.0
            feat_dict[f"modality:{mod}"] = 1.0

            block = TrainingBlock(
                block_id=bid,
                domain=dom,
                subject=concept,
                intent=f"Synthetically inflated positive exemplar for '{concept}' [{mod}] ({method} #{i+1})",
                positive=pos_data,
                negative=neg_data,
                weight=round(float(anchor.weight * 0.9 if anchor else 0.85), 4),
                features=feat_dict,
                provenance={
                    "parent_id": parent_id,
                    "is_synthetic": True,
                    "synthetic_polarity": "positive",
                    "method": method,
                    "generation_index": i,
                    "timestamp": now_iso(),
                },
                is_synthetic=True,
                synthetic_polarity="positive",
                modality=mod,
                modalities=[mod],
                modality_payload=payload,
            )

            self.ingestor.record_block(block)
            results.append(block)

        return results

    def inflate_negatives(
        self,
        domain: str,
        concept: str,
        count: int = 3,
        defect_type: str | None = None,
        modality: str | None = None,
    ) -> list[TrainingBlock]:
        """Synthesize near-miss boundary counter-examples and defect variants across any modality."""
        dom = domain.strip().lower()
        mod = (modality or infer_modality_from_domain(dom)).strip().lower()
        anchors = self._find_anchor_blocks(dom, concept, modality=mod)
        anchor = anchors[0] if anchors else None
        parent_id = anchor.block_id if anchor else ""

        # Catalog lookup by modality first, then domain
        catalog = MODALITY_DEFECT_CATALOG.get(mod, MODALITY_DEFECT_CATALOG.get(dom, MODALITY_DEFECT_CATALOG.get("logic", [])))
        results: list[TrainingBlock] = []

        for i in range(count):
            if defect_type:
                candidates = [
                    d for d in catalog
                    if defect_type.lower() in d["flaw"].lower() or defect_type.lower() in d.get("defect_type", "").lower()
                ]
                entry = candidates[i % len(candidates)] if candidates else catalog[i % len(catalog)]
            else:
                entry = catalog[i % len(catalog)]

            active_flaw = entry["flaw"]
            bid = sha256_hex(f"synth:neg:{dom}:{mod}:{concept}:{active_flaw}:{i}:{now_iso()}".encode())[:16]

            pos_data, neg_data, feat_dict, payload = self._synthesize_negative_variant(
                dom, concept, entry, i, anchor, modality=mod
            )

            feat_dict["defect:boundary"] = 1.0
            feat_dict[f"defect:{active_flaw}"] = 1.0
            feat_dict["synthetic:inflated"] = 1.0
            feat_dict["synthetic:negative"] = 1.0
            feat_dict[f"domain:{dom}"] = 1.0
            feat_dict[f"modality:{mod}"] = 1.0

            block = TrainingBlock(
                block_id=bid,
                domain=dom,
                subject=concept,
                intent=f"Synthetic negative boundary defence: avoid flaw '{active_flaw}' in '{concept}' [{mod}]",
                positive=pos_data,
                negative=neg_data,
                weight=0.95,
                features=feat_dict,
                provenance={
                    "parent_id": parent_id,
                    "is_synthetic": True,
                    "synthetic_polarity": "negative",
                    "defect_type": active_flaw,
                    "generation_index": i,
                    "timestamp": now_iso(),
                },
                is_synthetic=True,
                synthetic_polarity="negative",
                modality=mod,
                modalities=[mod],
                modality_payload=payload,
            )

            self.ingestor.record_block(block)
            results.append(block)

        return results

    def inflate_balanced_boundary(
        self,
        domain: str,
        concept: str,
        count: int = 2,
        modality: str | None = None,
    ) -> list[TrainingBlock]:
        """Generate paired (+1, -1) synthetic training blocks for a domain and modality."""
        pos = self.inflate_positives(domain=domain, concept=concept, count=count, modality=modality)
        neg = self.inflate_negatives(domain=domain, concept=concept, count=count, modality=modality)
        return pos + neg

    def inflate_by_modality(
        self,
        modality: str,
        concept: str,
        count: int = 3,
        defect_type: str | None = None,
        polarity: str = "balanced",
    ) -> list[TrainingBlock]:
        """Generate synthetic blocks targeting a specific modality."""
        m = modality.strip().lower()
        if m not in ALL_MODALITIES:
            m = infer_modality_from_domain(m)

        if polarity == "positive":
            return self.inflate_positives(domain=m, concept=concept, count=count, modality=m)
        elif polarity == "negative":
            return self.inflate_negatives(domain=m, concept=concept, count=count, defect_type=defect_type, modality=m)
        else:
            return self.inflate_balanced_boundary(domain=m, concept=concept, count=count, modality=m)


    def auto_inflate_sparse_domains(
        self,
        threshold_pos: int = 3,
        threshold_neg: int = 2,
    ) -> dict[str, Any]:
        """Scan boundary coverage across both domains and modalities, synthesizing blocks where needed."""
        coverage = self.ingestor.get_boundary_coverage()
        report: dict[str, Any] = {"inflated": {}, "modality_inflated": {}, "summary": []}

        # 1. Check domains
        for dom, stats in coverage.items():
            if dom == "modality_coverage":
                continue
            pos_cnt = stats.get("positive_count", 0)
            neg_cnt = stats.get("negative_count", 0)
            dom_inflated: dict[str, int] = {"positives": 0, "negatives": 0}

            if pos_cnt < threshold_pos or stats.get("needs_positive_inflation"):
                needed = max(1, threshold_pos - pos_cnt)
                blocks = self.inflate_positives(domain=dom, concept=f"{dom}_core", count=needed)
                dom_inflated["positives"] += len(blocks)

            if neg_cnt < threshold_neg or stats.get("needs_negative_inflation"):
                needed = max(1, threshold_neg - neg_cnt)
                blocks = self.inflate_negatives(domain=dom, concept=f"{dom}_core", count=needed)
                dom_inflated["negatives"] += len(blocks)

            if dom_inflated["positives"] > 0 or dom_inflated["negatives"] > 0:
                report["inflated"][dom] = dom_inflated
                report["summary"].append(
                    f"domain[{dom}]: +{dom_inflated['positives']} pos, +{dom_inflated['negatives']} neg"
                )

        # 2. Check modalities
        mod_coverage = coverage.get("modality_coverage", {})
        for mod, stats in mod_coverage.items():
            pos_cnt = stats.get("positive_count", 0)
            neg_cnt = stats.get("negative_count", 0)
            mod_inflated: dict[str, int] = {"positives": 0, "negatives": 0}

            if pos_cnt < threshold_pos or stats.get("needs_positive_inflation"):
                needed = max(1, threshold_pos - pos_cnt)
                blocks = self.inflate_by_modality(modality=mod, concept=f"{mod}_core", count=needed, polarity="positive")
                mod_inflated["positives"] += len(blocks)

            if neg_cnt < threshold_neg or stats.get("needs_negative_inflation"):
                needed = max(1, threshold_neg - neg_cnt)
                blocks = self.inflate_by_modality(modality=mod, concept=f"{mod}_core", count=needed, polarity="negative")
                mod_inflated["negatives"] += len(blocks)

            if mod_inflated["positives"] > 0 or mod_inflated["negatives"] > 0:
                report["modality_inflated"][mod] = mod_inflated
                report["summary"].append(
                    f"modality[{mod}]: +{mod_inflated['positives']} pos, +{mod_inflated['negatives']} neg"
                )

        return report

    # -----------------------------------------------------------------------
    # All-Modality Synthesis Helpers
    # -----------------------------------------------------------------------
    def _synthesize_positive_variant(
        self,
        domain: str,
        concept: str,
        idx: int,
        anchor: TrainingBlock | None,
        modality: str | None = None,
    ) -> tuple[Any, Any, dict[str, float], dict[str, Any]]:
        """Generate positive and contrasting negative data structure for an exemplar across any modality."""
        feats: dict[str, float] = {}
        if anchor and anchor.features:
            feats = copy.deepcopy(anchor.features)

        mod = (modality or infer_modality_from_domain(domain)).strip().lower()
        payload: dict[str, Any] = {}

        if mod == "logic":
            rules = [
                ("modus_ponens", "P -> Q, P |- Q", "Valid conditional detachment"),
                ("hypothetical_syllogism", "P -> Q, Q -> R |- P -> R", "Transitive implication chain"),
                ("disjunctive_syllogism", "P v Q, ~P |- Q", "Elimination of alternative"),
                ("de_morgan_conjunction", "~(P & Q) |- ~P v ~Q", "Duality transformation"),
            ]
            rule_id, formula, desc = rules[idx % len(rules)]
            pos = {
                "rule": rule_id,
                "formula": formula,
                "proof_step": f"Step {idx+1}: {desc}",
                "valid": True,
            }
            neg = {
                "defect": "formal_fallacy_violation",
                "corrupted_formula": formula.replace("|-", "|!= invalid"),
            }
            feats["logic:validity"] = 1.0
            feats["score:proven"] = 1.0
            payload = {"formula": formula, "rule": rule_id}

        elif mod == "code":
            templates = [
                (
                    f"def {concept}_guard_{idx}(data: dict | None) -> Any:\n    if not data:\n        return None\n    return data.get('value')",
                    "Safe None-guard dictionary access",
                ),
                (
                    f"def {concept}_bounded_loop_{idx}(items: list[int]) -> int:\n    total = 0\n    for x in items:\n        total += x\n    return total",
                    "Bounded iteration accumulator with zero index risk",
                ),
                (
                    f"def {concept}_divide_safe_{idx}(a: float, b: float) -> float:\n    if b == 0.0:\n        return 0.0\n    return a / b",
                    "Zero-division precondition guard",
                ),
            ]
            code_str, intent_desc = templates[idx % len(templates)]
            pos = {
                "concept": concept,
                "code": code_str,
                # Intention (2026-10-09, check A5): a template nobody ran is
                # not proven; it was marked so and trained above real proofs.
                "verification": "template, not checked",
                "proven": False,
            }
            neg = {
                "defect": "missing_precondition_guard",
                "fault": "Throws unhandled exception on empty or zero input",
            }
            feats["code:ast_valid"] = 1.0
            feats["score:proven"] = 1.0
            payload = {"code": code_str, "template": intent_desc}

        elif mod == "action":
            pos = {
                "game": concept,
                "strategy": f"optimal_pathfinding_variant_{idx}",
                "action": "move_legal",
                "won": True,
                "score": 100.0 + (idx * 10),
            }
            neg = {
                "defect": "wall_collision_out_of_bounds",
                "action": "illegal_clip",
            }
            feats["action:won"] = 1.0
            feats["action:valid"] = 1.0
            payload = {"action": "move_legal", "strategy": f"variant_{idx}"}

        elif mod == "visual":
            pos = {
                "subject": concept,
                "status": "synthetic_approved",
                "approved": True,
                "reader_score": 0.92 + (idx * 0.02),
                "centering": [0.5, 0.5],
            }
            neg = {
                "defect": "amorphous_light_field_or_noise_void",
                "reader_score": 0.1,
            }
            feats["visual:recognition"] = 0.95
            feats["visual:approved"] = 1.0
            payload = {"centering": [0.5, 0.5], "reader_score": 0.94}

        elif mod == "video":
            pos = {
                "subject": concept,
                "frame_count": 30 + (idx * 10),
                "fps": 30.0,
                "duration_sec": 1.0 + (idx * 0.3),
                "motion_score": 0.9,
                "optical_flow_consistent": True,
            }
            neg = {
                "defect": "temporal_frame_stutter_or_drop",
                "flaw": "Desynchronized frame timing or frame skip",
            }
            feats["video:motion"] = 0.9
            feats["video:fps_stability"] = 1.0
            payload = {"frame_count": 30 + (idx * 10), "fps": 30.0}

        elif mod == "spatial_3d":
            pos = {
                "subject": concept,
                "vertex_count": 250 + (idx * 50),
                "face_count": 200 + (idx * 40),
                "is_manifold": True,
                "format": "glb",
                "normals_consistent": True,
            }
            neg = {
                "defect": "non_manifold_inverted_normals_or_holes",
                "flaw": "Self-intersecting geometry with zero-area faces",
            }
            feats["3d:is_manifold"] = 1.0
            feats["3d:geometry_score"] = 0.95
            payload = {"vertex_count": 250 + (idx * 50), "is_manifold": True}

        elif mod == "audio":
            pos = {
                "subject": concept,
                "duration_sec": 1.5,
                "sample_rate": 44100,
                "peak_dbfs": -1.2,
                "dynamic_range": 0.88,
                "harmonic_clarity": 0.92,
            }
            neg = {
                "defect": "digital_clipping_distortion_or_hiss",
                "flaw": "Clipping distortion with broadband noise floor",
            }
            feats["audio:clarity"] = 0.92
            feats["audio:dynamic_range"] = 0.88
            payload = {"sample_rate": 44100, "peak_dbfs": -1.2}

        elif mod == "text":
            pos = {
                "subject": concept,
                "prompt": f"Explain the principle of {concept}",
                "response": f"The principle of {concept} provides a grounded, formal structure for robust inference and verifiable behavior.",
                "coherence": 0.95,
                "grounded": True,
            }
            neg = {
                "defect": "hallucination_or_unsupported_claim",
                "flaw": "Fabricated assertion contradicting known facts",
            }
            feats["text:coherence"] = 0.95
            feats["text:grounded"] = 1.0
            payload = {"tokens": 45, "grounded": True}

        elif mod == "graph":
            pos = {
                "subject": concept,
                "triple": [f"concept:{concept}", "is_a", "knowledge_entity"],
                "confidence": 950,
                "consistent": True,
            }
            neg = {
                "defect": "contradictory_relation_or_orphan_cycle",
                "flaw": "Contradictory ontology predicate assignment",
            }
            feats["graph:confidence"] = 0.95
            feats["graph:connected"] = 1.0
            payload = {"triple": [f"concept:{concept}", "is_a", "knowledge_entity"]}

        else:  # multimodal
            pos = {
                "concept": concept,
                "modalities": ["visual", "action"],
                "aligned": True,
                "status": "synthetic_multimodal_gold",
            }
            neg = {
                "defect": "cross_modal_misalignment",
                "flaw": "Desynchronized action trajectory vs visual input",
            }
            feats["multimodal:cross_modal"] = 1.0
            feats["score:correct"] = 1.0
            payload = {"modalities": ["visual", "action"]}

        return pos, neg, feats, payload

    def _synthesize_negative_variant(
        self,
        domain: str,
        concept: str,
        catalog_entry: dict[str, str],
        idx: int,
        anchor: TrainingBlock | None,
        modality: str | None = None,
    ) -> tuple[Any, Any, dict[str, float], dict[str, Any]]:
        """Generate gold positive and specific defective negative data structure for boundary enforcement."""
        feats: dict[str, float] = {}
        if anchor and anchor.features:
            feats = copy.deepcopy(anchor.features)

        flaw = catalog_entry["flaw"]
        gold_desc = catalog_entry.get("gold", f"Standard compliant execution of {concept}")
        bad_desc = catalog_entry.get("bad", f"Defective near-miss exhibiting {flaw}")
        mod = (modality or infer_modality_from_domain(domain)).strip().lower()

        pos = {
            "concept": concept,
            "domain": domain,
            "modality": mod,
            "gold_behavior": gold_desc,
            "boundary_defense": f"Proper avoidance of flaw '{flaw}'",
            "compliant": True,
        }
        neg = {
            "concept": concept,
            "domain": domain,
            "modality": mod,
            "flaw": flaw,
            "defect_type": catalog_entry.get("defect_type", "defect"),
            "defect_signature": bad_desc,
            "compliant": False,
        }

        feats[f"flaw:{flaw}"] = 1.0
        feats["flaw:active"] = 1.0
        feats["score:correct"] = 0.0

        payload = {"flaw": flaw, "defect_type": catalog_entry.get("defect_type", "defect")}
        return pos, neg, feats, payload
