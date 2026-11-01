# Path: APEX/MiniAPEX/run_train.py
# Used by: GUI Start button + CLI. Launches MiniAPEX training.
#   Usage (from APEX/MiniAPEX):
#     set PYTHONPATH=src;..\UHE\src;..\Adaptive layers by attention\src
#     python run_train.py [config.toml] [epochs]
import sys
from pathlib import Path


def main() -> None:
    from uhe.config import load_config, default_config
    from miniapex.trainer import train
    args = sys.argv[1:]
    cfg_path = Path(args[0]) if args and args[0].endswith(".toml") else Path("../UHE/configs/default.toml")
    epochs = int(next((a for a in args if a.isdigit()), 50))
    config = load_config(cfg_path) if cfg_path.exists() else default_config()
    print(f"[miniapex] config={cfg_path if cfg_path.exists() else 'default'} epochs={epochs}")
    train(config, Path("runs"), epochs=epochs)


if __name__ == "__main__":
    main()
