# WARP3/warp2/train/training_blocks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/training_blocks.py
#  Used by   : warp2/run.py, warp2/train/block_pairs.py, warp2/work/side/shared.py, warp2/ui/snapshot.py (the window),
#              warp2/models/model_customizer.py, warp2/train/dataset.py.
#  Uses      : warp2/util.py, warp2/store/store.py, warp2/train/block_analyzer.py,
#              warp2/train/concept_space.py, warp2/train/refined_sampling.py.
#  Description:
#    Unified weighted training blocks. Captures everything WARP does,
#    researches, or looks at (visual, games, code, logic, fleet trials, project
#    builds), weights them, and reduces them down into optimal positive and
#    negative boundary combinations in the potential space.
#  User intention (Andrew, 2026-09-16):
#    "The first thing that needs to be fixed is that everything it does or
#    researches or looks at needs to placed into weighted training blocks.
#    That is then weighted and reduced down into the combination that works
#    best for convaying the positive and negative boundries in the potential
#    space. These are customized and talored to individual models. The mains
#    should be saved for eye training where the modular part is trained with
#    its action side and then Trained in the activation system with the master."
#    Andrew, 2026-09-26: "it should get what the training blocks are form a
#    system that anilizes what each one does through a system that pulls that
#    out and use that to rate and weight things for training."
#    "it should be done from training results it is to map out the concept
#    space the training is doing and the concept space that the a model
#    improves by through looking at the results of traing each thing several
#    time and then with others in combinations from a single saved stated
#    for each to map out what they will do to said model to weight the
#    training block and find out what things make the most to improve it.
#    Its sould use all of that to make the training blocks. This should
#    also cut that block down to the least needed with this."
#    "this should be done to all new data before training actualy happens"
#    "We need to build out a system that refines the training down to what is
#    useful for improvement. This should take the current estamate of
#    improvement and the training data should get a tag that is updated that
#    has the history of training that can be used to give a score of sorts
#    of how much the data moves things and what it moves. This should give a
#    sign of repetive data to where we can take a swaft of all of the training
#    types and levels with a tested distribution that we can gather over time
#    by random sampeling to where we can use the least amount to get the most
#    stable and improveing training."
# ============================================================================
from __future__ import annotations

import ast
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from warp2.train.block_analyzer import BlockAnalyzer
from warp2.train.concept_space import ConceptSpaceMapper, ProxyConceptLearner
from warp2.util import ensure_dir, now_iso, sha256_hex
from warp2.record.swallowed import noted


ALL_MODALITIES: tuple[str, ...] = (
    "text",
    "code",
    "logic",
    "visual",
    "video",
    "spatial_3d",
    "action",
    "audio",
    "graph",
    "multimodal",
)


def infer_modality_from_domain(domain: str) -> str:
    """Infer primary modality from a domain label for backward compatibility."""
    d = str(domain).strip().lower()
    if d in ("visual", "image", "centering_image"):
        return "visual"
    if d in ("video", "frames"):
        return "video"
    if d in ("spatial_3d", "3d", "mesh", "holographic", "photogrammetry"):
        return "spatial_3d"
    if d in ("audio", "sound", "acoustic"):
        return "audio"
    if d in ("game", "action", "policy", "game_player", "game_builder"):
        return "action"
    if d in ("code", "algorithms", "software", "project"):
        return "code"
    if d in ("logic", "formal", "reasoning", "proof"):
        return "logic"
    if d in ("text", "language", "dialogue", "chat", "fleet"):
        return "text"
    if d in ("graph", "knowledge", "ontology", "triples"):
        return "graph"
    return "multimodal"


@dataclass
class UniversalTrainingBlock:
    """A universal, weighted observation and training unit carrying multi-modal signals,
    contrastive positive (+1) and negative (-1) boundaries, concept/action facets,
    and potential space projections for any model and BEHEMOTH_EYE."""

    block_id: str
    domain: str  # visual, game, code, logic, fleet, project, general, etc.
    subject: str  # canonical concept, recipe, or target name
    intent: str  # what this block teaches or conveys
    positive: dict[str, Any] | str  # ground truth, successful assertion, winning move
    negative: dict[str, Any] | str  # near-miss error, defect, fallacy, losing move, void
    weight: float = 1.0  # priority / confidence multiplier
    features: dict[str, float] = field(default_factory=dict)  # potential space projection
    provenance: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_iso)
    is_synthetic: bool = False
    synthetic_polarity: str = ""  # positive, negative, balanced, or empty
    modality: str = ""  # visual, video, spatial_3d, audio, action, code, logic, text, graph, multimodal
    modalities: list[str] = field(default_factory=list)
    modality_payload: dict[str, Any] = field(default_factory=dict)

    # Universal Additions: Multi-modal signal bus, concept facet, action facet
    signals: dict[str, Any] = field(default_factory=dict)
    concept_aspect: dict[str, Any] = field(default_factory=dict)
    action_aspect: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Intention: fill in the fields left empty (modality, signals, concept and action aspects) from the ones given."""
        if not self.modality:
            self.modality = infer_modality_from_domain(self.domain)
        if not self.modalities:
            self.modalities = [self.modality]
        elif self.modality not in self.modalities:
            self.modalities.insert(0, self.modality)
        if (len(self.modalities) > 1 or self.domain == "multimodal" or self.modality == "multimodal") and "multimodal" not in self.modalities:
            self.modalities.append("multimodal")

        # Synchronize signals & modality_payload
        if self.modality_payload and not self.signals:
            self.signals = dict(self.modality_payload)
        elif self.signals and not self.modality_payload:
            self.modality_payload = dict(self.signals)
        elif not self.signals and not self.modality_payload:
            self.signals = {self.modality: self.positive}
            self.modality_payload = dict(self.signals)

        # Synchronize concept aspect
        if not self.concept_aspect:
            self.concept_aspect = {
                "concept_name": f"{self.domain}_{self.subject}".strip("_"),
                "positive_footprint": self.positive,
                "negative_boundary": self.negative,
                "intent": self.intent,
                "modality": self.modality,
            }

        # Synchronize action aspect
        if not self.action_aspect:
            self.action_aspect = {
                "action_target": self.positive,
                "negative_action": self.negative,
                "confidence": self.weight,
                "intent": self.intent,
            }

    def as_dict(self) -> dict[str, Any]:
        """Intention: the whole block as a plain dict for writing to disk, with numbers rounded."""
        return {
            "block_id": self.block_id,
            "domain": self.domain,
            "modality": self.modality,
            "modalities": list(self.modalities),
            "modality_payload": self.modality_payload,
            "signals": self.signals,
            "concept_aspect": self.concept_aspect,
            "action_aspect": self.action_aspect,
            "subject": self.subject,
            "intent": self.intent,
            "positive": self.positive,
            "negative": self.negative,
            "weight": round(float(self.weight), 4),
            "features": {k: round(float(v), 4) for k, v in self.features.items()},
            "provenance": self.provenance,
            "created_at": self.created_at,
            "is_synthetic": self.is_synthetic,
            "synthetic_polarity": self.synthetic_polarity,
            "gate": round(self.compute_gate(), 4),
            "confidence": round(self.confidence, 4),
        }

    def as_summary_dict(self) -> dict[str, Any]:
        """Intention: a short form of the block for lists and reports, with long positive and negative text cut to 200."""
        pos = self.positive
        if isinstance(pos, (str, bytes)) and len(pos) > 200:
            pos = pos[:200]
        neg = self.negative
        if isinstance(neg, (str, bytes)) and len(neg) > 200:
            neg = neg[:200]
        return {
            "block_id": self.block_id,
            "id": self.block_id,
            "domain": self.domain,
            "modality": self.modality,
            "modalities": list(self.modalities),
            "subject": self.subject,
            "intent": self.intent[:100],
            "positive": pos,
            "negative": neg,
            "weight": round(float(self.weight), 4),
            "features": {k: round(float(v), 4) for k, v in self.features.items()},
            "provenance": self.provenance,
            "created_at": self.created_at,
            "is_synthetic": self.is_synthetic,
            "synthetic_polarity": self.synthetic_polarity,
            "gate": round(self.compute_gate(), 4),
            "confidence": round(self.confidence, 4),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UniversalTrainingBlock:
        """Intention: rebuild a block from a dict written by as_dict, filling defaults for anything missing."""
        domain = str(data.get("domain", "general"))
        mod = str(data.get("modality", "")).strip() or infer_modality_from_domain(domain)
        mods = list(data.get("modalities") or [mod])
        if mod not in mods:
            mods.insert(0, mod)
        mod_payload = dict(data.get("modality_payload", {}))
        sig_payload = dict(data.get("signals", {}))
        if mod_payload and not sig_payload:
            sig_payload = dict(mod_payload)
        elif sig_payload and not mod_payload:
            mod_payload = dict(sig_payload)

        return cls(
            block_id=str(data.get("block_id", "")),
            domain=domain,
            modality=mod,
            modalities=mods,
            modality_payload=mod_payload,
            signals=sig_payload,
            concept_aspect=dict(data.get("concept_aspect", {})),
            action_aspect=dict(data.get("action_aspect", {})),
            subject=str(data.get("subject", "")),
            intent=str(data.get("intent", "")),
            positive=data.get("positive", ""),
            negative=data.get("negative", ""),
            weight=float(data.get("weight", 1.0)),
            features=dict(data.get("features", {})),
            provenance=dict(data.get("provenance", {})),
            created_at=str(data.get("created_at", now_iso())),
            is_synthetic=bool(data.get("is_synthetic", data.get("provenance", {}).get("is_synthetic", False))),
            synthetic_polarity=str(data.get("synthetic_polarity", data.get("provenance", {}).get("synthetic_polarity", ""))),
        )

    def potential_energy(self) -> float:
        """Measure contrastive separation energy across multi-modal feature projections."""
        feature_norm = math.sqrt(sum(v * v for v in self.features.values())) if self.features else 1.0
        # Multi-modal richness bonus: blocks spanning multiple modalities have higher integrative energy
        modality_factor = 1.0 + (0.15 * max(0, len(self.modalities) - 1))
        return self.weight * max(0.1, feature_norm) * modality_factor

    def compute_gate(self) -> float:
        """Compute smooth gate sigmoid(pos_energy - neg_energy) adhering to Intent 1."""
        pos_energy = self.potential_energy()
        neg_weight = 0.5
        if isinstance(self.negative, dict):
            neg_weight = float(self.negative.get("severity", 0.5))
        elif isinstance(self.negative, str) and self.negative:
            neg_weight = 0.5
        neg_energy = self.weight * neg_weight
        delta = pos_energy - neg_energy
        clamped = max(-30.0, min(30.0, delta))
        return 1.0 / (1.0 + math.exp(-clamped))

    @property
    def confidence(self) -> float:
        """Confidence from 0.0 (undecided) to 1.0 (certain), aligned with BEHEMOTH_EYE."""
        return 2.0 * abs(self.compute_gate() - 0.5)



    def distance(self, other: UniversalTrainingBlock) -> float:
        """Euclidean distance in normalized potential space."""
        keys = set(self.features.keys()) | set(other.features.keys())
        if not keys:
            return 0.0 if self.modality == other.modality and self.domain == other.domain else 1.0
        sq_sum = sum((self.features.get(k, 0.0) - other.features.get(k, 0.0)) ** 2 for k in keys)
        return math.sqrt(sq_sum)


# Canonical alias ensuring 100% backward compatibility
TrainingBlock = UniversalTrainingBlock


class PotentialSpaceReducer:
    """Balances and reduces training blocks into optimal contrastive combinations.

    Intention:
    A training set containing only positives collapses a coordinate pair into an
    average (the 'forty cats become a white field' defect). A set with unbalanced
    negatives overwhelms the positive footprint.
    This reducer balances the positive footprint (+1) against the closest negative
    boundary (-1) and selects the non-redundant combination that best defines the
    potential space decision surface.
    """

    @staticmethod
    def balance_block(block: TrainingBlock) -> TrainingBlock:
        """Ensure a block carries valid positive footprint and negative boundary."""
        if not block.negative or block.negative in ("", "none", {}):
            if isinstance(block.positive, dict):
                synthetic_negative = {
                    "contrast": f"negation_of_{block.subject}",
                    "flaw": "unbounded_void",
                    "inverted_keys": list(block.positive.keys())[:3],
                }
            else:
                synthetic_negative = f"# Near-miss counter-example: invalid implementation for {block.subject}\n# Defect: boundary violation or empty definition"
            block.negative = synthetic_negative

        if block.features:
            max_val = max(abs(v) for v in block.features.values()) or 1.0
            if max_val > 1.0:
                block.features = {
                    k: (v / max_val if abs(v) > 1.0 else v)
                    for k, v in block.features.items()
                }

        return block

    @staticmethod
    def reduce_block(block: TrainingBlock, learner: Any = None, probe_set: list[dict[str, Any]] | None = None) -> TrainingBlock:
        """Map concept space from saved-state results, weight the block, and cut down to the least needed before training."""
        mapper = ConceptSpaceMapper()
        active_learner = learner or ProxyConceptLearner()

        pos = block.positive
        items: list[Any] = []
        is_code_block = False
        original_code_tree = None

        if isinstance(pos, dict) and "items" in pos and isinstance(pos["items"], list):
            items = pos["items"]
        elif isinstance(pos, dict) and "code" in pos and isinstance(pos["code"], str):
            is_code_block = True
            code_text = pos["code"]
            try:
                original_code_tree = ast.parse(code_text)
                if len(original_code_tree.body) > 1:
                    for i, node in enumerate(original_code_tree.body):
                        seg = ast.get_source_segment(code_text, node)
                        if seg:
                            name = getattr(node, "name", f"stmt_{i}")
                            items.append({
                                "id": f"part_{i}_{name}",
                                "code": seg,
                                "input": seg,
                                "target": block.subject,
                                "is_def": isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)),
                            })
                elif len(original_code_tree.body) == 1 and hasattr(original_code_tree.body[0], "body") and len(original_code_tree.body[0].body) > 1:
                    fn_node = original_code_tree.body[0]
                    for i, stmt in enumerate(fn_node.body):
                        seg = ast.get_source_segment(code_text, stmt)
                        if seg:
                            items.append({
                                "id": f"sub_{i}",
                                "code": seg,
                                "input": seg,
                                "target": block.subject,
                                "is_def": False,
                            })
            except SyntaxError:
                items = []
        elif isinstance(pos, dict) and len(pos) > 1:
            items = [{"id": str(k), "data": v, "input": f"{k}:{v}", "target": block.subject} for k, v in pos.items()]

        probes = probe_set
        if not probes:
            probes = [
                {"input": block.subject, "target": block.subject},
                {"input": f"{block.domain}:{block.subject}", "target": "positive"},
            ]
            if block.negative:
                neg_str = block.negative if isinstance(block.negative, str) else str(list(block.negative.values())[:1])
                probes.append({"input": str(neg_str)[:50], "target": "negative"})

        if len(items) > 1:
            saved_state = mapper.save_state(active_learner)
            deltas = {
                str(it.get("id", i)): mapper.evaluate_item(active_learner, saved_state, it, probes, repeats=3)
                for i, it in enumerate(items)
            }
            mapper.evaluate_combinations(active_learner, saved_state, items, probes, individual_deltas=deltas)
            minimal = mapper.cut_to_least_needed(active_learner, saved_state, items, probes)

            mapper.restore_state(active_learner, saved_state)
            base_sc = mapper.evaluate_probe(active_learner, probes)
            for m in minimal:
                mapper._train_one(active_learner, m)
            net_gain = mapper.evaluate_probe(active_learner, probes) - base_sc
            mapper.restore_state(active_learner, saved_state)

            if is_code_block and isinstance(pos, dict) and "code" in pos:
                if original_code_tree and len(original_code_tree.body) > 1:
                    kept_ids = {it["id"] for it in minimal}
                    for it in items:
                        if it.get("is_def") and it["id"] not in kept_ids:
                            minimal.append(it)
                    ordered = sorted(minimal, key=lambda it: items.index(it) if it in items else 999)
                    candidate_code = "\n\n".join(it["code"] for it in ordered if "code" in it)
                    try:
                        ast.parse(candidate_code)
                        block.positive["code"] = candidate_code
                        block.positive["pruned_statements"] = len(items) - len(minimal)
                    except SyntaxError:
                        pass
                else:
                    block.positive["pruned_statements"] = len(items) - len(minimal)
            elif isinstance(pos, dict) and "items" in pos:
                block.positive["items"] = minimal

            # Intention (2026-10-09, fix 6.2, check E1): THE GAIN SCALES THE
            # BLOCK'S OWN WEIGHT, IT DOES NOT REPLACE IT. A block made with a
            # weight (a vote, a grade) had it set to 1 + 4 x gain here, so a
            # -0.9 voted answer and a +1 one both trained at about 1.0.
            block.weight = float(block.weight or 1.0) * max(0.1, min(8.0, 1.0 + (net_gain * 4.0)))
            # Intention (2026-10-02, measured): each item in brief under a
            # short key, and every pair once in the pair table — kept whole,
            # without a block reaching gigabytes (warp2/train/concept_space.py
            # ConceptDelta.summary, pair_table).
            from warp2.train.concept_space import pair_table, short_key
            key_of = {iid: short_key(iid) for iid in deltas}
            block.signals["concept_space_map"] = {key_of[iid]: d.summary(key_of) for iid, d in deltas.items()}
            block.signals["concept_space_pairs"] = pair_table(deltas)
            block.signals["net_gain"] = round(net_gain, 4)
            block.features["concept_space_gain"] = float(net_gain)
            block.features["minimal_item_count"] = float(len(minimal))

        return PotentialSpaceReducer.balance_block(block)

def _lines_from_end(path: Path, block: int = 1 << 20):
    """The file's lines, newest (last) first, read backwards a block at a time; decoded as UTF-8, bad bytes replaced."""
    with open(path, "rb") as handle:
        handle.seek(0, 2)
        at = handle.tell()
        rest = b""
        while at > 0:
            step = min(block, at)
            at -= step
            handle.seek(at)
            chunk = handle.read(step) + rest
            parts = chunk.split(b"\n")
            # Intention: the first piece may be the end of a line that starts in the block before; it waits for it.
            rest = parts[0]
            for part in reversed(parts[1:]):
                yield part.decode("utf-8", errors="replace").rstrip("\r")
        if rest:
            yield rest.decode("utf-8", errors="replace").rstrip("\r")


class TrainingBlockIngestor:
    """Collects WARP activities, synthesizes contrastive blocks, and manages storage across all modalities."""

    def __init__(self, state_dir: Path | str, store: Any = None) -> None:
        """Intention: set up the block file under state, the analyzer and reducer, and rebuild the in-memory web index."""
        self.state_dir = Path(state_dir)
        self.store = store
        self.analyzer = BlockAnalyzer(store=self.store)
        self.blocks_dir = self.state_dir / "training" / "blocks"
        ensure_dir(self.blocks_dir)
        self.blocks_file = self.blocks_dir / "blocks.jsonl"
        self.reducer = PotentialSpaceReducer()
        # Intention: WHY A BLOCK DID NOT REACH THE KG, kept rather than
        # swallowed. See `_project_to_kg`.
        self.kg_errors: list[str] = []

        # Training Web Graph in KG
        self.kg_nodes: dict[str, dict[str, Any]] = {}
        self.kg_edges: list[dict[str, Any]] = []
        self.concept_index: dict[str, list[str]] = {}
        self.feature_index: dict[str, list[str]] = {}
        self.boundary_index: dict[str, list[str]] = {}
        self.modality_index: dict[str, list[str]] = {}
        self._rebuild_web_index()

    def _rebuild_web_index(self) -> None:
        """Construct the Training Web in-memory graph from existing recorded blocks."""
        self.kg_nodes = {}
        self.kg_edges = []
        self.concept_index = {}
        self.feature_index = {}
        self.boundary_index = {}
        self.modality_index = {}
        if not self.blocks_file.is_file():
            return
        for b in self._read_blocks_from_file(limit=1500):
            self._project_to_kg(b, persist_facts=False)

    def _project_to_kg(self, block: TrainingBlock, persist_facts: bool = True) -> None:
        """Project a training block into the Training Web in the Knowledge Graph."""
        profile = self.analyzer.rate_and_weight(block, persist_facts=persist_facts)
        b_id = f"block:{block.block_id}"
        dom_id = f"domain:{block.domain}"
        concept_id = f"concept:{block.subject}"

        # 1. Block node
        is_synth = block.is_synthetic or block.provenance.get("is_synthetic", False)
        pol = block.synthetic_polarity or block.provenance.get("synthetic_polarity", "")
        self.kg_nodes[b_id] = {
            "id": b_id,
            "label": f"{'Synth(' + pol[0].upper() + '):' if is_synth else 'Block:'}{block.subject[:14]}",
            "domain": "training",
            "kind": "training_block",
            "definition": block.intent[:100],
            "what_it_does": profile.what_it_does,
            "rating": profile.rating,
            # Retain reducer output so graph rehydration is lossless.
            "details": {**block.as_summary_dict(), "signals": block.signals},
        }

        # 2. Domain node
        if dom_id not in self.kg_nodes:
            self.kg_nodes[dom_id] = {
                "id": dom_id,
                "label": f"Domain:{block.domain.title()}",
                "domain": "training",
                "kind": "domain",
                "definition": f"Training domain: {block.domain}",
                "details": {"domain": block.domain},
            }

        # 3. Concept node
        if concept_id not in self.kg_nodes:
            self.kg_nodes[concept_id] = {
                "id": concept_id,
                "label": f"Concept:{block.subject[:16]}",
                "domain": block.domain,
                "kind": "concept",
                "definition": f"Canonical subject: {block.subject}",
                "details": {"subject": block.subject, "domain": block.domain},
            }

        # Index by concept and subject
        self.concept_index.setdefault(block.subject, []).append(block.block_id)
        pos_concept = block.positive.get("concept") if isinstance(block.positive, dict) else None
        if pos_concept and pos_concept != block.subject:
            self.concept_index.setdefault(pos_concept, []).append(block.block_id)
        aspect_concept = block.concept_aspect.get("concept_name")
        if aspect_concept and aspect_concept != block.subject:
            self.concept_index.setdefault(aspect_concept, []).append(block.block_id)

        # Edges
        self.kg_edges.append({
            "from": b_id,
            "to": dom_id,
            "relation": "trains",
            "confidence": int(min(1.0, block.weight) * 1000),
        })
        self.kg_edges.append({
            "from": b_id,
            "to": concept_id,
            "relation": "anchored_to",
            "confidence": 950,
        })

        # Feature nodes and edges
        for feat_name, feat_val in block.features.items():
            f_node = f"feature:{feat_name}"
            if f_node not in self.kg_nodes:
                self.kg_nodes[f_node] = {
                    "id": f_node,
                    "label": f"Feat:{feat_name[:14]}",
                    "domain": "features",
                    "kind": "feature",
                    "definition": f"Potential space feature: {feat_name}",
                    "details": {"feature": feat_name},
                }
            self.kg_edges.append({
                "from": b_id,
                "to": f_node,
                "relation": "has_positive",
                "confidence": int(min(1.0, abs(feat_val)) * 1000),
            })
            self.feature_index.setdefault(feat_name, []).append(block.block_id)

        # Negative boundary node and edge
        neg_key = ""
        if isinstance(block.negative, dict):
            neg_key = str(block.negative.get("flaw") or block.negative.get("defect") or block.negative.get("fallacy") or "generic_defect")
        elif isinstance(block.negative, str) and block.negative:
            neg_key = block.negative.split("\n")[0].strip("# ").replace(" ", "_")[:30]

        if neg_key:
            bound_node = f"boundary:{neg_key}"
            if bound_node not in self.kg_nodes:
                self.kg_nodes[bound_node] = {
                    "id": bound_node,
                    "label": f"Bound:{neg_key[:14]}",
                    "domain": "boundaries",
                    "kind": "negative_boundary",
                    "definition": f"Negative boundary: {neg_key}",
                    "details": {"boundary": neg_key},
                }
            self.kg_edges.append({
                "from": b_id,
                "to": bound_node,
                "relation": "has_negative",
                "confidence": 900,
            })
            self.boundary_index.setdefault(neg_key, []).append(block.block_id)

        # 4. Modality nodes and edges
        for mod in block.modalities:
            m_node = f"modality:{mod}"
            if m_node not in self.kg_nodes:
                self.kg_nodes[m_node] = {
                    "id": m_node,
                    "label": f"Modality:{mod.title()}",
                    "domain": "modalities",
                    "kind": "modality",
                    "definition": f"Sensor and representation modality: {mod}",
                    "details": {"modality": mod},
                }
            self.kg_edges.append({
                "from": b_id,
                "to": m_node,
                "relation": "expresses_modality",
                "confidence": 1000,
            })
            self.modality_index.setdefault(mod, []).append(block.block_id)

        # Cross-modal fusion edges
        if len(block.modalities) > 1:
            for i in range(len(block.modalities)):
                for j in range(i + 1, len(block.modalities)):
                    m1 = f"modality:{block.modalities[i]}"
                    m2 = f"modality:{block.modalities[j]}"
                    self.kg_edges.append({
                        "from": m1,
                        "to": m2,
                        "relation": "cross_modal_with",
                        "confidence": 950,
                    })

        # Lineage link if synthetic
        parent_id = block.provenance.get("parent_id")
        if parent_id:
            self.kg_edges.append({
                "from": b_id,
                "to": f"block:{parent_id}",
                "relation": "synthesizes_from",
                "confidence": 950,
            })

        # Persist facts to Store if available
        # Intention: THE STORE'S OWN VOCABULARY. This used relations called
        # `trains`, `anchored_to`, `expresses` and `is_synthetic`, which the
        # store does not have, so the very first write was refused and the
        # refusal was swallowed — no training block ever reached the KG
        # (found 2026-09-18). A property is `has` with its name as the key.
        if persist_facts and self.store is not None:
            said = {"domain": block.domain, "subject": block.subject,
                    "modality": block.modality, "weight": block.weight,
                    "what_it_does": profile.what_it_does[:500],
                    "block_rating": str(profile.rating),
                    "rated_weight": str(profile.recommended_weight)}
            if is_synth:
                said["polarity"] = pol
            for attr, value in said.items():
                try:
                    self.store.assert_fact(b_id, "has", attr=attr, value=str(value))
                except Exception as exc:
                    self.kg_errors.append(f"{b_id} {attr}: {type(exc).__name__}: {exc}")

    def record_block(self, block: TrainingBlock, learner: Any = None) -> str:
        """Atomically reduce from saved-state results, balance, project to KG Training Web, and record block to append-only log.

        Intention: this is done to all new data before training actually happens.
        """
        reduced = self.reducer.reduce_block(block, learner=learner)
        self._project_to_kg(reduced, persist_facts=True)
        line = json.dumps(reduced.as_dict(), ensure_ascii=False)
        with self.blocks_file.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        return reduced.block_id


    def get_boundary_coverage(
        self,
        domain: str | None = None,
        modality: str | None = None,
    ) -> dict[str, Any]:
        """Analyze boundary coverage and potential space balance across training domains and modalities."""
        blocks = self.load_blocks(domain=domain, modality=modality, limit=1000)
        domains: dict[str, dict[str, Any]] = {}
        modalities: dict[str, dict[str, Any]] = {}

        for b in blocks:
            d = b.domain
            if d not in domains:
                domains[d] = {
                    "blocks": 0,
                    "synthetic_count": 0,
                    "positives": 0,
                    "negatives": 0,
                    "concepts": set(),
                    "total_energy": 0.0,
                }
            domains[d]["blocks"] += 1

            for mod in b.modalities:
                if mod not in modalities:
                    modalities[mod] = {
                        "blocks": 0,
                        "synthetic_count": 0,
                        "positives": 0,
                        "negatives": 0,
                        "concepts": set(),
                        "total_energy": 0.0,
                    }
                modalities[mod]["blocks"] += 1

            is_synth = b.is_synthetic or b.provenance.get("is_synthetic", False)
            is_neg = b.synthetic_polarity == "negative" or b.provenance.get("synthetic_polarity") == "negative"

            if is_synth:
                domains[d]["synthetic_count"] += 1
                for mod in b.modalities:
                    modalities[mod]["synthetic_count"] += 1

            if is_neg:
                domains[d]["negatives"] += 1
                for mod in b.modalities:
                    modalities[mod]["negatives"] += 1
            else:
                domains[d]["positives"] += 1
                for mod in b.modalities:
                    modalities[mod]["positives"] += 1

            energy = b.potential_energy()
            domains[d]["concepts"].add(b.subject)
            domains[d]["total_energy"] += energy
            for mod in b.modalities:
                modalities[mod]["concepts"].add(b.subject)
                modalities[mod]["total_energy"] += energy

        res: dict[str, Any] = {}
        for d, stats in domains.items():
            total = stats["blocks"]
            pos = stats["positives"]
            neg = stats["negatives"]
            res[d] = {
                "blocks": total,
                "synthetic_count": stats["synthetic_count"],
                "positive_count": pos,
                "negative_count": neg,
                "negative_ratio": round(neg / total, 3) if total > 0 else 0.0,
                "distinct_concepts": len(stats["concepts"]),
                "avg_potential_energy": round(stats["total_energy"] / total, 3) if total > 0 else 0.0,
                "needs_positive_inflation": pos < 3,
                "needs_negative_inflation": neg < 2 or (neg / total < 0.25 if total >= 4 else False),
            }

        mod_res: dict[str, Any] = {}
        for m, stats in modalities.items():
            total = stats["blocks"]
            pos = stats["positives"]
            neg = stats["negatives"]
            mod_res[m] = {
                "blocks": total,
                "synthetic_count": stats["synthetic_count"],
                "positive_count": pos,
                "negative_count": neg,
                "negative_ratio": round(neg / total, 3) if total > 0 else 0.0,
                "distinct_concepts": len(stats["concepts"]),
                "avg_potential_energy": round(stats["total_energy"] / total, 3) if total > 0 else 0.0,
                "needs_positive_inflation": pos < 3,
                "needs_negative_inflation": neg < 2 or (neg / total < 0.25 if total >= 4 else False),
            }

        res["modality_coverage"] = mod_res
        return res

    def _read_blocks_from_file(
        self,
        domain: str | None = None,
        modality: str | None = None,
        min_weight: float = 0.0,
        limit: int = 500,
    ) -> list[TrainingBlock]:
        """Read recorded training blocks from disk, newest first."""
        if not self.blocks_file.is_file():
            return []

        blocks: list[TrainingBlock] = []
        try:
            # Intention (2026-11-01, measured): FROM THE END, ONLY AS FAR AS NEEDED. The file was 809 MB and this read
            # all of it into one string and a list of every line to keep the newest 150 — the window does it every
            # 25 seconds (warp2/ui/snapshot.py), and its private memory went to 8.9 GB. Now it walks back a block at a
            # time and stops at `limit`, so the cost is set by what is asked for, not by how long the warp has run.
            for line in _lines_from_end(self.blocks_file):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    b = TrainingBlock.from_dict(raw)
                    # Intention: retain unverified attempts in the audit file,
                    # but never label accepted, untested code as a positive.
                    # This also quarantines legacy blocks lacking proof metadata.
                    if (b.domain == "project" and b.provenance.get("gate_accepted")
                            and not b.provenance.get("behavior_verified")):
                        continue
                    if domain and b.domain != domain:
                        continue
                    if modality and modality not in b.modalities:
                        continue
                    if b.weight < min_weight:
                        continue
                    blocks.append(b)
                    if len(blocks) >= limit:
                        break
                except Exception:
                    continue
        except Exception:
            return []
        return blocks

    def pull_from_kg(
        self,
        domain: str | None = None,
        modality: str | None = None,
        concept: str | None = None,
        boundary: str | None = None,
        min_weight: float = 0.0,
        exclude_repetitive: bool = False,
        min_movement_score: float = 0.0,
        limit: int = 500,
    ) -> list[TrainingBlock]:
        """Pull weighted training blocks directly from the Knowledge Graph web and store.

        Intention: everything trained in WARP3 pulls from weighted training blocks
        in the KG. The KG links each block to its domain, canonical concept,
        modality, and negative boundary. When the Store is available, live
        evaluation grades and facts on the block (passed/score/faults/movement_score/is_repetitive)
        dynamically modulate the block's authority weight and filter repetitive data.
        """
        # Ensure the web index is populated from the recorded blocks and store
        if not self.kg_nodes and self.blocks_file.is_file():
            self._rebuild_web_index()

        # Find matching block IDs from the KG indexes
        candidates: list[str] = []
        if concept:
            candidates = list(self.concept_index.get(concept, []))
        elif boundary:
            candidates = list(self.boundary_index.get(boundary, []))
        elif modality:
            candidates = list(self.modality_index.get(modality, []))
        else:
            # All blocks in the KG web index, newest first (reversed insertion order)
            candidates = [
                node_id.removeprefix("block:")
                for node_id in reversed(list(self.kg_nodes.keys()))
                if node_id.startswith("block:")
            ]

        # If KG index has fewer than requested candidates, backfill from disk into KG
        if not candidates and self.blocks_file.is_file():
            self._rebuild_web_index()
            candidates = [
                node_id.removeprefix("block:")
                for node_id in reversed(list(self.kg_nodes.keys()))
                if node_id.startswith("block:")
            ]

        results: list[TrainingBlock] = []
        seen_ids = set()

        for bid in candidates:
            if bid in seen_ids:
                continue
            seen_ids.add(bid)

            node_key = f"block:{bid}"
            node = self.kg_nodes.get(node_key)
            if not node or "details" not in node:
                continue

            b = TrainingBlock.from_dict(node["details"])

            # Filter unverified project code
            if (b.domain == "project" and b.provenance.get("gate_accepted")
                    and not b.provenance.get("behavior_verified")):
                continue
            if domain and b.domain != domain:
                continue
            if modality and modality not in b.modalities:
                continue
            if concept and b.subject != concept and (not isinstance(b.positive, dict) or b.positive.get("concept") != concept) and b.concept_aspect.get("concept_name") != concept:
                continue

            # Intention (Codex237): read diagnostic provenance BEFORE weighting; self-tests cannot steer training.
            from warp2.train.block_sides import is_answer_block, measurement_only
            if measurement_only(b):
                continue
            facts = []
            if self.store is not None:
                try:
                    facts = list(self.store.current(subject=node_key))
                except Exception as exc:
                    noted("training_blocks.pull_from_kg.measurement_provenance", exc)
                    if is_answer_block(b):
                        continue  # An unreadable answer grade is not permission to train it.
            if measurement_only(b, graded_by=[f.get("value") for f in facts if f.get("attr") == "graded_by"]):
                continue

            # Analyze what this block does, extract operations & capabilities, and rate/weight it
            self.analyzer.rate_and_weight(b, persist_facts=False)

            # Query store for dynamic facts/grades to update weight and history
            is_repetitive = False
            movement_score = 1.0
            if isinstance(getattr(b, "signals", None), dict):
                hist = b.signals.get("training_history", {})
                if isinstance(hist, dict):
                    is_repetitive = bool(hist.get("is_repetitive", False))
                    movement_score = float(hist.get("movement_score", 1.0))
            if isinstance(getattr(b, "features", None), dict):
                if "is_repetitive" in b.features:
                    is_repetitive = bool(b.features["is_repetitive"])
                if "movement_score" in b.features:
                    movement_score = float(b.features["movement_score"])

            if self.store is not None:
                try:
                    for f in facts:
                        attr = f.get("attr")
                        val = f.get("value")
                        if attr == "weight" and val is not None:
                            try:
                                b.weight = float(val)
                            except (ValueError, TypeError):
                                pass
                        elif attr == "score" and val is not None:
                            try:
                                sc = float(val)
                                b.weight = max(b.weight * 0.5 + sc * 0.5, 0.01)
                            except (ValueError, TypeError):
                                pass
                        elif attr == "passed" and val is not None:
                            # Intention (BUILD_LOG 931): the grade travels with the block, so the Eye's examples
                            # can be labelled by it (warp2/train/block_sides.py).
                            if isinstance(getattr(b, "features", None), dict):
                                b.features["passed"] = str(val).strip().lower() in ("true", "1", "yes")
                            if val == "False" and b.synthetic_polarity != "negative":
                                b.weight = max(0.01, b.weight * 0.7)
                        elif attr == "is_repetitive" and val is not None:
                            is_repetitive = str(val).lower() in ("true", "1")
                        elif attr == "movement_score" and val is not None:
                            try:
                                movement_score = float(val)
                            except (ValueError, TypeError):
                                pass
                except Exception as exc:
                    noted("warp2/train/training_blocks.py:TrainingBlockIngestor.pull_from_kg", exc)

            if exclude_repetitive and is_repetitive:
                continue
            if movement_score < min_movement_score:
                continue

            if b.weight < min_weight:
                continue

            results.append(b)
            if len(results) >= limit:
                break

        return results

    def load_blocks(
        self,
        domain: str | None = None,
        modality: str | None = None,
        min_weight: float = 0.0,
        exclude_repetitive: bool = False,
        min_movement_score: float = 0.0,
        limit: int = 500,
    ) -> list[TrainingBlock]:
        """Read weighted training blocks from the Knowledge Graph web."""
        return self.pull_from_kg(
            domain=domain,
            modality=modality,
            min_weight=min_weight,
            exclude_repetitive=exclude_repetitive,
            min_movement_score=min_movement_score,
            limit=limit,
        )

    def ingest_code(
        self,
        concept: str,
        domain: str,
        recipe_name: str,
        code: str,
        test_msg: str,
        proven: bool,
        time_ms: float = 0.0,
    ) -> str:
        """Ingest an algorithmic recipe or programming skill."""
        bid = sha256_hex(f"code:{recipe_name}:{concept}:{proven}:{now_iso()}".encode())[:16]
        weight = 1.0 if proven else 0.4
        pos = {
            "recipe_name": recipe_name,
            "concept": concept,
            "domain": domain,
            "code": code,
            "verification": test_msg,
            "proven": proven,
        }
        neg = {
            "defect": "unhandled_boundary_or_syntax_fault",
            "concept": concept,
            "broken_hint": f"Incomplete implementation of {recipe_name} failing edge cases",
        }
        feats = {
            f"domain:{domain}": 1.0,
            "score:proven": 1.0 if proven else 0.0,
            "latency:efficiency": max(0.0, min(1.0, 1.0 - (time_ms / 100.0))),
        }
        block = TrainingBlock(
            block_id=bid,
            domain="code",
            subject=recipe_name,
            intent=f"Master algorithmic pattern '{recipe_name}' for concept '{concept}'",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"time_ms": time_ms, "proven": proven},
            modality="code",
            modalities=["code"],
            modality_payload={"code": code, "recipe_name": recipe_name, "proven": proven},
        )
        return self.record_block(block)

    def ingest_logic(
        self,
        concept: str,
        domain: str,
        proof_name: str,
        rule_or_proof: str,
        test_msg: str,
        proven: bool,
        time_ms: float = 0.0,
    ) -> str:
        """Ingest a formal logic rule, deduction, or constraint proof."""
        bid = sha256_hex(f"logic:{proof_name}:{concept}:{proven}:{now_iso()}".encode())[:16]
        weight = 1.0 if proven else 0.4
        pos = {
            "proof_name": proof_name,
            "concept": concept,
            "domain": domain,
            "proof": rule_or_proof,
            # Intention (Andrew, 2026-10-08: "it needs to train on logic"):
            # warp2/train/dataset.py reads a block's training text from `code`.
            # The proof sat only under `proof`, so no logic block ever became
            # training text. A proof that passed is verified code; one that
            # did not is never something to copy, so it gets none.
            "code": rule_or_proof if proven else "",
            "verification": test_msg,
            "soundness": 1.0 if proven else 0.0,
        }
        neg = {
            "fallacy": "affirming_consequent_or_denying_antecedent",
            "concept": concept,
            "invalid_reasoning": f"Fallacious logical derivation attempting to validate {concept}",
        }
        feats = {
            f"domain:{domain}": 1.0,
            "score:soundness": 1.0 if proven else 0.0,
            "logic:formal_truth": 1.0 if proven else -0.5,
        }
        block = TrainingBlock(
            block_id=bid,
            domain="logic",
            subject=proof_name,
            intent=f"Validate formal deductive reasoning for rule '{proof_name}' ({concept})",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"time_ms": time_ms, "proven": proven},
            modality="logic",
            modalities=["logic"],
            modality_payload={"proof": rule_or_proof, "proof_name": proof_name, "proven": proven},
        )
        return self.record_block(block)

    def ingest_math(
        self,
        concept: str,
        domain: str,
        proof_name: str,
        proof: str,
        test_msg: str,
        proven: bool,
        time_ms: float = 0.0,
    ) -> str:
        """Ingest a maths topic and the exact proof that checked it.

        Intention (Andrew, 2026-10-08: "add in math in the same way as logic"):
        the twin of `ingest_logic`. The proof's code is kept as `code` too,
        because that is the field warp2/train/dataset.py reads a block's
        training text from — a proof that passed is verified code. Domain
        "math", read through the logic modality (formal reasoning), so the
        analysers and samplers already built for logic handle it.
        """
        bid = sha256_hex(f"math:{proof_name}:{concept}:{proven}:{now_iso()}".encode())[:16]
        weight = 1.0 if proven else 0.4
        pos = {
            "proof_name": proof_name,
            "concept": concept,
            "domain": domain,
            "proof": proof,
            "code": proof if proven else "",
            "verification": test_msg,
            "soundness": 1.0 if proven else 0.0,
        }
        neg = {
            "error": "unchecked_or_wrong_calculation",
            "concept": concept,
            "invalid_reasoning": f"A claimed result for {concept} that was not checked exactly",
        }
        feats = {
            f"domain:{domain}": 1.0,
            "score:soundness": 1.0 if proven else 0.0,
            "math:exact_truth": 1.0 if proven else -0.5,
        }
        block = TrainingBlock(
            block_id=bid,
            domain="math",
            subject=proof_name,
            intent=f"Prove the maths topic '{concept}' exactly with '{proof_name}'",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"time_ms": time_ms, "proven": proven},
            modality="logic",
            modalities=["logic"],
            modality_payload={"proof": proof, "proof_name": proof_name, "proven": proven},
        )
        return self.record_block(block)

    def ingest_game(
        self,
        game_name: str,
        won: bool,
        steps: int,
        score: float,
        details: str,
        theme: str,
        correctness: float,
        trajectory: list[dict[str, Any]] | None = None,
        resources: dict[str, Any] | None = None,
    ) -> str:
        """Ingest an autonomous game match, theme construction, and action trajectory.

        Intention: `resources` is what the game costs to play — seconds and
        processor time per move, memory — measured by the learner (Andrew,
        2026-09-18: "train on what resources said game takes"). It is kept on
        the block and as features, so what is trained on includes the cost.
        """
        bid = sha256_hex(f"game:{game_name}:{won}:{steps}:{now_iso()}".encode())[:16]
        weight = (0.8 + 0.2 * correctness) if won else (0.3 * correctness)
        pos = {
            "game": game_name,
            "theme": theme,
            "won": won,
            "steps": steps,
            "score": score,
            "details": details,
            "trajectory": (trajectory or [])[:10],
            "resources": dict(resources or {}),
        }
        neg = {
            "losing_actions": "blunder_into_hazard_or_timeout",
            "game": game_name,
            "suboptimal_step_count": steps + 10,
        }
        feats = {
            f"theme:{theme}": 1.0,
            "score:win_rate": 1.0 if won else 0.0,
            "correctness:reference": correctness,
        }
        for name, value in (resources or {}).items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                feats[f"resource:{name}"] = float(value)
        block = TrainingBlock(
            block_id=bid,
            domain="game",
            subject=game_name,
            intent=f"Synthesize game structure, theme, and optimal policy for '{game_name}'",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"steps": steps, "won": won, "score": score},
            modality="action",
            modalities=["action", "visual"],
            modality_payload={"game": game_name, "theme": theme, "steps": steps, "won": won},
        )
        return self.record_block(block)

    def ingest_visual(
        self,
        subject: str,
        status: str,
        approved: bool,
        rounds: int,
        reference_path: str = "",
        reader_score: float = 0.8,
        concept_scores: dict | None = None,
        concept_tags: list | None = None,
        attached_datasets: list | None = None,
        preemptive_concepts: list | None = None,
        tags: list | None = None,
        reader_evidence: dict | None = None,
    ) -> str:
        """Ingest a visual reference, reader difference evaluation, and centering practice."""
        bid = sha256_hex(f"visual:{subject}:{status}:{now_iso()}".encode())[:16]
        weight = 1.0 if approved else max(0.2, reader_score)
        # Intention (BUILD_LOG 837, from Muse-728 on its merits): A WEIGHT IS A
        # READING, NOT A PASS. A block from a round the readers did not pass
        # still carries their mean as its weight (temperatures, not bars), so
        # the block itself says in plain words whether the round passed, and
        # carries the readers' own evidence (mean, lowest, whether all
        # answered, who sat), so a later reader can check the weight and never
        # mistakes it for a pass.
        round_words = "passed" if approved else "not passed"
        evidence = {k: v for k, v in dict(reader_evidence or {}).items()
                    if k in ("score", "minimum", "complete", "explicit", "absent", "judges")}
        media_info = {}
        if reference_path and Path(reference_path).is_file():
            try:
                from warp2.tags.media.door import media_door_of, media_home
                kept_media = media_door_of(media_home(self.state_dir)).keep_picture(reference_path, subject=subject)
                media_info = {
                    "media_tag": kept_media["media_tag"],
                    "flower_tag": (kept_media.get("flower") or {}).get("flower_tag", ""),
                    "dehydrated_media": kept_media["dehydrated"],
                }
            except Exception as exc:
                noted("warp2/train/training_blocks.py:TrainingBlockIngestor.ingest_visual", exc)
        pos = {
            "subject": subject,
            "status": status,
            "approved": approved,
            "round": round_words,
            "reader_evidence": evidence,
            "reader_score": reader_score,
            "reference_path": reference_path,
            "concept_scores": dict(concept_scores or {}),
            "concept_tags": list(concept_tags or []),
            "attached_datasets": list(attached_datasets or []),
            "preemptive_concepts": list(preemptive_concepts or []),
            "tags": list(tags or []),
            **media_info,
        }
        neg = {
            "defect": "amorphous_light_field_or_noise_void",
            "subject": subject,
            "reader_difference": "lacks defined edges or subject centering",
        }
        feats = {
            "visual:recognition": reader_score,
            "visual:approved": 1.0 if approved else 0.0,
        }
        block = TrainingBlock(
            block_id=bid,
            domain="visual",
            subject=subject,
            intent=f"Learn coordinate-space representation and visual centering for '{subject}'",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"rounds": rounds, "status": status},
            modality="visual",
            modalities=["visual"],
            modality_payload={
                "reference_path": reference_path,
                "reader_score": reader_score,
                "approved": approved,
                "round": round_words,
                "reader_evidence": evidence,
                "concept_scores": dict(concept_scores or {}),
                "attached_datasets": list(attached_datasets or []),
                "preemptive_concepts": list(preemptive_concepts or []),
                **media_info,
            },
        )
        return self.record_block(block)

    def ingest_spatial_3d(
        self,
        subject: str,
        image_path: str,
        azimuth: float = 0.0,
        elevation: float = 0.0,
        score: float = 0.9,
        provenance: str = "blender_synthetic",
        tags: list | None = None,
    ) -> str:
        """Ingest a 3D spatial synthetic model/render training block."""
        bid = sha256_hex(f"spatial_3d:{subject}:{azimuth}:{elevation}:{now_iso()}".encode())[:16]
        pos = {
            "subject": subject,
            "image_path": image_path,
            "azimuth": azimuth,
            "elevation": elevation,
            "score": score,
            "tags": list(tags or ["3d", "spatial", subject]),
            "provenance": provenance,
        }
        neg = {
            "defect": "perspective_collapse_or_inconsistent_depth",
            "subject": subject,
            "reader_difference": "lacks consistent 3D geometric volume or planar orientation",
        }
        feats = {
            "spatial:perspective_consistency": score,
            "spatial:azimuth": azimuth / 360.0,
            "spatial:elevation": elevation / 90.0,
        }
        block = TrainingBlock(
            block_id=bid,
            domain="spatial_3d",
            subject=subject,
            intent=f"Learn 3D volumetric representation and perspective projection for '{subject}'",
            positive=pos,
            negative=neg,
            weight=score,
            features=feats,
            provenance={"provenance": provenance, "azimuth": azimuth, "elevation": elevation},
            modality="spatial_3d",
            modalities=["spatial_3d", "visual"],
            modality_payload={
                "image_path": image_path,
                "azimuth": azimuth,
                "elevation": elevation,
                "score": score,
                "tags": list(tags or []),
            },
        )
        return self.record_block(block)


    def ingest_fleet_trial(
        self,
        model: str,
        task: str,
        domain: str,
        outcome: str,
        failure_type: str,
        score: float,
        prompt: str,
        response: str,
    ) -> str:
        """Ingest a fleet model evaluation, recording exact failure boundaries."""
        bid = sha256_hex(f"fleet:{model}:{task}:{outcome}:{now_iso()}".encode())[:16]
        passed = outcome in ("ok", "passed", "pass")
        weight = 1.0 if not passed else 0.7
        pos = {
            "task": task,
            "domain": domain,
            "expected_prompt": prompt,
            "gold_behavior": f"Valid, compliant execution of {task} with zero syntax or gate violations",
        }
        neg = {
            "model": model,
            "flaw": failure_type or "unspecified_failure",
            "bad_output": response[:300] if not passed else "",
            "defect_signature": failure_type,
        }
        feats = {
            f"model:{model}": 1.0,
            f"domain:{domain}": 1.0,
            "score:correct": 1.0 if passed else 0.0,
            "flaw:active": 1.0 if not passed else 0.0,
        }
        block = TrainingBlock(
            block_id=bid,
            domain="fleet",
            subject=f"{model}:{task}",
            intent=f"Contrast correct execution vs failure flaw '{failure_type or 'none'}' on {task}",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"model": model, "task": task, "flaw": failure_type},  # BUILD_LOG 936: a trial trains too
            modality="text",
            modalities=["text", "code"],
            modality_payload={"prompt": prompt, "response": response},
        )
        return self.record_block(block)

    def ingest_project_build(
        self,
        project: str,
        area: str,
        target_file: str,
        candidate_code: str,
        gate_accepted: bool,
        gate_reasons: list[str] | None = None,
        behavior_verified: bool = False,
    ) -> str:
        """Ingest a project build attempt, verifying gate acceptance and failure reasons."""
        bid = sha256_hex(f"project:{project}:{area}:{gate_accepted}:{now_iso()}".encode())[:16]
        weight = 1.0 if gate_accepted else 0.8
        pos = {
            "project": project,
            "area": area,
            "target": target_file,
            "code": candidate_code if gate_accepted and behavior_verified else "",
            "gate_accepted": gate_accepted,
        }
        neg = {
            "project": project,
            "area": area,
            "refused_clauses": list(gate_reasons or []),
            "faulty_code": candidate_code if not gate_accepted else "",
        }
        feats = {
            f"project:{project}": 1.0,
            "gate:accepted": 1.0 if gate_accepted else -1.0,
        }
        block = TrainingBlock(
            block_id=bid,
            domain="project",
            subject=f"{project}:{area}",
            intent=f"Build verified artifact for area '{area}' in project '{project}' complying with Gate",
            positive=pos,
            negative=neg,
            weight=weight,
            features=feats,
            provenance={"target": target_file, "gate_accepted": gate_accepted,
                        "behavior_verified": behavior_verified,
                        "candidate_sha256": sha256_hex(candidate_code.encode("utf-8"))},
            modality="code",
            modalities=["code", "graph"],
            modality_payload={"target_file": target_file, "gate_accepted": gate_accepted},
        )
        return self.record_block(block)

    def ingest_feedback(
        self,
        item: str,
        rating: float,
        statement: str = "",
        kind: str = "task_rating",
    ) -> str:
        """Ingest direct user evaluation and ratings into universal training blocks."""
        bid = sha256_hex(f"feedback:{item}:{rating}:{now_iso()}".encode())[:16]
        pos = {"item": item, "rating": rating, "statement": statement, "passed": rating >= 3}
        neg = {"statement": statement if rating < 3 else "", "needs_redo": rating < 3}
        feats = {"user:satisfaction": float(rating) / 5.0, "user:redo": 1.0 if rating < 3 else 0.0}
        block = TrainingBlock(
            block_id=bid,
            domain="feedback",
            subject=item,
            intent=f"User evaluation for '{item}' with score {rating}/5",
            positive=pos,
            negative=neg,
            weight=max(0.2, min(1.0, float(rating) / 5.0)),
            features=feats,
            provenance={"kind": kind, "statement": statement, "rating": rating},
            modality="text",
            modalities=["text", "evaluation"],
            modality_payload={"item": item, "rating": rating, "statement": statement},
        )
        return self.record_block(block)



