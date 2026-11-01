# Adaptive Layers by Attention

> A research rig for **attention-driven, reserve-capacity adaptive neural networks** on image classification tasks.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/downloads/)
[![PyTorch 2.3+](https://img.shields.io/badge/PyTorch-2.3%2B-ee4c2c)](https://pytorch.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

## Overview

This project experiments with a neural network that organises its hidden capacity as a **global node bank** rather than a fixed stack of layers. Nodes are grouped by co-firing patterns detected from attention statistics during training. Each group maintains one or more **dead (reserve) nodes** that remain dormant until pressure from the group's signal exceeds a threshold. When pressure persists after waking a dead node, the group's **anchor node** is pushed upward into a new representational level, with connectivity restricted to its source groups only.

The goal is to find out whether this form of online width-and-depth growth — driven by co-firing attention rather than hand-designed rules — learns better representations with fewer committed parameters than a static baseline of the same capacity.

## Mechanism

```
Node bank
│
├─ Level 0 (always active)
│    ├─ Group A  ─── co-firing nodes + dead reserve
│    └─ Group B  ─── co-firing nodes + shared dead reserve
│
└─ Level 1 (created under pressure)
     └─ Anchor node ← pushed from Group A
          └─ connects only to Group A source nodes
```

The signal system computes per-group **push** (usage, saturation, novelty, error) and **pull** (redundancy, underuse, growth penalty) each epoch using exponential moving averages. Net pressure drives three actions:

| Net pressure | Action |
|---|---|
| High — dead node available | Wake the dead node |
| High — no dead node free | Push anchor to next level |
| Low (persistent) | Retire weakest node back to dead pool |

Adding nodes grows progressively more expensive using a power-law growth penalty, so early growth is cheap and later growth is self-limiting.

## Differences from Prior Work

[RESEARCH_CONTEXT.md](RESEARCH_CONTEXT.md) contains a full literature review. The key gap: prior adaptive networks add or remove capacity based on loss gradients or fixed schedules. This system uses a **floor neuron (dead node) whose own activation level acts as the grow signal**, and applies the same controller to both width and depth simultaneously rather than treating them as separate concerns.

## Requirements

- Python 3.11+
- PyTorch 2.3+ (CUDA GPU recommended; tested on RTX 5060 with CUDA 13.1)
- PySide6 6.8+ (desktop GUI)
- See `pyproject.toml` for the full dependency list

## Quick Start

```powershell
# Create and activate the virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install the project (editable, with dev tools)
pip install -e .[dev]

# Download CIFAR-10
python run.py download --dataset cifar10

# Train the adaptive model
python run.py train --config configs/group_graph_cifar10.toml

# Train the static baseline for comparison
python run.py train --config configs/baseline_cifar10.toml

# Launch the desktop GUI
python run.py
```

## Running Analysis

The desktop GUI includes a built-in **analysis mode** that runs a coverage-driven hyperparameter search across both model families. It:

- samples hyperparameters using a KDE-based sampler that repels already-explored regions
- warm-starts trials from the best prior checkpoint of the same model family
- stops automatically when every parameter bucket has been sampled at least once

Start the GUI with `python run.py` and create an analysis profile from the **Analysis** tab.

## Command Reference

```powershell
python run.py                                              # open GUI (default)
python run.py dashboard                                    # open GUI explicitly
python run.py download --dataset cifar10                   # download a dataset
python run.py train --config configs/group_graph_cifar10.toml  # train from config
python run.py summarize --root runs                        # summarise all runs
```

Supported dataset names: `cifar10`, `cifar100`, `mnist`, `fashionmnist`, `svhn`.

## Supported Datasets

| Dataset | Classes | Image size | Notes |
|---|---|---|---|
| CIFAR-10 | 10 | 32 × 32 | Default |
| CIFAR-100 | 100 | 32 × 32 | |
| MNIST | 10 | 32 × 32 | Padded, 1-channel |
| Fashion-MNIST | 10 | 32 × 32 | Padded, 1-channel |
| SVHN | 10 | 32 × 32 | |

## Project Layout

```
configs/                       Experiment configurations (TOML)
src/adaptive_layers/
  adaptive.py                  Adaptive controller (static baseline + group-graph)
  analysis.py                  Coverage-driven hyperparameter analysis system
  automation.py                Pluggable grouping / signal / edit / validation policies
  cli.py                       Command-line interface
  config.py                    Configuration dataclasses and TOML loader
  data.py                      Dataset loaders and transforms
  desktop_gui.py               PySide6 desktop application
  flops.py                     Forward FLOPs estimator
  group_graph.py               Node bank, group state, and graph logic
  model.py                     Model builder (adaptive + static baseline)
  reports.py                   Run paths, JSONL logging, report generation
  trainer.py                   Training loop with early stopping and weight transfer
  utils.py                     Shared utilities
run.py                         Top-level launcher
```

## Outputs

Each training run creates a timestamped directory under `runs/` containing:

| File | Content |
|---|---|
| `config.toml` | Full resolved config for reproducibility |
| `metrics.jsonl` | Per-epoch metrics (loss, accuracy, FLOPs, adaptive state) |
| `progress.jsonl` | Intra-epoch batch progress |
| `events.jsonl` | Structured event log (checkpoints, edits, early stop) |
| `summary.json` | Final summary payload |
| `report.md` | Human-readable run report |
| `checkpoints/best.pt` | Best checkpoint by validation accuracy |

## Research Documents

| Document | Purpose |
|---|---|
| [`ADAPTATION_STRATEGY.md`](ADAPTATION_STRATEGY.md) | System design: groups, signals, levels, and growth rules |
| [`PROJECT_REQUIREMENTS.md`](PROJECT_REQUIREMENTS.md) | Behavioural requirements for the model and experiment rig |
| [`RESEARCH_CONTEXT.md`](RESEARCH_CONTEXT.md) | Literature review and novelty assessment |

## Notes

- FLOPs are rough forward-pass estimates from convolution and linear layers only.
- On Windows, keep `num_workers = 0` in configs if dataloader workers cause issues.
- `amp = true` uses float16 AMP on CUDA. Disable if you see NaN losses on smaller models.
- Early stopping patience scales with the epoch budget so short runs are not stopped prematurely.

## VS Code Setup

Recommended extensions are listed in `.vscode/extensions.json`. Tasks for environment setup and training are in `.vscode/tasks.json`.

## License

MIT — see [LICENSE](LICENSE).
