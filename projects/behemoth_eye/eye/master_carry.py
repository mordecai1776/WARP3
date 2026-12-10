# WARP3/projects/behemoth_eye/eye/master_carry.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/master_carry.py
#  Used by   : eye/eye.py (Eye.master_carry, Eye.see), eye/training/stages.py
#              (teach_master), eye/keeping.py, eye/growth/fork.py,
#              eye/tests/test_master_carry_learns_what_to_carry.py.
#  Uses      : pairs/pop_pair.py (PopPair), pairs/fronts.py (VECTOR),
#              pairs/inverse_share.py (combine), eye/space.py (SPACE_WIDTH,
#              identity, names_vector); torch.
#  Description:
#    A learned gate (built on the Eye's own PopPair, starting at one node)
#    that learns WHICH activated pairs need to be carried to the master
#    network and with what weight:
#      * For each candidate pair that activated during a cascade, the gate
#        reads its identity in the shared space plus its cascade summary
#        [mean_strength, |mean_strength|, fired_flag] and outputs a continuous
#        carry share p_carry in (0, 1). At birth (untrained), p_carry is ~0.5
#        so nothing is dropped before evidence exists.
#      * When the master is taught toward a target (`wanted`), leave-one-out
#        counterfactual measurement compares master error with all carried
#        candidates against master error leaving each candidate out:
#          - err_without > err_all -> carrying it helped -> teach "carry"
#            weighted by (err_without - err_all);
#          - err_without < err_all -> carrying it hurt -> teach "drop"
#            weighted by (err_all - err_without).
#    No set thresholds, no caps, and no bare linear blocks.
#  User intention (Andrew, 2026-12-09): "ok lets also build a system to learn
#    what it needs to carry to the master network"
# ============================================================================
"""Learned PopPair carry gate deciding what to carry into the master network."""
from __future__ import annotations

import torch

from ..pairs.fronts import VECTOR
from ..pairs.inverse_share import combine
from ..pairs.pop_pair import PopPair
from .space import SPACE_WIDTH, identity, names_vector

CARRY = "carry"
DROP = "drop"
CARRY_WIDTH = SPACE_WIDTH + 3


def candidate_row(name: str, strength: float, fired: bool, device: str | torch.device = "") -> torch.Tensor:
    """Feature row for one activated pair: its shared-space identity plus [strength, |strength|, fired]."""
    ident = identity(str(name), device=device)
    stats = torch.tensor([float(strength), abs(float(strength)), 1.0 if fired else 0.0],
                         dtype=ident.dtype, device=ident.device)
    return torch.cat([ident, stats], dim=0)


class MasterCarry:
    """PopPair gate that learns which activated pairs help the master and should be carried to it."""

    def __init__(self, device: str = "") -> None:
        """Intention: one carry/drop gate pair on the given device, with counts of how often carrying helped or hurt."""
        self.device = str(device)
        self.width = CARRY_WIDTH
        self.pair = PopPair("master:carry", [CARRY, DROP], VECTOR, self.device, width=self.width)
        self.learned_counts: dict = {"helped": 0, "hurt": 0}

    def weights_for(self, candidates: list) -> dict:
        """Continuous carry weight in (0, 1) for each candidate {name, strength, fired}."""
        if not candidates:
            return {}
        dev = self.pair.normal.device
        rows = torch.stack([candidate_row(c["name"], c["strength"], c["fired"], dev) for c in candidates]).float()
        with torch.no_grad():
            normal = self.pair.normal.logits(rows)
            inverse = self.pair.inverse.logits(rows)
            probs = torch.softmax(combine(normal, inverse, self.pair.share.share), dim=1)
            shares = probs[:, 0].detach().cpu().tolist()
        return {str(c["name"]): float(w) for c, w in zip(candidates, shares)}

    def carry_vector(self, candidates: list, device: str | torch.device = "") -> tuple:
        """Weighted shared-space vector carried to the master, plus {name: carry_weight}."""
        if not candidates:
            dev = torch.device(device) if device else self.pair.normal.device
            return torch.zeros(SPACE_WIDTH, device=dev), {}
        weights = self.weights_for(candidates)
        weighted = {str(c["name"]): float(c["strength"]) * weights[str(c["name"])] for c in candidates}
        dev = torch.device(device) if device else self.pair.normal.device
        return names_vector(weighted, device=dev), weights

    def learn_from_master(self, master_pair, settled: torch.Tensor, base_pooled: torch.Tensor,
                          candidates: list, wanted: torch.Tensor) -> dict:
        """Leave-one-out credit assignment: teach carry for pairs that lower master error, drop for pairs that raise it."""
        if not candidates or settled is None or base_pooled is None:
            return {"taught": 0, "helped": 0, "hurt": 0}
        dev = settled.device
        wanted_dev = wanted.detach().float().reshape(-1).to(dev)
        weights = self.weights_for(candidates)
        contribs = {
            str(c["name"]): float(c["strength"]) * weights[str(c["name"])]
            for c in candidates
        }
        full_vec = names_vector(contribs, device=dev)

        def master_error(carried: torch.Tensor) -> float:
            """Intention: the master's error when it is handed `carried` on top of the base, so carrying is judged by what it does for the master."""
            m_in = torch.cat([settled.reshape(-1), base_pooled.to(dev) + carried]).reshape(1, -1)
            with torch.no_grad():
                pred = master_pair.read(m_in)[0].to(dev)
                return float(((pred - wanted_dev) ** 2).mean().item())

        err_all = master_error(full_vec)
        rows, targets, row_weights = [], [], []
        helped, hurt = 0, 0
        p_dev = self.pair.normal.device
        for c in candidates:
            name = str(c["name"])
            without = {k: v for k, v in contribs.items() if k != name}
            without_vec = names_vector(without, device=dev) if without else torch.zeros(SPACE_WIDTH, device=dev)
            err_without = master_error(without_vec)
            delta = err_without - err_all
            if delta > 0.0:
                rows.append(candidate_row(name, c["strength"], c["fired"], p_dev))
                targets.append([1.0, 0.0])
                row_weights.append(delta)
                helped += 1
            elif delta < 0.0:
                rows.append(candidate_row(name, c["strength"], c["fired"], p_dev))
                targets.append([0.0, 1.0])
                row_weights.append(-delta)
                hurt += 1

        if not rows:
            return {"taught": 0, "helped": 0, "hurt": 0}
        total_w = sum(row_weights)
        norm_w = [w / total_w * len(row_weights) for w in row_weights] if total_w > 0.0 else [1.0] * len(row_weights)
        x_batch = torch.stack(rows).float()
        t_batch = torch.tensor(targets, dtype=torch.float32, device=p_dev)
        w_batch = torch.tensor(norm_w, dtype=torch.float32, device=p_dev)
        self.pair.learn_soft(x_batch, t_batch, weights=w_batch, holdable=[False] * len(rows))
        self.learned_counts["helped"] += helped
        self.learned_counts["hurt"] += hurt
        return {"taught": len(rows), "helped": helped, "hurt": hurt}

    def kept(self) -> dict:
        """Serialize the carry gate for Eye persistence and Fork rollback."""
        return {
            "width": int(self.width),
            "pair": self.pair.kept(),
            "learned_counts": dict(self.learned_counts),
        }

    @classmethod
    def restore(cls, data: dict, device: str = "") -> "MasterCarry":
        """Restore a saved carry gate."""
        gate = cls.__new__(cls)
        gate.device = str(device)
        gate.width = int(data["width"])
        gate.pair = PopPair.restore(data["pair"], device)
        counts = data.get("learned_counts")
        gate.learned_counts = dict(counts) if isinstance(counts, dict) else {"helped": 0, "hurt": 0}
        return gate
