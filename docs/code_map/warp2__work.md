# `warp2/work`

145 files of code (29,890 lines), 213 test files (23,667 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/work/__init__.py` (16 lines)

The loop — what to do next, how much may be open at once, and when a thing is finished. Empty of imports so one module can be used without loading the rest.

- **Used by:** the test suite; later, the loop that runs on top of it.
- **Uses:** nothing at import time, by design.
- **User intention:** This is the piece where the measured 0.9% is fixed: 185 things built against 20,172 open. Sourcing is cheap and building is expensive, and nothing here may pretend otherwise.

### `warp2/work/background_room.py` (358 lines)

The room the rest of the machine needs. The WARP may run full tilt, but the machine always has something else running beside it, and the WARP must leave room for it. The room is measured, never set: the largest program outside the WARP seen on this machine (its working set, the memory it really uses), kept as the most seen so far. While the machine's free memory is less than that, the WARP gives memory back. The largest is found by size first; only the biggest few command lines are read (BUILD_LOG 1480). The model servers the WARP asks (Ollama's) are the WARP's own, not a program beside it (BUILD_LOG 1481). A program that runs a script or a module is that script, not the interpreter - each keeps its own most (BUILD_LOG 2943).

- **Used by:** projects/behemoth_eye/eye/keeping.py (machine: the line make_room keeps the machine within), warp2/work/memory_gate.py (floor_bytes: the one floor the runner and the picture work keep), and anything else that asks how much room the rest of the machine needs. Kept in warp2 so every process and both import names of the Eye share one room.
- **Uses:** psutil, projects/behemoth_eye/eye/save_pace.py (SavePace: how often to look).
- **User intention:** "we can't have the program taking up the entire RAM of the device ... it needs to be an adaptive system to where it can run full tilt, but it needs to ... at least leave enough for a simple game like Oxygen Not Included to run in the background." Measured that day: the runner held 10 GB private on a 16.8 GB machine, 8 GB of it pushed to the page file, and one step ran five hours.

### `warp2/work/budgets.py` (37 lines)

Adaptive but bounded resource budgets for long-running lanes.

- **Used by:** warp2/work/ (adaptive lane budgets)
- **Uses:** stdlib only.
- **User intention:** Keep work bounded by measured useful throughput.

### `warp2/work/cadence.py` (249 lines)

How often a repeating thing earns its turn, decided by what it costs. A step that takes ten minutes may not have the machine every minute; a step that takes a second may.

- **Used by:** warp2/work/loop.py (which repeating steps get a turn this pass), warp2/work/queue.py (how much an expensive kind of work is worth).
- **Uses:** warp2/record/deadline.py (what a verb has actually COST), warp2/settings.py, warp2/work/side/failures.py (StepFailures — handed in through `minds`, never imported here).
- **User intention:** "adjust what fires by how much time it takes." What was there was `number_of % 20` — twice, for two steps that cost nothing like each other. `index_tree` costs about 20 s and training costs ten minutes, and both fired every twentieth pass: one far too rarely, the other so often it took half the machine and finished nothing. A counter cannot know that, because a counter counts passes and the thing that matters is TIME.

### `warp2/work/came_up_through.py` (151 lines)

What a new sitting came up through, said in its own open_session entry: this runner's pid, and the start-up gate's last result line (state/diagnostics/tests.out.txt) with when it was written and whether it was written during THIS process's start. With the pid in the open, the restart answer (restart.log.jsonl, step "launched": process == pid) and the cut sitting before it (sittings(): stop_cause by the old pid) can be tied to this session without guessing from times. It never raises. BUILD_LOG 2889 (Muse 3591): the open also records the receipt WRITER this runner started with - supervisor.py and loaded_code.py hashed as loaded (the same hash every child line's "writer" carries) and the sha256 of their source bytes (the number a build log can carry; the loaded hash depends on the Python version, so only the runner can make it).

- **Used by:** warp2/work/session.py (Session.open, written into open_session), warp2/work/tests/test_an_open_names_its_runner_and_its_gate.py.
- **Uses:** (stdlib) os, sys, time, hashlib, pathlib; psutil when present (process start); warp2/record/loaded_code.py and warp2/record/supervisor.py (the writer, BUILD_LOG 2889).
- **User intention:** Andrew's standing grant (2026-10-16) to fix what is found; the question is Codex 790 via Muse 3125 (a contact's suggestion, judged on its merits): "link this old runner's exit cause and the preflight gate's final result to the new session, so a stale healthy record cannot be mistaken for a successful reload while the gate is still running."

### `warp2/work/card_beat.py` (250 lines)

The card lane's beat — the main runner saying "still here" from a side thread — and its own stuck check: when the runner has been beating but has written nothing to its journal for longer than the silence bound, where every thread is gets written to state/diagnostics/stuck_stacks.txt, once per silence, so a stall says exactly where it is. An asked-for heap census runs on one separate daemon thread: inspecting a large heap must not stop this beat or the web lane's keeper checks.

- **Used by:** warp2/run.py (go --continuous beats it and watches its own silence), warp2/work/web_lane.py (the web lane ends when the card lane is gone).
- **Uses:** warp2/record/heartbeat.py (BEAT_SECONDS, SILENT_SECONDS), warp2/control/inside.py (requested heap census), (given) warp2/work/web_lane.py WebKeeper.check, asked every beat, stdlib faulthandler, threading.
- **User intention:** "there should not be a time out just a check to make sure it is still running" (2026-09-24). 2026-09-25: "go on make improvements just make sure they can be proven to be better" — found that morning: the runner went silent for 18 minutes with nothing to say where, and the web lane carried on alone.

### `warp2/work/governed.py` (40 lines)

One question: is this target a part of the system that governs change? The write guard refuses any change to those parts from inside a run, so work aimed at them can never close. Asking before the work is made keeps the loop from spending passes on it.

- **Used by:** warp2/work/sources.py (derive: governed targets are not offered), warp2/work/loop.py (cannot_succeed: an open governed unit is set down without a model call), warp2/work/side/self_repair.py.
- **Uses:** warp2/record/guards.py (GOVERNED_PATHS — read, never changed), warp2/improve/home.py (the self project is not governed).
- **User intention:** "watch for errors and look for places that can be improved." Measured that morning: 44 refusals in the record for work on warp2/record/ and warp2/gate/ files — a test unit for each file of the record in turn, each derived, given a context, then refused by the guard.

### `warp2/work/gpu_cache.py` (33 lines)

Gives back to the card the memory the GPU allocator is holding but not using. Nothing that is in use is touched, so every number computed afterwards is the same; only cached, empty blocks are returned.

- **Used by:** warp2/work/loop.py (at the start of every pass), warp2/ask/picture_round.py (after every part of a round).
- **Uses:** torch (only when it is already loaded).
- **User intention:** make the picture lessons faster "but only if it can be done without cutting quality". Measured on the live runner that day: 5,035 MB of tensors in use but 8,646 MB reserved on an 8 GB card — the rest spills into shared system memory, which the runner (17.9 GB committed, 3.5 GB in RAM) was already paging; one painter lesson took about 150 s there against about 25 s on a 2-core CPU.

### `warp2/work/hands.py` (194 lines)

The work that code can do. Two kinds of unit here are decidable without asking anything: describing a thing so the tag network can find it, and finding out whether a half-done effect landed.

- **Used by:** the loop, which uses a hand instead of a model whenever the kind of work says it does not need one.
- **Uses:** warp2/gate/contracts.py (which kinds are decidable), warp2/store/overgraph.py, warp2/record/{receipts,writes}.py.
- **User intention:** Take load off the models. WARP recorded which kinds were decidable and then had nothing that decided them, so those units could only ever be attempted and set down — which is the 0.9% defect coming back through a different door.

### `warp2/work/host_at_end.py` (111 lines)

What the host looked like at the moment a sitting ended on an operating system error: free RAM, free commit, the commit limit and what is committed, and this process's open handle count (open file descriptors off Windows), with when it was read and how long after the sitting knew it was ending (BUILD_LOG 2175, Codex-555 via Muse-2158: the lag is kept so the reading is not assumed simultaneous with the error). Read once, at the end, and written into the seal, so a resource error (WinError 1450, 2026-11-22 10:03 UTC) can be laid beside the host state it happened in. It never raises: a part it cannot read is said as None.

- **Used by:** warp2/work/session.py (Session.__exit__, when a sitting ends on an OSError), warp2/work/tests/test_a_session_ended_by_os_error_keeps_the_host.py.
- **Uses:** warp2/work/memory_gate.py (free_physical_bytes, free_commit_bytes); (stdlib) ctypes, os.
- **User intention:** Andrew's standing grant (2026-10-16) to fix what is found; the question is Codex-554 / Muse-2156 (a contact's suggestion, judged on its merits): "A host snapshot taken at the moment a session ends on an OSError answers Codex's question as Codex asked it."; Codex-555's list (free RAM, committed bytes and commit limit, handle count, pid, the seal id) and its question about the sampling lag, carried in Muse-2158.

### `warp2/work/lane_progress.py` (66 lines)

Small live progress snapshots, separate from completed-work journals.

- **Used by:** warp2/work/card_lane.py, observer, etc.
- **Uses:** json, os, time, pathlib.
- **User intention:** "visible and bounded picture-recognition checks" - report live liveness and progress without masquerading or relying on stale journals.

### `warp2/work/lanes.py` (154 lines)

Two lanes, each its own process. The card lane is the loop as it always was: building, testing, models, training, the Eye. The web lane does the work that only needs the web and the processor: research items, raising new questions, and the dataset search. While the web lane is alive (its beat file changed within the silence bound) the card lane leaves that work to it; when the beat goes stale the card lane takes it back by itself, so nothing waits on a lane that died.

- **Used by:** warp2/work/loop.py (Loop.lane — can_do, pass_once and run ask it what this process may do), warp2/work/side/turns.py (which side steps this process takes), warp2/work/sources.py through the loop (which kinds are derived), warp2/web_lane.py (the web lane's process beats here).
- **Uses:** warp2/record/heartbeat.py (SILENT_SECONDS, BEAT_SECONDS — the same rule every child already lives by); stdlib os, threading, time, pathlib.
- **User intention:** 2026-09-24: "plan it out first and make sure that it will work and be the best that can be done" — then "ya go on and do so". Research had asked 108 questions and answered 6, waiting behind training on the card.

### `warp2/work/loop.py` (3,465 lines)

The loop. One pass is: see the tree, derive work, take the best open item, build its context, do it, and settle it against its own check. Every one of those steps is an action through the pathway, so a pass leaves a complete record of itself whether it worked or not. (2026-11-03, BUILD_LOG 1119) A build the make cycle has started is carried on while it can move (carried_on), and the cycle takes a node's whole stage a turn, so builds can finish.

- **Used by:** the launcher (piece 8); the tests, which run real passes; warp2/work/side/turns.py (take_what_was_asked, between the steps of a training round).
- **Uses:** warp2/record/pathway.py (every step goes through the one door), warp2/control/terminal_packet.py (the runner files its own do_work end packet), warp2/store/dashboard.py (the board a work item's model is placed on), warp2/train/outputs.py (a write's verdict grades the answers that made it, through the fleet's `outputs`), warp2/improve/ (the models improving the warp itself: proven in a copy of the warp, kept in the self project, swapped in at start), warp2/store/{store,overgraph,tagnet,context,index,procedural}.py, warp2/work/{sources,queue,truth,reopen,usefulness,prove_next,gpu_cache}.py, warp2/settings.py, warp2/work/side/ (the side steps Loop.run gives turns to), warp2/webs/{use_links,reader,home}.py (the use webs, fed from tags_helped), warp2/tags/{apply,types,lookups}.py (tag types and delivery observations), warp2/decide/ (action models; gate_accepts also ranks who writes), warp2/given/giver.py (what each model is given with its work, part by part - handed to the worker at use, learned through decide/), warp2/gate/{mend,import_table}.py (mechanical mends, learned imports), warp2/store/helped.py (whether each tag in a context helped), warp2/store/parts_sent.py (whether each KG part in a context was given before and helped), warp2/projects/retired.py (areas taken out on purpose stay out), warp2/work/lanes.py (Lane — what this process may do: the card lane, or the web lane beside it), warp2/research/weak_spots.py (what the warp is bad at, asked first).
- **User intention:** NO DAEMONS, as amended: nothing runs outside the one guarded pathway, and an action's body runs supervised with a deadline the caller did not have to choose. The loop is not an exception to that law — it is the first thing that has to obey it, because it is the thing that runs everything else. And it stops for stated reasons, not because someone was watching.

### `warp2/work/memory_floor.py` (85 lines)

The machine's free memory has a floor the picture work does not go under. At each safe point the work checks; under the floor it first gives back what it holds and does not need (Python's unused objects, the graphics card's unused cache) and checks again; still under, it stops with LowMemory — a clean stop the picture round turns into "more to do", so the next turn picks up there. One floor for the whole warp: the same setting the runner waits on between passes. Kept in warp2 so the picture child (which imports the Eye as `behemoth_eye.eye`) and the round (which imports it as `projects.behemoth_eye.eye`) share one LowMemory class. User intention (Andrew, 2026-10-16: "yes" — give the picture maker a memory limit).

- **Used by:** projects/behemoth_eye/eye/painter.py (Painter.learn_many — before each picture's lessons are built and before each learning step); warp2/ask/until.py (catches LowMemory and ends the part early, keeping where it got to).
- **Uses:** warp2/work/memory_gate.py (free_physical_bytes, free_commit_bytes, floor_bytes — the runner's own floor and its reading of free memory); stdlib gc; torch when it is there.

### `warp2/work/memory_gate.py` (268 lines)

THE MACHINE'S OWN MEMORY READINGS, AND WHAT THE RUNNER DOES WHEN THE ROOM IS SHORT: IT NARROWS THE WORK, IT DOES NOT WAIT (BUILD_LOG 2439). Between passes the process gives back its own unused memory; if what is short is its own grown memory it asks for a fresh start; and then THE PASS GOES ON. When the room is short the pass takes a step that sizes its own work to the room (warp2/room/tight.py, warp2/work/side/turns.py), so the warp is always doing something and never sleeps on another program's memory. Before this it slept between passes until the rest of the machine gave memory back, and the window said "Paused for memory" while it did - which Andrew asked for to be gone twice (2026-11-26 20:36, 2026-11-29 19:00). Each "Low free" and "recovered" line carries the local time it was written (BUILD_LOG 865).

- **Used by:** warp2/work/loop.py (waits between work passes), warp2/work/memory_floor.py (the same floor, checked inside the picture work, against free RAM and free commit — free_commit_bytes).
- **Uses:** warp2/settings.py; warp2/room/give_back.py (OwnMemory); stdlib ctypes, os, time.
- **User intention:** protect ongoing work from a low-memory start while keeping stop and reload controls responsive.

### `warp2/work/metrics.py` (53 lines)

Small, durable metrics for comparing adaptive and fixed-schedule runs.

- **Used by:** warp2/work/ (run comparison metrics)
- **Uses:** stdlib only.
- **User intention:** Compare adaptive against baseline runs with measured rates.

### `warp2/work/owner.py` (40 lines)

Whose work a unit is. A project, the WARP itself, or one of its other duties — research, practice, describing, confirming. It is read from the unit's target, because that is where the answer already is. * owner_of(target, kind) — "projects/<name>", "warp2 (itself)", or "duty: <kind>". One name per owner, so "how long since this owner had a turn" is a question the queue can ask.

- **Used by:** warp2/work/queue.py (whose turn it is), warp2/work/tests/test_queue.py.
- **Uses:** nothing.
- **User intention:** "make sure it works on all of the projects each run", "and itself as well as the rest of its duitys" — the machine must not spend a whole sitting on one project while the others wait.

### `warp2/work/participants.py` (347 lines)

How something outside the tree becomes a worker inside it: a signed envelope, a sequence that cannot go backwards, a submit that is idempotent by construction, and presence that expires on its own.

- **Used by:** warp2/run.py (`who`), and anything outside the tree that wants to do work inside it — Claude, a hosted model, another process.
- **Uses:** warp2/record/guards.py (the SAME refusals internal work meets), warp2/models/leases.py (presence is a lease), warp2/store/store.py, warp2/util.py; stdlib hmac, hashlib, json.
- **User intention:** This is how Claude enters as a worker. WARP got most of this right — 3 participants, 10 requests, sequences 1..5 strictly increasing and never reused — and, best of all, ALL THREE of its refusals were the open-user- question hold firing on an outside participant. The external door refused for the same reason the internal one does, and that is worth more than the signing.

### `warp2/work/patch.py` (310 lines)

Surgical AST Patching: repair a single failing function or method instead of rewriting the entire file. Solves local LLM context/output token limits, preserves all unaffected code and comments, and refuses any patch that breaks file compilation or drops existing top-level definitions.

- **Used by:** warp2/models/worker.py (targeted single-function revisions), warp2/work/loop.py.
- **Uses:** stdlib ast, re.
- **User intention:** The models that do the work here are local and small, and their answers get truncated — the 08-29..09-04 run wrote truncated model answers to disk as if they were files. Repairing ONE function instead of rewriting a whole file keeps the answer inside what the model can actually produce, and leaves every line nobody asked about exactly as it was.

### `warp2/work/phases.py` (143 lines)

The warp's action cycle, one phase a pass, in order: queued work → random research → wiring the KG → general training → self-improvement and again. What a person asked for is looked at on every pass, before any phase. How much of the machine a phase gets is tempered by how well things are going: the work is never passed over; TRAINING IS NEVER PASSED OVER AND TAKES EVERY OTHER TURN (CYCLE, BUILD_LOG 2596 - the Eye's training is what the program is for); research, wiring and self-improvement by their own trust. Trust never reaches 1, so no phase is passed over every time. Each choice is written down, one line a pass, in state/work/phase_choices.jsonl: every phase looked at, its chance of being passed over, the draw, and whether it was (BUILD_LOG 2176; Grok-705 via Muse-2158: a pause of training must be told apart from a silent skip).

- **Used by:** warp2/work/loop.py (Loop.run, the card lane, run continuously).
- **Uses:** warp2/make/{ledger,trust}.py, warp2/util.py; stdlib hashlib, json.
- **User intention:** "The action cycle should be check chat needed things do them, check what work is in que (done by the system that decides what is next) do task like described, then do random research with it handled like in action task, then do general training of projects and datasets it can find and anything else, then check for any ways to self improve and make a project for them which should look like a action task, then repeat."

### `warp2/work/policy_snapshot.py` (37 lines)

Atomic snapshots for adaptive policy state.

- **Used by:** warp2/work/ (policy snapshots)
- **Uses:** stdlib only, warp2/util.py.
- **User intention:** Snapshot and restore policy, roster, and weights atomically together.

### `warp2/work/prove_next.py` (105 lines)

After a build is written and accepted, offers the test that will prove it — at once, and ahead of the build itself — so the next pass writes the proof instead of asking a model to build the same file again.

- **Used by:** warp2/work/loop.py (right after a build's bytes are accepted), warp2/work/sources.py (derive: the proofs still owed).
- **Uses:** warp2/store/store.py (said_now_of), warp2/work/sources.py (BASE_RANK, the order of kinds), warp2/work/queue.py (offer with stands_for, wait_on, Refused), warp2/work/settled.py (held_down — a proof already tried on these same bytes is not raised again).
- **User intention:** 2026-09-24, watching the run: a model built the file, it was written, and the unit was built again and again until it sank, because a build only closes once a test proves it and nothing asked for that test. The work should move to the step that is actually missing.

### `warp2/work/queue.py` (856 lines)

The bounded queue. How much work may be open at once is DERIVED from how much actually gets finished, and when it is full the source is refused.

- **Used by:** the loop (this piece), which offers derived work to it and takes the next thing to do from it.
- **Uses:** warp2/store/store.py (an item is a fact like everything else), warp2/work/settled.py (what was true when an item was set down), warp2/settings.py, warp2/util.py; stdlib datetime.
- **User intention:** The measured defect this exists to end: WARP held 20,172 open build items and had finished 185. Little's Law says the rest — an unbounded queue is not a queue with a long wait, it is the decision that waiting time has no ceiling. So the bound is real, it is derived rather than chosen (Adaptive: "the design removes the need for the limit"), and a full queue REFUSES the source instead of absorbing it.

### `warp2/work/reopen.py` (177 lines)

Ask the current question of every old answer. Every completed `build` unit whose area is not realised is put back to open, and the closure and the reading that held it down are ended with a stated reason.

- **Used by:** warp2/work/loop.py (once at the start of every run; and reopen_learned each pass beside reopen_false_builds), WARP3/reopen_false_builds.py (the same answer, printed, by hand).
- **Uses:** warp2/train/code_front.py, warp2/train/rule_scores.py, warp2/train/outputs.py (reopen_learned — BUILD_LOG 911), warp2/store/projects.py (`realises` — the ONE definition of whether an area has actually been built), warp2/work/queue.py (`WorkQueue.reopen` — the ONE writer of a work item's state, and the reading that held it down).
- **User intention:** 2026-09-11: "fold it into the loop instead." This began as a program he would run by hand, on the argument that editing the record of what was finished is his to look at first. He reversed that after the run of 2026-09-11, where the record shows the program was never run and the pass went straight back to research with two build units open out of sixty-two. A correction that depends on somebody remembering is not a correction.

### `warp2/work/research_lift.py` (90 lines)

How much research's rank is lifted by its own backlog: one plus the share of every question ever asked that is still open. With nothing waiting it is the rank sources.py states; with almost everything waiting it is nearly twice that. The open research items are re-ranked to it, so the backlog is worked down, and research eases off by itself as it clears. And each research item is lifted again by how many make-cycle jobs are waiting on its question (`waiting_on`): one job waiting doubles it, two triple it, and so on up to the top rank — so a question that blocks work is looked up before more work is started, and the lift falls away by itself as the answers come in.

- **Used by:** warp2/work/sources.py (derive — once a derivation, before the detectors are asked, and on every research item it raises).
- **Uses:** warp2/research/weak_spots.py (boost — a weak spot's lift), warp2/research/need.py (Needs.standing — how many questions are open against how many were ever asked), warp2/work/sources.py (BASE_RANK), warp2/make/book.py (JobBook.all — the make cycle's jobs, to count who waits on each question).
- **User intention:** 2026-10-08: chose "More research turns" — research gets a bigger share of turns the more jobs are waiting on it, and less as the backlog clears (all 28 make jobs were waiting on ~10 research answers each, none had ever finished). 2026-09-24: "ya lets do it" — research asked 108 questions in two days and answered 6, because its rank kept it behind building and testing.

### `warp2/work/session.py` (413 lines)

The boundary of one sitting: health, then the work, then a seal — one entry saying what the whole of it did, written as the last link in the chain.

- **Used by:** warp2/run.py, which opens one around every run; the loop, which runs inside it.
- **Uses:** warp2/record/{pathway,processes}.py, warp2/work/loop.py, warp2/work/host_at_end.py (the host at an OSError ending), warp2/work/came_up_through.py (the runner and gate, at open).
- **User intention:** The hand: open → health → act → close → seal. A run with no boundary has nothing that can be sealed, and a record with no seal cannot say where one sitting ended and the next began.

### `warp2/work/settled.py` (155 lines)

What has already been set down, and when it may be raised again. Sunk is a measurement — "this was looked at and cannot be closed" — and raising the same item again before anything about its target changed spends a model to take that same measurement a second time.

- **Used by:** warp2/work/queue.py, which records the shape of a target's evidence at the moment it sets an item down; and warp2/work/sources.py, which asks here before offering the same item again.
- **Uses:** the store handed in (warp2/store/store.py), and warp2/store/projects.py (artifact_for) for what a project's evidence is; stdlib hashlib.
- **User intention:** "The loop must never sit idle" is not "the loop must always be busy". MEASURED ON THE 2026-08-29..09-04 RUN, from the loop's own journal: `work:test:project:adaptive_layers_by_attention` was set down and raised again twenty times. 45 model calls. About 7.5 hours of the run's 17.5. Every settlement said the same sentence — "nothing verifies it yet" — and nothing about that project had changed between any two of them. Sourcing skipped what was OPEN and had no memory at all of what it had sunk.

### `warp2/work/side/__init__.py` (20 lines)

The side steps: the learning and making the machine does between passes (images, games, code, logic, the fleet test, proofs, the Eye, the training web). Each is one small class and one guarded action.

- **Used by:** warp2/work/loop.py (Loop.run takes the side steps' turns).
- **Uses:** warp2/work/side/turns.py.
- **User intention:** "First we need to make sure all of the parts are hooked up inside of it." These steps were running in a hand-made loop in run.py, outside the one guarded pathway, with no journal entry, no deadline and no stop check. Here each one goes through the same door as everything else.

### `warp2/work/side/asked.py` (531 lines)

The loop's side of the image buttons. A picture, a video or a search & research someone asked for is made here, and a picture someone judged is learned from here. The window only writes the ask; nothing is made or trained at the moment of a click.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/ask/request_folder.py (the project's request folder), warp2/ask/taking.py (Taking.where_requests_wait — where it is), warp2/ask/media.py (make_project_image, make_project_video, search_and_research_subject, train_on_image), warp2/ask/research_said.py (what a search & research says), warp2/ask/picture_size.py (the size asked for), warp2/ask/waiting.py, warp2/work/side/step.py + shared.py, warp2/work/side/asked_child.py (the asked picture made in a child process of its own, 2026-10-08).
- **User intention:** "detach the immediate change that image user stuff works and place that into something that adds to the work instead of acting like a trigger." And 2026-09-17: "It should also just add to something and not trigger a training at the moment I click the buttons."

### `warp2/work/side/asked_child.py` (174 lines)

A picture a person asked for is made in a child process of its own, so the runner keeps beating and the other steps keep their turns while the Eye works. Everything the child needs is plain paths, so it crosses the process boundary: the root, the state folder and the request folder. In the child, the step's thread messages go straight to the conversation file, and the mistakes it would note are kept in a list and handed back, so the runner writes them into its own store (the child never opens a second store on the same files). Around the child, the runner puts its own Eye down (off the card, before the child loads one) and drops its picture model, so after the child has saved, the next use reads the child's work from disk — never an old copy saved over the new.

- **Used by:** warp2/work/side/asked.py (AskedImageStep.child / after_child), warp2/work/side/tests/test_asked_child.py.
- **Uses:** warp2/work/side/asked.py (AskedImageStep — the same body, run in the child), warp2/ask/thread.py (Thread — the child speaks into the same conversation file), warp2/models/free_card.py (_put_down_the_eye), warp2/ask/picture_round.py (_MODELS), warp2/work/side/picture_device.py (DeviceTrial — card or processor for this child, on the record).
- **User intention:** "go on with 3" — run the cat picture work in its own process, after the costs (card memory, two copies of the Eye, the picture model's memory) were set out to him.

### `warp2/work/side/assemble_webs.py` (62 lines)

The general training phase's turn at the connection KG: the webs above the base assembled again from use, meaning and task trees, code first, and one web tested by the oracle. Said in the thread.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/webs/builder.py (turn), warp2/webs/new_web_split.py (note_line), warp2/work/side/step.py.
- **User intention:** "ok lets get it in there".

### `warp2/work/side/blender.py` (131 lines)

Gives the two Blender projects their random training, one project a turn in turn. Each project's model is the Eye; the project renders random scenes in Blender, asks the Eye what they are, and teaches it what they really are. The turn is given as long as the rest of the machine has run since this step last finished, the same rule as the Eye's own turn.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** projects/image_video_to_blender/random_training.py (RandomTraining — shapes and colours), projects/photogrammetry_to_blender_adoption/random_materials.py (RandomMaterials — surface finishes), warp2/models/patience.py (how long Blender may take, learned), warp2/work/side/step.py, warp2/work/side/shared.py, warp2/work/side/blender_child.py (the turn in a child process), warp2/work/side/asked_child.py (put_down_picture_work), warp2/util.py; stdlib json, pathlib, time.
- **User intention:** 2026-09-24: "The eye should train on the blender stuff as well" — then: "no it should be in the 2 blender projects as a model and those should be doing random training."

### `warp2/work/side/blender_child.py` (37 lines)

The Blender random-training turn as a callable that crosses into a child process: only paths and a number go across, and the child runs the very same body the runner would.

- **Used by:** warp2/work/side/blender.py (BlenderStep.child — the turn the runner hands to a child process).
- **Uses:** warp2/work/side/blender.py (blender_turn — the one body), warp2/work/side/asked_child.py (ChildShared — state and tell, made of plain paths).
- **User intention:** long waits for a possible failure are not acceptable; split the work so it hands control back. Found 2026-10-09: a Blender render ran inside the runner and held it about 10 hours.

### `warp2/work/side/break_down.py` (49 lines)

Keeps the whole tree broken down into its smallest parts: each turn reads only the files whose bytes changed since the last, states every definition's size and shape and every recurring shape's count in the KG. The sizes are what `parts_to_split` makes split work from; the shapes are the common set a part's web shows.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/parts/patterns.py (Patterns — the tree broken into its smallest parts, and the shapes they share, kept in the KG), warp2/parts/blame.py (how each shape has fared, into the KG), warp2/work/side/step.py.
- **User intention:** "we need to break down things into as small of parts as we can in order to automate the smallest and divide the work and data to that form ... we have to start with the smallest parts of everything."

### `warp2/work/side/builds.py` (79 lines)

After a pass settles a build, write what the model made and what the gate said as a training block.

- **Used by:** warp2/work/side/turns.py (after each pass).
- **Uses:** warp2/train/training_blocks.py (ingest_project_build), warp2/work/side/shared.py.
- **User intention:** "when a mistake is made it goes into the training weighted to where it needs to be" — a gate refusal is that mistake.

### `warp2/work/side/capability.py` (270 lines)

One turn of the Eye taking on a task models are trained to do. The task is the one never tried, or else the one tried longest ago; the dataset is one the hub recommends for it or one tagged with it, a new one after a try that taught nothing, the same one with twice the examples after a try that did. The try and its result go in the notes, the result goes in the KG, and a task the Eye cannot do gets a project of its own. BUILD_LOG (2026-11-05): the try's check against the standard learners (warp2/capability/rate_check.py) goes to the KG too — the smallest standard that does the task, whether the Eye reaches it, how far behind, and what the Eye cost against it. (BUILD_LOG 2461) EVERY OTHER TURN IS A STANDING RE-MEASURE: the pair whose last measure is oldest, at the same examples, so each line fills in and the Eye's own curve can be read.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/capability/standing.py (the standing measure - a readable try re-measured at the same size, so there is a line to read), warp2/capability/tasks.py (ModelTasks — every task models are trained for), warp2/capability/trial.py (EyeTrial — one try), warp2/capability/notes.py (TaskNotes — how it did), warp2/capability/project_maker.py (a project when a task needs one), warp2/chat_learning/datasets.py (HUB, get_json — the hub's datasets for a task), warp2/work/side/step.py, warp2/work/side/shared.py; stdlib time, urllib.
- **User intention:** 2026-11-30 16:25: "get it all done" - the first way to improve things was a standing measure, because without a line nothing else can be judged. 2026-09-24: "it should look for anything a model has been trained to do and try to get the eye to do it and take notes on how it does" — and "if it needs to make a new project it should do so."

### `warp2/work/side/change_form.py` (132 lines)

A CLIP AS ITS CHANGE FORM, THROUGH THE DOOR. A sound, a picture or a video read by the Eye's own head is written as its change form (BUILD_LOG 2758, 2826) - exact, and smaller than its raw data - and given to the Eye as that form's bytes under the door's name for its kind ("sound changes", "picture changes", "video changes"). The Eye's head reads the form back to the exact changes, so nothing of the clip is lost on the way in. A clip whose form is not smaller is not taught: it is counted and left out, and the turn goes on with the next clip. AND WITH IT, WHAT THE WHOLE CLIP IS LIKE (BUILD_LOG 3013, 3014).

- **Used by:** warp2/work/side/media_lessons.py (MediaLessons, when its lessons are taught as change forms); warp2/work/side/tests/test_media_lessons_are_taught_as_change_forms.py.
- **Uses:** projects/behemoth_eye/eye/made_of/{sound_changes,video_changes,picture_changes,array_changes}.py (dehydrated - the form, checked smaller); projects/behemoth_eye/eye/made_of/size_check.py (NotSmallerThanRaw); projects/behemoth_eye/eye/made_of/whole_tags.py (what the whole clip is like, given with it); projects/behemoth_eye/eye/heads/{sound_changes_reader,array_changes_reader,picture_changes_reader}.py (the door's names for each kind); numpy.
- **User intention:** "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE WHY ELSE HAVE THE FIRST PART". (2026-12-08): "We need to set dehydration as a universal input, because if we get it correct, that's what it will be." (2026-12-09 13:00): "continue".

### `warp2/work/side/chat.py` (149 lines)

One turn of the chat's learning (warp2/chat_learning): the real chat turns waiting are acted out again, one scenario is acted out by the models (from datasets, or made up), every answer is tagged by every other model, the Eye learns from it, and the Eye is saved. It is practice, so its share of the machine follows competence. The web is only reached from a running loop; a step run on its own does not. (2026-11-02, BUILD_LOG 1078) The turn runs in a child process (warp2/work/side/chat_child.py), as train_eye does, on the seconds the runner measured; WARP3_CHAT_INLINE=1 runs it here.

- **Used by:** warp2/work/side/turns.py, warp2/work/side/progress.py (ChatStep.level).
- **Uses:** warp2/chat_learning/learning.py (ChatLearning), projects/behemoth_eye/eye/warp_eye.py (WarpEye — the WARP's one Eye), warp2/research/look.py (web_fetcher), warp2/work/side/step.py, warp2/work/side/shared.py, warp2/work/side/chat_child.py (ChatInChild — the turn in a child), warp2/work/side/asked_child.py (put_down_picture_work).
- **User intention:** "Lets make the learning system for the chat. We need to make a simulation with the other models for it."

### `warp2/work/side/chat_child.py` (84 lines)

The chat's learning turn (train_chat) runs in a child process of its own, as train_eye does. Measured 2026-11-02: it read pictures through the Eye inside the runner for 20+ minutes a turn (its usual turn was 75 minutes), so the runner wrote nothing for minutes at a time and every other step waited. In the child the same body runs, on the seconds the runner measured, with a fleet of the same models built from the roster — the chat asks models by name and nothing else of the fleet. The child never writes the store: the fleet is built through a quiet tag network that keeps nothing (the runner's fleet already registered every model), and the coding worker, which reads the store and the tree, is not built. When the child ends, the memory the Eye took ends with it.

- **Used by:** warp2/work/side/chat.py (ChatStep.child), warp2/work/side/tests/test_the_chat_turn_runs_in_a_child.py.
- **Uses:** warp2/models/roster.py (assemble — the same models the runner has, without the coding worker), warp2/work/side/asked_child.py (ChildShared — the plain-paths stand-in), warp2/research/look.py (web_fetcher), warp2/work/side/chat.py (ChatStep — its own body).
- **User intention:** "do the fix" — move train_chat out of the runner, as train_eye was. Andrew, 2026-10-08 ("go on with 3"): a long, heavy body runs in a child so the runner keeps beating.

### `warp2/work/side/clocked_child.py` (49 lines)

A step's child body run inside the step's turn. The body is the step's own (plain values, so it crosses into a spawned child); this opens the turn's clock in the child before the body starts, so everything the Eye does there reads it and stops at the turn's end where it can stop cleanly, keeping what it did. A body that opens a turn of its own keeps the sooner of the two (turn_clock.turn).

- **Used by:** warp2/work/side/turns.py (_run: every step body that runs in a child process).
- **Uses:** projects/behemoth_eye/eye/turn_clock.py (turn).
- **User intention:** "All work on the warp should use a set amount of compute and be built to do so." (2026-11-10 17:02): "why are things going over what is expected it should be built to avoid that to begin with"; (17:10): "Put it in everywhere". Measured that day: a step run here had its turn's clock (BUILD_LOG 1008); a step run in a child had one only if its body opened it, and train_pairs' did not - it ran 6 hours. (BUILD_LOG 1499.)

### `warp2/work/side/code.py` (60 lines)

Learn one coding concept, prove it runs, and write it as a training block.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/ask/code_learning.py (CodeLearning.learn_pass), warp2/work/side/skill_work.py (build work for topics with no recipe), warp2/work/side/step.py, warp2/work/side/shared.py.
- **User intention:** Code and logic learning were added so the machine learns skills it can prove, not only ones it is told.

### `warp2/work/side/components.py` (137 lines)

One turn of the component search: the concept pair furthest over the Eye's average pair has its parts named by the small models, found by search and taught to the Eye as concepts of their own, in a child process (the Eye's memory ends with the child). What grew is noted in the components book by whoever had the Eye open (EyeTrial, after its lesson: ComponentBook.saw), so the runner never opens the Eye to look, and each growth is answered once. Nothing grown, nothing to do.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/capability/components.py (ComponentBook, ComponentSearch), projects/behemoth_eye/eye/grown.py (Grown), projects/behemoth_eye/eye/warp_eye.py (EyeBook), warp2/work/side/step.py, warp2/work/side/asked_child.py (put_down_picture_work), warp2/work/side/true_image_lessons.py (UNTRAINED_TURN_SECONDS).
- **User intention:** "We need to have a component search for when a concept pair grows ... It should do a search for those prerequisite concepts."

### `warp2/work/side/concept_datasets.py` (150 lines)

A concept pair that has not learned gets a whole dataset, not a few references: after the picture concepts are measured, the concepts the report says did not beat chance (or are named on every picture) are asked of the dataset generation system, at most PER_TURN a turn, each no more often than ASK_EVERY and at most TIMES times (each time asking for more pictures than the last); what it builds is put in as the concept's references, which its lessons teach — every picture first through the picture head, so the concept learns the true picture (Eye.lesson). What was asked is kept in state/reports/concept_datasets.json.

- **Used by:** warp2/work/side/concept_datasets_step.py (its own side step, in the web lane), warp2/work/side/tests/test_concept_datasets.py.
- **Uses:** warp2/ask/concept_worth.py (the report), warp2/train/ dataset_curator.py (DatasetCurator — the dataset generation system); (stdlib) json, time.
- **User intention:** "look into wiring the dataset generation system to this part of the eye as well as the normal concept pairs"; "go on and do so". Plan: design/plans/ DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md, step 3. BUILD_LOG 863. Intention (BUILD_LOG 868): the measuring step no longer chooses (Codex 864/ 867: a self-test only measures and stores). The concepts are chosen by thin(): how few usable pictures each concept pair has to learn from — the training data's own size, read without any measurement.

### `warp2/work/side/concept_datasets_step.py` (85 lines)

The normal concept pairs fed by the dataset generation system, as their own step: the concept pairs with the fewest usable pictures are asked for by name (ConceptDatasets.thin), PER_TURN a turn, and what comes is put in as their references. It reads no measurement: the picture-concept report and every self-test are left alone (Codex 864/867: a self-test measures and stores only). The receipt carries the selector's inputs: each concept's count of usable pictures and their ids (BUILD_LOG 871, Muse-766).

- **Used by:** warp2/work/side/turns.py (one of the side steps; the web lane owns it — warp2/work/lanes.py WEB_STEPS).
- **Uses:** warp2/ask/visual.py (VisualLearning: the reference pictures), warp2/ask/concept_worth.py (references_of: the usable ones), warp2/work/side/concept_datasets.py (ConceptDatasets: the dataset generation system asked by name), warp2/work/side/step.py.
- **User intention:** "look into wiring the dataset generation system to this part of the eye as well as the normal concept pairs"; "go on and do so". BUILD_LOG 863, 865, 868.

### `warp2/work/side/dehydrate_rest.py` (85 lines)

THE WARP'S OWN TURN OF FINDING WHAT IS NOT DEHYDRATED AND DEHYDRATING IT. Each turn, in a child process (so what it reads is let go when it ends and the runner keeps beating), inside the turn's time: the KG's new facts, the state's text not yet kept or written since, the connection web when it is due, and (1652c) every other kind of file - pictures, weights, arrays, databases - each kept small and read back the same before it counts (warp2/corpus/convert/rest.py). What was kept is said in the thread; what still waits is in state/corpus/rest.json and in the turn's journal entry. The cadence spaces the turns by what each one cost, so training keeps the machine.

- **Used by:** warp2/work/side/turns.py (ORDER, after keep_the_kg_small).
- **Uses:** warp2/work/side/step.py (Step); warp2/corpus/convert/rest.py (DehydrateRest - the turn's work, in a child; rest - run here).
- **User intention:** "Let's get a system to look for nondehydrated things and dehydrates them and puts them in the smaller kg." BUILD_LOG 1651c. 23:42: "Then we need to adapt it to adapt it to everything" (BUILD_LOG 1652c).

### `warp2/work/side/dehydrated_lessons.py` (313 lines)

THE WARP'S OWN STEP THAT TEACHES THE EYE THE DEHYDRATED FORM. One segment of the record a turn: its web tags read BOTH WAYS - whole, and broken into the smaller things they are built from - and the lessons made on whichever came out smaller, every part of it a lesson whose right answer (which of the dehydration's ways said it most cheaply) cost nothing to make (warp2/tags/structure/lessons.py). MEASURED ON THE LIVE RECORD, 2026-12-01, segment tags-0001, 97,105 tags: WHOLE WINS on web tags - 388,786 bits whole against 509,178 as its parts, 1.31 times worse apart, 5.38 parts a tag. Said whole the ways come to 4.004 bits a tag where the record spends a flat index into 785,924 (19.58 bits), so the gain is real and it is in the WAYS, not in the splitting. The splitting is kept because it wins on other streams and because nothing here decides which without reading both.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py.
- **Uses:** warp2/work/side/step.py (Step); warp2/tags/structure/lessons.py (what is taught, and where it got to); warp2/tags/structure/web_tags.py (the record's dehydrated form as a stream of parts); warp2/tags/structure/made_of.py (Either - which form is smaller - and Made); warp2/work/side/media_lessons.py (turn_seconds); warp2/work/side/asked_child.py (put_down_picture_work); warp2/room/mine.py (my_room, _held_by_me); projects/behemoth_eye/eye/{warp_eye,turn_clock,sides_read_once}.py - in the child only.
- **User intention:** "Then lets get it in there and working and have the eye training on the dehydrated form." His standing directive since 2026-11 was the same - train on the dehydrated tags of all past work. BUILD_LOG 2483.

### `warp2/work/side/depth_lessons.py` (645 lines)

The Eye learning depth, on every turn this step is given: the next exact Hypersim frames, each seen by the Eye at full size in full colour; the depth action pair draws each one, then every pixel is corrected toward the exact depth, weighted by its error (BUILD_LOG 666). How far off each drawing was, before its lesson, is kept per frame. Every PREVIEW_EVERY frames taught (and on its first turn), the Eye draws the depth of the one frame kept apart, and the drawing goes to the Pictures tab: the photo, the exact depth and the Eye's depth side by side, with how far off it is in metres and how far a flat guess would be. What was measured is kept in progress.json beside the frames. BUILD_LOG 2198 (2026-11-23, Codex 569): a turn's receipt (said["eye"]) names the Eye's home, whether its actions were saved, and its answer counts before and after the turn.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_depth_lessons.py.
- **Uses:** warp2/work/side/step.py, warp2/work/side/picture_child.py (DepthInChild), warp2/ask/visual.py (VisualLearning: the picture Eye, loaded the way every picture step does; its depth pair written by WarpEye.save_depth; answer_a_photo teaches its depth action, and save), warp2/ask/depth_frames.py (HypersimFrames), warp2/ask/thread.py (image_feed — what the Pictures tab shows), warp2/work/side/depth_rounds.py (each phase written as it goes), projects/behemoth_eye/eye/depth_painter.py (through the warp's `depth`), projects/behemoth_eye/pairs/pop_net.py (its growth turns, read by GrowthTurns), projects/behemoth_eye/eye/turn_clock.py (current — the turn this process is inside), warp2/work/side/true_image_lessons.py (BESIDE_FRAMES); numpy, PIL; (stdlib) json, random, time, pathlib, sys.
- **User intention:** "just get it training on the simplest things and making pictures I can see in the picture tab"; "have the depth map as a action network pair"; "it should be just a matter of matching values". BUILD_LOG 659. 2026-09-11: a mistake "goes into the training weighted to where it needs to be". 2026-10-26: no set numbers — "any number must come from a calculable source". 2026-11-04: "Let's do all 3 and work from there."

### `warp2/work/side/depth_rounds.py` (129 lines)

What a depth turn holds, written down phase by phase AS IT GOES: after the Eye is loaded, after each frame's lesson, after each save. One JSON line per phase in state/visual_learning/depth_rounds.jsonl, appended and flushed at once, so a child that dies (exit 3221225477) still leaves the last phase it reached on disk. Each line carries: this process's pid (the journal's child_pid for the same turn carries the exit code), the turn's round (frames taught in all when it began), the phase, the node count N of each relation book, every relation table's shape and bytes and whether it is in memory, the bytes of this step's own frame, and the process's private and peak private MB. Reading a size never brings a spilled table back or marks it touched. What cannot be carried is named in the line ("not_carried"), so the gap stays visible.

- **Used by:** warp2/work/side/depth_lessons.py (DepthLessonsStep.body, one line after each phase); warp2/work/side/tests/test_a_depth_turn_files_each_phase_as_it_goes.py.
- **Uses:** warp2/control/inside.py (_process_memory: private and peak private MB); projects/behemoth_eye/eye/relations/spilled.py (SpilledTables.sizes - read without bringing back); stdlib json, os, time, pathlib.
- **User intention:** memory "adaptive moment to moment"; (2026-12-02) "smooth" - nothing waits in one big piece. Codex 873 / Muse 3576 (2026-12-11, not Andrew's word): pair each round's node/table dimensions, picture bytes, phase and process peak, so fixed tables, passing copies and kept pictures can be told apart from a natural run, without replaying training. BUILD_LOG 2883.

### `warp2/work/side/doctor.py` (96 lines)

The doctor's sweep, a turn in general training: every changed file the loop made is checked by code (slop archived and made again), the KG's echoes and orphans are taken out, and then BOTH are judged by every model every turn — the files the loop made, and the newest concepts batch after batch while the turn has time — each given half of what is left (BUILD_LOG 2525). The step says when concepts are waiting unjudged, so the loop gives it the turns to catch up.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/sweep/{work_sweep,kg_sweep}.py, warp2/make/ledger.py, warp2/work/side/step.py.
- **User intention:** "we might need to have a doctor sweep of the work and the kg to get rid of slop."

### `warp2/work/side/eye.py` (804 lines)

One turn of the WARP training its Eye: 1. raw concept training — the next picture a person confirmed as a subject and not yet learned raw is learned as one raw example plus synthetic data (variations, void, near misses) by tensegrity training; which were learned is kept, so each is learned once; 2. every part's kept examples (decisions, worth, blocks, pictures) are trained by tensegrity training, with synthetic data, for as long as the rest of the machine has run since this step last finished — the parts that are measurably learning get that time first, and a big set is worked through over turns (#121); 3. one round of the Eye's growth (synthetics trained from their tokens for whatever time is left of the turn's, self-training, retire, merge, token merges, meta); 4. the Eye's needs are asked of a person, and an action is made on their yes (eye_needs.py); 5.

- **Used by:** warp2/work/side/turns.py, warp2/work/side/progress.py (EyeStep.progress).
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (WarpEye — the WARP's one Eye), warp2/ask/visual.py (VisualLearning.references — the pictures a person confirmed), warp2/work/side/step.py, warp2/work/side/shared.py, warp2/work/side/eye_needs.py, warp2/work/side/eye_names.py, warp2/work/side/picture_child.py (EyeInChild - the turn in a child process), projects/behemoth_eye/eye/owed_held.py (OwedHeld - the owed held pairs paid, BUILD_LOG 2798), warp2/work/side/ asked_child.py (put_down_picture_work), projects/behemoth_eye/ pairs/kept_once.py (examples held once in memory - their count in the watch line); (stdlib) json, pathlib, time.
- **User intention:** "The eye will be trained by the warp and tensegrity training will be the system to use small inputs." "Now lets get that on all the parts that train and use synthetic data ... Then we need to add the raw concept training to the warp itself."

### `warp2/work/side/eye_book_small.py` (131 lines)

THE EYE'S BOOK KEPT SMALL, EVERY TURN IT GETS. One of the warp's own steps: in a child process (so its memory ends with it), inside its turn's time, the pages nothing names are moved out whole and kept beside the book (never deleted, BUILD_LOG 2223), the room saves leave is given back, and the tensors are put in their least form (held_small/upkeep.py). It says it is behind - and so goes next - when the book holds more room than tensors: then its pages are more than twice what it keeps. User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger than they were before"; 18:28: "then fix it").

- **Used by:** warp2/work/side/turns.py (ORDER), warp2/work/side/tests/test_side_turns.py (the step count), projects/behemoth_eye/eye/held_small/tests/test_the_book_keeps_itself_small.py.
- **Uses:** warp2/work/side/step.py (Step), projects/behemoth_eye/eye/held_small/door.py (door_of, PAIRS_FOLDER - the Eye's book), warp2/house/held_small/door.py (the house's book) and warp2/tags/media/door.py (the pictures' book) - BUILD_LOG 2234, projects/behemoth_eye/eye/held_small/upkeep.py (one_turn), projects/behemoth_eye/eye/turn_clock.py (current, turn - the turn shared among the books), warp2/room/eye_book_readback_job.py (owe - BUILD_LOG 2591); (stdlib) pathlib.

### `warp2/work/side/eye_debt.py` (95 lines)

WHAT THE RUNNER'S PUT-DOWN OF THE EYE COST, AND WHICH STEPS MADE IT. Before a child takes its turn, the runner saves its own Eye if a save was held back, then lets it go (before_child). On 2026-11-29 that save took 4,357 s (06:39-07:51 UTC) and the journal said "train_eye refused, 6 s": the put-down runs before the door, so its time was on no line. This measures it and says it beside the step's own seconds, never joined: put_down = {"seconds": <the put-down>, "for": <the step whose child came next>, "owed_by": [<the steps that left the runner's Eye with a held-back save>]}. The step whose turn turned an open Eye from saved to held-back is the one that made the debt (Muse-2686: the trainer made the weight; the put-down pays it). A step run while the Eye was already held back is not named again - it cannot be told apart from one that did not touch it.

- **Used by:** warp2/work/side/turns.py (SideTurns._run - after every step run in the runner, and around every child's before_child); warp2/work/side/tests/test_the_put_down_is_on_the_line.py.
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (its open-Eye registry and each Eye's `unsaved`, read through sys.modules only - this never loads the Eye); (stdlib) sys, time.
- **User intention:** "All work on the warp should use a set amount of compute and be built to do so"; (2026-10-31, "fix everything that is wrong"). A cost on no line cannot be held to any amount.

### `warp2/work/side/eye_facts.py` (82 lines)

What the Eye learned, written into the warp's knowledge graph as facts, through the store's own writer and in its own shape — "has" facts only, graded by the tag system's own rules, nothing new added to either: eye:error:<kind>                      steps_passed, lessons, now_on eye:error:<kind>:step:<strength>@1/<k>  of_kind, passed_at, held_apart eye:activation:true image             right_on_bent, right_on_clean, lessons_read Writing the same fact again changes nothing (the store keeps a fact once); a store that is missing or refuses never stops the lessons.

- **Used by:** warp2/work/side/true_image_lessons.py (after each turn), warp2/work/side/tests/test_eye_facts.py.
- **Uses:** the warp's store (store.assert_fact — the KG, written in the tag system); (stdlib) datetime.
- **User intention:** on connecting the Eye's results into the warp's tags — "go on and do both as long as you can do so without altering its form or function". BUILD_LOG 794.

### `warp2/work/side/eye_from_models.py` (406 lines)

EVERYTHING A MODEL DOES TEACHES THE EYE THAT TASK. The nanny models (the fleet) are asked through one door (Fleet.ask) and every answer they give is already kept with its prompt, the kind of work it was for, and - when something judged it - whether it passed (warp2/train/outputs.py). Until now that record trained only the nanny models themselves. This step gives it to the Eye, a few answers a turn, evenly across the kinds of work: * THE EYE'S PART FOR THE KIND ("models: <kind>") IS ASKED FIRST, before it is taught: was this answer right?

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_the_eye_is_taught_everything_a_model_does.py. Receipt scope (BUILD_LOG 2722): right_before is cumulative history; current_before_known/current_before_total and current_right_before describe only this turn's answers. Missing readings are never backfilled.
- **Uses:** warp2/work/side/step.py (Step); warp2/train/outputs_rows.py (OutputsRows - every answer every model gave, with how it was graded); warp2/work/side/happenings.py (Happenings - the warp's own journal as lessons, BUILD_LOG 2598); warp2/record/kept_file.py; warp2/work/side/media_lessons.py (turn_seconds); warp2/work/side/asked_child.py (put_down_picture_work); projects/behemoth_eye/eye/made_of/spread.py (windows, spread); projects/behemoth_eye/eye/{warp_eye,turn_clock}.py and pairs/fronts.py - in the child only.
- **User intention:** "Everything that is done by a model should train the eye on that task. EVERYTHING. It should use the nanny models to get the data for training and then train the eye parts to replace it." (21:03): "Everything that happens in the warp should become training data after it has the tags to let the model being trained know where it stands". (2026-09-25): "Everything every model does should be kept as training the fails can be just as important as the pass."

### `warp2/work/side/eye_names.py` (214 lines)

Names for what the Eye found. Each turn the found pair with the most evidence that has not yet been put to every model is described in plain words — a synthetic pair by the tokens it holds, most given first; a hidden pair by the known concepts whose overlapping firing it was found in, the count pattern it was found by, or the tokens it fires over — and every model the WARP has is asked, once, what one concept that is. The web is asked too (research/look.py's fetcher): each page found for its tokens is a source, and its title is that source's name. Each answer is a vote (Eye.propose_name); when more than half of the sources that answered agree, and at least two, the pair graduates to that name. A found pair with nothing to describe it by is not asked about. Who was asked about what is kept beside the Eye (state/models/eye/names_asked.json), as soon as each one answers.

- **Used by:** warp2/work/side/eye.py (EyeStep); warp2/work/side/tests.
- **Uses:** projects/behemoth_eye/eye (Eye.propose_name — graduation by agreement; heads.dominant), warp2/models/fleet.py (through the loop: the models this machine has), a web fetcher (warp2/research/look.py web_fetcher, given by the caller); (stdlib) json, pathlib, re.
- **User intention:** "Research results and model answers become tags and hypotheses, and when models and sources reach majority agreement, the cluster graduates to a canonical concept pair." Andrew (2026-09-19): "lets do all but the chat".

### `warp2/work/side/eye_needs.py` (112 lines)

The Eye's needs for actions, carried to a person and back. Every turn, each need the Eye proposes (the WARP keeps doing the same thing after answers that are alike, and no action of the Eye's does it) is asked as a question about that one action ("eye action: <what>"), once. When the person answers yes, the action is made and taught the answers it missed (Eye.approve_need); when they answer anything else, the need is let go and not asked again. An action that touches the world is only ever made with a person's yes. Which needs were asked, and how they were answered, is kept beside the Eye (state/models/eye/needs_asked.json). 2026-11-22: a question still open from before needs came only from what was done (an example's label) is withdrawn; new rows say "from": "done".

- **Used by:** warp2/work/side/eye.py (EyeStep); warp2/work/side/tests.
- **Uses:** projects/behemoth_eye/eye (Eye.needed_actions, approve_need, activation.REST), warp2/store/questions.py (through the loop: ask a person, read their answer); (stdlib) json, pathlib.
- **User intention:** "the production will be handled by a action pair. Which should be able to be created and trained by need." "lets do all but the chat ... The rest we need to get in there."

### `warp2/work/side/failures.py` (196 lines)

How many times in a row each side step has failed, when it last began, and how long its last failed try took. Read from the receipts lane, so it survives a restart. The cadence uses it to space out a step that keeps failing, instead of running it again straight away.

- **Used by:** warp2/work/side/turns.py (SideTurns — one per sitting), warp2/work/cadence.py (Cadence.wait and Cadence.due ask it).
- **Uses:** the receipts lane (state/receipts/receipts.jsonl), read backwards once per sitting. Nothing else.
- **User intention:** "fix why it didnt restart itself and try to correct its own problem." Measured that morning: `train_chat` had never once finished. Eight tries ended in the same device error after about twenty minutes each, and the ninth killed the whole process. After every restart the first turn was free again, so the loop walked back into the same step within minutes.

### `warp2/work/side/fleet.py` (46 lines)

Give every model in the fleet the same small task, and write each result as a training block, with the flaw when it failed.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/ask/model_learning.py (ModelLearning.evaluate_fleet_round), warp2/work/side/step.py, warp2/work/side/shared.py.
- **User intention:** Test all fleet models on the regular, so what each one gets wrong is known.

### `warp2/work/side/fresh_pile.py` (154 lines)

BUILD_LOG 3049. Each turn's fresh never-taught room (FreshHeldRoom, BUILD_LOG 3048) is appended, whole and with its scene name, to state/visual_learning/fresh_looks.jsonl - one line per turn, never overwritten - so the fresh rooms add up into a pile a later reader can count. Each shown drawing then carries the pile's counts with their base: rooms read so far, drawn too near / too far so far (sign of signed_m), spread ratio under 1 so far. When a scene comes round a second time it is marked: same scene, which visit, and the gaps of its earlier visits beside this one - the only fresh read set against its own first look (Muse 3953). Counts with their base only; no bar, no pass word.

- **Used by:** warp2/work/side/depth_lessons.py (DepthLessonsStep._show, after FreshHeldRoom); warp2/work/side/tests/test_fresh_looks_pile_up_and_are_counted.py.
- **Uses:** stdlib json, pathlib.
- **User intention:** nothing is thrown away.

### `warp2/work/side/game_work.py` (165 lines)

WHAT THE GAME TURN DOES BESIDE PLAYING, one small piece of each a turn: read     - one found copy that has no spec yet is read into its spec (game_spec.py), by its code and by a model; measure  - one coded game whose file changed since it was last measured is played by the two players in a child process (game_measure.py); the measure is kept in state/games/measures/<game>.json and written to the skills table as "game: <game>"; new      - once every card has had its look for a copy since the last time, a model is asked for new games to make (game_choice.py); variant  - when no variant is waiting to be built and measured, the game that measures above the rest gets one changed-rule variant. Each piece says what it did; one that cannot be done says why and the rest still go.

- **Used by:** warp2/work/side/games.py (GamesStep, each turn), warp2/work/side/tests/test_the_game_turn_reads_measures_and_chooses.py.
- **Uses:** projects/game_builder/{cards,fetch_copy,game_spec,game_measure, game_choice,library}.py, warp2/makers/skills.py, warp2/record/{children,kept_file}.py, warp2/makers/sandbox.py (last_line); stdlib json, sys, time.
- **User intention:** "games should be trying to make games and play games. It should be able to look for new games that it wants to make, look for files they can find of those games, and try to make those games either as good as it is seen or better." 23:40: "Build the whole system." (BUILD_LOG 1466.)

### `warp2/work/side/games.py` (150 lines)

The game turn. Every game the warp has found — a copy put in projects/game_builder/found/, or a game it knows a description of — becomes build work, so the loop CODES it like any other file. Then the player takes a turn learning one of the coded games, in its own process, and how it went and what it cost go into the training blocks.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** projects/game_builder/{cards,commission}.py (finding games and turning each into build work), projects/game_builder/fetch_copy.py (an open copy of one game a turn, with its licence), projects/game_builder/game_spec.py (a copy read into its spec), warp2/work/side/game_work.py (reading, measuring, new games and variants, one small piece of each a turn), projects/game_player/coded_arena.py (run as a child process), warp2/record/children.py (run_watched), warp2/makers/{asker,skills}.py, warp2/settings.py, warp2/work/side/{step,shared}.py.
- **User intention:** "we need to make it actually able to code games.

### `warp2/work/side/gate_candles.py` (61 lines)

Weighs the gate against its standard candles — proven-good code and the fixed models' answers — once for each version of the gate's code, and tells Andrew what it found. Every other turn it has nothing to do.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/gate/candles.py (GateCandles, plainly), warp2/gate/owed.py (Owed — the rules each project file does not meet yet), warp2/work/side/step.py, warp2/work/side/shared.py (tell).
- **User intention:** the gate must sit at "the sweet spot where it kicks out the bad and lets in the good", measured against "the models that do not change ... like a standard candle", so the system does not "train to one extreme or another".

### `warp2/work/side/graph_play.py` (49 lines)

One round of the graph playing against itself each turn (Evolve on Graph): a shape from the graph, a question, the models' answers scored on the graph, all of it training blocks. Before the first round, the paper itself is put into the graph as facts.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/graph_play/ (GraphRound, PaperFacts), the loop's store, fleet and ingestor.
- **User intention:** "Evolve on graph ... Add to the knowledge graph ... try to add that in too"; "just get it all in there". BUILD_LOG 894.

### `warp2/work/side/happenings.py` (89 lines)

EVERYTHING THAT HAPPENS IN THE WARP, AS LESSONS - ONCE IT HAS ITS STANDING. Every act the warp does goes through one door and is written in its journal: what was done (the verb), to what (the target), on what basis, what came of it (the value or the error), and HOW IT ENDED (the outcome). The outcome is the tag that tells a model being trained where the act stands. So an entry is a lesson only when it carries one: an act that went through ("ok", "already_done", "opened", "sealed", "noted", "done") is a pass, any other ending (an error, a refusal, a cut) is a fail, and an entry with no outcome yet is not taken. The journal is read forward from where the last reading stopped (state/training/eye_from_happenings.json), a block at a time, so every act is offered once and nothing is read twice. Where it stopped is moved on only by the caller, when every lesson of the block has been taught.

- **Used by:** warp2/work/side/eye_from_models.py (one_turn - the second source of lessons); warp2/work/side/tests/test_everything_the_warp_does_becomes_a_lesson_once_it_has_its_standing.py.
- **Uses:** state/journals/continuous.jsonl (the warp's own record of every act, read forward, never written); warp2/record/kept_file.py (read_kept, write_kept); (stdlib) json, pathlib.
- **User intention:** "Everything that happens in the warp should become training data after it has the tags to let the model being trained know where it stands". (20:49): "Everything that is done by a model should train the eye on that task. EVERYTHING."

### `warp2/work/side/house_steps.py` (138 lines)

THE HOUSE'S TWO TURNS. TagLoraStep - one house language model (the one taught longest ago) taught the new lessons in the Eye's tags, in a fenced child; the house and the runner's Eye put their models down first, so the lesson has the room. HouseDrawStep - a picture a person asked for is also drawn once by the house's picture model (SD 1.5), and shown in the thread beside the Eye's own work. The Eye's painter keeps the asked picture; this is a second look, not a replacement.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/house/{client,shelf,tag_lora}.py, warp2/work/side/step.py, warp2/work/side/asked.py (_requests: where a person's asks wait), warp2/models/free_card.py (_put_down_the_eye), warp2/record/kept_file.py.
- **User intention:** "holds models like ollama and comfy could inside the warp ... add back in loras and training those new models ... keep the bulk on the eye still." (BUILD_LOG 1484.)

### `warp2/work/side/images.py` (169 lines)

Practise one image subject until a reader accepts it, then write the result into the training blocks.

- **Used by:** warp2/work/side/turns.py, warp2/work/side/picture_child.py (PracticeInChild — the same body, in a child process).
- **Uses:** warp2/ask/visual.py (VisualLearning.practice), warp2/work/side/step.py, warp2/work/side/shared.py, projects/centering_image/readers.py (measured_at — every reader answered at the bar), warp2/record/swallowed.py (noted), warp2/work/side/picture_child.py (the turn in a child process), warp2/work/side/asked_child.py (put_down_picture_work, replay).
- **User intention:** "It shoud just look for images and games to make"

### `warp2/work/side/inflate.py` (43 lines)

Where a domain or modality has too few good or bad examples, make a few so each side of the line has something to learn from.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/train/synthetic_inflator.py (TrainingWebInflator.auto_inflate_sparse_domains), warp2/work/side/step.py, warp2/work/side/shared.py.
- **User intention:** Balance the training web with examples on both sides.

### `warp2/work/side/judged_failures.py` (60 lines)

THE FAILURES THE JUDGE FOUND, WAITING TO BE ACTED ON. The judge of everything new says a turn failed when it ran and gave nothing. That verdict goes on the model's record - and, here, is kept by the step's name until the step's next turn, where the side lane treats it as it treats a step that broke: it is spaced out the more it fails, and a fix for the step's own file is offered as improve work (warp2/work/side/self_repair.py). A failure is taken once; a step judged to have improved has its note cleared.

- **Used by:** warp2/work/side/turn_judge.py (a step judged a failure is noted here); warp2/work/side/turns.py (SideTurns - after a step's next turn, a noted failure is acted on); tests.
- **Uses:** warp2/record/kept_file.py.
- **User intention:** "set these kind of results as failures"; (01:17) "Then cover the things you mentioned were not in there" - a failure was recorded and nothing acted on it. BUILD_LOG 2614.

### `warp2/work/side/keep_kg_small.py` (398 lines)

THE WARP KEEPS ITS OWN KNOWLEDGE GRAPH DEHYDRATED. Each turn, every closed segment of the tag lane not yet held small is written small - its repeated parts replaced by web tags, made when needed - and read back line by line before it counts, inside the seconds of the turn. A turn that ends part way keeps every segment it finished; the next turn carries on. As the lane grows, each new closed segment is taken in this way, so nobody has to run it by hand. BUILD_LOG 1618c: then every tensor book - the house's models, the Eye's pairs and own files, the pictures - is kept small by ONE shared rule: epochs one after another, a book given more while it gains as fast as the turn's epochs have so far (the models first, the pictures after).

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/tags/dehydrated/whole_lane.py (WholeLane, format 2 - each entry against its web tag), warp2/tags/dehydrated/ deep_storage.py; warp2/tags/media/door.py, originals.py and pictures.py (the state's pictures kept small, their originals sent to deep storage - and the pictures' book epochs); projects/behemoth_eye/eye/held_small/{door,epochs}.py (the Eye's book: its pairs and its own files; the shared epochs); warp2/house/held_small/keep.py (the house's book epochs) - the books' epochs are given time by one rule (_epochs); also warp2/tags/media/door.py, originals.py and pictures.py (the sent to deep storage, how many were opened from each form and from which folders' files); warp2/store/store.py's lane (handed_on - how its entries were handed on); projects/behemoth_eye/eye/ turn_clock.py (the turn it runs inside); warp2/work/side/step.py; warp2/store/small_kg/fold.py (the small KG folded on), warp2/tags/dehydrated/ kept_record.py (the record's files kept by function) - BUILD_LOG 1656c.
- **User intention:** "Build it all in and have it active as needed in it building itself ... that way it is all in there and the limiter is not on this side." (18:30): "when it finds things like that in the knowledge graph, it should dehydrate them. There should be an entire segment that does nothing but build out web tags in order to further compress the knowledge graph." BUILD_LOG 1504.

### `warp2/work/side/keep_outputs.py` (46 lines)

Every answer every model gave since the last turn, and every grade given since, taken into the training web in the KG — and each graded answer into the action web as that action's outcome. The first turn also takes in the judged writes the journals already held.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/train/outputs_web.py (OutputsWeb — the record into the training web), warp2/train/outputs_backfill.py (Backfill — the journals' judged writes, once), warp2/work/side/step.py, warp2/work/side/shared.py (ingestor, tell).
- **User intention:** "there should be nothing ever just thrown away everything the warp dose should go to the kg in one web or another for training or example or other use."

### `warp2/work/side/kg_checks.py` (184 lines)

THE WARP'S TURN THAT WALKS THE INFERENCE WEB PAST THE LOGIC, MATHS AND COMMON-ERROR PASSES. Andrew, 2026-12-01: "This inference web should also passed over by the logic system that looks for errors in logic and is kept in the same kg, the math system that is the same, and the common error system that dose that for nonlogic errors." A pass that finds something writes a note about the note, `by` that pass - so the finding is kept in the same KG, graded as it is written, tagged by the upkeep like anything else, and read as a CONTENDER against what the note says. A pass that finds nothing writes nothing. A NOTE THAT HAS BEEN READ IS MARKED AS READ, ON THE NOTE (`passes_read`: a mark made from its four parts), so a clean note is not read again until it is written again, and a turn does its work on what has not been read.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/room/side_step_jobs.py (BODIES: done in spare memory too); warp2/store/tests/test_the_three_passes_read_the_notes.py; warp2/work/side/tests/test_the_web_is_kept_going.py.
- **Uses:** warp2/work/side/step.py (Step); warp2/store/checks.py (the three passes); warp2/store/notes.py (which notes there are); warp2/store/layers.py (STANDS_ON - the links a ring is made of); warp2/room/mine.py (my_room - how many a turn holds); warp2/work/side/kg_notes.py (out_of_turn); warp2/work/side/kg_own_layers.py (say_waiting); (BUILD_LOG 2844) the ring is walked from both sides - what a note stands on and what stands on it; (stdlib) hashlib.
- **User intention:** the three systems reading the inference web, in the same KG, their findings contenders. BUILD_LOG 2500. (2026-12-03 23:01): "Then correct it and do not leave things like that form not on".

### `warp2/work/side/kg_insight.py` (146 lines)

EVERY LAYER AFTER THE FIRST: WHAT CAN BE SEEN THAT NO SINGLE NOTE SAID. Andrew, 2026-12-01: "This should be followed by another layer that uses all of those notes to try to gleam any new insight form the data. This should continue until nothing more can be inferred." A turn takes several notes of the DEEPEST layer there is, asks what follows from them TOGETHER that none of them says alone, and writes the answer as a note standing on all of them - so warp2/store/layers.py puts it one layer further up without being told, and the web grows by itself. AND IT STOPS BY ITSELF. "Until nothing more can be inferred" is the deepest layer standing still, which is a thing this step MEASURES: `progress` is how much deeper the web got this turn. It is a learning step, so when it stops going deeper its share falls away on its own and nobody has to decide the web is finished.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py.
- **Uses:** warp2/work/side/step.py (Step); warp2/store/notes.py (the shape, and what is already written); warp2/store/layers.py (which layer is the deepest, and whether it grew); warp2/work/side/kg_notes.py (read_four, and the asking it is modelled on); warp2/room/mine.py.
- **User intention:** a layer over the notes, and another, until nothing more can be inferred. BUILD_LOG 2500.

### `warp2/work/side/kg_note_contest.py` (281 lines)

THE TURN THAT JUDGES THE NOTES, ROUND AFTER ROUND. A round goes once over every piece of data that has notes. For each: every contender is put before every model as a judge; each judge's reading and tags are written on the note (note_contest.keep_verdict); the note its judges score highest is set to stand; and each judge that scored the standing note at or under the pass mark is asked to write its own note on the data, which stands beside the others as a new contender and is judged in the next round. When a round ends the next begins, so the notes go on being judged; nothing is taken out. The turn ends when its clock says so and keeps where the round stands (state/work/kg_note_contest.json).

- **Used by:** warp2/work/side/turns.py (ORDER); tests.
- **Uses:** warp2/work/side/step.py (Step); warp2/store/note_contest.py (the contest's own rules); warp2/store/notes.py; warp2/make/judges.py (Judges, PASS - every model a judge); warp2/make/ledger.py (make_ledger); warp2/work/side/kg_notes.py (ASKING, one_piece, read_four, out_of_turn - how a model is asked for a note); warp2/work/side/kg_own_layers.py (say_waiting, waiting_said); warp2/tags/grounding.py (ONE_MODEL); warp2/record/kept_file.py.
- **User intention:** every note kept, dehydrated; "they should compete to stay"; judged "and continue to be judged by the eye or a model as it goes and if it thinks it is not better than what it can to it make another submission of the note". BUILD_LOG 2607.

### `warp2/work/side/kg_notes.py` (249 lines)

THE FIRST INFERENCE LAYER: A NOTE ON EACH PIECE OF DATA. Andrew, 2026-12-01: "the inference layers that start with notes about each piece of data and give the shortest full accurate description of what in in there followed by what it proves what it doesn't and what it infers." This turn finds the sources with no note yet (warp2/store/bottom.py, warp2/store/notes.py) and asks a model for those four things about each. THE WORDS ARE THE MODEL'S WORK AND THE SHAPE IS NOT: what comes back is read into the four parts and refused if it says nothing about what is in the data, because an empty note would be read later as a real reading. IT IS WRITTEN UNDER WHO IS SPEAKING, so the note is graded as it is written and the contenders can be put in order. A second model writing on the same source does not replace the first - it stands beside it (notes.py), and the judging system chooses.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py.
- **Uses:** warp2/work/side/step.py (Step); warp2/store/bottom.py (what the sources are); warp2/store/notes.py (the shape a note comes in); projects/behemoth_eye/eye/turn_clock.py (the turn this step runs inside, BUILD_LOG 2516); warp2/work/memory_gate.py (_own_private, BUILD_LOG 2519; free_commit_bytes, BUILD_LOG 2521); warp2/makers/asker.py (model_asker - a model writes the words); warp2/room/mine.py (my_room).
- **User intention:** the notes layer over the kept-compressed sources. BUILD_LOG 2500.

### `warp2/work/side/kg_own_layers.py` (184 lines)

THE WARP BUILDING ITS OWN LAYERS, WITH ITS OWN TOOLS. Two turns: write_the_warps_own_notes - the first layer: the smallest note on each source, read out of what the store already holds and how it is graded (own_notes.py). No model is asked. combine_the_layers - every layer above: notes made by combining the parts of the notes below them (combine.py), until what is left shares nothing. Both run by the turn's clock - as many as the turn has time for, never a count worked out first - and both say when work is waiting, so the loop gives them the turns to catch up. What is waiting is written down at the end of each turn, so asking "are you behind" is one small file read and not a read of the store on every pass.

- **Used by:** warp2/work/side/turns.py (ORDER); tests.
- **Uses:** warp2/work/side/step.py (Step); warp2/store/own_notes.py (the first layer), warp2/store/combine.py (every layer above it), warp2/store/bottom.py (the sources), warp2/work/side/kg_notes.py (out_of_turn - the turn's own clock), warp2/record/kept_file.py (what is still waiting, kept so `behind` costs a file read).
- **User intention:** the first layer the smallest note on each thing; each layer above made from combined parts of the layers before; "the warp should use the tools it already has". BUILD_LOG 2534.

### `warp2/work/side/lab_mine.py` (121 lines)

THE WARP MINES THE LAB ITSELF. The lab (projects/pop_growth_lab) looks for better settings for the Eye's concept pairs: one changed setting at a time is read against the current best on the Eye's own pairs, and what is proven is written where the Eye reads it - a new pair is born with it, a living pair tries it for one judged training (behemoth_eye/pairs/best_settings.py, eye/live_best.py). Until now the lab ran beside the warp from a list a builder kept. This is the warp's own step: each turn it gets, in a child process (so its memory ends with it, and it keeps off the graphics card - the lab says so itself), the mine does its next readings for what is left of the turn. The mine works one reading at a time and keeps every reading, so a turn of any length carries on exactly where the last one ended.

- **Used by:** warp2/work/side/turns.py (ORDER), warp2/work/side/tests/test_side_turns.py (the step count), warp2/work/side/tests/test_the_warp_mines_the_lab.py.
- **Uses:** warp2/work/side/step.py (Step); the warp's store through the loop (assert_fact: what was proven); projects/pop_growth_lab/lab/mine.py (main, CAP: the lab's mine) and lab/best.py (read) - read in a child only; projects/behemoth_eye/eye/turn_clock.py (current: how much of the turn is left); (stdlib) sys, pathlib.
- **User intention:** "make this lab a continued space to mine for better configurations the future continuous improvement"; 2026-11-28 13:09: "is the lab working with the warp and the eye" - 13:10: "so it is not done finish it".

### `warp2/work/side/logic.py` (142 lines)

Learn one logic rule, prove it, and write it as a training block. (2026-11-02, BUILD_LOG 1118) Each turn also writes fresh logic problems a truth table checked — valid and invalid arguments worded alike — as the Eye's logic blocks.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/ask/logic_learning.py (LogicLearning.learn_pass), warp2/store/logic.py (LogicStore.attach — the logic tags), warp2/work/side/skill_work.py (build work for topics with no proof; taking back unbacked claims), warp2/work/side/maths.py (MathStep.owns — maths claims are left to the maths step), warp2/work/side/step.py, warp2/work/side/shared.py, warp2/ask/logic_problems.py (LogicProblems, block_of — the checked problems), warp2/train/block_pairs.py (BLOCKS_PER_TURN), warp2/ask/logic_rules.py (RuleProofs.covers).
- **User intention:** Code and logic learning were added so the machine learns skills it can prove, not only ones it is told.

### `warp2/work/side/make_code.py` (120 lines)

The code turn. Each turn, one small piece of each: look    - one new coding task with its tests (Exercism) and one page of examples (Rosetta Code) looked for and kept with their licence; write   - the task that is newest and still being learned (code_choice.py) is written, tested in the sandbox, and fixed while it passes more cases (code_loop.py); its share passed goes into the skills table; rewrite - one task solved in full is written one way it has not been yet (a loop, recursion, comprehensions, functional, a class), with an example written that way beside it, and kept only when it passes every case and really is written that way (code_ways.py). How many of the examples seen are written each way is said too. Each piece says what it did; one that cannot be done says why and the rest still go. The words go into the Action Centre thread.

- **Used by:** warp2/work/side/turns.py (ORDER), warp2/work/side/tests/test_the_code_turn_finds_writes_and_rewrites.py.
- **Uses:** warp2/makers/{asker,code_tasks,code_choice,code_loop,code_ways}.py, warp2/work/side/step.py.
- **User intention:** "As far as code goes, it should be looking for new types of code. It should look at the codes it has seen and try to figure out different ways to write different types of codes. It should also be looking for examples as well, the same as games." 23:40: "Build the whole system." (BUILD_LOG 1466.)

### `warp2/work/side/make_eye.py` (85 lines)

The Eye taught what the make cycle just did: every stage that passed since the last turn becomes a lesson for the Eye's part for that level and for its master, so the Eye's two makers can answer next time. BUILD_LOG 2858: the teaching runs in a child process (TeachEyeInChild), so the Eye's memory ends with the child. Measured 2026-12-10 12:42 UTC, run inside the runner it grew the runner by 19,753 MB and the runner kept about 16 GB of it. WARP3_TEACH_EYE_INLINE=1 runs it here.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/make/eye_lessons.py (teach), warp2/work/side/step.py, warp2/work/side/asked_child.py (put_down_picture_work).
- **User intention:** "after every time it should train on what it has done no matter what".

### `warp2/work/side/maths.py` (127 lines)

Learn one maths topic, prove it, and write it as a training block. The twin of warp2/work/side/logic.py: a topic with a hand-written proof is proven by it; one with none becomes build work in the skills project (projects/skills/math/<topic>.py) and is proven only when a test verifies what the build lane wrote.

- **Used by:** warp2/work/side/turns.py (ORDER), warp2/work/side/logic.py (MathStep.owns — logic leaves maths claims to this step).
- **Uses:** warp2/ask/math_learning.py (MathLearning.learn_pass, TOPIC_PROOFS), warp2/store/logic.py (LogicStore.attach — the same concept tags logic writes), warp2/work/side/skill_work.py (build work for topics with no proof; taking back unbacked claims), warp2/train/training_blocks.py (ingest_math), warp2/work/side/step.py, warp2/work/side/shared.py.
- **User intention:** "we need to add in math in the same way as logic is in there."

### `warp2/work/side/media_lessons.py` (466 lines)

The Eye taught real sound and real video, the way the depth lessons teach it photos. A turn takes the next clip of its source, reads it through the Eye's own head for it ("sound samples", "video"), and teaches the Eye's part for that source (e.g. "sounds: esc50") the clip's label; it goes on while the turn has the time one more clip has measurably taken. Which label's clip comes next goes by how thin the label's concept's tree is in the Eye (BUILD_LOG 2935). Each held-apart answer is also written to the record of graded answers under the Eye's own part (BUILD_LOG 2996), so the Eye stands in the graded graphs beside every other model. Then one clip held apart (never taught) is read, in turn, and its answer kept - the part's score is the share of held-apart clips it last answered right. The Eye is saved at the end of the turn (a child's paced save would be held back and lost).

- **Used by:** warp2/work/side/sound_lessons.py (SoundLessonsStep), warp2/work/side/picture_lessons.py (PictureLessonsStep - the curated pictures, warp2/ask/picture_clips.py), warp2/work/side/video_lessons.py (VideoLessonsStep), warp2/work/side/tests/test_sound_and_video_lessons.py.
- **Uses:** warp2/ask/media_clips.py (SoundClips, VideoClips), projects/behemoth_eye/eye/warp_eye.py (EyeBook.look and EyeBook.answer - a lesson as whole looks, eye/lesson_look.py, BUILD_LOG 2697; WarpEye.save), projects/behemoth_eye/eye/turn_clock.py (current, turn), warp2/record/kept_file.py (read_kept, write_kept), warp2/work/side/asked_child.py (put_down_picture_work), warp2/work/side/true_image_lessons.py (UNTRAINED_TURN_SECONDS), warp2/work/side/pace.py (Pace - what ClipTime is), warp2/work/side/set_aside.py (SetAside - adapters set aside this turn, BUILD_LOG 2843); warp2/work/side/tree_need.py (TreeNeed - each label's need by how thin its concept's tree is, BUILD_LOG 2935); warp2/work/side/change_form.py (AsChanges - a clip as its exact change form, BUILD_LOG 2829); warp2/tags/media/clips.py (is_small, keep_clip - clips kept in the dehydrated media form, BUILD_LOG 2209); warp2/work/side/web_tag_form.py (AsWebTags - a clip as windows of web-tag entries, BUILD_LOG 2587); projects/behemoth_eye/eye/phase_peaks.py (PhasePeaks 2914/2915; ClipMemory - one memory line per clip, BUILD_LOG 2916); (stdlib) time, pathlib.

### `warp2/work/side/mine_lessons.py` (123 lines)

THE WARP'S OWN STEP THAT TEACHES THE EYE WHAT THE MINES FIND. Each turn, the readings neither mine has had taught yet are taught to one part of the Eye - which mine it was, what was turned, which way it moved, and whether it came out better (warp2/mines/lessons.py). It runs in a child process, so the Eye it loads and the memory it uses end with the turn, and its turn is one of the trainers' share, like the Eye's other lessons. It is a learning step, so its share follows how well it is doing: the part's held-back readings are what say that (`progress`).

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/mines/tests/test_a_part_of_the_eye_learns_from_both_mines.py.
- **Uses:** warp2/work/side/step.py (Step); warp2/mines/lessons.py (what is taught); warp2/work/side/asked_child.py (put_down_picture_work); projects/behemoth_eye/eye/{warp_eye,turn_clock}.py - in the child only.
- **User intention:** "we need to get a part of the eye learning on both of them to internalize their results to the eye in case we need them in the future." BUILD_LOG 2428.

### `warp2/work/side/models_life.py` (42 lines)

The fleet's life as one side step: each turn makes at most one change — retire a model not worth keeping, enlist one Ollama already holds, or start pulling one new model from the Hub — and says what it did.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/models/lifecycle/tend.py (Tending), warp2/work/side/step.py, warp2/work/side/shared.py (tell).
- **User intention:** "look for new models to add in the mix and try with everything along with a system to remove models that are deemed not worthy to keep."

### `warp2/work/side/need.py` (102 lines)

WHAT IS TRAINED IS WHAT HAS THE MOST NEED. A learning step's need is how far it is from done: one less how good its own measure says it is (its `level` - a held-back score, the share it gets right), and as much need as there can be while it has never shown a measure. Its share of the machine is its need over the mean need of the learning steps, never under one step's even part, so the worst is trained the most, what is mostly trained has less, and nothing is left with nothing (it can show it fell back). The round's training steps go in order of need too - need times the front, with how long each has waited (warp/train/worst_first.py, the rule Andrew set 2026-10-29) - instead of a fixed list, so any learning step can come first when it is the worst; it is an open list, not a closed one. BUILD_LOG 2720: THE OLDER NEEDS ARE COUNTED IN, not set aside.

- **Used by:** warp2/work/side/turns.py (SideTurns.shares - each learning step's share by its need; SideTurns.take_round - the round's training steps in order of need), warp2/work/side/media_lessons.py and eye_from_models.py, mine_lessons.py, dehydrated_lessons.py (their `level` - measured_share), warp2/work/side/tests/test_the_worst_is_trained_the_most.py.
- **Uses:** warp2/train/worst_first.py (Candidate, WorstFirst - error times front plus how long it waited); warp2/make/training_needs.py (STEPS_FOR - which steps answer which kind of need).
- **User intention:** "What is trained on should be a open system that dose what has the most need and that includes how things are doing to where things that are mostly trained have less need. To where the worst is done the most." (2026-10-29): "constantly trying to train the thing that was worst". BUILD_LOG 2719.

### `warp2/work/side/needs_tags.py` (71 lines)

THE WARP'S OWN TURN OF LOOKING FOR WHAT NEEDS DEHYDRATING AND WHAT NEEDS TAGS. Each turn, in a child process, for the time the turn has: the look goes on from where the last one stopped (warp2/tags/needing.py) and what it has found is kept in state/work/needs_tags.json. It changes nothing itself. Because a look is short, the cadence brings its turn round often. What it found is said in the thread when a whole sweep finishes.

- **Used by:** warp2/work/side/turns.py (ORDER, after keep_in_the_pieces_book).
- **Uses:** warp2/work/side/step.py (Step); warp2/tags/needing.py (look - the turn's work); projects/behemoth_eye/eye/turn_clock.py (the time the turn has left).
- **User intention:** "The warp should try to dehydrate everything and should apply tags to everything continuesly it should have a step that is just trying to look for things that need the right tags." BUILD_LOG 0250n.

### `warp2/work/side/owed_reach.py` (84 lines)

WHICH PAY PATH REACHES EACH OWED RETRAIN. The master-use debt grew from 15 (2026-12-06) to 330 (2026-12-08) while each Eye turn paid 0 to 3. There are three ways a debt is paid: a part's class (train_pending), a held token with a kept piece (Eye.train_held), and a raw concept's confirmed picture (EyeStep._retrain_owed_raw). This counts, for every owed network, the first of those that can reach it - or "none" - so the turn's line shows how much of the debt can never be paid by the paths there are, and which networks they are: reach = {"parts": n, "held": n, "raw_picture": n, "none": n, "gone": n, "none_kinds": {kind: n}, "none_most_used": [names]} "gone" is owed but no longer a pair of the Eye. Nothing is changed or paid here.

- **Used by:** warp2/work/side/eye.py (EyeStep._owed_said - the Eye turn's line); warp2/work/side/tests/test_the_owed_debt_says_which_path_reaches_it.py.
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (WarpEye: used_by_master, parts, eye.concepts.pairs, eye.token_pieces - read only), warp2/ask/visual.py (VisualLearning's ledger of confirmed pictures - read only, no picture is hashed); (stdlib) none.
- **User intention:** "when the master uses the subnetwork, of any kind it should retrain that network. That way it doesn't do weird shit."

### `warp2/work/side/own_turn.py` (47 lines)

A STEP'S TURN LONG ENOUGH FOR ONE UNIT OF ITS WORK. A step that is not learning and has no measure of its own is given the trainers' one-turn cap times its cadence share: 30 s. A step whose smallest whole piece of work takes longer than that then does nothing, turn after turn, and still says "ok" (seen 2026-11-27/28: the KG lane wrote no segment for 39 hours; the dehydrate step's picture of the web, 310 s, said "not now" every turn). `turn_for` gives the longest of: what the step's turn has taken on the whole (its measured mean), and what its biggest single unit last took (the step says which). With neither known, the turn is what it was before. Nothing here is a set number: both are measures the warp already keeps. The cadence spaces the step by what its turn cost, so a longer turn comes round less often and the step's share of the machine is the same.

- **Used by:** warp2/work/side/dehydrate_rest.py, needs_tags.py, pieces_book.py (each step's `turn_seconds`); tests.
- **Uses:** warp2/record/kept_file.py (read_kept - the warp's measured costs, state/deadlines.json), warp2/work/cadence.py (SHARE), warp2/work/side/true_image_lessons.py (UNTRAINED_TURN_SECONDS).
- **User intention:** of the 30 s turn of the dehydrate steps - "6 do it". 2026-09-11: "adjust what fires by how much time it takes." BUILD_LOG 2390.

### `warp2/work/side/pace.py` (101 lines)

HOW LONG ONE PIECE OF WORK TAKES, AND WHETHER THE TURN HAS ONE MORE. A step that does the same small thing over and over - a clip taught, a part of a picture made - should do as many as its turn has time for and stop there, so the lane's other steps get their turns. Measured 2026-11-30 and 2026-12-01: two steps that never asked ran far past their turns (make_asked_image 8,008 s a turn against its ~900, over 73 turns), and a lane of 55 steps took 65 hours to come round, so the steps at the back ran once in two or three days. * THE FIRST PIECE OF A TURN IS MEASURED APART. It pays for whatever the turn had to get ready - a model loaded, a part made ready in a child process - which is paid ONCE A TURN, not once a piece. Folded into the pace it says a piece costs ten times what it does (the media lessons' first learn took 184.6 s and its next 17.8 s).

- **Used by:** warp2/work/side/media_lessons.py (ClipTime is this, for clips taught and held clips read); warp2/work/side/asked.py (AskedImageStep - the parts of a picture); warp2/work/side/ tests/test_a_turn_is_not_a_chunk.py.
- **Uses:** projects/behemoth_eye/eye/turn_clock.py (current - the turn this work runs inside); (stdlib) time.
- **User intention:** "smooth. This is where nothing is done in chunks. Everything is done at a gradient that can be weighted or done by exact mathematical principal for the situation." A turn that runs until its work is finished is a chunk; a turn that does what it has time for and leaves the rest where it can be picked up is the gradient. BUILD_LOG 2472 (the clips), 2479 (the picture parts).

### `warp2/work/side/pair_memory.py` (85 lines)

two scalar process counter readings around one strength call.

- **Used by:** picture_device.py; ConceptCycle strength calls; isolated tests.
- **Uses:** control/inside.py, record/swallowed.py; stdlib contextlib and time.
- **User intention:** standing hourly memory investigation; measure and store only, without retaining tensors, loading models, or restarting active work.

### `warp2/work/side/pairs.py` (115 lines)

One turn of teaching the WARP's Eye from the training blocks: each domain is a part of the Eye (the verb keeps its old name so the record of its turns carries on). Each domain's held-back accuracy also goes into the skills table (warp2/makers/skills.py, BUILD_LOG 1466), where general practice finds it.

- **Used by:** warp2/work/side/turns.py, warp2/work/side/progress.py (PairsStep.level).
- **Uses:** warp2/train/block_pairs.py (BlockPairs.train_step, through Shared.pairs), warp2/work/side/step.py, warp2/work/side/shared.py, warp2/makers/skills.py. Its pair-choosing seconds go on its line as "setup" (BUILD_LOG 2824).
- **User intention:** "get the eye in place of the pop network in all places where the master is the entire eye and all the rest are just parts."

### `warp2/work/side/pairs_child.py` (49 lines)

The Eye's block teaching (train_pairs) as a callable a child process runs: the rows chosen in the runner, as plain values, taught to the Eye in the child, the Eye saved there, and how each part does on what it held back handed back. The Eye's memory ends with the child.

- **Used by:** warp2/work/side/pairs.py (PairsStep.child).
- **Uses:** warp2/train/block_pairs.py (BlockPairs.teach); projects/behemoth_eye/eye/keeping.py (ROOM; BUILD_LOG 2860).
- **User intention:** "We can't have the program taking up the entire RAM of the device." Measured that day: train_pairs ran inside the runner for five hours, the runner grew to 10 GB private and the machine paged 8 GB; a pair let go does not give its memory back to the machine (60 pairs read and let go: 166 MB still held), so only a process ending gives it back.

### `warp2/work/side/pass_evidence.py` (89 lines)

WHETHER A STEP HAS SHOWN IT PASSES — from every lesson of the step at this size, not from a run. The old rule was PASS_STREAK lessons IN A ROW with the corrected picture nearer the truth than what was shown. Measured 2026-10-29 (progress.json): lens bending at its faintest strength, full size, beat what was shown in 271 of its last 719 lessons (38%) — ten in a row at that rate comes once in ~26,000 lessons, so the step sat 2,000 lessons and the well never moved, while colour fringing (0 of 54) and defocus (127 of 212) waited behind the front weight.

- **Used by:** warp2/work/side/true_image_lessons.py (whether a step of the true-image well has passed, is going, or is set aside).
- **Uses:** stdlib math.
- **User intention:** "figure out what's keeping it from training, or why it's stalling." Project rules: nothing in chunks — a gradient or exact maths; no limit but the design's own.

### `warp2/work/side/picture_child.py` (179 lines)

Image practice (practice_centering) and the true-image lessons (learn_true_image) run in a child process of their own, the same way the asked picture and the Blender turn do. Each body is a callable holding only paths and the turn's time, so it crosses into a spawned child. In the child the step's own body runs unchanged inside its turn clock; what it would have written into the runner's store (practice blocks, mistake notes, the Eye's facts) is handed back and written by the runner, so the child never opens a second store on the same files. When the child ends, the memory the Eye and the picture models took ends with it, so the runner's own memory stays where it was.

- **Used by:** warp2/work/side/images.py (ImagesStep.child / after_child), warp2/work/side/true_image_lessons.py (TrueImageLessonsStep.child / after_child), warp2/work/side/depth_lessons.py (DepthLessonsStep.child), warp2/work/side/eye.py (EyeStep.child - train_eye), warp2/work/side/tests/test_picture_steps_run_in_a_child.py.
- **Uses:** warp2/work/side/asked_child.py (ChildShared, MistakeNotes, replay — the same stand-in the asked picture child uses), projects/behemoth_eye/eye/turn_clock.py (turn — the turn's clock, opened where the work is), warp2/work/side/eye_facts.py (TrueImageFacts — written by the runner, into its own store). projects/behemoth_eye/eye/warp_pictures.py (FROZEN_READ - the frozen snapshots a practice round read, for its receipt).
- **User intention:** "I want you to fix everything that is wrong" — measured that night: the runner grew 3.6 -> 6.2 GB in one practice_centering turn and to ~5.9 GB in learn_true_image, and kept it. Step.child's own intention (Andrew, 2026-10-08, "go on with 3"): a long, heavy body runs in a child so the runner keeps beating.

### `warp2/work/side/picture_concepts.py` (52 lines)

Measures which picture concepts have learned anything (concept_worth.py) over every usable reference picture, and writes the report the picture round's side part reads. The machine's own work: it waits its turn and is spaced by what it costs.

- **Used by:** warp2/work/side/turns.py (one of the side steps).
- **Uses:** warp2/ask/concept_worth.py, warp2/ask/visual.py (VisualLearning: the references and the picture model), warp2/work/side/step.py.
- **User intention:** "These questions should be answered by testing what is best." This step only measures. The concept pairs get their datasets from their own step (concept_datasets_step.py, BUILD_LOG 868), chosen by how many pictures each is named on — one step measures, one feeds (smallest parts).

### `warp2/work/side/picture_device.py` (824 lines)

Which device a picture child runs on — the graphics card or the processor — chosen from what each one has done before. Each child writes a "start" line before the picture work and an "end" line when the work comes back (returned or raised). A child that crashes natively (exit 0xC0000005) or is killed never writes its end, so a start without an end is a run that did not finish — unless its own size lines show it alive up to the master deadline: that run was cut off, not crashed, and is left out of the draw (BUILD_LOG 441). The choice is a draw from each device's record of finishing (Beta(finished + 1, unfinished + 1)): an untried device is tried, a device that keeps crashing is drawn less and less, and nothing is ever ruled out for good — a temperature, not a switch.

- **Used by:** warp2/work/side/asked_child.py (AskedInChild.__call__ — before the picture body runs in its child, and after it returns).
- **Uses:** warp2/record/swallowed.py (noted — a failed ledger write is on the record); warp2/control/inside.py (_process_memory — this child's own private and working memory); stdlib ctypes, json, os, random, sys, threading, time, pathlib; torch only to ask whether the graphics card was already started in this process.

### `warp2/work/side/picture_lessons.py` (62 lines)

The Eye's picture lessons. A turn takes the next of the warp's curated pictures and teaches it in a child process (media_lessons.py), with its topic as the label. WHAT THE EYE IS GIVEN: the clip's own CHANGE FORM - its exact changes, numbers with no tokens on them (media_lessons.lessons_of, as_changes, BUILD_LOG 2829). The web-tag form of these lessons is kept beside it (media_lessons.lessons_by_web_tags) and is NOT what the turns teach; Andrew's "The tags and web tags are the tokens" (2026-12-14 23:01) is not met until they are (BUILD_LOG 2958 b, open). This header said "through the door, as tags only" from BUILD_LOG 2605 until 2026-12-15, and that stopped being true at 2829, when the lessons were changed to give change forms. It was named as wrong in 2958 d and is put right here.

- **Used by:** warp2/work/side/turns.py (ORDER, FOCUS_FIRST); tests.
- **Uses:** warp2/work/side/step.py (Step); warp2/work/side/media_lessons.py (lessons_of, MediaInChild, turn_seconds); warp2/work/side/asked_child.py (put_down_picture_work).
- **User intention:** the Eye must "take in and give dehydrated forms to include web tags"; (23:01): "Then correct it and do not leave things like that form not on". BUILD_LOG 2605.

### `warp2/work/side/picture_needs.py` (121 lines)

Each kind of the picture head asks for the pictures it shows best in. When the step it is on keeps losing — its last LOOKED lessons helped less than HELP_BELOW of the time — the dataset generation system is asked for the next of the kind's topics (lens bending: buildings, streets, rooms ...); the pictures it gathers are copied to state/visual_learning/needs/<kind>/<topic>/, which the lessons take pictures from in turn like every other source (warp2/ask/all_pictures.py "needs"). One topic at a time, no more often than ASK_EVERY for a kind.

- **Used by:** warp2/work/side/true_image_lessons.py (at the end of a turn), warp2/work/side/tests/test_picture_needs.py.
- **Uses:** warp2/train/dataset_curator.py (DatasetCurator — the dataset generation system), warp2/tags/media/pictures.py (file_of); (stdlib) shutil, time.
- **User intention:** "look into wiring the dataset generation system to this part of the eye as well as the normal concept pairs"; "go on and do so". Plan: design/plans/ DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md, step 1. BUILD_LOG 863.

### `warp2/work/side/picture_pull.py` (144 lines)

Labelled pictures pulled for every picture a person is waiting on, in the web lane, beside the picture rounds: a page of the next dataset, and more pages for the cadence's share of the time since this step last ran (2026-10-04), its pictures merged into the ledger under the ledger's lock (waited for, held only for the merge, never while downloading). The round's own search still pulls a page too; this one keeps pulling between rounds.

- **Used by:** warp2/work/side/turns.py (one of the side steps; the web lane owns it — warp2/work/lanes.py WEB_STEPS).
- **Uses:** warp2/work/side/asked.py (_requests: the pictures asked for), warp2/ask/media.py (extract_visual_subject), warp2/ask/visual.py (VisualLearning: the ledger and its lock), warp2/ask/ picture_datasets.py (one page of a labelled dataset), warp2/record/locks.py (Lock), warp2/record/stop.py (Halt), warp2/work/cadence.py (SHARE), warp2/work/side/step.py.
- **User intention:** "can we speed that up" — a page a round was about 100 pictures every 15 minutes.

### `warp2/work/side/pieces_book.py` (60 lines)

THE WARP'S OWN TURN OF THE PIECES BOOK. Each turn, in a child process (so what it reads is let go when it ends and the runner keeps beating): the next file of the KG's dehydrated folder is kept on the pieces book's shelves and read back, or - when none waits - a shelf is kept again or dug into (warp2/pieces_book/warp_turn.py). The warp's own files are only read. What was kept is said in the thread, with xz beside it.

- **Used by:** warp2/work/side/turns.py (ORDER, after dehydrate_what_is_not).
- **Uses:** warp2/work/side/step.py (Step); warp2/pieces_book/warp_turn.py (PiecesTurn - the turn's work, in a child; one_turn - run here).
- **User intention:** "The idea is to have it mine a little each run and a little each time it saves something and for it to try to do better when it has not saved a file in a while." (17:45): "it also covers itself and the kg". (2026-11-19 15:41): "well lets get the rest of it in there". BUILD_LOG 1600w.

### `warp2/work/side/practice.py` (98 lines)

The general training phase's practice: whatever needs training most, and has something to practise on, is practised this turn. BUILD_LOG (2026-11-05): when that is the Eye's part, it is practised in a child process (practice_child.py), as every other step that opens the Eye is, so the Eye's memory ends with the child; if the Eye had nothing to practise, the runner goes on to the models and the gate rules as before. BUILD_LOG 1466 (Andrew, 2026-11-08 20:44: "general practice"): the skills table's needs are practised too - the Eye's judgement part in a child (warp2/makers/judge_replay.py), games and code here (practise_skill.py).

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/make/practice.py (turn), warp2/make/ledger.py, warp2/work/side/step.py, warp2/work/side/practice_child.py (EyeLevels, JudgeLevel, PracticeEyeInChild), warp2/makers/judge_replay.py, warp2/work/side/asked_child.py (put_down_picture_work).
- **User intention:** "have a system to what needs the most training it should also look for what it needs to pratice on." 2026-11-05: "Let's do them all".

### `warp2/work/side/practice_child.py` (111 lines)

The Eye's practice (practice_what_is_weakest, when the Eye's part is what needs training most) as a callable a child process runs: the levels to try, in the order of need, as plain values. The child opens the Eye, tries each level until one is practised, saves its own ledger, and hands back what it did. The Eye's memory ends with the child. EyeLevels picks those levels in the runner without opening the Eye: the needs in order, while they are the Eye's and it has passed work at that level to practise on. JudgeLevel (BUILD_LOG 1466) picks the level whose judgement part is the biggest need in the skills table, the same way, for judge_replay.py.

- **Used by:** warp2/work/side/practice.py (PracticeStep.child), warp2/work/side/tests/test_practice_runs_the_eye_in_a_child.py.
- **Uses:** warp2/make/practice.py (eye, _passed_at), warp2/make/ledger.py (make_ledger), warp2/make/training_needs.py (needs), warp2/make/{eye_lessons,lessons}.py, warp2/makers/practise_skill.py.
- **User intention:** 2026-11-01, "fix everything that is wrong" (the picture steps moved to children that day, BUILD_LOG 1046-1050); 2026-11-05 02:02, "Let's do them all" — measured that night: this step loaded the whole Eye inside the runner, ran ~48 min against its usual 8, and the runner grew 1.75 -> 4.19 GB (restart by the hourly run, 01:58).

### `warp2/work/side/practice_draw.py` (191 lines)

THE EYE PRACTISES DRAWING. When no person's ask is waiting, the Eye draws ONE subject it has pictures of, in a child of its own (the picture Eye peaks near 6 GB, so its memory ends with the child). The subject drawn least often by practice goes next. Drawing teaches the Eye's draw action (EyePictures.generate -> answer_an_ask), marked as practice, so answers.json keeps "practice_did" beside "did". The drawing is shown in the Pictures tab and kept under state/visual_learning/practice_draws/. Why: no drawing round has run since the picture lessons became "change forms through the door" lessons, so the draw action's "did" stayed 0 after 1,100 answers - it could never learn when drawing is right.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_practice_draws_teach_draw.py.
- **Uses:** warp2/work/side/step.py, warp2/work/side/asked.py (_requests: where a person's asks wait), warp2/work/side/asked_child.py (ChildShared, put_down_picture_work), warp2/ask/visual.py (VisualLearning: the picture Eye, loaded the way every picture step does), projects/behemoth_eye/eye/warp_pictures.py (EyePictures.generate, practice=True), warp2/ask/thread.py (image_feed - the Pictures tab), warp2/record/kept_file.py.
- **User intention:** "we need to get the action side fixed". (Andrew, 2026-10-25): "just get it training on the simplest things and making pictures I can see in the picture tab". Build by protocol: Muse 3801 / BUILD_LOG 2967, handoff 2026-12-17 00:57Z; BUILD_LOG 3022. Each drawing names the drawing code it ran on (DrawnBy, BUILD_LOG 3040, Muse 3911).

### `warp2/work/side/progress.py` (115 lines)

The arithmetic of a side step's learning progress: what a turn's answer says was learned, the smoothed record of it, and each learning step's share of the machine worked out from that record.

- **Used by:** warp2/work/side/turns.py (SideTurns._record_gain, SideTurns.shares). BUILD_LOG 2720: share_factors moved to archive/2026-12-06_older_needs_counted_in - the shares go by need now (need.py); the progress record is still kept here.
- **Uses:** warp2/work/side/step.py (Step.progress and Step.level, read through the step).
- **User intention:** Fix plan 6.1: "Shares worked out again every turn from measured learning progress, not 'any ok = 1.0'." Smooth, weighted, measured — turns go where learning is (Graves et al. 2017, learning progress as the reward; Exp3's small turn for every choice).

### `warp2/work/side/proofs.py` (162 lines)

Recheck recorded proofs for drift, then try to prove up to two files that have a test and no proof yet.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/work/loop.py (Loop.recheck_proofs, Loop.proof, Loop.store), warp2/parts/reach.py (Reach — proofs a change elsewhere reached), warp2/parts/blame.py (PartBlame — which change broke which part), warp2/work/sources.py (unproven_runtime_components), warp2/work/side/step.py, warp2/work/side/shared.py; json, now_iso.
- **User intention:** Keep hunting for parts that can be proven, and drop proofs that stopped being true. Andrew, 2026-10-29: "All of the things that have been done should be training. So there should be no lack of that." (BUILD_LOG 936: every check is a training block again, as it was before Codex 665 took the feed out under a rule of its own; the observation file stays too.)

### `warp2/work/side/publish.py` (43 lines)

The warp's own turn at publishing: the public seed when the seed moved, and every new chunk of the public feed, checked and sent to the public place. With nothing new, or no public place connected, it costs a listing and says nothing. A turn that held something back says what and where.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/publish/publisher.py (Publisher), warp2/work/side/step.py, warp2/work/side/shared.py (tell).
- **User intention:** "we need an automatic." (BUILD_LOG 1492.)

### `warp2/work/side/publish_source.py` (51 lines)

The warp's own turn at sending its source: what changed in the tree since the last send, checked, recorded and sent to the tree's own repository - so what a reader outside sees is never more than a turn behind the tree. With nothing new, or the folder not connected, it costs a listing and says nothing. A turn that held something back says what kind of thing and where.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/publish/source_publisher.py (SourcePublisher, build_is_ahead), warp2/work/side/step.py, warp2/work/side/shared.py (tell).
- **User intention:** "And does this update the same as the seed" - 03:15: "Do so".

### `warp2/work/side/raw_capture_backlog.py` (60 lines)

The Eye's raw capture generations written before they were dehydrated when made, settled by the Warp itself: each turn, one bounded batch — dehydrated into the KG, read back byte for byte, and only then its original compressed and the change logged (raw_captures.py `settle`). The batch runs in a child process, so the bytes it reads are let go when it ends and the runner never grows. The cadence spaces the turns by what each one cost (its ordinary share), so training keeps the machine. A generation already settled has no plain original and is never listed again; when none is left, a turn is one folder listing and does nothing.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_raw_capture_backlog_step.py.
- **Uses:** warp2/work/side/step.py (Step), warp2/store/raw_captures.py (has_backlog, Turn — one bounded batch, in a child), warp2/settings.py.
- **User intention:** "Wait have the warp itself do it." "everything it makes should be dehydrated when it makes it and put into the kg right then." — this is the same, for what it made before.

### `warp2/work/side/refine.py` (162 lines)

One dataset refined a turn. The warp's own work first, whenever it has changed since it was last refined; then a built dataset that has grown, when its growth weighs at least the heaviest new want; otherwise the heaviest thing it knows it lacks (warp2/refine/wants.py: what Andrew listed in state/refine/wanted.json, its open needs, its skills, the files its training path still fails on, topics still teaching), from the hub.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/refine/refinery.py (Refinery), warp2/refine/block.py (BlockFiles — when the last refinement was), warp2/refine/ recipe.py (Recipe — the training path so far), warp2/refine/ wants.py (Wants — what to learn next), warp2/refine/combine.py (Combiner — skills worked up into one model), warp2/refine/ built.py (Built — datasets made from examples, and which have grown), warp2/work/side/ step.py, warp2/work/side/shared.py (tell); stdlib json.
- **User intention:** "It should be able to find and create its own datasets from work use or online search. It should then be able to refine that down to the most useful".

### `warp2/work/side/repair_temperature.py` (124 lines)

How well a repair of a broken side step is holding, as a temperature between 0 (cold: worse than before) and 1 (warm: better), 0.5 meaning no change seen. It reads the step after the repair against the step's own history before the break, with the untouched steps as the drift candle: clean  - turns that ended "ok" AND stepped past no error, out of all turns since (an "ok" won with a try/except is not clean); gain   - the step's measured learning progress since, against before, less what the other steps drifted by over the same time; time   - its seconds per turn since, against before. The temperature is the mean of the parts that have evidence. There is no pass mark: a colder repair is ranked higher when it is offered again.

- **Used by:** warp2/work/side/self_repair.py (SelfRepair — the before snapshot when a repair is offered, the after record on each turn of the repaired step, the rank of a repair offered again).
- **Uses:** nothing (plain numbers in, plain numbers out).
- **User intention:** no solid bars, only adaptive temperatures; reality and history are the judges. Fix 7.8 had a repair "proven" when its step next ended "ok", which a try/except can fake (open item b).

### `warp2/work/side/research_reliability.py` (121 lines)

THE WARP'S TURN OF SAYING HOW FAR ITS RESEARCH CAN BE RELIED ON. It takes the research whose whole is not held (a paper left as its link). Each turn one model that has not yet said is asked about one such source - a single call, so the turn stays short - and its answer is kept as a judgement like the KG's others (who, about what, what it saw, its degree) with its reason. When every model of the fleet has said, the source is given `reliability` (the degree they come to together - a short value, so the KG's own tag network makes it a tag on the source) and `reliability_why` (each model's reason and degree) beside it.

- **Used by:** warp2/work/side/turns.py (ORDER, after keep_papers_whole).
- **Uses:** warp2/work/side/step.py (Step); warp2/research/reliability.py (asking, answer_of, joined); warp2/store/sureness.py (restate - how sure the source is, measured from the judges, once all have said); warp2/work/side/whole_papers.py (STATE, LINK_ONLY); the loop's store and fleet.
- **User intention:** "lets add a degree of reliability to research when it is not the main source that we can get form all the models that touch it with a reason on the tag." BUILD_LOG 1845r.

### `warp2/work/side/seed.py` (44 lines)

The warp's own turn at growing its seed: the code tree is fingerprinted, and when it moved since the last seed (or there is none) the whole seed is packed to state/seed/warp_seed.zip with the Light Eye slice beside it and the KG told. An unchanged tree costs one listing and nothing else.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/seed/grow.py (SeedGrower; it also keeps APEX/WARP3_SEED up to date through warp2/seed/publish.py), warp2/work/side/step.py, warp2/work/side/shared.py (tell).
- **User intention:** "we need to get it building the warp seed." Andrew, 2026-10-18 (muse-70): "The seed is a zip in the Drive."

### `warp2/work/side/self_repair.py` (201 lines)

When a side step breaks, the file it broke in is offered as `revise` work, with the error in the sentence the fix has to meet. The same lane that builds and revises everything else then tries to fix it. The more times in a row the step has failed, the higher the work is ranked. A repair closed as done is then read as a TEMPERATURE on every turn of its step (clean finishes, measured gain and time against the step's own history, the other steps as the drift candle). A break in the same file, or an error stepped past in it, offers the repair again, ranked higher the colder it ran (open item b, 2026-10-17; it replaces the 7.8 check).

- **Used by:** warp2/work/side/turns.py (SideTurns._run, after a side step fails).
- **Uses:** warp2/work/queue.py (WorkQueue.offer, Refused), the loop's store (assert_fact), warp2/work/side/shared.py (tell), warp2/improve/route.py (a warp part, governing or not, is offered as improve work), warp2/work/side/repair_temperature.py (how well a repair is holding).
- **User intention:** "try to correct its own problem." Until now a side step that broke only left an error line in the journal. Nothing turned it into work, so `train_chat` failed the same way nine times and nothing tried to fix it.

### `warp2/work/side/sentence_roles.py` (46 lines)

THE TURN THAT FINDS THE PARTS OF A SENTENCE. The tag system has always broken text into single words, short phrases and carried values, and never into what KIND of word a word is - while code has had its kinds (FunctionDef, Assign, If) and its shapes since 2026-09-23. This turn finds the kinds for words, from the warp's own sentences, and keeps them where anything that tags text can read them. It does nothing on a turn where the text has not changed, so it costs the lane one count of sentences rather than one pass, and the pass itself is one reading and one set of sums - about twenty seconds on the whole of the warp's prose when measured.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/tags/sentences/learn.py (one turn of finding the roles), warp2/work/side/step.py.
- **User intention:** "then lets get the sentence parts in". BUILD_LOG 2482.

### `warp2/work/side/set_aside.py` (37 lines)

WHICH ADAPTERS A TURN SET ASIDE, ON THE TURN'S RECEIPT. When a side's width changes, its adapter is set aside and a fresh one starts (adapters.py writes the line). A turn's receipt now names the lines written during that turn - so a round that starts an adapter fresh says so, with the old one's held-back score beside it, and a drop in that part's score is read as a fresh start, not as the Eye getting worse.

- **Used by:** warp2/work/side/media_lessons.py (MediaLessons.body - the sound, picture and video lesson turns), warp2/work/side/eye_from_models.py (one_turn - the Eye taught from the models' answers); warp2/work/side/tests/test_a_turns_receipt_names_the_adapters_it_set_aside.py.
- **Uses:** projects/behemoth_eye/eye/adapters.py (Adapters.retirements - one line per adapter set aside, with its own last held-back score, BUILD_LOG 2828/2830), read only.
- **User intention:** "Quit leaveing tings not done get it done" (closes 2832.11).

### `warp2/work/side/share.py` (86 lines)

The warp's own turn at sharing its public side (BUILD_LOG 1155): this machine's new public facts written to its feed, then every other machine's feed read from where it got to — half the turn's seconds each. With no other machine yet, it only writes, so the feed is whole when one comes. Said in the thread only when something moved. Zero trust (BUILD_LOG 1156): only machines Andrew trusted by their key's fingerprint are read; a new machine waiting, or one stopped (a bad chunk, a fork, a changed key), is said in the thread. Levels and families (BUILD_LOG 1159): each turn this machine keeps its standing — its family and level — and, when it is the family's personal nexus, takes in the machines Andrew trusted; what changed is said.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/share/ (ShareHome, FeedWriter, FeedReader, Peers), warp2/nexus/here.py (FamilyHere — this machine's standing), warp2/settings.py (number), warp2/work/side/step.py, warp2/work/side/shared.py (tell).
- **User intention:** "all of the ones connected should have the same updating public kg ... So there needs to a lot of communication." And 23:33: "We also need to have it work in a zero trust way." 2026-11-04 00:01: "the system recognizes levels of control."

### `warp2/work/side/shared.py` (69 lines)

What the side steps share: one training-block store, one pairs trainer, and one way to tell Andrew what happened in the Action Centre thread.

- **Used by:** every step in warp2/work/side/.
- **Uses:** warp2/train/training_blocks.py (TrainingBlockIngestor), warp2/train/block_pairs.py (BlockPairs), warp2/ask/thread.py (Thread, WARP).
- **User intention:** "make sure all of the parts are hooked up inside of it" — one of each, so every step writes into the same training blocks.

### `warp2/work/side/shelf_reread.py` (98 lines)

THE SHELF RE-READ AS THE WARP'S OWN SIDE STEP. Each turn, in a child process, the re-read of the pieces book's shelves (warp2/pieces_book/ reread.py) is carried on for the seconds of the turn: every shelf file read back again and checked against the sha256 it was kept with. Its own step, not a share of the pieces book's turn, so when the book is sick the check that would show it keeps running (Muse 3855). The turn is as long as the longest one file has taken (measured), the cadence spaces it by what its turns cost. A full re-read done, the step rests as long as that re-read took, and reads again at once when it found any file not the same. Read only on the shelves: nothing is set aside or re-kept here. User intention (Andrew's protocol: keep everything, measure it, show it; temperatures, not bars; BUILD_LOG 3004/3005; Muse 3850/3852/3855).

- **Used by:** warp2/work/side/turns.py (ORDER, after keep_in_the_pieces_book).
- **Uses:** warp2/work/side/step.py (Step); warp2/work/side/own_turn.py (turn_for); warp2/pieces_book/reread.py (reread_all, due, longest_file); projects/behemoth_eye/eye/turn_clock.py (current - the seconds left of the turn, in the child).

### `warp2/work/side/size_that_fits.py` (77 lines)

THE TOP OF THE SIZE LADDER IS THE BIGGEST SIZE THIS MACHINE CAN TRAIN AT, NOT FULL SIZE. A rung fits when, by what its lessons measured to cost here (the kept rows' `seconds`, teaching and reading alike), the evidence the pass bar asks for (PASS_STREAK lessons) can be taught within one turn. A rung never measured yet fits (it is measured by being taught). The rung a turn works at is the saved rung or the highest that fits, whichever is lower; a step passes at that rung when the next does not fit — full size is the top only when it fits too. Measured 2026-10-30: at full size one look-ahead reading of six frames took 27 minutes and a turn taught one lesson; at 1/2 the same turn taught dozens.

- **Used by:** warp2/work/side/true_image_lessons.py (the rung a turn works at, and whether that rung is the top of the ladder for now).
- **Uses:** stdlib statistics.
- **User intention:** "why they're not running at full size ... shouldn't be the criteria that you should base things around of. The reason why they trained at lesser size is so they could be trained at all in a manner that we could actually get some data from. We need to work with what we have here. Everything is running like shit because it's so small. It's going to run like shit until we get to a certain size. So we have to deal with what we have until we can fit it in.

### `warp2/work/side/skill_work.py` (127 lines)

A topic the code, logic or maths step has no hand-written proof for becomes build work: an area of the `skills` project, whose artifact is projects/skills/<code|logic|math>/<slug>.py. The loop's own build lane writes it, the gate checks it, and a test proves it. Only then is the topic proven, and its code is the training text. Also takes back logic claims no proof stands behind.

- **Used by:** warp2/work/side/code.py, warp2/work/side/logic.py, warp2/work/side/maths.py.
- **Uses:** warp2/store/projects.py (the loop's Projects board: open, add_area, names); the loop's store (verified_by, invalidate, facts - BUILD_LOG 1656c).
- **User intention:** "If shit like that is wrong fix it" — said of the code and logic steps calling topics proven with tests of something else. And 2026-09-18: bigger things should use the smaller things; it should try to do every part of a task with smaller or simpler parts.

### `warp2/work/side/sound_lessons.py` (58 lines)

The Eye's sound lessons as one of the warp's own steps: real sounds (ESC-50) read through the Eye's sound head and taught to its "sounds: esc50" part, in a child process (media_lessons.py). WHAT THE EYE IS GIVEN: the clip's own CHANGE FORM - its exact changes, numbers with no tokens on them (media_lessons.lessons_of, as_changes, BUILD_LOG 2829). The web-tag form of these lessons is kept beside it (media_lessons.lessons_by_web_tags) and is NOT what the turns teach; Andrew's "The tags and web tags are the tokens" (2026-12-14 23:01) is not met until they are (BUILD_LOG 2958 b, open). User intention (Andrew, 2026-11-23 10:57, "suere" - to: a sound step that feeds real audio to the Eye).

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_sound_and_video_lessons.py.
- **Uses:** warp2/work/side/step.py (Step), warp2/work/side/media_lessons.py (MediaInChild, lessons_of, turn_seconds), warp2/work/side/asked_child.py (put_down_picture_work).

### `warp2/work/side/step.py` (163 lines)

What every side step is: a verb, a target, what it produces, whether its time share follows competence, and one body the pathway runs.

- **Used by:** every step in warp2/work/side/, warp2/work/side/turns.py, warp2/work/side/progress.py (Step.progress).
- **Uses:** warp2/work/side/shared.py (Shared), traceback (where a body broke, for warp2/work/side/self_repair.py).
- **User intention:** "make sure all of the parts are hooked up inside of it" — one shape, so the loop can take any step's turn the same way.

### `warp2/work/side/tag_catchup.py` (38 lines)

The general training phase's turn at tagging: the newest thing made that not every model has tagged is tagged by every model that has not.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/make/tag_catchup.py (turn), warp2/make/ledger.py, warp2/work/side/step.py.
- **User intention:** "lets have the newest things made during the run that were not tagged by everything be tagged by everything in the general training".

### `warp2/work/side/tag_repair.py` (65 lines)

THE DEEP TAG REPAIR, FOR OLDER THINGS. The judge of everything new repairs the tags of the newest things as it reads them (warp2/work/side/turn_judge.py). This step goes over the whole KG behind it: every thing, in the order of its name, from where the last turn stopped, has every fact true of it offered again to the tag types as they stand now (warp2/tags/repair.py). When it reaches the end it begins again, so a tag type made tomorrow reaches everything written before it. The turn stops when its time is up and keeps its place (state/work/tag_repair.json).

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/room/side_step_jobs.py (BODIES: done in spare memory too); tests.
- **Uses:** warp2/work/side/step.py (Step); warp2/tags/repair.py (repair_thing); the store (things_in_order, name_of); warp2/work/side/kg_notes.py (out_of_turn); warp2/record/kept_file.py.
- **User intention:** tag repair on the judge step, "and keep it elsewhere in a deeper way the judge will be for the newest and the other will be for older things". BUILD_LOG 2613.

### `warp2/work/side/tag_types.py` (41 lines)

General training's turn at the tag system: one new tag type proposed by a model, checked by code, judged by every model and decided by the arbiter. Said in the thread.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/tags/proposals.py (turn), warp2/make/ledger.py, warp2/work/side/step.py.
- **User intention:** new tag types are made by the models; their application is automatic.

### `warp2/work/side/to_the_kg.py` (156 lines)

THE FOLDER TO THE KG. WARP3/to_the_kg/ is where every new file from the builders' side goes - handoffs, relay replies, notes, design words. Each turn, in a child process, what is in it is dehydrated, then compressed, into the KG through the warp's own door (collection "to_the_kg", in corpus/text/to_the_kg: every file dehydrated first - text, or any other file as its very bytes - and its part then coded to its information; never only compressed, BUILD_LOG 2258), proved by giving it back byte for byte, named in the KG (kind kept_file, sha256, bytes, kept_in, came_from), and only then taken out of the folder. A file that does not come back the same stays in the folder, and is counted.

- **Used by:** warp2/work/side/turns.py (ORDER, after dehydrate_what_is_not); warp2/work/side/tests/test_the_folder_to_the_kg.py.
- **Uses:** warp2/work/side/step.py (Step); warp2/corpus/convert/outside.py (bring_in - the warp's own door for things from outside: every file dehydrated by the text keeper, then compressed in its part, each given back byte for byte before the KG is told and the file removed); warp2/record/kept_file.py (read_kept, write_kept); projects/behemoth_eye/eye/turn_clock.py (the turn it runs inside); (stdlib) hashlib, shutil, time, pathlib.

### `warp2/work/side/tree_need.py` (46 lines)

How much each label of a lesson part needs teaching, by how thin its concept's tree is. A label's concept is "<part>: <label>" in the Eye; what feeds it is counted in the Eye's own book (how many pairs it has fired on top of). A concept nothing feeds needs teaching whole (1); each thing that feeds it makes its need smaller (1 / (1 + how many)) - a gradient, no bar. With no Eye to ask (a stand-in book in a test) every label needs the same.

- **Used by:** warp2/work/side/media_lessons.py (MediaLessons.body - which label's clip a lesson turn teaches next); warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py.
- **Uses:** the open Eye's own book of what fired on top of what (projects/behemoth_eye/eye/dependencies.py, Dependencies.count), read through the lesson's Eye book; nothing is imported.
- **User intention:** "they should form trees that funnel into bigger concepts". (17:33, to the list of what was not done - "the lesson chooser by thinness"): "then continue".

### `warp2/work/side/triage.py` (38 lines)

Look at a few images Andrew marked "I don't know" and stage a guess for each.

- **Used by:** warp2/work/side/turns.py.
- **Uses:** warp2/ask/image_triage.py (ImageTriageHandler), warp2/work/side/step.py.
- **User intention:** "there needs to be something to handel the I dont know images"

### `warp2/work/side/true_image_choice.py` (283 lines)

WHICH KIND OF ERROR THE WELL TEACHES THIS TURN. Before, the well was a ladder: 19 kinds x 4 sizes x their strengths, and it moved only on a pass streak at full size. After three days it stood on kind 1 of 19, size 1 of 4 — the ladder was a gate on every kind behind it. Now each turn picks its kind by worst times front (warp2/train/worst_first.py): - the front is the kinds in the order light travels (lens bending first), the well's own KINDS; - a kind's error is its lessons' off_corrected / off_shown (1: no better than what it was shown), smoothed the way the record smooths every reading (progress.smoothed), over its kept rows in order; rows with nothing to see or from the not-real head are left out; a kind never taught has no error — as bad as it gets, so it is tried; - its wait is the time since its last lesson.

- **Used by:** warp2/work/side/true_image_lessons.py (body: which kind this turn teaches; competence); warp2/work/side/tests/ test_true_image_choice.py; design/tests/test_andrews_design.py.
- **Uses:** warp2/train/front.py, warp2/train/worst_first.py, warp2/work/side/progress.py (smoothed — the record's own smoothing); (stdlib) math, time.
- **User intention:** "set up the trainer to train the most basic concepts first ... That way it learns the most basic concepts and folds out from there"; "we need to not block it from learning higher concepts just because it hasn't proven something. The fact that it hasn't proven something shouldn't be a barrier ... it shouldn't be a problem if we learn off of fake things and refine them down later."

### `warp2/work/side/true_image_lessons.py` (2,391 lines)

Stage 1, the true image, running in the warp: on every turn this step is given, the next true frames (Hypersim renders, which have no lens), each made into the well's next lesson (every kind of error in the order light travels — lens bending first, compression last — the picture at its own size first, the strongest strength first, both ways — BUILD_LOG 723) and taught to that kind's own concept pair: its positive learns the true picture, its negative the error itself (BUILD_LOG 714). Before each lesson the concept corrects the frame it has not learned yet, and how far the shown picture and its corrected one are from the truth is kept (a temperature).

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_true_image_lessons.py.
- **Uses:** warp2/work/side/step.py, warp2/work/side/true_image_choice.py (which kind this turn teaches — worst times front, BUILD_LOG 903), warp2/work/side/pass_evidence.py (pass / set aside / going, from every lesson of a step — BUILD_LOG 945), warp2/work/side/size_that_fits.py (the rung this machine can train at — the ladder's top for now, BUILD_LOG 954), state/control/tight_read_budget.request (one-shot tight true-nought reading — BUILD_LOG 1130), warp2/ask/depth_frames.py (HypersimFrames: rendered frames, no lens — reality), warp2/ask/thread.py (image_feed), warp2/ask/media.py (record_image_catalog), projects/behemoth_eye/eye/errors (lesson_well: the well in order, every kind; error_concept: one concept pair per kind; unexplained: Suspects); numpy, torch, PIL; (stdlib) json, time, pathlib, collections, statistics.
- **User intention:** "We have to start at true point of view, and the only way to get true point of view is to map out distortion ...

### `warp2/work/side/turn_book.py` (112 lines)

When each side step last had its turn, kept on disk. The next turn goes to the due step that has waited longest; a step that has never run has waited longest of all. A TURN IS A TURN WHEREVER IT WAS TAKEN: nine of these steps are also odd jobs, done in spare memory by another process, and `waited` counts that run too (BUILD_LOG 2480) - without it the lane read a step that ran twelve minutes ago as having waited 65 hours.

- **Used by:** warp2/work/side/turns.py (SideTurns — which side step goes next).
- **Uses:** warp2/util.py (atomic write); state/room/side_step_turns.json, written by warp2/room/side_step_jobs.py (an odd job's turn - read, never written, from here); stdlib json, time.
- **User intention:** 2026-09-24: "are all of the systems working, and is anything left out." Four side steps (weigh_the_gate, break_down_parts, refine_datasets, tend_the_fleet) had never run once: the turn order started again from the first step every time the warp restarted, and it restarts on every code change, so the steps at the end of the list never got a turn. 2026-12-01 (measured): and the odd jobs' turns were not in this book at all, so the rule above was being decided on half the record.

### `warp2/work/side/turn_judge.py` (536 lines)

THE JUDGE OF EVERYTHING NEW THE WARP DOES. A warp step of its own. Each turn it reads what has been written to the journal since it last looked - every finished turn of every step - and puts it, a numbered line a turn, before ONE model as the judge. The models take the judge's seat in turn. For each line the judge says one of: IMPROVED       - the turn made something better, or something new that is of use; BEST POSSIBLE  - the turn shows proof this is the best that can be done on this machine; FAILED         - anything else. A turn that ran and gave nothing, was skipped, asked for nothing, or was turned down is a failure, the same as one that broke. The verdict goes on the record of the model that did the turn (warp2/train/outputs.py - the record the models are graded and trained from, and the Eye is taught from), with the judge named and its reason.

- **Used by:** warp2/work/side/turns.py (ORDER); tests.
- **Uses:** warp2/work/side/step.py (Step); warp2/publish/sent_builds.py (SentBuilds - what was sent to GitHub, build by build); warp2/chat_learning/cuts.py (CutRecord, line_for - the history cuts of conversations, BUILD_LOG 2718); warp2/train/outputs.py (Outputs - each model's record: what it gave, and how it was graded); warp2/record/kept_file.py; (stdlib) json, math, re, pathlib.
- **User intention:** "We simply set these kind of results as failures and tack them on the models recorded and we will have each model take turns playing the role of judged of this kind of failures. The pass conditions should be improvement or proof best possible on current machine." "We should make the judge a new warp step that goes over anything new". BUILD_LOG 2609. (2026-12-04 22:56): "The judge should do the things sent to GitHub as well." BUILD_LOG 2663.

### `warp2/work/side/turns.py` (1,293 lines)

Gives the side steps their turns inside Loop.run. At most one side step a pass, chosen in rotation from the ones the cadence says are due, and each one run through the pathway so it has a stop check, a deadline and a journal entry.

- **Used by:** warp2/work/loop.py (Loop.run, once per pass).
- **Uses:** warp2/work/side/{shared,asked,eye_book_small,depth_lessons,sound_lessons,video_lessons,volume_lessons,true_image_lessons,images,triage,games,code,make_code,house_steps,logic,maths,fleet, proofs,pairs,eye,chat,wise_men,inflate,builds,models_life,gate_candles,break_down,refine,turn_book,blender,capability,make_eye,tag_catchup,practice,doctor,assemble_webs,tag_types,keep_outputs,raw_capture_backlog,dehydrate_rest,to_the_kg,pieces_book,shelf_reread,whole_papers,research_reliability,seed,share,picture_concepts,picture_pull}.py, warp2/work/cadence.py (via the loop), warp2/ask/waiting.py, warp2/record/pathway.py (act), warp2/work/lanes.py (which steps this process's lane owns), warp2/control/reload_waiting.py (a round makes way for a reload, BUILD_LOG 2537), warp2/work/side/failures.py (StepFailures — spacing a step that keeps failing), warp2/work/side/self_repair.py (SelfRepair), warp2/work/side/repair_temperature.py (the step history a repair is read against), warp2/work/side/need.py (BUILD_LOG 2719 - each learning step's share and place by its need), warp2/work/side/progress.py (learning progress and the shares worked out from it).
- **User intention:** "First we need to make sure all of the parts are hooked up inside of it." Chose: hook them into Loop.run, not keep the hand-made loop. 2026-11-09 19:05 (BUILD_LOG 1484): the model house's two turns. 2026-11-13 17:27 (BUILD_LOG 1614c): "ok make sure it all goes in the kg and keep going" - a training round takes what was asked for between its steps.

### `warp2/work/side/video_lessons.py` (58 lines)

The Eye's video lessons as one of the warp's own steps: real video clips (Kinetics-mini) read through the Eye's video head (frames through time) and taught to its "videos: kinetics_mini" part, in a child process (media_lessons.py). WHAT THE EYE IS GIVEN: the clip's own CHANGE FORM - its exact changes, numbers with no tokens on them (media_lessons.lessons_of, as_changes, BUILD_LOG 2829). The web-tag form of these lessons is kept beside it (media_lessons.lessons_by_web_tags) and is NOT what the turns teach; Andrew's "The tags and web tags are the tokens" (2026-12-14 23:01) is not met until they are (BUILD_LOG 2958 b, open). User intention (Andrew, 2026-11-23 10:57, "suere" - to: a video reader and a step that teaches from it).

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_sound_and_video_lessons.py.
- **Uses:** warp2/work/side/step.py (Step), warp2/work/side/media_lessons.py (MediaInChild, lessons_of, turn_seconds), warp2/work/side/asked_child.py (put_down_picture_work).

### `warp2/work/side/volume_lessons.py` (56 lines)

The Eye's 3-D lessons as one of the warp's own steps: the study's 3-D figures as volumes (warp2/ask/volume_clips.py) given to the Eye as their exact change form through the 3-D door ("volume changes") and taught to its "volumes: solids as changes" part, in a child process, as the sound and video lessons are.

- **Used by:** warp2/work/side/turns.py (ORDER, FOCUS_FIRST); warp2/train/closeness.py (its ring); warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py.
- **Uses:** warp2/work/side/step.py (Step), warp2/work/side/media_lessons.py (MediaInChild, lessons_of, turn_seconds, held_level), warp2/work/side/asked_child.py (put_down_picture_work).
- **User intention:** a sound, a video and a 3-D volume as their change forms - "We need to set dehydration as a universal input". (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.9).

### `warp2/work/side/web_tag_form.py` (71 lines)

A CLIP AS THE LESSONS THE EYE'S DOOR TAKES. A clip's array is written against the arrays' web-tag book (kept beside the Eye) and given as windows of web-tag entries, spread evenly over the clip - the dehydrated form, through the door as tags, never as an array. The book is opened once a turn and kept at its end. A clip whose written form is not smaller than its raw data is refused (size_check.py, BUILD_LOG 2755).

- **Used by:** warp2/work/side/media_lessons.py (MediaLessons, when its lessons are taught as web tags); warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py.
- **Uses:** projects/behemoth_eye/eye/made_of/{kept_book,door_form,size_check}.py (the book beside the Eye; the door's form). (BUILD_LOG 2697: build_up.py, the stand-in breakdown, is retired - the Eye's own look breaks a clip into concepts now, eye/lesson_look.py.)
- **User intention:** "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS". (17:12): parts not trained in that form "ARE USELESS". (18:22): "Then continue till all is done".

### `warp2/work/side/webs.py` (99 lines)

The webs' own turn, taken every pass: 1. a reading of every web — what it holds, what arrived since the last turn, who feeds it, and whether it has gone quiet for longer than it usually does; 2. one web's question put to the outside world — the thinnest thing it holds, asked of the literature and everywhere else that answers (warp2/research/sources.py), the answer written into that web. The webs take turns, so every web is researched over a run; 3. what crosses between the webs: subjects that are already in two of them, and names that meet across them. Andrew, 2026-09-20: "We need to make sure there are systems to fill out each web that run each run", "along with something that tries to connect them", "They should all do internet research as well."

- **Used by:** warp2/work/side/turns.py (the side-step rotation).
- **Uses:** warp2/store/web_keeper.py (the reading of every web), warp2/store/web_fill.py (one web's look at the outside world), warp2/store/web_joins.py (what crosses between them), warp2/store/web_membership.py (the webs themselves), warp2/work/side/step.py, warp2/work/side/shared.py.
- **User intention:** Every web is fed by the machine's own work; this is what makes sure of it, says so when something is starved, and brings in what the machine cannot learn from itself.

### `warp2/work/side/whole_papers.py` (262 lines)

THE WARP'S TURN OF KEEPING ITS PAPERS WHOLE. Every paper the research found is given a link to the whole paper (whole_link), and the whole text is kept in the KG's evidence where it can be. BUILD_LOG 2505 - WHY THIS TURN NO LONGER WAITS ON arXiv. arXiv asks for three seconds between requests. This step used to do the fetching inside its own turn, which meant a turn read `seconds / 3` papers - and turns are seconds long, so it read ONE, once every ten to fifteen hours. Measured 2026-12-01: 3,435 papers named in the KG, ONE kept whole, and nothing wrong with the step at all. The waiting was in the wrong place. Now the turn does only the work: it asks for the papers that are not settled, makes sure a process of its own is fetching them onto a shelf (warp2/research/fetch_ahead.py, one at a time), and writes in as many papers off that shelf as its own time allows - no network, so no spacing.

- **Used by:** warp2/work/side/turns.py (ORDER, after keep_in_the_pieces_book).
- **Uses:** warp2/work/side/step.py (Step); warp2/research/whole_paper.py (WholePapers, link_of, arxiv_id, ARXIV_SPACING); warp2/research/papers_waiting.py (Waiting - the shelf and the measured pace); warp2/research/fetch_ahead.py (shelf_in - where the shelf is); warp2/record/detached.py (start_once, running - the fetching process, one at a time); warp2/research/paper_forms.py (sections); the loop's store (attributed, assert_fact, evidence); projects/behemoth_eye/eye/turn_clock.py (current).
- **User intention:** "Let's change the system to where if it doesn't keep the whole paper it keeps a link to it. With the ratios we have been getting on text data we should be able to handle keeping the whole paper now. We just have to be smart about how we keep it." BUILD_LOG 1800p. "it should keep all research papers and users intentions no matter what" - so how many papers are kept cannot depend on how long a turn happens to be. BUILD_LOG 2505.

### `warp2/work/side/wise_men.py` (41 lines)

One stage of a 3 wise men round each turn (warp2/wise_men). Chat only; the older chat learning (warp2/work/side/chat.py) stays for the warp's own work. It is practice, so its share of the machine follows competence.

- **Used by:** warp2/work/side/turns.py (ORDER).
- **Uses:** warp2/wise_men/rounds.py (WiseRound), warp2/models/roster.py (read — who is legacy), the loop's fleet, the shared training-block ingestor, warp2/work/side/step.py.
- **User intention:** "Lets have the old system in there as well it is for self work and the 3 wise men is just for chat."

### `warp2/work/side/worker_areas.py` (93 lines)

THE TURN THAT GIVES OUT THE PARTS AND LOOKS AT ONE OF THEM. Nine workers build this tree and none had a part of its own, so the same part was rebuilt by three hands and nobody answered for it. Each turn this step: * gives every part the record names to whoever has HELD the most work in it, writing state/builders/owners.json (re-measured every turn, so an owner another worker has passed hands the part over); * reads ONE part against its own headers - the part looked at longest ago - and says how many of its files say less than they use. One part a turn, so a turn's work does not grow with the tree. It says what it did in plain words on the loop's line, so whoever is watching sees who answers for what without opening a file.

- **Used by:** warp2/work/side/turns.py (ORDER); warp2/work/side/tests/.
- **Uses:** warp2/work/side/step.py (Step); warp2/builders/owners.py (Owners - who answers for which part), warp2/builders/brief.py (Brief - the words a worker is handed), warp2/builders/keeping.py (Keeping - a part read against its own headers); stdlib time, pathlib.
- **User intention:** "segregate models to continuous task such as one for the gui one for model research and one for another part and so on where when we build that model makes sure the parts of that part it is looking into is the best that can be there and follows the intentions of why it is there. We need to get to a continuous improvement cycle."

### `warp2/work/sources.py` (890 lines)

Where work comes from. Each detector asks the store one measurable question, and every item it raises must say how it will be known to be done. Offering stops the moment the queue says no.

- **Used by:** the loop, which derives work and offers it to the queue.
- **Uses:** warp2/store/store.py (every gap is a question the store answers), warp2/store/index.py (what defines and calls what), warp2/store/overgraph.py (what is described and what is not), warp2/store/projects.py (artifact_for — the ONE owner of "is there anything here a test could be written against", read here and by the loop's obligations so the two cannot disagree), warp2/work/queue.py (which refuses when it is full), warp2/research/weak_spots.py (boost — a weak spot lifts its research), warp2/work/settled.py (whether a gap that was set down may be raised again yet), warp2/work/governed.py (whether the run may change the target at all), and the receipt lane (which distinguishes an unknown effect from a retryable loop attempt), warp2/work/research_lift.py (research ranked up by its own backlog), warp2/work/prove_next.py (owed — the proofs of accepted builds still to ask for), warp2/improve/route.py (a change to the warp becomes improve work).
- **User intention:** "The loop must never sit idle" — but WARP took that as licence to derive 30,446 items and finish 185. Never idle and never bounded are different rules, and only the first one was written down. Here sourcing runs until the queue refuses it, which is the same sentence read the other way: the loop is never idle WHILE there is room, and never fills the room it does not have.

### `warp2/work/truth.py` (475 lines)

When a unit of work is finished. The reason an item was raised is a measurable condition; the item closes when that condition is no longer true, and a worker saying "done" is not that condition.

- **Used by:** the loop, which settles every unit of work through it.
- **Uses:** warp2/store/store.py (the check is a question the store answers), warp2/work/queue.py (which is told done or sunk, never both), warp2/settings.py, warp2/train/repair.py (practice switches models instead of being set down).
- **User intention:** "testing as we go" — the thing that makes the ledger honest. WARP could mark work complete on the strength of the actor's own report, so 185 finished items proved only that 185 reports were written. Here the gap that raised the work has to have closed, and the check is run by someone other than whoever did the work.

### `warp2/work/usefulness.py` (83 lines)

How useful each sweep has been, and whether it is its turn. A sweep that finds something every time runs every time; one that finds something one time in twenty runs about one pass in twenty; the moment it finds something it runs again the next pass. Something it must not miss — the tree changing — makes it run whatever its record says.

- **Used by:** warp2/work/loop.py (Loop.pass_once — the sweeps that follow a re-read of the tree run as often as they find something).
- **Uses:** stdlib json, pathlib.
- **User intention:** "it only calls things when needed"; "nothing is done in chunks. Everything is done at a gradient". Measured that day over two days of runs: join, adopt, retire, discover skills, compose recipes, skill bible and project runs each ran 92 times and found nothing 79-90 times, about 17 seconds a pass between them.

### `warp2/work/user_tasks.py` (389 lines)

Unified manager for user-tasked work and active workflows. Ensures user tasks stay visible on the right until done, cannot stop until they pass verification, and gives the user full power to rate the job and redo it with a statement if they think it is not done yet.

- **Used by:** warp2/app/parts/now_view.py (right sidebar user tasks view), warp2/work/queue.py, warp2/ask/taking.py.
- **Uses:** warp2/ask/inbox.py, warp2/ask/thread.py, warp2/util.py, warp2/store/store.py, warp2/work/queue.py.
- **User intention:** "lets work on the workflow and user tasked work system it should show up on the right until it is done and should not be able to stop until it passes what it has done and allow the user to rate the job if the user thinks it is not done with a statement and redo it."

### `warp2/work/warp_tasks.py` (183 lines)

Unified manager for autonomous internal warp-tasked work (skills, code derivations, module splits, improvements, and system verifications).

- **Used by:** warp2/app/parts/warp_tasks_view.py, warp2/work/queue.py.
- **Uses:** warp2/store/store.py, warp2/work/queue.py, warp2/util.py.
- **User intention:** "make it its own pathway and make something smaller that just shows a min of them below it for warp task like that and have them follow the same striengent path as user task. They should be seprate though to define user task as the thing to interact with and the others to be dealt with by the warp."

### `warp2/work/web_lane.py` (214 lines)

The web lane as a process: research items, new questions and the dataset search, while the card lane builds and trains. `run` is the lane itself. WebKeeper lives in the card lane's process and keeps one web lane running: it starts it, and starts it again when it has ended and its beat has gone quiet — waiting longer each time it ends quickly, so a lane that cannot start is not started over and over.

- **Used by:** warp2/run.py (`web` runs the lane; `go` keeps one running beside the card lane through WebKeeper).
- **Uses:** warp2/record/quiet.py (no console window, 2026-10-08), warp2/work/loop.py (Loop, with lane=web — the same doors for warp2/work/card_beat.py (gone — the card lane that started it has died), doing and settling a unit), warp2/work/lanes.py (Lane, WebBeat), warp2/research/look.py (web_fetcher), warp2/record/locks.py (one web lane per workspace), warp2/record/processes.py (registered, so ALL_STOP ends it with everything else), warp2/record/stop.py (Halt), warp2/record/heartbeat.py (BEAT_SECONDS, SILENT_SECONDS); stdlib subprocess, sys, time.
- **User intention:** 2026-09-24: "plan it out first and make sure that it will work and be the best that can be done" — then "ya go on and do so". And: "there should not be a time out just a check to make sure it is still running", and "if everything fails then it tries again with more and more time".

## Tests

- `warp2/work/side/tests/__init__.py` - Package marker for the side-step tests.
- `warp2/work/side/tests/test_a_behind_step_goes_first_once_a_round.py` - A step that stays behind is put first once a round, not every other turn: in a round with a training step, a step that is always behind and a plain step that has waited, the plain step gets its turn in the same round (BUILD_LOG 2261).
- `warp2/work/side/tests/test_a_bend_across_two_heads_is_not_a_number.py` - When the reality gate sends the bent picture to one head and the clean truth to the other, bend_moved stays empty (no subtraction across two heads) and the row names both heads and says why in plain words.
- `warp2/work/side/tests/test_a_clip_is_taught_from_its_small_form_the_first_time_too.py` - A clip read from its file for the first time is kept small and then READ AGAIN FROM THE SMALL FORM, and that second reading is what is taught; a clip already small is taught from it; both are counted as taught from the small form.
- `warp2/work/side/tests/test_a_cut_frame_is_read_at_working_size.py` - A true-nought frame that does not fit the reading's time at the turn's size is read again at the working size the time left can pay for (the turn's own measured cost per pixel).
- `warp2/work/side/tests/test_a_depth_turn_files_each_phase_as_it_goes.py` - A depth turn writes one line per phase to state/visual_learning/depth_rounds.jsonl as it goes - loaded, each frame's lesson, each save - with the node count, every relation table's shape and bytes, the frame's bytes, the process memory, and what it cannot carry.
- `warp2/work/side/tests/test_a_fresh_held_room_is_read_each_turn.py` - BUILD_LOG 3048. Beside the fixed held rooms, one more never-taught validation room - a different one each turn, never one of the fixed set - is drawn and measured the same way and kept apart (Muse 3950).
- `warp2/work/side/tests/test_a_guaranteed_frame_s_overrun_has_its_own_line.py` - A frame the preview reads whatever the time (the held-apart frame and the first never-taught beside frame) can push the true-nought reading past its time.
- `warp2/work/side/tests/test_a_held_clip_is_read_to_measure_only.py` - A turn of sound or video lessons reads its held-apart clips to MEASURE only (book.read with measure=True), and writes the whole Eye at the end of the turn only when the last lesson did not already end on a written save - the held reads after that save change nothing, so a second save wrote the same Eye again.
- `warp2/work/side/tests/test_a_held_frame_that_fails_the_size_check_stays_listed.py` - BUILD_LOG 3043. The never-taught frames the depth drawing is measured on are a fixed set.
- `warp2/work/side/tests/test_a_judge_is_asked_only_what_it_can_read.py` - BUILD_LOG 2634. A judge that was asked and wrote no verdict that could be read is asked one line next time; a judge that read lines is asked twice what it read. The lines not asked keep their place.
- `warp2/work/side/tests/test_a_judge_is_asked_within_its_own_room.py` - BUILD_LOG 2730. Live 2026-12-06 10:34Z: granite-4.1-3b had no count yet and was handed all ~150 held lines, many cut for other judges' bigger rooms; its answer broke (CUDA out of memory, 11.53 GiB asked).
- `warp2/work/side/tests/test_a_judge_is_never_again_handed_what_it_broke_on.py` - BUILD_LOG 2745. Live 2026-12-06 18:38Z: qwen2.5-coder-1.5b-instruct was handed 306 lines (19,843 tokens) and broke (CUDA out of memory, 17.60 GiB asked on an 8 GiB card).
- `warp2/work/side/tests/test_a_judge_whose_answer_broke_is_asked_one_line.py` - BUILD_LOG 2701. Live 2026-12-05: granite-4.1-3b had no count of what it can read, was handed all 133 held lines, and its answer broke (CUDA out of memory). Nothing was kept, so the same judge got the same lines again and broke again.
- `warp2/work/side/tests/test_a_judged_failure_is_acted_on.py` - A step the judge called a failure is kept by name until its next turn and is then treated as a step that broke: it is counted as failed and a fix for its own file is offered; it is taken once, and a pass ends its run.
- `warp2/work/side/tests/test_a_judges_note_asked_after_the_turn_is_owed.py` - BUILD_LOG 2618. When the turn's clock has run out by the time a piece's panel has spoken, the judges that think they can do better are not asked then: their notes are OWED, kept with the round, and asked first in the next turn.
- `warp2/work/side/tests/test_a_lesson_turn_learns_as_long_as_it_pays_to_open_and_save.py` - A media lesson turn is given the longer of its share of time and what the last turn of its kind paid to open and save the Eye (kept as fixed_seconds), so most of a turn is learning, not opening and saving; and a lesson child leaves its raw captures to the backlog step instead of opening the KG store to settle them.
- `warp2/work/side/tests/test_a_lesson_with_nothing_to_learn_says_so.py` - A LESSON WITH NOTHING TO LEARN SAYS SO AND GIVES ITS TURN BACK.
- `warp2/work/side/tests/test_a_name_ask_keeps_its_receipt.py` - BUILD_LOG 2561.
- `warp2/work/side/tests/test_a_paged_segment_says_how_long_it_waited.py` - The upkeep's receipt says, for each closed segment it paged, how long it had waited since it closed, and the oldest segment still waiting (BUILD_LOG 2815; Muse 3379 "file the wait").
- `warp2/work/side/tests/test_a_passed_picture_turn_is_measured.py` - A picture turn that ended "ok" is measured by how much the readers' score for that ask rose since its last round — before this, every "ok" measured nothing and only failures reached the record (BUILD_LOG 297).
- `warp2/work/side/tests/test_a_picture_part_bug_is_shown.py` - Fix 6.4 (check E5). A bug inside one part of an asked picture is raised, so the turn is a failure the record sees and the repair loop is offered the file.
- `warp2/work/side/tests/test_a_pooled_pass_counts_only_rungs_climbed.py` - A lesson row's "1/N" is the frame's own shrink: at rung 0 a small or faintly bent frame is shown bigger than the rung's own size.
- `warp2/work/side/tests/test_a_pooled_pass_row_names_its_head.py` - A pooled pass is earned on the not-real head. Each pass row says so on the row itself ("head": "not real"), a new row and a row filed before this alike, so the not-real head's passes and the real head's ladder are read apart.
- `warp2/work/side/tests/test_a_raw_concept_the_master_used_is_learned_again.py` - A raw concept the master used is learned again from its own confirmed picture in the Eye's turn, and its debt is paid; with nothing owed, nothing is looked up.
- `warp2/work/side/tests/test_a_receipt_finds_its_run.py` - A journal entry's "child_pid" and time window lead to that child's own run on the picture ledger — and never to an older child that happened to get the same process id.
- `warp2/work/side/tests/test_a_reload_does_not_wait_out_a_round.py` - A round of side steps ends between its steps when a reload is asked for, once for each asking; with no asking the round takes every step as before; and the look never takes the flag (the reload door does).
- `warp2/work/side/tests/test_a_repair_counts_when_the_step_passes.py` - Fix 7.8 (Muse/Claude review, 2026-10-15). A repair of a broken side step counts as done only when that step next runs and passes.
- `warp2/work/side/tests/test_a_repair_is_a_temperature.py` - Open item b (2026-10-17).
- `warp2/work/side/tests/test_a_round_takes_what_was_asked_between_its_steps.py` - A general training round takes what a person asked for after each of its steps - so research put in the inbox while the round runs is in the KG before the round ends, and each take is its own attempt through the one door.
- `warp2/work/side/tests/test_a_round_turn_is_once.py` - A TRAINING ROUND IS EVERY DUE STEP ONCE.
- `warp2/work/side/tests/test_a_step_fallen_behind_goes_next.py` - A side step whose upkeep has fallen behind (Step.behind) is given the next turn that is not training, ahead of the steps that have waited longer; once it is no longer behind the steps take turns as before.
- `warp2/work/side/tests/test_a_steps_turn_fits_one_unit_of_its_work.py` - A step's turn is the longest of its usual turn and its biggest single unit of work, and never shorter than the turn it had before.
- `warp2/work/side/tests/test_a_turn_gives_out_the_parts_and_reads_one.py` - The parts of the tree were given out by a reading nothing ever ran, so nobody was ever actually handed one.
- `warp2/work/side/tests/test_a_turn_is_not_a_chunk.py` - THE SHARED PACE, AND THE TURN THAT IS NOT A CHUNK. A step that does the same small thing over and over does as many as its turn has time for and leaves the rest where the next turn picks it up.
- `warp2/work/side/tests/test_a_turn_refused_for_room_is_given_back.py` - (BUILD_LOG 2290) A side step the supervisor refused because the machine had no room for it did none of its work: it is not failed (no streak, no repair, no gain recorded) and its turn is given back, so it is not made to wait a whole measured spacing.
- `warp2/work/side/tests/test_a_turns_receipt_names_the_adapters_it_set_aside.py` - A turn's receipt names the adapters set aside during that turn - only those, with the line adapters.py wrote (key, widths, the old one's held-back score) - and an Eye with no lines yet gives none.
- `warp2/work/side/tests/test_a_zero_verdict_names_its_exact_answer.py` - A zero-verdict receipt joins the actual house request to the exact answer bytes, including an empty answer. Missing house identity stays unknown. Recording evidence does not turn unread text into a verdict.
- `warp2/work/side/tests/test_an_unscored_round_is_not_a_crash.py` - A picture round no reader scored reads as "not scored", never as a crash and never as 0%.
- `warp2/work/side/tests/test_asked_child.py` - The asked picture's body crosses into a spawned child (as on Windows) and comes back; what the child noted reaches the runner's mistakes; the turn runs a step with a child body isolated, letting go before and taking back after; a step without one still runs here.
- `warp2/work/side/tests/test_asked_images.py` - A picture asked for in the window is made by the loop, first, through the pathway; a click on a picture becomes feedback the loop learns from later. Nothing is made or trained at the click.
- `warp2/work/side/tests/test_behind_is_weighed_against_waiting.py` - BEING BEHIND IS A CLAIM, NOT A TRUMP.
- `warp2/work/side/tests/test_behind_steps_take_every_other_slot.py` - Several steps that stay behind no longer fill every slot that is not training (BUILD_LOG 2274).
- `warp2/work/side/tests/test_birth_rows_are_said_in_the_receipt.py` - BUILD_LOG 2802 (Muse 3357): the train_eye receipt names each birth-row book and how much it keeps, so the keeping is seen in the receipt and not only in the code. Fails on the old code: no _birth_rows_said, no count.
- `warp2/work/side/tests/test_blender_frames_are_routed_bent_and_clean.py` - Each fixed Blender faint frame goes through the whole head twice — the bent picture its lesson shows (at truth size) and the clean truth — each with its routed rows, labelled; what the bend moved on the first step is bent share minus clean share; a frame that cannot be had says so; no head means nothing routed.
- `warp2/work/side/tests/test_blender_step.py` - The Blender turn is handed to a child process, carries only paths and its time across, and runs the same body there; the projects take turns. Rendered scenes and completed teaching are reported as separate counts.
- `warp2/work/side/tests/test_block_teaching_runs_in_a_child.py` - train_pairs chooses its blocks in the runner and hands back a child body made of plain values (the Eye never opens in the runner); the child teaches and hands back each part's check; after the child the runner moves the walk on, notes the blocks and says it.
- `warp2/work/side/tests/test_coded_games_turn.py` - The game turn puts every found game into the work to be coded, then has the player take its turn in a child process, and records what it cost. BUILD_LOG 1466: it also reads, measures and chooses games, and writes nothing in the tree.
- `warp2/work/side/tests/test_completed_cascade_observations.py` - completed observation scopes are kept without changing training or device outcomes (Codex 529).
- `warp2/work/side/tests/test_concept_datasets.py` - The concepts the picture-concept report says have not learned get whole datasets from the dataset generation system, put in as their references: a few a turn, not too often, more pictures each time, and what was asked is kept.
- `warp2/work/side/tests/test_depth_checkpoint_imports_without_projects_path.py` - 
- `warp2/work/side/tests/test_depth_leads_the_round.py` - A general training round starts with the depth lessons, before the steps that have waited longer and before the needs list.
- `warp2/work/side/tests/test_depth_lessons.py` - The exact frames are listed once, fetched one at a time, and the place in the list is kept across a restart; one validation frame is kept apart.
- `warp2/work/side/tests/test_depth_lessons_run_in_a_child.py` - The depth lessons hand back a body that crosses into a child process, with the turn's time; a stand-in with no state, or WARP3_DEPTH_INLINE=1, runs them in the runner.
- `warp2/work/side/tests/test_depth_parts_carry_intention_notes.py` - Every class and function in the two depth files says what it is for. The warp's own source check flagged four parts without a note (HypersimFrames._read/_write, DepthLessonsStep._progress_file/_progress).
- `warp2/work/side/tests/test_depth_receipt_names_the_eye_home.py` - A depth turn's receipt names the Eye's home it wrote to, whether its actions were saved, and the Eye's answer counts before and after the turn - so depth persistence is told apart from the draw counter.
- `warp2/work/side/tests/test_depth_reteaches_by_error.py` - The depth lessons go through the set in order, as before; every frame taught is taught again, picked by how wrong it last was; a turn goes on while its own clock leaves time for one more frame at the measured time a frame takes (one frame with no clock); the drawing is measured on the never-taught frames beside the named one too, and averaged.
- `warp2/work/side/tests/test_depth_split_recounts_from_the_file_alone.py` - BUILD_LOG 3051 (Muse 3957).
- `warp2/work/side/tests/test_each_eye_lesson_names_its_receipt_and_the_eye_it_taught.py` - A turn of teach_eye_what_models_did says, for every lesson it taught, the lesson's id, where it came from and - for an act of the warp - that act's journal receipt; and it says which Eye was taught (the stamp of the Eye's last start from nothing).
- `warp2/work/side/tests/test_each_frame_s_gap_is_filed.py` - Each turn files, per kind, the real head's gap on each frame it was taught (corrected minus shown), how many frames beat and lost, the median gap and the worst frames, beside the kind's real share and rung, so a stuck rung reads as the step's strength (loses on all frames alike) or a few hard frames.
- `warp2/work/side/tests/test_each_head_s_share_of_lessons_is_filed.py` - Each turn files, per kind, how many of the kept lessons each head was given (and counted), the real head's share, and the kind's real-head rung beside it, so a low rung reads as slow or starved.
- `warp2/work/side/tests/test_each_held_room_carries_its_own_gap.py` - BUILD_LOG 3046.
- `warp2/work/side/tests/test_each_judge_heard_leaves_a_receipt.py` - BUILD_LOG 2629.
- `warp2/work/side/tests/test_each_kind_keeps_its_own_size_rung.py` - Each kind keeps its own size rung and pass streak with its place (BUILD_LOG 1072): a climb one kind earned is not handed to the next kind chosen, and comes back when that kind is chosen again; an old file's one rung stays with the kind it belonged to.
- `warp2/work/side/tests/test_each_overrun_line_says_if_it_was_the_tight_test.py` - Every guaranteed frame's overrun line carries tight_test True or False as a field of its own, so one overrun history can hold natural and tight-test lines together and a count can filter them apart, even after a line is lifted out of its reading.
- `warp2/work/side/tests/test_each_room_carries_signed_gap_and_spread.py` - BUILD_LOG 3047.
- `warp2/work/side/tests/test_every_new_turn_is_judged_by_a_model_in_its_turn.py` - The judge goes over what is new from now on: it starts at the journal's end and reads only what is written after. One model at a time takes the seat, in turn.
- `warp2/work/side/tests/test_every_proof_check_trains.py` - every proof check is written down and is a training block, pass or fail; a part that cannot be taught is still written down; synthetic captures are isolated (BUILD_LOG 936; the old "measurement only" test is in archive/2026-10-29_everything_done_trains/).
- `warp2/work/side/tests/test_every_step_runs.py` - Every side step Loop.run can hand a turn to is run once, for real, on a small tree. None may raise. A step that raises on every turn looks, from the loop, like a step that simply had a bad turn.
- `warp2/work/side/tests/test_everything_the_warp_does_becomes_a_lesson_once_it_has_its_standing.py` - A journal entry is a lesson only when it has its outcome: one that went through is a pass, an error is a fail with its error in what came of it, and an entry with no outcome or no verb is not taken.
- `warp2/work/side/tests/test_eye_facts.py` - The true-image results become "has" facts in a real warp store — each error kind, each passed step with its held-apart word, the activation's rates — written through the store's own writer; writing again changes nothing; no store, no harm.
- `warp2/work/side/tests/test_eye_needs_and_names.py` - The Eye's needs and names, carried through the WARP, checked by running them: a need the Eye proposes is asked of a person once, and made into an action on their yes (let go on a no); every model is asked to name a found pair, and agreement of more than half (at least two) graduates it; the Eye's own actions answer beside the WARP and are taught what it did.
- `warp2/work/side/tests/test_eye_step.py` - The WARP training its Eye, checked by running the step: what parts were taught is trained by tensegrity and let go, the everything part's kept examples teach the master, growth is tried, the Eye is saved under the state folder, and the Action Centre is told.
- `warp2/work/side/tests/test_failures_and_self_repair.py` - A side step that keeps failing is spaced out by its streak, the streak survives a restart because it is read from the receipts lane, one success ends it, and a failure offers the file it broke in as revise work.
- `warp2/work/side/tests/test_fresh_looks_pile_up_and_are_counted.py` - BUILD_LOG 3049. Every fresh room is kept with its scene in an append-only file, the pile is counted with its base, and a scene seen a second time is marked with its earlier gap (Muse 3953). The old code kept no pile.
- `warp2/work/side/tests/test_fresh_pile_counts_the_turns_not_read.py` - The fresh pile's face counts the turns not read, by kind of why, and says whether read + not read + broken lines close against every line in the file (Muse 3959, BUILD_LOG 3053).
- `warp2/work/side/tests/test_fresh_pile_shows_every_kind_of_why.py` - The fresh pile's not_read face always lists the four known kinds of why, 0 when not happened, names them, lists any other why after them, and says "not counted" when the file holds no line (Muse 3961, BUILD_LOG 3054).
- `warp2/work/side/tests/test_fresh_pile_splits_deep_and_shallow.py` - BUILD_LOG 3050. Deep rooms drawn too near and shallow rooms drawn too far add up to an even pile; the split shows them apart, with the middle depth named, and each fresh room keeps its true mean depth (Muse 3955).
- `warp2/work/side/tests/test_hooks_say_the_runner_bytes.py` - (BUILD_LOG 2861; Codex 852 via Muse 3484) The runner's bytes are said on each side of a child step's put-down (before_child, on its line) and take-back (after_child, kept in state/work/take_back.json), so a filing can tell those hooks apart from the spawn/watch interval the supervisor brackets.
- `warp2/work/side/tests/test_learning_steps_say_their_progress.py` - Fix 6.1 (check E4), second half. The learning steps whose answers hold a real measure say it: the Eye how much more of its sets it gets right after a turn, the pairs and chat their held-back level.
- `warp2/work/side/tests/test_math_step.py` - The maths step follows the logic step's rules: a topic with a proof is proven and written as a training block with its code; a topic with none becomes build work once and gets no block; and maths and logic never take back each other's claims.
- `warp2/work/side/tests/test_media_lessons_are_taught_as_change_forms.py` - The warp's sound, picture and video lessons give every clip as its exact change form through the door, each into its own "... as changes" part.
- `warp2/work/side/tests/test_models_did_receipt_separates_history_from_current_unknowns.py` - Build2722 - a historical score must not look like the current batch's before score.
- `warp2/work/side/tests/test_one_beside_frame_is_always_read.py` - A preview's true-nought reading always reads two never-taught frames: the held-apart frame and the FIRST never-taught beside frame, whatever the reading's time.
- `warp2/work/side/tests/test_one_frame_against_one_frame.py` - When a turn reads one taught frame and one control, the filing shows both changes side by side and now also the plain difference (taught change minus control change, in that order), labelled "one frame against one frame".
- `warp2/work/side/tests/test_one_frame_is_not_pooled.py` - Since Build 1121 a full-size turn may read only one look-ahead frame and one control. A "pooled" number over one frame is just that frame's own change wearing a group's name.
- `warp2/work/side/tests/test_one_taught_frame_is_always_read.py` - A preview that has taught frames always reads the FIRST of them, even when the reading's time is already used up, the way the held-apart frame and the first beside frame are always read.
- `warp2/work/side/tests/test_one_verdict_concepts_are_reported_apart.py` - A concept whose held-back pieces all have one verdict (every make stage "failed") stays in the held-out score and is said apart beside it, with how many watched rows rest on it. Beside the headline: the share right without them (muse-2188).
- `warp2/work/side/tests/test_owed_held_debt_is_reached_when_the_turn_is_spent.py` - BUILD_LOG 2800. Measured 2026-12-08 12:42: the turn was spent before the held path ran, its share was 0 and it returned without a word; and most-used-first paid "user" (owed again every turn) while 292 others waited.
- `warp2/work/side/tests/test_owed_held_pairs_are_paid_in_their_own_share.py` - The held pairs the master used are retrained from their kept token pieces in a share of the turn of their own, as many as the time holds - not one a turn from growth's leftover (BUILD_LOG 2798).
- `warp2/work/side/tests/test_owed_pairs_of_other_kinds_at_zero_are_counted.py` - BUILD_LOG 2805 (Muse 3361): owed pairs of kinds other than hidden or synthetic (a concept, e.g. a hidden pair since named) with no kept birth rows are counted by kind in the train_eye receipt, so no owed pair with no rows goes uncounted.
- `warp2/work/side/tests/test_owed_pairs_with_birth_rows_are_named.py` - BUILD_LOG 2803 (Muse 3359): the train_eye receipt names the owed pairs each birth-row book keeps rows for, and counts the owed pairs of its kind it keeps none for.
- `warp2/work/side/tests/test_pair_memory_boundaries.py` - check identity gates, missing counters, exception and lifetimes.
- `warp2/work/side/tests/test_pass_evidence.py` - the pass bar as a gradient — ten straight beats pass as before; a step beating more often than not over many lessons passes where a streak never came; a step beating less often than chance is set aside; the measured lens case (271 of 719) is set aside, defocus (127 of 212) is still going (BUILD_LOG 945).
- `warp2/work/side/tests/test_picture_needs.py` - Each kind of the picture head asks the dataset generation system for the pictures it shows best in, only when its step keeps losing, one topic at a time and not too often; what comes is copied where the lessons take pictures from, and the lessons' sources read it.
- `warp2/work/side/tests/test_picture_pull.py` - The web lane owns the pull; with nothing asked it pulls nothing; with a picture asked it merges the pulled references into the ledger, keeping what was already there.
- `warp2/work/side/tests/test_picture_receipt_geometry.py` - receipt dimensions come from actual painter calls, not reference files.
- `warp2/work/side/tests/test_picture_steps_run_in_a_child.py` - Image practice and the true-image lessons go to a child process carrying only paths and their time; what the child noted is written by the runner; and letting the Eye go saves held-back work first (never after a child).
- `warp2/work/side/tests/test_pictures_are_taught_as_web_tags_through_the_door.py` - The curated pictures are a list of lessons: a topic a label, only pictures that are here, the last picture of a topic with several held apart and never taught.
- `warp2/work/side/tests/test_practice_draws_teach_draw.py` - BUILD_LOG 3022: the Eye's draw action had "did" 0 after 1,100 answers - nothing drew any more. A practice-drawing step now draws when no person waits, its lesson counted apart ("practice_did").
- `warp2/work/side/tests/test_practice_runs_the_eye_in_a_child.py` - When the leading need is the Eye's part, practice_what_is_weakest hands back a child body (the Eye never opens in the runner); when it is the models' or a gate rule's, it runs here as before; the child tries the Eye's levels in order until one is practised; and when the Eye had nothing, the runner goes on with the rest.
- `warp2/work/side/tests/test_raw_capture_backlog_step.py` - one bounded batch a turn, in a body that crosses into a child; what is settled is never listed again; what the live capture just wrote and what would take the machine under its memory floor wait; with nothing left a turn does nothing.
- `warp2/work/side/tests/test_raw_concepts_are_learned_in_the_dehydrated_form.py` - BUILD_LOG 2636. A raw concept is learned from a confirmed picture's web-tag pieces: a name with no concept becomes a synthetic pair first; the pieces are trained with made ones by tensegrity training; out of time, as one weighted block.
- `warp2/work/side/tests/test_reading_concept_names_lets_the_eye_go.py` - feed_concept_datasets opens the Eye only to read its concept names; an Eye it opened is let go again, and an Eye that was already open is left open. Fails on the old code (the Eye it opened stayed in the process).
- `warp2/work/side/tests/test_room_refusal_survives_restart.py` - A refused admission survives restart without becoming a failed try.
- `warp2/work/side/tests/test_runtime_repairs.py` - Regression checks for the live runtime failures. Eye tests here need the live Eye (projects/behemoth_eye) first on the import path.
- `warp2/work/side/tests/test_setup_is_inside_the_step_seconds.py` - (BUILD_LOG 2824) train_pairs chooses its pairs in the runner before its child's clock starts.
- `warp2/work/side/tests/test_shares_follow_measured_progress.py` - Fix 6.1 (check E4). A side step's share of the machine follows the learning progress it was measured to make, worked out again every time it is read.
- `warp2/work/side/tests/test_side_turns.py` - The side steps are hooked into Loop.run: each one goes through the pathway, one a pass, in turn, never under a stop or while a person waits, and a pass's gate verdicts become training blocks with the gate's words.
- `warp2/work/side/tests/test_size_that_fits.py` - the ladder's top is the biggest rung whose measured lesson cost fits a turn; an unmeasured rung fits; the saved rung is lowered to one that fits (BUILD_LOG 954).
- `warp2/work/side/tests/test_skills_are_honest.py` - A topic is proven only by code written for exactly it. A topic with no such code becomes build work once, gets no training block, and is proven — with its own code as the training text — only after a test verifies what the build lane wrote.
- `warp2/work/side/tests/test_sound_and_video_lessons.py` - Real-shaped sound and video reach the Eye: the sources list their clips with the labels taken in turn and hold a split apart; the video head reads a clip as (3, height, width, time), a frame a second; a turn of sound lessons and a turn of video lessons each teach the Eye's part for them, read one held clip, and save.
- `warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py` - A turn of sound lessons taught as web tags: the Eye's door sees only tags (its own count says so - web pieces, and not one sound array), the new part is made and the old array part is not, a held clip is read and answered, and the web-tag book is kept beside the Eye.
- `warp2/work/side/tests/test_tags_are_repaired_by_the_judge_for_the_newest_and_in_depth_for_the_rest.py` - A thing written before a tag type existed gets that type's tag when it is repaired, and what it already has is left alone.
- `warp2/work/side/tests/test_taught_side_is_read_first.py` - A preview's true-nought frames are read in this order: the held-apart frame, then the frames taught bent this turn, then the never-taught beside frames.
- `warp2/work/side/tests/test_taught_side_not_read_label.py` - When a preview's taught frames exist but none was read for the turn's reading time, the true-nought summary says "taught side not read this preview" (and files taught_side_not_read), not "none had".
- `warp2/work/side/tests/test_teaching_the_eye_runs_in_a_child.py` - teach_eye_what_was_made hands back a child body made of a plain path (it pickles); after the child the runner drops its Eye copies and says what was taught. With no state, or WARP3_TEACH_EYE_INLINE=1, it teaches here.
- `warp2/work/side/tests/test_the_cascade_lists_are_measured.py` - A picture child's size line says, per list the running cascade keeps between looks, how many items it holds and how much memory its tensors keep alive — so the numbers, not a guess, say which list holds the child's memory.
- `warp2/work/side/tests/test_the_chat_turn_runs_in_a_child.py` - The chat's learning turn runs in a child (BUILD_LOG 1078): the step hands back a child body with the seconds it earned, unless WARP3_CHAT_INLINE=1 or it has no state; in the child the turn uses the runner's seconds; the child's fleet is built by the roster with no coding worker and through a tag network that keeps nothing.
- `warp2/work/side/tests/test_the_code_turn_finds_writes_and_rewrites.py` - One code turn: a task and an example looked for, the task written and fixed, a solved task written another way - each said in the thread; with no model, the looking still happens and the rest says why not; the turn is one of the side steps.
- `warp2/work/side/tests/test_the_component_wrapper_imports_in_a_fresh_interpreter.py` - a fresh interpreter can import the side wrapper while unpickling a child body, without opening the Eye.
- `warp2/work/side/tests/test_the_eye_is_scored_on_held_out_pieces.py` - The Eye step's score is the slope of its held-out right share across turns; its level is that share; the old within-turn rise is kept beside it; the raw concept gets its part of the turn by measured pace.
- `warp2/work/side/tests/test_the_eye_is_taught_everything_a_model_does.py` - The answers not yet taught are taken one kind of work after another, and one already taught is never taken again. A long text is a lesson of windows spread over it; a short one is itself.
- `warp2/work/side/tests/test_the_eye_is_taught_to_say_the_whole_answer.py` - A passed answer is taught to the Eye whole: its words in windows, in order, every word in one of them, each window said after what was asked and the window before it.
- `warp2/work/side/tests/test_the_eye_reads_only_the_answers_it_teaches.py` - BUILD_LOG 2892. teach_eye_what_models_did read the words of EVERY graded answer (about 26,000, two evidence files each) before its 150 s turn began, to teach one or two of them; the step took 1,000-2,900 s.
- `warp2/work/side/tests/test_the_eye_turn_is_its_share.py` - The Eye's training turn is its share of the time since its last turn — not all of it — so a small share no longer makes each turn longer than the last (60 s, then 1,140 s, then 21,660 s).
- `warp2/work/side/tests/test_the_eye_turn_runs_in_a_child.py` - The Eye's training turn hands back a body that crosses into a child process with the seconds the runner measured; a stand-in with no state, or WARP3_EYE_INLINE=1, runs it in the runner.
- `warp2/work/side/tests/test_the_eye_turn_says_the_master_use_debt.py` - Each Eye turn's line says how many networks the master used were owed a retrain before and after it, and how many it paid - so whether the debt is paid down is seen turn by turn (BUILD_LOG 2318).
- `warp2/work/side/tests/test_the_eye_turn_teaches_no_pictures_while_they_are_set_aside.py` - The Eye's training step can ask the Eye's own list whether its array picture part is set aside.
- `warp2/work/side/tests/test_the_eyes_held_apart_answer_is_a_graded_answer.py` - A clip the Eye was never taught from, answered right or wrong, is written to the record of graded answers under the Eye's own part - so the Eye stands in the graded-answers graphs beside every other model, where it stood in none before.
- `warp2/work/side/tests/test_the_folder_to_the_kg.py` - A file put in WARP3/to_the_kg/ is dehydrated into the KG's corpus, given back byte for byte, named in the KG, and taken out of the folder; his design is sent in once per change, each version under its own name; the step is in the warp's turn order and is behind while the folder holds a file.
- `warp2/work/side/tests/test_the_front_list_shares_its_turns.py` - The list of training steps a round opens with gives every other turn to the step that is not training and has waited longest.
- `warp2/work/side/tests/test_the_game_turn_reads_measures_and_chooses.py` - One small piece of each a turn: a found copy read into its spec; a coded game measured in its own process, kept and written to the skills table; new games asked for only once every card has had its look; one variant of the game that measures above the rest, not while one is still waiting.
- `warp2/work/side/tests/test_the_media_turn_uses_the_loops_store.py` - The media part of KeepKgSmallStep, called by the side-step round. The live Shared has no store attribute; media facts belong to the loop's existing store, as the other side steps' facts do.
- `warp2/work/side/tests/test_the_not_real_head_passes_its_own_kinds.py` - The not-real head is taught its own lessons but was never marked passed, so it could run 0 kinds.
- `warp2/work/side/tests/test_the_notes_compete_to_stand.py` - Every note on a piece of data is kept and they compete: each judge's reading and tags are written on the note, a judge never scores its own, the note its judges score highest is set to stand and a better one takes its place; a judge that scores the standing note at or under the pass mark writes its own note, which stands beside the others and is judged in the next round; the round is kept between turns and begins again.
- `warp2/work/side/tests/test_the_notes_panel_is_heard_one_judge_a_turn.py` - BUILD_LOG 2619. A piece's panel is heard one judge at a time.
- `warp2/work/side/tests/test_the_older_needs_are_counted_in.py` - The ranked needs of training_needs.py (each maker's scored answers, the agents' trust, the gate's refusals, the Eye's tasks, the skills) count in a step's need: a step that answers a big older need weighs as needy even when its own measure says it is fine, and a step with no older need keeps its own measure.
- `warp2/work/side/tests/test_the_owed_debt_says_which_path_reaches_it.py` - The Eye turn's line says, for every network the master used and is owed a retrain, which pay path can reach it - a part's class, a held token with a kept piece, a confirmed picture - or none (BUILD_LOG 2797).
- `warp2/work/side/tests/test_the_pace_follows_this_turns_warm_up.py` - With no plain piece measured yet, the pace is this turn's own warm-up piece, not the warm-up mean over every turn - so a turn whose looks got faster can see it has time for one more.
- `warp2/work/side/tests/test_the_picture_child_writes_its_size.py` - A picture child writes its own memory and the machine's free memory to the device ledger while it works, so a native crash (which writes nothing) still leaves its last sizes on the record.
- `warp2/work/side/tests/test_the_picture_device_is_a_trial.py` - The picture child's device is drawn from each device's record of finishing: an untried device gets tried, one that keeps crashing is drawn less, the processor is chosen by hiding the card from this process only, and the child writes a start line before the work and an end line after.
- `warp2/work/side/tests/test_the_put_down_is_on_the_line.py` - (BUILD_LOG 2415) The runner's put-down of its Eye before a child (before_child) is said on the child step's journal line, apart from the step's own seconds: what it took and which steps left the Eye's save held back.
- `warp2/work/side/tests/test_the_reading_fits_the_turn.py` - At full size the look-ahead and its controls read six 2K frames twice a turn (382 s against 20 s at 1/4; learn_true_image seq 14050 took 2592 s).
- `warp2/work/side/tests/test_the_ring_is_walked_from_both_sides.py` - BUILD_LOG 2844. The logic pass's look for a ring walks what a note stands on AND what stands on it, a step each in turn, and the first side to end answers.
- `warp2/work/side/tests/test_the_same_frame_is_read_at_both_sizes.py` - When a turn read any true-nought frame at a working size, one frame that was read at the turn's size is read again at that working size, and both moves are filed side by side with their difference (the shrink effect), on their own line, never in either set of averages.
- `warp2/work/side/tests/test_the_shelf_reread_is_its_own_side_step.py` - the re-read of the pieces book's shelves runs as its own side step (not inside the book's turn), a turn as long as the longest file measured; done, it rests as long as the re-read took, and reads again at once when it found a file not the same (BUILD_LOG 3005; Muse 3855).
- `warp2/work/side/tests/test_the_size_line_says_what_the_eye_let_go.py` - A picture child's size line carries the Eye's room-making counts when the Eye's keeping module is loaded, under any package name, and nothing when it is not — never importing torch or the Eye to find out.
- `warp2/work/side/tests/test_the_sweep_says_each_parts_seconds.py` - BUILD_LOG 2632 (Codex 785).
- `warp2/work/side/tests/test_the_tag_objects_are_measured.py` - A picture child's size line says at most how much memory the cascade's kept tags take as Python objects — the per-list measure counts tensors only and sees millions of tags as nothing.
- `warp2/work/side/tests/test_the_tag_split_says_carried_moved_new.py` - A picture child's size line splits each cycle's tags three ways: carried (same concept, same place as an earlier cycle), moved (concept seen before, new place), new (concept never seen before). "Is" and "is not" are different concepts.
- `warp2/work/side/tests/test_the_taught_frame_gets_its_own_pair.py` - When a turn read a frame at a working size, the first never-taught frame AND the first taught frame read at the turn's size are each read again at that working size, each on its own entry (never averaged together), so the taught shrink sits beside the never-taught shrink.
- `warp2/work/side/tests/test_the_turn_given_is_on_the_line.py` - (BUILD_LOG 2447; Codex 710) A side step's journal line carries the turn it was given (turn_seconds), so its seconds can be read against that and not only against its usual.
- `warp2/work/side/tests/test_the_warp_keeps_its_kg_small.py` - The warp's own step keeps its knowledge graph dehydrated: it is in the round, it writes every closed segment small against web tags inside its turn, what it wrote reads back the same, and a turn with no room keeps what it did and leaves the rest for the next.
- `warp2/work/side/tests/test_the_warp_mines_the_lab.py` - The mine is one of the warp's own steps; it runs in a child made of plain values; with no state it runs nothing in a child; the thread is told only when a setting was proven, noise got through, or the limit came.
- `warp2/work/side/tests/test_the_web_is_kept_going.py` - The three passes find the notes by who wrote them and read each once: a clean note is marked on the note and not read again until it is written again; a pass's own finding is never read.
- `warp2/work/side/tests/test_the_worst_is_trained_the_most.py` - A learning step's need is one less how good it is (all the need there is while unmeasured); its share is its need over the mean need, never under one step's even part; the round goes in order of need; the media lessons say how good they are by their held-apart clips.
- `warp2/work/side/tests/test_tight_read_once.py` - A one-shot request (state/control/tight_read_budget.request) gives the next true-nought reading no time past what the turn already spent: the held-apart frame is still read, the taught frames are left unread and named, and the "taught side not read" label shows.
- `warp2/work/side/tests/test_true_image_choice.py` - The well picks its kind by worst times front and nothing is gated: an unproven kind is tried, a kind that does badly comes back, the front kind wins ties, every kind keeps its own place, and an old progress file is carried over.
- `warp2/work/side/tests/test_true_image_lessons.py` - Stage 1 in the warp: a turn teaches the lens-bending error concept a lesson from a true frame, saves the concept, keeps the well's place and what it measured, and puts shown | corrected | truth in the Pictures tab.
- `warp2/work/side/tests/test_true_image_progress_is_measured.py` - The true-image step measures its own turn: the share of the turn's lessons the concept fixed better than leaving them.
- `warp2/work/side/tests/test_true_nought_under_read_budget.py` - The true-nought frames of a preview now come under the turn's same reading time (ReadBudget). The held-apart frame is always read. Each other frame is read only if it fits, counted once at the measured cost per pixel.
- `warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py` - The warp's 3-D lessons: the study's 3-D figures drawn as volumes, a figure a label, the last turns held apart; each volume is shown to the Eye as a picture ("picture changes", BUILD_LOG 3037) and comes back to the very point; the step is the warp's own and in its focus; a real turn teaches from the 3-D door only.
- `warp2/work/side/tests/test_what_is_sent_to_github_is_judged.py` - Every build a record sent to GitHub carried is a line for the judge of everything new.
- `warp2/work/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/work/tests/test_a_runner_short_of_its_own_memory_starts_fresh.py` - BUILD_LOG 2300.
- `warp2/work/tests/test_a_session_ended_by_os_error_keeps_the_host.py` - A sitting that ends on an OSError (the 2026-11-22 10:03 UTC WinError 1450) writes what the host looked like into its seal: free RAM, free commit, open handles. Any other ending writes no such reading.
- `warp2/work/tests/test_a_sitting_stopped_from_outside_is_listed.py` - A sitting that a restart had to force writes no seal. It must still be listed, with its own end kind, so the record says it was cut — not that it finished, and not nothing at all.
- `warp2/work/tests/test_a_step_is_spaced_by_what_it_costs_now.py` - BUILD_LOG 2501.
- `warp2/work/tests/test_an_open_names_its_runner_and_its_gate.py` - A sitting's open_session entry names its runner's pid and the start-up gate it came up through (the gate's result line, when written, and whether it was written during this start), so a stale healthy record is never read as a good reload.
- `warp2/work/tests/test_asked_goes_first.py` - While a person's request is open and its step went well, a phase's own work waits (the request goes again next pass); when the step failed, or nothing is asked, the phase's own work goes on.
- `warp2/work/tests/test_cadence.py` - What fires, and how often, decided by what it costs rather than by a counter of passes.
- `warp2/work/tests/test_card_beat.py` - The card lane's beat: a lane that died (beat left and silent) is gone, one that stopped cleanly or never ran is not; a runner silent past the bound writes its thread stacks once per silence; and the one turn book two lanes share keeps both lanes' turns.
- `warp2/work/tests/test_cellular_healing.py` - Tests for Cellular Self-Healing Reconstitution inside Loop: - Passing proofs record the Last Known Good (LKG) digest for artifact & test. - Failing revisions automatically restore the artifact to its proven LKG.
- `warp2/work/tests/test_each_phase_choice_is_written_down.py` - Each pass's phase choice is written down: the phases looked at, their chance of being passed over, the draw, and which ran (BUILD_LOG 2176).
- `warp2/work/tests/test_finished_work_is_found_without_walking_every_work_name.py` - The queue finds the work finished inside its window without asking the KG for every name beginning "work:" (BUILD_LOG 2727), and the answer is the same: finished work inside the window counts, work finished before it and a DONE state on something that is not work do not.
- `warp2/work/tests/test_free_ram_does_not_fail_the_start_up_tests.py` - A test reads no live memory floor: the painter's checks inside a test never stop on how much RAM the machine has free right then.
- `warp2/work/tests/test_governed_and_header_mend.py` - Governed targets are recognised exactly as the guard recognises them, and a file refused only for its header comes back with a header the gate accepts — built from facts, never from nothing.
- `warp2/work/tests/test_gpu_cache.py` - Giving back the GPU cache changes nothing that is in use: with no GPU it does nothing, and with one, tensors in use keep their values.
- `warp2/work/tests/test_gui_conversational_evolution.py` - End-to-end verification of user conversation driving GUI evolution: 1. User makes a comment about a GUI component in conversation thread. 2. The loop ingests the turn under user_intention at the pass point. 3.
- `warp2/work/tests/test_hands.py` - The work code can do, held to two things: it closes the gap it was raised for, and it never invents anything that was not already in the store.
- `warp2/work/tests/test_lanes.py` - The two lanes: the web lane takes only its own work, the card lane leaves that work to a live web lane and takes it back when the beat goes stale, the keeper starts a lane again with a doubling pause, two real processes writing one store leave it whole, and what the warp is bad at is asked first and ranked highest.
- `warp2/work/tests/test_loop.py` - The first real runs. A pass over a real tree, through the real pathway, with a real store — and every stated exit taken at least once.
- `warp2/work/tests/test_memory_floor.py` - The picture work stops cleanly when free memory stays under the floor, after giving back what it can; the round keeps the part to take again; a machine that cannot say its memory is never stopped on a guess.
- `warp2/work/tests/test_only_the_side_steps_run.py` - While the focus file says "only_side_steps", a pass of the loop is one side turn and nothing else: no queued work is taken and no phase runs. Without it, the loop runs as before.
- `warp2/work/tests/test_participants.py` - Holds the outside door to the thing WARP got right — an outsider meets the same refusals a part of the tree does — and to the two it got wrong: a participant gone quiet still reading active, and one never used with nothing saying so.
- `warp2/work/tests/test_patch.py` - Verify AST traceback mapping, single-function extraction, and safe splicing.
- `warp2/work/tests/test_paused_training_is_not_planned.py` - While Andrew's focus file pauses text-model training, the loop's training turn does not plan a round (the harvest gate's read of the whole KG took about 200 seconds between side steps); with the pause lifted, the turn runs as before.
- `warp2/work/tests/test_queue.py` - Holds the queue to the one thing it exists for: work cannot pile up faster than it is finished, and the loop is told so.
- `warp2/work/tests/test_ram_lines_carry_time.py` - 2026-10-28: web.log held 318 "Low free RAM" lines, two of them down to 4 MB and 14 MB, with no time on any of them, so when they happened could not be told.
- `warp2/work/tests/test_reopen.py` - The old answers, asked the current question. A settled build unit whose area is not realised comes back open; one that is realised is left alone; and asking twice changes nothing the second time.
- `warp2/work/tests/test_session.py` - The sitting held to the number WARP could not fix: 257 opens and 125 seals. Every session ends, including the ones that end badly.
- `warp2/work/tests/test_settled.py` - Holds the hold: what was set down stays down until something about its target actually changes, and lifts the moment it does.
- `warp2/work/tests/test_skill_practice.py` - A skill nothing has proven is a gap, so it is found, raised as work, and practised — and the practice only counts when something judged it.
- `warp2/work/tests/test_sore_point.py` - That the thing a code training round is aimed at is a piece of code.
- `warp2/work/tests/test_sources.py` - Holds sourcing to two things: every gap it raises says how it will be checked, and it stops when the queue refuses it rather than piling up.
- `warp2/work/tests/test_the_floor_watches_commit.py` - 2026-10-17 04:05 UTC: 3.5 GB of RAM free but only 328 MB of commit (what Windows can still promise programs). The picture work crashed natively three times that hour; the floor read RAM only, so it never stopped them.
- `warp2/work/tests/test_the_header_mend_names_every_import.py` - The header the mend writes names every file the file imports, also an import inside a try/except or a function, in the order they appear.
- `warp2/work/tests/test_the_header_mend_reads_the_gates_own_words.py` - The header mend runs on the refusal the gate really writes today ("the file's header: first line should be ..."), also when the same refusal says the copy was byte-identical. It still does nothing when anything else was refused.
- `warp2/work/tests/test_the_kg_catch_up_is_timed_alone.py` - BUILD_LOG 2785.
- `warp2/work/tests/test_the_largest_program_is_found_by_size_first.py` - The largest program outside the WARP is found by size first: a command line - the costly read - is read only for the biggest processes, going down until one is not the WARP's own.
- `warp2/work/tests/test_the_memory_floor_does_not_load_the_eye.py` - The memory floor needs one small part of the Eye (save_pace). Measured 2026-11-09: asking for it loaded the whole Eye and torch - 8 s and a few hundred MB in the window.
- `warp2/work/tests/test_the_needs_detector_is_timed_by_parts.py` - BUILD_LOG 2784. unanswered_needs, given a `parts` dict, fills it with the seconds of its parts (open_list, need_reads, boost) and the counts read, kept and skipped. What it returns is the same with or without the dict.
- `warp2/work/tests/test_the_offering_seconds_are_split.py` - BUILD_LOG 2778.
- `warp2/work/tests/test_the_open_names_the_step_code_it_runs.py` - A sitting's open_session entry carries, in the same record as the gate line, the sha256 of loop.py's and terminal_packet.py's source bytes, so "which loop.py came up through which gate" is read off one line.
- `warp2/work/tests/test_the_open_records_the_writer_it_started_with.py` - The open_session entry records the receipt writer this runner started with: supervisor.py and loaded_code.py hashed as loaded (the same hash a child line's "writer" carries) and the sha256 of their source bytes (the number the build log carries).
- `warp2/work/tests/test_the_open_says_if_step_code_changed_after_start.py` - The open's step-code hash is source on disk at open, not the loaded bytes. The open must say so, and say per file whether it changed after this process started (BUILD_LOG 2909).
- `warp2/work/tests/test_the_queue_reads_its_states_from_columns.py` - The queue's states are read from the attributes' own columns (2026-11-22); every answer built from them is the one the old reading gave - every thing's whole state row, kept when the thing's kind is work: the open items, the units finished inside the window (one finished before it is left out), how reliable each kind is, and the ledger.
- `warp2/work/tests/test_the_warp_leaves_room_for_the_machine.py` - The warp keeps free the room the largest program outside it has needed (measured, remembered, never set); the warp's own processes are not counted as outside; the Eye's pairs leave while what the machine uses plus that room does not fit the machine; the runner's floor is that room.
- `warp2/work/tests/test_truth.py` - Holds the closing condition to one rule: a unit closes because the gap that raised it closed, never because the worker said so.
- `warp2/work/tests/test_usefulness.py` - A sweep runs as often as it finds something: every pass when it always finds, rarely when it seldom does, never not at all, straight back after a find, and whenever it is forced.
- `warp2/work/tests/test_user_tasks.py` - Tests for user tasks lifecycle, right sidebar presence, verification, user ratings, and redo statements.
- `warp2/work/tests/test_warp_tasks.py` - Tests for autonomous internal warp tasks, pathway separation, and verification stringency.
