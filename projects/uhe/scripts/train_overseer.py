from __future__ import annotations

import argparse
from pathlib import Path

from uhe.config import load_config
from uhe.overseer import train_overseer_multi_run


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(Path(__file__).resolve().parents[1] / "configs" / "default.toml"))
    parser.add_argument("--sweep-root", default=str(Path(__file__).resolve().parents[1] / "runs" / "tori_sweep"))
    parser.add_argument("--output", default=str(Path(__file__).resolve().parents[1] / "runs" / "overseer"))
    args = parser.parse_args()

    cfg = load_config(args.config)
    best = train_overseer_multi_run(cfg, Path(args.sweep_root), Path(args.output))
    print("[overseer] best tested result:")
    print(best)


if __name__ == "__main__":
    main()
