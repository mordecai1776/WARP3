# WARP3/warp2/train/tests/test_block_analyzer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_block_analyzer.py
#  Used by   : pytest.
#  Uses      : warp2/train/block_analyzer.py, warp2/train/training_blocks.py.
#  Description:
#    Tests that BlockAnalyzer extracts what each training block does, pulls
#    out its operations and capabilities, and correctly rates and weights it
#    for training.
#  User intention (Andrew, 2026-09-26):
#    "it should get what the training blocks are form a system that anilizes
#    what each one does through a system that pulls that out and use that to
#    rate and weight things for training."
# ============================================================================
from __future__ import annotations

from pathlib import Path
import tempfile

from warp2.train.block_analyzer import BlockAnalyzer, BlockProfile
from warp2.train.training_blocks import TrainingBlock, TrainingBlockIngestor


class FakeStore:
    def __init__(self):
        self.facts = []

    def assert_fact(self, subject: str, relation: str, attr: str = "", value: str = ""):
        self.facts.append({"subject": subject, "relation": relation, "attr": attr, "value": value})
        return f"fact:{len(self.facts)}"

    def current(self, subject: str = None, attr: str = None):
        res = self.facts
        if subject:
            res = [f for f in res if f["subject"] == subject]
        if attr:
            res = [f for f in res if f.get("attr") == attr]
        return res


def test_code_block_analysis_extracts_what_it_does():
    """Verify AST parsing, operation extraction, capability detection, and rating on code."""
    analyzer = BlockAnalyzer()
    code = (
        "class Trie:\n"
        "    def __init__(self):\n"
        "        self.children = {}\n"
        "    def insert(self, word: str) -> None:\n"
        "        curr = self.children\n"
        "        for ch in word:\n"
        "            if ch not in curr:\n"
        "                curr[ch] = {}\n"
        "            curr = curr[ch]\n"
        "        curr['#'] = True\n"
        "    def search(self, word: str) -> bool:\n"
        "        curr = self.children\n"
        "        for ch in word:\n"
        "            if ch not in curr:\n"
        "                return False\n"
        "            curr = curr[ch]\n"
        "        return '#' in curr\n"
        "t = Trie()\n"
        "t.insert('apple')\n"
        "assert t.search('apple') is True\n"
        "assert t.search('app') is False\n"
    )
    block = TrainingBlock(
        block_id="b_trie_01",
        domain="code",
        subject="Trie",
        intent="Implement prefix tree Trie with insert and search",
        positive={"code": code, "proven": True},
        negative={"defect": "KeyError when searching missing prefix"},
        weight=1.0,
        modality="code",
        provenance={"behavior_verified": True},
    )

    profile = analyzer.analyze(block)

    # 1. Extracted what it does
    assert "Trie" in profile.what_it_does
    assert "Defines" in profile.what_it_does or "branch" in profile.what_it_does

    # 2. Operations pulled out
    assert any("Trie" in op for op in profile.operations)
    assert any("insert" in op for op in profile.operations)
    assert any("assert" in op for op in profile.operations)

    # 3. Capabilities recognized
    assert "tree_structure" in profile.capabilities

    # 4. Soundness, complexity, and rating
    assert profile.soundness >= 0.85
    assert profile.complexity >= 0.3
    assert profile.rating >= 0.60
    assert profile.recommended_weight > 1.0


def test_code_syntax_error_is_penalized():
    """Verify that syntax errors are caught, soundness is minimized, and weight is dampened."""
    analyzer = BlockAnalyzer()
    broken_code = "def broken(:\n  return 123"
    block = TrainingBlock(
        block_id="b_broken_01",
        domain="code",
        subject="broken_func",
        intent="Broken function with syntax error",
        positive={"code": broken_code},
        negative={},
        weight=1.0,
        modality="code",
    )

    profile = analyzer.analyze(block)
    assert any("syntax_error" in f for f in profile.faults)
    assert profile.soundness <= 0.10
    assert profile.rating < 0.40
    assert profile.recommended_weight <= 0.40


def test_logic_block_analysis():
    """Verify that logic proof blocks are analyzed with constraint extraction."""
    analyzer = BlockAnalyzer()
    proof = (
        "CSP Constraint Backtracking Solver for Graph coloring\n"
        "Variables: V1, V2, V3. Domains: {Red, Green, Blue}.\n"
        "Constraints: V1 != V2, V2 != V3.\n"
        "Step 1: Assign V1 = Red.\n"
        "Step 2: Assign V2 = Green.\n"
        "Step 3: Assign V3 = Red. Solution sound and proven.\n"
    )
    block = TrainingBlock(
        block_id="b_logic_01",
        domain="logic",
        subject="Graph coloring",
        intent="Solve 3-coloring via constraint satisfaction",
        positive={"proof": proof},
        negative={"fallacy": "Adjacent vertices sharing color Red"},
        weight=1.0,
        modality="logic",
        provenance={"proven": True},
    )

    profile = analyzer.analyze(block)
    assert "Logical proof" in profile.what_it_does
    assert any("solver:backtracking" in op or "solver:constraint" in op for op in profile.operations)
    assert "logic_proof" in profile.capabilities
    assert profile.soundness >= 0.90
    assert profile.rating >= 0.60


def test_training_block_ingestor_pull_from_kg_rates_and_weights():
    """Verify that TrainingBlockIngestor pulls blocks from the KG with functional analysis attached."""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = FakeStore()
        ingestor = TrainingBlockIngestor(tmpdir, store=store)

        code = (
            "def binary_search(arr, target):\n"
            "    low, high = 0, len(arr) - 1\n"
            "    while low <= high:\n"
            "        mid = (low + high) // 2\n"
            "        if arr[mid] == target: return mid\n"
            "        elif arr[mid] < target: low = mid + 1\n"
            "        else: high = mid - 1\n"
            "    return -1\n"
            "assert binary_search([1, 3, 5], 3) == 1\n"
        )
        bid = ingestor.ingest_code(
            concept="Search",
            domain="algorithms",
            recipe_name="binary_search",
            code=code,
            test_msg="passed 1 assertion",
            proven=True,
        )

        # Pull from KG
        pulled = ingestor.pull_from_kg(limit=10)
        assert len(pulled) == 1
        b = pulled[0]

        # Verify functional analysis attached
        assert "what_it_does" in b.signals
        assert "binary_search" in b.signals["what_it_does"]
        assert b.features.get("block_rating", 0.0) > 0.5
        assert b.features.get("soundness", 0.0) >= 0.8
        assert b.weight > 0.8

        # Verify Store facts were recorded
        facts = store.current(subject=f"block:{bid}")
        attrs = {f["attr"]: f["value"] for f in facts}
        assert "what_it_does" in attrs
        assert "block_rating" in attrs
        assert "rated_weight" in attrs
