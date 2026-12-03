# WARP3/projects/adaptive_layers_by_attention/run.py
# Pathway   : WARP3/projects/adaptive_layers_by_attention/run.py
# Used by   :
# Uses      :
# Description: Top-level launcher for the Adaptive Layers test rig, bridging CLI args to modular execution.
# User intention: To bootstrap the environment once at import, then delegate specific tasks to subprocesses.

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

# Public names kept from the previous attempt
PROJECT_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PROJECT_ROOT / "src"


def _bootstrap_project() -> None:
    """
    Prepends the source root to sys.path and changes the current working directory
    to the project root to ensure relative imports resolve correctly.
    Intention: Initialize the runtime environment for the module.
    """
    src_path = str(SRC_ROOT)
    if src_path not in sys.path:
        sys.path.insert(0, src_path)
    try:
        os.chdir(PROJECT_ROOT)
    except OSError:
        pass


def _base_env() -> dict[str, str]:
    """
    Constructs a copy of the environment variables, ensuring PYTHONPATH includes
    the source root for any subprocesses spawned by this module.
    Intention: Provide a consistent environment for spawned processes.
    """
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(SRC_ROOT) if not existing else str(SRC_ROOT) + os.pathsep + existing
    return env


def _run_subprocess(args: list[str]) -> int:
    """
    Executes a subprocess with the project root as the working directory and
    the custom environment prepared by _base_env.
    Intention: Delegate heavy lifting to external CLI modules.
    """
    completed = subprocess.run(args, cwd=PROJECT_ROOT, env=_base_env(), check=False)
    return int(completed.returncode)


def launch_desktop_gui() -> int:
    """
    Imports and runs the main function from the desktop GUI module.
    Intention: Launch the interactive user interface component.
    """
    from adaptive_layers.desktop_gui import main as gui_main

    return int(gui_main())


def download_dataset(dataset: str, root: str) -> int:
    """
    Runs the CLI module to download a specific dataset into a root directory.
    Intention: Fetch external data assets into the project structure.
    """
    return _run_subprocess(
        [
            sys.executable,
            "-m",
            "adaptive_layers.cli",
            "download-dataset",
            "--dataset",
            dataset,
            "--root",
            root,
        ]
    )


def train(config: str) -> int:
    """
    Runs the CLI module to train a model using a specific TOML config file.
    Intention: Execute the core learning loop via the CLI entry point.
    """
    return _run_subprocess(
        [
            sys.executable,
            "-m",
            "adaptive_layers.cli",
            "train",
            "--config",
            config,
        ]
    )


def summarize_runs(root: str) -> int:
    """
    Runs the CLI module to summarize completed runs within a specific root directory.
    Intention: Inspect and report on the state of previous experiments.
    """
    return _run_subprocess(
        [
            sys.executable,
            "-m",
            "adaptive_layers.cli",
            "summarize-runs",
            "--root",
            root,
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    """
    Constructs the argument parser with subcommands for dashboard, download,
    train, summarize, and analyze.
    Intention: Define the CLI interface structure for the launcher.
    """
    parser = argparse.ArgumentParser(
        description="Top-level launcher for the Adaptive Layers test rig."
    )
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("dashboard", help="Launch the desktop GUI.")

    download_parser = subparsers.add_parser("download", help="Download a dataset.")
    download_parser.add_argument("--dataset", default="cifar10", help="Dataset name.")
    download_parser.add_argument("--root", default="data", help="Dataset root directory.")

    train_parser = subparsers.add_parser("train", help="Run training from a TOML config.")
    train_parser.add_argument(
        "--config",
        default="configs/group_graph_cifar10.toml",
        help="Path to the experiment config.",
    )

    summarize_parser = subparsers.add_parser("summarize", help="Summarize completed runs.")
    summarize_parser.add_argument("--root", default="runs", help="Run directory root.")

    analyze_parser = subparsers.add_parser(
        "analyze", help="Run the analysis profile headlessly (no GUI)."
    )
    analyze_parser.add_argument("--profile", default="all-analysis-v2", help="Profile name to run.")
    return parser


def main() -> int:
    """
    The entry point that builds the parser, parses arguments, and dispatches
    to the appropriate helper function based on the command string.
    Intention: Act as the central router for CLI commands.
    """
    parser = build_parser()
    args = parser.parse_args()

    if args.command in (None, "dashboard"):
        return launch_desktop_gui()
    if args.command == "download":
        return download_dataset(args.dataset, args.root)
    if args.command == "train":
        return train(args.config)
    if args.command == "summarize":
        return summarize_runs(args.root)
    if args.command == "analyze":
        from adaptive_layers.analysis import run_headless

        return run_headless(PROJECT_ROOT, args.profile)

    # Fallback error if a command slips through
    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    # The real work happens here, calling main which handles the logic
    sys.exit(main())
