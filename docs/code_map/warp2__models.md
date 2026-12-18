# `warp2/models`

33 files of code (6,186 lines), 25 test files (3,014 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/models/__init__.py` (14 lines)

What actually does the work. Which model is chosen, what it is told, what is done with what it says, and how its standing changes afterwards.

- **Used by:** the loop, which takes its worker from here.
- **Uses:** nothing at import time, by design.
- **User intention:** The tag network's weights are the scoreboard, and the same mechanism picks a model — "find the best by use", "well use and how well it did".

### `warp2/models/airllm.py` (137 lines)

Layer-by-layer sequential transformer execution for running large models on limited VRAM (e.g. 15x VRAM reduction at ~0.14 tok/s). Honors Andrew's trade: correctness over speed, making latency honest and parent-bounded.

- **Used by:** warp2/models/worker.py, warp2/models/fleet.py, warp2/run.py
- **Uses:** (stdlib) json, logging, os, pathlib, time; torch/airllm (optional)
- **User intention:** "There is an open source python library that allows the use of bigger models run on smaller computers and we need to use it... so we can start to use bigger models." And: "taking a longer time is fine, the correct results are what we are looking for, not for it to be fast."

### `warp2/models/analysis.py` (323 lines)

Model Analysis: behavioral fingerprinting, performance inflection point detection, causal attribution to training events, and prescriptive remediation paths.

- **Used by:** warp2/train/ (targeted remediation), warp2/models/fleet.py; the observer GUI and the loop.
- **Uses:** warp2/store/store.py (receipts and facts), warp2/util.py; the training_round facts warp2/train/runner.py writes.
- **User intention:** "Model analsis. We have enough data to clasify models in a number of ways from their actions and define points where they change and trace back that change to the training of individual things. This will go with the weighting of training to define what a model lacks and give some path through previous action to get there or at least a educated guess of sorts."

### `warp2/models/backends.py` (592 lines)

How to reach a model that actually exists. One shape — a callable that takes a prompt and returns text — and two ways of producing one.

- **Used by:** whoever assembles the fleet on a machine that has models — the launcher (piece 8), and Andrew by hand.
- **Uses:** warp2/settings.py, warp2/record/children.py, warp2/models/inference.py (its ABSENT exit code only), warp2/room/split_load.py (where a direct model's layers go), warp2/house/held_small/{door, text_base}.py (a direct model filled from its small form, only when one is loaded), a Patience (warp2/models/patience.py) handed in by the roster; stdlib json, socket, urllib. NOTHING ELSE — a backend that needs a library the machine does not have is a backend that cannot be tried.
- **User intention:** The models run locally. Nothing here may assume a network beyond the machine itself, and nothing here may be required for the rest to be testable — which is why every one of these is optional and injected. 2026-11-09 17:45 / 18:37 (BUILD_LOG 1482): a direct model is loaded to fit what the machine has free - card, memory, or a layer at a time from disk ("splitting the way air llm does").

### `warp2/models/backup.py` (136 lines)

Original-form weight manifest preservation for internal models. Before a model specializes or mutates, its original form is fingerprinted (SHA-256 streamed + size) to enable drift detection and guaranteed recovery.

- **Used by:** warp2/train/original_form.py (called by warp2/train/runner.py before and after every training round).
- **Uses:** (stdlib) hashlib, json, os, pathlib; warp2.util.
- **User intention:** "They should have a back up of their original form and that needs to work with the hydrated forms but that is it."

### `warp2/models/exchange.py` (195 lines)

local durable work envelopes for tool-hosted outside models.

- **Used by:** roster external backend; external MCP/CLI; loop guidance ingestion.
- **Uses:** atomic writes, cross-process locks, the stop flag; stdlib JSON/time.
- **User intention:** a larger model can work or guide without being installed locally.

### `warp2/models/fleet.py` (450 lines)

The models available, their standing per kind of work, the choice between them, and HOW MUCH PROMPT EACH ONE CAN BE GIVEN. A model is a named way of producing an answer, judged by what it has actually produced.

- **Used by:** warp2/models/worker.py, which asks it who should do this; warp2/parts/reliable_size.py (answer_room — how much a model says it can write).
- **Uses:** warp2/train/outputs.py (every answer kept — `outputs`, set by warp2/models/roster.py), warp2/store/tagnet.py (the weights are the SAME mechanism the tag network uses), warp2/record/deadline.py (cost is measured seconds), warp2/settings.py, warp2/tags/lookups.py (scoped delivery).
- **User intention:** "add weights to tagnet configurations that way it can find the best by use" — "well use and how well it did". A model is a configuration of the same kind, so it gets the same scoreboard rather than a second one.

### `warp2/models/free_card.py` (99 lines)

Asks Ollama to put down every model it is holding on the graphics card, so a training round or a check that needs the whole card gets it. Ollama keeps a model loaded for a while after its last answer; that is right for work that asks again soon, and wrong for the one step that needs the card to itself. Nothing is lost — the next ask loads the model again.

- **Used by:** warp2/train/runner.py (before a training round), warp2/train/candidate_check.py (before a check child loads a model).
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (its open-Eye registry, only if it is already loaded); torch (only to let the card's cache go); stdlib gc, json, sys, urllib.
- **User intention:** 2026-09-24: the training round ran out of card memory ("CUDA error: out of memory") right after a 9B model had answered, and "we need to get the models working" — each step must be able to use the machine it runs on. BUILD_LOG 2890: the decision points' parts of the Eye are let go with it (warp2/decide/registry.py let_go_everywhere); they held the Eye alive, so putting it down freed nothing.

### `warp2/models/harvest.py` (207 lines)

What there is to learn from, and whether there is enough of it. It gathers proven work into examples and REFUSES to produce a dataset when what it found would teach the wrong thing.

- **Used by:** warp2/run.py (`harvest`). NOT by a trainer — there is no trainer here, and this file is the reason.
- **Uses:** warp2/store/store.py, warp2/store/formed.py (the served size), warp2/util.py, warp2/settings.py.
- **User intention:** The models are on his machine and they should get better at the work by doing it. WHY THERE IS NO TRAINER HERE. WARP trained extensively — 2.0 GB of LoRA adapters across three models, up to epoch 107, one preserved as `build.diverged_20260814`. It trained them on 402 rows that were **82% examples of failing**, with **20 rows out of 402** actually bound to a verified artifact, and its final harvest recorded `{"failed": 132, "passed": 1}` while marking four skills "ready".

### `warp2/models/inference.py` (165 lines)

Model loading and generation in an interruptible child process.

- **Used by:** models/roster.py through the watched command backend; models/backends.py reads its ABSENT exit code.
- **Uses:** models/backends.py, models/airllm.py, models/still_here.py, models/yes_no.py (--chance: a yes/no answer read from token chances), room/ollama_room.py (room made for the model first - BUILD_LOG 1481); stdlib JSON and argparse.
- **User intention:** model work cannot hold the entire warp or outrun ALL_STOP. 2026-11-09 17:45: "adapt this to ... all of the models with a splitting the way air llm does" - an Ollama model is loaded only when the room has space for it, and kept after only while it still has (BUILD_LOG 1481).

### `warp2/models/internal.py` (48 lines)

ONLY THE WARP'S OWN MODELS. With "internal_only": true in models.json, every model runs inside the WARP's own processes, from its own files (Hugging Face folders loaded by warp2/models/inference.py through warp2/room/split_load.py), where its memory is measured, fenced and given back. Nothing asks an outside model server (Ollama), whose memory the WARP can neither see as its own nor bound. A missing or unreadable roster is not internal-only, as before.

- **Used by:** warp2/models/roster.py (Ollama entries are not enlisted), warp2/models/lifecycle/tend.py (nothing is pulled into Ollama), warp2/ask/subconcepts.py (the guesses are asked of internal models), warp2/ask/visual.py (no Ollama picture readers).
- **Uses:** models.json ("internal_only" at its top), warp2/record/kept_file.py; stdlib pathlib.
- **User intention:** "we should not use ollama we need to use only internal models from this point that way we have better control of the ram use of the program." (BUILD_LOG 1483.)

### `warp2/models/leases.py` (251 lines)

Leases: what is held, how much of the machine it needs, and until when. Admission has three answers, expiry is a property of the lease rather than a job that sweeps, and a grant for less than was asked names itself.

- **Used by:** warp2/work/loop.py (heavy work takes one), warp2/run.py (`window` says who is holding the machine).
- **Uses:** warp2/models/machine.py, warp2/store/store.py, warp2/util.py, warp2/settings.py. NOT warp2/record/locks.py — see below.
- **User intention:** "One process or thread holds the GPU or heavy lease at a time", and "never let a model quietly crawl on CPU while the record calls it a generation attempt — a degraded run must name itself." WARP's lease layer was 157 lines that never wrote its phase file, never took a lease and recorded no device decision in 1,517,274 records — while the machine's real contention left 37,983 abandoned lock files. WHY THIS IS NOT record/locks.py: a lock answers "may I go now" and blocks.

### `warp2/models/legacy.py` (54 lines)

Legacy seats: base or restored models standing in for tasks that have no proven specialist yet. Legacy routes work in human-readable hydrated forms and are always explicit — never pretending a legacy model is a specialist.

- **Used by:** warp2/models/roster.py (legacy_seats: offered in `models find`).
- **Uses:** (stdlib) pathlib, os, typing; warp2.util.
- **User intention:** "See if we can get the old models back in there or put new legacy models for every task in case there is no trained dehydrated token model for a task."

### `warp2/models/lifecycle/__init__.py` (22 lines)

The fleet's life: find new models, try them on everything, and retire the ones the record shows are not worth keeping — compressed, with their scores kept, and the worst cleared out when the space is needed.

- **Used by:** warp2/work/side/models_life.py (the loop's turn for it).
- **Uses:** warp2/models/lifecycle/{ollama,worth,scout,cold,roster_edit, pull,tend}.py.
- **User intention:** "we need to add in a system to look for new models to add in the mix and try with everything along with a system to remove models that are deemed not worthy to keep." Downloads: "Download by itself". Retired files: "Compress the file and keep the scores and have it get rid of the worst of those when it needs space".

### `warp2/models/lifecycle/cold.py` (104 lines)

Where retired models go: their weights compressed, their scores kept for good. When space is needed, the lowest-scoring weights are cleared first; their scores stay.

- **Used by:** warp2/models/lifecycle/{tend,pull}.py.
- **Uses:** warp2/record/stop.py (runtime_dir — off OneDrive), warp2/util.py; stdlib gzip, json, shutil, pathlib.
- **User intention:** "Compress the file and keep the scores and have it get rid of the worst of those when it needs space".

### `warp2/models/lifecycle/house_scout.py` (168 lines)

MODELS THE HOUSE ITSELF COULD RUN, FOUND ON THE HUB AND JUDGED BY THE LAYER. The older scout looks for GGUF files for Ollama and refuses a model whose whole file is bigger than the card; the house holds no GGUF and never holds a whole model at once, so neither test fits it. This one: - takes only a licence the fetcher would accept (the same frozen set), so nothing is found that would be refused at the door; - takes only an architecture THIS TREE CAN ACTUALLY LOAD: the repository's own config.json names its model type, and a type the installed transformers does not know cannot be loaded at all. Found the hard way on 2026-12-18: Qwen3.5-9B was fetched whole, 18 GB, and then refused with "Transformers does not recognize this architecture" (`qwen3_5`, transformers 4.57.6).

- **Used by:** warp2/models/lifecycle/tend.py (the fleet's turn, while only internal models are used).
- **Uses:** the Hugging Face Hub API (public, read-only); warp2/house/fetch_model.py (OPEN_LICENCES, weights_wanted - the same licence rule and the same choice of weights the fetcher itself makes); warp2/models/lifecycle/scout.py (TERMS, _get); stdlib json, re, urllib.
- **User intention:** "We should have the ability to run models from the warp itself instead of Ollama, and that should be cycling through models." 20:47: "Build it to be able to take anything and judge by the layer." 2026-09-23: "look for new models to add in the mix and try with everything along with a system to remove models that are deemed not worthy to keep."

### `warp2/models/lifecycle/ollama.py` (83 lines)

The few things asked of the local Ollama server: which models it holds and how big, where a model's weights file is, pulling one, and deleting one.

- **Used by:** warp2/models/lifecycle/{tend,pull,cold}.py.
- **Uses:** stdlib json, os, pathlib, urllib.
- **User intention:** the fleet finds and drops models by itself; Ollama is where most of this machine's models live.

### `warp2/models/lifecycle/pull.py` (128 lines)

The slow half of the fleet's life, in a process of its own so the loop never waits on it: pulling a new model (gigabytes), fetching one into the house itself and keeping it small, or retiring one (compress its weights into the cold store, then delete it from Ollama). Every step is a line in its status file; the last line says how it ended.

- **Used by:** warp2/models/lifecycle/tend.py, which starts it as its own process and reads what it writes.
- **Uses:** warp2/models/lifecycle/{ollama,cold}.py; warp2/house/fetch_model.py and warp2/house/held_small/door.py (a house fetch and its small form); stdlib json, sys.
- **User intention:** the machine's own work is split up, so it never holds the whole loop — "just not if it is on its own work".

### `warp2/models/lifecycle/roster_edit.py` (104 lines)

The two changes the fleet's life makes to models.json: add a model to try, and retire one — never delete an entry, so what was tried stays written.

- **Used by:** warp2/models/lifecycle/tend.py.
- **Uses:** warp2/models/roster.py (ROSTER — the file's name), warp2/util.py.
- **User intention:** which models exist lives in a file he can read and edit, not in code.

### `warp2/models/lifecycle/scout.py` (93 lines)

Finds GGUF models on the Hugging Face Hub that this machine could run and has not tried, most-downloaded first, and names each the way Ollama pulls it: hf.co/<repo>:<quant>.

- **Used by:** warp2/models/lifecycle/tend.py.
- **Uses:** the Hugging Face Hub API (public, read-only); stdlib json, urllib.
- **User intention:** "look for new models to add in the mix".

### `warp2/models/lifecycle/tend.py` (326 lines)

One turn of the fleet's life, in this order: finish reading any job in flight; retire a model the record shows is not worth keeping; enlist a model Ollama already holds that the roster does not; and only then, with nothing in flight and no candidate still being tried, scout the Hub and start pulling one new model. One job at a time, never waited on. WHILE ONLY INTERNAL MODELS ARE USED the middle two are skipped (there is no Ollama to enlist from or pull into) and the scout is the HOUSE scout instead: a repository the house itself could run, judged by the layer and fetched into the house's own store, then kept in its small form. Before 2026-12-17 the turn simply said "nothing" there, so the fleet never cycled at all while internal_only was set.

- **Used by:** warp2/work/side/models_life.py (ModelLifeStep — one turn).
- **Uses:** warp2/models/lifecycle/{ollama,worth,scout,cold,roster_edit, pull}.py, warp2/models/sizing.py (probe_cuda — how big the card is), warp2/record/processes.py (so ALL_STOP reaches the child), warp2/util.py; stdlib json, shutil, subprocess, sys.
- **User intention:** "look for new models to add in the mix and try with everything along with a system to remove models that are deemed not worthy to keep." 2026-11-09 18:49: "we should not use ollama we need to use only internal models" - with "internal_only" in models.json nothing is enlisted from or pulled into Ollama; retiring still runs (BUILD_LOG 1483). 2026-12-17 20:14: "We should have the ability to run models from the warp itself instead of Ollama, and that should be cycling through models."

### `warp2/models/lifecycle/worth.py` (77 lines)

Whether each model is still learning, worth keeping, or not worth keeping, read from the fleet's own scoreboard. Nothing here is a new opinion: the lines are the ones Fleet.eligible already uses to hold a model back.

- **Used by:** warp2/models/lifecycle/tend.py.
- **Uses:** warp2/models/fleet.py (Fleet.standing — each model's measured trials and performance for each kind of work).
- **User intention:** "remove models that are deemed not worthy to keep."

### `warp2/models/machine.py` (83 lines)

What this machine actually has, read honestly, with "unknown" as a real answer rather than a guess dressed as a number.

- **Used by:** warp2/models/leases.py (admission needs to know what there is), warp2/run.py (`window` says what the machine has).
- **Uses:** stdlib os; warp2/settings.py. Checkpoint/CUDA sizing lives in warp2/models/sizing.py and is invoked only when a person asks.
- **User intention:** "Never let a model quietly crawl on CPU while the record calls it a generation attempt — a degraded run must name itself." WARP's old device layer recorded ZERO decisions in 1,517,274 ledger records. The ordinary endpoint/command path still needs no local probe; `machine size|probe` now exposes it for direct checkpoints without making torch a dependency of the rest of the tree.

### `warp2/models/model_customizer.py` (48 lines)

One model's own record for the trained weigher: its flaws, pass rates, and the build blocks the gate judged.

- **Used by:** warp2/train/learned_weight.py (get_fingerprint: the model's own flaws and pass rate, and the judged blocks it reads).
- **Uses:** warp2/models/analysis.py, warp2/train/training_blocks.py.
- **User intention:** Feed the training blocks and each model's flaws into the trained weigher; the training text stays verified code only.

### `warp2/models/patience.py` (204 lines)

How long to wait on each model, learned. A model is never ended for being slow — only for going silent (its "still here" lines stop) or for passing the far outer bound. Each time a model is ended one of those ways, the wait it gets next time doubles. When it answers, the wait that worked is kept. Kept in state/models/patience.json so it survives a restart. THE REACH GROWS TOO (BUILD_LOG 2247). One call may wait no longer than the model's reach - 600 s to start (MAX_CALL_SECONDS), so no call holds the live loop for hours at once. A model ended AT its reach gets twice the reach next time, and the reach that worked is kept. Before, the reach was a fixed 600 s: granite-4.1-3b needs ~610-700 s from a cold load and was cut at 600 s on 30 asks (its whole had doubled to 2e13 s, unused), so its answer was lost every time, 10 minutes each. AND IT COMES BACK DOWN TO WHAT WORKED (BUILD_LOG 2342).

- **Used by:** warp2/models/roster.py (hands one to each model it enlists), warp2/models/backends.py `command_model` (asks it how long to wait, and tells it how the wait ended).
- **Uses:** warp2/record/heartbeat.py (SILENT_SECONDS, the starting silence), warp2/record/supervisor.py (MASTER_SECONDS, the starting whole bound), warp2/util.py (atomic write), warp2/record/locks.py (one writer at a time across processes); stdlib json.
- **User intention:** 2026-09-24: "there should not be a time out, just a check to make sure it is still running — and if there really has to be one make it adaptive, so if everything fails then it tries again with more and more time until something does not fail."

### `warp2/models/roster.py` (458 lines)

The one file that says which models this machine has and how to reach them, and the assembly of a working worker from it.

- **Used by:** the loop, which asks for a worker at boot and gets one if this machine has models; Andrew, who writes the roster file; warp2/work/side/chat_child.py (the chat turn's child: models only).
- **Uses:** warp2/models/patience.py, warp2/models/turn_wait.py, warp2/record/heartbeat.py, warp2/models/{fleet,worker,backends,legacy}.py, warp2/util.py, warp2/parts/ (the worker builds new files in parts; warp2/parts/reliable_size.py — how big an answer each model has proven it can write), warp2/gate/import_table.py, warp2/train/outputs.py (the record every answer is kept in).
- **User intention:** The models are on his machine and nowhere else. Which ones exist is a fact about the machine, not about the system, so it lives in a file he edits rather than in code somebody has to change. 2026-11-09 18:49: "we should not use ollama we need to use only internal models" - with "internal_only" in models.json, an Ollama entry is skipped with its reason (warp2/models/internal.py; BUILD_LOG 1483).

### `warp2/models/sizing.py` (237 lines)

Sizes the checkpoint and the actual requested sequence before loading it, reports the KV share separately, and says whether the available GPU fits.

- **Used by:** warp2/run.py `machine size|probe`; future direct-weight backend.
- **Uses:** warp2/settings.py; stdlib json, math, pathlib. Torch is optional and imported only by `probe_cuda` when no test double is given.
- **User intention:** "GPU is the primary compute target; CPU is last-resort fallback." Never let a model quietly crawl on CPU while the record calls it a generation.

### `warp2/models/still_here.py` (85 lines)

While a model is working, says "still here" on the child's output every few seconds — but only while the thing doing the work is really there. For an Ollama model that means Ollama's server still answers; for a model run in this process it means the process is alive. The parent watches for these lines and ends the child only when they stop.

- **Used by:** warp2/models/inference.py (the child that asks one model).
- **Uses:** stdlib only (threading, time, urllib).
- **User intention:** 2026-09-24: "there should not be a time out, just a check to make sure it is still running." A slow answer is still an answer; only a model that has stopped running is ended.

### `warp2/models/tag_door.py` (166 lines)

THE MODELS USE NOTHING BUT DEHYDRATED TAGS AND GIVE OUT NOTHING BUT DEHYDRATED TAGS. Whatever part of the warp asks a model, what reaches the model is tags: facts of the KG as they are already written for models ([[relation object] subject], [[attr value] subject]), a file or a long text as one signature in a tag ([[code ```...```] python]), a path as [path x], every other line as [[say "..."] prompt] - with the key to the form and the form the answer must take. What the model gives back is read as tags only: a file as [[file ```...```] path], words as [[say "..."] answer], a JSON answer as [[json ```...```] answer], facts as facts. Anything in the answer that is not a tag is not taken. The tags are then unfolded into what the part that asked reads (a file with its path, words, the facts as tags) - unfolded as they are about to be used.

- **Used by:** warp2/models/roster.py (every model the warp holds is enlisted through this door - its ask and its chance), warp2/house/ door_lessons.py (as_answer_tags, tags_in: what the LoRAs teach).
- **Uses:** warp2/tags/dehydrate.py (the dehydrated tag form models read and write: trees, block, tag_text, KEY).
- **User intention:** "All of that needs to go into the models in dehydrated forms when it's used. No model in the warp should use anything but dehydrated tags. It should give out nothing but dehydrated tags. That is the reason why the [LoRAs] were put back in. It was not to make the models better. It was to make the models work with the dehydrated tag system."

### `warp2/models/turn_wait.py` (68 lines)

Work that has said its model asks keep to the turn it runs in: there, a house ask waits no longer than what is left of the turn, and an ask made after the turn has ended is not sent. Everywhere else the wait is the model's learned patience, as before. Why (BUILD_LOG 2423): on 2026-11-29 one train_chat turn, given 600 s, ran over 40 minutes: granite-4.1-3b, streamed from the book at about 58 s a token, took 581 s and 578 s for 10 tokens each, and the turn's end was only looked at between asks.

- **Used by:** warp2/models/roster.py (_house: each house ask's wait); warp2/chat_learning/simulate.py (converse: its asks keep to the turn); tests.
- **Uses:** projects/behemoth_eye/eye/turn_clock.py (the turn's clock).
- **User intention:** "if there really has to be one make it adaptive" - the wait stays the learned one; the turn only shortens it.

### `warp2/models/wheel.py` (189 lines)

The Rotating Wheel & Cold Model Lifecycle Engine (ModelWheel). Benchmarks candidate models against a baseline, preserves sub-baseline or inactive weights in cold storage (state/archive/cold_models/), and rotates them back for periodic complexity and confidence diversity evaluation.

- **Used by:** warp2/run.py (wheel commands), warp2/models/fleet.py, tests.
- **Uses:** (stdlib) json, logging, os, pathlib, shutil; warp2.util.
- **User intention:** "We need to have the system pull models that are new to see if they could be better and deep store models that hit less than a base line of common models. This needs to be a rotating wheel that pulls in models and stores ones that are no longer useful but still keep use in a stored form to where we can pull them out for occasional complexity and confidence testing."

### `warp2/models/worker.py` (799 lines)

The worker. Chooses a model by weight, builds the one thing that model sees — cut to the window the roster says it has — reads back the files it proposed, and escalates once, only when escalating plausibly helps.

- **Used by:** the loop, which calls it with a unit of work and its context.
- **Uses:** warp2/models/fleet.py, warp2/gate/contracts.py (what the model is TOLD is what it will be judged by), warp2/settings.py; a `rank` handed in by warp2/work/loop.py (the gate_accepts action model); a PartsBuilder (warp2/parts/) and a ReliableSize (warp2/parts/reliable_size.py) handed in by warp2/models/roster.py; warp2/work/patch.py (merged_into — parts folded into their file); a Giver (warp2/given/giver.py) handed in by warp2/work/loop.py, and warp2/given/parts.py (the skill parts it may hold, and the sub-task a unit is).
- **User intention:** "what the model sees is a lign of pure intention without the gruff of lauange." The prompt is the obligations and the context, and nothing else.

### `warp2/models/yes_no.py` (73 lines)

The chance a model gives "yes" over "yes" and "no" at the first word of its answer, read from the token chances the local service returns. A verdict read this way cannot be unreadable: there is no text to parse, only how likely the model finds each fixed option. None when the service gave no token chances, so the caller can fall back to the text path and say it did.

- **Used by:** warp2/models/inference.py (--chance: a yes/no question read from the token chances), warp2/make/judges.py through the fleet's `chance`.
- **Uses:** (stdlib) math, re.
- **User intention:** "JUDGES BY FIXED-OPTION SCORING" — score the fixed options directly so an unreadable verdict cannot happen; keep the text path only where logprobs are not available, and record which path each verdict used. Method: Lin et al. 2024, arXiv 2404.01291 (VQAScore) — the same reading projects/centering_image/yes_chance.py already uses for the picture readers.

## Tests

- `warp2/models/tests/__init__.py` - Makes the models tests a package. Empty on purpose.
- `warp2/models/tests/test_a_chat_ask_keeps_to_its_turn.py` - Inside the chat's conversation a house ask waits no longer than what is left of the turn, an ask after the turn's end is not sent, and a miss at the turn's end does not double the model's wait (BUILD_LOG 2423).
- `warp2/models/tests/test_a_model_cut_at_its_reach_gets_more_time.py` - BUILD_LOG 2247. A model ended at its reach (600 s to start) gets twice the reach next time, and the reach that worked is kept; a model ended before its reach (its whole was smaller) only has its whole doubled.
- `warp2/models/tests/test_an_unchanged_answer_goes_to_another_model.py` - A model that hands back the very file that was already refused has given no new answer. That is the same as giving no file, so the second model is asked - it was not, and the door refused the same bytes again.
- `warp2/models/tests/test_backends.py` - The adapters held to one rule: a model that could not be asked is a different fact from a model that answered badly, and the fleet's scoreboard depends on the two being told apart here.
- `warp2/models/tests/test_discovery.py` - Finding what a machine has, tested against a real server that answers on a real port — because a discovery tested only against a fake would prove nothing about whether it can talk to anything.
- `warp2/models/tests/test_every_model_uses_only_dehydrated_tags.py` - Every model the warp holds is given nothing but dehydrated tags, and only the dehydrated tags it gives back are taken.
- `warp2/models/tests/test_exchange.py` - unattended handoffs stop spending time until a listener returns.
- `warp2/models/tests/test_fleet.py` - The fleet held to WARP's own measurements: the choice is by standing per kind of work, never by size, and a model that does not answer in time is ranked as unusable rather than as untried.
- `warp2/models/tests/test_generation_failures_remain_issues.py` - a failed model call remains a structured issue as well as a diagnostic.
- `warp2/models/tests/test_harvest.py` - Holds the harvest to the one thing it exists for: being able to say no.
- `warp2/models/tests/test_leases.py` - Holds the leases to three answers rather than two, expiry as a property of the lease rather than a job that sweeps, and a degraded run that names itself.
- `warp2/models/tests/test_legacy_seats.py` - A model dropped beside the workspace is offered as a legacy seat, marked as one, and never twice.
- `warp2/models/tests/test_lifecycle.py` - A model is only unworthy when it fails at everything it is for with a capable peer in each; the scout only offers untried models that fit; the cold store keeps scores for good and clears the worst weights first; a turn makes at most one change.
- `warp2/models/tests/test_model_analysis.py` - Tests for Model Analysis: empirical fingerprinting from receipts, inflection point detection, causal attribution to training events, and targeted remediation prescriptions.
- `warp2/models/tests/test_model_customizer.py` - Tests for warp2/models/analysis.py, warp2/models/model_customizer.py, warp2/train/training_blocks.py.
- `warp2/models/tests/test_only_internal_models_are_used.py` - With "internal_only": true in models.json: - no Ollama entry is enlisted (each is skipped with its reason) and the internal ones are; - the fleet's tending enlists and pulls nothing from Ollama, and cycles through models the HOUSE can run instead (Andrew 2026-12-17 20:14); - the sub-concept guesses are asked of internal models only, through their own children; - an empty list of picture readers means none (Ollama is not looked for); - rewriting the roster keeps the setting.
- `warp2/models/tests/test_patience.py` - A model is never ended for being slow, only for going quiet; each time it is ended the next wait doubles; the room that worked is kept; and the Ollama child reads a streamed answer with its window from the roster.
- `warp2/models/tests/test_roster.py` - The roster held to one rule: a machine with no models, or a roster with a mistake in it, still starts.
- `warp2/models/tests/test_served_name.py` - An Ollama entry whose roster name is not the server's name is asked by the server's name.
- `warp2/models/tests/test_sizing.py` - Proves sizing is about exact checkpoint bytes and actual sequence length, and that refusal says what smaller request would fit.
- `warp2/models/tests/test_the_house_cycles_through_models_of_its_own.py` - While only internal models are used the fleet used to do nothing at all: tend.turn() said "only internal models are used" and stopped, because enlisting and pulling both mean Ollama.
- `warp2/models/tests/test_the_wait_comes_back_down_to_what_worked.py` - A model's wait grows while it keeps missing and comes back to what the model needs as soon as it answers (BUILD_LOG 2342).
- `warp2/models/tests/test_wheel_and_backends.py` - Tests AirLLM deadlines and simulated execution, weight manifest backups and drift detection, legacy model discovery, and ModelWheel cold lifecycle.
- `warp2/models/tests/test_worker.py` - The worker held to two things: what the model is shown is exactly what it will be judged by, and the second model is only asked for when asking again plausibly helps.
