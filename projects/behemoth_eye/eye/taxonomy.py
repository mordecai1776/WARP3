# WARP2/projects/behemoth_eye/eye/taxonomy.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/taxonomy.py
#  Used by   : eye/warp_pictures.py, warp2/ask/picture_round.py.
#  Uses      : numpy, json; stdlib pathlib, collections, re.
#  Description:
#    Multi-concept taxonomy, subtype discovery, and ability balancer:
#      1. Connected Concepts: Identifies and reinforces associative concepts
#         already connected to the primary subject (e.g., feline, mammal, pet).
#      2. Named Subtypes: Maps out distinct, named varieties and breeds of a
#         thing (e.g., tabby cat, siamese cat, black cat, kitten) from dataset
#         tags and taxonomy trees.
#      3. Structural & Anatomical Parts: Maps out explicit component parts
#         (e.g., cat ears, cat eyes, cat whiskers, cat paws, cat tail) and their
#         named subtypes (pointed ears, striped tail, green eyes).
#      4. Ability Balancer: Tracks competence across all known concepts,
#         subtypes, and parts, calculating equalizing weights to train up all
#         aspects to the same level of ability.
#  User intention (Andrew, 2026-10-05):
#    "and just try to have everything at the same level of abality and try to
#     train up all it knows equaly also we should have it try to learn concepts
#     that it already has connection to as well and have it try to map out
#     subtypes that it can get names for when training on things. We should also
#     do the same for parts of a thing."
# ============================================================================
"""Multi-concept taxonomy, subtype discovery, part breakdown, and ability balancing."""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Sequence
import numpy as np

log = logging.getLogger(__name__)

# Known visual domains: anatomical parts & canonical named subtypes
DOMAIN_PARTS: dict[str, list[str]] = {
    "cat": ["ears", "eyes", "whiskers", "nose", "face", "paws", "tail", "torso", "fur"],
    "dog": ["ears", "eyes", "snout", "nose", "face", "paws", "tail", "torso", "fur"],
    "bird": ["beak", "eyes", "head", "wings", "feathers", "tail", "feet"],
    "tree": ["leaves", "branches", "trunk", "bark", "crown", "roots"],
    "car": ["wheels", "headlights", "windshield", "hood", "doors", "grille"],
}

DOMAIN_SUBTYPES: dict[str, list[str]] = {
    "cat": [
        "tabby cat", "siamese cat", "black cat", "calico cat",
        "persian cat", "kitten", "domestic shorthair", "ginger cat",
    ],
    "dog": [
        "golden retriever", "bulldog", "german shepherd", "poodle",
        "puppy", "husky", "terrier", "labrador",
    ],
    "bird": ["songbird", "raptor", "waterfowl", "parrot", "sparrow", "eagle"],
    "tree": ["oak tree", "pine tree", "maple tree", "birch tree", "palm tree", "bonsai"],
    "car": ["sedan", "sports car", "suv", "vintage car", "convertible", "coupe"],
}

PART_SUBTYPES: dict[str, dict[str, list[str]]] = {
    "cat": {
        "ears": ["pointed ears", "folded ears", "tufted ears"],
        "eyes": ["green eyes", "blue eyes", "yellow eyes", "slit pupils"],
        "tail": ["striped tail", "fluffy tail", "short tail"],
        "fur": ["short fur", "long fur", "tabby stripes", "spotted pattern"],
    },
    "dog": {
        "ears": ["floppy ears", "pointed ears"],
        "eyes": ["brown eyes", "blue eyes"],
        "tail": ["curled tail", "docked tail", "straight tail"],
        "fur": ["curly fur", "smooth coat", "wire fur"],
    },
}

DOMAIN_CONNECTIONS: dict[str, list[str]] = {
    "cat": ["feline", "carnivore", "mammal", "pet", "predator", "animal", "claws", "purr"],
    "dog": ["canine", "carnivore", "mammal", "pet", "animal", "bark", "snout"],
    "bird": ["avian", "vertebrate", "flight", "wildlife", "feathers"],
    "tree": ["flora", "plant", "nature", "botanical", "foliage", "timber"],
    "car": ["automobile", "vehicle", "transportation", "motor", "machine"],
}

DOMAIN_POSES: dict[str, list[str]] = {
    "cat": ["sitting pose", "standing pose", "lying pose", "front view", "profile view", "curled pose"],
    "dog": ["sitting pose", "standing pose", "lying pose", "front view", "profile view", "running pose"],
    "bird": ["perched pose", "standing pose", "flight pose", "front view", "profile view"],
    "tree": ["upright form", "leaning form", "branching form", "canopy view", "silhouette"],
    "car": ["front view", "side profile", "angled three-quarter view", "rear view"],
}

QUALITY_CONCEPTS: list[str] = [
    "sharp image", "crisp edges", "blurry image", "soft focus",
    "high contrast", "balanced exposure", "fine details", "contour trace",
    "3d depth map", "foreground depth", "depth parallax", "layered depth", "shallow depth of field",
    "4d spatio temporal", "3d motion trajectory", "dynamic mesh deformation", "3d scene flow", "temporal 3d persistence",
]


class ConceptTaxonomy:
    """Discovers, maps, and registers named subtypes, connected concepts, and structural parts."""

    def __init__(self, state_dir: Path | str | None = None) -> None:
        self.state_dir = Path(state_dir).resolve() if state_dir else Path("./state").resolve()
        self.taxonomy_path = self.state_dir / "visual_learning" / "concept_taxonomy.json"
        self.custom_subtypes: dict[str, list[str]] = {}
        self.custom_parts: dict[str, list[str]] = {}
        self.custom_connections: dict[str, list[str]] = {}
        self.load()

    def _failure(self, operation: str, concept: str, exc: Exception) -> None:
        """Keep a structured receipt for a taxonomy operation that failed."""
        path = self.state_dir / "visual_learning" / "taxonomy_failures.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "operation": operation,
               "concept": concept, "error": f"{type(exc).__name__}: {exc}"}
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _register(self, eye, concept: str, description: str, source: str) -> bool:
        """Define and measure one network, or record exactly why it failed."""
        try:
            if concept not in eye.concepts.pairs:
                eye.define(concept, description, source)
            eye.concepts.measured(concept)
            return True
        except Exception as exc:
            self._failure("register", concept, exc)
            return False

    def subtypes_of(self, subject: str, candidates: Sequence[str] | None = None) -> list[str]:
        """Return canonical and discovered named subtypes for a subject."""
        sub = " ".join(subject.lower().split())
        known = list(DOMAIN_SUBTYPES.get(sub, []))
        known.extend(self.custom_subtypes.get(sub, []))

        # Dynamically discover subtypes from candidate tokens or dataset tags
        if candidates:
            for cand in candidates:
                cand_clean = " ".join(str(cand).lower().split())
                if cand_clean and cand_clean != sub:
                    # Check if candidate mentions the subject or acts as a modifier (e.g. "siamese", "tabby cat")
                    if sub in cand_clean or any(word in cand_clean for word in ("kitten", "puppy", "breed")):
                        if cand_clean not in known:
                            known.append(cand_clean)
                            self.custom_subtypes.setdefault(sub, []).append(cand_clean)

        return sorted(dict.fromkeys(known))

    def parts_of(self, subject: str, candidates: Sequence[str] | None = None) -> list[str]:
        """Return anatomical/structural parts of a subject, prefixed for concept clarity (e.g. 'cat ears')."""
        sub = " ".join(subject.lower().split())
        raw_parts = list(DOMAIN_PARTS.get(sub, ["head", "body", "texture"]))
        raw_parts.extend(self.custom_parts.get(sub, []))

        if candidates:
            for cand in candidates:
                clean = " ".join(str(cand).lower().split())
                if clean and clean not in raw_parts and len(clean) > 2:
                    raw_parts.append(clean)
                    self.custom_parts.setdefault(sub, []).append(clean)

        formatted = [f"{sub} {part}" if not part.startswith(sub) else part for part in raw_parts]
        return sorted(dict.fromkeys(formatted))

    def part_subtypes_of(self, subject: str, part_name: str) -> list[str]:
        """Return named varieties of a specific part (e.g., 'pointed ears' for 'ears')."""
        sub = " ".join(subject.lower().split())
        pure_part = part_name.replace(sub, "").strip()
        domain_subtypes = PART_SUBTYPES.get(sub, {}).get(pure_part, [])
        return sorted(dict.fromkeys(domain_subtypes))

    def all_part_subtypes_of(self, subject: str) -> list[str]:
        """Return all named varieties of all structural parts of a subject."""
        sub = " ".join(subject.lower().split())
        sub_dict = PART_SUBTYPES.get(sub, {})
        all_varieties = []
        for part, varieties in sub_dict.items():
            for v in varieties:
                name = f"{sub} {v}" if not v.startswith(sub) else v
                all_varieties.append(name)
        return sorted(dict.fromkeys(all_varieties))

    def connected_concepts(self, subject: str, extra_tags: Sequence[str] | None = None) -> list[str]:
        """Return associative concepts that the subject is connected to."""
        sub = " ".join(subject.lower().split())
        conns = list(DOMAIN_CONNECTIONS.get(sub, ["visual", "form"]))
        conns.extend(self.custom_connections.get(sub, []))

        if extra_tags:
            for tag in extra_tags:
                clean = " ".join(str(tag).lower().split())
                if clean and clean != sub and clean not in conns:
                    conns.append(clean)
                    self.custom_connections.setdefault(sub, []).append(clean)

        return sorted(dict.fromkeys(conns))

    def poses_of(self, subject: str, candidates: Sequence[str] | None = None) -> list[str]:
        """Return canonical and candidate pose concepts for a subject."""
        sub = " ".join(subject.lower().split())
        raw_poses = list(DOMAIN_POSES.get(sub, ["sitting pose", "standing pose", "lying pose", "front view", "profile view"]))
        if candidates:
            for cand in candidates:
                cand_clean = " ".join(str(cand).lower().split())
                if cand_clean and any(k in cand_clean for k in ("pose", "view", "stance", "angle", "profile")):
                    if cand_clean not in raw_poses:
                        raw_poses.append(cand_clean)
        formatted = [f"{sub} {p}" if not p.startswith(sub) else p for p in raw_poses]
        return sorted(dict.fromkeys(formatted))

    def qualities_of(self, subject: str | None = None) -> list[str]:
        """Return visual quality and sharpness concepts."""
        if not subject:
            return list(QUALITY_CONCEPTS)
        sub = " ".join(subject.lower().split())
        return [f"{sub} {q}" for q in QUALITY_CONCEPTS]

    # Intention (2026-10-09, fix 4.2): the painter must listen to what it is
    # asked. A tag on a picture that names one of the subject's known kinds
    # or parts ("orange tabby" -> "tabby cat", "whiskers" -> "cat whiskers")
    # is evidence for that concept, so it gets its own network and is taught
    # on the picture. Other words stay tags only — making a pair for every
    # word filled the card with ~350 pairs (2026-10-04 review).
    def named_in(self, subject: str, tags: Sequence[str]) -> list[str]:
        """The subject's subtypes, parts and part varieties whose every distinguishing word a tag says ("tufted ears" needs "tufted")."""
        sub = " ".join(str(subject).lower().split())
        own = set(sub.split())
        said = {w for t in (tags or ()) for w in re.findall(r"[a-z]+", str(t).lower())} - own
        found = []
        for concept in self.subtypes_of(sub) + self.parts_of(sub) + self.all_part_subtypes_of(sub):
            own_words = set(re.findall(r"[a-z]+", concept)) - own
            if own_words and own_words <= said:
                found.append(concept)
        return sorted(dict.fromkeys(found))

    def register_taxonomy(self, eye, subject: str, warp=None) -> dict[str, list[str]]:
        """Register all mapped subtypes, connected concepts, structural parts, part varieties, poses, and qualities as their own networks."""
        sub = " ".join(subject.lower().split())
        subtypes = self.subtypes_of(sub)
        parts = self.parts_of(sub)
        part_subtypes = self.all_part_subtypes_of(sub)
        conns = self.connected_concepts(sub)
        poses = self.poses_of(sub)
        qualities = self.qualities_of(sub)

        registered = {
            "subtypes": [],
            "parts": [],
            "part_subtypes": [],
            "connected": [],
            "poses": [],
            "qualities": [],
        }

        # 1. Register Subtypes as dedicated ConceptPair networks
        for st in subtypes:
            if self._register(eye, st, f"subtype of {sub}", "mapped taxonomy"):
                registered["subtypes"].append(st)

        # 2. Register Structural Parts as dedicated ConceptPair networks
        for pt in parts:
            if self._register(eye, pt, f"part of {sub}", "structural taxonomy"):
                registered["parts"].append(pt)

        # 3. Register Part Varieties as dedicated ConceptPair networks
        for pst in part_subtypes:
            if self._register(eye, pst, f"variety of part for {sub}", "part taxonomy"):
                registered["part_subtypes"].append(pst)

        # 4. Register Connected Concepts as dedicated ConceptPair networks
        for cn in conns:
            if self._register(eye, cn, f"connected to {sub}", "associative taxonomy"):
                registered["connected"].append(cn)

        # 5. Register Poses as dedicated ConceptPair networks
        for ps in poses:
            if self._register(eye, ps, f"pose of {sub}", "pose taxonomy"):
                registered["poses"].append(ps)

        # 6. Register Quality concepts as dedicated ConceptPair networks
        for q in qualities:
            if self._register(eye, q, f"quality of {sub}", "quality taxonomy"):
                registered["qualities"].append(q)

        # 7. Register with WarpEye if available so parts.json and train_pending track them
        if warp is not None and hasattr(warp, "parts"):
            pic_classes = warp.parts.setdefault("pictures", {"classes": [], "kind": "image"})["classes"]
            all_networks = subtypes + parts + part_subtypes + conns + poses + qualities
            for name in all_networks:
                if name not in pic_classes:
                    pic_classes.append(name)
            try:
                # Also register dedicated EyePart tasks in WarpEye
                if subtypes and hasattr(warp, "part"):
                    warp.part(f"subtypes: {sub}", subtypes)
                if parts and hasattr(warp, "part"):
                    warp.part(f"parts: {sub}", parts)
                if part_subtypes and hasattr(warp, "part"):
                    warp.part(f"part_subtypes: {sub}", part_subtypes)
                if poses and hasattr(warp, "part"):
                    warp.part(f"poses: {sub}", poses)
                if qualities and hasattr(warp, "part"):
                    warp.part(f"qualities: {sub}", qualities)
            except Exception as exc:
                self._failure("register_warp_parts", sub, exc)

        self.save()
        return registered

    def get_networks_for(self, eye, subject: str) -> dict[str, dict[str, Any]]:
        """Return the actual ConceptPair network instances for all subtypes, parts, connected concepts, poses, and qualities."""
        sub = " ".join(subject.lower().split())
        subtypes = self.subtypes_of(sub)
        parts = self.parts_of(sub)
        part_subtypes = self.all_part_subtypes_of(sub)
        conns = self.connected_concepts(sub)
        poses = self.poses_of(sub)
        qualities = self.qualities_of(sub)

        return {
            "subtypes": {st: eye.concepts.pairs.get(st) for st in subtypes if st in eye.concepts.pairs},
            "parts": {pt: eye.concepts.pairs.get(pt) for pt in parts if pt in eye.concepts.pairs},
            "part_subtypes": {pst: eye.concepts.pairs.get(pst) for pst in part_subtypes if pst in eye.concepts.pairs},
            "connected": {cn: eye.concepts.pairs.get(cn) for cn in conns if cn in eye.concepts.pairs},
            "poses": {ps: eye.concepts.pairs.get(ps) for ps in poses if ps in eye.concepts.pairs},
            "qualities": {q: eye.concepts.pairs.get(q) for q in qualities if q in eye.concepts.pairs},
        }

    def search_subtypes_and_parts(self, subject: str, extra_sources: Sequence[str] | None = None) -> dict[str, list[str]]:
        """Actively search for unmapped subtypes and anatomical parts from local facts, references, and candidate sources."""
        sub = " ".join(subject.lower().split())
        candidates = list(extra_sources or [])

        # 1. Search local dataset reference files and annotations in state_dir
        ref_dir = self.state_dir / "references"
        if ref_dir.is_dir():
            try:
                for json_file in ref_dir.glob("*.json"):
                    try:
                        content = json.loads(json_file.read_text(encoding="utf-8"))
                        tags = content.get("tags") or []
                        notes = content.get("notes") or ""
                        if sub in str(content).lower():
                            candidates.extend(tags)
                            if notes:
                                candidates.extend(re.findall(r"\b[a-zA-Z]{3,}\b", notes))
                    except Exception:  # Intention: one unreadable or broken reference file is skipped; the other reference files still give their candidates.
                        pass
            except Exception as exc:
                logging.getLogger(__name__).warning("ConceptTaxonomy.search_subtypes_and_parts: %s: %s", type(exc).__name__, exc)

        # 2. Search facts in state/store via GraphReader or facts files if present
        try:
            from warp2.store.reader import GraphReader
            reader = GraphReader(self.state_dir)
            res = reader.read(operation="search", text=sub, limit=50)
            for item in res.get("items", []):
                val = item.get("value")
                subj = item.get("subject") or ""
                if isinstance(val, str) and any(k in val.lower() for k in ("part", "subtype", "breed", "type")):
                    candidates.append(val)
                elif isinstance(subj, str) and any(k in subj.lower() for k in ("part", "subtype", "breed", "type")):
                    candidates.append(subj)
        except Exception as exc:
            logging.getLogger(__name__).warning("ConceptTaxonomy.search_subtypes_and_parts: %s: %s", type(exc).__name__, exc)

        facts_file = self.state_dir / "store" / "facts" / "facts.jsonl"
        if not facts_file.is_file():
            archive_files = list((self.state_dir / "store" / "archive").glob("*/facts.jsonl"))
            if archive_files:
                facts_file = archive_files[0]
        if facts_file.is_file():
            try:
                with open(facts_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if sub in line.lower() and any(k in line.lower() for k in ("part", "subtype", "breed", "type")):
                            try:
                                fact = json.loads(line)
                                val = fact.get("value")
                                if isinstance(val, str):
                                    candidates.append(val)
                            except Exception:  # Intention: one broken line in the facts file is skipped; the other lines still give their candidates.
                                pass
            except Exception as exc:
                logging.getLogger(__name__).warning("ConceptTaxonomy.search_subtypes_and_parts: %s: %s", type(exc).__name__, exc)

        discovered_subtypes = self.subtypes_of(sub, candidates=candidates)
        discovered_parts = self.parts_of(sub, candidates=candidates)
        discovered_part_subtypes = self.all_part_subtypes_of(sub)

        self.save()
        return {
            "subtypes": discovered_subtypes,
            "parts": discovered_parts,
            "part_subtypes": discovered_part_subtypes,
        }

    def merge_with_hidden(self, eye, subject: str, threshold: float = 0.35) -> list[dict]:
        """Find hidden networks that align with subtypes/parts and merge them if needed."""
        from .growth.close import merge_close
        sub = " ".join(subject.lower().split())
        subtypes = self.subtypes_of(sub)
        parts = self.parts_of(sub)
        all_concepts = set(subtypes + parts + self.all_part_subtypes_of(sub))

        hidden_pairs = {n: p for n, p in eye.concepts.pairs.items() if getattr(p, "kind", "") == "hidden"}
        if not hidden_pairs:
            return []

        merges = []
        gram = eye.concept_relations.own if eye.concept_relations.own.names else eye.concept_relations.train

        for h_name, h_pair in hidden_pairs.items():
            best_concept = None
            best_corr = -1.0
            for c_name in all_concepts:
                if c_name not in eye.concepts.pairs:
                    continue
                # 1. Check direct correlation in relation space if measured
                if h_name in gram.index and c_name in gram.index:
                    try:
                        from .relations.mixes import between
                        r = float(between(gram, {h_name: 1.0}, {c_name: 1.0}))
                        if r > best_corr and r >= (1.0 - threshold):
                            best_corr = r
                            best_concept = c_name
                    except Exception:  # Intention: the relation reading is one of two checks; the signature overlap check right below still runs for this pair.
                        pass
                # 2. Check signature overlap if hidden concept came from overlapping firing
                sig = getattr(h_pair, "signature", {})
                if c_name in sig:
                    sig_val = float(sig[c_name])
                    if sig_val > 0.50 and sig_val > best_corr:
                        best_concept = c_name
                        best_corr = sig_val

            if best_concept is not None:
                # Merge: hidden network into the named concept/part network
                try:
                    receipt = merge_close(eye, goes=h_name, kept=best_concept)
                    merges.append({
                        "hidden": h_name,
                        "concept": best_concept,
                        "correlation": round(best_corr, 4),
                        "receipt": receipt,
                    })
                except Exception as e:
                    merges.append({
                        "hidden": h_name,
                        "concept": best_concept,
                        "error": str(e),
                    })

        return merges

    def save(self) -> None:
        """Persist taxonomy knowledge."""
        self.taxonomy_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "custom_subtypes": self.custom_subtypes,
            "custom_parts": self.custom_parts,
            "custom_connections": self.custom_connections,
        }
        from warp2.record.kept_file import write_kept
        write_kept(self.taxonomy_path, data, indent=2)

    def load(self) -> None:
        """Load persisted taxonomy knowledge."""
        if not self.taxonomy_path.is_file():
            return
        # Intention (2026-11-07): a store that cannot be read stops here (warp2/record/kept_file.py); it used to be
        # warned about, left empty, and written over by the next save.
        from warp2.record.kept_file import read_kept
        data = read_kept(self.taxonomy_path, dict)
        self.custom_subtypes = data.get("custom_subtypes", {})
        self.custom_parts = data.get("custom_parts", {})
        self.custom_connections = data.get("custom_connections", {})


class AbilityBalancer:
    """Tracks competence across all known concepts, subtypes, and parts to equalize ability."""

    _instance: AbilityBalancer | None = None

    def __init__(self, state_dir: Path | str | None = None) -> None:
        self.state_dir = Path(state_dir).resolve() if state_dir else Path("./state").resolve()
        self.store_path = self.state_dir / "visual_learning" / "ability_balancer.json"
        self.abilities: dict[str, float] = {}  # 0.0 to 1.0 competence
        self.trials: dict[str, int] = {}
        self.load()

    @classmethod
    def current(cls, state_dir: Path | str | None = None) -> "AbilityBalancer":
        if cls._instance is None:
            cls._instance = cls(state_dir)
        return cls._instance

    def record_ability(
        self,
        concept: str,
        confidence: float,
        drawing_error: float | None = None,
    ) -> float:
        """Record or update measured ability for a concept, subtype, or part."""
        c = " ".join(str(concept).lower().split())
        conf = float(np.clip(confidence, 0.0, 1.0))
        err_term = 1.0 - min(1.0, float(drawing_error) * 10.0) if drawing_error is not None else conf
        instant_ability = 0.5 * conf + 0.5 * err_term

        old = self.abilities.get(c)
        if old is None:
            new_ability = instant_ability
        else:
            new_ability = 0.70 * old + 0.30 * instant_ability

        self.abilities[c] = round(float(new_ability), 4)
        self.trials[c] = int(self.trials.get(c, 0)) + 1
        self.save()
        return self.abilities[c]

    def record_visual_operations(self, subject: str, visual_ops: dict[str, Any]) -> dict[str, float]:
        """Intention (2026-11-07): competence recorded for what the readings MEASURED - centering, contours,
        segmentation, fine details, pose, sharpening, depth, temporal - and nothing for a reading that has no score.
        Before this a missing score was invented as 0.5 and written down as an ability (Andrew: a made-up number
        "would directly fly in the face of the adaptive concept"). The answer names what is known; None is unknown."""
        sub = " ".join(str(subject).lower().split())

        def score_of(reading) -> float | None:
            """Intention: the reading's score as a number, or None when the reading has none."""
            value = reading.get("score") if isinstance(reading, dict) else None
            return float(value) if isinstance(value, (int, float)) else None

        def record(name: str, value: float | None) -> None:
            if value is not None:
                self.record_ability(name, float(value))

        record(f"{sub} centering", score_of(visual_ops.get("centering")))
        record(f"{sub} contours", score_of(visual_ops.get("contours")))
        record(f"{sub} segmentation", score_of(visual_ops.get("segmentation")))
        frequency = visual_ops.get("frequency") if isinstance(visual_ops.get("frequency"), dict) else {}
        high_ratio = frequency.get("high_ratio")
        if isinstance(high_ratio, (int, float)):
            record(f"{sub} fine details", min(1.0, float(high_ratio) * 3.0))

        pose_info = visual_ops.get("pose") if isinstance(visual_ops.get("pose"), dict) else {}
        pose_type = pose_info.get("pose_type")
        pose_score = score_of(pose_info)
        if pose_type:
            record(f"{sub} {pose_type}", pose_score)
        record(f"{sub} pose matching", pose_score)

        sharp_info = visual_ops.get("sharpening") if isinstance(visual_ops.get("sharpening"), dict) else {}
        sharp_score = score_of(sharp_info)
        if sharp_info:
            record(f"{sub} {sharp_info.get('classification', 'sharp image')}", sharp_score)
            record(f"{sub} sharp image", sharp_score)

        depth_info = visual_ops.get("depth") if isinstance(visual_ops.get("depth"), dict) else {}
        depth_score = score_of(depth_info)
        if depth_info:
            record(f"{sub} {depth_info.get('depth_layer', 'layered depth')}", depth_score)
            record(f"{sub} depth estimation", depth_score)
            record(f"{sub} 3d depth", depth_score)

        temporal_info = visual_ops.get("temporal") if isinstance(visual_ops.get("temporal"), dict) else {}
        temp_score = score_of(temporal_info)
        record(f"{sub} 4d spatio temporal", temp_score)
        record(f"{sub} 3d motion trajectory", temp_score)

        res = {
            "centering": self.abilities.get(f"{sub} centering"),
            "contours": self.abilities.get(f"{sub} contours"),
            "segmentation": self.abilities.get(f"{sub} segmentation"),
            "fine_details": self.abilities.get(f"{sub} fine details"),
        }
        if pose_type:
            res["pose"] = self.abilities.get(f"{sub} {pose_type}")
        if sharp_info:
            res["sharpening"] = self.abilities.get(f"{sub} sharp image")
        if depth_info:
            res["depth"] = self.abilities.get(f"{sub} depth estimation")
        if temporal_info:
            res["temporal"] = self.abilities.get(f"{sub} 4d spatio temporal")

        return res

    def mean_ability(self, concepts: Sequence[str] | None = None) -> float:
        """Calculate mean competence across the given or all known concepts."""
        pool = concepts if concepts else list(self.abilities.keys())
        scores = [self.abilities[c] for c in pool if c in self.abilities]
        return float(np.mean(scores)) if scores else 0.50

    def equalize_weights(self, concepts: Sequence[str]) -> dict[str, float]:
        """Compute equalizing training weights so lagging concepts get prioritized turns.

        Concepts below the mean ability receive an elevated training weight (up to 2.5x);
        concepts above the mean receive lower maintenance weights (down to 0.4x).
        """
        if not concepts:
            return {}
        clean_concepts = [" ".join(str(c).lower().split()) for c in concepts]
        measured_in_pool = [self.abilities[c] for c in clean_concepts if c in self.abilities]
        if not measured_in_pool or len(set(clean_concepts)) <= 1:
            return {c: 1.0 for c in clean_concepts}

        mean_val = float(np.mean(measured_in_pool))

        weights = {}
        for c in clean_concepts:
            ab = self.abilities.get(c, mean_val * 0.70)  # unmeasured concepts in mixed pool start lower to encourage learning
            diff = mean_val - ab
            w = 1.0 + 2.5 * diff
            weights[c] = round(float(np.clip(w, 0.40, 2.50)), 3)

        return weights

    def prioritize_underperforming(self, concepts: Sequence[str], top_k: int = 5) -> list[str]:
        """Return the concepts/parts currently lagging furthest behind."""
        weights = self.equalize_weights(concepts)
        ranked = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
        return [c for c, _ in ranked[:top_k]]

    def save(self) -> None:
        """Persist ability levels."""
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "abilities": self.abilities,
            "trials": self.trials,
        }
        from warp2.record.kept_file import write_kept
        write_kept(self.store_path, data, indent=2)

    def load(self) -> None:
        """Load persisted ability levels."""
        if not self.store_path.is_file():
            return
        from warp2.record.kept_file import read_kept
        data = read_kept(self.store_path, dict)  # unreadable stops here; never left empty and saved over
        self.abilities = {str(k): float(v) for k, v in data.get("abilities", {}).items()}
        self.trials = {str(k): int(v) for k, v in data.get("trials", {}).items()}
