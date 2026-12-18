# Running centering experiments

**Path:** `WARP2/projects/centering_image/docs/TRAINING_LOOP.md`

- **Used by:** Andrew and contributors extending the model, training block, readers, and runner.
- **Uses:** `generator.py`, `trainer.py`, `readers.py`, `image_search.py`, `experiment.py`, `controller.py`, `gui.py`.
- **Description:** The executable first baseline, its controls and evidence.
- **User intention:** Generate, read, and train repeatedly on the accumulated block; weight learning by loss analysis; move to the next tag on pass or give up after bounded search recovery.

## What happens

The runner begins with unseen subjects from a shuffled vocabulary of twenty common visual subjects. After that, it asks the local `qwen3:1.7b` model for new subjects; if that fails, it combines objects and settings locally. It keeps choosing subjects in continuous mode (`tasks: 0`). The actual random seed and source-file hashes are saved at run start. A fixed subject is optional. Each subject is a formed Eye tag with stable identity and self-describing data. `NestedTagInput` validates and projects it directly; these tags occupy the input role of tokens without introducing a separate text tokenizer.

The initial generator is a small RGB raster model, one actual Eye `NetworkPair` per output channel. It begins with zero learned weights. Smooth exploration varies its generated images; increased exploration follows stalled reader scores. A generated image is saved before being submitted to both local vision models. This reuses the pair and tag substrate, not the Eye's complete multirole architecture. It is a deliberately small, low-resolution baseline, not an already-trained natural-image generator.

Moondream describes the image without receiving the requested subject. Its score is derived from target-word coverage, with target-specific negation discounting. This is explicitly uncalibrated lexical evidence. Qwen receives the image and target and returns its own recognition score and differences. Raw responses, errors, model identities, and timings remain separate. The mean valid score guides training; a missing or failed reader never counts as a successful vote.

The generated image and evidence enter the persistent training block. The block replays every retained example, including earlier subjects and accepted online references. Training changes model parameters; it does not merely select a nicer image. Each round publishes per-example losses and saves a model/block checkpoint together.

## Weighting follows loss analysis

Andrew corrected the initial proposed reuse-count rule:

> It should be done by analysis of how much loss each one produced. The point is to have it have all be learned on in the best way and not get stuck in local minum and that is the reason for the weighting.

Before each block, the adapter measures each example's current loss. The block also measures loss before and after every update and retains the effective training mass spent on that example. Over its last eight updates, it derives positive loss reduction per unit of training. Current loss supplies priority; persistent loss with little reduction supplies a bounded plateau factor, at most doubling priority. Ninety percent of allocation follows that priority; ten percent is uniform coverage so an already-learned example remains represented. Every example is still replayed. The update magnitude is capped at one per example, with a nominal total step budget of eight per block.

These are explicit initial experimental choices, not an assertion that optimal weighting has been found. The idea of prioritizing replay has research precedent, but the current implementation is not a replication of those algorithms: [Prioritized Experience Replay](https://arxiv.org/abs/1511.05952). Loss-based prioritization also has documented limitations: [Understanding and Mitigating the Limitations of Prioritized Experience Replay](https://proceedings.mlr.press/v180/pan22a.html).

The pixel adapter measures reference reconstruction loss and failed-attempt separation loss with a 0.04 mean-square separation margin. Reader scores mix attractive and repulsive contributions. These are training objectives, distinct from reader recognition scores and from independent accuracy. The GUI exposes those distinctions. No independently measured accuracy is manufactured for this baseline.

## Pass, recovery, and give up

Every configured reader must meet the passing threshold on an attempt and a fresh image from the unperturbed learned model. That is a **reader-verified pass**, not a claim of independent proof. A lucky explored output alone does not pass the tag.

After stalled recognition scores, or at the initial attempt limit, online recovery searches Wikimedia Commons once for that tag. It downloads at most two bounded reference images, preserves source URLs and attribution metadata, and asks both readers to assess them. Matching references enter the same block with their scores and provenance. Failed search calls and rejected references are recorded. The additional recovery-attempt budget is separate from the initial budget. Exhausting it records `gave_up`, saves the state, and advances to the next tag.

Initial GUI defaults: continuous new subjects, twelve initial attempts, search after three stalled attempts, six recovery attempts, two replay passes per attempt, 24×24 native RGB output displayed at 384×384, passing threshold 0.85 for each reader, reference threshold 0.5. Resuming a checkpoint retains its saved native resolution and parameters. These choices are configurable in the start dialog or a JSON `Config` file; they are not claimed optimal.

## Your image spaces and feedback

Every subject has its own persistent space in `state/centering_image/spaces`, with an append-only full event history and a compact latest-300-image view. Images remain visible while other subjects train. Selecting a historical image fixes the feedback target; a newly generated image does not silently replace it under the user.

Requests, image ratings and written feedback, and pace changes enter a durable inbox. The worker acknowledges each message and preserves it. Requested images take priority at attempt boundaries, with automatic work deferred. An explicit rating replaces that image's automatic training score, while preserving the original observations and user feedback history; the block then trains and the subject is revisited. Written guidance is also included in the target-aware reader's later evaluation prompt. The pixel adapter still learns through its declared loss, not a general natural-language editing algorithm.

Each subject's pace is independently configurable as a minimum interval between attempt starts. Zero adds no delay. Reader and training duration can make the actual interval longer. Pause and Stop remain explicit overrides. Opening the ordinary GUI automatically ensures a continuous learner is active; `--observe-only` disables that launch behavior.

## Rising standards and retention

The target-aware reader now assesses clarity, shape accuracy, detail and freedom from artifacts against fixed anchors, separately from recognition. Both readers must meet 100% recognition, with quality floors of 50%, 50%, 30% and 50% respectively. Missing explicit quality evidence cannot pass. Every dimension must pass on the attempt and a fresh unperturbed verification image. The lowest quality/recognition evidence also supplies the attempt's training score; block weights continue to depend on measured model loss and loss change.

Three distinct qualified subjects at the current level raise the next task's standard: clarity/shape/artifact freedom by five percentage points and detail by 7.5. Recognition stays at 100%; clarity/shape/detail at 90%, artifact freedom at 95%. A task's standard is frozen while it runs. These are configurable experimental rules, not evidence that quality improves automatically.

The scheduler reserves at most one review start per three completed subjects, after user requests and deferred work. Previously learned subjects become eligible after one hour or five completed subjects, or when the standard exceeds their previous pass level. Successful reviews double the time interval up to 24 hours and extend the subject interval up to 30 completions. Failed subjects return sooner (15 minutes or three completions). Reviews generate a fresh unperturbed image; failure enters the normal generate/read/train/search loop with its bounded give-up. All retained examples also continue participating in every training block.

Each checkpoint includes `curriculum.json`: standards, promotion evidence, subject qualification, regressions and next review times. Older checkpoints import their subjects as unassessed. The GUI's **Standards & reviews** tab shows requirements, current assessments and review dates. `passes_to_raise`, `review_every` and `review_hours` can be set in the run configuration.

## Reuse with other models

`TrainingBlock` uses a `TrainableModel` protocol: `model_id`, `loss_example(example)`, and `train_example(example, weight)`. A model adapter defines its own actual loss and parameter update. The same block can therefore orchestrate other model architectures without assuming their internals. It cannot train an arbitrary inference-only API that exposes no update mechanism.

The image runner additionally expects `generate(tag, destination, seed, exploration)` and `save(path)`. Its default checkpoint loader currently restores `EyeImageModel`; another adapter must supply corresponding restoration before using resume. Complete examples and their loss/exposure history travel with a model checkpoint, so historical training is not reset when continuing it.

## Run and inspect

Open the GUI for automatic continuous learning, use **Start training** for custom settings, or run `python -B experiment.py --config <config.json>`. `--resume <checkpoint-directory>` continues saved Eye weights and the accumulated block. The worker holds an OS file lock to prevent concurrent trainers in the same state directory. The GUI remains a separate process. Pause is honored at training and network-wait boundaries; Stop is honored during reader waits and saves a checkpoint. Network calls have finite timeouts.

Each run retains generated images, verification images, downloaded references and source metadata, complete `evidence.jsonl`, configuration, and paired model/block checkpoint directories. The compact GUI snapshot shows the most recent 300 block rows and 100 activity entries; the full record remains on disk. Checkpoint directories ending in `.pending` are incomplete and must not be resumed.

The HTTP integrations follow the documented [Ollama image-bearing chat API](https://docs.ollama.com/api/chat), [Ollama vision support](https://docs.ollama.com/capabilities/vision), and [MediaWiki imageinfo API](https://www.mediawiki.org/wiki/API:Imageinfo).

## Persistent unfinished queue and file-lock recovery

Attempt and search budgets now bound a training visit, not the lifetime of a subject. Unfinished subjects retain `retry_queued` status and are revisited in oldest-visit order until each reader scores exactly 1.0 and the quality requirements pass on both generated and verification images. User requests retain priority. Finite runs save the unfinished queue for continuation; the ordinary continuous run keeps working. Earlier lower-threshold qualifications are invalidated on migration. Reader scores remain reader judgments, not independently established accuracy.

Atomic monitor and image-space replacements retry transient Windows permission locks. If monitor publication remains locked, training continues and records `monitor_publish_delayed`; the heartbeat retries publication. Other persistent storage failures still surface as errors.
