# WARP3/projects/behemoth_eye/eye/plain_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/plain_pair.py
#  Used by   : eye/painter.py (a painter made with plain=True; pair_back).
#  Uses      : torch.
#  Description:
#    A plain network for the painter: two hidden layers of 512 rectified
#    nodes, answering values in -1..1, taught by Adam. It answers the same
#    calls as the pop pair the painter uses (learn_values, read_values, kept,
#    restore), so a painter can be made with either and they can be compared
#    on the same lessons.
#  User intention (Andrew, 2026-10-03): "These questions should be answered by
#    testing what is best." Measured that day (cat, tree, sphere at 64 px, 10
#    rounds, 3 seeds, taught as it draws): drawing error at the end — plain
#    network 0.018, 0.019, 0.026; pop pair 0.035, 0.043, 0.037; plain network
#    with -1..1 (tanh) nodes 0.073, 0.080, 0.087. So the plain network with
#    rectified nodes is the one tried beside the pop pair on the live Eye.
# ============================================================================
"""A plain network the painter can use."""
from __future__ import annotations

import torch

# Intention: the size measured in the test above (two layers of 512) and
# Adam's usual step size; a `rate` scales the step as the pop pair's does.
HIDDEN = 512
STEP = 1e-3


class PlainPair:
    """The painter's plain network: values in, values out, taught one step per call."""

    kind = "plain"

    def __init__(self, name: str, width: int, out: int, device: str = "") -> None:
        """Intention: made for its input and output widths, on the GPU when there is one."""
        self.name, self.width, self.out = str(name), int(width), int(out)
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net = torch.nn.Sequential(torch.nn.Linear(self.width, HIDDEN), torch.nn.ReLU(),
                                       torch.nn.Linear(HIDDEN, HIDDEN), torch.nn.ReLU(),
                                       torch.nn.Linear(HIDDEN, self.out)).to(self.device)
        self.optimizer = torch.optim.Adam(self.net.parameters(), lr=STEP)
        self.seen = 0

    def learn_values(self, inputs: torch.Tensor, values: torch.Tensor, rate: float = 1.0,
                     weights: torch.Tensor | None = None, keep: int = 0, value_shape=None) -> dict:
        """One step toward the values (-1..1), its size times `rate`.

        Intention: `weights` is how much each row counts (scaled to average
        one, as the pop pair does); `keep` is for the pop pair's ability probe
        and means nothing here (it has none). Each row's loss comes back as
        "each", as from the pop pair.
        """
        inputs = inputs.float().to(self.device)
        values = values.float().clamp(-1.0, 1.0).to(self.device)
        for group in self.optimizer.param_groups:
            group["lr"] = STEP * float(rate)
        from ..pairs.value_loss import value_loss
        each = value_loss(torch.tanh(self.net(inputs)), values, value_shape)
        share = None
        if weights is not None:
            w = torch.as_tensor(weights, dtype=torch.float32, device=self.device).reshape(-1).clamp(min=0.0)
            if int(w.numel()) == int(each.numel()) and float(w.sum()) > 0.0:
                share = w * (each.numel() / w.sum())
        loss = each.mean() if share is None else (each * share).mean()
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        self.optimizer.step()
        self.seen += int(inputs.size(0))
        return {"normal": {"loss": round(float(loss.detach()), 4)}, "each": each.detach().cpu()}

    def read_values(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: the network's values for each input, -1..1, on the CPU."""
        with torch.no_grad():
            return torch.tanh(self.net(inputs.float().to(self.device))).cpu()

    def kept(self) -> dict:
        """Intention: everything needed to bring it back exactly as it is."""
        return {"kind": self.kind, "name": self.name, "width": self.width, "out": self.out, "seen": self.seen,
                "weights": {k: v.detach().cpu() for k, v in self.net.state_dict().items()},
                "optimizer": self.optimizer.state_dict()}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "PlainPair":
        """Intention: made again from what was kept, its weights and its learning state back."""
        made = cls(kept["name"], int(kept["width"]), int(kept["out"]), device)
        made.net.load_state_dict(kept["weights"])
        made.optimizer.load_state_dict(kept["optimizer"])
        made.seen = int(kept.get("seen", 0))
        return made
