# `projects/uhe`

43 files of code (10,160 lines), 4 test files (917 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/uhe/run.py` (215 lines)

Primary entry point for UHE. Opens the GUI by default. The GUI launches training as a headless subprocess through the meta-selected TORI path. Usage: python run.py                              # open GUI python run.py --gui                        # open GUI python run.py --headless configs/my.toml   # internal GUI subprocess training python run.py --headless train.epochs=50   # internal GUI subprocess override

- **Used by:** (top-level entry point — run directly or via GUI subprocess)
- **Uses:** src/uhe/gui.py, src/uhe/trainer.py, src/uhe/config.py, configs/default.toml
- **User intention:** CLEAN: old timestamped run directories are deleted entirely at each sweep launch — they are artifacts of the old Standard-mode trainer and are not needed. The sweep models live in runs/tori_sweep/ and are never touched. ADAPTIVE: the sweep explores all num_tori values automatically; the design finds the best count so the user never has to set it.

### `projects/uhe/run_twonet.py` (34 lines)

launch the new holo-vs-tori writer/reader trainer. Loads the TOML config if present (else default), then trains holo + tori and logs a PSNR comparison to runs/twonet/compare.jsonl. Usage: cd UHE set PYTHONPATH=src;..\Adaptive layers by attention\src   (Windows: $env:PYTHONPATH=...) python run_twonet.py [path\to\config.toml] [epochs]

- **Used by:** user (launch the new two-network holo/tori test)
- **Uses:** uhe.config, uhe.twonet.trainer

### `projects/uhe/scripts/train_overseer.py` (25 lines)

_(no description in its header)_


### `projects/uhe/scripts/train_tori_count.py` (28 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/__init__.py` (16 lines)

Package root for the Universal Holographic Encoder.

- **Used by:** all uhe modules
- **Uses:** (nothing)
- **User intention:** The UHE encodes any input modality to a fixed-size holographic vector and decodes it back to the original binary representation. It is trained in isolation here and later plugged into the Holographic Input project at the node level.

### `projects/uhe/src/uhe/__main__.py` (4 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/cli.py` (201 lines)

Typer CLI for the UHE project. Commands: train, sweep-tori, check-data, write-default-config, gui

- **Used by:** __main__.py
- **Uses:** config.py, trainer.py, trainer_alternating.py, sweep_tori.py, data/generators/image.py, data/modalities.py, gui.py
- **User intention:** train:               Run a full UHE (holographic) training run from a TOML. sweep-tori:          Run the tori encoder sweep — alternating tori/holo training across all num_tori values in config.tori_sweep. check-data:          Verify the data generators produce valid BinaryFrames. write-default-config: Write a starter config to disk. gui:                 Launch the PySide6 live training viewer.

### `projects/uhe/src/uhe/config.py` (483 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/decoder/__init__.py` (1 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/decoder/head.py` (119 lines)

Decoder output head. Takes the PopUpGraph feature vector and projects it to three separate prediction targets: - Modality logits  (for cross-entropy loss -- pass/fail) - Metadata values  (for MSE loss -- continuous [0, 1] probabilities) - Content values   (for MSE loss -- pixel reconstruction accuracy)

- **Used by:** uhe/model.py
- **Uses:** uhe/config.py, data/modalities.py
- **User intention:** CLEAN: three separate heads from the backbone feature vector. Each head owns exactly one output type. No entanglement. SMOOTH: both metadata and content outputs use sigmoid to stay in [0, 1] without hard clipping. MSE loss over sigmoid outputs is AMP-safe and treats all fields as continuous values -- no binary assumption. ADAPTIVE: head sizes and structure come entirely from config. num_modalities, max_metadata_size, max_content_size control capacity.

### `projects/uhe/src/uhe/encoder/__init__.py` (1 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/encoder/attention.py` (33 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/encoder/pipeline.py` (139 lines)

Universal holographic encoder pipeline. Takes any input binary tensor, flattens it to a 1-D scalar sequence, attends over it, encodes each position as an HDC vector, and accumulates a single holographic memory vector via weighted superposition.

- **Used by:** uhe/model.py
- **Uses:** encoder/attention.py, primitives/codebook.py, primitives/position.py, primitives/binding.py, primitives/superposition.py, uhe/config.py
- **User intention:** UNIVERSAL: the encoder makes no assumptions about input shape, modality, or size. Any float tensor is flattened to (batch, N) and processed identically. The only parameter is the holographic dimension D. SMOOTH: the chunked accumulation is mathematically identical to processing all N positions at once. The chunk_size is a VRAM knob, not a semantic boundary. The output is the same for any chunk_size >= 1. CLEAN: the encoder produces exactly one unit-norm vector of dimension D per sample.

### `projects/uhe/src/uhe/encoder/tori_encoding.py` (339 lines)

Core tori encoding primitives. Each "torus" in this system is a circle (T¹) that maps a scalar value x ∈ [0, 1] to a 2D point (cos θ, sin θ) via a learned frequency f: θ = 2π · f · x. The "pole" is the reference point at x=0: (cos 0, sin 0) = (1, 0). It simultaneously serves as the input anchor — x is measured as angular displacement from the pole — and as the origin of the encoding space. Nearby values produce nearby points on the circle; the periodicity wraps smoothly so the encoding is continuous everywhere in [0, 1]. PopUpMetaNetwork is the single, unified meta model of the TORI system. It uses the same PopUpGraphModel core as the main adaptive-layers network and owns THREE decisions, which together are the TORI substitute for holo's attention: 1. attention  — per-position scores (which positions matter). 2.

- **Used by:** encoder/tori_pipeline.py
- **Uses:** adaptive_layers.config, adaptive_layers.model, uhe.overseer (+ torch)
- **User intention:** SMOOTH: the mapping x → (cos 2πfx, sin 2πfx) is infinitely differentiable. Nearby inputs produce nearby encodings. No discrete bins or thresholds. The active count is likewise a smooth, differentiable value masked with a sigmoid ramp — never a hard integer cutoff. ADAPTIVE: PopUpMetaNetwork learns attention scores, frequency offsets AND how many tori to use from the data via gradient descent.

### `projects/uhe/src/uhe/encoder/tori_pipeline.py` (164 lines)

Tori encoder pipeline. Encodes any input tensor to a fixed-size unit-norm vector using a PopUpGraph meta-network plus learned sinusoidal circle encodings (tori), rather than the HDC codebook used by the holographic encoder. Pipeline steps: 1. Flatten input to (batch, N) and clamp to [0, 1]. 2. Compute PopUpGraph meta weights: (batch, N). 3. For each chunk of N positions: a. Compute the current tori frequencies from the PopUpGraph meta-net. b. Encode each scalar value onto all tori: (batch, chunk, num_tori*2). c. Project to the output dimension: (batch, chunk, dim). d. Accumulate attention-weighted sum into the holographic memory. 4. L2-normalise the accumulated vector.

- **Used by:** model.py (ToriUHEModel)
- **Uses:** encoder/attention.py, encoder/tori_encoding.py, uhe/config.py
- **User intention:** SMOOTH: the sinusoidal encoding is infinitely differentiable. The linear projection and attention weights are also smooth. No discrete bins. ADAPTIVE: PopUpMetaNetwork learns which positions matter and which frequency set best captures the structure of the training data. CLEAN: ToriEncoder has the same forward signature as HolographicEncoder. The decoder, loss, and trainer are agnostic to which encoder is in use. Swapping encoders requires no changes downstream.

### `projects/uhe/src/uhe/gui.py` (1,899 lines)

PySide6 live training viewer. Watches the run directory for reconstruction images and metrics records written by the trainer after each epoch. Supports the always-on sweep system. Live View follows the active tori run, Sweep Gallery shows every tori count, and the meta status label reports overseer / tori-count controller changes as they happen.

- **Used by:** run.py
- **Uses:** run.py --headless (training subprocess), samples/ folder watcher
- **User intention:** ADAPTIVE: mode detection is automatic, and new tori counts appear in the gallery/reset menu as soon as the controller creates them. CLEAN: no cross-contamination between holo and tori state; each model has its own viewer, chart, and history grid. SMOOTH: both models' metrics are charted in real time so the user can watch the learning curves diverge or converge across epochs.

### `projects/uhe/src/uhe/importance.py` (42 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/io_utils.py` (63 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/loss.py` (158 lines)

Composite UHE loss combining three components: - Content MSE   (primary signal -- % accuracy on the actual data values) - Modality CE   (pass/fail -- did the decoder identify the data type?) - Metadata MSE  (continuous regression -- how close are the format fields?) Each component is weighted by the corresponding config weight. Content is masked so padded positions (beyond real content length) do not contribute to the gradient.

- **Used by:** trainer.py
- **Uses:** uhe/config.py, data/modalities.py
- **User intention:** SMOOTH: all three loss terms are continuous differentiable functions. No hard thresholds in the loss itself -- thresholds are applied only in the metrics module for evaluation reporting. CLEAN: the three components are computed and logged separately so the trainer can track how each head is learning independently. ADAPTIVE: the weights (content_weight, modality_weight, metadata_weight) are config values. Changing them shifts the emphasis without code changes.

### `projects/uhe/src/uhe/metrics.py` (188 lines)

Evaluation metrics for the UHE reconstruction task. Three components matching the three loss terms: - modality_accuracy:       pass/fail -- did the decoder get the type right? - metadata_field_accuracy: pass/fail per field -- within tolerance? - content_pct:             percentage of content positions reconstructed within the specified tolerance.

- **Used by:** trainer.py
- **Uses:** uhe/config.py, data/modalities.py
- **User intention:** The metrics are threshold-based for human-readable reporting, even though the loss is smooth. The loss trains the model; the metrics evaluate it. Thresholds are config values -- tightening them raises the bar without changing the training objective.

### `projects/uhe/src/uhe/model.py` (442 lines)

Full UHE model: HolographicEncoder → PopUpGraph backbone → DecoderHead. Integration pattern mirrors build_holographic_model in the Holographic Input project: 1. Build a PopUpGraphModel via adaptive_layers. 2. Replace model.features with nn.Identity() — the encoder already produces a feature vector; no CNN preprocessing is needed. 3. Rebuild model.level_zero to accept encoder.output_dim inputs. 4. Replace model.classifier with DecoderHead (three-way output). Because model.classifier is not an nn.Linear, the PopUpGraph forward pass takes the full stacked-activations path (not the index-select optimisation path). DecoderHead receives a (batch, node_bank_size * max_levels) tensor and routes it to modality / metadata / content heads.

- **Used by:** trainer.py, trainer_alternating.py, sweep_tori.py, cli.py
- **Uses:** encoder/pipeline.py, encoder/tori_pipeline.py, decoder/head.py, uhe/config.py, adaptive_layers.model (PopUpGraphModel) adaptive_layers.adaptive (build_adaptive_controller)
- **User intention:** The PopUpGraph is the universal decoder. It grows its own topology to learn the inverse mapping from holographic vectors back to binary data. This is the same network used in the main project — consistent across the APEX stack. The UHE trains it as a decoder; the main project uses it as a classifier. Same graph, different role.

### `projects/uhe/src/uhe/overseer.py` (704 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/prime/__init__.py` (16 lines)

minimal single-model APEX data passthrough (Writer -> Prime Space -> Reader). See prime_passthrough.py.

- **Used by:** prime-space experiments (and future APEX concept-bridge integration)
- **Uses:** prime_passthrough.py

### `projects/uhe/src/uhe/prime/experiments.py` (40 lines)

trains the passthrough to re-express a batch of input vectors through the prime space and reports fidelity (MSE start -> final). Feed real holo/tori vectors as `data` once wired; a random batch is used by default.

- **Used by:** run as a script to sanity-check the single-model passthrough
- **Uses:** prime_passthrough.py (torch only)

### `projects/uhe/src/uhe/prime/prime_passthrough.py` (103 lines)

Minimal APEX data passthrough: WRITER -> PRIME SPACE -> READER, for a SINGLE model. The writer turns the representation vector into a bank of concept-node vectors. The prime space re-expresses all of those node vectors in a shared "prime" format -- a plain learned transformation (N node vectors -> P prime slots). The reader re-expresses the prime format back out. Reconstructing the input vector is only PROOF the data passed through, not a benchmark.

- **Used by:** prime-space experiments; future APEX concept-bridge integration
- **Uses:** torch only (self-contained so it can be tested in isolation)
- **User intention:** "Minimal data passthrough ... trimmed all the way it acts like a simple transformation of the vectors of all of the nodes to a different format." With a SINGLE model there is NO competition -- competition is the attention that emerges only when MULTIPLE models share the prime space. So the trimmed single-model prime space here is a plain transform; the competitive form is a later addition for the multi-model case (kept out of the code until needed, per CLEAN / minimal residue).

### `projects/uhe/src/uhe/prime/run_holo_prime.py` (88 lines)

Smallest end-to-end run of the APEX prime-space passthrough on REAL data: real image file bytes -> HolographicEncoder -> representation vector v -> Writer -> Prime Space (transform) -> Reader -> v_out Trains so v passes through the prime space intact (v_out ~= v). Reports MSE and cosine(v_out, v) — proof real image encodings survive the transform.

- **Used by:** run as a script — real data through the prime space
- **Uses:** uhe.config, uhe.encoder.pipeline (HolographicEncoder), uhe.prime
- **User intention:** watch actual data flow through the two-network + prime-space structure, not a random vector. holo is the data-representation layer feeding the Writer, per the APEX input-front notes.

### `projects/uhe/src/uhe/primitives/__init__.py` (1 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/primitives/adaptive_best.py` (121 lines)

Reads the best completed pop_up_graph training hyperparameters from the Adaptive Layers sweep profile and returns them for use as UHE defaults. The Adaptive Layers sweep is the authoritative source for PopUpGraph training settings — its trial runner has already searched the space. UHE must not re-invent those values or expose them as user-tunable knobs.

- **Used by:** uhe/config.py (default_config)
- **Uses:** APEX/Adaptive layers by attention/profiles/all-analysis-v2/trials.json
- **User intention:** ADAPTIVE: if Adaptive Layers continues to run and finds better configs, UHE automatically picks them up on next launch — no manual update needed. CLEAN: a single function owns the coupling between the two projects. Nothing else in UHE references the Adaptive Layers file system. Fallback values are the known best as of trial #47 (score=0.8096) so the system works even in portable environments where the AL project is absent.

### `projects/uhe/src/uhe/primitives/binding.py` (62 lines)

HDC binding operation. Binding two HD vectors produces a new HD vector that is dissimilar to both inputs (the "association" property of HDC). Element-wise multiplication is used for real-valued vectors.

- **Used by:** encoder/pipeline.py
- **Uses:** (torch only)
- **User intention:** SMOOTH: element-wise multiply is differentiable everywhere, unlike XOR binding used for binary HDC. This keeps gradients flowing through the binding step during attention training.

### `projects/uhe/src/uhe/primitives/codebook.py` (97 lines)

HDC codebook mapping scalar float values to high-dimensional vectors. Any scalar in [0, 1] is looked up as a weighted interpolation between two adjacent basis vectors in the codebook, giving a smooth continuous mapping from value space to HD space.

- **Used by:** primitives/superposition.py, encoder/pipeline.py
- **Uses:** (torch only)
- **User intention:** SMOOTH: no discrete buckets. The lookup is a linear interpolation between floor and ceil entries so the gradient flows smoothly through the codebook boundary. A value of 0.5 is exactly halfway between entry 0 and entry 1 — no discontinuity anywhere in [0, 1]. CLEAN: the codebook is deterministic given codebook_seed. Changing the seed changes the codebook but not the lookup logic. ADAPTIVE: the num_entries parameter controls resolution of the value mapping.

### `projects/uhe/src/uhe/primitives/noise.py` (151 lines)

Adaptive noise schedule for denoising encoder training. Applies Gaussian noise to any input tensor with an amplitude that scales continuously with the per-sample data differentiation (standard deviation across positions). Low-differentiation samples receive near-floor noise; high-differentiation samples receive up to the ceiling fraction.

- **Used by:** trainer.py
- **Uses:** (torch only)
- **User intention:** SMOOTH: noise amplitude is a continuous linear function of the data's own standard deviation. No discrete noise tiers, no mode switches. The relationship is: noise_std = floor + (ceiling - floor) * (sample_std / ref_std). Every sample gets exactly the noise its differentiation warrants. ADAPTIVE: the schedule responds to the data itself — no per-modality tuning required. Uniform byte sequences silently receive less noise; highly varied inputs receive more, up to the ceiling.

### `projects/uhe/src/uhe/primitives/position.py` (78 lines)

Sinusoidal position encoding for HDC. Each position index i is mapped to a unique HD vector using sine/cosine waves at different frequencies. Bound with the value vector to produce a position-tagged representation.

- **Used by:** encoder/pipeline.py
- **Uses:** (torch only)
- **User intention:** SMOOTH: sinusoidal encoding is continuous and differentiable in the position dimension. Nearby positions produce nearby encodings. ADAPTIVE: the encoding handles any position index without a learned embedding table. New positions (longer sequences) work automatically without retraining. The design is the limit — not a hardcoded max.

### `projects/uhe/src/uhe/primitives/superposition.py` (49 lines)

Weighted superposition of HD vectors. Accumulates a batch of HD vectors into a single holographic memory vector, with each component scaled by its attention weight.

- **Used by:** encoder/pipeline.py
- **Uses:** (torch only)
- **User intention:** SMOOTH: the accumulation is a weighted sum — a smooth, differentiable operation. There is no discretisation, no threshold, no hard gating. CLEAN: superposition produces a single vector that contains all components simultaneously. The output is L2-normalised so its magnitude does not grow with the number of components.

### `projects/uhe/src/uhe/sweep_tori.py` (348 lines)

Meta-guided tori runner. The TORI-count meta-network selects the next num_tori value to train; the runner advances only that config by one epoch. Re-running picks up from per-config checkpoints.

- **Used by:** cli.py
- **Uses:** trainer_alternating.py, uhe/config.py
- **User intention:** SMOOTH: only one selected config advances per controller step, so the training path follows the meta-network instead of a fixed sweep order. ADAPTIVE: start epoch is detected from existing checkpoints, so no config ever has to restart from scratch if the sweep is interrupted. CLEAN: each num_tori config writes exclusively to its own stable directory under the sweep root -- no cross-contamination between configs.

### `projects/uhe/src/uhe/tori_count.py` (374 lines)

_(no description in its header)_


### `projects/uhe/src/uhe/trainer.py` (1,015 lines)

UHE training loop. Per epoch: 1. Rebuild the dataset (fresh generated samples, epoch-offset seed). 2. Run train + val epochs through the UHE model. 3. Log per-component loss and reconstruction metrics. 4. Save best-model checkpoint on improved val content_pct. 5. Apply adaptive controller events (node grow/prune) after each epoch.

- **Used by:** cli.py
- **Uses:** model.py, loss.py, metrics.py, data/dataset.py, uhe/config.py, primitives/noise.py, adaptive_layers.adaptive (build_adaptive_controller) adaptive_layers.config   (ExperimentConfig, AdaptiveConfig, GraphConfig)
- **User intention:** The PopUpGraph backbone uses a LIVE GroupGraphAdaptiveController: - end_of_batch_events fires after every training batch (core adaptation). - end_of_epoch_events fires once per epoch after validation. - External rebuilds (node-bank growth) are applied between batches. Edit-event helpers (ported from adaptive_layers trainer) keep optimizer momentum clean when nodes are activated or retired.

### `projects/uhe/src/uhe/trainer_alternating.py` (1,017 lines)

Alternating trainer: trains a ToriUHEModel and a UHEModel (holographic) side-by-side, one epoch each, repeating for a configured number of epochs. Both models: - See identical training data each epoch (same epoch seed). - Share the same data config, loss config, and optimizer settings. - Log independently to separate metrics files under the same run dir. - Use the same adaptive noise schedule (same ceiling/floor). The alternating cadence is: epoch 1: train holo  | epoch 1: train tori epoch 2: train holo  | epoch 2: train tori ... (Both models advance at the same rate; neither waits for the other.) At the end of each epoch pair, both models' val metrics are logged to a shared comparison file so learning curves can be plotted together.

- **Used by:** sweep_tori.py, cli.py
- **Uses:** model.py, loss.py, metrics.py, data/dataset.py, trainer.py, primitives/noise.py, uhe/config.py, viz.py
- **User intention:** The alternating structure keeps both models on the same training timeline. Since they see the same data in the same order, any difference in learning curves is attributable to the encoder alone, not data ordering or luck. The holo model is the fixed baseline; the tori model is the variable.

### `projects/uhe/src/uhe/twonet/__init__.py` (12 lines)

new holo/tori test format — two-network writer/reader decoder (replaces the PopUpGraph global-vector decoder) + a clean comparison trainer.

- **Used by:** twonet trainer, GUI, CLI
- **Uses:** model.py, trainer.py

### `projects/uhe/src/uhe/twonet/gui.py` (199 lines)

Clean live viewer for the new two-network format. Shows the holo-vs-tori PSNR comparison curve, the latest [ORIGINAL | HOLO | TORI] reconstruction panel, a status readout (epoch, both PSNRs, who is ahead), and Start/Stop training. No sweep gallery, no tori-count/overseer panels -- those belonged to the old format.

- **Used by:** user (live viewer for the two-network holo/tori test)
- **Uses:** run_twonet.py (training subprocess), runs/twonet/ (compare.jsonl, progress.json, samples/latest.png), PySide6
- **User intention:** the GUI still compares holo vs tori, in the new two-network writer/reader format.

### `projects/uhe/src/uhe/twonet/model.py` (102 lines)

The new holo/tori test format. Two networks with a neutral transform between: raw bytes -> [holo OR tori encoder] -> representation vector v -> WRITER  (node bank: v -> N node vectors) -> MIDDLE  (neutral learned mix N nodes -> P slots) -> READER  (expansion ladder -> pixels) This REPLACES the PopUpGraph global-vector decoder, which collapsed to a tiled/averaged motif because a single global vector has no spatial address. The writer/reader gives the decode more structure. The middle is just a learned transform -- not a prime space, not the point. The test is still holo vs tori: which representation reconstructs the image better.

- **Used by:** twonet trainer + GUI
- **Uses:** uhe.config, uhe.encoder.pipeline (holo), uhe.encoder.tori_pipeline (tori)
- **User intention:** "two-network writer/reader ... a better decoder than the PopUpGraph global-vector path. Compare holo vs tori by reconstruction quality. The prime space should not matter at all here." SMOOTH: continuous linear/relu/sigmoid throughout. ADAPTIVE: node/slot/dim counts and the reader ladder are all config knobs.

### `projects/uhe/src/uhe/twonet/trainer.py` (139 lines)

Clean holo-vs-tori trainer for the two-network writer/reader format. Trains a holo WRModel and a tori WRModel on the SAME data each epoch, on pixel reconstruction (masked MSE + L1), compares them by PSNR, saves every model every batch, and writes reconstruction samples + a live progress feed the GUI watches. No prime space, no PopUpGraph decoder, no recurrence, no overseer.

- **Used by:** run_twonet.py, gui.py
- **Uses:** model.py, viz.py, uhe.data.dataset (build_dataloaders), uhe.config
- **User intention:** the program stays a holo-vs-tori test in the new two-network format; save every model every batch; fixed val set.

### `projects/uhe/src/uhe/twonet/viz.py` (90 lines)

Render holo-vs-tori reconstruction samples for the two-network format. For a few fixed images: decode the ORIGINAL image, run each model to get its pixel reconstruction (reshaped to the fitted grid), and compose [ORIGINAL | HOLO recon | TORI recon] into one PNG the GUI watches.

- **Used by:** trainer.py (save reconstruction samples), gui.py
- **Uses:** uhe.data.modalities (pixel_target_from_bytes), PIL
- **User intention:** the GUI still compares holo vs tori visually; this is the image source for that comparison in the new format.

### `projects/uhe/src/uhe/viz.py` (760 lines)

Saves input vs reconstruction image pairs after each training epoch. The trainer calls save_reconstruction_samples() which: 1. Grabs a fixed set of visualization frames (same frames every epoch). Real images from the training dataset are used when available. Falls back to synthetic generators if no real dataset is present. 2. Runs them through the model in eval mode (encode -> decode). 3. Reshapes input content and predicted content back to image arrays. 4. Saves individual side-by-side PNGs: epoch_XXXX_sample_NN.png 5. Saves a composite overview grid:    epoch_XXXX_overview.png 6. Saves a per-epoch JSON metrics record. All samples are saved under run_dir/samples/ so the GUI can watch the folder and display new images as they arrive.

- **Used by:** trainer.py
- **Uses:** data/generators/real_image.py, data/generators/image.py, data/modalities.py, model.py
- **User intention:** CLEAN: each epoch produces exactly N_VIZ individual files + 1 overview. Old epochs are never overwritten so the full history is preserved. SMOOTH: the same fixed frames are used every epoch so the user can track a specific image across all epochs and see the model gradually improve. ADAPTIVE: real images are preferred when available; synthetic fallback when not. N_VIZ is large enough to show a meaningful cross-section.

## Tests

- `projects/uhe/_retired_phantom_tests/test_001.py` - 
- `projects/uhe/tests/test_dataset_mix.py` - 
- `projects/uhe/tests/test_gui.py` - 
- `projects/uhe/tests/test_model_integration.py` - Integration tests for the UHE model, verifying construction, forward/backward passes, loss computation, and snapshot rebuild compatibility.
