# Path: APEX/UHE/run_twonet.py
#
# Used by: user (launch the new two-network holo/tori test)
# Uses:    uhe.config, uhe.twonet.trainer
#
# Description: launch the new holo-vs-tori writer/reader trainer. Loads the TOML
#   config if present (else default), then trains holo + tori and logs a PSNR
#   comparison to runs/twonet/compare.jsonl.
#
#   Usage:
#     cd UHE
#     set PYTHONPATH=src;..\Adaptive layers by attention\src   (Windows: $env:PYTHONPATH=...)
#     python run_twonet.py [path\to\config.toml] [epochs]

import sys
from pathlib import Path


def main() -> None:
    from uhe.config import load_config, default_config
    from uhe.twonet.trainer import train

    args = [a for a in sys.argv[1:]]
    cfg_path = Path(args[0]) if args and args[0].endswith(".toml") else Path("configs/default.toml")
    epochs = int(next((a for a in args if a.isdigit()), 50))
    config = load_config(cfg_path) if cfg_path.exists() else default_config()
    run_dir = Path("runs/twonet")
    print(f"[twonet] config={cfg_path if cfg_path.exists() else 'default'} epochs={epochs} run_dir={run_dir}")
    train(config, run_dir, epochs=epochs)


if __name__ == "__main__":
    main()
