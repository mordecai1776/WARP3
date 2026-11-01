# Path: APEX/Holographic Input/src/holographic_input/cli.py
#
# Used by: run.py, __main__.py
# Uses:    config.py, data.py, trainer.py, reports.py, analysis.py, desktop_gui.py
#
# Description:
#   Typer CLI for the holographic input project. Commands: train, sweep-attention,
#   download-dataset, summarize-runs, write-default-config, gui.
#
# User intention:
#   The train command ALWAYS runs both conditions (baseline then holographic) in one
#   invocation via run_paired_experiment. This is the core purpose of the project:
#   comparing the two encoders under identical conditions.
#
#   sweep-attention runs all permutations of holographic attention hyperparameters
#   (dim x attention_hidden x attention_dropout) as paired experiments, producing a
#   ranked table of results so every combination is measured across the board.
#   Each cell in the grid is one paired run (baseline + holographic); the table sorts
#   by delta (holographic - baseline) so the best configs rise to the top.

from __future__ import annotations

import itertools
import json
from dataclasses import replace
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from holographic_input.config import HolographicConfig, default_config, load_config, save_config
from holographic_input.data import DATASETS, download_dataset
from holographic_input.data_guard import check_all_known_datasets, resolve_co_datasets
from holographic_input.reports import scan_run_summaries
from holographic_input.trainer import run_paired_experiment, train_experiment

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


@app.command()
def write_default_config(
    output: Path = typer.Option(
        Path("configs/default.toml"),
        help="Where to write a fresh default config.",
    ),
) -> None:
    """Write a default experiment config to disk as a TOML file."""
    save_config(default_config(), output)
    console.print(f"Default config written to [bold]{output}[/bold]")


@app.command("download-dataset")
def download_dataset_command(
    dataset: str = typer.Option(..., help="Dataset name, for example cifar10."),
    root: Path = typer.Option(Path("data"), help="Download root."),
) -> None:
    """Download a dataset to the local data directory."""
    spec = download_dataset(dataset, root)
    console.print(
        f"Downloaded [bold]{spec.name}[/bold] into [bold]{root}[/bold] "
        f"with {spec.num_classes} classes."
    )


@app.command("train")
def train_command(
    config: Path = typer.Option(..., exists=True, readable=True, help="Path to a TOML config file."),
    paired: bool = typer.Option(
        True,
        "--paired/--no-paired",
        help="Run baseline then holographic paired comparison. If False, runs only the configured mode.",
    ),
) -> None:
    """Run training from a TOML config.

    By default, runs a paired comparison (baseline then holographic).
    If --no-paired is passed, runs only the single mode configured in the TOML file.
    """
    experiment_config = load_config(config)

    def _summary_table(result, title: str) -> None:
        encoder_mode = result.summary.get("encoder_mode", "unknown")
        holo_dim = result.summary.get("holo_dim", 0)
        encoder_label = (
            f"holographic (dim={holo_dim})" if encoder_mode == "holographic" else encoder_mode
        )
        table = Table(title=title)
        table.add_column("Metric")
        table.add_column("Value")
        table.add_row("encoder_mode", encoder_label)
        for key in [
            "dataset",
            "best_epoch",
            "best_val_accuracy",
            "test_accuracy",
            "parameter_count",
            "forward_flops_per_sample",
            "run_seconds",
        ]:
            table.add_row(key, str(result.summary.get(key, "?")))
        console.print(table)
        console.print(f"Artifacts: [bold]{result.paths.run_dir}[/bold]")

    if paired:
        baseline_result, holo_result = run_paired_experiment(experiment_config)
        _summary_table(baseline_result, "Baseline -- Training Summary")
        _summary_table(holo_result, "Holographic -- Training Summary")

        b_acc = baseline_result.summary.get("best_val_accuracy", 0.0)
        h_acc = holo_result.summary.get("best_val_accuracy", 0.0)
        delta = h_acc - b_acc
        sign = "+" if delta >= 0 else ""
        console.print(
            f"\n[bold]delta holographic - baseline:[/bold] {sign}{delta * 100:.2f} pp"
            f"  ({b_acc * 100:.2f}% -> {h_acc * 100:.2f}%)"
        )
    else:
        result = train_experiment(experiment_config)
        _summary_table(result, "Training Summary")


@app.command("sweep-attention")
def sweep_attention_command(
    config: Path = typer.Option(
        ..., exists=True, readable=True, help="Base TOML config — shared hyperparameters."
    ),
    dims: list[int] = typer.Option(
        [512, 1024, 2048],
        help="Holographic vector dimensions to sweep (--dims 512 --dims 1024 --dims 2048).",
    ),
    hidden: list[int] = typer.Option(
        [32, 64, 128],
        help="Attention MLP hidden dimensions to sweep.",
    ),
    dropout: list[float] = typer.Option(
        [0.0, 0.1, 0.2],
        help="Attention dropout rates to sweep.",
    ),
    epochs: int = typer.Option(
        0,
        help="Override epochs per run (0 = use config value). Use a small number (e.g. 10) for fast sweeps.",
    ),
    results_file: Path = typer.Option(
        Path("sweep_results.jsonl"),
        help="Where to append per-run JSONL results for later analysis.",
    ),
) -> None:
    """Sweep all permutations of holographic attention hyperparameters.

    Generates every combination of (dim x attention_hidden x attention_dropout)
    and runs a full paired experiment (baseline + holographic) for each. Results
    are printed as a ranked table sorted by delta (holographic - baseline) and
    appended to a JSONL file for offline analysis.

    Intention: produces a complete cross-board measurement of the attention
    mechanism so no configuration is left untested. The sweep is the primary
    tool for understanding which attention capacity (dim, hidden) and regularization
    (dropout) settings produce the largest holographic advantage over baseline.

    Example:
        holographic-input sweep-attention --config configs/holographic_cifar10.toml
            --dims 512 --dims 1024 --dims 2048
            --hidden 32 --hidden 64 --hidden 128
            --dropout 0.0 --dropout 0.1 --dropout 0.2
            --epochs 10
    """
    base_config = load_config(config)

    # Apply epochs override if requested.
    # Intention: sweep runs are typically shorter than full training runs.
    # The base config's epochs are used when --epochs 0 (default) to respect the TOML.
    if epochs > 0:
        base_config = replace(base_config, train=replace(base_config.train, epochs=epochs))

    # Generate the full permutation grid via itertools.product.
    # Intention: every combination is tested -- no exclusions, no sampling.
    # The grid is ordered (dim, hidden, dropout) so results are easy to read.
    permutations = list(itertools.product(sorted(dims), sorted(hidden), sorted(dropout)))
    total = len(permutations)

    console.print(
        f"\n[bold]Attention sweep[/bold]: {total} permutations"
        f" ({len(dims)} dims x {len(hidden)} hidden x {len(dropout)} dropout)"
        f" x 2 encoders = [bold]{total * 2}[/bold] total runs\n"
    )

    # Accumulate results across all permutations for the final ranked table.
    # Each entry: (dim, hidden, dropout, baseline_acc, holo_acc, delta)
    sweep_results: list[dict] = []

    results_file.parent.mkdir(parents=True, exist_ok=True)

    for idx, (dim, attn_hidden, attn_dropout) in enumerate(permutations, 1):
        label = f"dim={dim} hidden={attn_hidden} dropout={attn_dropout:.2f}"
        console.rule(f"[{idx}/{total}] {label}")

        # Build the per-permutation config by overriding only the holographic params.
        # All other hyperparameters (LR, epochs, graph topology, seed) remain fixed
        # from the base config, ensuring the only variable is the attention config.
        # Intention: identical conditions across all permutations -- the delta is
        # entirely attributable to the attention hyperparameters being varied.
        holo_cfg = HolographicConfig(
            enabled=True,  # overridden inside run_paired_experiment anyway
            dim=dim,
            codebook_seed=base_config.holographic.codebook_seed,
            attention_hidden=attn_hidden,
            attention_dropout=attn_dropout,
            compute_chunk_size=base_config.holographic.compute_chunk_size,
        )
        perm_config = replace(base_config, holographic=holo_cfg)

        try:
            baseline_result, holo_result = run_paired_experiment(perm_config)

            b_acc = float(baseline_result.summary.get("best_val_accuracy", 0.0))
            h_acc = float(holo_result.summary.get("best_val_accuracy", 0.0))
            b_test = float(baseline_result.summary.get("test_accuracy", 0.0))
            h_test = float(holo_result.summary.get("test_accuracy", 0.0))
            delta = h_acc - b_acc
            sign = "+" if delta >= 0 else ""
            console.print(
                f"  baseline={b_acc * 100:.2f}%  holographic={h_acc * 100:.2f}%"
                f"  delta={sign}{delta * 100:.2f} pp"
            )

            row = {
                "dim": dim,
                "attention_hidden": attn_hidden,
                "attention_dropout": attn_dropout,
                "baseline_val_acc": b_acc,
                "holo_val_acc": h_acc,
                "baseline_test_acc": b_test,
                "holo_test_acc": h_test,
                "delta_val_pp": delta * 100.0,
                "baseline_run_dir": str(baseline_result.paths.run_dir),
                "holo_run_dir": str(holo_result.paths.run_dir),
            }
            sweep_results.append(row)

            # Append to JSONL incrementally -- results are saved after each run so
            # a crash mid-sweep does not lose completed data.
            with open(results_file, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")

        except Exception as exc:  # noqa: BLE001
            console.print(f"  [red]FAILED[/red]: {exc}")
            sweep_results.append({
                "dim": dim,
                "attention_hidden": attn_hidden,
                "attention_dropout": attn_dropout,
                "error": str(exc),
            })

    if not sweep_results:
        console.print("[red]No results collected.[/red]")
        return

    # Build the ranked results table.
    # Sort by delta descending: best holographic advantage at the top.
    # Failed runs appear at the bottom (missing delta_val_pp key).
    successful = [r for r in sweep_results if "delta_val_pp" in r]
    failed = [r for r in sweep_results if "delta_val_pp" not in r]
    successful.sort(key=lambda r: r["delta_val_pp"], reverse=True)

    table = Table(
        title=f"Attention Sweep Results -- {total} permutations (sorted by delta)",
        show_lines=True,
    )
    table.add_column("Rank", justify="right", style="dim")
    table.add_column("dim", justify="right")
    table.add_column("attn_hidden", justify="right")
    table.add_column("dropout", justify="right")
    table.add_column("baseline val%", justify="right")
    table.add_column("holo val%", justify="right")
    table.add_column("delta (pp)", justify="right")
    table.add_column("baseline test%", justify="right")
    table.add_column("holo test%", justify="right")

    for rank, row in enumerate(successful, 1):
        delta_pp = row["delta_val_pp"]
        delta_str = f"+{delta_pp:.2f}" if delta_pp >= 0 else f"{delta_pp:.2f}"
        # Color code: green for positive delta, red for negative.
        delta_style = "green" if delta_pp >= 0 else "red"
        table.add_row(
            str(rank),
            str(row["dim"]),
            str(row["attention_hidden"]),
            f"{row['attention_dropout']:.2f}",
            f"{row['baseline_val_acc'] * 100:.2f}",
            f"{row['holo_val_acc'] * 100:.2f}",
            f"[{delta_style}]{delta_str}[/{delta_style}]",
            f"{row['baseline_test_acc'] * 100:.2f}",
            f"{row['holo_test_acc'] * 100:.2f}",
        )

    for row in failed:
        table.add_row(
            "--",
            str(row.get("dim", "?")),
            str(row.get("attention_hidden", "?")),
            str(row.get("attention_dropout", "?")),
            "--", "--",
            "[red]FAILED[/red]",
            "--", "--",
        )

    console.print(table)
    console.print(f"\nResults appended to: [bold]{results_file}[/bold]")

    # Print headline summary: best config and overall holographic win-rate.
    if successful:
        best = successful[0]
        win_count = sum(1 for r in successful if r["delta_val_pp"] > 0)
        console.print(
            f"\n[bold]Best config:[/bold]"
            f" dim={best['dim']} hidden={best['attention_hidden']}"
            f" dropout={best['attention_dropout']:.2f}"
            f" -> delta={best['delta_val_pp']:+.2f} pp"
        )
        console.print(
            f"[bold]Holographic wins:[/bold] {win_count}/{len(successful)}"
            f" permutations ({win_count / len(successful) * 100:.0f}%)"
        )


@app.command("check-datasets")
def check_datasets_command(
    root: Path = typer.Option(Path("data"), help="Data root to scan."),
) -> None:
    """Show availability of every known dataset in the data root (no downloads).

    Intention (CLEAN): gives a full picture of what is and is not present so the
    user can decide what to download before starting a training run. No data is
    fetched or modified -- purely a preflight inspection with zero side effects.
    """
    entries = check_all_known_datasets(root)
    table = Table(title=f"Dataset availability in {root}", show_lines=True)
    table.add_column("Dataset", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Resolution")
    table.add_column("Notes")
    for entry in entries:
        status_str = "[green]PRESENT[/green]" if entry.available else "[red]MISSING[/red]"
        table.add_row(entry.name, status_str, entry.resolution, entry.message)
    present = sum(1 for e in entries if e.available)
    console.print(table)
    console.print(
        f"\n{present}/{len(entries)} datasets present under [bold]{root}[/bold]. "
        "Run [bold]holographic-input download-datasets[/bold] to fetch missing ones."
    )



@app.command("download-datasets")
def download_datasets_command(
    root: Path = typer.Option(Path("data"), help="Data root to download into."),
    datasets: list[str] = typer.Option(
        [],
        help=(
            "Specific dataset names to download. "
            "If omitted, all auto-downloadable datasets are attempted."
        ),
    ),
) -> None:
    """Download missing datasets to the data root.

    Attempts auto-download for every dataset that supports it (cifar10, cifar100,
    mnist, fashionmnist, svhn). Datasets that require manual placement (tinyimagenet)
    are noted but skipped. Already-present datasets are left untouched.

    Intention (CLEAN/ADAPTIVE): the data root is the single source of truth for all
    datasets. This command ensures every auto-downloadable dataset can be made present
    without manual intervention, so training can start immediately.

    Example:
        holographic-input download-datasets  # download everything auto-downloadable
        holographic-input download-datasets --datasets cifar10 --datasets mnist
    """
    targets = list(datasets) if datasets else sorted(DATASETS)
    console.print(
        f"\nChecking [bold]{len(targets)}[/bold] dataset(s) under [bold]{root}[/bold]...\n"
    )

    # min_datasets=0 so we never raise -- the report table shows what succeeded.
    # Intention: the download command is advisory and non-crashing. It prints a
    # full status table regardless of how many datasets succeed or fail.
    report = resolve_co_datasets(
        co_datasets=targets,
        root=root,
        auto_download=True,
        min_datasets=0,
    )

    table = Table(title=f"Download results for {root}", show_lines=True)
    table.add_column("Dataset", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Resolution")
    table.add_column("Notes")
    for entry in report.entries:
        status_str = "[green]OK[/green]" if entry.available else "[red]FAILED[/red]"
        table.add_row(entry.name, status_str, entry.resolution, entry.message)
    console.print(table)

    present = sum(1 for e in report.entries if e.available)
    downloaded = sum(1 for e in report.entries if e.resolution == "downloaded")
    failed = sum(1 for e in report.entries if not e.available)
    console.print(
        f"\n[bold]Summary:[/bold] {present}/{len(targets)} available  "
        f"({downloaded} newly downloaded, {failed} unavailable)"
    )
    if failed:
        console.print(
            "Unavailable datasets either require manual placement or encountered a "
            "download error. See notes above for details."
        )


@app.command("summarize-runs")
def summarize_runs(
    root: Path = typer.Option(Path("runs"), help="Run directory to summarize."),
) -> None:
    """Print a summary table of all completed and running experiments."""
    summaries = scan_run_summaries(root)
    if not summaries:
        console.print(f"No run summaries found under [bold]{root}[/bold]")
        return

    table = Table(title=f"Runs in {root}")
    table.add_column("Run")
    table.add_column("Experiment")
    table.add_column("Encoder")
    table.add_column("Dataset")
    table.add_column("Best Val Acc")
    table.add_column("Test Acc")
    table.add_column("Params")
    for summary in summaries:
        encoder_mode = summary.get("encoder_mode", "?")
        holo_dim = summary.get("holo_dim", 0)
        encoder_label = encoder_mode
        if encoder_mode == "holographic" and holo_dim:
            encoder_label = f"holo-{holo_dim}"
        table.add_row(
            summary["run_name"],
            summary["experiment_name"],
            encoder_label,
            summary["dataset"],
            f"{summary['best_val_accuracy']:.4f}",
            f"{summary['test_accuracy']:.4f}",
            str(summary["parameter_count"]),
        )
    console.print(table)


@app.command("gui")
def gui_command() -> None:
    """Open the PySide6 desktop GUI for the holographic input test rig."""
    from holographic_input.desktop_gui import main as _gui_main  # noqa: PLC0415
    _gui_main()


if __name__ == "__main__":
    app()
