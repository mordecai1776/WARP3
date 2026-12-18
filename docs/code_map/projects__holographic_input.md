# `projects/holographic_input`

22 files of code (5,904 lines), 1 test files (8 lines). Made by `bench/code_map.py` from each file's own header.

> holographic_input — HDC input encoding research rig for the APEX project.

## Code

### `projects/holographic_input/run.py` (145 lines)

Top-level launcher for the Holographic Input test rig. Bootstraps both src/ directories onto sys.path so holographic_input and adaptive_layers are importable without installation, then dispatches to the GUI by default or to CLI subcommands when arguments are provided.

- **Used by:** (user — top-level entry point)
- **Uses:** holographic_input.cli, holographic_input.desktop_gui
- **User intention:** Running `python run.py` bare opens the desktop GUI — the expected behaviour when double-clicking the file or launching from a terminal without arguments. CLI subcommands (download, train, summarize) remain available for scripting.

### `projects/holographic_input/src/holographic_input/__init__.py` (21 lines)

Package initialiser for holographic_input. Exposes the version string and a brief docstring that identifies the package's purpose in APEX.

- **Used by:** (importers of the holographic_input package)
- **Uses:** (nothing — package root)
- **User intention:** Allows `import holographic_input` to resolve cleanly and provides a single canonical version string used by tooling and introspection.

### `projects/holographic_input/src/holographic_input/__main__.py` (20 lines)

Entry point for `python -m holographic_input`. Delegates immediately to the Typer CLI app so all commands are available via the module invocation form.

- **Used by:** (Python's -m flag: `python -m holographic_input`)
- **Uses:** holographic_input.cli
- **User intention:** Lets Andrew run `python -m holographic_input train --config ...` without installing the console script, useful during development before pip install.

### `projects/holographic_input/src/holographic_input/analysis.py` (613 lines)

Hyperparameter analysis and trial management for the holographic input project. Mirrors the sibling adaptive-layers-attention analysis.py with two additions: (1) holographic-specific search dimensions (holo_dim, encoder_mode, num_patches, patch_size, attention_hidden), and (2) holographic config injection into sampled ExperimentConfigs. The rest of the infrastructure (KDE sampling, temperature fields, coverage, profile management) is identical to the sibling project.

- **Used by:** cli.py
- **Uses:** config.py, data.py, utils.py
- **User intention:** Allows Andrew to run systematic sweeps over holographic encoder parameters (dim, num_patches, patch_size) alongside standard hyperparameters, producing a coverage map that identifies which encoder configurations work best with which adaptive graph settings.

### `projects/holographic_input/src/holographic_input/attention.py` (109 lines)

Implements PatchAttention -- the trainable budget allocator for the holographic pipeline. Takes a scalar feature per sequence position and outputs sigmoid+normalize attention weights over all N positions. Sigmoid allows sparse, focused attention regardless of N -- unlike softmax which collapses to near-uniform ~1/N weights when N is large (e.g. 3072 for CIFAR-10 or millions for other modalities).

- **Used by:** pipeline.py
- **Uses:** (none)
- **User intention:** The attention network is the only part of the holographic pipeline with trainable parameters. It learns which positions in the flat byte sequence carry the most discriminative information and allocates representational budget accordingly. The binary-first pipeline passes a scalar mean value per sequence position as the feature -- simple, differentiable, modality-agnostic.

### `projects/holographic_input/src/holographic_input/baseline.py` (80 lines)

Implements BaselinePipeline — a thin wrapper around ResidualFeatureExtractor from the adaptive-layers-attention package. Provides the standard torchvision preprocessing baseline: conv stages → global avg pool → flat feature vector. Exposes the same interface as HolographicPipeline so model.py can swap between them without any other changes.

- **Used by:** model.py
- **Uses:** (none — imports from adaptive_layers.model)
- **User intention:** The baseline pipeline is the control condition in Andrew's experiment. It uses the same feature extractor that the adaptive layers project uses, so any accuracy difference between holographic and baseline modes is attributable solely to the input encoding, not to the downstream model or training loop.

### `projects/holographic_input/src/holographic_input/binding.py` (48 lines)

Implements bind — the HDC binding operation. Element-wise multiplication of two bipolar (±1) tensors produces a third bipolar tensor that jointly encodes both inputs. For bipolar vectors, multiplication is both invertible (the inverse is the same as the original — multiply again to unbind) and distributive over superposition.

- **Used by:** encoder.py
- **Uses:** (none)
- **User intention:** Binding associates a byte value's base vector with its positional encoding, producing a single vector that encodes "byte value X at position P". Without binding, position and value information would exist independently and superpose incoherently — binding is what makes the holographic representation structured.

### `projects/holographic_input/src/holographic_input/cli.py` (465 lines)

Typer CLI for the holographic input project. Commands: train, sweep-attention, download-dataset, summarize-runs, write-default-config, gui.

- **Used by:** run.py, __main__.py
- **Uses:** config.py, data.py, trainer.py, reports.py, analysis.py, desktop_gui.py
- **User intention:** The train command ALWAYS runs both conditions (baseline then holographic) in one invocation via run_paired_experiment. This is the core purpose of the project: comparing the two encoders under identical conditions. sweep-attention runs all permutations of holographic attention hyperparameters (dim x attention_hidden x attention_dropout) as paired experiments, producing a ranked table of results so every combination is measured across the board.

### `projects/holographic_input/src/holographic_input/codebook.py` (112 lines)

Implements the Codebook class — the atom of the holographic encoding system. At construction, generates 256 fixed bipolar (±1) vectors of dimension `dim` using a seeded RNG. Provides two lookup modes: lookup() for integer indices (kept for compatibility) and lookup_continuous() for smooth interpolated access over continuous float values in [0, 1] — the preferred smooth-mode path.

- **Used by:** encoder.py
- **Uses:** (none)
- **User intention:** The smooth lookup is the core of the "no hard buckets" principle. A pixel value of 0.503 does not snap to bin 128; it returns a vector that is 53% codebook[128] and 47% codebook[129], giving a continuously-varying representation that changes as a smooth gradient with pixel intensity.

### `projects/holographic_input/src/holographic_input/config.py` (418 lines)

All experiment configuration dataclasses for the holographic input project. Mirrors the sibling adaptive-layers-attention config.py exactly, adding one new dataclass (HolographicConfig) and integrating it into ExperimentConfig. All TOML loading, merging, saving, and validation logic is included here.

- **Used by:** trainer.py, model.py, pipeline.py, cli.py, analysis.py, reports.py
- **Uses:** (none — stdlib only)
- **User intention:** Provides a single source of truth for all experiment parameters. The extra HolographicConfig section lets Andrew switch between holographic and baseline modes and tune the HDC encoder from the TOML file without touching code.

### `projects/holographic_input/src/holographic_input/data.py` (54 lines)

Data loading for the holographic input project. Delegates entirely to the adaptive-layers-attention data module — the holographic pipeline receives the same standard float [0,1] image tensors as the baseline. The byte conversion that feeds the HDC encoder happens inside HolographicPipeline.forward(), not here. Both modes share identical data loading and augmentation pipelines.

- **Used by:** trainer.py, cli.py
- **Uses:** (none — delegates entirely to adaptive_layers.data)
- **User intention:** Keeps data loading identical between holographic and baseline experiments so that data loading is never a confound. Andrew can drop in any dataset that the sibling project supports (CIFAR-10/100, MNIST, FashionMNIST, SVHN, TinyImageNet) without any extra work.

### `projects/holographic_input/src/holographic_input/data_guard.py` (293 lines)

Preflight data availability guard for co-training and single-dataset runs. Checks each dataset in co_datasets (or the primary dataset) before training begins, attempts auto-download for any that are missing and downloadable, and returns a resolved list of datasets that are confirmed present. If a dataset is missing and cannot be downloaded, it is removed from the active list with a clear logged reason rather than crashing mid-training. The trainer proceeds with whatever datasets are actually available.

- **Used by:** trainer.py, cli.py
- **Uses:** data.py (re-exports from adaptive_layers.data)
- **User intention:** CLEAN: all data lives under the single `root` path configured in data.toml. The guard verifies this and never allows scattered data locations. Nothing is downloaded to a temp directory or left in a partial state -- a failed download is cleaned up and reported, not silently half-present. ADAPTIVE: no hard requirement that all listed datasets are present. The design handles missing datasets by trying to fetch them, then by removing them from the active set.

### `projects/holographic_input/src/holographic_input/desktop_gui.py` (1,403 lines)

PySide6 desktop GUI for the holographic input test rig. Three tabs: Controls (dataset status + train launcher + process log), Runs (table of all completed and running experiments with encoder-mode colour coding), and Graphs (per-run accuracy/loss curves plus a holographic vs baseline overlay chart for direct comparison). Mirrors the sibling adaptive-layers-attention desktop_gui.py in structure and style.

- **Used by:** cli.py, run.py
- **Uses:** config.py, data.py, reports.py
- **User intention:** Andrew runs training experiments from the GUI without dropping to the CLI. The central design concern is the encoder comparison: holographic and baseline runs are colour-coded throughout, and the Graphs tab can overlay their accuracy curves on a shared axis so the capacity difference is immediately visible. The GUI launches training as a subprocess so the UI stays responsive and the process log streams in live.

### `projects/holographic_input/src/holographic_input/encoder.py` (164 lines)

Implements HolographicEncoder -- a stateless nn.Module that maps a continuous float sequence (values in [0, 1]) to a single holographic vector of dimension `dim`. Uses smooth operations throughout: interpolated codebook lookup, sinusoidal position encoding, bind, and weighted superposition. No hard discretization exists anywhere in the forward pass.

- **Used by:** pipeline.py
- **Uses:** codebook.py, permutation.py, binding.py, superposition.py encode_positions: exposes the pre-superposition (batch, seq_len, dim) bound vectors so pipeline.py can accumulate them in compute_chunk_size steps without materializing the full (batch, N, dim) tensor. The mathematical result is identical to forward() over all N at once -- compute_chunk_size is invisible in the output.
- **User intention:** Binary-first, modality-agnostic encoder. A flat sequence of scalar float values is all that is required -- no 2D spatial assumptions, no channel structure. All operations are smooth and continuous functions of the input: no integer casts, no hard bucket boundaries, no discrete roll amounts.

### `projects/holographic_input/src/holographic_input/flops.py` (99 lines)

Forward FLOP estimation for the holographic input model. Mirrors the sibling project's flops.py exactly — hooks on nn.Conv2d and nn.Linear accumulate MACs during a single dummy forward pass. Holographic encoding FLOP counting is approximate: the HDC operations (index lookup, cyclic shift, element-wise multiply, superposition) are not standard matmuls and are not counted by the Linear/Conv hooks. The reported FLOPs undercount the holographic pipeline cost.

- **Used by:** trainer.py
- **Uses:** (none — stdlib + torch)
- **User intention:** Gives the trainer a per-sample FLOP estimate for logging and efficiency metrics. The undercount for holographic mode is a known limitation documented here so Andrew can interpret efficiency comparisons with the correct context.

### `projects/holographic_input/src/holographic_input/model.py` (171 lines)

Builds the complete model for either holographic or baseline mode by assembling the chosen input pipeline with PopUpGraphModel (or FullCoreBlockModel) from the adaptive-layers-attention package. The stem swap — replacing model.features with the chosen pipeline and rebuilding model.level_zero to match — is the core operation that connects the two projects.

- **Used by:** trainer.py, analysis.py
- **Uses:** pipeline.py, baseline.py, config.py
- **User intention:** Lets Andrew run holographic vs baseline experiments by changing one TOML flag (holographic.enabled) while keeping the entire downstream adaptive graph model, training loop, and analysis system identical. The stem-swap pattern ensures PopUpGraphModel's internal architecture is not altered — only its input source.

### `projects/holographic_input/src/holographic_input/permutation.py` (99 lines)

Implements sinusoidal_position_encode — the smooth HDC positional encoding operation. Replaces the former cyclic_shift (torch.roll by integer steps) with a continuously-varying sinusoidal encoding that is a smooth function of position index, allowing fractional positions and producing no hard permutation boundaries.

- **Used by:** encoder.py
- **Uses:** (none)
- **User intention:** Position encoding is what makes the holographic system sensitive to byte order within a patch. The previous cyclic_shift quantized each position to an integer roll amount — a hard step function that violated the smooth principle. The sinusoidal encoding is a continuous function: position 3.7 is a smooth blend of the encoding at 3 and 4, and moving a position by epsilon changes the encoding by epsilon * gradient with no discontinuities.

### `projects/holographic_input/src/holographic_input/pipeline.py` (188 lines)

Implements HolographicPipeline — the drop-in replacement for ResidualFeatureExtractor. Accepts any input tensor of any shape, flattens it to a 1D sequence of scalar float values in [0, 1], and produces a single holographic feature vector per batch item via learned attention-weighted superposition. This is a binary-first, modality-agnostic design. The pipeline makes no assumptions about spatial structure, channels, or 2D layout. Any input — image, audio, text embeddings, raw bytes — is treated as a flat sequence of float scalars. The HDC encoder represents each scalar's identity (via codebook lookup) and its position in the sequence (via sinusoidal encoding), then attention allocates representational budget across all N positions. Smoothness: the entire forward pass is a continuous function of the input.

- **Used by:** model.py
- **Uses:** codebook.py, encoder.py, attention.py
- **User intention:** Every operation from raw input to final holographic vector must be smooth — no hard bucket assignments, no integer rounding boundaries, no step functions. The pipeline must work with any data of any size, like the tori system. compute_chunk_size is a MEMORY-MANAGEMENT parameter only — it controls how many positions are accumulated per kernel without affecting the output.

### `projects/holographic_input/src/holographic_input/reports.py` (259 lines)

Run artifact management and reporting for the holographic input project. Mirrors the sibling adaptive-layers-attention reports.py with one addition: the encoder mode (holographic vs baseline) and holographic vector dimension are included in the run summary header for easy identification in reports.

- **Used by:** trainer.py, cli.py, analysis.py
- **Uses:** config.py, utils.py
- **User intention:** Every training run writes its encoder mode into the report header so Andrew can immediately see which condition produced which result when reviewing run directories. The run structure (paths, metrics, events, checkpoints) is identical to the sibling project for tooling compatibility.

### `projects/holographic_input/src/holographic_input/superposition.py` (81 lines)

Implements superpose and normalize — the HDC aggregation operations. Superpose combines multiple holographic vectors into one of the same dimensionality via weighted sum followed by L2 normalization. normalize is the shared L2-norm utility used throughout the HDC pipeline to maintain vector magnitude stability.

- **Used by:** encoder.py, pipeline.py
- **Uses:** (none)
- **User intention:** Superposition is what makes HDC holographic: all N input vectors contribute to the output simultaneously, and the representation can be queried for any of them with a cosine similarity operation. Weighting by attention budget means the most informative patches dominate the representation — this is the bridge between the HDC math and the learned attention mechanism.

### `projects/holographic_input/src/holographic_input/trainer.py` (964 lines)

Full training loop for holographic input experiments. Mirrors the sibling adaptive-layers-attention trainer.py exactly with two changes: (1) uses build_holographic_model / build_holographic_multi_head_model instead of build_model / build_multi_head_model, and (2) logs encoder_mode and holo_dim into the run config snapshot and summary so reports can identify the condition.

- **Used by:** cli.py
- **Uses:** config.py, data.py, model.py, reports.py, utils.py, flops.py
- **User intention:** Provides the identical training infrastructure (early stopping, adaptive controller, warm starts, best-model restoration, test evaluation) that the sibling project uses, ensuring that any accuracy difference between holographic and baseline modes is attributable solely to the encoder, not to training dynamics.

### `projects/holographic_input/src/holographic_input/utils.py` (98 lines)

Shared utilities for the holographic input project. Mirrors the sibling adaptive-layers-attention utils.py exactly with one change: datetime.UTC is imported via the timezone.utc alias for Python 3.10 compatibility.

- **Used by:** trainer.py, reports.py, analysis.py
- **Uses:** (none — stdlib only)
- **User intention:** Provides the small set of helpers (JSONL I/O, directory creation, timestamps, parameter counting, device resolution, seeding) that training infrastructure modules depend on. Keeping these in one place means changes propagate cleanly.

## Tests

- `projects/holographic_input/_retired_phantom_tests/test_001.py` - 
