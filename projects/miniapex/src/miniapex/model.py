# Path: APEX/MiniAPEX/src/miniapex/model.py
#
# Used by: MiniAPEX run/trainer/gui, discovery_growth.py, self_trainer.py
# Uses:    blocks.py (PopUpGraph blocks), uhe.config, uhe.encoder (holo/tori)
#
# Description:
#   MiniAPEX — two-level convergence loop, its own program. Everything is a
#   positive/negative PAIR; both loops carry an ENERGY system; and every
#   sub-network is built by make_block(block_kind=...) — "popup" (a PopUpGraph,
#   the network used for everything). Old main-network fallbacks are rejected.
#
#     binary -> holo/tori -> v
#     CONCEPT LOOP: activation PAIR fires concept PAIRS, each gets ENERGY and maps
#       its energy-scaled output INTO the prime space; prime feeds back; repeat
#       until no new firing (no-reactivation) or max depth.
#     master PAIR -> ACTION LOOP: master's activation PAIR fires action PAIRS,
#       each ACTS with depleting ENERGY until spent; repeat until no new firing.
#     -> output. forward returns (out, aux{loop depths, energies, uncertainty, prime}).
#
# User intention (2026-06-03): pairs everywhere; energy on both loops; the prime
#   mapping IS the competition; the PopUp network is the net for everything,
#   refined as needed (block_kind="popup"). aux is the hook set for the later
#   self-training + concept/action discovery.
#
# Changes (2026-06-07):
#   ConceptLoop: added ghost_slots param, ghost_mask buffer, activate_ghost_slot(),
#   and _ENERGY_FLOOR early-exit so max_depth is a safety ceiling not a step function.
#   ActionLoop: master gate now multiplies prime_output before family routing (Intent 4).

from __future__ import annotations

import torch
from torch import Tensor, nn

from uhe.config import UHEConfig
from uhe.encoder.pipeline import HolographicEncoder
from uhe.encoder.tori_pipeline import ToriEncoder
from miniapex.blocks import make_block
from miniapex.concept_module import ConceptModule
from miniapex.front import DiscoveryFront


def pair_signal(pos: Tensor, neg: Tensor) -> Tensor:
    """Compose an APEX positive/negative pair into its signed signal."""
    return pos - neg


class ActivationPair(nn.Module):
    """Positive/negative activation pair; firing gate = sigmoid(pos - neg)."""

    def __init__(self, ctx_dim: int, n: int, block_kind: str, node_bank: int, levels: int) -> None:
        super().__init__()
        self.pos = make_block(block_kind, ctx_dim, n, node_bank=node_bank, levels=levels)
        self.neg = make_block(block_kind, ctx_dim, n, node_bank=node_bank, levels=levels)

    def forward(self, ctx: Tensor) -> Tensor:
        return torch.sigmoid(pair_signal(self.pos(ctx), self.neg(ctx)))


# Intention: energy floor replaces max_depth as the functional loop terminator.
# Why: max_depth=8 is a hard step function — violates Smooth/Adaptive.
#   With decay=0.6 starting from energy=1.0, energy reaches 1e-4 by step ~17.
#   The floor makes the decay curve the constraint; max_depth is only a safety rail.
_ENERGY_FLOOR: float = 1e-4


class ConceptLoop(nn.Module):
    # Intention: implements ConceptModule interface (activate_ghost_slot,
    # deactivate_ghost_slot, forward, ghost_slots_remaining, K_active).
    # Does not inherit ConceptModule directly to avoid ABCMeta/nn.Module
    # metaclass conflict.  Registered as virtual subclass via
    # ConceptModule.register(ConceptLoop) at module bottom.
    def __init__(self, dim: int, num_concepts: int, num_slots: int, slot_dim: int,
                 block_kind: str = "popup", node_bank: int = 32, levels: int = 2,
                 max_depth: int = 8, eps: float = 1e-2, decay: float = 0.6,
                 ghost_slots: int = 32) -> None:
        # Intention: ghost_slots pre-allocates concept pair capacity beyond the
        #   initial num_concepts. Unactivated ghosts are masked to zero gate, so
        #   they draw no prime-space energy. Activating one (via activate_ghost_slot)
        #   unmasks it; gradient updates then train it into usefulness.
        # Why ghost_slots not dynamic resize: appending nn.Parameters mid-training
        #   causes autograd graph inconsistency. Pre-allocation avoids this cleanly.
        # Adaptive: ghost_slots=32 by default. Raise it if the network discovers
        #   many candidates; the cost is near-zero (masked slots contribute nothing).
        super().__init__()
        self.K_active = num_concepts          # current active pair count
        self.K_total = num_concepts + ghost_slots  # total allocated capacity
        self.P, self.D = num_slots, slot_dim
        self.max_depth, self.eps, self.decay = max_depth, eps, decay

        ctx = dim + num_slots * slot_dim

        # Intention: all networks sized for K_total. Ghost slots are masked, not absent.
        # Why: allows unmasking at runtime without touching network architecture.
        self.activation = ActivationPair(ctx, self.K_total, block_kind, node_bank, levels)
        self.cpos = make_block(block_kind, ctx, self.K_total * slot_dim, node_bank=node_bank, levels=levels)
        self.cneg = make_block(block_kind, ctx, self.K_total * slot_dim, node_bank=node_bank, levels=levels)
        self.mix = nn.Parameter(torch.randn(num_slots, self.K_total) / self.K_total ** 0.5)

        # Intention: ghost_mask is a float buffer: 1.0 = active, 0.0 = ghost/inactive.
        # Why buffer not parameter: the mask is a structural control, not a learned weight.
        # Clean: mask is separate from the concept vectors themselves; each has a clear role.
        mask = torch.cat([
            torch.ones(num_concepts),
            torch.zeros(ghost_slots),
        ])
        self.register_buffer("ghost_mask", mask)

        # Intention: track which ghost slots have been assigned to which candidates.
        # Why: audit trail; also needed to avoid double-assigning a slot.
        # Clean: slot_registry is in-memory only; structural truth is ghost_mask.
        self._slot_registry: dict[int, str] = {}  # slot_index → candidate_id

    def forward(self, v: Tensor) -> tuple[Tensor, dict]:
        b = v.shape[0]
        K = self.K_total
        prime = torch.zeros(b, self.P, self.D, device=v.device, dtype=v.dtype)
        energy = torch.zeros(b, K, device=v.device, dtype=v.dtype)
        used = torch.zeros(b, K, device=v.device, dtype=v.dtype)
        unc = torch.zeros(b, K, device=v.device, dtype=v.dtype)
        depth = 0

        # Intention: ghost_mask broadcast zeros ghost-slot gates at every step.
        # Why: ghost slots must not contribute to prime space or energy accounting.
        mask = self.ghost_mask.unsqueeze(0)  # (1, K_total)

        for _ in range(self.max_depth):
            ctx = torch.cat([v, prime.reshape(b, -1)], dim=-1)
            gate = self.activation(ctx) * (1.0 - used).clamp(0.0, 1.0) * mask
            # Intention: _ENERGY_FLOOR is the real loop terminator.
            # Why: smooth termination via energy decay curve, not a step-function depth cap.
            if gate.detach().max().item() < _ENERGY_FLOOR:
                break
            depth += 1
            energy = energy + gate
            pos = self.cpos(ctx).view(b, K, self.D)
            neg = self.cneg(ctx).view(b, K, self.D)
            signal = pair_signal(pos, neg)
            concept = signal * energy.unsqueeze(-1)
            unc = unc + signal.abs().mean(-1) * gate
            prime = prime + torch.einsum("pk,bkd->bpd", self.mix, concept)
            energy = energy * self.decay
            used = used + gate

        return prime, {"concept_depth": depth, "uncertainty": unc,
                       "concept_energy": energy.detach().sum().item()}

    def activate_ghost_slot(
        self,
        *,
        candidate_id: str,
        score: float = 0.0,
    ) -> int | None:
        """Unmask the next available ghost slot for a promoted candidate.

        Intention: the concrete action that makes a lifecycle "promote" decision real.
        Why here: ConceptLoop owns the ghost_mask buffer and mix parameter —
          only it can unmask a slot safely.
        Returns the slot index on success, None if no slots remain.

        Smooth: the newly unmasked slot starts with its existing (random-initialized)
          mix weights. These contribute a tiny amount to prime space immediately, but
          the concept pair has no meaningful gate activation yet — it will grow into
          usefulness via gradient updates over subsequent training passes.
        Clean: duplicate calls for the same candidate_id are rejected (slot_registry).
        """
        # Reject duplicate promotion of the same candidate.
        for idx, cid in self._slot_registry.items():
            if cid == candidate_id:
                return idx  # already promoted to this slot

        # Find the first unmasked (ghost) slot.
        ghost_indices = (self.ghost_mask == 0.0).nonzero(as_tuple=False).flatten()
        if len(ghost_indices) == 0:
            return None  # no capacity remaining

        slot_idx = int(ghost_indices[0].item())
        self.ghost_mask[slot_idx] = 1.0
        self._slot_registry[slot_idx] = candidate_id
        self.K_active += 1
        return slot_idx

    def deactivate_ghost_slot(self, slot_idx: int) -> None:
        """Re-mask a ghost slot — exact inverse of activate_ghost_slot.

        Intention: rollback hook for ProbeCommit.  Called only when a probed
        activation failed to improve the measured metric, so the slot must
        be returned to ghost state before the next forward pass.

        Smooth: re-masking zeros the gate contribution at the next forward
        pass; no weights are deleted, so the slot can be re-activated later
        for a different candidate without any structural change.
        Clean: if slot_idx is not in the registry (double-rollback guard),
        the call is silently a no-op.
        """
        if slot_idx not in self._slot_registry:
            return  # already deactivated or never activated — no-op
        self.ghost_mask[slot_idx] = 0.0
        del self._slot_registry[slot_idx]
        self.K_active = max(0, self.K_active - 1)

    @property
    def ghost_slots_remaining(self) -> int:
        """Count of unactivated ghost slots still available for promotion."""
        return int((self.ghost_mask == 0.0).sum().item())


# Intention: register ConceptLoop as a virtual ConceptModule subclass.
# Why not inherit: ABCMeta and nn.Module use different metaclasses; combining
#   them causes a metaclass conflict.  register() gives isinstance() support
#   without inheritance, so ProbeCommit can type-check its model argument.
ConceptModule.register(ConceptLoop)


class ActionLoop(nn.Module):
    def __init__(self, dim: int, num_slots: int, slot_dim: int, master_dim: int,
                 families: int, out_dim: int, block_kind: str = "popup",
                 node_bank: int = 32, levels: int = 2, max_depth: int = 8,
                 eps: float = 1e-2, decay: float = 0.6) -> None:
        super().__init__()
        self.F, self.out_dim = families, out_dim
        self.max_depth, self.eps, self.decay = max_depth, eps, decay
        ctx = dim + num_slots * slot_dim
        self.mpos = make_block(block_kind, ctx, master_dim, node_bank=node_bank, levels=levels)
        self.mneg = make_block(block_kind, ctx, master_dim, node_bank=node_bank, levels=levels)
        self.activation = ActivationPair(ctx + master_dim, families, block_kind, node_bank, levels)
        self.apos = nn.ModuleList([make_block(block_kind, ctx + master_dim, out_dim, node_bank=node_bank, levels=levels) for _ in range(families)])
        self.aneg = nn.ModuleList([make_block(block_kind, ctx + master_dim, out_dim, node_bank=node_bank, levels=levels) for _ in range(families)])

    def forward(self, v: Tensor, prime: Tensor) -> tuple[Tensor, dict]:
        b = v.shape[0]
        ctx = torch.cat([v, prime.reshape(b, -1)], dim=-1)

        # Intention: master pair computes a gate over prime space.
        # Why: the master gate IS the routing signal — it weights which portions of
        #   prime space reach the action families. Families all read the same gated
        #   prime, so they compete for the same energized representation.
        # Smooth: sigmoid gate produces a continuous [0,1] routing weight, not a binary
        #   switch. Families with full gate access compete on their own learned weights.
        master_gate = torch.sigmoid(pair_signal(self.mpos(ctx), self.mneg(ctx)))
        # Apply master gate to the prime-space portion of ctx.
        # prime_flat shape: (B, num_slots * slot_dim). Gate is broadcast over features.
        prime_flat = prime.reshape(b, -1)
        gated_prime = prime_flat * master_gate.mean(-1, keepdim=True)  # scalar gate per item
        gated_ctx = torch.cat([v, gated_prime], dim=-1)
        feats = torch.cat([gated_ctx, master_gate], dim=-1)

        out = torch.zeros(b, self.out_dim, device=v.device, dtype=v.dtype)
        energy = torch.zeros(b, self.F, device=v.device, dtype=v.dtype)
        used = torch.zeros(b, self.F, device=v.device, dtype=v.dtype)
        depth = 0
        for _ in range(self.max_depth):
            gate = self.activation(feats) * (1.0 - used).clamp(0.0, 1.0)
            if gate.detach().max().item() < _ENERGY_FLOOR:
                break
            depth += 1
            energy = energy + gate
            for f in range(self.F):
                out = out + energy[:, f:f + 1] * pair_signal(self.apos[f](feats), self.aneg[f](feats))
            energy = energy * self.decay
            used = used + gate
        return torch.sigmoid(out), {"action_depth": depth, "action_energy": energy.detach().sum().item()}


class ApexLoop(nn.Module):
    def __init__(self, encoder: nn.Module, dim: int, out_dim: int, *,
                 num_concepts: int = 32, num_slots: int = 32, slot_dim: int = 16,
                 master_dim: int = 128, families: int = 3, max_depth: int = 8,
                 block_kind: str = "popup", node_bank: int = 32, levels: int = 2) -> None:
        super().__init__()
        self.encoder = encoder
        self.concept_loop = ConceptLoop(dim, num_concepts, num_slots, slot_dim,
                                        block_kind, node_bank, levels, max_depth)
        self.action_loop = ActionLoop(dim, num_slots, slot_dim, master_dim, families,
                                      out_dim, block_kind, node_bank, levels, max_depth)

    def forward(self, raw_binary: Tensor) -> tuple[Tensor, dict]:
        v = self.encoder(raw_binary)
        prime, c = self.concept_loop(v)
        out, a = self.action_loop(v, prime)
        return out, {**c, **a, "prime": prime}






class ApexSystem(nn.Module):
    """Full MiniAPEX: adaptive front + convergence loops + discovery.

    Intention: the top-level model that wires all Intent implementations together.
      encoder -> front.probe -> concept loop -> front.discover (from uncertainty)
      -> action loop -> output.
      aux carries probe/route/discovery/prime for self-training hooks.

    Used by: concept_trainer.py, trainer.py, run_miniapex.py, run_concept_train.py
    """

    def __init__(
        self,
        encoder: nn.Module,
        dim: int,
        out_dim: int,
        *,
        num_concepts: int = 32,
        num_slots: int = 32,
        slot_dim: int = 16,
        master_dim: int = 128,
        families: int = 3,
        max_depth: int = 8,
        block_kind: str = "popup",
        node_bank: int = 32,
        levels: int = 2,
        ghost_slots: int = 32,
    ) -> None:
        super().__init__()
        # Intention: encoder is externally constructed (holo or tori); ApexSystem
        #   owns it but does not build it — callers use build_holo_apex / build_tori_apex.
        self.encoder = encoder

        # Intention: concept loop is the core concept-pair computation.
        #   ghost_slots pre-allocates capacity for DiscoveryGrowth promotions (Intent 1 + Intent 7).
        self.concept_loop = ConceptLoop(
            dim, num_concepts, num_slots, slot_dim,
            block_kind, node_bank, levels, max_depth,
            ghost_slots=ghost_slots,
        )

        # Intention: front provides routing, probing, and discovery signal.
        # It observes the complete concept bank because ConceptLoop reports one
        # uncertainty value for every active and ghost slot.
        self.front = DiscoveryFront(
            dim,
            self.concept_loop.K_total,
            node_bank=node_bank,
            levels=levels,
        )

        # Intention: action loop converts prime-space representation to output.
        self.action_loop = ActionLoop(
            dim, num_slots, slot_dim, master_dim, families,
            out_dim, block_kind, node_bank, levels, max_depth,
        )

    def forward(self, raw_binary: Tensor) -> tuple[Tensor, dict]:
        # Intention: full forward pass — encoder -> front -> concept -> discover -> action.
        # Why this order: front.probe uses both raw_binary and v to produce route;
        #   discover uses uncertainty from concept loop to find new candidate pairs.
        v = self.encoder(raw_binary)

        # Front probe — routing signal and named input features
        probe_meta = self.front.probe(raw_binary, v)

        # Concept loop — prime-space representation + uncertainty map
        prime, c = self.concept_loop(v)

        # Discovery — flag concepts with persistently high uncertainty as candidates
        discovery = self.front.discover(c["uncertainty"])

        # Action loop — output from prime-space
        out, a = self.action_loop(v, prime)

        return out, {
            **c,             # concept_depth, uncertainty, concept_energy
            **a,             # action_depth, action_energy
            "prime":     prime,
            "probe":     probe_meta,
            "discovery": discovery,
        }


# ---------------------------------------------------------------------------
# Build helpers
# ---------------------------------------------------------------------------

def build_holo_apex(config: UHEConfig, block_kind: str = "popup") -> ApexSystem:
    """Construct ApexSystem with a HolographicEncoder.

    Intention: convenience factory so callers don't need to instantiate the
    encoder separately.  All config-derived sizes flow from UHEConfig.
    """
    enc = HolographicEncoder(config)
    return ApexSystem(
        enc,
        dim      = config.dim,
        out_dim  = config.out_dim,
        block_kind = block_kind,
    )


def build_tori_apex(config: UHEConfig, block_kind: str = "popup") -> ApexSystem:
    """Construct ApexSystem with a ToriEncoder.

    Intention: same as build_holo_apex but with the tori (toroidal-encoding)
    encoder path.  Encoder choice is the only difference.
    """
    enc = ToriEncoder(config)
    return ApexSystem(
        enc,
        dim      = config.dim,
        out_dim  = config.out_dim,
        block_kind = block_kind,
    )
