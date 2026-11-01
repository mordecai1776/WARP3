# WARP2/warp2/ui/environment.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/environment.py
#  Used by   : warp2/ui/observer.py, tests.
#  Uses      : json, pathlib, typing; warp2/ui/micro_systems.py (which tool
#              answers which situation).
#  Description:
#    Global vs. User Environment Management, Adaptive Salience Threat Engine,
#    and Operator Persona Profile Persistence.
#  User intention (Andrew):
#    "What everyone should see should be the mean but what I see should be
#    adjusted to what I need to complete what I need to do. Same as the warp
#    models... It is a matter of data overload we need to keep it a min for
#    everyone and on that note it should be adaptive. Systems should show
#    more importance when things are wrong and that should show in the gui."
# ============================================================================
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from warp2.record.swallowed import noted


class EnvironmentMode:
    """The macro display paradigm."""
    GLOBAL_MEAN = "global_mean"    # Boardroom / Executive overview: minimal noise, high-level KPIs
    USER_FOCUS = "user_focus"      # Operator workbench (Andrew): deep inspection, active tools


class OperatorPersona:
    """The operational lens tuned for what the operator is executing."""
    GENERAL = "general"                    # Full mission control: all primary HUDs enabled
    ARCHITECT = "architect"                # Subsystem architecture, code mass, AST structures
    GATEKEEPER = "gatekeeper"              # Formal proofs, quality gates, anti-slop verification
    FLEET_COMMANDER = "fleet_commander"    # Model hardware allocation, equalizer dials, flaw radar
    TRIAGE = "triage"                      # Problem web, defect hotspots, remediation batches


class SalienceLevel:
    """Adaptive threat level defining visual urgency."""
    NOMINAL = "nominal"      # All systems green / steady state (calm, minimal UI footprint)
    ADVISORY = "advisory"    # Minor deviation, queue buildup, or retry event (yellow beacon)
    WARNING = "warning"      # Gate rejection, defect hotspot, or degraded model (orange beacon)
    CRITICAL = "critical"    # Emergency halt, syntax crash, or pipeline blocker (crimson alert)


@dataclass
class ThreatEvent:
    """A detected anomaly or active operational focus event."""
    level: str = SalienceLevel.NOMINAL
    subsystem: str = "core"
    title: str = "System Nominal"
    description: str = "All subsystems operating within defined parameters."
    remediation_action: str = "none"
    remediation_label: str = "View Status"
    target_tab: str = "tab_overview"
    recommended_micro_tool: str | None = None


@dataclass
class EnvironmentProfile:
    """User profile controlling environment mode, active persona, and docked micro-tools."""
    mode: str = EnvironmentMode.USER_FOCUS
    active_persona: str = OperatorPersona.GENERAL
    pinned_micro_systems: list[str] = field(default_factory=lambda: ["ast_syntax", "vram_hardware"])
    auto_escalate: bool = True
    salience_filter: str = SalienceLevel.NOMINAL

    @property
    def adaptive_escalation_enabled(self) -> bool:
        """Intention: read-only name the cockpit uses to ask whether alerts may raise themselves (auto_escalate)."""
        return self.auto_escalate

    def to_dict(self) -> dict[str, Any]:
        """Intention: the profile as a plain dict, so it can be saved as JSON."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EnvironmentProfile:
        """Intention: build a profile from saved JSON, with defaults for any field that is missing."""
        return cls(
            mode=data.get("mode", EnvironmentMode.USER_FOCUS),
            active_persona=data.get("active_persona", OperatorPersona.GENERAL),
            pinned_micro_systems=data.get("pinned_micro_systems", ["ast_syntax", "vram_hardware"]),
            auto_escalate=data.get("auto_escalate", True),
            salience_filter=data.get("salience_filter", SalienceLevel.NOMINAL),
        )

    def save(self, state_dir: Path | str) -> None:
        """Persist environment profile to state directory."""
        try:
            path = Path(state_dir) / "user_environment.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        except Exception as exc:
            noted("warp2/ui/environment.py:EnvironmentProfile.save", exc)

    @classmethod
    def load(cls, state_dir: Path | str) -> EnvironmentProfile:
        """Load environment profile from state directory, fallback to default."""
        try:
            path = Path(state_dir) / "user_environment.json"
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                return cls.from_dict(data)
        except Exception as exc:
            noted("warp2/ui/environment.py:EnvironmentProfile.load", exc)
        return cls()


def _tool_for(trigger: str) -> str:
    """The micro-tool the registry says answers this situation.

    Intention: the registry declares each tool's `situational_trigger`, and
    until 2026-09-18 nothing read it — this engine named the tools by hand, so
    the two could drift apart. Now the registry is the one owner. Imported
    here, not at the top, because the registry is the bigger module and this
    one is loaded first by the cockpit.
    """
    from warp2.ui.micro_systems import MicroSystemRegistry
    found = MicroSystemRegistry.find_by_trigger(trigger)
    return found[0].id if found else ""


class AdaptiveSalienceEngine:
    """Analyzes real-time snapshots to calculate salience scores and threat events."""

    @staticmethod
    def evaluate(snapshot: dict[str, Any]) -> tuple[str, list[ThreatEvent], list[str]]:
        """Evaluate snapshot and return (highest_threat_level, threat_events, recommended_tools)."""
        threats: list[ThreatEvent] = []
        recommended_tools: list[str] = []

        # 0. Intention (2026-10-09, check G6): WHAT COULD NOT BE READ IS SAID.
        # The snapshot lists what it failed to read, and nothing here looked
        # at it, so an unreadable store showed "System Healthy".
        unread = [str(why) for why in (snapshot.get("could_not_read") or []) if why]
        if unread:
            threats.append(ThreatEvent(
                level=SalienceLevel.WARNING,
                subsystem="Cockpit",
                title="⚠ COULD NOT READ PART OF THE STATE",
                description="; ".join(unread)[:400],
                remediation_action="inspect_gate",
                remediation_label="🔍 See what could not be read",
                target_tab="tab_trajectory",
                recommended_micro_tool=None,
            ))

        # 1. Check for Emergency Halt / ALL_STOP (Level: CRITICAL)
        if snapshot.get("halted", False):
            why = snapshot.get("halted_why") or "Emergency stop active"
            threats.append(ThreatEvent(
                level=SalienceLevel.CRITICAL,
                subsystem="Continuous Runner",
                title="🛑 ALL_STOP HALT RAISED",
                description=f"Execution paused: {why}",
                remediation_action="resume",
                remediation_label="▶ Clear Halt & Resume",
                target_tab="tab_trajectory",
                recommended_micro_tool=_tool_for("pre_gate_verification"),
            ))
            recommended_tools.append(_tool_for("pre_gate_verification"))

        # 2. Check Quality Gate & Proof Invariants (Level: WARNING)
        gate = snapshot.get("gate", {})
        gate_status = str(gate.get("status", "UNKNOWN")).upper()
        # Intention: REVIEW is what the gate really answers when it has
        # defects; the old list held four words the gate never says, so this
        # branch could never fire (2026-09-20).
        if gate_status in ("REVIEW", "FAIL", "REJECTED", "SLOP_DETECTED", "GATE_FAILED"):
            threats.append(ThreatEvent(
                level=SalienceLevel.WARNING,
                subsystem="Quality Gate",
                title="🛡️ QUALITY GATE REJECTION",
                description=f"Gate returned {gate_status}: formal proof check or anti-slop invariant breached.",
                remediation_action="inspect_gate",
                remediation_label="🔍 Inspect Proof Gate",
                target_tab="tab_models",
                recommended_micro_tool=_tool_for("syntax_error"),
            ))
            recommended_tools.append(_tool_for("syntax_error"))

        # 3. Check Problem Web & Recurring Hotspots (Level: WARNING or ADVISORY)
        pweb = snapshot.get("problem_web", {})
        hotspots = pweb.get("hotspots", [])
        total_incidents = int(pweb.get("total_incidents", 0))
        recent = snapshot.get("recent", [])
        recent_failures = any(
            str(r.get("outcome", "")).lower() in ("refused", "halt", "failed", "error")
            for r in recent
        )

        AUTONOMOUS_BATCHES = {"batch:syntax_delimiters", "batch:syntax_imports", "batch:import_time"}

        # Intention: A CARD IS ONLY SHOWN FOR A HOTSPOT THAT EXISTS
        # (2026-09-20). With incidents but no hotspot, every field below was
        # a default, and the cockpit showed a named defect "Recurring
        # defect" of tier "base" with one recorded hit — none of it read
        # from anything.
        if hotspots:
            top_h = hotspots[0]
            h_name = top_h.get("name") or "(unnamed)"
            h_tier = top_h.get("tier") or "not recorded"
            h_batch = top_h.get("remediation_batch", "none")
            is_autonomous = h_batch in AUTONOMOUS_BATCHES

            if is_autonomous:
                # WARP autonomously repairs this via gate menders; only advise if an active refusal occurred recently
                if recent_failures:
                    threats.append(ThreatEvent(
                        level=SalienceLevel.ADVISORY,
                        subsystem="Problem Web",
                        # Intention (check G6): only what is known — the gate
                        # has a mend for this kind; whether it ran is in the
                        # gate's own report, not claimed here.
                        title="🛡️ KNOWN DEFECT — THE GATE HAS A MEND FOR IT",
                        description=f"Defect '{h_name}' came up; the gate has a mend for this kind of defect.",
                        remediation_action="view_hotspot",
                        remediation_label="🔍 View hotspot",
                        target_tab="tab_problem_web",
                        recommended_micro_tool=_tool_for("syntax_error"),
                    ))
                    recommended_tools.append(_tool_for("syntax_error"))
            else:
                # Intention: WHAT COUNTS AS A LOT IS READ FROM THE
                # HOTSPOTS THEMSELVES (2026-09-20), not from the number 3.
                # A hotspot is a warning when it is hit more than the usual
                # hotspot is, by more than the spread of them all.
                hits = [int(h.get("occurrences") or 0) for h in hotspots if h.get("occurrences") is not None]
                usual = (sum(hits) / len(hits)) if hits else 0.0
                spread = (sum((x - usual) ** 2 for x in hits) / (len(hits) - 1)) ** 0.5 if len(hits) > 1 else 0.0
                mine = int(top_h.get("occurrences") or 0)
                lvl = (SalienceLevel.WARNING
                       if h_tier in ("pillar", "root") or (hits and mine > usual + spread)
                       else SalienceLevel.ADVISORY)
                threats.append(ThreatEvent(
                    level=lvl,
                    subsystem="Problem Web",
                    title="⚡ DEFECT HOTSPOT DETECTED",
                    description=(f"Defect '{h_name}' ({h_tier}) has recorded "
                                 f"{top_h['occurrences']} hits." if top_h.get("occurrences") is not None
                                 else f"Defect '{h_name}' ({h_tier}); hits not recorded."),
                    remediation_action="apply_batch",
                    remediation_label=f"🛠️ Apply Batch ({h_batch})" if h_batch != "none" else "🔍 Open Problem Web",
                    target_tab="tab_problem_web",
                    recommended_micro_tool=_tool_for("syntax_error"),
                ))
                recommended_tools.append(_tool_for("syntax_error"))

        # 4. Check Model Competence & Signature Flaws (Level: ADVISORY)
        disabled_models = {
            m.get("name") for m in snapshot.get("models", [])
            if isinstance(m, dict) and m.get("enabled") is False
        }
        comp_list = snapshot.get("model_analysis", [])
        for cp in comp_list:
            m_name = cp.get("model", "model")
            if m_name in disabled_models:
                continue
            # Intention: a model with no measured rate is not treated as a
            # perfect one — it is simply not judged (2026-09-20).
            if cp.get("success_rate") is None or int(cp.get("total_trials", 0)) < 5:
                continue
            if float(cp["success_rate"]) < 0.6:
                flaws = ", ".join(cp.get("signature_flaws", [])) or "low acceptance"
                threats.append(ThreatEvent(
                    level=SalienceLevel.ADVISORY,
                    subsystem="Model Fleet",
                    title=f"🩺 DEGRADED MODEL ACCEPTANCE: {m_name}",
                    description=f"Success rate dropped to {cp.get('success_rate', 0.0):.1%}. Flaws: {flaws}",
                    remediation_action="tune_equalizer",
                    remediation_label="🎚️ Tune Equalizer Depth",
                    target_tab="tab_models",
                    recommended_micro_tool=_tool_for("model_failure"),
                ))
                recommended_tools.append(_tool_for("model_failure"))
                break

        # 5. Check Work Queue Backlog Pressure (Level: ADVISORY)
        open_items = snapshot.get("open_items", [])
        if len(open_items) >= 20:
            threats.append(ThreatEvent(
                level=SalienceLevel.ADVISORY,
                subsystem="Work Queue",
                title=f"📋 BACKLOG PRESSURE: {len(open_items)} PENDING ITEMS",
                description="High queue volume detected. Work distribution may require arbitration.",
                remediation_action="arbitrate_queue",
                remediation_label="⚡ Reorder Queue",
                target_tab="tab_queue",
                recommended_micro_tool=_tool_for("unmapped_concept"),
            ))
            recommended_tools.append(_tool_for("unmapped_concept"))

        # Determine overall highest salience level
        levels = [t.level for t in threats]
        if SalienceLevel.CRITICAL in levels:
            highest = SalienceLevel.CRITICAL
        elif SalienceLevel.WARNING in levels:
            highest = SalienceLevel.WARNING
        elif SalienceLevel.ADVISORY in levels:
            highest = SalienceLevel.ADVISORY
        else:
            highest = SalienceLevel.NOMINAL

        if not threats:
            threats.append(ThreatEvent(
                level=SalienceLevel.NOMINAL,
                subsystem="All Subsystems",
                title="● NOTHING TO REPORT",
                description="No halt, no gate defects, no hotspot, and nothing else raised a flag.",
                remediation_action="none",
                remediation_label="System Healthy",
                target_tab="tab_overview",
            ))

        return highest, threats, list(dict.fromkeys(recommended_tools))
