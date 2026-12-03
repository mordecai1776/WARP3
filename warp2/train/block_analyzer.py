# WARP3/warp2/train/block_analyzer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/block_analyzer.py
#  Used by   : warp2/train/training_blocks.py (TrainingBlockIngestor),
#              warp2/train/learned_weight.py (LearnedWeight),
#              warp2/train/dataset.py (GroundTruthSynthesizer),
#              warp2/wise_men/tests (the vote weight kept through rating).
#  Uses      : warp2/util.py (now_iso, sha256_hex); stdlib ast, dataclasses,
#              json, re.
#  Description:
#    Analyzes what each training block does: inspects code syntax trees, logic
#    proof steps, modality payloads, and graded outputs, pulls out its
#    operations, capabilities, and soundness, and derives composite quality
#    ratings and calibrated training weights. A rating always starts from the
#    weight the block had at its first rating (`rated_from`, kept in its
#    signals), so reading a block again never compounds its weight.
#  User intention (Andrew, 2026-09-26):
#    "it should get what the training blocks are form a system that anilizes
#    what each one does through a system that pulls that out and use that to
#    rate and weight things for training. something like that should be in
#    there"
# ============================================================================
from __future__ import annotations

import ast
from dataclasses import dataclass, field
import json
import re
from typing import Any

from warp2.util import now_iso, sha256_hex
from warp2.record.swallowed import noted

# Common algorithmic and behavioral families recognized in code blocks
_CAPABILITY_PATTERNS = {
    "tree_structure": re.compile(r"\b(trie|tree|node|binary_search_tree|avl|red_black|segment_tree|heap)\b", re.I),
    "graph_algorithm": re.compile(r"\b(graph|bfs|dfs|dijkstra|bellman_ford|topological|adjacency|edge|vertex)\b", re.I),
    "dynamic_programming": re.compile(r"\b(memo|dp|memoization|fibonacci|knapsack|longest_common|grid_paths)\b", re.I),
    "constraint_satisfaction": re.compile(r"\b(csp|backtrack|constraint|sat|solve_puzzle|coloring)\b", re.I),
    "sorting_and_search": re.compile(r"\b(binary_search|quicksort|mergesort|radix|bisect|partition)\b", re.I),
    "parsing_and_lexer": re.compile(r"\b(tokenize|lexer|parse|ast|grammar|parser|expression_eval)\b", re.I),
    "hash_and_cache": re.compile(r"\b(lru_cache|cache|hash_table|bloom_filter|hashmap|memoize)\b", re.I),
    "state_machine": re.compile(r"\b(state_machine|fsm|transition|automaton|step_state)\b", re.I),
    "cryptography_and_hashing": re.compile(r"\b(sha256|hmac|hashlib|aes|rsa|digest|signature)\b", re.I),
    "geometry_and_spatial": re.compile(r"\b(point|vector|matrix|bbox|distance|polygon|ray|intersect)\b", re.I),
    "system_and_file": re.compile(r"\b(atomic_write|pathlib|shutil|os_path|read_bytes|filesystem)\b", re.I),
}


@dataclass
class BlockProfile:
    """The functional profile of one training block: what it does, how sound it is, and its derived rating and weight.

    Intention: carries structured operations, capabilities, complexity, and
    soundness extracted directly from the block's positive and negative
    behavioral representations.
    """

    block_id: str
    domain: str
    modality: str
    what_it_does: str
    operations: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    complexity: float = 0.5
    soundness: float = 0.5
    contrast_clarity: float = 0.5
    faults: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    rating: float = 0.5
    recommended_weight: float = 1.0

    def as_dict(self) -> dict[str, Any]:
        """Intention: plain serializable data for KG node details and Store facts."""
        return {
            "block_id": self.block_id,
            "domain": self.domain,
            "modality": self.modality,
            "what_it_does": self.what_it_does,
            "operations": self.operations,
            "capabilities": self.capabilities,
            "complexity": round(self.complexity, 3),
            "soundness": round(self.soundness, 3),
            "contrast_clarity": round(self.contrast_clarity, 3),
            "faults": self.faults,
            "metrics": self.metrics,
            "rating": round(self.rating, 3),
            "recommended_weight": round(self.recommended_weight, 3),
        }


class BlockAnalyzer:
    """Analyzes what each training block does and derives quality ratings and weights.

    Intention: provides deep structural, functional, and behavioral extraction
    across code ASTs, logic proofs, multimodal observations, and model outputs,
    answering in plain terms what the block accomplishes and how heavily it
    should be weighed during training.
    """

    def __init__(self, store: Any = None) -> None:
        """Intention: `store` is the KG Store; when given, facts are asserted on analysis."""
        self.store = store

    def analyze(self, block: Any) -> BlockProfile:
        """Intention: analyze what any training block does and return its functional profile."""
        bid = getattr(block, "block_id", "") or str((block if isinstance(block, dict) else {}).get("block_id") or "")
        domain = getattr(block, "domain", "") or str((block if isinstance(block, dict) else {}).get("domain") or "general")
        modality = getattr(block, "modality", "") or str((block if isinstance(block, dict) else {}).get("modality") or "code")
        subject = getattr(block, "subject", "") or str((block if isinstance(block, dict) else {}).get("subject") or "")
        intent = getattr(block, "intent", "") or str((block if isinstance(block, dict) else {}).get("intent") or "")
        positive = getattr(block, "positive", None) if not isinstance(block, dict) else block.get("positive")
        negative = getattr(block, "negative", None) if not isinstance(block, dict) else block.get("negative")
        prov = getattr(block, "provenance", {}) if not isinstance(block, dict) else block.get("provenance", {})
        weight = float(getattr(block, "weight", 1.0) or 1.0)

        # Route by modality / domain
        if modality == "code" or domain in ("code", "project"):
            profile = self._analyze_code_block(bid, domain, modality, subject, intent, positive, negative, prov, weight)
        elif modality == "logic" or domain == "logic":
            profile = self._analyze_logic_block(bid, domain, modality, subject, intent, positive, negative, prov, weight)
        elif modality in ("image", "video", "visual", "multimodal") or domain == "visual":
            profile = self._analyze_multimodal_block(bid, domain, modality, subject, intent, positive, negative, prov, weight)
        else:
            profile = self._analyze_general_block(bid, domain, modality, subject, intent, positive, negative, prov, weight)

        return profile

    def rate_and_weight(self, block: Any, persist_facts: bool = True) -> BlockProfile:
        """Intention: analyze the block, set its weight and features, and assert Store facts."""
        _set_weight(block, _rated_from(block))
        profile = self.analyze(block)

        # Apply profile ratings onto the block object
        if hasattr(block, "weight"):
            block.weight = profile.recommended_weight
        elif isinstance(block, dict):
            block["weight"] = profile.recommended_weight

        if hasattr(block, "features") and isinstance(block.features, dict):
            block.features["block_rating"] = profile.rating
            block.features["complexity"] = profile.complexity
            block.features["soundness"] = profile.soundness
            block.features["contrast_clarity"] = profile.contrast_clarity
        elif isinstance(block, dict) and "features" in block and isinstance(block["features"], dict):
            block["features"]["block_rating"] = profile.rating
            block["features"]["complexity"] = profile.complexity
            block["features"]["soundness"] = profile.soundness

        if hasattr(block, "signals") and isinstance(block.signals, dict):
            block.signals["what_it_does"] = profile.what_it_does
            block.signals["operations"] = profile.operations
            block.signals["capabilities"] = profile.capabilities
        elif isinstance(block, dict) and "signals" in block and isinstance(block["signals"], dict):
            block["signals"]["what_it_does"] = profile.what_it_does

        if hasattr(block, "concept_aspect") and isinstance(block.concept_aspect, dict):
            block.concept_aspect["what_it_does"] = profile.what_it_does

        # Assert facts into the Knowledge Graph Store if connected and requested
        if persist_facts and self.store is not None and profile.block_id:
            node_key = f"block:{profile.block_id}"
            try:
                self.store.assert_fact(node_key, "has", attr="what_it_does", value=profile.what_it_does[:500])
                self.store.assert_fact(node_key, "has", attr="block_rating", value=str(profile.rating))
                self.store.assert_fact(node_key, "has", attr="rated_weight", value=str(profile.recommended_weight))
                if profile.capabilities:
                    self.store.assert_fact(node_key, "has", attr="capabilities", value=",".join(profile.capabilities[:10]))
            except Exception as exc:
                noted("warp2/train/block_analyzer.py:BlockAnalyzer.rate_and_weight", exc)

        return profile

    def _analyze_code_block(
        self,
        bid: str,
        domain: str,
        modality: str,
        subject: str,
        intent: str,
        positive: Any,
        negative: Any,
        prov: dict,
        base_weight: float,
    ) -> BlockProfile:
        """Intention: inspect code syntax, defined symbols, operations, assertions, and complexity."""
        code_str = ""
        if isinstance(positive, dict):
            code_str = positive.get("code") or positive.get("response") or positive.get("implementation") or ""
        elif isinstance(positive, str):
            code_str = positive

        test_str = ""
        if isinstance(positive, dict):
            test_str = positive.get("test") or positive.get("verification") or positive.get("test_msg") or ""

        neg_code = ""
        if isinstance(negative, dict):
            neg_code = negative.get("code") or negative.get("error") or negative.get("defect") or ""
        elif isinstance(negative, str):
            neg_code = negative

        defines: list[str] = []
        operations: list[str] = []
        capabilities: set[str] = set()
        faults: list[str] = []
        has_syntax_error = False
        branches = 0
        loops = 0
        assertions = 0
        calls = 0

        # 1. Parse AST
        if code_str:
            try:
                tree = ast.parse(code_str)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        defines.append(f"def:{node.name}")
                        args = [a.arg for a in node.args.args]
                        operations.append(f"func:{node.name}({','.join(args)})")
                    elif isinstance(node, ast.ClassDef):
                        defines.append(f"class:{node.name}")
                        operations.append(f"class:{node.name}")
                    elif isinstance(node, ast.If):
                        branches += 1
                    elif isinstance(node, (ast.For, ast.While)):
                        loops += 1
                    elif isinstance(node, (ast.Try, ast.TryStar)):
                        operations.append("op:try_except")
                    elif isinstance(node, ast.Assert):
                        assertions += 1
                        operations.append("assert:statement")
                    elif isinstance(node, ast.Call):
                        calls += 1
                        func_name = ""
                        if isinstance(node.func, ast.Name):
                            func_name = node.func.id
                        elif isinstance(node.func, ast.Attribute):
                            func_name = node.func.attr
                        if func_name.startswith("assert"):
                            assertions += 1
                            operations.append(f"assert:{func_name}")
                        elif func_name in ("append", "pop", "insert", "get", "update", "add", "remove"):
                            operations.append(f"container:{func_name}")
            except SyntaxError as e:
                has_syntax_error = True
                faults.append(f"syntax_error:{e.msg}")

        # 2. Extract capabilities from text / symbols / subject
        full_text = f"{subject} {intent} {code_str} {test_str}"
        for cap, regex in _CAPABILITY_PATTERNS.items():
            if regex.search(full_text):
                capabilities.add(cap)

        # 3. Soundness computation
        is_proven = prov.get("behavior_verified", False) or prov.get("gate_accepted", False) or ("passed" in test_str.lower())
        if has_syntax_error:
            soundness = 0.05
        elif is_proven:
            soundness = 0.95
        elif assertions > 0:
            soundness = 0.80
        elif defines:
            soundness = 0.65
        else:
            soundness = 0.40

        # 4. Complexity computation
        lines = len(code_str.strip().splitlines()) if code_str else 0
        raw_comp = (len(defines) * 0.15) + (branches * 0.08) + (loops * 0.12) + (assertions * 0.10) + min(0.3, lines / 60.0)
        complexity = max(0.1, min(1.0, raw_comp))

        # 5. Contrast clarity
        contrast_clarity = 0.85 if neg_code else 0.50

        # 6. Functional description (what it does)
        summary_parts = []
        if defines:
            summary_parts.append(f"Defines {', '.join(defines[:4])}")
        if capabilities:
            summary_parts.append(f"exercises {', '.join(sorted(capabilities)[:3])}")
        if assertions > 0:
            summary_parts.append(f"verified by {assertions} assertion(s)")
        elif is_proven:
            summary_parts.append("proven by test execution")
        if branches or loops:
            summary_parts.append(f"with {branches} branch(es) and {loops} loop(s)")

        what_it_does = f"{intent or subject}: " + ("; ".join(summary_parts) if summary_parts else "Executable code implementation.")

        # 7. Composite rating & weight
        cap_val = min(1.0, len(capabilities) * 0.3 + (0.2 if defines else 0.0))
        rating = max(0.01, min(1.0, (soundness * 0.35) + (complexity * 0.25) + (cap_val * 0.20) + (contrast_clarity * 0.20)))

        # Recommended weight: elevated for sound, non-trivial algorithms; damped for syntax/unverified errors
        weight_mult = 0.35 + (1.30 * rating)
        if has_syntax_error:
            weight_mult = 0.1
        rec_weight = max(0.01, min(8.0, base_weight * weight_mult))

        return BlockProfile(
            block_id=bid,
            domain=domain,
            modality=modality,
            what_it_does=what_it_does,
            operations=operations[:25],
            capabilities=sorted(capabilities),
            complexity=complexity,
            soundness=soundness,
            contrast_clarity=contrast_clarity,
            faults=faults,
            metrics={"lines": float(lines), "defines": float(len(defines)), "branches": float(branches), "loops": float(loops)},
            rating=rating,
            recommended_weight=rec_weight,
        )

    def _analyze_logic_block(
        self,
        bid: str,
        domain: str,
        modality: str,
        subject: str,
        intent: str,
        positive: Any,
        negative: Any,
        prov: dict,
        base_weight: float,
    ) -> BlockProfile:
        """Intention: inspect logic proof steps, inference rules, constraints, and soundness."""
        proof_str = ""
        if isinstance(positive, dict):
            proof_str = positive.get("proof") or positive.get("solution") or ""
        elif isinstance(positive, str):
            proof_str = positive

        is_proven = prov.get("proven", False) or ("proven" in proof_str.lower())
        soundness = 0.95 if is_proven else 0.50
        contrast_clarity = 0.85 if negative else 0.50
        complexity = min(1.0, max(0.2, len(proof_str.splitlines()) / 25.0 + 0.3))

        operations = [f"rule:{subject}"]
        if "backtracking" in proof_str.lower() or "backtracking" in intent.lower():
            operations.append("solver:backtracking")
        if "constraint" in proof_str.lower():
            operations.append("solver:constraint_propagation")
        if "resolution" in proof_str.lower():
            operations.append("solver:resolution")

        what_it_does = f"Logical proof for {subject}: {intent or 'Applies inference and constraint resolution.'}"

        rating = max(0.01, min(1.0, (soundness * 0.40) + (complexity * 0.25) + (contrast_clarity * 0.35)))
        rec_weight = max(0.01, min(8.0, base_weight * (0.4 + 1.2 * rating)))

        return BlockProfile(
            block_id=bid,
            domain=domain,
            modality=modality,
            what_it_does=what_it_does,
            operations=operations,
            capabilities=["logic_proof", "formal_reasoning"],
            complexity=complexity,
            soundness=soundness,
            contrast_clarity=contrast_clarity,
            faults=[],
            metrics={"proof_lines": float(len(proof_str.splitlines()))},
            rating=rating,
            recommended_weight=rec_weight,
        )

    def _analyze_multimodal_block(
        self,
        bid: str,
        domain: str,
        modality: str,
        subject: str,
        intent: str,
        positive: Any,
        negative: Any,
        prov: dict,
        base_weight: float,
    ) -> BlockProfile:
        """Intention: inspect perceptual features, resolution, and contrastive boundaries."""
        quality = 0.7
        if isinstance(positive, dict) and "quality" in positive:
            try:
                quality = float(positive["quality"])
            except (ValueError, TypeError):
                quality = 0.7

        contrast_clarity = 0.9 if negative else 0.5
        what_it_does = f"Visual/multimodal training sample for {subject}: {intent or 'Perceptual feature and boundary representation.'}"

        rating = max(0.01, min(1.0, quality * 0.6 + contrast_clarity * 0.4))
        rec_weight = max(0.01, min(8.0, base_weight * (0.5 + rating)))

        return BlockProfile(
            block_id=bid,
            domain=domain,
            modality=modality,
            what_it_does=what_it_does,
            operations=[f"modality:{modality}", f"subject:{subject}"],
            capabilities=["multimodal_perception", "feature_grounding"],
            complexity=quality,
            soundness=quality,
            contrast_clarity=contrast_clarity,
            faults=[],
            metrics={"perceptual_quality": quality},
            rating=rating,
            recommended_weight=rec_weight,
        )

    def _analyze_general_block(
        self,
        bid: str,
        domain: str,
        modality: str,
        subject: str,
        intent: str,
        positive: Any,
        negative: Any,
        prov: dict,
        base_weight: float,
    ) -> BlockProfile:
        """Intention: fallback analysis for general concept and synthetic blocks."""
        contrast_clarity = 0.8 if negative else 0.4
        what_it_does = f"Concept training block for {subject}: {intent or 'General domain association.'}"
        rating = 0.6 if is_proven(prov) else 0.5
        rec_weight = max(0.01, min(8.0, base_weight * (0.6 + 0.8 * rating)))

        return BlockProfile(
            block_id=bid,
            domain=domain,
            modality=modality,
            what_it_does=what_it_does,
            operations=[f"concept:{subject}"],
            capabilities=[domain, modality],
            complexity=0.5,
            soundness=0.6,
            contrast_clarity=contrast_clarity,
            faults=[],
            metrics={},
            rating=rating,
            recommended_weight=rec_weight,
        )


def is_proven(prov: dict | Any) -> bool:
    """Intention: determine whether block provenance certifies verification."""
    if not isinstance(prov, dict):
        return False
    return bool(prov.get("behavior_verified") or prov.get("gate_accepted") or prov.get("proven"))


# Intention (2026-10-09, fix 6.2): where a block keeps the weight its rating
# starts from, so every rating of it starts from the same place.
RATED_FROM = "rated_from"


def _signals(block: Any) -> dict | None:
    """Intention: the block's signals dict (object or dict form), or None when it has none to keep a note in."""
    found = getattr(block, "signals", None) if not isinstance(block, dict) else block.get("signals")
    return found if isinstance(found, dict) else None


def _rated_from(block: Any) -> float:
    """The weight this block's rating starts from: the one noted at its first rating, else its weight now (noted).

    Intention (2026-10-09, fix 6.2): THE RATING DOES NOT COMPOUND. The rated
    weight is the block's weight times its rating, and it replaced the weight;
    every later read (the KG index rebuilt from disk, each pull) rated the
    rated weight again, so a block's weight moved every time it was read.
    """
    signals = _signals(block)
    noted = signals.get(RATED_FROM) if signals is not None else None
    if isinstance(noted, (int, float)) and not isinstance(noted, bool) and noted > 0:
        return float(noted)
    raw = getattr(block, "weight", None) if not isinstance(block, dict) else block.get("weight")
    try:
        weight = float(raw) if raw is not None else 1.0
    except (TypeError, ValueError):
        weight = 1.0
    weight = weight if weight == weight and weight > 0 else 1.0
    if signals is not None:
        signals[RATED_FROM] = weight
    return weight


def _set_weight(block: Any, weight: float) -> None:
    """Intention: the block's weight set, in object or dict form."""
    if isinstance(block, dict):
        block["weight"] = float(weight)
    elif hasattr(block, "weight"):
        block.weight = float(weight)
