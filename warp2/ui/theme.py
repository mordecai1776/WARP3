# WARP3/warp2/ui/theme.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/theme.py
#  Used by   : warp2/ui/observer.py, callers.
#  Uses      : nothing.
#  Description:
#    The cockpit visual theme, colour palette, role naming, and surface titles.
#  User intention (Andrew):
#    Keep the underlying architecture clean and provide honest, named roles
#    and clear visual feedback for the human operator.
# ============================================================================
from __future__ import annotations

# Dark mode colour palette
BG_DARK = "#0F172A"       # Slate 900
BG_CARD = "#1E293B"       # Slate 800
BG_INPUT = "#334155"      # Slate 700
FG_PRIMARY = "#F8FAFC"    # Slate 50
FG_SECONDARY = "#94A3B8"  # Slate 400
ACCENT_BLUE = "#38BDF8"   # Sky 400
ACCENT_GREEN = "#4ADE80"  # Green 400
ACCENT_YELLOW = "#FACC15" # Yellow 400
ACCENT_RED = "#F87171"    # Red 400
STOP_RED = "#DC2626"      # Red 600

# Equalizer Dials band colours
EQ_STRUCTURAL = "#38BDF8"  # Sky 400 (Structural Code Depth)
EQ_LOGIC = "#A78BFA"       # Purple 400 (Logic & Constraint Depth)
EQ_ACTION = "#FBBF24"      # Amber 400 (Procedural Action Depth)
EQ_SEMANTIC = "#34D399"    # Emerald 400 (Overgraph Semantic Depth)

# Priority Tier colours
PRIORITY_P0 = "#EF4444"    # Red 500 (P0 Critical Emergency)
PRIORITY_P1 = "#F59E0B"    # Amber 500 (P1 High Priority Objective)
PRIORITY_P2 = "#3B82F6"    # Blue 500 (P2 Routine / Background)

# Operational Outcome badge colours
OUTCOME_SUCCESS = "#22C55E" # Emerald 500 (Pass / Verified)
OUTCOME_HALT = "#EF4444"    # Red 500 (Halted / Emergency Stop)
OUTCOME_DEFER = "#F59E0B"   # Amber 500 (Deferred / Retry)
OUTCOME_INFO = "#38BDF8"    # Sky 400 (Informational / Step)

# Defect Severity Heatmap colours
SEV_CRITICAL = "#EF4444"    # Red 500
SEV_MAJOR = "#F97316"       # Orange 500
SEV_MINOR = "#FACC15"       # Yellow 400
SEV_COSMETIC = "#94A3B8"    # Slate 400

# Adaptive Salience & Threat Escalation levels
SALIENCE_NOMINAL = "#10B981"    # Emerald 500 (All systems healthy, calm state)
SALIENCE_ADVISORY = "#FACC15"   # Yellow 400 (Informational notice / minor queue delay)
SALIENCE_WARNING = "#F97316"    # Orange 500 (Quality gate warning, defect hotspot)
SALIENCE_CRITICAL = "#EF4444"   # Red 500 (System halt, test breakage, fatal error)

# Global Mean / Boardroom Environment Presentation Colors
BG_BOARDROOM = "#090D16"        # Obsidian deep dark presentation background
CARD_BOARDROOM = "#131C2E"      # Refined slate card surface for executive viewing
ACCENT_BOARDROOM = "#38BDF8"    # Sky presentation accent

# Knowledge Graph visual palette
NODE_CONCEPT = "#38BDF8"       # Sky 400 (Concepts)
NODE_ALTERNATIVE = "#34D399"   # Emerald 400 (Alternative approaches)
NODE_AREA = "#C084FC"          # Purple 400 (Project areas)
NODE_COMPONENT = "#FBBF24"     # Amber 400 (Code artifacts & components)
NODE_FINDING = "#2DD4BF"       # Teal 400 (Research findings & evidence)
NODE_RECIPE = "#FB923C"        # Orange 400 (Cookbook proven idioms)
NODE_POINT = "#F472B6"         # Pink 400 (Overgraph semantic distilled points)
NODE_SKILL = "#A855F7"         # Purple 500 (Curriculum skills)
NODE_PROOF = "#818CF8"         # Indigo 400 (Learner model standing proofs)
NODE_COMPOSITE = "#E11D48"     # Rose 600 (Composite code & skills)
NODE_PROBLEM = "#EF4444"       # Red 500 (Defects, logic errors & faults)
NODE_GAME = "#10B981"          # Emerald 500 (Game verification environments)
NODE_LOGIC = "#06B6D4"         # Cyan 500 (Directional logic & reasoning rules)
NODE_WEB = "#8B5CF6"           # Purple 500 (Web formations & lenses)
NODE_EVAL = "#F59E0B"          # Amber 500 (Model analysis & evaluations)
NODE_SELECTED = "#F43F5E"      # Rose 500 (Selected focus)
NODE_DIMMED = "#334155"        # Slate 700 (Dimmed unselected node)

EDGE_SUPPORTS = "#60A5FA"      # Blue 400
EDGE_ALTERNATIVE = "#10B981"   # Emerald 500
EDGE_DERIVES = "#94A3B8"       # Slate 400
EDGE_DEPENDS = "#F59E0B"       # Amber 500
EDGE_DEFINES = "#818CF8"       # Indigo 400
EDGE_CONTAINS = "#A855F7"      # Purple 400
EDGE_PRACTICES = "#C084FC"     # Violet 400 (Practice & training relation)
EDGE_COMPOSES = "#EC4899"      # Pink 500 (Composes / Composed-of relation)
EDGE_REMEDIES = "#34D399"      # Emerald 400 (Targeted defect remediation)
EDGE_CAUSES = "#F87171"        # Red 400 (Causal defect trigger)
EDGE_VERIFIES = "#10B981"      # Emerald 500 (Game environment verification)
EDGE_REQUIRES = "#6366F1"      # Indigo 500 (Strict logical requirement)
EDGE_EQUIVALENT = "#06B6D4"    # Cyan 500 (Logical / semantic equivalence)
EDGE_DISAGREES = "#EF4444"     # Red 500 (Dialectic conflict or disagreement)
EDGE_INVERTS = "#EC4899"       # Pink 500 (Higher-order logical inverse)
EDGE_GOVERNS = "#8B5CF6"       # Purple 500 (Web formation governing lens)
EDGE_DIMMED = "#1E293B"        # Slate 800 (Dimmed unselected edge)

# Overarching Webs visual themes and icons
WEB_COLORS: dict[str, str] = {
    "semantic": "#38BDF8",     # Sky 400 (The Overgraph)
    "structural": "#C084FC",   # Purple 400 (Code tree & definitions)
    "action": "#FB923C",       # Orange 400 (Procedural recipes & traces)
    "logic": "#06B6D4",        # Cyan 500 (Directional logic & reasoning)
    "problem": "#EF4444",      # Red 500 (4-tier problem taxonomy)
    "training": "#10B981",     # Emerald 500 (Contrastive blocks & potential space)
    "provenance": "#FBBF24",   # Amber 400 (Derivations, receipts & evidence)
    "karma": "#E11D48",        # Rose 600 (Tension & equilibrium balancing)
    "lens": "#818CF8",         # Indigo 400 (Adaptive context depth equalizers)
}

WEB_ICONS: dict[str, str] = {
    "semantic": "🌐",
    "structural": "🏗️",
    "action": "📖",
    "logic": "⚖️",
    "problem": "⚠️",
    "training": "🎯",
    "provenance": "📜",
    "karma": "🔮",
    "lens": "🔬",
}

WEB_TITLES: dict[str, str] = {
    "semantic": "Semantic Web (Overgraph)",
    "structural": "Structural Web (Code Tree)",
    "action": "Action Web (Procedural Memory)",
    "logic": "Logic Web (Directional Flow)",
    "problem": "Problem Web (Error Taxonomy)",
    "training": "Training Web (Contrastive Space)",
    "provenance": "Provenance Web (Evidence & Receipts)",
    "karma": "Karma Web (Equilibrium & Pull)",
    "lens": "Lens Web (Context Equalizer)",
    "other": "Unplaced (no web yet)",
}

WEB_DESCRIPTIONS: dict[str, str] = {
    "semantic": "Distilled semantic words, phrases, categories, and overgraph tagnet",
    "structural": "Syntactic structure: files, modules, symbols and definitions across the projects",
    "action": "Procedural recipes, action sequences, execution traces, composite idioms",
    "logic": "Directional logic flow, signed temperatures, prerequisites, and inversions",
    "problem": "4-tier error classification, flaw signatures, hotspots, and targeted fixes",
    "training": "Contrastive blocks (+1 footprint vs -1 boundary) across all modalities",
    "provenance": "Derivation history, causal evidence, lifecycle audit, and cryptographic receipts",
    "karma": "Universal mutual pull: strains on connected anchors until balance is restored",
    "lens": "Adaptive context depth equalizer dials per model and task profile",
    "other": "Relations that have not been placed in a web yet",
}

# Cross-web primary flow corridors: (source_web, target_web, flow_label)
WEB_CORRIDORS: list[tuple[str, str, str]] = [
    ("training", "action", "exemplar recipes"),
    ("action", "structural", "implemented code"),
    ("structural", "semantic", "extracted concepts"),
    ("semantic", "logic", "reasoning relations"),
    ("logic", "karma", "strain & equilibrium"),
    ("problem", "action", "remediation fix"),
    ("provenance", "structural", "derivation truth"),
    ("lens", "logic", "depth tuning"),
]


ROLE_TITLES: dict[str, str] = {
    "primary_coder": "The Folded Hand",
    "primary_trainable_worker": "Master Weaver",
    "reasoning_coder": "The Considering Hand",
    "deep_verifier_airllm": "The Patient Hand (AirLLM)",
    "deep_coder_airllm": "The Long Hand (AirLLM)",
    "independent_verifier_backup": "The Inspecting Eye",
    "worker": "The Working Hand",
    "emergency_fallback": "The Standby Hand",
    "behemoth_native_model_stack": "BEHEMOTH — the Eye Being Grown",
}

SURFACES: dict[str, str] = {
    "fleet": "THE LOOM — Model Fleet & Hardware",
    "actions": "THE SHUTTLE — Action Trajectory",
    "work_queue": "THE PATTERN — Work Ledger & Queue",
    "journal": "THE RECORD — Activity Journal",
    "gate": "THE GATE",
    "projects": "THE PROJECTS — Live Working Trees",
    "causal": "THE CAUSAL SITE — Presheaves & Interventions",
}

PROJECT_TITLES: dict[str, str] = {
    "behemoth_eye": "BEHEMOTH EYE — the thing being grown in the warp",
    "single_point_of_truth": "SINGLE POINT OF TRUTH — the proving ground",
}


def role_title(role: str) -> str:
    """The cockpit's name for a fleet role."""
    return ROLE_TITLES.get(str(role), str(role))


def surface(key: str, fallback: str = "") -> str:
    """The cockpit's name for a panel."""
    return SURFACES.get(key, fallback or key)


def project_title(project_id: str) -> str:
    """The cockpit's name for a project."""
    return PROJECT_TITLES.get(str(project_id), str(project_id))


RELATION_DESCRIPTIONS: dict[str, str] = {
    "derives": "Reasoning derivation or lineage fact",
    "has": "Entity attribute or property assignment",
    "depends_on": "Structural prerequisite or requirement",
    "defines": "Concept / schema / entity definition",
    "contains": "Containment or membership",
    "supports": "Evidence or corroboration link",
    "contradicts": "Dialectic conflict or dispute",
    "alternative_to": "Substituted or competing approach",
    "supersedes": "Replacement or deprecation link",
    "remedies": "Targeted corrective remediation link",
    "causes": "Causal or defect triggering relation",
    "verifies": "Verification against reference specification or game environment",
    "requires": "Strict logical prerequisite or necessity",
    "equivalent": "Semantic or logical equivalence link",
    "disagrees": "Dialectic disagreement with negative temperature",
    "inverts": "Higher-order logical inversion or negation",
    "governs": "Web formation governing lens or schema",
}


def relation_description(relation: str) -> str:
    """The cockpit's description for a knowledge graph relation."""
    return RELATION_DESCRIPTIONS.get(str(relation), "Knowledge graph relation")

