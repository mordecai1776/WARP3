# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/run.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/run.py
#  Used by   : a single-detector run (debugging / inspection).
#  Uses      : spot/{config,train}; (stdlib) argparse, json.
#  Description:
#    One detector, one truth — for inspecting a single braid. The full
#    experiment runs through spot.battery / RUN_SPOT.bat.
# ============================================================================
from __future__ import annotations

import argparse
import json
from pathlib import Path

from spot.config import SpotConfig
from spot.train import train


def main() -> int:
    ap = argparse.ArgumentParser(prog="spot.run")
    ap.add_argument("--truth", required=True)
    ap.add_argument("--label", default="truth")
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--n-nodes", type=int, default=1)
    ap.add_argument("--lr", type=float, default=0.01)
    ap.add_argument("--batch-size", type=int, default=1)
    ap.add_argument("--nonvoid-pool", default=None)
    args = ap.parse_args()
    cfg = SpotConfig(label=args.label, n_nodes=args.n_nodes, lr=args.lr,
                     batch_size=args.batch_size)
    out = Path(__file__).resolve().parent.parent / "runs" / cfg.sha256()[:12]
    row = train(cfg, args.truth, out, steps=args.steps,
                nonvoid_pool_dir=args.nonvoid_pool)
    print(json.dumps({"run_dir": str(out), "final": row}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
