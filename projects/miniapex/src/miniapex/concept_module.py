# Path: APEX/prototype_systems/MiniAPEX/src/miniapex/concept_module.py
#
# Used by: miniapex/__init__.py, apex/core/probe_commit.py (type hint + isinstance),
#          miniapex/model.py (ConceptModule.register(ConceptLoop))
# Uses:    abc (ABC, abstractmethod)
#
# Description:
#   ConceptModule — abstract base class defining the minimum interface for
#   any concept-pair module in APEX.
#
#   Intent 1 (Concept Pairs as Unit of Representation) requires that every
#   part of APEX that produces or consumes concept pairs does so through a
#   stable interface, not through ConceptLoop internals.  This ABC is that
#   interface.
#
#   ConceptLoop (model.py) is the canonical concrete implementation, registered
#   as a virtual subclass via ConceptModule.register(ConceptLoop).  Future
#   implementations (sparse, hierarchical, cross-modal) either inherit
#   ConceptModule or register themselves.  Consumers (ProbeCommit,
#   DiscoveryGrowth) use ConceptModule as the type — decoupled from ConceptLoop.
#
#   Why virtual subclass (register) rather than direct inheritance:
#     ConceptLoop inherits nn.Module, which uses a custom metaclass.  ABC uses
#     ABCMeta.  Python cannot automatically merge two different metaclasses, so
#     direct multiple inheritance would raise a metaclass conflict.
#     ConceptModule.register(ConceptLoop) gives full isinstance() support without
#     touching ConceptLoop's inheritance chain.
#
#   Required attributes (not enforced by abstractmethod, documented here):
#     K_active:             int — current count of unmasked concept pairs
#     ghost_slots_remaining: int — count of unactivated slots still available
#
#   Design principles:
#     Clean    — one interface, one responsibility.  No training logic here.
#     Adaptive — future implementations swap in without touching consumers.
#     Smooth   — activate/deactivate are continuous slot-level operations;
#                no structural rebuilds or weight deletions.
#     Modular  — three abstract methods is the entire enforced surface.
#
# User intention:
#   ConceptModule is the contract that lets the rest of APEX be written against
#   an interface, not an implementation.  ProbeCommit needs deactivate_ghost_slot
#   for clean rollback; DiscoveryGrowth needs activate_ghost_slot.  Both should
#   remain ignorant of how ConceptLoop works internally.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from torch import Tensor


# ---------------------------------------------------------------------------
# ConceptModule
# ---------------------------------------------------------------------------

class ConceptModule(ABC):
    """Abstract base class for concept-pair modules.

    Intention:
        Any module that represents concept pairs as the fundamental unit of
        computation must implement this interface.  The interface is minimal:
        three abstract methods, two documented attributes.

    Concrete implementations must also expose:
        K_active              (int) — mutable count of active concept pairs
        ghost_slots_remaining (int) — read-only count of unused ghost slots
    """

    # ------------------------------------------------------------------
    # Core forward pass
    # ------------------------------------------------------------------

    @abstractmethod
    def forward(self, v: "Tensor") -> tuple["Tensor", dict[str, Any]]:
        """Map input vector to prime-space representation.

        Intention: the main computation.  All concept-pair logic (gate,
        signal, prime accumulation) lives inside this method.

        Args:
            v: input tensor, shape (batch, dim)

        Returns:
            prime:   prime-space output, shape (batch, prime_slots, slot_dim)
            metrics: dict containing at minimum:
                       'concept_depth'    — int, loop iterations used
                       'uncertainty'      — Tensor, per-slot uncertainty
                       'concept_energy'   — float, total energy consumed
        """

    # ------------------------------------------------------------------
    # Ghost-slot lifecycle
    # ------------------------------------------------------------------

    @abstractmethod
    def activate_ghost_slot(
        self,
        *,
        candidate_id: str,
        score: float = 0.0,
    ) -> int | None:
        """Unmask the next available ghost slot for a promoted candidate.

        Intention: concrete action that makes a lifecycle "promote" decision
        real.  Called by DiscoveryGrowth (directly or via ProbeCommit).

        Returns:
            slot index (int) on success
            None if no ghost slots remain
        """

    @abstractmethod
    def deactivate_ghost_slot(self, slot_idx: int) -> None:
        """Re-mask a previously activated ghost slot (rollback).

        Intention: called by ProbeCommit when a probed mutation does not
        improve the measured metric.  Must be the exact inverse of
        activate_ghost_slot — restoring ghost_mask, slot_registry, and
        K_active to their pre-activation state.

        Args:
            slot_idx: index returned by the corresponding activate call

        Smooth: re-masking is instantaneous; the gradient path disappears
        at the next forward pass because the mask zeros the gate.
        Clean: idempotent — if slot_idx was never activated (or already
        deactivated), the call must be a silent no-op.
        """
