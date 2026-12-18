# Path: APEX/UHE/run.py
#
# Used by: (top-level entry point — run directly or via GUI subprocess)
# Uses:    src/uhe/gui.py, src/uhe/trainer.py, src/uhe/config.py,
#          configs/default.toml
#
# Description:
#   Primary entry point for UHE. Opens the GUI by default. The GUI launches
#   training as a headless subprocess through the meta-selected TORI path.
#
# Usage:
#   python run.py                              # open GUI
#   python run.py --gui                        # open GUI
#   python run.py --headless configs/my.toml   # internal GUI subprocess training
#   python run.py --headless train.epochs=50   # internal GUI subprocess override
#
# User intention:
#   CLEAN: old timestamped run directories are deleted entirely at each sweep
#     launch — they are artifacts of the old Standard-mode trainer and are not
#     needed. The sweep models live in runs/tori_sweep/ and are never touched.
#   ADAPTIVE: the sweep explores all num_tori values automatically; the design
#     finds the best count so the user never has to set it.

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

# Ensure the package src/ is importable when run directly.
_HERE = Path(__file__).parent.resolve()
sys.path.insert(0, str(_HERE / "src"))

# Adaptive layers is a sibling local project — add its src/ so
# 'from adaptive_layers.adaptive import ...' works without a pip install.
_ADAPTIVE = _HERE.parent / "adaptive_layers_by_attention" / "src"
if _ADAPTIVE.exists() and str(_ADAPTIVE) not in sys.path:
    sys.path.insert(0, str(_ADAPTIVE))


def _apply_kv_overrides(cfg, kv_overrides: list[str]) -> None:
    """Apply KEY=VALUE or SECTION.KEY=VALUE overrides to a config object.

    Intention: lets the GUI pass arbitrary overrides without needing to know
    the config schema — any two-level dotted path is supported.
    """
    for kv in kv_overrides:
        path_str, val_str = kv.split("=", 1)
        keys = path_str.strip().split(".")
        try:
            val: object = int(val_str)
        except ValueError:
            try:
                val = float(val_str)
            except ValueError:
                val = (
                    val_str.lower() == "true"
                    if val_str.lower() in ("true", "false")
                    else val_str
                )
        if len(keys) == 1:
            setattr(cfg, keys[0], val)
        elif len(keys) == 2:
            sub = getattr(cfg, keys[0])
            (object.__setattr__(sub, keys[1], val)
             if hasattr(sub, "__slots__") else setattr(sub, keys[1], val))
        print(f"[run] override: {'.'.join(keys)} = {val!r}", flush=True)


def _clean_old_runs(runs_root: Path) -> None:
    """Delete old timestamped run directories entirely.

    These are artifacts of the old Standard-mode trainer (20YYMMDDTHHMMSS-*).
    They are not part of the sweep and their checkpoints are from the wrong
    model architecture, so there is nothing worth keeping.

    The tori_sweep/ directory is NEVER touched — it holds the sweep model
    checkpoints and metrics that make resume-across-restarts work.

    Intention:
      CLEAN  -- old timestamped dirs accumulate GB of data and belong to a
                trainer mode that no longer exists. Deleting them entirely on
                every sweep launch keeps the runs/ directory unambiguous.
      SMOOTH -- the sweep models in tori_sweep/ are untouched, so training
                is continuous across GUI restarts.
    """
    import shutil

    if not runs_root.exists():
        return

    removed = 0
    for run_dir in sorted(runs_root.iterdir()):
        # Only remove timestamped dirs — skip tori_sweep/ entirely.
        # Timestamped dirs look like: 20260527T212121-uhe-binary-v1
        if not run_dir.is_dir() or run_dir.name == "tori_sweep":
            continue
        # Also skip anything that doesn't start with a digit (safety guard).
        if not run_dir.name[0].isdigit():
            continue
        try:
            shutil.rmtree(run_dir)
            removed += 1
            print(f"[run] removed old run: {run_dir.name}", flush=True)
        except OSError as e:
            print(f"[run] could not remove {run_dir.name}: {e}", flush=True)

    # Also remove stray root-level checkpoints (best_checkpoint.pt etc.)
    for pt in runs_root.glob("*.pt"):
        try:
            pt.unlink()
            removed += 1
            print(f"[run] removed stray checkpoint: {pt.name}", flush=True)
        except OSError:
            pass

    if removed:
        print(f"[run] cleaned {removed} old items from {runs_root}", flush=True)


def _clear_resume_state() -> None:
    """Preserve saved model state so every new training launch resumes it."""
    print("[run] preserving existing training state for checkpoint resume", flush=True)


def _run_headless(args: list[str]) -> None:
    """Route to standard trainer or alternating trainer based on flags.

    Flags:
      --sweep-tori   Run meta-selected TORI-count training.

    All other args are KEY=VALUE overrides or a path to a .toml config.
    Intention: ADAPTIVE — the caller (GUI or CLI) picks the mode; this
    function stays neutral and just routes to the right trainer.
    """
    from uhe.config import load_config, default_config

    # Extract mode flags before the generic arg parser sees them.
    # Headless meta-selected TORI training is the default path.
    fresh = "--fresh" in args
    args = [a for a in args if a not in ("--sweep-tori", "--fresh")]

    default_toml = _HERE / "configs" / "default.toml"
    config_path = default_toml
    kv_overrides: list[str] = []

    for arg in args:
        if "=" in arg:
            kv_overrides.append(arg)
        elif Path(arg).suffix == ".toml":
            config_path = Path(arg)

    cfg = load_config(config_path) if config_path.exists() else default_config()
    _apply_kv_overrides(cfg, kv_overrides)

    if fresh:
        _clear_resume_state()
    _run_alternating(cfg)


def _run_alternating(cfg) -> None:
    """Run the full tori sweep — all num_tori values in config.tori_sweep.num_tori_values.

    Deletes old timestamped run dirs before starting, then runs the sweep.
    The sweep writes to runs/tori_sweep/<tori_NNNN>/ using absolute paths so
    it always lands in APEX/UHE/runs/tori_sweep/ regardless of CWD.

    Intention: CLEAN — old run dirs are gone before the sweep touches anything.
    ADAPTIVE — sweep explores every num_tori value; best is identified by
    design, not user input. SMOOTH — tori_sweep/ checkpoints survive restarts.
    """
    from uhe.sweep_tori import run_tori_sweep

    # Delete old timestamped run directories entirely.
    _clean_old_runs(_HERE / "runs")

    # Resolve output_root to an absolute path anchored at _HERE so the sweep
    # always writes to APEX/UHE/runs/tori_sweep/ regardless of process CWD.
    # Intention: CLEAN — without this, a relative output_root resolves against
    # wherever QProcess inherited its CWD, creating runs in the wrong place.
    sweep_root = _HERE / "runs" / "tori_sweep"
    cfg.tori_sweep.output_root = str(sweep_root)

    print(
        "[run] TORI training mode=meta-selected-count"
        "  fixed_count_walk=OFF"
        f"  controller_steps={cfg.tori_sweep.total_epochs}"
        f"  output={sweep_root}",
        flush=True,
    )
    run_tori_sweep(cfg)
    print("[run] Tori sweep complete.", flush=True)


def main() -> None:
    args = sys.argv[1:]
    if not args or "--gui" in args:
        from uhe.gui import run_gui
        run_gui()
        return
    if "--headless" not in args:
        print("[run] Opening GUI. Use --headless only for the GUI training subprocess.", flush=True)
        from uhe.gui import run_gui
        run_gui()
        return
    if os.environ.get("UHE_GUI_SUBPROCESS") != "1":
        raise SystemExit("[run] Refusing terminal training. Open the GUI and use Start Training.")
    _run_headless([a for a in args if a != "--headless"])


if __name__ == "__main__":
    main()
