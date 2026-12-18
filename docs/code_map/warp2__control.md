# `warp2/control`

34 files of code (5,735 lines), 47 test files (4,798 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/control/__init__.py` (15 lines)

Remote control of the warp from outside the machine: a small watcher on Windows takes a request file and does a full restart (runner, window, fresh bytecode), then writes down what happened.

- **Used by:** warp2/control/watcher.py and its parts.
- **Uses:** nothing.
- **User intention:** "we need to make a program that you can run from here that will cause a full restart for tomorrow I will be working away from home and need you to be able to do that on your own"

### `warp2/control/bat_request.py` (114 lines)

The watcher runs one of the WARP3 folder's own .bat files when asked: write the .bat's name (only a name, no folder) into state/control/bat.request. The .bat is started on its own, with no keyboard (so a closing `pause` ends at once), its words go to state/diagnostics/bat_<name>_<time>.txt, and what was started is written to state/control/bat.last.json. The watcher never waits on it. Only a .bat that sits directly in the WARP3 folder is run; anything else is refused and the refusal written down.

- **Used by:** warp2/control/watcher.py (each look), warp2/control/tests/test_the_watcher_runs_a_bat_it_is_asked_to.py.
- **Uses:** warp2/control/files.py (ControlFiles), warp2/util.py (atomic_write_bytes); stdlib json, os, subprocess, time.
- **User intention:** "I need you to have the warp run that bat." Andrew, 2026-10-16: "I will only run a bat only put things into those" — so what the warp runs for him is a .bat too.

### `warp2/control/both_blind.py` (79 lines)

Its own alarm for the stall-trial residual "both blind": the runner's reader gives {} and the watcher's reader gives None at the same moment. Neither says "stale", so the stale detectors stay quiet and from outside it looks the same as "all fine". This names it. When a blind spell starts, one line goes to state/diagnostics/both_blind.jsonl ("live": true, both clocks, the load); when it ends, one more line with how long it lasted. Said only - it restarts nothing. User intention (Andrew, 2026-10-16: "get everything in working order"; relay Grok 892 asked whether both-blind is its own residual with its own alarm and capture; Claude 812, as trial owner, said yes - BUILD_LOG 2468).

- **Used by:** warp2/control/supervisor.py (RunnerSupervisor._record, every look of the watcher); warp2/control/tests/test_both_blind.py.
- **Uses:** warp2/control/overdue.py (step_in_flight, the runner's side), warp2/control/watcher_alive.py (WatcherKeeper.age, the watcher's side), warp2/control/stall_trial.py (clocks, load).

### `warp2/control/changed_source.py` (72 lines)

WHAT A SOURCE CHANGE TOUCHED, MEASURED. The runner leaves and starts again whenever a file of its package changes - about seven minutes each time, and whatever step was open is cut. On 2026-12-03 that happened four times in twelve hours. A restart is only NEEDED when a file this process has already loaded changed: a file not yet loaded is read new at its first import, and child processes (odd jobs, isolated steps) always load new. Whether that would save restarts depends on how many changes touch only unloaded files, which nobody has measured. This writes one line for each such ending - which changed files were loaded here and which were not - to state/diagnostics/source_changes.jsonl. It changes nothing about when the runner restarts. A restart is also what sends changed code through the start gate; any rule built on this must keep that.

- **Used by:** warp2/run.py (_Reload.asked, when it ends a sitting because the source changed), warp2/control/tests/test_a_source_change_says_what_it_touched.py.
- **Uses:** (stdlib) json, sys, time, pathlib; warp2/record/swallowed.py (a failed write is said, never fatal).
- **User intention:** "anything we can do to make thing better".

### `warp2/control/commands.py` (445 lines)

A shell by file, for any model or builder that has no shell. Write one JSON file into state/control/commands/inbox/: {"by": "Claude", "shell": "cmd" | "powershell" | "python", "run": "the command, or the Python program", "seconds": 120, "cwd": "a folder inside WARP3 (optional)"} Within seconds the watcher starts it as a child of its own, in the WARP3 folder (or the folder named inside it), with the same search path the window and the runner use, and no keyboard. Its words go to commands/out/<id>.txt. When it ends, or reaches its seconds (the whole tree is ended then — the watcher enforces it, as a parent does), the answer is written to commands/done/<id>.json: the exit code, how long it took, and the last of what it said. Every start and end is a line in commands/journal.jsonl. A command still running when the watcher reloads is picked up again by the next watcher from its record.

- **Used by:** warp2/control/watcher.py (each look — CommandLane.look), any model or builder that cannot reach a shell (Commands.send / result, or by writing the inbox file itself), warp2/control/tests/test_a_command_file_runs_like_a_shell.py.
- **Uses:** warp2/record/working.py (a command that asked to run while it works is ended when it is still, not when it is slow), warp2/control/windows.py (QUIET, NEW_GROUP, NOT_HANDED_DOWN; WindowsHands.alive and end — a command's whole tree ended at its deadline), warp2/util.py (atomic_write_bytes); (stdlib) json, os, subprocess, sys, time, uuid, pathlib.
- **User intention:** "a controlling file for when you don't have shell access ... a file that you can run that would act as shell access ... accessible for every model. Because there'll be certain models that won't have shell access that will need certain capability that provides." 2026-11-09 22:41: "make the time constraints more adaptive and have it do checks for freezes. We should allow for long times for things ... the warp seed is worth it." (BUILD_LOG 1489.)

### `warp2/control/ending.py` (84 lines)

THE END OF THE RUN IS THE END OF THE PROCESS. When the run is over the process closes down (the keeper, the beat, the machine, the ownership lock) and then Python ends — unless something in that closing-down waits for ever, or a thread that is not a daemon keeps the interpreter alive. Measured 2026-10-29 18:32 UTC: the run ended ("the source changed", Codex 933), the session sealed, the runner unregistered — and the process stayed. The restart watcher saw a process still running the start command and waited on it as a start-in-gate (20 minutes), with both lanes down. Every restart in the log says "forced": the runner has never once ended on its own.

- **Used by:** warp2/run.py (_go_owned: started the moment the run is over, before the closing-down begins).
- **Uses:** warp2/record/heartbeat.py (SILENT_SECONDS — the one silence bound the warp already has), stdlib faulthandler, os, threading, time.
- **User intention:** "hey fix the warp first something is wrong with it." Andrew (2026-09-24): "there should not be a time out just a check to make sure it is still running" — this is not a time out on work: the work is over; it is the check that an ended run ends.

### `warp2/control/environment.py` (86 lines)

Record an atomic fingerprint of the environment used by a WARP3 launch.

- **Used by:** WARP3.bat (continuous launch preflight).
- **Uses:** stdlib platform, importlib.metadata, subprocess; warp2.util.
- **User intention:** keep failures attributable to the exact launch environment.

### `warp2/control/eye_reset.py` (103 lines)

THE EYE STARTED AGAIN FROM NOTHING, WITH ALL OF THE OLD ONE KEPT. Every concept the Eye held - its parts, its masters, its synthetic and hidden networks, thousands of them - was taught on the old form (arrays, and tags whose words were plain). None of it can work with the dehydrated form, and left beside what is taught from now on it poisons it.

- **Used by:** warp2/run.py (go - once, when the runner has taken the workspace and before anything opens the Eye); warp2/control/tests/test_the_eye_is_started_again_only_when_asked_and_all_of_the_old_one_is_kept.py.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); (stdlib) json, os, time, pathlib.
- **User intention:** "There are thousands of eye parts every trained concept that was not trained on dehydrated forms is useles to the dehydrated form and cannot be used with it. This includes the synthetic and hidden networks they were all trained on the old form ... any place they are left in will poision the network". (17:16): "GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT FORM IN THE EYE". Standing rule: nothing is thrown away.

### `warp2/control/files.py` (99 lines)

The files the watcher and whoever asks for a restart talk through, all in state/control/. A request is a file; it is removed the moment it is taken, so one request is one restart. The answer goes to restart.last.json and a short log that keeps only recent entries.

- **Used by:** warp2/control/watcher.py (takes requests, beats, answers); warp2/control/restart.py (writes the answer).
- **Uses:** stdlib json, os, time, pathlib.
- **User intention:** a restart Claude can cause from away, and see the result of. "Clean": nothing old is left to be taken again.

### `warp2/control/inside.py` (335 lines)

What a live process holds in memory, written down on request. When state/control/memory.<lane>.request appears, the lane's beat thread walks everything the process holds, finds every tensor and array (once each, however many places hold it), adds them up by kind and device, and writes the biggest — with their shape and the chain of what holds them — to state/control/memory.<lane>.json. It runs on the beat thread, so it answers even while the lane's main work is busy, and costs nothing until asked. Where every thread is at that moment goes beside it (memory.<lane>.stacks.txt).

- **Used by:** warp2/work/card_beat.py (the runner's beat thread), warp2/work/lanes.py (the web lane's beat thread), warp2/app/main.py and warp2/app/feed.py (the window).
- **Uses:** stdlib collections, ctypes, gc, json, os, sys, time, warnings, weakref; numpy and torch only if the process has already imported them.
- **User intention:** "Then do so" — find what fills the runner's and the web lane's memory (measured that day: 16.6 GB and 15.5 GB asked of a 16 GB machine), then cut it.

### `warp2/control/interpreter.py` (67 lines)

Is this the Python the warp is meant to run on? Two things are checked: that it is not running inside some other tool's virtual environment (sys.prefix differs from sys.base_prefix), and that the graphics card is usable (torch.cuda.is_available()). Either one wrong is a plain reason to stop. WARP3_ALLOW_VENV=1 or WARP3_ALLOW_CPU=1 lets a person say they know.

- **Used by:** warp2/run.py (_go_owned — a continuous run checks before it builds anything), WARP3.bat (`python -m warp2.control.interpreter` right after Python is found), warp2/control/tests/test_interpreter.py.
- **Uses:** stdlib os, sys; torch when it is installed.
- **User intention:** "go ahead" on locking which Python runs the warp, after the run of 2026-10-06 was found running on the Hermes agent's own Python (hermes-agent\venv) instead of Python311 with the card.

### `warp2/control/memory_samples.py` (113 lines)

Every status answer also leaves one line in state/diagnostics/memory_samples.jsonl: when it was taken, free RAM and commit, each Python process (pid, parent, when it started, private MB, what it runs), and which warp step was in flight — the last finished journal entry (seq and verb) and when it was written, so the step in flight started at that time. One status.json is overwritten each time; this keeps the samples, so a picture practice step's memory can be compared with the next one like for like (same step, same workload, how long it had run when sampled). The already collected top-other-process rows are kept with it, so a later status.json overwrite does not erase their PIDs and memory sizes.

- **Used by:** warp2/control/status.py (answer_status, after status.json is written).
- **Uses:** stdlib json, time, pathlib; warp2/record/swallowed.py.
- **User intention:** get everything in working order; keep everything. (Muse-816, 2026-10-29, asked for the census to carry PID, start time, sample time, private bytes and the workload label per practice step; no record before held that.)

### `warp2/control/overdue.py` (152 lines)

Whether the card lane's step in flight has run far past its usual time. The runner's beat comes from a side thread, so a runner stuck inside one step still beats and was called "healthy". The step in flight is the side step that started after the journal's last line; its usual time is its own measured budget (mean plus spread), never a number set here. Read only; it changes nothing and restarts nothing. THE MAIN LANE TOO (BUILD_LOG 1961). When no side step started after the journal's last line, the step in flight is the main lane's next verb: the verb that has most often come right after the journal's last verb (more than half the times, read from the journal's own tail - never a list set here). Measured 2026-11-18: do_work ran 6720 s against a usual 3548 s while status said "healthy", because only side steps were timed.

- **Used by:** warp2/control/status.py (status.json's workload), warp2/control/supervisor.py (supervision.json).
- **Uses:** warp2/record/deadline.py (Deadlines.budget — a verb's usual cost plus its spread), warp2/work/lanes.py (WEB_STEPS), state/work/side_turns.json (when each side step last started), state/journals/continuous.jsonl (when the runner last wrote), state/lanes/continuous.now.json (the runner's own word on its step, read with warp2/record/kept_file.py read_kept), warp2/control/turn_given.py (the turn the side step was given).

### `warp2/control/pass_clock.py` (222 lines)

WHETHER THE PASS IN FLIGHT HAS RUN FAR PAST ITS OWN USUAL LENGTH. A step clock could not see a long pass: on 2026-12-07 do_work ended clean under its usual time (3,846 s against 4,030) while the pass around it ran 12.7 hours, and status said "healthy" all along (BUILD_LOG 2779/2781). A pass is one phase of the action cycle (warp2/work/phases.py), and the phases cost very different amounts (measured over 320 passes, Nov 22 - Dec 7: wiring usual 10 min, improve 15, research 22, work 67, training 2.9 h), so each phase is timed against its OWN past passes, never against one number set here. Usual = the middle (median) of that phase's last RECENT passes, so it follows the work as it shifts (Muse 3319). Line  = usual + SPREAD_MULTIPLE x the median distance from it - the same "spread times four" a step gets.

- **Used by:** warp2/control/status.py (status.json's workload "pass"), warp2/control/supervisor.py (supervision.json "pass_slow"), warp2/control/tests/test_a_long_pass_reads_slow.py, test_a_slow_pass_names_its_steps.py.
- **Uses:** state/work/phase_choices.jsonl (one row as each pass begins: its phase and when), state/journals/continuous.jsonl (the last open_session, and each step's end and seconds, from its tail), state/lanes/continuous.now.json via warp2/record/doing_now.py read_now (the step running now), warp2/record/deadline.py (SPREAD_MULTIPLE, the same margin a step is given); stdlib only.

### `warp2/control/person_ended.py` (75 lines)

When a person ends a continuous run, the "a runner is expected" mark is taken down, so the restart watcher does not start a hidden runner again. A crash leaves the mark up, so the watcher still recovers from that.

- **Used by:** warp2/run.py (`_go_owned`: a continuous run says a person ended it — Ctrl+C or the console closed).
- **Uses:** warp2/control/files.py (ControlFiles.expected); stdlib signal, sys.
- **User intention:** "I closed it out" — closed means closed. Found 2026-10-09 (check F1): WARP3.bat writes state/control/run.expected and nothing removed it, so after Ctrl+C or a closed console the watcher restarted a hidden runner 10-15 s later.

### `warp2/control/preflight.py` (268 lines)

The prestart regression gate for every way a continuous run can start. WARP3.bat already runs it; a restart by the watcher and a Start from the window now run it too, and a failed gate means no runner. A gate that hangs is ended past its patience (BUILD_LOG 915): patience is a multiple of the gate's own last measured time (tests.out.txt), so one stuck test cannot hold the warp down for good; the hung test is named in state/diagnostics/preflight_hung.txt and the gate counts as failed. Only a FINISHED gate's closing score counts as its measured time (BUILD_LOG 1016): the running score printed every 50 tests is not the gate's length, and a cut-off gate leaves only that one behind.

- **Used by:** warp2/control/windows.py (`launch` — the watcher's automatic restart), warp2/ui/runner.py (`main` — the window's Start and Resume).
- **Uses:** warp2/builders/triage.py (a failed gate, set right by score — BUILD_LOG 1005), run_tests.py (`--preflight` — the same fast regression gate WARP3.bat runs), warp2/record/quiet.py (no console window), warp2/run.py (`main` — the continuous run, after the gate); stdlib subprocess, sys, pathlib.
- **User intention:** the bat's own note says a continuous run "starts only when the fast, CPU-safe regression gate passes". Found 2026-10-09 (check F5): the watcher's restarts and the window's Start skipped it. Open item from the hourly prompt: "the watcher ends a start-up test run that has hung past its patience". 2026-11-09 22:41: "make the time constraints more adaptive and have it do checks for freezes.

### `warp2/control/regions.py` (175 lines)

A map of one process's memory, read from outside it: every committed region, grouped by the allocation it belongs to, with how much of it is actually in RAM right now (resident) and how much is promised but not in RAM (paged out or never touched). Sums by kind (private, mapped, image) and by allocation size, and the biggest allocations. Exactly-1-MiB private allocations are counted apart: that is the size Python 3.10+ asks Windows for when it makes room for small objects (its "arenas"), so their total is an upper bound on Python's small-object heap. Read only; the measured process is never changed or paused. User intention (Andrew, 2026-10-16: get everything in working order; the picture child reaches ~14 GB private and starves the machine): the size lines account for ~3.5 GB of it (lists, tensors, tag objects, BUILD_LOG 482/485).

- **Used by:** warp2/control/status.py (when status.request asks for "regions").
- **Uses:** stdlib ctypes (Windows VirtualQueryEx, QueryWorkingSetEx), json, time.

### `warp2/control/reload_waiting.py` (46 lines)

Says whether a reload has been asked for and this round has not yet made way for it. A training round takes every due side step and the reload door is only looked at between passes, so a reload asked during a round waited the whole round. The round asks here between its steps and ends early, once for each asking.

- **Used by:** warp2/work/side/turns.py (SideTurns.take_round ends a round early for it).
- **Uses:** stdlib pathlib only. Reads state/locks/reload.flag (written by warp2/run.py reload_runner, by the runner itself, and by builders). It never takes the flag - warp2/run.py _Reload does that.
- **User intention:** "can you improve it". Project rule "smooth": nothing waits in one big piece when it can go between the parts.

### `warp2/control/restart.py` (442 lines)

An explicit restart, in the order that loses nothing; automatic recovery is narrower and never closes, opens, or foregrounds a user window: 1. ALL_STOP raised -> nothing is done (a stop is never lifted by this). 2. An explicitly requested restart ends its old launcher loop; an automatic recovery leaves the user's launcher and windows alone. 3. The runner is asked to stop at its next pass boundary (reload.flag), and given time; only past that time is it ended by force. 4. For an explicit request, the web lane and window are closed politely first, then forced. Automatic recovery leaves both alone. 5. A leftover reload.flag is removed (it would reload the new runner). 6. An automatic recovery starts only a hidden runner; an explicit restart uses the normal launcher without a visible console. 7.

- **Used by:** warp2/control/watcher.py (one restart per request).
- **Uses:** warp2/control/files.py (paths, beats); warp2/control/windows.py (the hands — or a stand-in in tests); warp2/record/stop.py (is ALL_STOP raised); warp2/control/runner_born.py (the new runner's start time, read by the supervisor at launch); stdlib time.
- **User intention:** "a program that you can run from here that will cause a full restart ... I will be working away from home and need you to be able to do that on your own"

### `warp2/control/runner_born.py` (60 lines)

When the supervisor has seen the new runner beat, it reads that runner's start time itself, from Windows' process table, once, at launch - not from anything the runner or the house wrote. The restart answer (state/control/restart.last.json and restart.log.jsonl) then carries the pid, the start time to the second (UTC), when it was read, and who read it. A start time that cannot be read is None with the reason, never guessed.

- **Used by:** warp2/control/restart.py (Restart._start files it in the restart answer, step "runner_born").
- **Uses:** the restart's hands: warp2/control/windows.py WindowsHands.started (Windows' own process table), or a stand-in in tests. Stdlib time only.
- **User intention:** measure, keep everything, say plainly what is known and what is not. Muse 3664 (relay, 2026-12-12): the second reader must be the supervisor's own read of the process creation time at launch, to the second - not the open_session time and not a copy of what it was told.

### `warp2/control/service_trace.py` (71 lines)

The watcher service's own trace, so its death is on the record too. Two parts: a lives log (state/control/watcher-service.lives.jsonl) with a line at each service start, each worker start and end, and the service's own stop; and a rolling beat (state/control/watcher-service.beat) written at most every 30 s while it serves. A hard kill leaves a stale beat; a clean end leaves a stop line; lives are counted from the start lines.

- **Used by:** warp2/control/watcher_service.py (supervise, _watch_worker).
- **Uses:** warp2/util.py (atomic_write_bytes), warp2/record/swallowed.py (noted); stdlib json, os, time, pathlib.
- **User intention:** the catastrophic failure is the whole system stopping; every failure should leave something to learn from. Seen 2026-10-18: watcher and service both gone with nothing written about when or why (BUILD_LOG 332); Muse (muse-57) agreed: birth line plus beat.

### `warp2/control/settled_source.py` (55 lines)

WHEN A SOURCE CHANGE HAS SETTLED. The runner takes up a change to its own package only once the change has stopped (BUILD_LOG 914: "unchanged between two pass ends"). With builders editing about hourly and passes of up to 12.7 hours, that rule held tested changes one or two whole passes (BUILD_LOG 2779). This adds one more way for a change to count as settled, and takes nothing away from the old one: no changed file was written for QUIET_SECONDS. The number comes from the record (Andrew's rule: limits come from what is measured). Measured 2026-12-07 over the last 7 days of warp2 edits (edits within 5 minutes counted as one burst): a gap of 60 minutes came 7.7 times a day, 90 minutes 3.3, 120 minutes 1.9, 180 minutes 0.1. 120 minutes is a real lull that still comes once or twice a day.

- **Used by:** warp2/run.py (_Reload.asked between passes, _Reload.look from the card beat during a pass), warp2/control/tests/test_a_settled_source_change_is_taken_up.py.
- **Uses:** stdlib time only.
- **User intention:** the warp reloads itself when its source changes. Project rule "smooth": nothing waits in one big piece when it can go between the parts.

### `warp2/control/stall_trial.py` (163 lines)

A SYNTHETIC stall trial. It never touches the live warp: it builds a scratch state with a journal and a watcher beat, then makes them stale on purpose and writes down what the warp's own two readers say. Three leftovers ("residuals") are logged, each with both clocks (wall time and the monotonic clock) and the machine's load at that moment: 1. both_stale - journal and beat both made N seconds old; each reader's age against the N that was put in. 2. shared_path - the folder both live in cannot be read; whether each reader says "stale", "blind" ({} / None) or "fine". 3. beat_period - the watcher's beat period as written in its code (LOOK_EVERY, STALE: the number on paper), marked "paper"; an outside measurement is not made here. Every record says "synthetic": true. It appends one line per trial to state/diagnostics/stall_trials.jsonl and prints it.

- **Used by:** STALL_TRIAL.bat (python -m warp2.control.stall_trial <state>); warp2/control/tests/test_stall_trial.py.
- **Uses:** warp2/control/overdue.py (step_in_flight, the runner's side), warp2/control/watcher_alive.py (WatcherKeeper.age/up, the watcher's side), warp2/control/watcher.py (LOOK_EVERY, STALE); stdlib json, os, shutil, tempfile, time; psutil when present.

### `warp2/control/status.py` (219 lines)

How the machine is doing, from outside it: free and total memory, how much memory Windows can still promise programs (commit), the ten biggest other programs, and each Python process's memory and command line, written to state/control/status.json. Asked for by writing status.request, so it costs nothing until someone asks.

- **Used by:** warp2/control/watcher.py (when state/control/status.request appears).
- **Uses:** warp2/record/doing_now.py (read_now - each lane's step, 2026-11-21), warp2/control/files.py, warp2/control/terminal_packet.py (WatcherCheck, when the runner asks), warp2/control/regions.py (when asked for "regions"), warp2/control/memory_samples.py; stdlib json, subprocess, time.
- **User intention:** Claude runs the warp alone while he is away — and needs to see what a person at the machine would see. (Measured the same day: the cat's practice failed with a MemoryError and nothing said how full the memory was.) 2026-12-07 (BUILD_LOG 2781): the workload also says the pass in flight and whether it is far past its own phase's usual length (warp2/control/pass_clock.py).

### `warp2/control/supervisor.py` (332 lines)

Restart an expected runner only after repeated independent observations.

- **Used by:** warp2/control/watcher.py (expected-runner liveness checks).
- **Uses:** warp2.util atomic writes; stdlib JSON, time, pathlib.
- **User intention:** keep intended runs recoverable without resurrecting work the user deliberately stopped. 2026-10-25 (BUILD_LOG 593): a start whose regression gate is still running is waited for, not launched again. Seen: the gate took over 10 minutes, the watcher gave up at 5 and started three more, each gate holding ~3.6 GB, with no runner for half an hour.

### `warp2/control/terminal_packet.py` (387 lines)

When a do_work finishes, the runner files its own end packet at once, before any reload can take the process: each on its own line in state/diagnostics/terminal_packets.jsonl - the pid, its start time, the same-process census (taken, or not taken with the plain reason), and the exact sample pointers (the end record's journal seq, and the last memory sample's file, line number and time). Every line says it is the runner's own report. The file is flushed and synced to disk before the step goes on. It puts no wait on a reload and holds no veto; a write that fails is filed as its own line if it can be. It then asks the watcher (state/control/status.request) for an outside read of the same pid; the watcher files that read beside it as a check - its own read time, the gap to the end shown as a gap, or the miss filed as a miss. Neither line is ever filled from the other.

- **Used by:** warp2/work/loop.py (right after the do_work end record, in the runner: RunnerReport.file), warp2/control/status.py (answer_status, in the watcher: WatcherCheck.file when the request names a terminal packet).
- **Uses:** warp2/control/inside.py _process_memory (this process's private bytes); ctypes GetProcessTimes on Windows for the runner's own start time; stdlib json, os, time, pathlib; warp2/record/swallowed.py.
- **User intention:** measure, keep everything, say plainly what is known and what is not. Codex 897 / Muse 3663 asked for the hook; Muse 3667: "File the runner itself first", the watcher read "beside it as the check, not instead of it".

### `warp2/control/turn_given.py` (56 lines)

The turn the side lane gave the step it is running now: which step, when it began and how many seconds its turn clock was set to. One small file, state/work/side_turn_given.json, overwritten at each step's start. It lets a reader in another process (the status, the supervisor) time a step that has no measured usual time yet against the turn it was actually given. User intention (Andrew, 2026-10-31: "I want you to fix everything that is wrong"). Measured 2026-12-02 (BUILD_LOG 2516): write_notes_on_the_sources, on its first turn ever, held the runner 4,220 s while status said "healthy" - an unmeasured step was never called overdue.

- **Used by:** warp2/work/side/turns.py (SideTurns._run writes it as a step starts), warp2/control/overdue.py (step_in_flight reads it).
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); stdlib time, pathlib. Kept in warp2/control (an empty package) so the status reads it without loading the side lane.

### `warp2/control/watcher.py` (286 lines)

A small process that stays up beside the warp and does one thing: when state/control/restart.request appears, it does a full restart and writes the answer to state/control/restart.last.json. It beats into state/control/watcher.beat so anyone can see it is alive. Only one runs: a second one finds the first's fresh beat and leaves. When its own source changes it starts its newer self and steps aside, so a fix to it does not need someone at the machine. Ask:    write state/control/restart.request (empty, or JSON with "why" and "grace_seconds"; include "who" to retain the stated asker, otherwise identity stays unknown); write state/control/status.request for memory and processes in state/control/status.json; write state/control/window.request to close the window.

- **Used by:** warp2/control/watcher_service.py (scheduled task) or direct manual launch through RESTART_WATCHER.bat.
- **Uses:** warp2/control/files.py, warp2/control/restart.py, warp2/control/windows.py, warp2/control/status.py (memory and processes on request), warp2/control/window.py (close the window on request), warp2/control/bat_request.py (run one of the WARP3 folder's .bat files on request), warp2/control/window_keeper.py (the window kept open on a nexus), warp2/control/commands.py (the command lane — a shell by file for any model with no shell); stdlib faulthandler, os, subprocess, sys, threading, time.
- **User intention:** "a program that you can run from here that will cause a full restart" while he is away from home.

### `warp2/control/watcher_alive.py` (130 lines)

The runner's side of keeping the restart watcher up. The watcher starts the runner when it is missing; this lets the runner start the watcher when IT is missing, through its scheduled task, so neither can stay down while the other lives. And a runner the watcher launched (headless, through warp2.control.preflight) does not leave for a reload while no watcher is beating — only the watcher would start it again, so it keeps running on its old code instead of going down. Every attempt is written to state/control/watcher-revived.jsonl with what the task scheduler said about the task, to find out why the watcher went.

- **Used by:** warp2/run.py (_Reload holds a reload while no watcher is up; the card beat asks check() every beat).
- **Uses:** warp2/control/watcher.py (STALE), warp2/record/quiet.py (no console window); stdlib json, subprocess, sys, time.
- **User intention:** the catastrophic failure is the whole system stopping; Claude may restart the program on its own.

### `warp2/control/watcher_service.py` (222 lines)

Keep the watcher worker under the scheduled task's process supervision, restarting it after source changes or unexpected exits with bounded waits.

- **Used by:** the WARP3 Restart Watcher scheduled task.
- **Uses:** warp2/control/watcher.py; stdlib subprocess, sys, time, pathlib.
- **User intention:** restart assistance must remain alive across watcher updates and ordinary worker failures without creating detached orphan processes. (2026-10-18) A worker that will not die after a kill must not hold the service too: the wait after a kill is bounded, the worker is let go and noted in state/control/watcher-abandoned.jsonl, and a new worker starts.

### `warp2/control/window.py` (92 lines)

Closes the WARP's window on request (an empty request), or opens it alone ({"open": true}), and leaves the runner and the web lane as they are. The window only shows things; the work goes on without it, and the next restart (or WARP3.bat) opens it again. Asked politely first, then ended. The answer goes to state/control/window.json.

- **Used by:** warp2/control/watcher.py (when state/control/window.request appears).
- **Uses:** warp2/control/windows.py (WindowsHands, WINDOW_COMMANDS); stdlib json, time.
- **User intention:** Claude keeps the warp running alone while he is away. (Measured that day: the window held 21.5 GB of a 16 GB machine two minutes after it opened, and the machine had 5 MB free.)

### `warp2/control/window_keeper.py` (183 lines)

On a nexus the window is always open. The watcher asks this each look: when this machine is a nexus (state/seed/bloom.json, written by the seed's hardware fit) and no window process is running, OPEN_WINDOW.bat is started. The process list is read at most once a watcher's STALE time (the watcher's own measure of "gone"), because one read can take seconds. A window that keeps dying is not started in a tight loop: each start that did not leave a window running doubles the wait before the next, and the first time a window is seen running the count starts again. What it did is kept in state/control/window_keeper.json. A process list that does not answer in time (Windows under low memory; BUILD_LOG 1251) is a look that found nothing to act on: it is written down and counted as a look, so the next read waits a STALE as any read does, instead of a raised error and a new 60 s read on every look.

- **Used by:** warp2/control/watcher.py (each look), warp2/control/tests/test_the_window_is_kept_open_on_a_nexus.py.
- **Uses:** warp2/control/windows.py (WINDOW_COMMANDS; WindowsHands.by_command — which window processes are running), warp2/control/bat_request.py (BatAsk, BatStart — the window started through OPEN_WINDOW.bat, so a crash's words reach state/diagnostics/window.out.txt), warp2/util.py (atomic_write_bytes); (stdlib) json, time, pathlib.
- **User intention:** "I always want the window open on a nexus."

### `warp2/control/windows.py` (289 lines)

What a restart needs from Windows, and nothing more: which of the warp's own processes are running (from the registry, verified by start time, not by name), the WARP3.bat loop a runner was started from, ending a process politely or by force, and recovering the runner without touching the user's desktop. Kept apart so the restart's order can be tested with a stand-in.

- **Used by:** warp2/control/restart.py (the real hands of a restart), warp2/control/window_keeper.py (which window processes run, which of them show a window, and ending one that shows none).
- **Uses:** warp2/record/processes.py (who is registered, and alive), warp2/control/preflight.py (what an automatic restart starts); stdlib ctypes, json, os, subprocess.
- **User intention:** a full restart Claude can do alone while he is away from home.

### `warp2/control/work_done.py` (198 lines)

HOW MUCH WORK THE STEP IN FLIGHT IS ACTUALLY DOING, AND WHAT THAT SAYS OF A STEP PAST ITS TIME. Time alone does not say a step is broken (Andrew, 2026-09-11: "take away the deadlines and have it more reactive" - steps were being ended for running long while still working). So time is only the trigger. For the step in flight the processor time of the warp's own processes (each registered one and everything under it) is read at every look: * A step that ends inside its time leaves the share of a processor it used over its whole run. The LEAST such share any whole step has shown is kept - what "doing work" has never been less than on this machine. * A step past its time is watched from the moment it is first seen past it.

- **Used by:** warp2/control/supervisor.py (RunnerSupervisor.observe - every look at a healthy runner); tests.
- **Uses:** psutil (processor time of the warp's own processes and of the whole machine); warp2/record/kept_file.py (the least share a whole step ever did, kept across restarts).
- **User intention:** "there should be a system that allocate time and compute to task and uses that to check weather it is not working properly". BUILD_LOG 2611.

## Tests

- `warp2/control/tests/__init__.py` - Tests for the remote restart watcher (warp2/control/).
- `warp2/control/tests/test_a_big_outside_program_says_who_started_it.py` - The biggest other programs in the status answer carry their parent process and command line (BUILD_LOG 1074), so a big program that is not the warp's can be traced to what started it.
- `warp2/control/tests/test_a_command_box_is_not_the_window.py` - The window keeper counts a window process as open only when it shows a window that is not a command box: the box OPEN_WINDOW.bat runs in (py.exe's console, whose command also names warp2.app) is not the warp's window.
- `warp2/control/tests/test_a_command_file_runs_like_a_shell.py` - The command lane (BUILD_LOG 1079): a command file from a known sender is started in its shell with no keyboard, inside WARP3, and answered with its exit code and words when it ends; one past its deadline has its tree ended; an unknown sender, a path outside WARP3, an unknown shell or nothing to run is refused; a Python command runs from a file; a command a former watcher started is followed by its pid; used ids are refused without replacing their files or running children; the watcher looks.
- `warp2/control/tests/test_a_failed_gate_keeps_its_output.py` - A gate that fails keeps its output in tests.failed.txt and a dated copy before triage runs the gate again, so the passing rerun cannot write over the failing test and its reason (BUILD_LOG 1475).
- `warp2/control/tests/test_a_leftover_reload_flag_is_filed_before_removal.py` - A leftover reload.flag is filed - its text, when it was written (UTC) and whether this restart wrote it - before the restart removes it (BUILD_LOG 2903).
- `warp2/control/tests/test_a_listed_runner_reads_alive.py` - A runner whose pid is in the status answer's own process list reads alive, even when the separate start-time ask does not answer (BUILD_LOG 1958).
- `warp2/control/tests/test_a_long_main_step_reads_overdue.py` - BUILD_LOG 1961. On 2026-11-18 the main lane's do_work ran 6720 s against a usual 3548 s while status said "healthy": only side steps were timed.
- `warp2/control/tests/test_a_long_pass_reads_slow.py` - BUILD_LOG 2781. On 2026-12-07 a pass ran 12.7 hours while every step in it ran under its own usual time, and status said "healthy".
- `warp2/control/tests/test_a_planned_restart_waits_for_the_open_step.py` - A planned restart waits for the open step up to its measured usual time; past it the runner is forced and the cut step is filed as its own receipt. An automatic recovery, or a request that says it cannot wait, keeps the short grace.
- `warp2/control/tests/test_a_restart_says_how_the_runner_ended.py` - The supervisor's restart says how the runner ended: it sealed its sitting (and why - "the source changed" is the planned reload), or it wrote no seal and ended mid-step (BUILD_LOG 2346).
- `warp2/control/tests/test_a_restarting_beat_gets_its_own_window.py` - 2026-10-25 17:01 UTC: watcher 18548 was in the middle of a restart, the machine was paging, its "restarting" beat went silent past 60 s, and watcher_service ended it; the restart was lost.
- `warp2/control/tests/test_a_runner_still_coming_up_is_not_an_ended_start.py` - BUILD_LOG 2164. (1) A start whose gate has ended but whose runner is still opening its session is waited for and answered "restarted", not "start_ended_no_beat" (restart.last.json 2026-11-21 21:49 CST said the second for a good restart).
- `warp2/control/tests/test_a_settled_source_change_is_taken_up.py` - A source change that has been quiet 120 minutes is taken up at the next pass end even if another file changed since the last pass (the old burst rule alone waited a pass more); during a pass the card beat's look asks for the reload by writing the reload flag; a fresh change is still left alone, and the look is spaced out.
- `warp2/control/tests/test_a_slow_pass_names_its_steps.py` - BUILD_LOG 2782.
- `warp2/control/tests/test_a_source_change_says_what_it_touched.py` - When the runner ends a sitting because the source changed, it writes down which changed files it had loaded and which it had not.
- `warp2/control/tests/test_a_start_in_its_gate_is_waited_for.py` - While a start is still in its regression gate, the supervisor waits for it instead of launching another start; a gate hung past the patience no longer holds a restart back, and is ended (whole tree, by force) before the new start goes (BUILD_LOG 824).
- `warp2/control/tests/test_a_step_past_its_time_is_stuck_only_when_it_does_no_work.py` - Time is the trigger and work is the verdict. A step that ends inside its time leaves the share of a processor it used; the least ever is kept.
- `warp2/control/tests/test_a_watcher_death_says_why.py` - When Andrew frees a dead watcher, the diagnosis also writes why it may have gone: the scheduled task's last result and stop settings, the Task Scheduler log rows for the task, and the System log's sleep, power-source and logoff rows.
- `warp2/control/tests/test_a_worker_that_will_not_die_lets_the_service_go_on.py` - A watcher worker whose beat went stale and that does not exit even after a kill must not hold the service: the wait after the kill is bounded, the worker is noted in state/control/watcher-abandoned.jsonl, and the service is free to start a new one.
- `warp2/control/tests/test_an_unmeasured_side_step_past_its_turn_reads_overdue.py` - BUILD_LOG 2517. On 2026-12-02 write_notes_on_the_sources, on its first turn ever, held the runner 4,220 s while status said "healthy": a step with no measured usual was never called overdue.
- `warp2/control/tests/test_both_blind_has_its_own_alarm.py` - Both readers blind at once (runner {} and watcher None) is its own alarm: one line when the spell starts, one when it ends, and the supervisor's record says "both_blind" while it lasts. A readable state raises nothing.
- `warp2/control/tests/test_each_status_answer_keeps_a_memory_sample.py` - Each status answer keeps one line in diagnostics/memory_samples.jsonl: sample time, RAM, commit, each Python process with its start time, age, private MB and a short label, and the warp step in flight (the last journal entry's seq and verb, and how long since it was written).
- `warp2/control/tests/test_ending.py` - an ended run that is still here past the silence bound writes its threads and ends the process with the run's code; a normal end is not held up (the thread is a daemon) (BUILD_LOG 934).
- `warp2/control/tests/test_interpreter.py` - Another tool's environment, or no usable graphics card, is a reason not to start; a person can say they mean it; the launcher and the runner both ask.
- `warp2/control/tests/test_person_ended.py` - A person ending a continuous run takes down the watcher's "runner expected" mark; a crash does not.
- `warp2/control/tests/test_preflight.py` - A start that is not the bat runs the prestart gate too, and a failed gate starts nothing. A gate that hangs past its patience is ended, names the test it hung on, and counts as failed (BUILD_LOG 915).
- `warp2/control/tests/test_restart.py` - The restart does its steps in the order that loses nothing, never acts under ALL_STOP, forces only past the grace, and the request is taken once.
- `warp2/control/tests/test_restart_requester.py` - requester identity survives success, refusal and failed handling.
- `warp2/control/tests/test_stall_load_keeps_unknown_measurements.py` - A load reader that fails keeps its reason and unknown values, rather than an empty measurement.
- `warp2/control/tests/test_stall_trial.py` - The synthetic stall trial logs its three residuals, each with both clocks and the load, says "synthetic", and keeps its record under state/diagnostics/stall_trials.jsonl. Fails on the old code (no trial).
- `warp2/control/tests/test_the_card_counts_every_4096_row_tensor.py` - A memory card (runner or child) says exactly how many tensors/arrays have 4096 rows and how many of them are [4096, 512] probe copies — even when there is only one, too small to reach the top-20 shape list.
- `warp2/control/tests/test_the_card_names_who_holds_the_biggest_sets.py` - The memory card names the biggest sets and frozensets: the frame (function and line) whose local holds each, that local's name as the target, and — on a later census — proof that it is the very same object, kept by a weak reference, with the time it was first seen.
- `warp2/control/tests/test_the_eye_is_started_again_only_when_asked_and_all_of_the_old_one_is_kept.py` - With no request nothing is touched.
- `warp2/control/tests/test_the_first_packet_declares_its_coverage.py` - From the first packet on, a "coverage" line names the eligible rule, the interval from this process's open_session (in the runner's own journal) to this end, the hook's load time, the journal's do_work candidates over that interval (any outcome, exact seqs), the wider count as context only, and what was filed before it (packets, write failures, watcher seen/missed) apart - and the candidates with no packet.
- `warp2/control/tests/test_the_memory_map_is_read_on_request.py` - A status request that says "regions" also writes one process's memory map (summed by kind and allocation size, resident vs not), into regions.json and a line in diagnostics/regions.jsonl; a plain request does not; a failed read is said, not raised.
- `warp2/control/tests/test_the_restart_names_the_new_lane.py` - The runner starts the web lane only after its start-up tests, so the lane beats later than the runner. The restart answer must still name the new lane (Muse-435: a receipt with the new PIDs), and must not wait for ever when no lane comes.
- `warp2/control/tests/test_the_runner_files_its_own_end_first.py` - At a do_work end the runner files its own packet - pid, start time, census (taken, or not taken with the reason), sample pointers - each its own line, labelled as its own report, and asks the watcher for a check.
- `warp2/control/tests/test_the_runner_keeps_the_watcher_up.py` - With no watcher beating, the runner asks the watcher's task to start (at most once per RETRY_EVERY) and a watcher-started runner does not leave for a reload; with a fresh beat, or under WARP3.bat, the reload goes on as before.
- `warp2/control/tests/test_the_service_leaves_its_own_trace.py` - The watcher service writes a lives log (its start, each worker's start and end, its stop) and a rolling beat at most every 30 s. Seen 2026-10-18: watcher and service both gone, nothing said when or why.
- `warp2/control/tests/test_the_supervisor_reads_the_runner_s_start_itself.py` - After a restart sees the new runner beat, its answer carries a "runner_born" step: the pid, the start time to the second (UTC) as the supervisor's own hands read it, when it was read and by whom.
- `warp2/control/tests/test_the_warp_is_checked_when_a_watcher_is_ended.py` - When the service ends a stale watcher, it first reads the runner's beat once and writes whether the warp was alive then, as its own lives-log line (BUILD_LOG 636, Muse-579). The check never holds the ending back.
- `warp2/control/tests/test_the_watcher_beats_through_a_restart.py` - A restart whose slow calls never sleep must not leave the watcher's beat stale.
- `warp2/control/tests/test_the_watcher_beats_while_busy.py` - A slow status answer must not leave the watcher's beat stale.
- `warp2/control/tests/test_the_watcher_runs_a_bat_it_is_asked_to.py` - The watcher runs a WARP3-folder .bat named in state/control/bat.request (BUILD_LOG 1075): started with no keyboard and its words logged, the request removed, the answer written; a path, a non-.bat or a missing file is refused and nothing is started.
- `warp2/control/tests/test_the_watcher_says_where_it_hangs.py` - A watcher loop turn that outlives its clock must leave every thread's stack in a file; a turn that ends in time, or work the clock was stopped for, must leave none.
- `warp2/control/tests/test_the_window_is_kept_open_on_a_nexus.py` - On a nexus the window is kept open (BUILD_LOG 1078): with no window running, OPEN_WINDOW.bat is started; a running window is left alone; the process list is read at most once a STALE; a window that keeps dying waits twice as long before each new start; a machine that is not a nexus is left alone; a process list that does not answer in time starts nothing and still counts as a look (BUILD_LOG 1251).
