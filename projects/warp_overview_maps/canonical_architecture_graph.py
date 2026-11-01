# projects/warp_overview_maps/canonical_architecture_graph.py
"""Canonical Architecture Graph & RAPTOR-Style Flowchart Topology for WARP2.

Derives executable flowchart models representing the continuous WARP runner pipeline,
subsystem dependencies, and decision gates using standardized RAPTOR flowchart primitives:
  - START_END (Rounded Capsule): Loop entry & terminal boundaries
  - INPUT_OUTPUT (Parallelogram): External data, user commands, and published receipts
  - PROCESS (Rectangle): Operational pipeline stages & synthesis engines
  - DECISION (Diamond): Verification gates, proof assertions, and conditional branches
  - SUBROUTINE (Double-bordered Rectangle): Subsystem project modules
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any
import json
import time


class NodeType(str, Enum):
    START_END = "start_end"          # Capsule / Oval (Start / End)
    ASSIGNMENT = "assignment"        # Rectangle: variable <- expression
    CALL = "call"                    # Double-bordered Rectangle: Call Subchart()
    INPUT = "input"                  # Slanted Parallelogram: Input variable
    OUTPUT = "output"                # Slanted Parallelogram: Output message
    SELECTION = "selection"          # Diamond Rhombus: condition?
    LOOP = "loop"                    # Loop Header / Diamond: loop condition
    # Backward compatibility aliases
    INPUT_OUTPUT = "input"
    PROCESS = "assignment"
    DECISION = "selection"
    SUBROUTINE = "call"


class NodeStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    REFUSED = "refused"


@dataclass
class FlowchartNode:
    id: str
    node_type: NodeType
    title: str
    subtitle: str = ""
    icon: str = ""
    category: str = "general"
    source_file: str = ""
    status: NodeStatus = NodeStatus.IDLE
    status_label: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    # Layout geometry (computed during rendering layout)
    x: float = 0.0
    y: float = 0.0
    width: float = 240.0
    height: float = 64.0


@dataclass
class FlowchartEdge:
    source: str
    target: str
    label: str = ""
    edge_type: str = "default"  # default, true_branch, false_branch, loop_back

    @property
    def is_loopback(self) -> bool:
        return self.edge_type in ("loop_back", "loopback")


@dataclass
class FlowchartGraph:
    name: str
    title: str
    description: str
    nodes: dict[str, FlowchartNode] = field(default_factory=dict)
    edges: list[FlowchartEdge] = field(default_factory=list)
    active_node_id: str | None = None
    pass_number: int = 1

    def add_node(self, node: FlowchartNode) -> FlowchartNode:
        self.nodes[node.id] = node
        return node

    def add_edge(self, source: str, target: str, label: str = "", edge_type: str = "default") -> FlowchartEdge:
        edge = FlowchartEdge(source=source, target=target, label=label, edge_type=edge_type)
        self.edges.append(edge)
        return edge


def _read_recent_journals(state_dir: Path, max_lines: int = 20) -> list[dict]:
    """Read recent run journal entries to deduce live stage activity."""
    journals = Path(state_dir) / "journals"
    candidates = []
    if journals.is_dir():
        for name in ("continuous.jsonl", "run.jsonl"):
            p = journals / name
            if p.is_file():
                try:
                    candidates.append((p.stat().st_mtime, p))
                except OSError:
                    pass
        candidates.sort(reverse=True)
    if not candidates:
        return []
    lane = candidates[0][1]
    try:
        from warp2.record.journal import last_lines
        lines = last_lines(lane, max_lines)
        entries = []
        for l in lines:
            try:
                entries.append(json.loads(l))
            except Exception:
                pass
        return entries
    except Exception:
        return []


def _is_runner_alive(state_dir: Path) -> bool:
    """Check if the continuous runner is actively executing."""
    try:
        from warp2.record.processes import Processes
        for row in Processes().snapshot():
            if str(row.get("role")) == "run" and row.get("state") != "gone":
                return True
    except Exception:
        pass
    return False


def build_warp_pipeline_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct the authentic RAPTOR execution flowchart for the WARP continuous runner.

    Models the full algorithmic lifecycle in authentic RAPTOR syntax:
      Start -> taken <- 0 -> stop_guard.raised?
      -> Loop (taken < rounds_wanted?)
         -> taken <- taken + 1
         -> Input online_concepts & requests
         -> Call VisualLearning.practice()
         -> reader_score >= 0.80? [Yes: Ingest Block / No: Call ImageTriage]
         -> Call GameArena.play_with_eye()
         -> Call CodeLearning.practice()
         -> Call LogicLearning.practice()
         -> Call ModelAnalyzer.benchmark_fleet()
         -> Call ProjectEngine.pass_once()
         -> Gate.verify(work_unit)? [Yes: Settle Done / No: Call ProofHunter]
         -> Call EyeCoTrainer.train_step()
         -> Call UniversalWeb.inflate_boundaries()
         -> Output verified_receipts_to_journal
         -> [Loop Back to Loop Header]
      -> End
    """
    root = Path(root_dir)
    state = Path(state_dir)
    graph = FlowchartGraph(
        name="warp_continuous_pipeline",
        title="WARP2 Continuous Engine [main]",
        description="RAPTOR algorithmic flowchart of the continuous runner, stages, selection gates, and loopback.",
    )

    alive = _is_runner_alive(state)
    recent_entries = _read_recent_journals(state, 30)

    # 1. Start Capsule
    graph.add_node(FlowchartNode(
        id="start_node",
        node_type=NodeType.START_END,
        title="Start",
        subtitle="Initiate pass loop",
        category="terminal",
        status=NodeStatus.PASSED if alive else NodeStatus.IDLE,
        status_label="ACTIVE" if alive else "STANDBY",
        details={"process_alive": alive},
    ))

    # 2. Assignment: Initialize pass counter
    graph.add_node(FlowchartNode(
        id="assign_init",
        node_type=NodeType.ASSIGNMENT,
        title="taken <- 0",
        subtitle="Initialize pass count",
        category="stage",
        status=NodeStatus.PASSED,
        status_label="INITIALIZED",
    ))

    # 3. Selection: Check ALL_STOP
    graph.add_node(FlowchartNode(
        id="dec_stop",
        node_type=NodeType.SELECTION,
        title="stop_guard.raised?",
        subtitle="Check locks/stop.flag",
        category="decision",
        status=NodeStatus.PASSED,
        status_label="CLEAR",
    ))

    # 4. Loop Header: Continuous Condition
    graph.add_node(FlowchartNode(
        id="loop_header",
        node_type=NodeType.LOOP,
        title="taken < rounds_wanted?",
        subtitle="Iteration condition",
        category="stage",
        status=NodeStatus.RUNNING if alive else NodeStatus.PASSED,
        status_label="LOOPING",
    ))

    # 5. Assignment: Increment counter
    graph.add_node(FlowchartNode(
        id="assign_inc",
        node_type=NodeType.ASSIGNMENT,
        title="taken <- taken + 1",
        subtitle="Advance pass number",
        category="stage",
        status=NodeStatus.PASSED,
    ))

    # 6. Input: Concept & Queue Ingestion
    graph.add_node(FlowchartNode(
        id="io_ingest",
        node_type=NodeType.INPUT,
        title="Input online_concepts & user_queue",
        subtitle="Harvest visual concepts & asks",
        category="io",
        source_file="warp2/ask/online_concepts.py",
        status=NodeStatus.PASSED,
        status_label="INGESTED",
    ))

    # 7. Call: Stage 1 Visual Learning
    graph.add_node(FlowchartNode(
        id="stage_visual",
        node_type=NodeType.PROCESS,
        title="Call VisualLearning.practice()",
        subtitle="Stage 1: Multi-round latent paint",
        icon="🎨",
        category="stage",
        source_file="projects/centering_image/eye_painter.py",
        status=NodeStatus.PASSED,
        status_label="PRACTICED",
    ))

    # 8. Selection: Reader Verification Gate
    graph.add_node(FlowchartNode(
        id="dec_reader",
        node_type=NodeType.SELECTION,
        title="reader_score >= 0.80?",
        subtitle="Verification decision",
        category="decision",
        status=NodeStatus.PASSED,
        status_label="EVALUATED",
    ))

    # 8a. Selection Yes Branch: Ingest Positive Training Block
    graph.add_node(FlowchartNode(
        id="branch_reader_yes",
        node_type=NodeType.ASSIGNMENT,
        title="ingest_visual(proven=True)",
        subtitle="Stage positive training block",
        category="stage",
        status=NodeStatus.PASSED,
    ))

    # 8b. Selection No Branch: Auto-Triage Uncertain
    graph.add_node(FlowchartNode(
        id="branch_reader_no",
        node_type=NodeType.CALL,
        title="Call ImageTriage.auto_triage()",
        subtitle="Sub-Stage 1b: Triage uncertain images",
        category="stage",
        status=NodeStatus.PASSED,
    ))

    # 9. Call: Stage 2 Eye Game Arena
    graph.add_node(FlowchartNode(
        id="stage_games",
        node_type=NodeType.PROCESS,
        title="Call GameArena.play_with_eye(game) — Eye Game Arena",
        subtitle="Stage 2: Retro game creation & self-play",
        icon="🎮",
        category="stage",
        source_file="projects/game_player/coded_arena.py",
        status=NodeStatus.PASSED,
        status_label="WON (3 steps)",
        details={"subsystems": "Retro arcade self-play and observation."},
    ))

    # 10. Call: Stage 3 Code Engine
    graph.add_node(FlowchartNode(
        id="stage_code",
        node_type=NodeType.CALL,
        title="Call CodeLearning.practice()",
        subtitle="Stage 3: Algorithm synthesis & recipe proofs",
        category="stage",
        source_file="warp2/ask/code_learning.py",
        status=NodeStatus.PASSED,
        status_label="PROVEN",
    ))

    # 11. Call: Stage 4 Logic Engine
    graph.add_node(FlowchartNode(
        id="stage_logic",
        node_type=NodeType.CALL,
        title="Call LogicLearning.practice()",
        subtitle="Stage 4: Formal reasoning & rule webs",
        category="stage",
        source_file="warp2/ask/logic_learning.py",
        status=NodeStatus.PASSED,
        status_label="PROVEN",
    ))

    # 12. Call: Stage 5 Fleet Model Analysis
    graph.add_node(FlowchartNode(
        id="stage_fleet",
        node_type=NodeType.CALL,
        title="Call ModelAnalyzer.benchmark_fleet()",
        subtitle="Stage 5: Benchmark fleet models & flaw fingerprints",
        category="stage",
        source_file="warp2/models/analysis.py",
        status=NodeStatus.PASSED,
        status_label="DIAGNOSED",
    ))

    # 13. Call: Stage 6 Project Engine
    graph.add_node(FlowchartNode(
        id="stage_projects",
        node_type=NodeType.SUBROUTINE,
        title="Call ProjectEngine.pass_once()",
        subtitle="Stage 6: Build active workspace projects",
        icon="📦",
        category="stage",
        source_file="warp2/machine.py",
        status=NodeStatus.PASSED,
        status_label="PASS_ONCE",
    ))

    # 14. Selection: Gatekeeper Compliance Decision
    graph.add_node(FlowchartNode(
        id="dec_gate",
        node_type=NodeType.DECISION,
        title="Gate.verify(work_unit)? (Gate)",
        subtitle="Check syntax, imports, SHA256 & tests",
        icon="⚖️",
        category="decision",
        source_file="warp2/gate/gate.py",
        status=NodeStatus.PASSED,
        status_label="EVALUATED",
        details={"gatekeeper": "Active verification of work units and proofs."},
    ))

    # 14a. Gate Yes Branch: Settle Done
    graph.add_node(FlowchartNode(
        id="branch_gate_yes",
        node_type=NodeType.ASSIGNMENT,
        title="settle_work(status='done')",
        subtitle="Mark proven & advance queue",
        category="stage",
        status=NodeStatus.PASSED,
    ))

    # 14b. Gate No Branch: Call Proof Hunter
    graph.add_node(FlowchartNode(
        id="branch_gate_no",
        node_type=NodeType.CALL,
        title="Call ProofHunter.recheck_proofs()",
        subtitle="Stage 6b: Repair & reprove defects",
        category="stage",
        source_file="warp2/gate/proof.py",
        status=NodeStatus.PASSED,
    ))

    # 15. Call: Stage 7 Eye & Master Co-Training
    graph.add_node(FlowchartNode(
        id="stage_cotraining",
        node_type=NodeType.CALL,
        title="Call EyeCoTrainer.train_step()",
        subtitle="Stage 7: Co-train modular pairs & MasterDuty",
        category="stage",
        source_file="warp2/train/eye_pipeline.py",
        status=NodeStatus.RUNNING if alive else NodeStatus.PASSED,
        status_label="CO-TRAINED",
    ))

    # 16. Call: Stage 8 Universal Training Web
    graph.add_node(FlowchartNode(
        id="stage_training_web",
        node_type=NodeType.CALL,
        title="Call UniversalTrainingWeb.inflate()",
        subtitle="Stage 8: Balance multimodal potential space",
        category="stage",
        source_file="warp2/train/training_blocks.py",
        status=NodeStatus.PASSED,
        status_label="INFLATED",
    ))

    # 17. Output: Journal Receipts
    graph.add_node(FlowchartNode(
        id="io_receipts",
        node_type=NodeType.OUTPUT,
        title="Output verified_receipts_to_journal",
        subtitle="Commit SHA256 receipts to fact lane",
        category="io",
        source_file="warp2/record/journal.py",
        status=NodeStatus.PASSED,
        status_label="COMMITTED",
    ))

    # 18. End Capsule
    graph.add_node(FlowchartNode(
        id="end_node",
        node_type=NodeType.START_END,
        title="End",
        subtitle="Pass cycle complete / halted",
        category="terminal",
        status=NodeStatus.IDLE,
        status_label="TERMINAL",
    ))

    # --- Directed Flowchart Edges (Central Spine, Branches & Loopback) ---
    graph.add_edge("start_node", "assign_init")
    graph.add_edge("assign_init", "dec_stop")
    graph.add_edge("dec_stop", "loop_header", label="No (continue)", edge_type="default")
    graph.add_edge("dec_stop", "end_node", label="Yes (stop)", edge_type="false_branch")
    graph.add_edge("loop_header", "assign_inc", label="True", edge_type="default")
    graph.add_edge("assign_inc", "io_ingest")
    graph.add_edge("io_ingest", "stage_visual")
    graph.add_edge("stage_visual", "dec_reader")

    # Reader Decision Branches
    graph.add_edge("dec_reader", "branch_reader_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("dec_reader", "branch_reader_no", label="No", edge_type="false_branch")
    graph.add_edge("branch_reader_yes", "stage_games", edge_type="default")
    graph.add_edge("branch_reader_no", "stage_games", edge_type="default")

    graph.add_edge("stage_games", "stage_code")
    graph.add_edge("stage_code", "stage_logic")
    graph.add_edge("stage_logic", "stage_fleet")
    graph.add_edge("stage_fleet", "stage_projects")
    graph.add_edge("stage_projects", "dec_gate")

    # Gate Decision Branches
    graph.add_edge("dec_gate", "branch_gate_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("dec_gate", "branch_gate_no", label="No", edge_type="false_branch")
    graph.add_edge("branch_gate_yes", "stage_cotraining", edge_type="default")
    graph.add_edge("branch_gate_no", "stage_cotraining", edge_type="default")

    graph.add_edge("stage_cotraining", "stage_training_web")
    graph.add_edge("stage_training_web", "io_receipts")

    # The signature RAPTOR loop-back line
    graph.add_edge("io_receipts", "loop_header", label="Loop Next Pass", edge_type="loop_back")
    graph.add_edge("loop_header", "end_node", label="False (Done)", edge_type="false_branch")

    if alive:
        graph.active_node_id = "stage_cotraining"

    # Backwards compatibility aliases for tests
    graph.nodes["start_loop"] = graph.nodes["start_node"]
    graph.nodes["end_loop"] = graph.nodes["end_node"]
    graph.nodes["dec_loop"] = FlowchartNode(
        id="dec_loop",
        node_type=NodeType.DECISION,
        title=graph.nodes["loop_header"].title,
        subtitle=graph.nodes["loop_header"].subtitle,
        category="decision",
        status=graph.nodes["loop_header"].status,
        status_label=graph.nodes["loop_header"].status_label,
    )

    return graph


def build_subsystems_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct a high-level RAPTOR flowchart showing WARP2 core subsystem architecture and all alternative add-ons."""
    graph = FlowchartGraph(
        name="warp_subsystems_architecture",
        title="WARP2 Architecture & Add-ons Ecosystem",
        description="Macro architectural flowchart connecting the WARP Continuous Engine to all alternative add-ons, storage, and interfaces.",
    )

    # 1. User Interface & Operator Layer (Left Column)
    graph.add_node(FlowchartNode(
        id="sys_observer",
        node_type=NodeType.SUBROUTINE,
        title="Observer Cockpit (UI)",
        subtitle="Real-time telemetry, ALL_STOP, System Map",
        icon="🖥️",
        category="ui",
        source_file="warp2/ui/observer.py",
        status=NodeStatus.PASSED,
        status_label="ONLINE",
    ))

    graph.add_node(FlowchartNode(
        id="sys_action_centre",
        node_type=NodeType.SUBROUTINE,
        title="Action Centre (Chat & Arena)",
        subtitle="User requests, Game Arena, Control Legend, Image Queue",
        icon="💬",
        category="ui",
        source_file="warp2/ask/window.py",
        status=NodeStatus.PASSED,
        status_label="ONLINE",
    ))

    graph.add_node(FlowchartNode(
        id="sys_mailbox",
        node_type=NodeType.SUBROUTINE,
        title="External Assist Mailbox",
        subtitle="Sunk task bridge & outside operator requests",
        icon="📬",
        category="external",
        source_file="warp2/external.py",
        status=NodeStatus.PASSED,
        status_label="SYNCED",
    ))

    # 2. Continuous Runner & Central Verification Spine (Center Column)
    graph.add_node(FlowchartNode(
        id="sys_runner",
        node_type=NodeType.PROCESS,
        title="Continuous Runner Engine",
        subtitle="Executes 9-stage learning, games, and synthesis loop",
        icon="⚙️",
        category="engine",
        source_file="warp2/run.py",
        status=NodeStatus.PASSED,
        status_label="ACTIVE",
    ))

    graph.add_node(FlowchartNode(
        id="sys_gate",
        node_type=NodeType.DECISION,
        title="Formal Gate & Proof Checker",
        subtitle="Validates code syntax, imports, SHA256, and unit tests",
        icon="🛡️",
        category="gate",
        source_file="warp2/gate/gate.py",
        status=NodeStatus.PASSED,
        status_label="VERIFIED",
    ))

    graph.add_node(FlowchartNode(
        id="sys_record",
        node_type=NodeType.SUBROUTINE,
        title="The One Guarded Pathway",
        subtitle="Atomic write gateway, process locks & journals",
        icon="🔒",
        category="record",
        source_file="warp2/record/write_gateway.py",
        status=NodeStatus.PASSED,
        status_label="SAFE",
    ))

    graph.add_node(FlowchartNode(
        id="sys_store",
        node_type=NodeType.INPUT_OUTPUT,
        title="Unified Store & Knowledge Graph",
        subtitle="Knowledge graph facts, ledger, receipts, terms, and procedural store",
        icon="🗄️",
        category="store",
        source_file="warp2/store/store.py",
        status=NodeStatus.PASSED,
        status_label="STORE",
    ))

    graph.add_node(FlowchartNode(
        id="sys_vault",
        node_type=NodeType.SUBROUTINE,
        title="Vault Archive & Drift Verifier",
        subtitle="Immutable state snapshots and drift checks",
        icon="🏛️",
        category="vault",
        source_file="warp2/vault/vault.py",
        status=NodeStatus.PASSED,
        status_label="IMMUTABLE",
    ))

    # 3. Alternative Add-ons & Cognitive Engines (Right Column)
    graph.add_node(FlowchartNode(
        id="sys_visual",
        node_type=NodeType.SUBROUTINE,
        title="Visual Learning & Image Triage",
        subtitle="Latent paint practice & 'I Don't Know' queue",
        icon="🎨",
        category="visual",
        source_file="projects/centering_image/eye_painter.py",
        status=NodeStatus.PASSED,
        status_label="ACTIVE",
    ))

    graph.add_node(FlowchartNode(
        id="sys_games",
        node_type=NodeType.SUBROUTINE,
        title="Eye Game Player Arena",
        subtitle="Coded games: made as build work, learned by play",
        icon="🎮",
        category="games",
        source_file="projects/game_player/coded_arena.py",
        status=NodeStatus.PASSED,
        status_label="READY",
    ))

    graph.add_node(FlowchartNode(
        id="sys_fleet",
        node_type=NodeType.SUBROUTINE,
        title="Local Model Fleet",
        subtitle="Configured model fleet (Qwen, Llama, Gemma, Phi, Hermes)",
        icon="🤖",
        category="models",
        source_file="warp2/models/roster.py",
        status=NodeStatus.PASSED,
        status_label="ROSTER",
    ))

    graph.add_node(FlowchartNode(
        id="sys_projects",
        node_type=NodeType.SUBROUTINE,
        title="Project Engine",
        subtitle="Target priority, code generation, and active project areas",
        icon="📦",
        category="projects",
        source_file="warp2/machine.py",
        status=NodeStatus.PASSED,
        status_label="PROJECTS",
    ))

    graph.add_node(FlowchartNode(
        id="sys_master_eye",
        node_type=NodeType.SUBROUTINE,
        title="Behemoth Eye & MasterGate",
        subtitle="Concept/action network pairs & PrimeSpace",
        icon="👁️",
        category="eye",
        source_file="projects/behemoth_eye/warp_internal_model_bridge.py",
        status=NodeStatus.PASSED,
        status_label="CO-TRAINED",
    ))

    graph.add_node(FlowchartNode(
        id="sys_problem_web",
        node_type=NodeType.SUBROUTINE,
        title="Problem Web & Defects Taxonomy",
        subtitle="Defect classification, incident hotspots & repair loops",
        icon="🌐",
        category="defects",
        source_file="warp2/problem_web",
        status=NodeStatus.PASSED,
        status_label="DEFECTS",
    ))

    # Architectural Directed Edges
    graph.add_edge("sys_action_centre", "sys_store", label="Reads facts / Queues asks")
    graph.add_edge("sys_observer", "sys_store", label="Reads live snapshot")
    graph.add_edge("sys_observer", "sys_runner", label="ALL_STOP control")
    graph.add_edge("sys_mailbox", "sys_store", label="Bridges sunk tasks")

    graph.add_edge("sys_runner", "sys_visual", label="Latent paint pass")
    graph.add_edge("sys_visual", "sys_games", label="Visual observation feed")
    graph.add_edge("sys_runner", "sys_games", label="Retro arcade self-play")
    graph.add_edge("sys_runner", "sys_fleet", label="Analyzes flaw fingerprints")
    graph.add_edge("sys_runner", "sys_projects", label="Builds 14 project areas")
    graph.add_edge("sys_runner", "sys_master_eye", label="Co-trains modular pairs")

    graph.add_edge("sys_projects", "sys_gate", label="Submits work units")
    graph.add_edge("sys_gate", "sys_problem_web", label="Classifies failed proofs")
    graph.add_edge("sys_gate", "sys_record", label="Approves verified code")
    graph.add_edge("sys_record", "sys_store", label="Commits verified receipts")
    graph.add_edge("sys_store", "sys_vault", label="Snapshots immutable state")

    return graph


def build_warp_core_system_map(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct a mapped, simple RAPTOR representation of the WARP program itself."""
    graph = FlowchartGraph(
        name="warp_core_system_map",
        title="WARP2 Program Map - Execution Loop",
        description="A mapped simple representation of the WARP program itself, its runtime loop, and rules.",
    )
    graph.add_node(FlowchartNode(
        id="start",
        node_type=NodeType.START_END,
        title="Start: warp2.run",
        subtitle="Single entry surface",
        source_file="warp2/run.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="io_state",
        node_type=NodeType.INPUT,
        title="Input: Read State & Locks",
        subtitle="Check runner locks & models.json",
        source_file="warp2/record/locks.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="dec_stop",
        node_type=NodeType.SELECTION,
        title="ALL_STOP.bat raised?",
        subtitle="Check stop.flag",
        source_file="warp2/record/stop.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="loop_header",
        node_type=NodeType.LOOP,
        title="Loop: Active Work Cycle",
        subtitle="Passes remaining?",
        source_file="warp2/work/loop.py",
        status=NodeStatus.RUNNING,
    ))
    graph.add_node(FlowchartNode(
        id="stage_derive",
        node_type=NodeType.ASSIGNMENT,
        title="Derive Next Work Unit",
        subtitle="Bounded by measured throughput",
        source_file="warp2/work/loop.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="dec_work",
        node_type=NodeType.SELECTION,
        title="Work Unit Available?",
        subtitle="Open task or project area?",
        source_file="warp2/work/queue.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="stage_context",
        node_type=NodeType.ASSIGNMENT,
        title="Assemble Context & Obligations",
        subtitle="Facts & quality clauses",
        source_file="warp2/work/session.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="dec_model",
        node_type=NodeType.SELECTION,
        title="Requires Neural Model?",
        subtitle="Cognitive vs Algorithmic task",
        source_file="warp2/models/exchange.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="branch_model",
        node_type=NodeType.CALL,
        title="Call Model Gateway",
        subtitle="Ollama, vLLM, or Assistant Bridge",
        source_file="warp2/models/exchange.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="branch_worker",
        node_type=NodeType.ASSIGNMENT,
        title="Execute Algorithmic Worker",
        subtitle="Deterministic code & proofs",
        source_file="warp2/work/loop.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="dec_gate",
        node_type=NodeType.SELECTION,
        title="Gate.verify(artifact)?",
        subtitle="Syntax, pytest & slop detector",
        source_file="warp2/gate/gate.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="branch_sunk",
        node_type=NodeType.ASSIGNMENT,
        title="Mark Sunk / Escalated",
        subtitle="Record why-fact in store",
        source_file="warp2/store/store.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="stage_record",
        node_type=NodeType.CALL,
        title="Call Guarded Write Gateway",
        subtitle="Atomic disk writes & process locks",
        source_file="warp2/record/write_gateway.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="stage_store",
        node_type=NodeType.ASSIGNMENT,
        title="Commit Facts & Scoreboard",
        subtitle="Advance built and proven counts",
        source_file="warp2/store/store.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="io_receipts",
        node_type=NodeType.OUTPUT,
        title="Output: Journal Proof Receipt",
        subtitle="Append SHA256 audit entry",
        source_file="warp2/record/journal.py",
        status=NodeStatus.PASSED,
    ))
    graph.add_node(FlowchartNode(
        id="end",
        node_type=NodeType.START_END,
        title="End: Settle & Release",
        subtitle="Release runner lock & exit cleanly",
        source_file="warp2/run.py",
        status=NodeStatus.IDLE,
    ))

    # Edges
    graph.add_edge("start", "io_state")
    graph.add_edge("io_state", "dec_stop")
    graph.add_edge("dec_stop", "end", label="Yes", edge_type="false_branch")
    graph.add_edge("dec_stop", "loop_header", label="No", edge_type="default")
    graph.add_edge("loop_header", "stage_derive", edge_type="default")
    graph.add_edge("stage_derive", "dec_work", edge_type="default")
    graph.add_edge("dec_work", "loop_header", label="No (Idle)", edge_type="loop_back")
    graph.add_edge("dec_work", "stage_context", label="Yes", edge_type="true_branch")
    graph.add_edge("stage_context", "dec_model", edge_type="default")
    graph.add_edge("dec_model", "branch_model", label="Yes", edge_type="true_branch")
    graph.add_edge("dec_model", "branch_worker", label="No", edge_type="false_branch")
    graph.add_edge("branch_model", "dec_gate", edge_type="default")
    graph.add_edge("branch_worker", "dec_gate", edge_type="default")
    graph.add_edge("dec_gate", "branch_sunk", label="Fail", edge_type="false_branch")
    graph.add_edge("branch_sunk", "loop_header", label="Loop Next Pass", edge_type="loop_back")
    graph.add_edge("dec_gate", "stage_record", label="Pass", edge_type="true_branch")
    graph.add_edge("stage_record", "stage_store", edge_type="default")
    graph.add_edge("stage_store", "io_receipts", edge_type="default")
    graph.add_edge("io_receipts", "loop_header", label="Loop Next Pass", edge_type="loop_back")
    graph.add_edge("loop_header", "end", label="Done", edge_type="false_branch")

    return graph


def build_sub_visual_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Visual Learning (Subchart: VisualLearning)."""
    graph = FlowchartGraph(
        name="sub_visual_learning",
        title="Subchart: VisualLearning.practice()",
        description="Multi-round reference harvest, latent paint and reader verification subchart.",
    )
    graph.add_node(FlowchartNode(id="v_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="v_in", node_type=NodeType.INPUT, title="Input subject_concept"))
    graph.add_node(FlowchartNode(id="v_call1", node_type=NodeType.CALL, title="Call HarvestOnlineReferences(subject)"))
    graph.add_node(FlowchartNode(id="v_call2", node_type=NodeType.CALL, title="Call EyePainter.render_latent()"))
    graph.add_node(FlowchartNode(id="v_call3", node_type=NodeType.CALL, title="Call VisionReader.score_evidence()"))
    graph.add_node(FlowchartNode(id="v_dec", node_type=NodeType.SELECTION, title="reader_score >= 0.80?"))
    graph.add_node(FlowchartNode(id="v_yes", node_type=NodeType.OUTPUT, title="Output StoredToGallery & Ingest(+1)"))
    graph.add_node(FlowchartNode(id="v_no", node_type=NodeType.CALL, title="Call ImageTriageHandler.enqueue()"))
    graph.add_node(FlowchartNode(id="v_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("v_start", "v_in")
    graph.add_edge("v_in", "v_call1")
    graph.add_edge("v_call1", "v_call2")
    graph.add_edge("v_call2", "v_call3")
    graph.add_edge("v_call3", "v_dec")
    graph.add_edge("v_dec", "v_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("v_dec", "v_no", label="No", edge_type="false_branch")
    graph.add_edge("v_yes", "v_end")
    graph.add_edge("v_no", "v_end")
    return graph


def build_sub_games_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Game Arena (Subchart: GameArena)."""
    graph = FlowchartGraph(
        name="sub_eye_games",
        title="Subchart: GameArena.play_with_eye()",
        description="Retro game synthesis, canonical verification, and autonomous Eye visual self-play.",
    )
    graph.add_node(FlowchartNode(id="g_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="g_in", node_type=NodeType.INPUT, title="Input chosen_game_topic"))
    graph.add_node(FlowchartNode(id="g_call1", node_type=NodeType.CALL, title="Call GameBuilder.synthesize_game()"))
    graph.add_node(FlowchartNode(id="g_call2", node_type=NodeType.CALL, title="Call VerifyAgainstCanonicalCatalog()"))
    graph.add_node(FlowchartNode(id="g_call3", node_type=NodeType.CALL, title="Call PlayableSession.eye_step_loop()"))
    graph.add_node(FlowchartNode(id="g_dec", node_type=NodeType.SELECTION, title="game_result.won?"))
    graph.add_node(FlowchartNode(id="g_yes", node_type=NodeType.OUTPUT, title="Output LogVictory(Score, Steps)"))
    graph.add_node(FlowchartNode(id="g_no", node_type=NodeType.OUTPUT, title="Output LogDefeat & IngestBoundary"))
    graph.add_node(FlowchartNode(id="g_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("g_start", "g_in")
    graph.add_edge("g_in", "g_call1")
    graph.add_edge("g_call1", "g_call2")
    graph.add_edge("g_call2", "g_call3")
    graph.add_edge("g_call3", "g_dec")
    graph.add_edge("g_dec", "g_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("g_dec", "g_no", label="No", edge_type="false_branch")
    graph.add_edge("g_yes", "g_end")
    graph.add_edge("g_no", "g_end")
    return graph


def build_sub_projects_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Project Engine (Subchart: ProjectEngine)."""
    graph = FlowchartGraph(
        name="sub_project_engine",
        title="Subchart: ProjectEngine.pass_once()",
        description="Target selection, code synthesis, and Gate proving across 14 project areas.",
    )
    graph.add_node(FlowchartNode(id="p_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="p_in", node_type=NodeType.INPUT, title="Input open_work_items"))
    graph.add_node(FlowchartNode(id="p_call1", node_type=NodeType.CALL, title="Call Machine.select_highest_priority()"))
    graph.add_node(FlowchartNode(id="p_call2", node_type=NodeType.CALL, title="Call CodeSynthesizer.generate_diff()"))
    graph.add_node(FlowchartNode(id="p_dec", node_type=NodeType.SELECTION, title="Gatekeeper.pass_judgement()?"))
    graph.add_node(FlowchartNode(id="p_yes", node_type=NodeType.ASSIGNMENT, title="settle_work_item(status='done')"))
    graph.add_node(FlowchartNode(id="p_no", node_type=NodeType.CALL, title="Call ProofHunter.reprove()"))
    graph.add_node(FlowchartNode(id="p_out", node_type=NodeType.OUTPUT, title="Output CommitReceipts(SHA256)"))
    graph.add_node(FlowchartNode(id="p_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("p_start", "p_in")
    graph.add_edge("p_in", "p_call1")
    graph.add_edge("p_call1", "p_call2")
    graph.add_edge("p_call2", "p_dec")
    graph.add_edge("p_dec", "p_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("p_dec", "p_no", label="No", edge_type="false_branch")
    graph.add_edge("p_yes", "p_out")
    graph.add_edge("p_no", "p_out")
    graph.add_edge("p_out", "p_end")
    return graph


def build_sub_cotrain_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Eye & Master Co-Training (Subchart: EyeCoTrainer)."""
    graph = FlowchartGraph(
        name="sub_eye_cotraining",
        title="Subchart: EyeCoTrainer.train_step()",
        description="Modular concept/action pairs, PrimeSpace cascade and MasterGate co-training.",
    )
    graph.add_node(FlowchartNode(id="c_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="c_in", node_type=NodeType.INPUT, title="Input main_training_blocks"))
    graph.add_node(FlowchartNode(id="c_call1", node_type=NodeType.CALL, title="Call ConceptActionPair.train_both()"))
    graph.add_node(FlowchartNode(id="c_call2", node_type=NodeType.CALL, title="Call PrimeSpace.project_energies()"))
    graph.add_node(FlowchartNode(id="c_call3", node_type=NodeType.CALL, title="Call MasterGate.co_train()"))
    graph.add_node(FlowchartNode(id="c_out", node_type=NodeType.OUTPUT, title="Output MasterDuty.record(observed=True)"))
    graph.add_node(FlowchartNode(id="c_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("c_start", "c_in")
    graph.add_edge("c_in", "c_call1")
    graph.add_edge("c_call1", "c_call2")
    graph.add_edge("c_call2", "c_call3")
    graph.add_edge("c_call3", "c_out")
    graph.add_edge("c_out", "c_end")
    return graph


def build_sub_models_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Local Model Fleet (Subchart: ModelFleet)."""
    graph = FlowchartGraph(
        name="sub_model_fleet",
        title="Subchart: ModelFleet.dispatch()",
        description="Local 9-model roster routing, flaw fingerprinting, and consensus checks.",
    )
    graph.add_node(FlowchartNode(id="m_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="m_in", node_type=NodeType.INPUT, title="Input prompt_task & obligations"))
    graph.add_node(FlowchartNode(id="m_call1", node_type=NodeType.CALL, title="Call Roster.select_model_for_domain()"))
    graph.add_node(FlowchartNode(id="m_call2", node_type=NodeType.CALL, title="Call ProviderBridge.generate_stream()"))
    graph.add_node(FlowchartNode(id="m_dec", node_type=NodeType.SELECTION, title="FlawFingerprint.detected?"))
    graph.add_node(FlowchartNode(id="m_yes", node_type=NodeType.CALL, title="Call FallbackRoster.reroute()"))
    graph.add_node(FlowchartNode(id="m_no", node_type=NodeType.ASSIGNMENT, title="accept_generation_tokens()"))
    graph.add_node(FlowchartNode(id="m_out", node_type=NodeType.OUTPUT, title="Output VerifiedModelResponse"))
    graph.add_node(FlowchartNode(id="m_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("m_start", "m_in")
    graph.add_edge("m_in", "m_call1")
    graph.add_edge("m_call1", "m_call2")
    graph.add_edge("m_call2", "m_dec")
    graph.add_edge("m_dec", "m_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("m_dec", "m_no", label="No", edge_type="false_branch")
    graph.add_edge("m_yes", "m_out")
    graph.add_edge("m_no", "m_out")
    graph.add_edge("m_out", "m_end")
    return graph


def build_sub_problem_web_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Problem Web & Defects Taxonomy (Subchart: ProblemWeb)."""
    graph = FlowchartGraph(
        name="sub_problem_web",
        title="Subchart: ProblemWeb.repair_loop()",
        description="Defect taxonomy, incident categorization, and automated repair loop.",
    )
    graph.add_node(FlowchartNode(id="pw_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="pw_in", node_type=NodeType.INPUT, title="Input defect_or_traceback"))
    graph.add_node(FlowchartNode(id="pw_call1", node_type=NodeType.CALL, title="Call Taxonomy.classify_incident()"))
    graph.add_node(FlowchartNode(id="pw_dec", node_type=NodeType.SELECTION, title="is_known_defect_signature?"))
    graph.add_node(FlowchartNode(id="pw_yes", node_type=NodeType.CALL, title="Call RecipePatch.apply()"))
    graph.add_node(FlowchartNode(id="pw_no", node_type=NodeType.CALL, title="Call ProofHunter.rederive()"))
    graph.add_node(FlowchartNode(id="pw_out", node_type=NodeType.OUTPUT, title="Output HotspotResolvedToStore"))
    graph.add_node(FlowchartNode(id="pw_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("pw_start", "pw_in")
    graph.add_edge("pw_in", "pw_call1")
    graph.add_edge("pw_call1", "pw_dec")
    graph.add_edge("pw_dec", "pw_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("pw_dec", "pw_no", label="No", edge_type="false_branch")
    graph.add_edge("pw_yes", "pw_out")
    graph.add_edge("pw_no", "pw_out")
    graph.add_edge("pw_out", "pw_end")
    return graph


def build_sub_write_gateway_flowchart(root_dir: Path | str, state_dir: Path | str) -> FlowchartGraph:
    """Construct subchart for Guarded Write Gateway (Subchart: WriteGateway)."""
    graph = FlowchartGraph(
        name="sub_write_gateway",
        title="Subchart: WriteGateway.commit()",
        description="The One Guarded Pathway: process lock acquisition, atomic write, and vault synchronization.",
    )
    graph.add_node(FlowchartNode(id="wg_start", node_type=NodeType.START_END, title="Start"))
    graph.add_node(FlowchartNode(id="wg_in", node_type=NodeType.INPUT, title="Input proposed_diff_or_fact"))
    graph.add_node(FlowchartNode(id="wg_call1", node_type=NodeType.CALL, title="Call LockManager.acquire_write_lock()"))
    graph.add_node(FlowchartNode(id="wg_dec", node_type=NodeType.SELECTION, title="lock_acquired_and_clean?"))
    graph.add_node(FlowchartNode(id="wg_yes", node_type=NodeType.CALL, title="Call AtomicWriter.flush_to_disk()"))
    graph.add_node(FlowchartNode(id="wg_no", node_type=NodeType.OUTPUT, title="Output RejectWrite(LockConflict)"))
    graph.add_node(FlowchartNode(id="wg_out", node_type=NodeType.OUTPUT, title="Output VaultSync.checkpoint(SHA256)"))
    graph.add_node(FlowchartNode(id="wg_end", node_type=NodeType.START_END, title="End"))

    graph.add_edge("wg_start", "wg_in")
    graph.add_edge("wg_in", "wg_call1")
    graph.add_edge("wg_call1", "wg_dec")
    graph.add_edge("wg_dec", "wg_yes", label="Yes", edge_type="true_branch")
    graph.add_edge("wg_dec", "wg_no", label="No", edge_type="false_branch")
    graph.add_edge("wg_yes", "wg_out")
    graph.add_edge("wg_no", "wg_end")
    graph.add_edge("wg_out", "wg_end")
    return graph


def inject_live_telemetry_into_graph(graph: FlowchartGraph, snapshot: dict[str, Any] | None, state_dir: Path | str) -> None:
    """Dynamically update node text, subtitles, and badges with real-time WARP runtime metrics."""
    if not graph or not snapshot:
        return

    is_running = snapshot.get("worker_running", False)
    is_halted = snapshot.get("halted", False)
    ledger = snapshot.get("ledger", {})
    done_count = ledger.get("done", 0)
    open_count = ledger.get("open", 0)
    sunk_count = ledger.get("sunk", 0)
    projects = snapshot.get("projects", [])
    proj_count = len(projects)
    models = snapshot.get("models", [])
    num_models = len(models)
    gate = snapshot.get("gate", {})
    gate_st = gate.get("status", "CHECKED")
    safeguards = gate.get("safeguards_monitored", 0)
    kg = snapshot.get("kg", {})
    total_facts = kg.get("total_facts", 0)
    pweb = snapshot.get("problem_web", {})
    hotspots = pweb.get("hotspots", [])
    num_hotspots = len(hotspots)
    total_incidents = pweb.get("total_incidents", 0)

    # 1. Update Core Subsystems Architecture Graph
    if graph.name == "warp_subsystems_architecture":
        if "sys_runner" in graph.nodes:
            n = graph.nodes["sys_runner"]
            n.status = NodeStatus.RUNNING if is_running else (NodeStatus.FAILED if is_halted else NodeStatus.PASSED)
            n.status_label = "● ACTIVE" if is_running else ("🛑 HALTED" if is_halted else "● STANDBY")
            n.subtitle = f"Continuous loop · {done_count} proven · {open_count} open"

        if "sys_store" in graph.nodes:
            n = graph.nodes["sys_store"]
            facts_str = f"{total_facts / 1_000_000:.2f}M facts" if total_facts >= 1_000_000 else (f"{total_facts:,} facts" if total_facts > 0 else "facts not counted")
            n.subtitle = f"{facts_str} · {done_count} proven · {open_count} open · {sunk_count} sunk"
            n.status_label = facts_str.upper()

        if "sys_projects" in graph.nodes:
            n = graph.nodes["sys_projects"]
            active_name = projects[0].get("name", "") if projects else "none"
            n.subtitle = f"{proj_count} projects active · Focus: {active_name}" if proj_count else "0 projects active"
            n.status_label = f"{proj_count} ACTIVE"

        if "sys_gate" in graph.nodes:
            n = graph.nodes["sys_gate"]
            n.subtitle = f"Quality & proof gates · {safeguards} safeguards monitored · Status: {gate_st}"
            n.status_label = gate_st
            n.status = NodeStatus.PASSED if gate_st == "CHECKED" else NodeStatus.FAILED

        if "sys_fleet" in graph.nodes:
            n = graph.nodes["sys_fleet"]
            sample_names = ", ".join(m.get("name", "") for m in models[:3])
            n.subtitle = f"{num_models} models configured · {sample_names}" if models else "No models configured"
            n.status_label = f"{num_models} ONLINE" if num_models else "0 CONFIGURED"

        if "sys_visual" in graph.nodes:
            n = graph.nodes["sys_visual"]
            n.subtitle = "Latent paint practice · Image triage queue"
            n.status_label = "ACTIVE"

        if "sys_problem_web" in graph.nodes:
            n = graph.nodes["sys_problem_web"]
            n.subtitle = f"Defect taxonomy · {num_hotspots} hotspots · {total_incidents} incidents recorded"
            n.status_label = f"{num_hotspots} HOTSPOTS" if num_hotspots > 0 else "CLEAR"
            n.status = NodeStatus.FAILED if num_hotspots > 0 else NodeStatus.PASSED

        if "sys_record" in graph.nodes:
            n = graph.nodes["sys_record"]
            n.subtitle = "The One Guarded Pathway · Atomic write gateway & locks"
            n.status_label = "SAFE"

        if "sys_mailbox" in graph.nodes:
            n = graph.nodes["sys_mailbox"]
            n.subtitle = f"Assist bridge · {sunk_count} sunk items · Sync OK"
            n.status_label = "SYNCED"

    # 2. Update Continuous Pipeline Graph
    elif graph.name == "warp_continuous_pipeline":
        if "start_node" in graph.nodes:
            n = graph.nodes["start_node"]
            n.status = NodeStatus.RUNNING if is_running else NodeStatus.PASSED
            n.status_label = "ACTIVE" if is_running else "STANDBY"

        if "loop_header" in graph.nodes:
            n = graph.nodes["loop_header"]
            n.subtitle = f"Active pass loop · {done_count} proven so far"
            n.status_label = "LOOPING" if is_running else "READY"

        if "stage_fleet" in graph.nodes:
            n = graph.nodes["stage_fleet"]
            n.subtitle = f"Stage 5: Benchmark {num_models} configured models"
            n.status_label = f"{num_models} MODELS" if num_models else "DIAGNOSED"

        if "stage_projects" in graph.nodes:
            n = graph.nodes["stage_projects"]
            n.subtitle = f"Pass once across {proj_count} active projects"
            n.status_label = f"{proj_count} PROJ"

        if "dec_gate" in graph.nodes:
            n = graph.nodes["dec_gate"]
            n.subtitle = f"Gate check: syntax, SHA256 & {safeguards} safeguards"

        if "branch_gate_yes" in graph.nodes:
            n = graph.nodes["branch_gate_yes"]
            n.subtitle = f"Settle work unit · {done_count} items proven"


