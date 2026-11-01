# Path: APEX/Holographic Input/run.py
#
# Used by: (user — top-level entry point)
# Uses:    holographic_input.cli, holographic_input.desktop_gui
#
# Description:
#   Top-level launcher for the Holographic Input test rig. Bootstraps both
#   src/ directories onto sys.path so holographic_input and adaptive_layers
#   are importable without installation, then dispatches to the GUI by default
#   or to CLI subcommands when arguments are provided.
#
# User intention:
#   Running `python run.py` bare opens the desktop GUI — the expected behaviour
#   when double-clicking the file or launching from a terminal without arguments.
#   CLI subcommands (download, train, summarize) remain available for scripting.

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PROJECT_ROOT / "src"


def _bootstrap_project() -> None:
    # Ensure both src/ directories are on the path so holographic_input and
    # adaptive_layers are importable without installation.
    # Intention: running `python run.py` bare (without pip install -e .) must
    # work against the sibling project's venv. The holographic input package
    # depends on adaptive_layers, which lives in the sibling project's src/.
    for src in (SRC_ROOT, PROJECT_ROOT.parent / "Adaptive layers by attention" / "src"):
        path_str = str(src)
        if path_str not in sys.path:
            sys.path.insert(0, path_str)
    try:
        os.chdir(PROJECT_ROOT)
    except OSError:
        pass


_bootstrap_project()


def _base_env() -> dict[str, str]:
    # Propagate PYTHONPATH so subprocess invocations also find both src/ dirs.
    env = os.environ.copy()
    sibling_src = str(PROJECT_ROOT.parent / "Adaptive layers by attention" / "src")
    extra = os.pathsep.join([str(SRC_ROOT), sibling_src])
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = extra if not existing else extra + os.pathsep + existing
    return env


def _run_subprocess(args: list[str]) -> int:
    # Run a CLI subcommand in a fresh subprocess, inheriting the patched env.
    completed = subprocess.run(args, cwd=PROJECT_ROOT, env=_base_env(), check=False)
    return int(completed.returncode)


def download_dataset(dataset: str, root: str) -> int:
    # Delegate dataset download to the CLI download-dataset command.
    return _run_subprocess([
        sys.executable, "-m", "holographic_input.cli",
        "download-dataset", "--dataset", dataset, "--root", root,
    ])


def train(config: str) -> int:
    # Delegate training to the CLI train command with the given config file.
    return _run_subprocess([
        sys.executable, "-m", "holographic_input.cli",
        "train", "--config", config,
    ])


def summarize_runs(root: str) -> int:
    # Print a table of completed runs from the given run directory.
    return _run_subprocess([
        sys.executable, "-m", "holographic_input.cli",
        "summarize-runs", "--root", root,
    ])


def launch_gui() -> None:
    # Launch the PySide6 desktop GUI in-process.
    # Intention: `python run.py` bare is the quick desktop shortcut — no
    # installation required, just src/ on the path via _bootstrap_project().
    from holographic_input.desktop_gui import main as _gui_main  # noqa: PLC0415
    _gui_main()


def build_parser() -> argparse.ArgumentParser:
    # Build the argument parser — one subcommand per operation.
    parser = argparse.ArgumentParser(
        description="Top-level launcher for the Holographic Input test rig."
    )
    subparsers = parser.add_subparsers(dest="command")

    download_parser = subparsers.add_parser("download", help="Download a dataset.")
    download_parser.add_argument("--dataset", default="cifar10", help="Dataset name.")
    download_parser.add_argument("--root", default="data", help="Dataset root directory.")

    train_parser = subparsers.add_parser("train", help="Run training from a TOML config.")
    train_parser.add_argument(
        "--config",
        default="configs/holographic_cifar10.toml",
        help="Path to the experiment config.",
    )

    summarize_parser = subparsers.add_parser("summarize", help="Summarize completed runs.")
    summarize_parser.add_argument("--root", default="runs", help="Run directory root.")

    subparsers.add_parser("gui", help="Open the desktop GUI.")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "download":
        return download_dataset(args.dataset, args.root)
    if args.command == "train":
        return train(args.config)
    if args.command == "summarize":
        return summarize_runs(args.root)
    if args.command == "gui":
        launch_gui()
        return 0

    # Default: no subcommand given — open the GUI.
    # Intention: running `python run.py` bare (double-click or bare terminal call)
    # opens the window directly. --help still shows the command list.
    launch_gui()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
