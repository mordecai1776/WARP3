# `warp2/ui`

11 files of code (7,050 lines), 9 test files (2,149 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/ui/__init__.py` (23 lines)

Package entrypoint for UI and observer cockpit.

- **Used by:** warp2/run.py, callers.
- **Uses:** warp2.ui.snapshot, warp2.ui.observer.
- **User intention:** Headless snapshot is always importable; GUI cockpit launches on desktop.

### `warp2/ui/environment.py` (321 lines)

Global vs. User Environment Management, Adaptive Salience Threat Engine, and Operator Persona Profile Persistence.

- **Used by:** warp2/ui/observer.py, tests.
- **Uses:** json, pathlib, typing; warp2/ui/micro_systems.py (which tool answers which situation).
- **User intention:** "What everyone should see should be the mean but what I see should be adjusted to what I need to complete what I need to do. Same as the warp models... It is a matter of data overload we need to keep it a min for everyone and on that note it should be adaptive. Systems should show more importance when things are wrong and that should show in the gui."

### `warp2/ui/make_tab.py` (129 lines)

The make cycle, live: every job with where it stands, and for the one picked, every node — its level, what it is, its step, its try and rung, each maker's score, the checks it carries, why it waits — and what is known for it (the narrowed view it was given). Read only, like the rest of the cockpit; it reads the job files only when they have changed.

- **Used by:** warp2/ui/observer.py (the cockpit's "Make Cycle" tab).
- **Uses:** warp2/make/{book,lessons}.py (read only), warp2/ui/theme.py; stdlib tkinter.
- **User intention:** "Previous data will be available to the model through the cockpit interface to the kg that is narrowed for the set task." Tests and everything else "should show visual cues".

### `warp2/ui/micro_systems.py` (254 lines)

Modular Situational Micro-Systems Registry and Dockable Tools.

- **Used by:** warp2/ui/observer.py, tests.
- **Uses:** ast, json, pathlib, tkinter, typing.
- **User intention:** "there are thousands of other small systems that can be helpfull for a person or a situation... it should be adaptive."

### `warp2/ui/observer.py` (4,168 lines)

Standalone Read-Only Observer GUI Cockpit — the human control window over WARP3. Renders real-time model progress, action trajectory, work ledger, and features an emergency ALL_STOP halt button and auto-refreshing dashboard.

- **Used by:** Andrew, launchers (`python -m warp2.ui.observer`, `WARP3.bat`), CLI (`python -m warp2.run cockpit`).
- **Uses:** (stdlib) tkinter, ttk, pathlib, time, sys; warp2.ui.snapshot, warp2.ui.theme, warp2.record.stop, warp2.record.all_stop (the emergency stop: flag, then kill), warp2.ui.make_tab (the Make Cycle tab), warp2.ui.webs_tab (the Webs tab).
- **User intention:** "One launcher, one stop, one monitor. The standalone own-window observer... The GUI never writes state except for the emergency stop."

### `warp2/ui/restarts.py` (101 lines)

What the runner does when the loop dies: how long it waits before it starts it again, a line in state/diagnostics/runner_exits.jsonl saying how it ended, and a plain sentence in the Action Centre.

- **Used by:** warp2/ui/runner.py (main — after every runner exit that was not a clean reload).
- **Uses:** warp2/settings.py (fraction), warp2/util.py (now_iso), warp2/ask/thread.py (telling Andrew).
- **User intention:** "fix why it didnt restart itself." The runner only restarted on exit code 3, the clean reload. The loop died inside `train_chat` at 05:22 and the runner took the crash's exit code as a reason to stop for good.

### `warp2/ui/runner.py` (122 lines)

Starts the real runner and keeps it running: a clean reload (exit 3) restarts it at once, and a crash (any other non-zero exit) restarts it after a pause that grows only while the crash keeps coming back quickly. Exit 0 is an ending on purpose and ends this too, as before.

- **Used by:** warp2/ask/window.py and warp2/ui/observer.py (the Action Centre and cockpit Run/Resume controls call `start`).
- **Uses:** subprocess, pathlib; warp2/record/stop.py (Halt, runtime_dir), warp2/record/locks.py (Lock, Held), warp2/record/bytecode.py (honest_cache), warp2/ui/restarts.py (CrashPause, ExitNote), warp2/control/preflight.py (the prestart gate), warp2/ask/thread.py.
- **User intention:** The GUI controls must be wired to the working system. 2026-09-23: "fix why it didnt restart itself." It stopped for good on any exit code but 3, so one crash inside `train_chat` left the warp down.

### `warp2/ui/snapshot.py` (1,488 lines)

Headless state gatherer for the dashboard and cockpit. Collects a complete, read-only view of WARP3's standing without requiring tkinter or GUI libraries. The whole-table counts (facts per relation, facts per web, every fact ever) and the lens boards are read again only as often as their own measured cost allows (SavePace: about a tenth of the time), not every 25 s. Each part of the reading can be read on its own (read_part) and the whole put together from parts read now and parts kept from before (compose), so the window shows each part as soon as it is read (BUILD_LOG 1644c).

- **Used by:** warp2/ui/observer.py, warp2/app/feed.py (each part of the reading on its own - PARTS, read_part, compose; BUILD_LOG 1644c), callers.
- **Uses:** warp2.record.stop, warp2.util, warp2/store/store.py (`store_home` — the one definition of where the store lives; its view's weight() - every fact counted on the numbers, BUILD_LOG 1655c), warp2/progress/gather.py (is it improving, is it healthy).
- **User intention:** The data gatherer stands alone so scripts and tests can inspect system state cleanly on headless hosts. 2026-11-09 16:19: "look for more things to make the warp run leaner" (BUILD_LOG 1480). Measured that day on 7 million facts: the three whole- table counts took 220 s of each window reading (128 s, 75 s, 16 s) and the lens boards 8 s, and the window read again every few minutes.

### `warp2/ui/theme.py` (230 lines)

The cockpit visual theme, colour palette, role naming, and surface titles.

- **Used by:** warp2/ui/observer.py, callers.
- **Uses:** nothing.
- **User intention:** Keep the underlying architecture clean and provide honest, named roles and clear visual feedback for the human operator.

### `warp2/ui/web_counts.py` (91 lines)

What each overarching web actually holds, counted from the facts that are in it — and how much of it arrived in the last day, from when each fact was recorded. * OF_WEB — which web each relation belongs to. A relation belongs to exactly ONE web, so the counts add up to the whole and a share is a share of something real. * read(store) — a row per web: how many live facts it holds, its share of all live facts, how many were recorded in the last day, what that is as a rate against what it held before that day, and the anchors it really has (none means none). Nothing here is invented. A web with no facts reads zero, and a rate that cannot be worked out reads None, which the cockpit shows as "not measured" rather than as a number.

- **Used by:** warp2/ui/snapshot.py (ObserverSnapshot._read_kg).
- **Uses:** warp2/store/web_membership.py (which web a fact is in), warp2/store/store.py (the fact view, read only); warp2/ui/theme.py (titles, icons, descriptions); (stdlib) datetime.
- **User intention:** "we need to make sure all of it is real and correct" — after the cockpit was found showing fixed growth percentages, counts made from multipliers, a floor that replaced an empty web with total facts over 35, and invented anchor names.

### `warp2/ui/webs_tab.py` (123 lines)

The cockpit's view of the connection KG: every web by kind with its size, how much it helps and how much of that came from given and from done; the picked web's members with their strength and proof; the learned settings; and what has gone up to the oracle. Repainted only when the webs' database changed.

- **Used by:** warp2/ui/observer.py (the Webs tab).
- **Uses:** tkinter/ttk, warp2/ui/theme.py, warp2/webs/home.py (db, read only), warp2/webs/settings.py (best), warp2/webs/arbiter.py (up_for_oracle), warp2/tags/types.py (the tag types, read).
- **User intention:** runs show visual cues — see the webs assemble.

## Tests

- `warp2/ui/tests/test_environment.py` - Verification suite for Global vs. User environments, adaptive salience escalation, threat detection, and situational micro-systems.
- `warp2/ui/tests/test_kg_tab.py` - Verification suite for the Knowledge Graph Cockpit Tab, visual palette, snapshot KG extraction, and interactive canvas layout.
- `warp2/ui/tests/test_problem_web_ui.py` - Tests for the Problem Web Tab in the Observer Desktop GUI Cockpit.
- `warp2/ui/tests/test_restarts.py` - The GUI runner starts the loop again after a crash, waits longer only while the crash keeps coming back quickly, ends on exit 0 as before, and never lets a pause delay ALL_STOP.
- `warp2/ui/tests/test_snapshot_shows_blocks_small.py` - The window is shown a training block without its concept-space map and pair table; everything else in the node, and nodes without them, are passed through unchanged.
- `warp2/ui/tests/test_system_map_flowchart.py` - Unit tests for the RAPTOR-Style Visual Flowchart System Map in the Observer Cockpit.
- `warp2/ui/tests/test_the_whole_table_counts_are_paced_by_their_cost.py` - The knowledge graph's whole-table counts (facts per relation and every fact) are read again only when their own measured cost says it is time, not every 25 s.
- `warp2/ui/tests/test_ui.py` - Verification suite for the GUI cockpit, theme mappings, and headless snapshot.
- `warp2/ui/tests/test_web_counts.py` - #123 — what each overarching web holds is counted, not invented: every relation belongs to exactly one web, an empty web reads zero instead of a floor, the shares add up to a hundred, and a web with nothing before the day has no growth rate rather than a made-up one.
