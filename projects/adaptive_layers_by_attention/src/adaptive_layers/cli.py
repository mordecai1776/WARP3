from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.table import Table
import typer

from adaptive_layers.config import default_config, load_config, save_config
from adaptive_layers.data import download_dataset
from adaptive_layers.reports import scan_run_summaries
from adaptive_layers.trainer import train_experiment

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


@app.command()
def write_default_config(
    output: Path = typer.Option(
        Path("configs/default.toml"),
        help="Where to write a fresh default config.",
    ),
) -> None:
    save_config(default_config(), output)
    console.print(f"Default config written to [bold]{output}[/bold]")


@app.command("download-dataset")
def download_dataset_command(
    dataset: str = typer.Option(..., help="Dataset name, for example cifar10."),
    root: Path = typer.Option(Path("data"), help="Download root."),
) -> None:
    spec = download_dataset(dataset, root)
    console.print(
        f"Downloaded [bold]{spec.name}[/bold] into [bold]{root}[/bold] "
        f"with {spec.num_classes} classes."
    )


@app.command("train")
def train_command(
    config: Path = typer.Option(..., exists=True, readable=True, help="Path to a TOML config file."),
) -> None:
    experiment_config = load_config(config)
    result = train_experiment(experiment_config)

    summary_table = Table(title="Training Summary")
    summary_table.add_column("Metric")
    summary_table.add_column("Value")
    for key in [
        "dataset",
        "best_epoch",
        "best_val_accuracy",
        "test_accuracy",
        "parameter_count",
        "forward_flops_per_sample",
        "run_seconds",
    ]:
        summary_table.add_row(key, str(result.summary[key]))
    console.print(summary_table)
    console.print(f"Artifacts saved under [bold]{result.paths.run_dir}[/bold]")


@app.command()
def summarize_runs(
    root: Path = typer.Option(Path("runs"), help="Run directory to summarize."),
) -> None:
    summaries = scan_run_summaries(root)
    if not summaries:
        console.print(f"No run summaries found under [bold]{root}[/bold]")
        return

    table = Table(title=f"Runs in {root}")
    table.add_column("Run")
    table.add_column("Experiment")
    table.add_column("Dataset")
    table.add_column("Best Val Acc")
    table.add_column("Test Acc")
    table.add_column("Params")
    for summary in summaries:
        table.add_row(
            summary["run_name"],
            summary["experiment_name"],
            summary["dataset"],
            f"{summary['best_val_accuracy']:.4f}",
            f"{summary['test_accuracy']:.4f}",
            str(summary["parameter_count"]),
        )
    console.print(table)


if __name__ == "__main__":
    app()
