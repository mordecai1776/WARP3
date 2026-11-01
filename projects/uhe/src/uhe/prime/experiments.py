# Path: APEX/UHE/src/uhe/prime/experiments.py
#
# Used by: run as a script to sanity-check the single-model passthrough
# Uses:    prime_passthrough.py (torch only)
#
# Description: trains the passthrough to re-express a batch of input vectors
#   through the prime space and reports fidelity (MSE start -> final). Feed real
#   holo/tori vectors as `data` once wired; a random batch is used by default.

from __future__ import annotations

import torch

from uhe.prime.prime_passthrough import PrimePassthrough


def run_passthrough(data: torch.Tensor | None = None, *, batch: int = 32,
                    rep_dim: int = 256, num_nodes: int = 32, num_slots: int = 32,
                    prime_dim: int = 128, steps: int = 300, lr: float = 1e-3) -> dict:
    if data is None:
        torch.manual_seed(0)
        data = torch.rand(batch, rep_dim)
    rep_dim = data.shape[1]
    model = PrimePassthrough(rep_dim, num_nodes, num_slots, prime_dim)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    first = last = None
    for _ in range(steps):
        out, _prime = model(data)
        loss = ((out - data) ** 2).mean()
        if first is None:
            first = float(loss.detach())
        opt.zero_grad(); loss.backward(); opt.step()
        last = float(loss.detach())
    print(f"passthrough fidelity (MSE): {first:.3f} -> {last:.5f}")
    return {"mse_start": first, "mse_final": last}


if __name__ == "__main__":
    run_passthrough()
