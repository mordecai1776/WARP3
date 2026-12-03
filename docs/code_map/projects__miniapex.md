# `projects/miniapex`

21 files of code (3,315 lines), 9 test files (580 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/miniapex/run_concept_train.py` (124 lines)

CLI entry point for concept specialisation training. Trains Holo or Tori MiniAPEX concept pairs to specialise on CIFAR-10 classes, then runs alignment analysis and prints the concept-class report. Usage: cd MiniAPEX PYTHONPATH=src;../UHE/src;../Adaptive layers by attention/src python run_concept_train.py --encoder holo --epochs 10 python run_concept_train.py --encoder tori --epochs 10 python run_concept_train.py --both                  # compare holo vs tori

- **Used by:** human operators, model hands
- **Uses:** miniapex/concept_trainer.py, miniapex/model.py, uhe/config.py
- **User intention:** make MiniAPEX a real APEX concept test by measuring concept specialisation on labeled data, not only reconstruction.

### `projects/miniapex/run_miniapex.py` (71 lines)

minimal entry — load a few real images, run them through the holo and tori MiniAPEX loops, and report the concept/action loop depths and energy + output. The full trainer / self-training / discovery come later. Usage (from APEX/MiniAPEX): set PYTHONPATH=src;..\UHE\src;..\Adaptive layers by attention\src   (Windows: $env:PYTHONPATH=...) python run_miniapex.py

- **Used by:** user (run the MiniAPEX convergence loop on real data)
- **Uses:** miniapex.model, uhe.config, uhe.encoder (holo/tori, imported from UHE)

### `projects/miniapex/run_train.py` (23 lines)

_(no description in its header)_

- **Used by:** GUI Start button + CLI. Launches MiniAPEX training. Usage (from APEX/MiniAPEX): set PYTHONPATH=src;..\UHE\src;..\Adaptive layers by attention\src python run_train.py [config.toml] [epochs]

### `projects/miniapex/src/apex/__init__.py` (16 lines)

apex — root package for APEX cross-system utilities that are consumed by prototype subsystems (MiniAPEX, UHE, etc.). Intentionally minimal: apex.core is the only sub-package for now. Future sub-packages (apex.io, apex.schedule) go here when needed.

- **Used by:** apex/core/__init__.py, apex/core/probe_commit.py consumers
- **Uses:** apex/core/
- **User intention:** apex.core houses components that are architectural (not prototype-specific) and must be accessible from any prototype without circular imports.

### `projects/miniapex/src/apex/core/__init__.py` (22 lines)

apex.core — architectural primitives shared across all APEX prototypes. Current exports: ProbeCommit      — context-manager / governance wrapper for structural mutations probe_and_commit — convenience function (primary API for DiscoveryGrowth) CommitResult     — result dataclass (committed, delta, mutation_tag, note)

- **Used by:** discovery_growth.py, any future consumer of apex.core
- **Uses:** apex/core/probe_commit.py
- **User intention:** apex.core provides the "Probe-Measure-Commit" governance layer (Intent 7). It is intentionally small and dependency-free (no torch imports at package level) so it can be imported safely before any model is constructed.

### `projects/miniapex/src/apex/core/probe_commit.py` (294 lines)

ProbeCommit — governance wrapper for structural mutations in concept-pair modules. Intent 7 (Probe-Measure-Commit for All Structural Changes): Every structural change to the model — a ghost-slot activation, a weight mask, a capacity bump — must be measured before committing. If the measured improvement is below a configurable threshold, the mutation is rolled back as if it never happened. Two APIs: 1. ProbeCommit — context-manager class (explicit control; inspectable) 2.

- **Used by:** apex/core/__init__.py, miniapex/discovery_growth.py (imports probe_and_commit)
- **Uses:** miniapex/concept_module.py (ConceptModule — type hint only)
- **User intention:** ProbeCommit is the enforcement layer for Intent 7. It ensures that no ghost slot is permanently activated without evidence that it helps. Rollback is non-destructive (just re-masks the slot) so retrying later with a different candidate is always possible.

### `projects/miniapex/src/miniapex/__init__.py` (77 lines)

_(no description in its header)_

- **Used by:** MiniAPEX run/trainer/gui, discovery_growth.py consumers
- **Uses:** all submodules listed below MiniAPEX: two-level convergence loop + adaptive front/discovery. Capabilities are loaded on demand. Importing an independent component such as miniapex.front must not require every optional model backend (notably UHE), otherwise prototype tests cannot isolate the part they are proving.

### `projects/miniapex/src/miniapex/active_sampler.py` (209 lines)

ActiveSampler: wires ActiveTrainingPressure weights into a PyTorch DataLoader. Items the network is uncertain about, consistently wrong on, or recently discovering new structure from are drawn proportionally more often in training. Closes the gap: training_pressure.py tracks per-item weights but nothing uses those weights to shape which items appear in training batches. User Intention Notes: "Items the network is uncertain about should appear more often in training." This is the active/grok sampling layer. The sampler re-reads pressure weights at the start of each epoch so pressure updates from the previous pass are felt immediately — no delay, no stale sampling. Design — Clean: Sampler is stateless between epochs: weights are re-derived each call to make_loader(). No internal cache that could diverge from pressure state.

- **Used by:** MiniAPEX/src/miniapex/concept_trainer.py, trainer.py
- **Uses:** training_pressure.py (ActiveTrainingPressure, ItemPressure) torch.utils.data (DataLoader, WeightedRandomSampler, Dataset)

### `projects/miniapex/src/miniapex/blocks.py` (56 lines)

The network used for EVERYTHING in APEX is the PopUp network. `popup_block` wraps a PopUpGraphModel as a plain vector->vector module (swap its CNN stem for Identity and rebuild level_zero for the input width), mirroring the scalar-popup helper in uhe.encoder.tori_encoding. `make_block(kind, ...)` now accepts only "popup"; old main-network fallbacks must not enter APEX.

- **Used by:** model.py
- **Uses:** adaptive_layers.model (PopUpGraphModel), adaptive_layers.config
- **User intention:** "the network used for everything will be the pop up network and we will refine it as needed." PopUpGraph is the canonical network family; node_bank/levels are the PopUp capacity knobs (refined per part).

### `projects/miniapex/src/miniapex/concept_module.py` (132 lines)

ConceptModule — abstract base class defining the minimum interface for any concept-pair module in APEX. Intent 1 (Concept Pairs as Unit of Representation) requires that every part of APEX that produces or consumes concept pairs does so through a stable interface, not through ConceptLoop internals. This ABC is that interface. ConceptLoop (model.py) is the canonical concrete implementation, registered as a virtual subclass via ConceptModule.register(ConceptLoop). Future implementations (sparse, hierarchical, cross-modal) either inherit ConceptModule or register themselves. Consumers (ProbeCommit, DiscoveryGrowth) use ConceptModule as the type — decoupled from ConceptLoop. Why virtual subclass (register) rather than direct inheritance: ConceptLoop inherits nn.Module, which uses a custom metaclass. ABC uses ABCMeta.

- **Used by:** miniapex/__init__.py, apex/core/probe_commit.py (type hint + isinstance), miniapex/model.py (ConceptModule.register(ConceptLoop))
- **Uses:** abc (ABC, abstractmethod)
- **User intention:** ConceptModule is the contract that lets the rest of APEX be written against an interface, not an implementation. ProbeCommit needs deactivate_ghost_slot for clean rollback; DiscoveryGrowth needs activate_ghost_slot. Both should remain ignorant of how ConceptLoop works internally.

### `projects/miniapex/src/miniapex/concept_trainer.py` (469 lines)

ConceptTrainer — trains individual concept pairs in the APEX loop to SPECIALISE on label subsets. This gives MiniAPEX a genuine APEX-style test: instead of only measuring reconstruction PSNR (which does not require distinct concepts), we can measure whether concept k learns to fire selectively on its assigned class. Data path: CIFAR-10 image → flatten to float32 bytes [0,1] → HolographicEncoder or ToriEncoder → ConceptLoop → concept gates. The encoder sees raw binary, exactly as in the full APEX design. Labels give us the specialisation signal that reconstruction alone cannot provide. Loss: binary cross-entropy on each concept's gate against a target gate that is 1.0 for inputs from the concept's assigned class and 0.0 otherwise. Only the concept loop and encoder train; action loop and master are frozen during concept specialisation so they do not interfere.

- **Used by:** MiniAPEX/run_concept_train.py
- **Uses:** miniapex/model.py (build_holo_apex / build_tori_apex), miniapex/training_pressure.py (ActiveTrainingPressure, ItemPressure), uhe/config.py, torchvision (CIFAR-10), torch
- **User intention:** add a real test of the APEX workflow by giving concept pairs a specialisation target, not just a reconstruction proxy. "Does concept 3 learn cats?" is a concrete, measurable APEX outcome.

### `projects/miniapex/src/miniapex/discovery_growth.py` (265 lines)

_(no description in its header)_


### `projects/miniapex/src/miniapex/front.py` (164 lines)

_(no description in its header)_


### `projects/miniapex/src/miniapex/gui.py` (210 lines)

Live viewer for MiniAPEX. Beyond the holo-vs-tori PSNR curve and the [ORIGINAL | HOLO | TORI] reconstruction, it shows the thing that makes this APEX: the CONVERGENCE LOOPS — concept-loop and action-loop DEPTH and ENERGY for both models, live. As training learns what to fire, the depths should fall from the max toward data-dependent values.

- **Used by:** user (live MiniAPEX viewer)
- **Uses:** run_train.py (training subprocess), runs/ (compare.jsonl, progress.json, samples/latest.png), PySide6

### `projects/miniapex/src/miniapex/lifecycle.py` (86 lines)

Lightweight lifecycle decision records for PairCandidate objects. This is the first concrete layer for promote/merge/discard/watch decisions; it does not yet train token networks or mutate pair banks.

- **Used by:** future self-training/token lifecycle code

### `projects/miniapex/src/miniapex/model.py` (404 lines)

MiniAPEX — two-level convergence loop, its own program. Everything is a positive/negative PAIR; both loops carry an ENERGY system; and every sub-network is built by make_block(block_kind=...) — "popup" (a PopUpGraph, the network used for everything). Old main-network fallbacks are rejected. binary -> holo/tori -> v CONCEPT LOOP: activation PAIR fires concept PAIRS, each gets ENERGY and maps its energy-scaled output INTO the prime space; prime feeds back; repeat until no new firing (no-reactivation) or max depth. master PAIR -> ACTION LOOP: master's activation PAIR fires action PAIRS, each ACTS with depleting ENERGY until spent; repeat until no new firing. -> output. forward returns (out, aux{loop depths, energies, uncertainty, prime}).

- **Used by:** MiniAPEX run/trainer/gui, discovery_growth.py, self_trainer.py
- **Uses:** blocks.py (PopUpGraph blocks), uhe.config, uhe.encoder (holo/tori)
- **User intention:** pairs everywhere; energy on both loops; the prime mapping IS the competition; the PopUp network is the net for everything, refined as needed (block_kind="popup"). aux is the hook set for the later self-training + concept/action discovery. Changes (2026-06-07): ConceptLoop: added ghost_slots param, ghost_mask buffer, activate_ghost_slot(), and _ENERGY_FLOOR early-exit so max_depth is a safety ceiling not a step function.

### `projects/miniapex/src/miniapex/pair_bank.py` (137 lines)

Lightweight records for hidden/synthetic pair candidates discovered by the MiniAPEX front. This is not the full learned pair bank yet; it is the tagged, timestamped candidate layer that later training/token lifecycle code can promote, merge, or reject.

- **Used by:** front.py

### `projects/miniapex/src/miniapex/self_trainer.py` (251 lines)

SelfTrainer: generates soft training targets from the network's own confident gate outputs. When the network produces a consistent gate pattern for an item across several passes, that pattern becomes a soft BCE target for the next training step on that item. This is the self-training loop: the network refines its own representations without requiring external labels for the concept gate layer. User Intention Notes: "The network can use its own output as a training target." The mechanism: EMA of gate outputs per item. Confidence = how far the EMA has moved from 0.5 (uncertain center). High-confidence EMAs become soft targets. The soft-target loss is added as an auxiliary term in concept training. Design — Clean: SelfTrainer holds no references to the model's parameters — it only reads gate outputs (detached from the computation graph) and returns a loss tensor.

- **Used by:** MiniAPEX/src/miniapex/concept_trainer.py, trainer.py
- **Uses:** model.py (ConceptLoop, ApexSystem — for gate output shape) torch (EMA computation, BCE loss)

### `projects/miniapex/src/miniapex/trainer.py` (119 lines)

train holo + tori ApexLoop on reconstruction; log PSNR AND the convergence-loop stats (concept/action depth + energy) every epoch; save every model every batch; write recon samples + a live progress feed.

- **Used by:** run_train.py, gui.py
- **Uses:** model.py, viz.py, uhe.data.dataset (build_dataloaders), uhe.config

### `projects/miniapex/src/miniapex/training_pressure.py` (114 lines)

Per-item adaptive training pressure records. This is the first concrete active/grok layer: it tracks loss, accuracy, confidence, and persistence so later loaders can sample stubborn or low-confidence items more often.

- **Used by:** future trainer sampling / active-grok loops

### `projects/miniapex/src/miniapex/viz.py` (72 lines)

compose [ORIGINAL | HOLO | TORI] reconstruction panels for the GUI. The ApexLoop returns (out, aux); we render `out` reshaped to the fitted grid.

- **Used by:** trainer.py, gui.py
- **Uses:** uhe.data.modalities (pixel_target_from_bytes), PIL

## Tests

- `projects/miniapex/_retired_phantom_tests/test_001.py` - 
- `projects/miniapex/src/miniapex/tests/test_front.py` - 
- `projects/miniapex/tests/conftest.py` - Test-path setup for running MiniAPEX from the APEX workspace root.
- `projects/miniapex/tests/test_discovery_growth.py` - 
- `projects/miniapex/tests/test_lifecycle.py` - 
- `projects/miniapex/tests/test_miniapex.py` - 
- `projects/miniapex/tests/test_pair_bank.py` - 
- `projects/miniapex/tests/test_popup_canonical.py` - Canonical tests ensuring the popup block behaves as expected within the ApexSystem.
- `projects/miniapex/tests/test_training_pressure.py` - 
