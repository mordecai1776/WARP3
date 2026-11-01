# CENTERING_IMAGE

**Path:** `WARP2/projects/centering_image/README.md`

- **Used by:** Andrew, project contributors, and WARP2.
- **Uses:** `docs/CENTERING.md`, `docs/FIRST_EXPERIMENT.md`, `../behemoth_eye/apex/core/`.
- **Description:** A project for testing centering training through image generation on the Eye's model structure.
- **User intention:** Build a system we can experiment with, establish what the training actually does, and return useful components to the Eye.

## Purpose

Train on the model's own generated attempts. Combine the partial evidence supplied by readers, including derived differences when readers do not supply scores, to guide further training until the requested subject can be produced to a declared accuracy. Measure both success and failure rather than assuming the method works.

Recognition guiding creation is one experimental path. It is not a claim that this exhausts centering's possible uses. The blank-generator case is an explicit experiment to investigate, not an established capability.

## Open the interface

Double-click `run_gui.pyw`, or run `python -B gui.py` from this project folder. Opening the program automatically continues learning from the latest saved model and block, or starts an untrained model if none exists. The default subject count is **0: continuous**. Passing or giving up on one subject leads to another; the curriculum does not end after a fixed batch. **Start training** opens configurable budgets and reader choices. `python -B gui.py --observe-only` opens history without starting a worker.

Use **Your images** to request an image, select a subject's separate image history, rate the selected image from 0–100, and describe what should change. Requests take priority at an attempt boundary. Feedback changes that exact example's training evidence, trains the accumulated block, and queues the subject for another attempt. Each subject has its own **Pace**, the minimum seconds between attempt starts; 0 means as fast as reading and training permit. Changing pace does not change any other subject's setting.

Both the live preview and **Your images** show a generated image only after every configured reader returns a valid recognition score of exactly 100%. Approval belongs to that specific image; an average score, human rating, missing reader, or older record without complete approval cannot reveal it. Unapproved images remain recorded for training and their history entries remain selectable, but their pixels stay hidden. Reader approval is a model judgment, not proof of perfect image quality.

Caption-derived word coverage remains training evidence, but cannot grant approval or qualify a subject as passed. The current caption-only Moondream adapter therefore cannot satisfy the approval gate: a run requiring it will keep images hidden. To earn approval, every required reader must supply an explicit recognition score. Research now also runs before user-requested subjects and resumed reviews, reusing references already fetched in the current run.

The observer refreshes once per second and reads state in a background worker. **Pause**, **Resume**, and **Stop** control the selected run. Closing the window leaves training running. Stop saves the model and accumulated block. **Open run files** opens the evidence folder; **Project notes** opens the centering definition. A new run can continue a selected checkpoint and its complete training history.

Python with Tk, NumPy, and Pillow is required (all present on this machine). The default readers are local Ollama vision models `moondream:latest` and `huihui_ai/qwen3.5-abliterated:9b`. The runner publishes through `monitor.publish`; see `docs/MONITOR_PROTOCOL.md`. Run outputs belong to `WARP2/state/centering_image/`. See `docs/TRAINING_LOOP.md` for the implemented algorithm, loss weighting, adapter contract, and experimental limits.

## Starting structure

Use BEHEMOTH_EYE as the model foundation. Its inspected source includes positive/negative network pairs with smooth gates (`pair_unit.py`), deep lanes (`deep_lane.py`), competitive prime space (`prime_space.py`), energy accounting (`energy_ledger.py`), activation cycles (`activation_cycle.py`), and checkpoints (`checkpoint_store.py`). Its architecture manifest defines the larger structure.

Reuse those source components by import where their contracts fit. Verify each component's behavior before composing it into the experiment. Image-specific input/output and reader adapters belong here; reusable model and training improvements should have one canonical implementation that the Eye can use. Do not silently replace this base with an unrelated image model.

The existing pair update is not evidence that centering has been implemented. The old manifest's centering definition is superseded for this project by Andrew's explanation in `docs/CENTERING.md`.

## Pieces to build

1. An image-producing model based on the Eye's pair structure, with inspectable initial state and restorable weights.
2. Reader adapters that retain raw observations, identities, versions, explicit measurements when present, and disagreements.
3. Evidence derivation and combination that retain each observation's contribution and uncertainty.
4. A centering trainer that uses generated attempts and their evidence to update model parameters across attempts and tasks.
5. An experiment runner recording images, evidence, parameter changes, costs, checkpoints, and independent accuracy measurements.

The first experiment proposal is in `docs/FIRST_EXPERIMENT.md`. The initial native pixel-pair model, two real vision-reader adapters, accumulated loss-weighted training block, online reference recovery, bounded curriculum, checkpoints, and GUI controls are implemented. This small model is an experimental baseline; the implementation and measured loss changes do not establish general image-generation capability or prove the full centering hypothesis.
