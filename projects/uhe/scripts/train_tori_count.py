from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from uhe.config import default_config
from uhe.tori_count import train_tori_count_multi_run


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Train the TORI-count meta-network from completed sweep results.")
    parser.add_argument("--sweep-root", default=str(Path(__file__).resolve().parents[1] / "runs" / "tori_sweep"))
    parser.add_argument("--output", default=str(Path(__file__).resolve().parents[1] / "runs" / "tori_count"))
    args = parser.parse_args()

    cfg = default_config()
    best = train_tori_count_multi_run(cfg, Path(args.sweep_root), Path(args.output))
    print("[tori-count] best tested result:")
    print(best)


if __name__ == "__main__":
    main()
