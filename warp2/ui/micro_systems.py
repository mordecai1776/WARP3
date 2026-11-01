# WARP2/warp2/ui/micro_systems.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/micro_systems.py
#  Used by   : warp2/ui/observer.py, tests.
#  Uses      : ast, json, pathlib, tkinter, typing.
#  Description:
#    Modular Situational Micro-Systems Registry and Dockable Tools.
#  User intention (Andrew):
#    "there are thousands of other small systems that can be helpfull for a
#    person or a situation... it should be adaptive."
# ============================================================================
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass
class MicroSystemDef:
    """Metadata and activation definition for a situational micro-system."""
    id: str
    name: str
    icon: str
    category: str
    description: str
    situational_trigger: str | None = None  # Threat event or error condition that auto-surfaces it
    action_label: str = "Launch"


class ASTSyntaxProbe:
    """Situational micro-tool for rapid Python AST parsing and invariant diagnosis."""
    id = "ast_syntax"
    name = "AST Syntax & Invariants Probe"
    icon = "🔬"
    category = "diagnostics"
    description = "Inspects Python AST structure and catches syntax/loop flaws."

    @staticmethod
    def validate_code(code: str) -> dict[str, Any]:
        """Intention: parse a code snippet and say if it is valid, how many AST nodes, and if it has a bare while-True loop."""
        try:
            tree = ast.parse(code)
            node_types = [type(n).__name__ for n in ast.walk(tree)]
            has_while_true = False
            for node in ast.walk(tree):
                if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                    has_while_true = True
                    break
            return {
                "valid": True,
                "node_count": len(node_types),
                "nodes_sample": node_types[:5],
                "has_infinite_loop_hazard": has_while_true,
                "message": "Syntax valid. No parse errors." if not has_while_true else "Warning: Unbounded while-true loop detected.",
            }
        except SyntaxError as err:
            return {
                "valid": False,
                "node_count": 0,
                "error_line": err.lineno,
                "error_offset": err.offset,
                "message": f"SyntaxError at line {err.lineno}: {err.msg}",
            }


class ModelFlawRadar:
    """Situational micro-tool for model fleet competency and signature flaw analysis."""
    id = "model_flaw"
    name = "Model Flaw Radar & Attention Tuner"
    icon = "🩺"
    category = "models"
    description = "Analyzes recurring failure modes and recommends equalizer depths."

    @staticmethod
    def recommend_depths(flaws: list[str]) -> dict[str, int]:
        """Intention: a band is named only because a flaw observed in the
        fleet points at it (2026-09-20). It used to start from four depths
        written into the code, so a fleet with nothing observed was still
        shown four "recommended" dials as though they had been worked out."""
        depths: dict[str, int] = {}
        for band in ("structural", "logic", "action", "semantic"):
            depths.pop(band, None)
        for f in flaws:
            flaw_str = f.lower()
            if "syntax" in flaw_str or "ast" in flaw_str:
                depths["structural"] = max(depths.get("structural", 0), 3)
            if "logic" in flaw_str or "infinite" in flaw_str:
                depths["logic"] = max(depths.get("logic", 0), 3)
            if "action" in flaw_str or "tool" in flaw_str:
                depths["action"] = max(depths.get("action", 0), 2)
            if "semantic" in flaw_str or "context" in flaw_str:
                depths["semantic"] = max(depths.get("semantic", 0), 3)
        return depths


class KnowledgeEgoProbe:
    """Situational micro-tool for rapid semantic entity lookup across the store's facts."""
    id = "knowledge_ego"
    name = "Knowledge Graph Ego-Probe"
    icon = "🕸️"
    category = "knowledge"
    description = "Quick 1-hop upstream and downstream concept neighbor search."

    @staticmethod
    def query_concept(concept_name: str, snapshot: dict[str, Any]) -> dict[str, Any]:
        """Intention: find graph nodes in a snapshot whose id, label, name or definition contain the word; top 5 shown."""
        concept_clean = concept_name.lower().strip()
        kg = snapshot.get("kg") or snapshot.get("knowledge_graph", {})
        kg_nodes = kg.get("nodes", [])
        matches = [
            n for n in kg_nodes
            if concept_clean in str(n.get("id", "")).lower()
            or concept_clean in str(n.get("label", "")).lower()
            or concept_clean in str(n.get("name", "")).lower()
            or concept_clean in str(n.get("definition", "")).lower()
        ]
        return {
            "query": concept_name,
            "match_count": len(matches),
            "top_matches": matches[:5],
        }


class VRAMHardwareProbe:
    """Situational micro-tool for GPU memory context monitoring and token burn rate."""
    id = "vram_hardware"
    name = "VRAM Hardware & Context Gauge"
    icon = "⚡"
    category = "hardware"
    description = "Monitors context allocation and local inference resources."

    @staticmethod
    def calculate_footprint(models: list[dict[str, Any]]) -> dict[str, Any]:
        """What the machine really says about its memory, and nothing else.

        Intention (2026-09-20): this used to report "Estimated KV-Cache
        VRAM" as tokens x 2 / 1MB — no layers, no heads, no dtype — and call
        the hardware "Healthy / In-Budget" under a 16 GB line, without ever
        asking the machine anything. Now the card reads the graphics memory
        if there is a card to ask, and says it is not measured if there is
        not. Models with no recorded context budget are not counted as
        4,096 each; they are counted as not recorded.
        """
        budgets = [int(m.get("context_budget", 0) or 0) for m in models]
        recorded = [b for b in budgets if b > 0]
        free_gb = used_gb = total_gb = None
        try:
            import torch
            if torch.cuda.is_available():
                free, total = torch.cuda.mem_get_info()
                free_gb = round(free / 1e9, 2)
                total_gb = round(total / 1e9, 2)
                used_gb = round((total - free) / 1e9, 2)
        except Exception:  # Intention: no torch or no GPU is normal; the GPU numbers stay None and are shown as not measured.
            pass
        return {
            "total_context_tokens": sum(recorded),
            "models_with_budget": len(recorded),
            "loaded_model_count": len(models),
            "graphics_memory_total_gb": total_gb,
            "graphics_memory_used_gb": used_gb,
            "graphics_memory_free_gb": free_gb,
        }


class DiffInspectorProbe:
    """Situational micro-tool for what the projects hold."""
    id = "diff_inspector"
    name = "Worktree Inspector"
    icon = "📜"
    category = "version_control"
    description = "Counts the projects and the Python sources in them."

    @staticmethod
    def inspect_projects(projects: list[dict[str, Any]]) -> dict[str, Any]:
        """Intention: counts, and only counts (2026-09-20). It used to
        return `ready_for_gate: True` always, which the cockpit printed as
        "READY FOR GATE", and its file count was every Python file in every
        project, shown as though it were pending changes."""
        return {
            "active_projects": len(projects),
            "total_files": sum(int(p.get("python_files", 0)) for p in projects),
        }


class MicroSystemRegistry:
    """Central registry of extensible situational micro-tools."""

    _SYSTEMS: dict[str, MicroSystemDef] = {
        "ast_syntax": MicroSystemDef(
            id="ast_syntax",
            name="AST Syntax & Invariants Probe",
            icon="🔬",
            category="diagnostics",
            description="Quick Python syntax verification & loop invariant diagnosis.",
            situational_trigger="syntax_error",
            action_label="Run Syntax Diagnostic",
        ),
        "model_flaw": MicroSystemDef(
            id="model_flaw",
            name="Model Flaw Radar & Attention Tuner",
            icon="🩺",
            category="models",
            description="Analyzes model failure modes and recommends equalizer profiles.",
            situational_trigger="model_failure",
            action_label="Diagnose Model",
        ),
        "knowledge_ego": MicroSystemDef(
            id="knowledge_ego",
            name="Knowledge Graph Ego-Probe",
            icon="🕸️",
            category="knowledge",
            description="Searches 1-hop upstream/downstream concept neighbors.",
            situational_trigger="unmapped_concept",
            action_label="Search Knowledge",
        ),
        "vram_hardware": MicroSystemDef(
            id="vram_hardware",
            name="VRAM Hardware & Context Gauge",
            icon="⚡",
            category="hardware",
            description="Reads the graphics memory, and the recorded context budgets.",
            situational_trigger="high_context",
            action_label="Inspect Memory",
        ),
        "diff_inspector": MicroSystemDef(
            id="diff_inspector",
            name="Sovereign Worktree Diff Inspector",
            icon="📜",
            category="version_control",
            description="Counts the projects and the Python sources in them.",
            situational_trigger="pre_gate_verification",
            action_label="Inspect Diffs",
        ),
    }

    @classmethod
    def get_all(cls) -> list[MicroSystemDef]:
        """Intention: every registered micro-tool, for the cockpit's micro-tool shelf."""
        return list(cls._SYSTEMS.values())

    @classmethod
    def get(cls, micro_id: str) -> MicroSystemDef | None:
        """Intention: one micro-tool by its id, or None; used when a shelf button opens its dialog."""
        return cls._SYSTEMS.get(micro_id)

    @classmethod
    def find_by_trigger(cls, trigger: str) -> list[MicroSystemDef]:
        """Intention: the micro-tools that are meant to be offered for a given situation trigger."""
        return [m for m in cls._SYSTEMS.values() if m.situational_trigger == trigger]
