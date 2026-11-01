# Path: APEX/UHE/src/uhe/prime/prime_passthrough.py
#
# Used by: prime-space experiments; future APEX concept-bridge integration
# Uses:    torch only (self-contained so it can be tested in isolation)
#
# Description:
#   Minimal APEX data passthrough: WRITER -> PRIME SPACE -> READER, for a SINGLE
#   model. The writer turns the representation vector into a bank of concept-node
#   vectors. The prime space re-expresses all of those node vectors in a shared
#   "prime" format -- a plain learned transformation (N node vectors -> P prime
#   slots). The reader re-expresses the prime format back out. Reconstructing the
#   input vector is only PROOF the data passed through, not a benchmark.
#
# User intention (APEX descriptions, 2026-06-02 + 2026-06-03):
#   "Minimal data passthrough ... trimmed all the way it acts like a simple
#    transformation of the vectors of all of the nodes to a different format."
#   With a SINGLE model there is NO competition -- competition is the attention
#   that emerges only when MULTIPLE models share the prime space. So the trimmed
#   single-model prime space here is a plain transform; the competitive form is
#   a later addition for the multi-model case (kept out of the code until needed,
#   per CLEAN / minimal residue).
#   SMOOTH: every step is a continuous linear/relu transform, no discrete state.
#   ADAPTIVE: node count, slot count and dims are all knobs.

from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import Tensor, nn


# -- Writer: concept-node bank -------------------------------------------------

class ConceptNodeBank(nn.Module):
    """Writer. The single model's representation vector becomes num_nodes
    concept-node vectors. (Trimmed form: one shared projection emits all node
    vectors; per-node networks and node growth/prune are later additions.)"""

    def __init__(self, in_dim: int, num_nodes: int, prime_dim: int) -> None:
        super().__init__()
        self.num_nodes = num_nodes
        self._pd = prime_dim
        self.values = nn.Linear(in_dim, num_nodes * prime_dim)

    def forward(self, v: Tensor) -> Tensor:
        b = v.shape[0]
        return self.values(v).view(b, self.num_nodes, self._pd)  # (B, N, Dp)


# -- Prime space: the transformation (the middle) ------------------------------

class PrimeSpace(nn.Module):
    """Re-express all node vectors in the shared prime format. Single model -> no
    competition -> a plain learned mix from the N node vectors to P prime slots:
        prime[b, p] = sum_n mix[p, n] * node_value[b, n]
    This is exactly "a simple transformation of the vectors of all of the nodes
    to a different format." (When multiple models share the space, this mix is
    where inter-model competition/attention would be reintroduced.)"""

    def __init__(self, num_nodes: int, num_slots: int) -> None:
        super().__init__()
        self.mix = nn.Parameter(torch.randn(num_slots, num_nodes) / num_nodes ** 0.5)

    def forward(self, values: Tensor) -> Tensor:
        return torch.einsum("pn,bnd->bpd", self.mix, values)  # (B, P, Dp)


# -- Reader --------------------------------------------------------------------

class PrimeReader(nn.Module):
    """Reads the prime format and re-expresses it as the output vector."""

    def __init__(self, num_slots: int, prime_dim: int, out_dim: int) -> None:
        super().__init__()
        self.slot = nn.Linear(prime_dim, prime_dim)
        self.out = nn.Linear(num_slots * prime_dim, out_dim)

    def forward(self, prime: Tensor) -> Tensor:
        b, p, d = prime.shape
        x = F.relu(self.slot(prime)).reshape(b, p * d)
        return self.out(x)


# -- Passthrough: Writer -> Prime -> Reader ------------------------------------

class PrimePassthrough(nn.Module):
    """Two networks (writer, reader) with the prime space in the middle.
    Reconstructs the input representation vector as proof the data survived the
    prime-space transformation. Returns (v_out, prime)."""

    def __init__(self, rep_dim: int, num_nodes: int = 64, num_slots: int = 64,
                 prime_dim: int = 512) -> None:
        super().__init__()
        self.writer = ConceptNodeBank(rep_dim, num_nodes, prime_dim)
        self.prime = PrimeSpace(num_nodes, num_slots)
        self.reader = PrimeReader(num_slots, prime_dim, rep_dim)

    def forward(self, v: Tensor) -> tuple[Tensor, Tensor]:
        values = self.writer(v)
        prime = self.prime(values)
        v_out = self.reader(prime)
        return v_out, prime
