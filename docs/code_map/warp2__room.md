# `warp2/room`

31 files of code (3,890 lines), 45 test files (4,112 lines). Made by `bench/code_map.py` from each file's own header.

> How much memory the WARP may hold on this machine now, and each step fitted to it.

## Code

### `warp2/room/__init__.py` (21 lines)

THE WARP'S ROOM: how much memory the WARP may hold on this machine, now. Never set: the machine's free memory, less the room still owed to the largest other program seen on it (warp2/work/background_room.py). A bigger machine gives a bigger room, a smaller one a smaller room, by the same rule. Each step's child waits until its own measured peak fits, runs fenced to the room it was given, and its peak is kept for next time.

- **Used by:** warp2/record/supervisor.py (each step's child is fitted to the room), anything that asks how much memory the WARP may use.
- **Uses:** warp2/room/{held,budget,peaks,fence,wait}.py.
- **User intention:** "close down the program until we get the ram use down to reasonable levels and get it to be adaptive to what it has access to. That way when it is on a bigger or smaller machine it can still run." (BUILD_LOG 1481.)

### `warp2/room/budget.py` (106 lines)

One reading of the room, in bytes: free      - the tighter of free RAM and free commit (what Windows can still give without pushing to the page file or refusing); owed      - the room still owed to the largest other program seen on this machine (its most, less what it holds now); held      - what the WARP's processes hold now; new       - what a new piece of work may take now: free - owed; may_hold  - all the WARP may hold now: held + new. Nothing here is set; every part is measured when read. (BUILD_LOG 2282) Each reading also says free_known (whether free could be read at all) and free_from (which was tighter: "RAM", "commit headroom", or "given" by a test), so a free of nought is never two things at once.

- **Used by:** warp2/room/wait.py (whether a step fits now), the window and status (what the WARP may hold).
- **Uses:** warp2/work/memory_gate.py (free RAM and free commit), warp2/work/background_room.py (the room owed to the rest of the machine), warp2/room/held.py.
- **User intention:** "get it to be adaptive to what it has access to. That way when it is on a bigger or smaller machine it can still run." (BUILD_LOG 1481.)

### `warp2/room/by_itself.py` (95 lines)

WHICH STEPS SIZE THEIR OWN WORK TO THE ROOM THERE IS. A step says it of itself (`Step.sizes_itself`, BUILD_LOG 2439); this answers the same question from the step's NAME, which is all the supervisor has when it is about to start the step's child. Read once a process and held, because the answer cannot change while the code is the code. WHY IT MATTERS HERE. A step that asks the room for every piece it takes on can work in any room at all, so it must never be made to wait for a remembered need, and must never be refused for room. Measured on the live warp (2026-11-30 15:41): `find_what_needs_tags` refused for needing 1,067 MB, `dehydrate_what_is_not` for 3,015 MB, and `learn_from_the_mines` refused TWICE while needing NOTHING AT ALL - all three size their own work.

- **Used by:** warp2/record/supervisor.py (`room_for` and `refused` decide what room a step's child gets and whether it is refused); warp2/room/tests/.
- **Uses:** warp2/work/side/turns.py (ORDER - every side step there is, each saying for itself whether it sizes its own work), read once and held.
- **User intention:** "the memory should not work like that it should adapt to what is there with what it is doing." 2026-11-26 20:36: "it should not ever have to paws for ram." BUILD_LOG 2458.

### `warp2/room/by_the_layer.py` (146 lines)

A MODEL JUDGED BY ITS BIGGEST LAYER, NOT BY ITS WHOLE SIZE. When a model runs layer by layer - each layer's weight read only while it computes and let go after (warp2/house/held_small/book_linear.py, and accelerate's disk offload in split_load) - the room it truly asks for is its BIGGEST SINGLE STORED OPERAND, not every layer at once. That number is read without loading anything: - from the small form: each kept weight file's book names every tensor's place, and the fourth part of a place is that tensor's bytes; - from the weight files: a safetensors file begins with the length of its header, then the header names each tensor's two offsets, and the space between them is that tensor's bytes. Nothing readable means nought, and the caller keeps its whole-size judgement - a size that cannot be read must not shrink a need.

- **Used by:** warp2/room/split_load.py (what a model takes as it will be loaded); warp2/house/text_runner.py (its need, by way of split_load.taken_bytes).
- **Uses:** warp2/house/held_small/door.py (DOORS, safe - where a model's small form is kept); warp2/record/kept_file.py (reading a kept book); stdlib json, pathlib, struct.
- **User intention:** "Then we need to change the house to take bigger models and have it work like deepseek in air llm ways." 20:47: "Build it to be able to take anything and judge by the layer."

### `warp2/room/compression_mine_job.py` (79 lines)

THE COMPRESSION MINE, DUG LIKE THE VAULT'S. One reading after another while there is spare memory: the next knob at the next value on its ladder, read on the warp's own files against the best, and the best moved when it is proven (warp2/mines/compression/). It stops at its next safe place when the room is wanted - a reading is one knob on one set of samples, so stopping between readings loses nothing, and every reading is kept for ever. It sizes itself: a reading is taken on the samples that fit a tenth of what a lift may take now, so the mine cannot take the machine low.

- **Used by:** warp2/room/odd_jobs.py (JOBS - the list of odd jobs).
- **Uses:** warp2/room/odd_job.py (OddJob); warp2/room/mine.py (my_room); warp2/mines/compression/dig.py (one reading at a time); (stdlib) time, pathlib.
- **User intention:** "There should also be a mine for the internal compression." BUILD_LOG 2427.

### `warp2/room/disk.py` (133 lines)

HOW MUCH OF THE DRIVE A STEP TAKES, AND WHETHER IT FITS NOW. While a step runs, the free bytes of the drive the state is on are looked at once a second; the most the free bytes fell below where they started is what the step took. That is kept per step (state/room/disk_taken.json). A step that took more than is free now does not take a turn until the drive has room again; a step never measured is tried and measured. No size is chosen anywhere: what is free is the drive's own answer and what a step needs is what it took last time.

- **Used by:** warp2/work/side/turns.py (SideTurns._run measures each step's disk; SideTurns._fits_the_room leaves out a step the disk cannot hold now), warp2/room/tests/.
- **Uses:** shutil.disk_usage (the drive's own answer), threading, warp2/record/kept_file.py (the record read and written whole).
- **User intention:** "it should adapt to what is there with what it is doing". Measured 2026-12-10/11 (BUILD_LOG 2868): C: full; assemble_webs grew webs.sqlite3 by about 17 MB a minute with 55 MB left, and teach_eye_what_models_did lost 1,447 s of work to "no space left" (OSError 28) - work started that the drive could not hold.

### `warp2/room/eye_book_readback_job.py` (151 lines)

THE FIRST TENSOR A TURN UPGRADED, READ BACK BY A FRESH PROCESS. keep_eye_book_small checks each tensor it makes smaller while it is making it - that proves it was written right at the time. It does not prove the book gives the same tensor back once the process that wrote it has ended. So: 1. When a turn of keep_eye_book_small has upgraded or made smaller any tensor, the first one is OWED a read-back: its book, its tag, and the turn's gain line beside it (state/room/eye_book_readback_owed.json). 2. This odd job has work while a read-back is owed and keep_eye_book_small is not running anywhere. Odd jobs run one at a time, each in its own child, so its process is a fresh one started after the writer ended. 3. It opens the book, reads that tensor back by its tag, and takes the tag again from what it read.

- **Used by:** warp2/room/odd_jobs.py (JOBS, after the side steps), warp2/work/side/eye_book_small.py (KeepEyeBookSmallStep.after_child calls owe), warp2/room/tests/ test_the_first_upgraded_tensor_is_read_back_by_a_fresh_process.py.
- **Uses:** warp2/room/odd_job.py (OddJob, room_folder), warp2/record/kept_file.py (read_kept, write_kept), warp2/work/side/eye_book_small.py (eye_book - the Eye's book through its one door), projects/behemoth_eye/eye/held_small/book.py (tag_of); (stdlib) json, os, time, pathlib.

### `warp2/room/fence.py` (180 lines)

A FENCE AROUND ONE CHILD - WHICH MEASURES AND NEVER REFUSES. On Windows the child (and every process it starts) is put in a job object, and the job says the most the child ever used, exactly, even after it ends. That is the child's true need, which the room it waits for next time is read from. A process started to outlive the child (the model house) may leave the job (BUILD_LOG 1487). THE JOB SETS NO LIMIT (BUILD_LOG 1491). From BUILD_LOG 1481 to 1490 the job's memory was capped at the room given. Measured 2026-11-09/10 from Windows' own record: a child that reached its cap did not fail cleanly - python crashed inside torch (c10.dll, access violation, 22:50 and 22:52), and a child that could not even start under a cap raised Windows' red "unable to start correctly" box (0xc000012d, the commitment limit, and 0xc0000142; at 21:36, 23:03 and 02:59).

- **Used by:** warp2/record/supervisor.py (each step's child is fenced to the room it was given, and its peak read after).
- **Uses:** stdlib ctypes (Windows job objects); psutil (elsewhere).
- **User intention:** "get the ram use down to reasonable levels and get it to be adaptive to what it has access to." (BUILD_LOG 1481.) 2026-11-05: "There should never be a hard cap anywhere ever - it goes against the design principles." 2026-11-10 03:05, on the red error boxes: "There's some sort of conflict that's happening between the libraries you're using and the availabilities of the machine." (BUILD_LOG 1491.)

### `warp2/room/footprint.py` (160 lines)

THE WARP'S WHOLE DISK FOOTPRINT, AND A LIMIT IT TRIES TO STAY AT. The footprint is everything the warp keeps on the disk: its own folder (WARP3, state included), its seed folder beside it (WARP3_SEED), its folder in the machine's local app data (%LOCALAPPDATA%\WARP3) and the spill folders in the temporary folder. It is measured as the disk really holds it (a compressed file counts at its compressed size). When the footprint is over the limit, the warp steers back under it WITHOUT LOSING ANYTHING: the folders that are kept but seldom read - the kept-back books, the seed's copy of the Eye, Eyes set aside - are put under the disk's own compression (NTFS; every byte reads back exactly as it was, and files written there later are compressed as they are written). Spill folders left by processes that ended are swept.

- **Used by:** projects/behemoth_eye/eye/held_small/upkeep.py (one_turn: `steer` once a turn, at most once an hour), anything that wants to know whether the warp is over its disk limit (`over_limit`).
- **Uses:** warp2/record/kept_file.py (footprint.json read and written whole); (stdlib) ctypes, os, subprocess, time, pathlib.

### `warp2/room/give_back.py` (76 lines)

A process of the WARP gives its own memory back to the machine. Two things, both the process's own: what Python no longer points at is collected, and the pages the process holds in RAM but is not touching are handed to the system (Windows: its working set is emptied; Linux: the allocator's free pages are returned). Nothing is lost: a page that is wanted again comes back when it is touched. How much RAM the process held before and after is measured and said.

- **Used by:** warp2/work/memory_gate.py (wait_for_headroom: before a wait, and at each look while waiting).
- **Uses:** psutil; stdlib ctypes, gc, os.
- **User intention:** "Why does the gui show it is waiting for memory it should be adaptive" - 04:18: "Fix it". Measured that night: the web side waited 350 MB short of the room for the rest of the machine while itself holding 839 MB in RAM and doing no work. (BUILD_LOG 1493.)

### `warp2/room/held.py` (73 lines)

The memory every WARP process holds now: the working sets of every process whose command line names the WARP3 folder (the runner, its children, the web server, the window, tests), and the model servers it asks (Ollama's). Measured 2026-11-09: reading every command line on the PC took 0.02 s for 298 processes. (BUILD_LOG 2905) The same walk also names its parts: the house (the warp's own model house, warp2.house.server - seen 2026-12-12 at 11.39 GB private), the model servers, and the rest of the warp, each with its working set and, where Windows gives it, its private bytes. The house is the warp's own, so it is never "outside"; now it is named apart, not lost in one total. The total is the same sum it always was.

- **Used by:** warp2/room/budget.py (what the WARP holds now).
- **Uses:** psutil; warp2/work/background_room.py (OutsideLook: which processes are the WARP's own).
- **User intention:** "get the ram use down to reasonable levels and get it to be adaptive to what it has access to." (BUILD_LOG 1481.)

### `warp2/room/helpers.py` (36 lines)

HOW MANY HELPER PROCESSES FIT IN THE MEMORY THAT IS FREE. Work done side by side started as many helpers as the machine has cores. Each helper is a whole new Python that loads what its parent loaded, so on this machine a dozen helpers took about 5 GB the moment they started (seen 2026-11-27: the transfer's child held 5.3 GB within a minute; the door itself holds 0.7 GB). Here the count is set by memory as well: a helper is reckoned to take what its parent holds now, and only as many are started as what a new piece of work may take now can pay for. When not even one fits, the work is done in the process itself, with no helper.

- **Used by:** warp2/pieces_book/many.py, warp2/pieces_book/parts.py, warp2/tags/dehydrated/kept_record.py (each asks how many helper processes it may start), tests.
- **Uses:** warp2/room/budget.py (Budget), warp2/room/mine.py (_held_by_me); stdlib os.
- **User intention:** "the ram use should be adaptive ... it should not ever have to paws for ram"; 2026-11-27 01:29: "Well fix it then". BUILD_LOG 2317.

### `warp2/room/inline.py` (180 lines)

WHAT A STEP RUN INSIDE THE RUNNER COST IT. The runner's committed memory (private bytes on Windows; BUILD_LOG 2857) is read before and after the step; the growth is kept as that step's need ("inline:<verb>"), so a step that grows the runner more than a bare child costs is run in a child next time (warp2/record/supervisor.py). When the room left is smaller than what the step just took, the runner gives memory back at once: the garbage collector, and the Eye (saved first) let go if it is open here. What it grew and gave back is said beside the step's outcome. THE PEAK TOO (BUILD_LOG 2879, Muse 3561): before/after hides a spike that rose and fell inside the step. Windows keeps the process's highest commit ever (PeakPagefileUsage, psutil "peak_pagefile"); it only rises.

- **Used by:** warp2/record/supervisor.py (every step run inside the runner).
- **Uses:** psutil; warp2/room/{peaks,mine}.py (the room left); warp2/room/give_back.py (OwnMemory: what is held and can be got back, let go between pieces of work); warp2/models/free_card.py (_put_down_the_eye: the Eye saved and let go, only when it is open in this process).
- **User intention:** "it needs to do checks, and if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that." (BUILD_LOG 1482.)

### `warp2/room/lab_mine_job.py` (101 lines)

THE LAB IS A MINE THE WARP DIGS. The lab looks for better settings for the Eye's concept pairs: one changed setting at a time, read against the current best on the Eye's own pairs, every reading kept, and what is proven written where the Eye reads it. It was a side step, which is one turn among fifty-five - it had had ONE turn in its life (12.7 hours before this was written). As an odd job it is dug like the vault's mine: a stretch at a time, in whatever memory is spare, going on from exactly where the last stretch ended, and stopping at its next safe place when the room is wanted. The side step stays as it is; whichever gets there first does the next reading, and the mine's own record of readings keeps them from doing the same one twice.

- **Used by:** warp2/room/odd_jobs.py (JOBS - the list of odd jobs).
- **Uses:** warp2/room/odd_job.py (OddJob); warp2/room/mine.py (my_room - the room this process may use now); projects/pop_growth_lab/ lab/mine.py (main, CAP) through the project path, in the child the odd job already runs in; (stdlib) sys, time, pathlib.
- **User intention:** "The lab should be in the warp now and be a mine." 2026-11-27 23:02: "make this lab a continued space to mine for better configurations the future continuous improvement." BUILD_LOG 2427.

### `warp2/room/lets_go.py` (117 lines)

MEMORY THAT ADAPTS MOMENT TO MOMENT. A process holds two kinds of things: what it cannot lose, and what it can get back - a table worked out from sums it still has, something read from a book that can be read again. Whatever is of the second kind is told here (`hold`): what it is, how to size it, how to let it go. Then: * every beat of a process (`moment`), the room is read; if the rest of the machine is owed more than is free, what is held is let go - the largest first, only as much as is short - at once, in the middle of whatever step is running; * before a process would wait for memory, all of it is let go (give_back.py). What was let go comes back by itself the next time it is asked for. Nothing here is a set number: what is short is measured (budget.py), and what is let go is measured by the holder.

- **Used by:** warp2/room/give_back.py (OwnMemory.give_back: before any wait), warp2/work/card_beat.py (every beat: `moment`), projects/behemoth_eye/eye/relations/book.py (the relation tables it works out), anything else that holds what it can get back.
- **Uses:** warp2/room/budget.py (Budget - one reading of the room); stdlib threading, weakref.
- **User intention:** "the ram use should be adaptive and all the models should all be spread out like air llm it should not ever have to paws for ram"; 21:36: "The memory should be able to be adaptive moment to moment".

### `warp2/room/machine.py` (40 lines)

THE PROCESSOR, AS IT IS NOW. How many logical cores this machine has and how many stood idle since it was last asked; a step's child is told to use that many threads (OMP_NUM_THREADS, MKL_NUM_THREADS, WARP3_THREADS), so the same step uses a whole big machine and leaves a busy small one (or one running a game) room to breathe. At least one; never more than the machine has. A thread count a person set by hand is left alone.

- **Used by:** warp2/record/supervisor.py (each child is told how many processor threads it may use).
- **Uses:** psutil.
- **User intention:** "It also needs to be adapted towards what computer it's on. It needs to be adaptive all the way down to the hardware." (BUILD_LOG 1482.)

### `warp2/room/mine.py` (57 lines)

THE ROOM THIS PROCESS WAS GIVEN. A step's child is handed the room it runs fenced to (in WARP3_ROOM_BYTES, set as it starts), so the work inside can size itself to it: more room, bigger pieces; less room, smaller ones. Outside a child (the runner, a test) it is what a new piece of work may take now, measured when asked. (BUILD_LOG 2301) A child's room is read again each time it is asked for: what the child holds now and what a new piece of work may take now - not the number of its first second.

- **Used by:** warp2/room/inline.py (the room left after a step run inside the runner); warp2/record/supervisor.py and projects/behemoth_eye/eye/keeping.py read ROOM_ENV; any step that sizes its own work (how many pairs, how big a batch, how many layers at a time).
- **Uses:** warp2/room/budget.py.
- **User intention:** "it needs to be able to be adaptive ... it needs to do checks, and if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that ... adaptive all the way down to the hardware." (BUILD_LOG 1482.)

### `warp2/room/moving.py` (90 lines)

A CHILD'S FENCE THAT MOVES WITH THE MACHINE. A child was fenced once, to the room there was as it started; a long child (an install with its tests, a training round) then ran for an hour inside a room measured in its first second. Measured 2026-11-09 21:42: a command started with 3 GB of room hit MemoryError in its tests while 8 GB stood free, and a PowerShell it started could not start at all. Now, as the child runs, its fence is set again to what the child and everything it started hold (their private memory) plus the room a new piece of work may take now: more free, a wider fence; less, a tighter one. With no room at all the fence stays where it was - never pulled in to exactly what the child holds. How often it moves follows what a move costs (SavePace).

- **Used by:** warp2/record/supervisor.py (a step's child), warp2/record/children.py (a watched child: a model answering, a test, a command).
- **Uses:** warp2/room/{fence,budget}.py; psutil; projects/behemoth_eye/eye/save_pace.py (SavePace: how often the fence is worth moving, from what moving it costs).
- **User intention:** "it needs to do checks, and if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that." 21:47: "there was just a powershell error". (BUILD_LOG 1487.)

### `warp2/room/odd_job.py` (40 lines)

WHAT AN ODD JOB IS: a name, whether it has work now, and the work itself - done in a child of its own in memory that is spare, until it is finished or `stop()` says to stop at the next safe place.

- **Used by:** warp2/room/odd_jobs.py (the list and the look), warp2/room/old_vault_job.py, tests.
- **Uses:** stdlib pathlib.
- **User intention:** "takes advantage of free ram when it is there and have it do odd jobs that would be done other places". BUILD_LOG 2306, 2307.

### `warp2/room/odd_job_trace.py` (68 lines)

one diagnostic lane per process, all scheduler outcomes with their same-decision explanation.

- **Used by:** warp2/work/card_beat.py, tests.
- **Uses:** warp2/record/journal.py, warp2/record/resume.py; hashlib, marshal, functools, os, sys, threading, pathlib.
- **User intention:** Andrew's authorized hourly worker audit; relay643/644 requires observed decisions, not guessed causes.

### `warp2/room/odd_jobs.py` (618 lines)

ODD JOBS DONE IN MEMORY THAT IS FREE. Every beat the room is read. When memory is free beyond what the rest of the machine is owed, and no odd job is running, the first job on the list that has work is started as a child of its own, below normal priority, so it takes what is spare and nothing else. The list is in order: the first job with work always goes first. One odd job runs at a time (state/room/odd_job.now.json says which). While it runs its memory is measured, and the most it took is kept (state/room/odd_jobs.json); next time it is started only when that much is spare. When the machine comes short, the job is asked to stop (a stop file); it stops at its next safe place - never cut in the middle of a write - and is started again when the room is back.

- **Used by:** warp2/work/card_beat.py (the runner's beat: `look` every beat); by hand: python -m warp2.room.odd_jobs look <state>   (one look, as the beat does it) python -m warp2.room.odd_jobs run <state> <job name>   (the child the look starts); tests.
- **Uses:** warp2/room/budget.py (Budget - one reading of the room), warp2/record/kept_file.py, warp2/room/odd_job.py (OddJob, room_folder), warp2/room/old_vault_job.py (OldVault), warp2/room/eye_book_readback_job.py (EyeBookReadBack, BUILD_LOG 2591), warp2/corpus/convert/outside.py (the door for things from outside), warp2/vault/mined/run.py (a dig); psutil; stdlib os, subprocess, sys, time, pathlib.
- **User intention:** "Let's have a system put in that takes advantage of free ram when it is there and have it do odd jobs that would be done other places there but for now we will have the transfer at the top of the list until it is done." BUILD_LOG 2306.

### `warp2/room/old_vault_job.py` (232 lines)

THE OLD VAULT TAKEN INTO THE KG, FILE BY FILE. The old vault (state/room/old_vault.json names its folder) is the only copy of the trees it holds, packed with zlib. Its packs cannot go in as they are (they would be no smaller, and they are zip). So each file is taken out of it: a handful at a time - as many as the memory free can lift - each file read from the vault (every piece checked against its sha256 by the reader), written to a folder outside the state, and handed to the warp's own door, which dehydrates it, codes its part, proves the KG gives back its very bytes, tells the KG, and removes the written copy. A file whose very bytes the KG already holds is not read out at all: the KG is told it is the same. How far it has got is kept (state/room/old_vault_at.json), so it goes on from there after any stop.

- **Used by:** warp2/room/odd_jobs.py (JOBS, after the transfer), tests.
- **Uses:** warp2/room/odd_job.py (OddJob, room_folder), warp2/vault/reader.py (Vault - read only), warp2/corpus/convert/outside.py (BringIn, OneAtATime - the warp's own door), warp2/corpus/convert/memory.py (free_bytes), warp2/record/kept_file.py; stdlib json, os, tempfile, pathlib.
- **User intention:** "make sure everything gets dehydrated and then internally compressed as needed and make sure it is not putting in things that are already in the kg"; 23:18: "have it delete that outside storage as it goes into the kg"; 23:38: "then get to the things that you still need to build". BUILD_LOG 2307.

### `warp2/room/ollama_room.py` (73 lines)

ONE MODEL IN THE ROOM AT A TIME WHEN THE ROOM IS SMALL. Ollama keeps every model it answered with loaded for a while; measured 2026-10-29 to 11-09: its servers held up to 12 GB (three at once) on a 16 GB machine. Before a question, the model's size (as Ollama says it, loaded or on disk) is set against the room a new piece of work may take now; while it does not fit, the other loaded models are put down, the one used longest ago first. The model is then kept loaded after its answer (as long as Ollama keeps models) only when the room left after it could hold one more of its size; otherwise it is put down at once (keep_alive 0) - the AirLLM trade: loaded only while used.

- **Used by:** warp2/models/inference.py (before each question to Ollama), warp2/ask/subconcepts.py (the same).
- **Uses:** warp2/models/free_card.py (_call: one small request to Ollama), warp2/room/budget.py.
- **User intention:** "get the ram use down to reasonable levels and get it to be adaptive to what it has access to ... adapt this to the gui and all of the models with a splitting the way air llm does or something similar." (BUILD_LOG 1481.)

### `warp2/room/own_fence.py` (70 lines)

A LONG-LIVED PROCESS FENCED TO ITS OWN ROOM. A step's child is fenced once, by its parent, to the room it was given. A process that lives for hours (the window, the model house) fences itself instead, and moves the fence as the machine changes: what it holds now (its private memory - what Windows counts against a job) plus the room a new piece of work may take now. More free memory, a wider fence; a game opened, a tighter one - so it can never push the machine into the page file. With no room at all the fence stays where it was last set - it is never pulled in to exactly what the process holds, which would refuse its very next allocation (BUILD_LOG 1487). Where the machine has no fences (not Windows) nothing is capped.

- **Used by:** warp2/house/server.py (the model house fences itself), warp2/app/main.py (the window fences itself).
- **Uses:** warp2/room/{fence,budget}.py; psutil.
- **User intention:** "adapt this to the gui and all of the models". 18:37: "if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that." (BUILD_LOG 1485.)

### `warp2/room/peaks.py` (63 lines)

The most memory each step's child was measured to use, kept in state/room/peaks.json. What a step needs next time is its last peak, or more when it used more before - halfway between, so a step made smaller (split into pieces) is believed after a few runs, and a step that grew is believed at once. A step never measured needs nothing known yet. Steps run inside the runner are kept as "inline:<verb>", with what they grew the runner by (BUILD_LOG 1482).

- **Used by:** warp2/record/supervisor.py (what a step needs before it starts; its peak kept after).
- **Uses:** warp2/record/kept_file.py.
- **User intention:** "get the ram use down to reasonable levels and get it to be adaptive to what it has access to." (BUILD_LOG 1481.)

### `warp2/room/priority.py` (152 lines)

WHO GOES FIRST ON THE MACHINE. Windows shares three things by priority: the processor, the disk, and which process's memory is pushed to the page file first when memory is short. The window is what a person touches, so it goes FIRST in all three; the warp's own work (the runner, the web lane, the model house and every child they start) stands BEHIND in all three - it takes what is left, and when memory is short it is its memory, not the window's, that goes to the page file. Measured 2026-12-02 22:55: the window ran BELOW NORMAL with low disk priority - the same as the runner it watches - because the watcher that opens it runs that way and a child takes its parent's standing. So the window stood behind every other program on the machine and level with the warp's heaviest work. The levels are Windows' own named ones; nothing here is a number chosen.

- **Used by:** warp2/app/window.py (the window puts itself first), warp2/run.py (_go_owned: the runner stands behind), warp2/house/server.py (the model house stands behind); `python -m warp2.room.priority apply` (the processes already running, set from outside).
- **Uses:** psutil (processor and disk priority, the list of processes); ctypes (Windows' memory priority); stdlib os, sys.
- **User intention:** "Let's have the window take first priority and let's try to reduce its requirements down to as little as we can get it down to."

### `warp2/room/side_step_jobs.py` (320 lines)

SIDE STEPS DONE AS ODD JOBS. Some side steps are whole in themselves - their work needs only the state folder and already runs in a child (BODIES). Inside the runner they wait for a turn, and a step can wait for days. Here each is an odd job: it has work when it has waited longer than the side steps wait on the whole (the mean wait in the runner's own book of turns), and the runner is not doing it now. Its work is one turn of the step's own body, inside a turn as long as the step usually takes (its measured mean). When it was last done here is kept (state/room/side_step_turns.json), and while it runs it says so (state/room/side_step.now.json), so the runner does not give the same step a turn at the same time.

- **Used by:** warp2/room/odd_jobs.py (JOBS), warp2/work/side/turns.py (_run: a step being done as an odd job is not also given a turn), tests.
- **Uses:** warp2/room/odd_job.py (OddJob, room_folder), warp2/record/kept_file.py, warp2/room/store_step_jobs.py (StoreStepBody: the steps that need the store, BUILD_LOG 2538), warp2/work/side/{kg_own_layers,whole_papers}.py (their steps), warp2/work/side/eye_book_small.py (EyeBookTurn: the tensor books kept compressed, 2026-12-03), warp2/corpus/convert/rest.py (DehydrateRest), warp2/work/side/needs_tags.py (NeedsLook), warp2/pieces_book/warp_turn.py (PiecesTurn), projects/behemoth_eye/eye/turn_clock.py (turn); psutil; stdlib json, os, time, pathlib.
- **User intention:** "do odd jobs that would be done other places"; 23:44: "then keep building". (2026-11-20 02:47): "The warp should try to dehydrate everything and should apply tags to everything continuesly". BUILD_LOG 2311. (BUILD_LOG 2382; Andrew 2026-11-28 14:23: "We need to keep the warp files dehydrated") A SIDE STEP THAT SAID MORE IS LEFT HAS WORK. Each turn done here keeps what the step's own answer said (state/room/side_step_said.json).

### `warp2/room/split_load.py` (136 lines)

A MODEL LOADED TO FIT WHAT THIS MACHINE HAS, THE AIRLLM WAY. Its size is measured from its weight files and the type it is loaded as; then: - it fits on the card's free memory: all on the card; - it fits on the card and the room together: split between them, layer by layer, as much on the card as it has free; - it does not fit even then: the rest stays on disk and each layer is read in only while it is used (accelerate's disk offload, into state/room/offload/<model>/), so a model bigger than the machine still answers - slowly, but whole. With no card, the room alone decides between all in memory and from disk. Every size is measured when the model is loaded; nothing is set. A MODEL THAT STREAMS IS JUDGED BY ITS BIGGEST LAYER, NOT BY ITS WHOLE SIZE (BUILD_LOG below, 2026-12-17).

- **Used by:** warp2/models/backends.py (direct_model: a Hugging Face model loaded to answer).
- **Uses:** warp2/room/mine.py (the room this process was given); warp2/room/by_the_layer.py (the biggest single stored operand, for a model that streams); torch (the card's free memory, only when torch is already used); warp2/record/kept_file.py (the model's config.json); stdlib pathlib.
- **User intention:** "adapt this to the gui and all of the models with a splitting the way air llm does or something similar." 18:37: "if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that." (BUILD_LOG 1482.) 2026-12-17 20:45: "Then we need to change the house to take bigger models and have it work like deepseek in air llm ways." 20:47: "Build it to be able to take anything and judge by the layer."

### `warp2/room/store_step_jobs.py` (142 lines)

A SIDE STEP THAT NEEDS THE STORE, DONE OUTSIDE THE RUNNER. The side steps done as odd jobs so far needed only the state folder. Some steps need the knowledge graph as well and nothing else of the runner - no models, no card. Here such a step is given what it reads of the runner's shared things (the state folder, the tree, a loop that holds the store, a way to say a line), with a store opened for the turn and closed after it, so the step's own body runs unchanged in spare memory.

- **Used by:** warp2/room/side_step_jobs.py (BODIES: the side steps that need the store, done as odd jobs).
- **Uses:** warp2/store/store.py (Store, store_home), warp2/work/side/step.py (the step it is handed), projects/behemoth_eye/eye/turn_clock.py (TurnClock, inside); stdlib pathlib, time.
- **User intention:** "then get started and do them all" - the layers proven on the live store, the papers on the shelf written in, and steps not waiting a day behind slow ones. (2026-11-26 23:26): "do odd jobs that would be done other places".

### `warp2/room/tight.py` (48 lines)

IS THERE ROOM FOR MORE WORK RIGHT NOW, AND HOW MUCH IS SHORT. One reading, taken at the moment it is asked for, never kept: the smaller of free RAM and free commit headroom against the floor the warp leaves the rest of the machine. "Tight" does not mean stop - it means the next piece of work must be one that sizes itself to what is there. NOTHING HERE WAITS. That is the whole point of this file: the warp used to sleep between passes until the rest of the machine gave memory back, and say "Paused for memory" in the window while it did. A machine that is busy may never give it back, and the warp has work it could do in any room at all.

- **Used by:** warp2/work/memory_gate.py (what it says instead of waiting), warp2/work/side/turns.py (which steps may take a turn when the room is short), warp2/room/tests/.
- **Uses:** warp2/work/memory_gate.py (free_physical_bytes, free_commit_bytes, floor_bytes - the machine's own readings and the room the warp leaves the rest of the machine).
- **User intention:** "why does it say it was pawsed for memory the memory should not work like that it should adapt to what is there with what it is doing." 2026-11-26 20:36: "it should not ever have to paws for ram." 2026-11-10 04:14: "it should be adaptive." BUILD_LOG 2439.

### `warp2/room/wait.py` (87 lines)

A step waits until what it needs (its measured peak) fits in what a new piece of work may take now, then is given ALL of that as its room - the fence is the room, not the guess. It waits only while the room is getting bigger (the WARP's other work giving memory back, or another program closing); when a look shows no change toward it fitting, it starts fenced to what there is and says it did not fit, so it can be split. A step never measured starts at once with the room there is. ALL_STOP ends the wait. (BUILD_LOG 2282) The kept look also says free_known and free_from. (BUILD_LOG 2276) Every answer carries the last reading it was decided on ("reading": free, owed, held, new), so a refusal can say why from the same look, not from a later one.

- **Used by:** warp2/record/supervisor.py (before each step's child starts).
- **Uses:** warp2/room/budget.py; warp2/work/memory_gate.py (CHECK_SECONDS: how often the free memory is looked at while waiting).
- **User intention:** "get it to be adaptive to what it has access to. That way when it is on a bigger or smaller machine it can still run." (BUILD_LOG 1481.)

## Tests

- `warp2/room/tests/__init__.py` - Package marker. Empty on purpose — test modules import what they test directly, so nothing here should ever run at collection time.
- `warp2/room/tests/test_a_free_of_nought_says_if_it_was_read.py` - A free of nought meant two things: no room, or no reading. Each reading now says free_known and free_from, and a refused step carries both, so every nought is told apart (Grok 803 via Muse 2495, BUILD_LOG 2282).
- `warp2/room/tests/test_a_job_keeps_its_slot_until_it_has_started.py` - An odd job is asked to stop for another job's turn only once it has said a line of its own since it took the slot.
- `warp2/room/tests/test_a_long_lived_process_moves_its_own_fence.py` - The window and the model house fence themselves: what they hold plus the room there is. When the machine has more free the fence widens; when a game takes memory it tightens. Where nothing can be capped, nothing is set.
- `warp2/room/tests/test_a_model_is_judged_by_its_biggest_layer.py` - A model that streams its layers only ever holds ONE of them, so the room it asks for is its biggest single stored operand - read from a kept small form's book, or from a safetensors header, without loading a thing.
- `warp2/room/tests/test_a_process_short_of_room_gives_its_own_back_first.py` - A process short of room gives its own memory back first: when that makes the room it says so and the pass goes on; WHEN IT DOES NOT, IT STILL DOES NOT WAIT (BUILD_LOG 2439) - it says the room is tight and the pass goes on with the work that sizes itself to the room.
- `warp2/room/tests/test_a_refusal_keeps_the_look_that_refused_it.py` - A step refused for no room must say the same look that refused it - free, owed, new and what the warp held - beside its measured need, so a nought room is read off the record, not guessed from later host samples (Codex 626, BUILD_LOG 2276).
- `warp2/room/tests/test_a_refusal_says_whom_the_owed_room_is_for.py` - The room owed to the rest of the machine says whom it is kept for: the program, the most it was seen to hold, and what it holds now (owed is most less now).
- `warp2/room/tests/test_a_step_is_measured_by_what_it_commits.py` - A step run inside the runner is measured by the memory the runner commits (private bytes on Windows), not by its working set.
- `warp2/room/tests/test_a_step_that_sizes_itself_is_never_refused_for_room.py` - THE SECOND PLACE THE WARP WAITED FOR MEMORY, AND WHAT IT DOES NOW. Before a step's child starts, the supervisor asked the room system for the step's measured need and refused the step when nothing was free.
- `warp2/room/tests/test_a_step_the_drive_cannot_hold_stands_aside.py` - A step's take of the drive is measured while it runs (the most the free bytes fell) and kept; a step that took more than is free now stands aside, a step never measured is tried, and when nothing fits the one that took least is left in.
- `warp2/room/tests/test_a_stopped_job_holding_more_than_is_free_is_ended.py` - An odd job asked to stop that keeps growing is ended when it holds more set aside than the machine has left free, even while the room owed to the rest of the machine reads nought (so "short" reads nought).
- `warp2/room/tests/test_a_stopped_job_is_ended_for_short_only_when_it_took_the_shortfall.py` - An odd job asked to stop while the machine is short is ended only when what it took since it was asked is at least what the machine is short by - then it alone is the cause.
- `warp2/room/tests/test_a_torn_footprint_record_stops_and_is_kept.py` - BUILD_LOG 2873. footprint.json is a kept file: only a missing one means "never measured". A torn one used to be read as "not over the limit" and "due again", and a failed write was swallowed.
- `warp2/room/tests/test_a_wait_says_what_it_took_back.py` - A wait for memory ends with one row: what the process gave back in all, what it took back while waiting (its own RAM rising again between givings back), and how long it waited.
- `warp2/room/tests/test_a_windows_child_is_measured_and_never_refused.py` - On Windows a child in a fence is measured and never refused: asking for more than the room it was given is granted (no MemoryError, no crash, no error box), and the job says the most the child used - its true need, above the room.
- `warp2/room/tests/test_an_ended_odd_job_says_how_and_where.py` - When an odd job is ended for growing after its stop, its receipt in state/room/odd_job_ended.jsonl says how it was ended (forced or asked) and the last line the job said, so a reader knows which unit it had reached and that its unwritten work after that line was lost.
- `warp2/room/tests/test_an_odd_job_that_grows_after_its_stop_is_ended.py` - An odd job asked to stop that holds more than it did when asked, while the machine is still short, is ended and the ending kept. One that holds the same or less, or a machine that is no longer short, is left to reach its safe place.
- `warp2/room/tests/test_an_unreadable_disk_record_is_left_as_it_is.py` - an unreadable disk_taken.json is left as it is and said, never read as empty and written over.
- `warp2/room/tests/test_each_step_is_fitted_to_the_room_the_machine_has.py` - The room is measured, not set: free less what the rest of the machine is owed.
- `warp2/room/tests/test_every_odd_job_look_has_its_reason.py` - Each odd-job look writes down why it did what it did, from the reading it already took.
- `warp2/room/tests/test_helpers_are_only_as_many_as_fit_in_free_memory.py` - Helper processes are counted by memory as well as by cores and jobs; with room for none the work is done in the process itself; the three places that start helpers all ask.
- `warp2/room/tests/test_look_identity_keeps_build_and_place.py` - the implementation row names the Python build/options and the code's file/line next to its hash.
- `warp2/room/tests/test_odd_job_child_voice_takes_print_options.py` - 
- `warp2/room/tests/test_odd_job_stop_does_not_guess_memory.py` - A stop flag alone does not say the machine was short of memory.
- `warp2/room/tests/test_odd_jobs_are_done_in_memory_that_is_free.py` - With memory spare and no odd job running, the first job on the list that has work is started; the transfer is first on the list; one runs at a time; a job is started only when what it was seen to take is spare; a running job is asked to stop when the machine is short, and the door ends cleanly between handfuls.
- `warp2/room/tests/test_side_jobs_do_not_forget_unreadable_state.py` - Odd jobs must not treat corrupt scheduling state as an empty book.
- `warp2/room/tests/test_side_steps_that_waited_too_long_are_done_as_odd_jobs.py` - A side step whose body needs only the state has work as an odd job when it has waited longer than the side steps wait on the whole, and not while the runner is doing it; one turn of its body is run, and when is kept; while it runs the runner is told; a job higher on the list with work makes the running one stop.
- `warp2/room/tests/test_the_eye_book_odd_job_asks_the_book_as_it_is_now.py` - BUILD_LOG 2864. The odd job that keeps the Eye's book small has work while the book's index says it holds more room than tensors - even when the step's last answer here (side_step_said.json) is old and said no room.
- `warp2/room/tests/test_the_first_upgraded_tensor_is_read_back_by_a_fresh_process.py` - BUILD_LOG 2591.
- `warp2/room/tests/test_the_gap_between_steps_has_its_own_line.py` - BUILD_LOG 2896 (Muse 3607). The runner grew 7.9 -> 21.3 GB between two steps that each said grew 0.
- `warp2/room/tests/test_the_give_back_line_says_before_and_after.py` - BUILD_LOG 2893 (Muse 3597). An inline step's line said only grew_mb and gave_back_mb. A give-back above nought next to a runner still holding most of what the step grew read as a pass.
- `warp2/room/tests/test_the_give_back_says_what_each_kind_let_go.py` - THE GIVE-BACK SPLIT BY KIND, ON THE STEP'S OWN LINE. review_research grew the runner 4.4 -> 23.2 GB and the give-back left 21.9 GB held, with nothing saying which holder kept it.
- `warp2/room/tests/test_the_old_vault_goes_into_the_kg_file_by_file.py` - A vault made in the real form is taken into the KG by the job: every file comes back from the KG as its very bytes, the same bytes twice go in once, a stop is picked up where it left off, and the packs are removed only when every file is in and none was left.
- `warp2/room/tests/test_the_owed_program_names_its_parent.py` - The program the owed room is kept for is named with its pid, its parent's pid and name, and its start time, on the refused step's own line, so whether the warp started it is checked by parent, not by name (Muse 3645, BUILD_LOG 2901).
- `warp2/room/tests/test_the_owed_program_shows_its_chain.py` - The program the owed room is kept for is filed with the whole chain of its parents, each with pid, name and start time, up to the top (Muse 3648, BUILD_LOG 2902).
- `warp2/room/tests/test_the_room_fits_the_work_instead_of_waiting_for_it.py` - THE ROOM IS A READING, NOT A GATE. How much room there is is read at the moment it is asked for, and a machine that cannot say is never called tight.
- `warp2/room/tests/test_the_runner_gives_back_what_it_holds_after_a_step.py` - THE RUNNER'S GIVE-BACK LETS GO OF EVERYTHING IT HOLDS AND CAN GET BACK.
- `warp2/room/tests/test_the_runner_lets_go_before_a_child_short_of_room.py` - WHEN A CHILD STEP IS SHORT OF ROOM, THE RUNNER LETS GO FIRST.
- `warp2/room/tests/test_the_transfer_stands_aside_when_it_can_do_no_more.py` - The transfer is first on the list of odd jobs. When a whole run of it brings nothing in, what is left outside is something it cannot bring in yet.
- `warp2/room/tests/test_the_warp_adapts_to_what_it_has.py` - The WARP checks what it has and adjusts: - a step run inside the runner has its growth kept; one that grows the runner more than a bare child costs runs in a child next time; when the room is short after it, memory is given back; - a step's child is handed its room and the processor threads standing idle, so the work inside can size itself (a thread count a person set is left alone); - inside a fenced child the Eye lets pairs go before the fence, by the room it was given: more room keeps more.
- `warp2/room/tests/test_the_warp_keeps_to_its_disk_limit_without_losing_anything.py` - the footprint steer measures, compresses cold folders over the limit, and loses no byte.
- `warp2/room/tests/test_the_window_goes_first_and_the_work_stands_behind.py` - The window is set ahead for the processor, level for the disk, and its memory kept; the warp's own work is set behind in all three; one level that cannot be set does not stop the others; and a running process is told apart by the module it runs - the launchers and watchers are left as they are.
- `warp2/room/tests/test_what_is_held_is_let_go_the_moment_memory_is_short.py` - BUILD_LOG 2296.
- `warp2/room/tests/test_what_the_warp_holds_names_the_house_apart.py` - BUILD_LOG 2905. The warp's own processes are one held total. The house (warp2.house.server, seen 2026-12-12 at 11.39 GB private) must be named apart in it, with its working set and private bytes; the total stays the same sum.
