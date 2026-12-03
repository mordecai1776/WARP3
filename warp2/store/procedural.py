# WARP3/warp2/store/procedural.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/procedural.py
#  Used by   : warp2/store/context.py (offers action guidance into a slice),
#              warp2/work/loop.py (seeds the actions, takes outcomes back,
#              refines), warp2/run.py (the `procedural` command).
#  Uses      : warp2/store/action/ — the parts this door stands in front of.
#  Description:
#    The one public door to action memory. It holds no logic: the layer is
#    twelve small parts under warp2/store/action/, and this is the name the
#    rest of the system already imports them by.
#  User intention (Andrew):
#    "Code should be split into the smallest practical classes." The version
#    written on 2026-09-10 was one 47 KB module holding an edge, a graph, a
#    coordinator, five seeded procedures, persistence, induction, refinement
#    and the guidance renderer. It is now one file each, and the import path
#    every other file uses did not change.
#    The monolith is kept, unedited, at
#    warp2/store/_retired/procedural_monolith_2026-09-10.py.
# ============================================================================
from __future__ import annotations

from warp2.store.action.edge import ProceduralEdge
from warp2.store.action.graph import ProceduralGraph, induce_substep
from warp2.store.action.guidance import Guidance
from warp2.store.action.induction import Induction
from warp2.store.action.memory import DEFAULT_BUDGET, MAX_PITFALLS, ProceduralMemory
from warp2.store.action.motifs import Motif, MotifDictionary
from warp2.store.action.persist import Cleanup, Persist
from warp2.store.action.position import Position
from warp2.store.action.seeds import default_graphs
from warp2.store.action.separation import Separation
from warp2.store.action.synthesis import Synthesis
from warp2.store.action.tags import (
    NODE_PREFIX, PROCEDURAL_PREFIX, TagBridge, graph_subject, node_subject,
)
from warp2.store.action.validation import Trial, ValidationGate

# Intention: the two names the old module exported as knobs, kept so a caller
# or a test that reads them still finds them. Their meaning is unchanged; the
# third one, an evolution rate, is gone because an edge's confidence is now the
# posterior of its own record and there is no rate to set.
DEFAULT_PROCEDURAL_BUDGET = DEFAULT_BUDGET
MAX_PITFALLS_PER_EDGE = MAX_PITFALLS

__all__ = [
    "Cleanup", "DEFAULT_BUDGET", "DEFAULT_PROCEDURAL_BUDGET", "Guidance",
    "Induction", "MAX_PITFALLS", "MAX_PITFALLS_PER_EDGE", "Motif",
    "MotifDictionary", "NODE_PREFIX", "PROCEDURAL_PREFIX", "Persist",
    "Position", "ProceduralEdge", "ProceduralGraph", "ProceduralMemory",
    "Separation", "Synthesis", "TagBridge", "Trial", "ValidationGate",
    "default_graphs", "graph_subject", "induce_substep", "node_subject",
]
