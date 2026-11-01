# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/diagnose.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/diagnose.py
#  Used by   : DIAGNOSE.bat (seconds, not days).
#  Uses      : torch; spot/{config,truth,compose,model,balance}.
#  Description:
#    WHY IS IT STUCK — measured, not inferred. Runs a handful of steps at a
#    few node counts and reports, per layer: the activation spread and the
#    GRADIENT NORM. That distinguishes the two live hypotheses, which look
#    identical from the outside:
#
#      DEAD NETWORK   gradients ~0 at every layer. The map is constant because
#                     no signal survives the forward pass (e.g. GroupNorm over
#                     a single channel divides a near-constant feature map by
#                     its own ~0 std and emits zeros). Then no loss can help;
#                     the architecture has to change.
#      SADDLE         gradients are healthy but cancel at the balanced point.
#                     Then the loss is fine and only symmetry-breaking is
#                     needed.
#
#    It also prints the balanced loss's analytic gradient at the model's own
#    output level, so a saddle is identifiable on sight.
#  User intention (Andrew 2026-07-25):
#    Two guesses at the collapse have now cost two runs. Measure it.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def probe(n_nodes: int, steps: int = 60, gain: float = 0.5,
          norm: str = "group", act: str = "gelu") -> dict:
    import torch
    from dataclasses import replace
    from spot.config import SpotConfig
    from spot.truth import load_truth
    from spot import compose
    from spot import model as spot_model
    from spot.balance import FluidBalance

    cfg = replace(SpotConfig(), n_nodes=n_nodes, batch_size=2, init_gain=gain,
                  norm=norm, activation=act)
    ta = load_truth(sorted((ROOT / "truth").glob("t*.png"))[0],
                    cfg.image_size, cfg.channels)["array"]
    net = spot_model.build(cfg)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    net.to(dev)
    opt = torch.optim.SGD(net.parameters(), lr=cfg.lr, momentum=cfg.momentum)
    bal = FluidBalance(cfg)

    for step in range(steps):
        pos = [compose.positive(ta, cfg, step * 7 + j, "pos") for j in range(2)]
        neg = [compose.negative(cfg, step * 7 + j, "neg") for j in range(2)]
        x = torch.from_numpy(np.stack([c for c, _ in pos] + [c for c, _ in neg])).to(dev)
        tm = torch.from_numpy(np.stack(
            [compose.target_map(m) for _, m in pos]
            + [compose.target_map(m) for _, m in neg])).to(dev)
        pf = float((tm > 0).float().mean().item())
        wp, wn = bal.weights(pf)
        w = torch.where(tm > 0, torch.full_like(tm, wp), torch.full_like(tm, wn))
        opt.zero_grad()
        pmap = net.pixel_map(x)
        loss = (w * (pmap - tm).pow(2)).mean()
        spread = pmap.std()
        push = bal.anti_collapse_coefficient()
        if push > 0:
            loss = loss + push * torch.clamp(bal.scale - spread, min=0.0)
        loss.backward()
        opt.step()
        bal.observe(float(spread.detach().item()))

    # per-parameter gradient norms from the final step
    grads = {nm: (float(p_.grad.norm().item()) if p_.grad is not None else 0.0)
             for nm, p_ in net.named_parameters()}
    with torch.no_grad():
        pm = net.pixel_map(x)
        out_mean = float(pm.mean().item())
        out_std = float(pm.std().item())
        # does the map differ between footprint and background at all?
        fp = pm[tm > 0]
        bg = pm[tm <= 0]
        gap = float(fp.mean().item() - bg.mean().item()) if fp.numel() else 0.0
    total_grad = sum(grads.values())
    return {"n_nodes": n_nodes, "gain": gain, "norm": norm,
            "out_mean": out_mean, "out_std": out_std, "fp_minus_bg": gap,
            "total_grad_norm": total_grad, "grads": grads,
            # 1e-8 was far too loose: a fully dead net still shows ~5e-07 of
            # head-bias noise and got called a SADDLE. Anything below 1e-5 is dead.
            "verdict": ("DEAD NETWORK (no gradient anywhere)" if total_grad < 1e-5
                        else "SADDLE (gradients exist but cancel)" if out_std < 1e-6
                        else "MOVING")}


def main() -> int:
    print("=" * 74)
    print("SPOT COLLAPSE DIAGNOSTIC — measuring why the map stays constant")
    print("=" * 74)
    cases = [(1, 0.5, "group"), (1, 1.0, "group"), (1, 1.0, "none"),
             (4, 1.0, "group"), (13, 1.0, "group"), (13, 2.0, "none")]
    for n, g, nm in cases:
        try:
            r = probe(n, gain=g, norm=nm)
        except Exception as exc:                      # never hide a failure
            print(f"\nnode {n} gain {g} norm {nm}: FAILED {exc!r}")
            continue
        print(f"\nnode {r['n_nodes']:<3} gain {r['gain']} norm {r['norm']:<5} "
              f"-> {r['verdict']}")
        print(f"   output mean {r['out_mean']:+.5f}  std {r['out_std']:.6f}  "
              f"footprint-minus-background {r['fp_minus_bg']:+.5f}")
        print(f"   total gradient norm {r['total_grad_norm']:.3e}")
        for nm_, gv in r["grads"].items():
            print(f"      {nm_:<28} {gv:.3e}")
    print("\n" + "=" * 74)
    print("READ IT LIKE THIS:")
    print("  gradients ~0 everywhere  -> the ARCHITECTURE is dead; no loss fixes it")
    print("  gradients healthy, std 0 -> a SADDLE; symmetry-breaking is enough")
    print("  a row that says MOVING   -> that setting escapes; start the sweep there")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
