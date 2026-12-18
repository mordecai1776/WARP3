# `warp2/record`

41 files of code (8,567 lines), 52 test files (6,595 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/record/__init__.py` (16 lines)

The record — what WARP3 writes down about what it did. Kept empty of imports so that a module of the record can be used without loading the rest of it.

- **Used by:** the test suite, and later the pathway that writes through it.
- **Uses:** nothing at import time, by design.
- **User intention:** The record is the one part of WARP the audit could prove worked, because it is the part that wrote down what running WARP did. It is built first, and everything else's evidence depends on it.

### `warp2/record/activity.py` (305 lines)

The lanes made queryable. A projection over the append-only record — rebuildable from nothing, thrown away rather than repaired, and never a second record.

- **Used by:** warp2/run.py (`did`), warp2/observer.py, and later anything that wants to ask the record a question.
- **Uses:** warp2/record/journal.py (read only), warp2/util.py, warp2/settings.py; stdlib sqlite3.
- **User intention:** "WARP must constantly add what it has done to a KG log that models can use." WARP's version is the best-evidenced thing in the old tree: 52,412 events over 259 MB of journal in 89 MB, 41 days, zero errors — and what it made visible was that `source_work` stalled 79.2% of the time and `execute_work` 89.3%, with a stack naming the exact function. The tree then ran for five more weeks. So the projection is worth building for what it SHOWS, and showing it is the part that has to be built too.

### `warp2/record/all_stop.py` (54 lines)

A window's Stop does what ALL_STOP.bat does: the flag first, then every process this system owns is ended. The flag is raised at once; the ending can run beside the window so the window does not freeze while each process is asked, then made, to end.

- **Used by:** warp2/app/pages/home.py (the Stop button), warp2/ui/observer.py (the cockpit's emergency stop), warp2/ask/window.py (`halt_action`).
- **Uses:** warp2/record/stop.py (Halt — the flag, every mirror), warp2/record/processes.py (Processes.stop_all — the kill); stdlib threading.
- **User intention:** "Stop is a kill switch, never a cooperative flag." Found 2026-10-09 (check F3): the window buttons only raised the flag, so the runner carried on until it reached its next step.

### `warp2/record/bounds.py` (136 lines)

What it costs to record something, bounded. Turns any value into a small, attributable stand-in — {sha256, bytes, preview} — and is honest when it only saw a prefix of it.

- **Used by:** warp2/record/journal.py (condenses every value it writes), warp2/record/receipts.py.
- **Uses:** warp2/util.py (canonical, sha256_hex); stdlib os.
- **User intention:** Two measured failures from WARP live here as laws. (1) An unbounded value makes an unbounded record: journals reached 249 MB. (2) An unbounded value also makes an unbounded COST — hashing the live graph on every entry measured 3.761s per append against 0.0017s without it, 2242x, and turned a seven-action round into 34.4s of wall clock for 0.772s of work. So the cost of recording a value depends on the CAP, never on the value.

### `warp2/record/bytecode.py` (249 lines)

Whether the code that is RUNNING is the code that is written. Finds the loaded modules whose bytecode cache sits beside their source inside this tree, and the caches whose recorded source no longer matches the file.

- **Used by:** warp2/run.py (doctor, and the startup reading), and warp2/record/tests/test_bytecode.py.
- **Uses:** stdlib only (importlib.util, marshal, struct, sys).
- **User intention:** "ok lets fix that" — after a mutation-test run reported a surviving mutant that had never been loaded, because a cached .pyc on this OneDrive tree shadowed the edited .py. The same hazard is on record from 2026-08-02 (126 stale files) and earlier still in APEX. A launcher line prevents it; this says so when the launcher was bypassed.

### `warp2/record/card_turn.py` (191 lines)

Who has the graphics card. Two kinds of user share it: the warp's own steps (many at once, one mark each, state/locks/card/use.<pid>.<n>) and a start gate (one, alone, state/locks/card/gate.<pid>). A gate first leaves a "wanted" mark; from then no new step starts; the gate waits until the steps already running end, then holds the card alone and runs. A step writes its mark FIRST and then looks for a gate; a gate writes "wanted" FIRST and then looks for steps. So two that start at the same moment always see one another, and the step is the one that steps back. Every mark is kept fresh while it is held; a mark older than the heartbeat's silence belongs to a holder that is gone and is not obeyed, so a crash never leaves the card shut.

- **Used by:** warp2/record/supervisor.py (a step's child takes the warp's share of the card), run_tests.py (the start gate asks for the card and holds it alone).
- **Uses:** warp2/record/heartbeat.py (SILENT_SECONDS: how old a mark may be before its holder is taken as gone); stdlib itertools, os, threading, time, pathlib.
- **User intention:** the start gate keeps the warp from going down on broken code; it must judge the code, not the machine. BUILD_LOG 1470: a deploy's gate failed 7 tests on "CUDA error: out of memory" while the warp's train_chat step and another deploy's gate were on the card. Muse-1517 found no rule on record for who has the card during a gate, and backed the gate going first, the whole test run covered, the holder named.

### `warp2/record/cascade.py` (290 lines)

One verb: emit. Causation drives the chain, energy ends it, nothing loops. An action that wants more work emits the next trigger from inside its own body, which re-enters here; when nothing emits, it is over.

- **Used by:** the loop, which fires its triggers through it; anything that wants work to follow work without a loop driving it.
- **Uses:** warp2/record/stop.py (nothing emits under a halt), warp2/settings.py; stdlib dataclasses, math. Owns no path and holds no store.
- **User intention:** "Change things from a loop based system to a trigger based system." Then, on the first draft: "no there should be no loop just triggers." Then, on the second: "no phases just triggers."

### `warp2/record/chain.py` (92 lines)

The tamper-evidence, and nothing else. Links one entry to the one before it by hash, and reads a sequence back to say whether it is intact and, if not, exactly where it first is not.

- **Used by:** warp2/record/journal.py (every entry is linked here), warp2/record/receipts.py, and any audit that verifies a lane.
- **Uses:** warp2/util.py (canonical, sha256_hex).
- **User intention:** Every action, including refusals, is recorded and attributable, and the chain is what makes the record tamper-evident rather than merely long. Kept as its own file because linking is one job: the journal decides WHAT to write, this decides only that what was written cannot be quietly changed. Stdlib only — the thing that records a failure must not be able to fail on an import.

### `warp2/record/child_card.py` (91 lines)

A child's memory card. The runner already answers state/control/memory.card.request with memory.card.json, but a step that runs in a child process (train_eye, learn_true_image, ...) holds its own memory, and nothing could look inside it. Now every isolated child watches for state/control/memory.child.request; the first child to see it takes it and writes memory.child.json (what it holds, by shape and owner, with its pid) and memory.child.stacks.txt. BUILD_LOG 2731: memory.child.<pid>.request reaches only that live child and writes matching PID-named JSON/stacks files; the generic lane remains available. Existing children need a naturally fresh load.

- **Used by:** warp2/record/supervisor.py (_child, inside every isolated child).
- **Uses:** warp2/control/inside.py (answer_memory); stdlib os, pathlib, threading.
- **User intention:** "Then do so" — find what fills the warp's memory, then cut it. Muse-1028 (2026-11-01): the probe-shape test for entry 1052 is open on the child side until a child card exists.

### `warp2/record/child_startup.py` (81 lines)

Keep the first actual startup boundaries under one spawned-child identity.

- **Used by:** supervisor.py, warp2/work/side/picture_child.py, warp2/ask/picture_round.py.
- **Uses:** kept_file.py; stdlib contextvars, os, pathlib, time, uuid.
- **User intention:** Andrew (2026-11-09): work uses measured compute; nothing unmeasured is a number.

### `warp2/record/children.py` (470 lines)

Running an outside command so that it can actually be stopped — in its own process group, watched against a deadline and against ALL_STOP, and killed with everything it started.

- **Used by:** warp2/gate/proof.py (running a test), warp2/models/backends.py (running a model), warp2/record/writes.py (the survival import).
- **Uses:** warp2/record/quiet.py (no console window, 2026-10-08), warp2/room/{mine,moving}.py (the child's room - BUILD_LOG 1483; its fence moved as it runs - BUILD_LOG 1487), warp2/record/working.py (a child run while it works is read for work at its bounds - BUILD_LOG 1490), warp2/record/stop.py, warp2/settings.py; stdlib os, signal, subprocess, sys, time.
- **User intention:** "Stop is a kill switch, never a cooperative flag." WARP measured the exact failure this closes: terminating only the root process left what it had launched alive, and ALL_STOP appeared not to work. 2026-11-09 18:49: "use only internal models ... better control of the ram use" - each child is handed the room there is and, on Windows, fenced to it (BUILD_LOG 1483). 2026-11-09 22:41: "make the time constraints more adaptive and have it do checks for freezes.

### `warp2/record/components.py` (202 lines)

replaceable context/model components with tested source generations.

- **Used by:** work/loop.py between work units; external control surface.
- **Uses:** recorded pathway, stopped-aware child runner, atomic checkpoint files.
- **User intention:** reset parts while Warp changes, keeping recovery outside those parts.

### `warp2/record/deadline.py` (187 lines)

How long a thing usually takes, learned from watching it. WHAT IT IS FOR CHANGED on 2026-09-11: it no longer decides when anything is cancelled — that is the heartbeat's job, and the master deadline's. What it costs is still measured, because two other things need it: whether a body is expensive enough to be worth isolating, and how often a repeating step has earned its turn.

- **Used by:** warp2/record/supervisor.py (how long a body may run before it is late, and when it is cancelled), warp2/record/pathway.py.
- **Uses:** warp2/util.py (atomic_write_bytes, ensure_dir), warp2/record/locks.py (one writer at a time across processes); stdlib json, os.
- **User intention:** Adaptive: "instead of hard limits there should be a design that makes the need for the limit not exist" — so the boundary is DERIVED from what this verb has actually cost, not chosen by whoever wrote the call. Smooth: the history is a moving average and a moving spread, not a counter of strikes. Measured from WARP: 9,312 stalls were recorded against a single fixed 120-second notice, and not one of them could be acted on, because a notice is not a control.

### `warp2/record/detached.py` (65 lines)

A LONG PIECE OF WORK STARTED OUTSIDE THE TURN, ONE AT A TIME. Some work takes minutes and a turn takes seconds: it is started as a process of its own (python -m <module> <args>), what it says written to a log under state/diagnostics as it goes, and a record kept of it, so it is never started twice at once - the record names its process, and a process that has ended no longer counts as running.

- **Used by:** warp2/store/small_kg/fold.py (the small KG built again), warp2/tags/dehydrated/kept_record.py (the record's files kept by function).
- **Uses:** warp2/record/stop.py (runtime_dir), warp2/record/kept_file.py; psutil when it is there; (stdlib) subprocess.
- **User intention:** long-running work "need visuals as they run" - the log says each step as it happens.

### `warp2/record/doing_now.py` (61 lines)

WHAT A LANE IS DOING NOW, SAID BY THE LANE ITSELF. One small file a run (state/lanes/<run>.now.json), written over as each step starts and as it ends: while a step runs - its verb, its target, when it started and which process; after it - the step that just ended, how it ended, how long it took, and since when the lane has been between steps. Anyone can read it without the watcher, the window or a model: a lane that has been inside one step for an hour says which step. Nothing piles up: one file a run, written over.

- **Used by:** warp2/record/pathway.py (Pathway.act - every step, as it starts and as it ends); warp2/control/status.py (status.json's workload - read_now, each lane's step); warp2/record/tests/test_a_lane_says_what_it_is_doing.py.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); (stdlib) os, time, pathlib.
- **User intention:** "do it all" - of Claude's list, first: "Each lane says what step it's in" (the research lane had been silent for an hour and nothing could say why). Project principle Clean: nothing left behind (one file, written over).

### `warp2/record/evidence.py` (198 lines)

The payload lane. Stores the thing itself — exactly, dehydrated, addressed by the digest of its content — so the actions lane can stay a record of what happened rather than a copy of what was handled. BUILD_LOG 2381: NOTHING GOES IN UNLESS IT IS DEHYDRATED. A new payload is written as <digest>.part - the warp's own dehydrated form, read back before it is written (evidence_small.py); one that does not read back the same is refused. Payloads kept before, as <digest>.z (zlib), are still read; none is written that way any more. BUILD_LOG 2387: a payload with no file of its own here is read from the state's corpus of shared parts (evidence_behind.py) when that holds it.

- **Used by:** warp2/record/journal.py (anything too big to sit in an entry is put here and referred to by digest), warp2/record/receipts.py.
- **Uses:** warp2/util.py (canonical, sha256_hex, atomic_write_bytes, ensure_dir); warp2/record/evidence_small.py (a payload in the warp's own dehydrated form); stdlib zlib (only to read the payloads kept before BUILD_LOG 2381).
- **User intention:** Dehydrated Complete Preservation, under Clean: nothing is deleted, content comes back byte-identical, and the same content stored twice costs once. This is also the answer to a measured WARP defect — 399,128 tags at ~1.7 KB each, because every tag carried its own copy of boilerplate instead of a reference to one stored copy.

### `warp2/record/evidence_behind.py` (62 lines)

A PAYLOAD READ FROM THE CORPUS BEHIND THE EVIDENCE FOLDER. The warp's dehydrate step keeps the evidence files in shared parts of the state's corpus (state/corpus/text/<collection>), many payloads to a part - smaller than each kept alone. When a payload's own file is not in the evidence folder, it is asked for here: the state is found above the folder (the first folder up that has corpus/text), the file's name under the state is made, and the corpus gives the file back as the very bytes it was; the payload is opened from them. None when there is no corpus, or it does not hold the file. The evidence door checks the digest of whatever comes back, so a wrong payload is never handed on. Nothing is removed here: this is the reading half that has to be in place before any payload's own file is ever taken out.

- **Used by:** warp2/record/evidence.py (Evidence._stored - a payload whose own file is not in the evidence folder any more); tests.
- **Uses:** warp2/corpus/convert/state_text.py (text_parts, file_back - the state's text held small in shared parts); stdlib zlib (a payload the corpus holds was kept from its old <digest>.z file), pathlib.
- **User intention:** "Everything in the kg should be dehydrated". 17:47: "if there is something still to build keep building do not leave things unbuilt". BUILD_LOG 2387.

### `warp2/record/evidence_small.py` (51 lines)

ONE PAYLOAD IN THE WARP'S OWN DEHYDRATED FORM. `kept` makes a corpus part that holds the one payload, reads it back, and gives the part's bytes only when the payload came back the same; otherwise it refuses - a payload does not go in unless it is dehydrated and proved. `back` gives the payload from such a part. `is_small` says whether a file's first bytes are this form. Measured 2026-11-28 on 768 real payloads (106.6 MB plain; command evidence_measure_1): every one came back the same, bytes that are not text too. Against zlib: 2.92 MB to 2.20 MB kept (a part of one thing carries its own book; 72 payloads in one shared part were 39% smaller than zlib), 83 ms to 0.1 ms to keep and 2.3 ms to 0.03 ms to read (medians). Joining the one-payload parts into shared parts is the upkeep's next build.

- **Used by:** warp2/record/evidence.py (Evidence.put and get - the payload lane's door), warp2/store/not_dehydrated.py (is_small - a file already in the small form); tests.
- **Uses:** warp2/corpus/part.py (make, Part, TEXT, MAGIC - the warp's own dehydrated form). Read in only when a payload is kept or read, so a process that never touches a payload does not carry it.
- **User intention:** "Everything in the kg should be dehydrated nothing should be able to go into it unless it is dehydrated". 2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own compression system". BUILD_LOG 2381.

### `warp2/record/evidence_take_out.py` (135 lines)

THE OLD ZLIB EVIDENCE FILES TAKEN OUT, ONE BY ONE, ONLY WHEN PROVED. The dehydrate step keeps the evidence files in shared parts of the state's corpus. An old file (<digest>.z) is taken out here only when all three hold: the corpus gives a payload back for it; that payload's sha256 is the digest the file is named by; and the payload is byte for byte what the file itself opens to. Then the file is removed - the corpus is the one copy, and the evidence door reads it from there (BUILD_LOG 2387). A file the corpus does not hold yet is left and counted; it is looked at again once the corpus has grown. The work goes a folder of the fan-out at a time, carried from turn to turn (state/work/evidence_take_out.json), and stops when told or when the time is up - never in the middle of a file. Both evidence homes are done: state/evidence and state/store/evidence.

- **Used by:** warp2/room/odd_jobs.py (TakeOutEvidence - done in spare memory); by hand: python -m warp2.record.evidence_take_out <state> <seconds>   (one stretch, said as it ends); tests.
- **Uses:** warp2/record/evidence_behind.py (Behind - a payload read from the state's corpus), warp2/record/kept_file.py, warp2/util.py (sha256_hex); stdlib os, sys, time, zlib, pathlib.
- **User intention:** "1yes" - to taking the old zlib evidence files out once the corpus holds them and has given each one back exactly. 14:43: "Everything in the kg should be dehydrated". 2026-11-19 22:31: "we should not be using zip anywhere". BUILD_LOG 2391.

### `warp2/record/guards.py` (364 lines)

Preflight refusals. They stop the classes of change that caused incidents before the damage rather than after it, and every one of them says what to do instead — a refusal is guidance, not a dead end.

- **Used by:** the loop, which chains these in front of the gate as the one thing the pathway consults.
- **Uses:** warp2/record/pathway.py (for Refusal alone); stdlib ast, os. warp2/improve/home.py (a self-project candidate is not a live part), It does NOT import the store — a store is handed to it, so the thing that refuses cannot be broken by the thing it refuses.
- **User intention:** "all changes should be done through the harness because if not there is a chance of a fail cascade where repeated wrong things change the harness itself." A refusal is a user-set hard limit — the only kind allowed.

### `warp2/record/heartbeat.py` (198 lines)

Whether a running body is still alive. The child touches a file from a thread of its own; the parent reads when it was last touched. Nothing here predicts how long anything should take.

- **Used by:** warp2/record/supervisor.py (the child beats, the parent reads).
- **Uses:** warp2/settings.py; stdlib os, tempfile, threading, time.
- **User intention:** "we should take away the deadlines and have it more reactive ... and have a master deadline way after that that will take care of when it runs off the rails or freezes." The deadline was a PREDICTION — a verb's measured mean plus four spreads, times three — and a prediction has to be set for the worst case and then it cuts off the honest one. It killed training at 602 s with a complete dataset twice in one run.

### `warp2/record/intent_now.py` (48 lines)

THE INTENT KEY OF THE STEP NOW RUNNING. Every altering step writes its intent (a key, receipts.key_for) BEFORE its body runs, and its journal line carries the same key as "receipt" after. While the body runs, this file holds that key and verb, so work done deep inside the step (a Giver settlement inside do_work) can name the exact step it belongs to - no guessing from pid and time, and it still holds when the step never writes its journal line (a cut-off do_work keeps its intent line). A context variable, not a global: two steps in two threads or tasks each see their own key; code outside any step sees none. User intention (Andrew, 2026-10-16 standing grant; defect rule 7: no silent degradation).

- **Used by:** warp2/record/resume.py (Resume.step: the intent key of the step whose body is running), warp2/given/settle_bracket.py (each Giver bracket line names the step it ran inside).
- **Uses:** stdlib contextvars, contextlib.

### `warp2/record/journal.py` (635 lines)

One lane of the record: an append-only, hash-chained JSONL file of entries, rotated by size WITHOUT breaking the chain, where any value too big to be a fact about what happened is stored in the evidence lane and referred to by digest.

- **Used by:** warp2/record/pathway.py (the one writer), audits, and any reader that wants to know what happened.
- **Uses:** warp2/record/chain.py (links entries), warp2/record/bounds.py (keeps entries and their cost small), warp2/record/evidence.py (holds anything too big to inline), warp2/record/slice.py (traces artifact history), warp2/util.py, warp2/tags/dehydrated/lane_source.py (closed segments held small, BUILD_LOG 1503).
- **User intention:** Lanes, not one log. WARP put everything in one journal (249 MB) and everything else in one ledger (2.1 GB); the research on durable execution is blunt that identity, conversation, execution, receipts and observability are different records with different retentions. This file is the EXECUTION lane and knows nothing about the others. One writer per piece of state (Clean): the pathway serialises actions, so this file assumes a single appender and does not pretend to arbitrate.

### `warp2/record/kept_file.py` (61 lines)

One rule for every JSON file a step keeps between turns: ONLY A MISSING FILE IS A FRESH START. An existing file that cannot be read (locked, torn, not JSON) stops the caller with the reason and is never replaced - measured 2026-11-07 (design/plans/AUDIT_2026-11-07.md, group A): about twenty-five places read a kept file, took "unreadable" as "nothing kept", and then wrote the fresh default over the real one, losing every lesson row, place, streak, ledger or ability the file held. Writes go whole under a temporary name and are moved into place, so a cut mid-write never leaves a torn file for the next reader. 2946 - the temporary file's bytes are forced to the disk before the move, so a hard stop of the machine cannot leave a zero-filled file.

- **Used by:** warp2/work/side/true_image_lessons.py (WellPlace), warp2/work/side/depth_lessons.py, warp2/work/side/concept_datasets.py, warp2/work/side/eye.py, warp2/work/side/refine.py, warp2/work/side/turns.py, warp2/capability/components.py (ComponentBook).
- **Uses:** (stdlib) json, os, pathlib.
- **User intention:** "Clean is nothing left behind."

### `warp2/record/loaded_code.py` (233 lines)

Says WHICH BUILD a child step actually ran (BUILD_LOG 2888, Codex 875, Muse 3588). In the child, after the step's code is imported, it hashes the code objects of the step's own function and of every function it calls into from our own code (warp2/ and projects/), following the calls down as far as they go. The standard library and outside packages are not walked: the Python implementation and version in the receipt pin those. The count of functions hashed is said. The walk has no cap: it can never pass the number of functions our own code defines, and measured walks from real steps took 45-89 functions in 0.1-0.2 s (BUILD_LOG 2888), so nothing is left out. The file bytes of the step's module are hashed in a separate field labelled as a disk read, never as proof of what was loaded.

- **Used by:** warp2/record/supervisor.py (a child step's "loaded" receipt, and the runner's own "writer" hash).
- **Uses:** psutil (this process's start time); stdlib hashlib, os, platform, sys, time, types.
- **User intention:** "nothing runs outside the one guarded pathway, everything is checked, guarded and recorded."

### `warp2/record/locks.py` (396 lines)

The one cross-process mutex. One owner touches a shared file at a time, no matter which doorway reached it — and the waiting happens in the operating system rather than in a loop that guesses when to look.

- **Used by:** warp2/record/{journal,writes}.py and the store's fact lane — everything that appends to a shared file.
- **Uses:** warp2/record/stop.py (the one runtime home), warp2/settings.py, warp2/util.py; stdlib os, threading, time, and msvcrt on Windows or fcntl elsewhere.
- **User intention:** "One owner touches a shared file at a time, no matter which valid doorway reached the storage layer."

### `warp2/record/pathway.py` (397 lines)

The one guarded pathway. Every action goes: STOP check -> guard -> already done? -> supervised body with a deadline -> recorded, whatever happened. It assembles the lanes once and owns the order they are written in.

- **Used by:** everything in WARP3 that does anything. There is no other way in.
- **Uses:** warp2/record/stop.py, warp2/record/deadline.py, warp2/record/supervisor.py, warp2/record/journal.py, warp2/record/evidence.py, warp2/record/receipts.py, warp2/record/resume.py, warp2/record/stamp.py, warp2/record/processes.py (is an intent's writer still running), warp2/record/doing_now.py (the lane's 'now' file - the step it is in, 2026-11-21). Each entry carries "stepped_past" when the body stepped past errors (warp2/record/swallowed.py, 2026-10-17).
- **User intention:** "All of it through automated actions we can build in" — one pathway, so that health, score, record and kill are guarantees rather than things a caller remembered. Andrew 2026-08-27: the body may run in a supervised child, but nothing runs outside this door. Every outcome is recorded, including the ones where nothing ran.

### `warp2/record/processes.py` (410 lines)

Exactly which processes belong to this system, verified by identity rather than by name — so a halt kills what it owns and nothing else, and says precisely why when it declines.

- **Used by:** warp2/record/stop.py (ALL_STOP terminates what is registered); warp2/record/{resume,pathway}.py (whose intent is it, is it alive); the launcher, which registers itself at boot.
- **Uses:** warp2/record/quiet.py (no console window, 2026-10-08), warp2/record/{stop,locks}.py, warp2/util.py; stdlib os, signal, subprocess, sys, time.
- **User intention:** "Exact, registry-verified process ownership so a kill never relies on name matching (STOP is precise)."

### `warp2/record/quiet.py` (34 lines)

The one place a background program is told not to open a window. On Windows a console program (powershell, git, taskkill, python.exe) started by a process with no console of its own — the window, or the runner the watcher starts — gets a brand new console window that flashes up and closes. CREATE_NO_WINDOW runs it with none. Elsewhere it is nothing.

- **Used by:** warp2/record/{children,processes,stamp,writes}.py, warp2/work/web_lane.py, warp2/gate/slop_detector.py.
- **Uses:** stdlib os, subprocess.
- **User intention:** "a bunch of terminals were being opened up and closing and ruining the user experience".

### `warp2/record/receipts.py` (200 lines)

What was ABOUT to be done, and what actually came of it. A separate lane from the action journal, because "we reached this line" and "the file was written" are different claims and only the second one can be relied on.

- **Used by:** warp2/record/resume.py (asks what has already been done), warp2/record/pathway.py (records intent and effect around every mutation).
- **Uses:** warp2/record/journal.py (its own lane), warp2/record/evidence.py (holds returned values), warp2/record/stamp.py (version drift), warp2/util.py (sha256_hex, canonical).
- **User intention:** The durable-execution literature calls the mistake this file avoids the checkpoint illusion: a checkpoint says where execution WAS, never whether the effect happened outside the process. So a mutation writes its intent first and its receipt after, and the receipt carries evidence of the effect — a digest, a size, an id — not merely the word "ok".

### `warp2/record/reset.py` (171 lines)

Put the machine back to a clean start, in named parts, keeping everything it takes away.

- **Used by:** warp2/run.py (the `reset` verb).
- **Uses:** warp2/util.py (now_iso); stdlib pathlib, shutil.
- **User intention:** "you need to be able to reset all of the systems." WHY THIS IS NEEDED AND WHY IT IS NEEDED NOW. Every reading the machine makes about itself is shaped by what it has already done — how competent it thinks it is, which mistake it thinks is worst, which references it has been trained on, which units it is holding down and why. After a run of behaviour that turned out to be wrong, those readings are wrong too, and no amount of fixing the code changes what is already written down.

### `warp2/record/resume.py` (119 lines)

The policy that turns receipts into recovery: a step whose receipt says it completed is not run again — its recorded result is handed back instead.

- **Used by:** warp2/record/pathway.py (wraps every step that must not be paid for twice).
- **Uses:** warp2/record/receipts.py (what has already been done), warp2/record/processes.py (who is writing the intent), warp2/record/intent_now.py (the running step's key, BUILD_LOG 2878).
- **User intention:** Answering the measured cost of WARP's kills: the last run ended by ALL_STOP mid-generation and everything it had done that hour was paid for again from the start. A kill should cost the current step, not the run. Kept as its own file because the RECORD of what happened and the POLICY of what to skip are different responsibilities, and only the second one is a judgement call that might change.

### `warp2/record/retention.py` (176 lines)

Applying the entry bound to what is already on disk. Preview by default: it says what it would reclaim and changes nothing.

- **Used by:** a person, through `python -m warp2.run keep [--apply]`.
- **Uses:** warp2/record/{journal,bounds,chain,evidence}.py, warp2/settings.py.
- **User intention:** "keep out bloat and recurrence to where it keeps the needed memory and gets rid of repetitive logs."

### `warp2/record/sandbox.py` (261 lines)

The Shadow Sandbox: ephemeral, isolated cellular workspaces where candidate code changes are staged and verified before touching the live tree. If a change breaks or fails proof, the sandbox is discarded and the live tree is never polluted. If the live tree has drifted into a failing state, Reconstitution restores it to the Last Known Good (LKG) proven digest.

- **Used by:** warp2/work/loop.py (staged proof and atomic promotion).
- **Uses:** warp2/record/stop.py (runtime_dir), warp2/record/writes.py, warp2/util.py (atomic_write_bytes, ensure_dir, sha256_hex); stdlib re, shutil, stat, pathlib, uuid.
- **User intention:** Clean, as the project states it: "no data in programs will be left to interfere with new data". A change that has not been proven does not belong in the live tree at all, so it is staged in a shadow of the tree and only promoted once it has passed. When the live tree has already drifted, the Last Known Good digest is what it is put back to.

### `warp2/record/slice.py` (90 lines)

Reads the action lane as a dependency graph rather than a list, and answers one question: given this failure, which earlier actions could actually have caused it. Backward slicing over the artifacts each action consumed and produced.

- **Used by:** warp2/run.py (`why`: what touched a thing and what led to its last failure).
- **Uses:** nothing but the entries a journal yields.
- **User intention:** From the 2026 trace research: "the node where an error manifests is often not the node where it originates." A linear journal cannot be sliced backward, so every entry records what it consumed and what it produced — and this file is what that record is FOR. Without it, root cause is guesswork over thousands of lines, which is how WARP came to carry 20,172 open items and no diagnosis.

### `warp2/record/stamp.py` (121 lines)

What was in force when something was recorded — code revision, model, prompt, the set of gate clauses, the policy, the host and process. And the one function that says whether two records may be compared at all.

- **Used by:** warp2/record/pathway.py (stamps every entry), and any comparison of two records taken at different times.
- **Uses:** warp2/record/quiet.py (no console window, 2026-10-08), warp2/util.py (sha256_hex); stdlib os, platform, subprocess.
- **User intention:** Measured from WARP: the acceptance clauses changed WHILE runs were happening, and nothing in the record says which clause set judged an attempt. So a refusal from Monday and a refusal from Thursday were filed as the same kind of evidence when they were not. The durable-execution literature calls this version drift and treats it as the main reason replay silently diverges. A stamp is cheap; the confusion it prevents is not.

### `warp2/record/stop.py` (167 lines)

The stop state, and only the state. Lives OUTSIDE the synced tree, with a small visible mirror inside it so a person can see — or drop — a halt by hand. Knows nothing about processes; terminating them is the supervisor's job.

- **Used by:** warp2/record/pathway.py (checked before every action), warp2/record/supervisor.py (a raised STOP kills the child).
- **Uses:** warp2/util.py (atomic_write_bytes, ensure_dir, now_iso); stdlib json, os, pathlib.
- **User intention:** "Stop is a kill switch, never a cooperative flag." Two measured lessons from WARP are built in. (1) The runtime state must not live in the synced folder — locks written into OneDrive were an incident of their own. (2) The suite itself once raised the REAL stop three times and Andrew was told he had done it; so the runtime home is resolved from one function that a test harness can point somewhere else, and nowhere else.

### `warp2/record/supervisor.py` (916 lines)

Runs one action body and stays in control of it: watches whether it is still beating, records a stack when it goes quiet, cancels it when it has stopped, and kills it the moment STOP is raised. One master deadline, far out, catches a body that never freezes and never finishes. Isolation is decided by measurement, not by preference. An isolated outcome names its child's process id ("child_pid", 2026-10-22), so a cut-off receipt can be joined to the progress lines that child wrote under its own mark. A child step takes the warp's share of the graphics card first (BUILD_LOG 1471): while a start gate is waiting for the card or holding it, no new child starts; the wait is said on the outcome ("card_wait_seconds", "card_waited_for") and is not counted in the step's own cost.

- **Used by:** warp2/record/pathway.py (every action body runs through here).
- **Uses:** warp2/record/heartbeat.py (whether the body is still alive), warp2/record/child_card.py (a child answers memory.child.request), warp2/record/card_turn.py (a child step waits while a start gate has the card), warp2/room/ (the room a child waits for and is fenced to, and its measured peak - BUILD_LOG 1481), warp2/record/deadline.py (what a verb COSTS — no longer what it is allowed), warp2/record/stop.py (a raised halt kills the child), warp2/settings.py, warp2/util.py; stdlib multiprocessing, faulthandler, sys, threading, time, traceback.
- **User intention:** The law stands — nothing runs outside the one guarded pathway, everything is checked, guarded and recorded. What changes is only WHERE the body runs. Measured reason: with bodies inline, WARP's two loop verbs stalled 79% and 89% of the time and one slow body held everything. This supervisor makes no decisions and does no work of its own; it starts, watches, and kills. That is not the daemon that crashed the old system — nothing here runs unrecorded.

### `warp2/record/swallowed.py` (90 lines)

The one place an error a part chose to step past is said. Each is a warning in the log (the runner's log, the window's console), named by where it happened and what it was, and counted. A repeat of the same error in the same place is written on its 1st, 2nd, 4th, 8th ... time, so a failure in a paint timer cannot flood the log, and the count still says how many there were. 2026-10-17: the counts also go into the RECORD, per step. The supervisor takes `snapshot()` before a step's body and `since()` after it, and the pathway writes what was stepped past, by place and error kind, on that step's journal entry — so a repair that hides an error behind a try/except still shows up in the record of the step it hid in.

- **Used by:** the parts of warp2/, projects/behemoth_eye and projects/centering_image that step past an error on purpose (fix 7.6) — each says it here instead of dropping it.
- **Uses:** stdlib collections, logging, threading.
- **User intention:** no silent degradation. Fix plan 7.6: "each either reports what failed or says why silence is right".

### `warp2/record/working.py` (164 lines)

SLOW IS NOT FROZEN. A clock cannot tell a thing that is working slowly from one that has stopped; the processor can. Between two looks this reads how much processor time a process and everything it started used, and how much the usual process on this machine used in the same time (the mean over every other process - most of a machine is waiting). A tree that used more than the usual process is working. One that used no more than the waiting crowd is not - a hung wait that polls now and then looks like the crowd, not like work. AND MORE THAN THE WATCHER ITSELF. On a machine where nothing else runs the crowd uses nothing, and a hung wait's polling would stand above it.

- **Used by:** run_tests.py (a quiet test is cut off only when it is frozen), warp2/control/commands.py (a command that asked to run while it works), warp2/record/children.py (a child that runs while it works), warp2/control/preflight.py (the start gate's patience), warp2/record/tests/test_slow_is_not_frozen.py, warp2/record/tests/test_the_warps_own_work_runs_while_it_works.py.
- **Uses:** psutil (every process's parent and processor time, one pass); projects/behemoth_eye/eye/save_pace.py (SavePace: how often a look is worth what it costs).
- **User intention:** "All work on the warp should use a set amount of compute and be built to do so. So we can use that here." (BUILD_LOG 1490.) "make the time constraints more adaptive and have it do checks for freezes. We should allow for long times for things ... the warp seed is worth it." (BUILD_LOG 1489.)

### `warp2/record/writes.py` (380 lines)

The one way a file changes. Intent recorded before the bytes move, the exact previous and next bytes preserved, the change verified after it lands, and a refusal for anything that would stop the system that has to do the recovering.

- **Used by:** the loop, which is how a worker's file reaches disk; the gate, which decides where a kind of work may write.
- **Uses:** warp2/record/quiet.py (no console window, 2026-10-08), warp2/record/{evidence,journal}.py, warp2/util.py; stdlib ast, subprocess, tempfile.
- **User intention:** "if a hard fail goes through it blocks the whole system... we need to make sure it does not crash itself and work out from there in layers."

## Tests

- `warp2/record/tests/__init__.py` - Package marker. Empty on purpose — test modules import what they test directly, so nothing here should ever run at collection time.
- `warp2/record/tests/test_a_body_with_no_card_work_takes_no_card_turn.py` - holds the law that a body which says it never touches the graphics card takes no turn on it, so a start gate is not held behind processor work - and that a body which says nothing still takes its turn, as before.
- `warp2/record/tests/test_a_chat_turn_that_taught_words_worked.py` - A train_chat scenario can teach the say pair words without teaching any tag. Measured 2026-11-02 22:11 UTC (journal seq 13868): 5 words taught, speaker.pt lessons 18 -> 19, yet the receipt said worked False, "nothing taught".
- `warp2/record/tests/test_a_child_answers_a_memory_card.py` - A step running in a child process answers state/control/memory.child.request with memory.child.json, as the runner answers memory.card.request.
- `warp2/record/tests/test_a_child_error_says_where.py` - A Python error inside an isolated child writes its whole traceback into the dump file the record points at.
- `warp2/record/tests/test_a_child_memory_request_can_name_one_pid.py` - Build2731 - a shared child lane cannot identify which simultaneous worker takes a probe.
- `warp2/record/tests/test_a_child_step_is_judged_only_alone.py` - The rise in the runner's lifetime peak around a child step is judged against the bar only when no other step ran in the runner while the child ran (BUILD_LOG 2886, Muse 3582).
- `warp2/record/tests/test_a_child_step_says_the_runner_bytes.py` - A step run in a child says the runner's own committed memory before and after it, beside "isolated" (BUILD_LOG 2859, Codex 850), so one record shows whether moving a step to a child (2858) kept its growth out of the runner.
- `warp2/record/tests/test_a_child_step_says_the_runner_peak_around_it.py` - A step run in a child says the runner's lifetime peak read right before the child starts and right after it ends, with both read times, on the same line as the child's own peak (BUILD_LOG 2885, Muse 3579), so the bar "under 1 GB kept by the runner" (Muse 3577) is read from one line.
- `warp2/record/tests/test_a_child_step_says_which_build_it_ran.py` - A child step says which build it ran (BUILD_LOG 2888, Codex 875, Muse 3588): the code of its step and of every function of ours it calls, hashed in the child, the count of functions hashed, the Python that pins the rest, and the runner's own receipt writer hashed as loaded.
- `warp2/record/tests/test_a_hard_crash_says_where.py` - A child process that dies hard — a crash no Python error handler sees — leaves the stack it died in, in its dump file, and the journal row names that file. 2026-11-09 (BUILD_LOG 1472): the crash is now a real one on Windows too.
- `warp2/record/tests/test_a_judged_fail_is_something_taught.py` - teach_eye_what_was_made teaches its judgement parts every stage, passed or failed.
- `warp2/record/tests/test_a_kept_file_is_on_disk_before_it_is_moved_in.py` - BUILD_LOG 2946. A kept file's bytes are forced to the disk (fsync) before the temporary file is moved over the real one.
- `warp2/record/tests/test_a_lane_says_what_it_is_doing.py` - While a step runs, the lane's 'now' file names it and when it started; after it ends, the file names the step that ended, how it ended and how long it took - no watcher, window or model needed to read it.
- `warp2/record/tests/test_a_receipt_names_its_child.py` - An isolated step's outcome, and its journal entry, carry the child's process id — also when the master deadline cut the child off — so the receipt can be joined to the progress lines the child wrote under its own mark (a mark starts with the child's process id).
- `warp2/record/tests/test_a_slow_answer_is_not_gone.py` - On Windows a process's start time comes from PowerShell, which can take longer than its timeout when memory is short.
- `warp2/record/tests/test_activity.py` - Holds the projection to being a projection — losing it loses nothing — and to saying the two things WARP's record showed and nobody read.
- `warp2/record/tests/test_all_stop.py` - A window's Stop raises the flag first and then ends every process this system owns, the way ALL_STOP.bat does.
- `warp2/record/tests/test_an_answered_child_exits_before_the_next_turn.py` - receiving a result is not proof the child has released its memory.
- `warp2/record/tests/test_an_unkept_answer_is_the_step_s_error.py` - A step whose answer the receipt cannot keep exactly (a tuple) is recorded as that step's error; it does not end the runner, and is not remembered as done.
- `warp2/record/tests/test_an_unreadable_kept_file_is_never_replaced.py` - Only a missing file is a fresh start. A kept file that exists and is not readable stops the step with the reason and is left exactly as it was - never written over with a fresh default.
- `warp2/record/tests/test_bounds.py` - Holds the bounds to the two things they exist for: the record stays small, and RECORDING stays cheap no matter what is handed to it.
- `warp2/record/tests/test_bytecode.py` - The one claim this piece exists to make, proved by actually running a child against a source that disagrees with its cache: a stale cache runs the wrong code, `PYTHONDONTWRITEBYTECODE` does not stop it, a reused cache directory does not stop it, and an empty one does.
- `warp2/record/tests/test_cascade.py` - The cascade held to what makes it different from a loop: energy ends it, a refusal is recorded, and the account balances.
- `warp2/record/tests/test_chain.py` - Holds the chain to its one promise: a changed, dropped or reordered entry is found, and the report names WHERE.
- `warp2/record/tests/test_children.py` - The one thing this file exists for, tested: a command that started other processes is killed WITH them, so ALL_STOP reaches the deepest thing running rather than the shallowest.
- `warp2/record/tests/test_deadline.py` - Holds the deadline to being derived rather than chosen: it learns what a verb costs, widens for a verb that varies, and never exceeds the one limit the user sets.
- `warp2/record/tests/test_evidence.py` - Holds the payload lane to exactness, dedupe, and refusing to hand back something that is no longer what it claims to be.
- `warp2/record/tests/test_guards.py` - The preflight refusals, each held to the incident it exists to prevent.
- `warp2/record/tests/test_journal.py` - Holds the execution lane to its promises: nothing is lost, entries stay bounded, the chain survives rotation and restart, and a break is named with a file as well as an index.
- `warp2/record/tests/test_late_stacks_are_read_safely.py` - A child that is busy running Python has its stacks written by a thread that holds the interpreter lock, never by faulthandler's unlocked timed walk; faulthandler fires only as a dead man, when the lock is never given back.
- `warp2/record/tests/test_locks.py` - The mutex held to four things: two processes cannot both have it, waiting happens in the OS, nesting in one thread does not deadlock, and a swept lock is never one somebody holds.
- `warp2/record/tests/test_old_evidence_files_are_taken_out_only_when_proved.py` - An old zlib evidence file is removed only when the corpus gives its payload back, with the file's digest, the same as the file itself opens to. A file the corpus does not hold stays.
- `warp2/record/tests/test_pathway.py` - The load-bearing tests: that there is no way through the door that escapes the record, and that the guarantees hold in the order the pathway promises.
- `warp2/record/tests/test_picture_startup_is_measured.py` - Check real spawn wiring, incomplete records and actual picture-call boundaries.
- `warp2/record/tests/test_processes.py` - The registry held to the thing WARP could not do: tell "it had already exited" apart from "it is alive and I did not recognise it", and stop only what this system owns.
- `warp2/record/tests/test_quiet.py` - A background program is started with no window on Windows (and nothing changes elsewhere); a watched child keeps its own group and gets no window.
- `warp2/record/tests/test_receipts_and_resume.py` - Holds recovery to the difference between "we got there" and "it happened": completed work is not paid for twice, work that was only STARTED is not mistaken for done, and a version change invalidates the memory.
- `warp2/record/tests/test_reset.py` - That the machine can be put back to a clean start, in named parts, without anything being destroyed.
- `warp2/record/tests/test_retention.py` - Retention held to three things: it previews by default, it condenses by exactly the rule a live write obeys, and the chain still verifies after.
- `warp2/record/tests/test_sandbox.py` - Verify Shadow Sandboxes isolate candidate changes from the live tree, and Reconstitution recovers components to their Last Known Good (LKG) working digest on failure.
- `warp2/record/tests/test_slice.py` - Holds backward slicing to finding the cause rather than the symptom, and to leaving out what is true but irrelevant.
- `warp2/record/tests/test_slow_is_not_frozen.py` - A thing that is working is left to it however long it takes; a thing that is frozen is ended.
- `warp2/record/tests/test_stamp.py` - Holds the stamp to being cheap, being honest when it cannot identify the code, and refusing to let two records taken under different conditions be compared as if they were the same evidence.
- `warp2/record/tests/test_stepped_past_is_on_the_record.py` - An error a step's body catches and goes on from is counted on THAT step's outcome, by place and error kind — inline and in a child — so a step that ends "ok" while hiding an error is visible in the record.
- `warp2/record/tests/test_stop.py` - Holds the stop to the three things that make it a kill switch: it lives outside the tree, a person can see and drop it, and lifting it is explicit.
- `warp2/record/tests/test_supervisor.py` - Holds the supervisor to the one thing it exists for: a body that will not end can be ENDED, and every path out of it is recorded.
- `warp2/record/tests/test_the_dead_man_waits_as_long_as_the_machine_makes_it.py` - The dead man's count is twice the longest the stack reader has really waited between wakes, never less than two periods - so a busy machine is not read as a frozen child.
- `warp2/record/tests/test_the_gate_has_the_card_alone.py` - The start gate and the warp's steps take turns on the graphics card (BUILD_LOG 1471): a gate waits for the steps already on the card and then holds it alone for its whole run; a step does not start while a gate is waiting or holding; a mark whose holder is gone is not obeyed; a child inside a holder does not ask again; two gates take turns.
- `warp2/record/tests/test_the_warps_own_work_runs_while_it_works.py` - The WARP's own long work is ended when it is still, never for being slow: a real child that works past its seconds finishes; a real child that sleeps past them is ended and said to have been still; without the mark a working child is ended at its seconds as before (so code a model wrote keeps its limit).
- `warp2/record/tests/test_util.py` - The four primitives, held to being the SAME four everywhere: one clock format, one canonical form, one digest, one write that cannot tear.
- `warp2/record/tests/test_writes.py` - The write gateway held to its rules: intent before bytes, the previous version preserved, the change confirmed by looking, where a kind of work may write actually enforced, and a change that would stop the system refused outright.
