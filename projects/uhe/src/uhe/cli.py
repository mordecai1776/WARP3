# Path: APEX/UHE/src/uhe/cli.py
#
# Used by: __main__.py
# Uses:    config.py, trainer.py, trainer_alternating.py, sweep_tori.py,
#          data/generators/image.py, data/modalities.py, gui.py
#
# Description:
#   Typer CLI for the UHE project.
#   Commands: train, sweep-tori, check-data, write-default-config, gui
#
# User intention:
#   train:               Run a full UHE (holographic) training run from a TOML.
#   sweep-tori:          Run the tori encoder sweep — alternating tori/holo
#                        training across all num_tori values in config.tori_sweep.
#   check-data:          Verify the data generators produce valid BinaryFrames.
#   write-default-config: Write a starter config to disk.
#   gui:                 Launch the PySide6 live training viewer.

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


@app.command("train")
def train_command(
    config: Path = typer.Option(..., exists=True, readable=True, help="Path to a TOML config."),
) -> None:
    """Train the Universal Holographic Encoder from a config file."""
    from uhe.config import load_config
    from uhe.trainer import train

    cfg = load_config(config)
    console.print(
        f"[bold]UHE Training[/bold]  experiment=[bold]{cfg.experiment_name}[/bold]"
        f"  encoder_dim={cfg.encoder.dim}"
        f"  max_content={cfg.decoder.max_content_size}"
        f"  epochs={cfg.train.epochs}"
        f"  device={cfg.device}"
    )
    result = train(cfg)
    console.print(
        f"\n[bold green]Done.[/bold green]"
        f"  best_val_content_pct={result.summary['best_val_content_pct']*100:.1f}%"
        f"  (epoch {result.summary['best_epoch']})"
        f"  run_dir=[bold]{result.run_dir}[/bold]"
    )


@app.command("sweep-tori")
def sweep_tori_command(
    config: Path = typer.Option(..., exists=True, readable=True, help="Path to a TOML config."),
    num_tori: str = typer.Option(
        "",
        help="Comma-separated num_tori override, e.g. '4,8,16'. "
             "Overrides config.tori_sweep.num_tori_values if provided.",
    ),
    epochs: int = typer.Option(0, help="Epochs per config pair. 0 = use config value."),
) -> None:
    """Sweep tori encoder configurations against the holographic baseline.

    For each num_tori value, trains a ToriUHEModel and a UHEModel (holographic)
    in alternating epochs so learning curves are directly comparable.
    Results are written to config.tori_sweep.output_root.
    """
    from dataclasses import replace
    from uhe.config import load_config
    from uhe.sweep_tori import run_tori_sweep

    cfg = load_config(config)

    # Apply CLI overrides.
    sweep_overrides: dict = {}
    if num_tori.strip():
        parsed = [int(x.strip()) for x in num_tori.split(",") if x.strip()]
        sweep_overrides["num_tori_values"] = parsed
    if epochs > 0:
        sweep_overrides["total_epochs"] = epochs
    if sweep_overrides:
        from dataclasses import replace as _replace
        cfg = _replace(cfg, tori_sweep=_replace(cfg.tori_sweep, **sweep_overrides))

    console.print(
        f"[bold]Tori Sweep[/bold]  "
        f"configs={cfg.tori_sweep.num_tori_values}  "
        f"epochs={cfg.tori_sweep.total_epochs}  "
        f"dim={cfg.encoder.dim}"
    )

    results = run_tori_sweep(cfg)

    best = max(results, key=lambda r: r.best_tori_val_content_pct)
    console.print(
        f"\n[bold green]Sweep complete.[/bold green]  "
        f"Best: num_tori={best.num_tori}  "
        f"val={best.best_tori_val_content_pct*100:.1f}%"
    )


@app.command("check-data")
def check_data_command(
    n: int = typer.Option(100, help="Number of frames to generate per generator type."),
    min_size: int = typer.Option(8, help="Minimum image dimension."),
    max_size: int = typer.Option(64, help="Maximum image dimension."),
) -> None:
    """Generate sample frames from each image generator and verify them.

    Checks that all generators produce valid BinaryFrames with:
      - raw_binary values in [0, 1]
      - content_tensor correctly populated
      - metadata_tensor padded to MAX_METADATA
    """
    import torch
    from uhe.data.generators.real_image import (
        HighResolutionGlobalImageGenerator,
        RealFeatureMapGenerator,
        RealImageGenerator,
    )
    from uhe.data.modalities import MAX_METADATA

    generators = [
        ("FeatureMap bytes", RealFeatureMapGenerator(seed=1)),
        ("Image bytes",      RealImageGenerator(seed=2)),
        ("Highres bytes",    HighResolutionGlobalImageGenerator(seed=3, max_content_size=max_size * max_size * 4)),
    ]

    table = Table(title=f"Data generator check ({n} frames each)", show_lines=True)
    table.add_column("Generator")
    table.add_column("Min N", justify="right")
    table.add_column("Max N", justify="right")
    table.add_column("Mean N", justify="right")
    table.add_column("Values OK")
    table.add_column("Meta shape OK")
    table.add_column("Issues")

    for name, gen in generators:
        frames = [f for f in (gen.generate() for _ in range(n)) if f is not None]
        if not frames:
            table.add_row(name, "-", "-", "-", "[red]NO[/red]", "[red]NO[/red]", "no source files")
            continue
        lens = [len(f.content_tensor) for f in frames]
        values_ok = all(
            float(f.raw_binary.min()) >= 0.0 and float(f.raw_binary.max()) <= 1.0
            for f in frames
        )
        meta_ok = all(len(f.metadata_tensor) == MAX_METADATA for f in frames)
        issues = []
        if not values_ok:
            issues.append("out-of-range values")
        if not meta_ok:
            issues.append(f"metadata shape != {MAX_METADATA}")
        table.add_row(
            name,
            str(min(lens)),
            str(max(lens)),
            f"{sum(lens)/len(lens):.0f}",
            "[green]YES[/green]" if values_ok else "[red]NO[/red]",
            "[green]YES[/green]" if meta_ok else "[red]NO[/red]",
            ", ".join(issues) if issues else "[green]none[/green]",
        )

    console.print(table)


@app.command("write-default-config")
def write_default_config_command(
    output: Path = typer.Option(Path("configs/default.toml"), help="Output path."),
) -> None:
    """Write a default UHE config TOML to disk."""
    from uhe.config import default_config, save_config
    cfg = default_config()
    save_config(cfg, output)
    console.print(f"Default config written to [bold]{output}[/bold]")


@app.command("gui")
def gui_command() -> None:
    """Launch the PySide6 live training viewer.

    Opens a window where you can select a config, start/stop training,
    and watch input vs reconstruction pairs arrive in real time.
    Requires PySide6: pip install PySide6
    """
    try:
        from uhe.gui import run_gui
    except ImportError as exc:
        console.print(f"[red]Cannot import GUI: {exc}[/red]")
        console.print("Install PySide6:  pip install PySide6")
        raise typer.Exit(1)
    run_gui()


if __name__ == "__main__":
    app()
