# UHE Build Log

## Purpose
Universal Holographic Encoder. Encodes any input modality to a fixed-size
holographic vector and decodes it back to the original binary representation.
This project trains the encoder/decoder pair in isolation so the encoder can
later be plugged into the Holographic Input project at the node level.

## Build Order
1. Scaffold (pyproject.toml, folders, __init__ files)
2. config.py — all config dataclasses
3. primitives/ — HDC codebook, binding, position encoding, superposition
4. encoder/ — attention + pipeline
5. data/ — BinaryFrame format, modality schemas, image generators
6. decoder/ — PopUpGraph adapter + output heads
7. model.py — full UHE (encoder + decoder)
8. loss.py + metrics.py — composite loss and evaluation
9. trainer.py — training loop
10. cli.py — CLI
11. Verify — smoke tests, forward pass, loss computation

## Design Principles (APEX)
- CLEAN: all data lives under a single configured root. No scattered state.
- ADAPTIVE: no hard limits on input size. Max content size is a design
  parameter, not a wall — the encoder is trained to use its capacity wisely.
- SMOOTH: no chunking visible to the caller. The pipeline accumulates across
  all positions in a continuous gradient weighted by the attention scores.

## Pending
- Audio modality generator (after image training baseline is established)
- Text modality generator
- Multi-modality joint training

## Notes
- OneDrive sync: write all Python files via bash heredoc to avoid truncation.

## 2026-05-29 — Tori meta unification: repair + verification
Unified the tori meta-network into one model with THREE heads (attention,
frequency, count) and verified the path end-to-end from clean bytecode.

What was wrong and fixed:
- encoder/tori_encoding.py was truncated on disk (ended mid-statement, missing
  frequencies() body, tori_encode, the MetaPatternNetwork alias, and the count
  head). Restored the full file: added _initialise_count_head, active_count
  (continuous count in [1, num_tori] via sigmoid), and count_mask (smooth
  sigmoid((k-i)/temp) ramp — never a hard integer cutoff).
- encoder/tori_pipeline.py forward now consumes the count head: it builds
  channel_mask = meta.count_mask().repeat_interleave(2) once per forward and
  multiplies it into tori_encode output, so the count head carries signal and
  receives gradient instead of being dead weight.

Root cause of "count head looks dead" (important):
- Stale __pycache__/*.pyc on the OneDrive mount overrode the corrected source.
  CPython validates a .pyc against the source mtime stored IN the .pyc header;
  Edit-tool writes changed file CONTENT without advancing that recorded mtime,
  so the old .pyc was treated as valid and the old bytecode (no count head)
  executed — while inspect.getsource() read the new .py text. PYTHONDONTWRITE-
  BYTECODE does NOT help (it stops writing, not reading), and rm of the .pyc
  does not stick on this mount.
- Fix recipe that works here: rewrite the .py via bash (fresh mtime) AND
  `touch` all package .py files so any surviving .pyc is invalidated by
  timestamp. For guaranteed-clean runs, set PYTHONPYCACHEPREFIX=/tmp/<dir> so
  Python ignores the mount __pycache__ entirely.

Verified (clean bytecode, mount path):
- bytecode of ToriEncoder.forward references count_mask/repeat_interleave.
- forward output (4,256) unit-norm; frequencies strictly increasing;
  count_mask in (0,1]; active_count in [1, num_tori].
- backward with a direction-sensitive loss: all three head classifiers receive
  gradient (count_graph no longer None/zero); coverage 10/55 params at init.
  NOTE: deep PopUpGraph nodes (level_weights/node_gates/connection_gates/
  overseer backbone) get no gradient at init — consistent across all three
  heads; expected for the pop-up sparse-activation design, to revisit if the
  heads underfit.
- pytest: 20 passed, 1 failed; the failure is ModuleNotFoundError torchvision
  in test_dataset_mix (missing optional dep in sandbox), unrelated to TORI.

Lesson: never trust a green test run or inspect.getsource on this mount without
first invalidating bytecode (touch .py + PYTHONPYCACHEPREFIX). A prior
"20/21 pass" was a stale-.pyc false positive.

## Pending (carried)
- GPU-first device selection sweep across model/trainer (preference: GPU is the
  primary target; CPU only when no CUDA device exists, and surfaced when so).
- Re-enable adaptive controller in alternating trainer; remove remaining skip
  paths so all parts are mandatory.

## 2026-05-29 (cont.) — Holo + Tori both verified; full suite green
- Confirmed BOTH full models build + forward + backward end to end:
  build_uhe_model (HolographicEncoder) and build_tori_uhe_model (ToriEncoder),
  each producing the three head outputs (modality, metadata, content) with
  gradient flowing (holo 27/36, tori 33/87 params at init).
- Fixed a real bug in data/dataset.py _generator_mix: when varied_res_fraction
  == 0 it returned custom_fraction = 0, so a provided custom_image_dirs folder
  was never sampled and the dataset fell through to the native (torchvision /
  STL-10 download) image set. Now, when a custom folder is present, it gets a
  0.20 share even with varied-resolution sampling off. This both matches the
  documented intent (custom_image_dirs -> CustomFolderGenerator) and removes the
  torchvision/2.6GB-download dependency from the test path.
- Test suite: 21 passed, 0 failed (was 20/1; the prior failure was this bug
  surfacing as ModuleNotFoundError: torchvision). Run recipe for this mount:
  PYTHONPYCACHEPREFIX=/tmp/<dir> PYTHONPATH=<uhe/src>:<adaptive/src> pytest.

## 2026-05-29 (cont.) — Real training runs end-to-end (holo + tori)
Ran the actual trainers, not just unit tests, and fixed what broke.
- trainer.train() (HOLO): runs to completion on a local custom-image folder,
  fully offline. Produces best_checkpoint.pt, checkpoint_latest.pt,
  metrics.jsonl, events.jsonl, summary.json, samples/. Device selection is
  GPU-first (config.device "auto" -> cuda if available else cpu; sandbox has no
  CUDA so it correctly reports cpu).
- trainer_alternating.alternate_train() (HOLO+TORI): runs both models in
  alternating epochs to completion; writes holo_best.pt, tori_best.pt,
  comparison.jsonl (per-epoch holo vs tori), holo/ + tori/ sample dirs,
  summary.json. Epoch count comes from config.tori_sweep.total_epochs.
- Bug fixed in viz.py _make_viz_frames: for custom-folder image items it read
  item["content"], but those items carry only the file PATH (content is loaded
  on demand). Every training run using custom_image_dirs crashed at end-of-epoch
  sample saving with KeyError: 'content'. Now loads via _raw_file_binary(path),
  mirroring CustomFolderGenerator.generate().
- dataset.py _generator_mix refined: when varied_res_fraction == 0 and a custom
  folder is present, custom now takes the full non-feature share (custom-only),
  enabling offline/custom-only training and matching documented intent.
- Full suite still green: 21 passed.

Reminder: run with PYTHONPYCACHEPREFIX=/tmp/<dir> on this mount or stale .pyc
can mask edited source (see prior entry).

## 2026-05-30 — Only-binary input invariant complete
The encoder now only ever ingests raw binary byte streams.
- Added _encode_pixels_to_binary (canonical home: data/generators/image.py): encodes
  a (C,H,W) pixel tensor to real image-file bytes (PNG/JPEG/BMP/TIFF/WEBP/GIF/PPM),
  returning the bytes as a normalised uint8/255 1-D tensor + the actual format id
  (lossless PNG fallback if the sampled format can't hold the pixel mode).
- RealImageGenerator and RealFeatureMapGenerator now emit that binary instead of
  raw pixel floats (content_shape becomes (numel,), like the file-based generators).
- The synthetic pixel generators (NoiseImageGenerator / FeatureMapGenerator /
  VaryingResGenerator) were removed entirely; image.py is now format helpers +
  the shared encoder. All consumers (dataset, viz, cli) updated; no dangling refs.
- dataset.py: equal-split mix over {RealFeatureMap(binary), HighResGlobal, custom},
  with a fail-fast guard that raises if no raw-binary source resolves (no silent
  fallback to non-binary data).
- Verified: 21/21 tests pass; all generators emit decodable image-file binary;
  offline end-to-end dataset -> HOLO (grad 27/36) + TORI (grad 33/87) train step OK.
- Optimizer-resume name-keying (survives meta-net shape changes) is in place.

## 2026-05-30 — Reconstruction viewer + safe-image objective
- Reconstruction demo: overfit a small tori model on 4 simple images through the
  real binary pipeline (encode->decode) to MSE 0.0; rendered ORIGINAL vs
  RECREATION by reading the reconstructed pixel bytes positionally. Result is
  pixel-identical recreations (APEX/recon_demo.png) — confirms the model recreates
  viewable images end to end. (The training viz shows blank RECON panels at low
  epochs only because reconstructed *compressed* bytes don't decode yet.)
- Safe-image loss objective (user: "make a safe image as important and as weighted
  as the file type or the metadata"):
    * LossConfig.safe_image_weight = 0.5 (equal to modality/file-type weight),
      LossConfig.safe_image_bytes = 64 (structural header region).
    * loss.py: 4th weighted term = masked MSE on the leading safe_image_bytes
      content positions (format magic + dimension/size fields = what makes the
      output a safe, correctly-bounded, decodable image). Added to the weighted
      total and to LossComponents; trainer.py + trainer_alternating.py aggregate it.
    * "still be safe": viz._safe_decode_image runtime guards (byte-size limit,
      Image.MAX_IMAGE_PIXELS, format/pixel verification) left fully in force.
- Verified: clean-copy full suite 21/21; safe_image term is active, header-
  sensitive, backprops, weighted == file type. (Mount transiently truncates the
  two large trainer files on Windows->mount re-sync; Windows files confirmed
  correct via direct read — known OneDrive artifact, see earlier entry.)

## 2026-05-30 — safe-image surfaced in per-epoch logging
- trainer.py console line now shows `safe_img={train_loss.safe_image:.4f}` next to
  content/modality/meta; metrics.jsonl logs train_safe_image_loss + val_safe_image_loss.
- trainer_alternating.py: epoch line shows `safe_img(h/t)=<holo>/<tori>`; holo/tori
  metrics.jsonl each log train_/val_safe_image_loss.
- Verified live (clean copy, real train step):
  "[epoch 1/1] loss=0.1744 content=12.1% modality=100.0% meta=50.0% safe_img=0.1208 val_content=0.0%"
  metrics.jsonl -> train_safe_image_loss=0.121, val_safe_image_loss=0.083. Suite 21/21.
