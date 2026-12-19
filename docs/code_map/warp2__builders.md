# `warp2/builders`

14 files of code (1,765 lines), 8 test files (825 lines). Made by `bench/code_map.py` from each file's own header.

> The builders that change WARP3: their scores from the record, and the ability their scores give them.

## Code

### `warp2/builders/__init__.py` (17 lines)

The builders that change WARP3 — Codex, Antigravity, Grok, Muse, the hourly Claude run, Claude — scored by what the record says of their changes, and given ability by their score: the gate proves a low-scoring builder's changes first and sets them aside when the start fails.

- **Used by:** warp2/control/preflight.py, warp2/integrity/source_watch.py.
- **Uses:** (nothing — a package marker).
- **User intention:** "We need to start giving scores for the hourly models that make changes and reduce ability based of of said scores." BUILD_LOG 1005.

### `warp2/builders/ability.py` (42 lines)

What a builder's score lets it do, as a gradient and never a band: the share of its changes the gate proves first is (1 - score) / 2 — a builder at 1 is taken on its word, one at -1 has every change proven before the tree takes it — and when the start fails, the changes set aside first are the lowest-scoring builder's. Nothing is forbidden; a builder earns its way back by entries that hold.

- **Used by:** warp2/builders/triage.py, warp2/builders/tests/.
- **Uses:** (nothing but the scores handed in).
- **User intention:** "reduce ability based of of said scores"; (2026-09-25) "the models must be able to improve ALL parts of the warp itself ... they just have to prove the new parts in a project first"; (2026-09-23) "the parts/size system should be smooth (gradient, not a hard switch)". BUILD_LOG 1005.

### `warp2/builders/brief.py` (81 lines)

WHAT ONE WORKER IS ANSWERING FOR, IN WORDS IT CAN BE HANDED. An owner is no use as a line in a file: the workers here are given their work as text (design/RULES_FOR_EVERY_WORKER.md has a section headed "Paste into every hourly worker's prompt"). This writes that text for one worker: the parts it answers for, what each part's own package header says it is there for - in the words whoever built it wrote, never reworded - and the two things keeping a part means, from Andrew's own sentence: that its pieces are the best that can be there, and that they still do what their notes say they are there for. A part whose package states no intention is said to state none. That is worth seeing: a part nobody ever said the purpose of cannot be kept to its purpose, and the first job in it is to ask Andrew what it is for.

- **Used by:** warp2/builders/tests/; (next) the turn step that hands each worker its standing brief.
- **Uses:** warp2/builders/owners.py (who answers for which part), warp2/builders/notes.py (header_of - a part's own stated intention), stdlib pathlib.
- **User intention:** "when we build that model makes sure the parts of that part it is looking into is the best that can be there and follows the intentions of why it is there."

### `warp2/builders/by_area.py` (125 lines)

THE SAME SCORE, PART BY PART. warp2/builders already scores each builder over the WHOLE tree (scores.py) and turns that into what it is allowed to do (ability.py). This reads the very same entries and the very same marks and keeps them by the PART of the tree each entry names, so a question like "who should answer for the GUI" has an answer from the record instead of from reputation. A part is the first two steps of a path (warp2/house, projects/behemoth_eye, design/tests) - the shape the tree itself has. An entry that names files in three parts counts once in each of the three: it did work in all of them. `whole()` therefore does not add up to scores.py's own count, and says so.

- **Used by:** warp2/builders/tests/; (next) whoever gives an area to a worker.
- **Uses:** warp2/builders/entries.py (LogEntries, worker_of), warp2/builders/marks.py (Marks), warp2/builders/scores.py (Score.of - the same score, so one part is read the same way as the whole tree); stdlib collections, pathlib.
- **User intention:** "we need to have all of you work on everything and see what you are all best at and segregate models to continuous task such as one for the gui one for model research and one for another part and so on."

### `warp2/builders/entries.py` (171 lines)

The build log read as what it is: one entry per build, each with its number, its author (the name in brackets at the end of its heading; "Claude" when the heading names none, as the early entries were all Claude's), its date, the files it names, and the time its body says it was written. The record of who changed what, as the builders themselves wrote it. THE HEADING IS READ IN EVERY SHAPE THE BUILDERS ACTUALLY WRITE IT (2026-12-18). Measured: of 2,763 numbered headings the reader saw 2,705 and missed 49 - among them EVERY entry from 3017 to 3064, because those are written "## 3044 - a title (2026-12-18, Claude session)": a number with no dot after it, a dash instead, and the author inside the brackets beside the date.

- **Used by:** warp2/builders/marks.py, warp2/builders/scores.py, warp2/builders/triage.py, warp2/builders/tests/.
- **Uses:** docs/BUILD_LOG.md (read); (stdlib) re, datetime, pathlib.
- **User intention:** "giving scores for the hourly models that make changes". BUILD_LOG 1005.

### `warp2/builders/faults.py` (186 lines)

The faults every worker keeps making, found by reading the code (design/plans/AUDIT_2026-11-07.md): except_default   - an error caught and a default returned or assigned in its place, with nothing said shape_default    - a wrong shape or a missing measure quietly replaced by a number ("x if isinstance(..) else 0", '.get("loss", 0.0)') set_number       - a cap or count standing in for a measurement (MOST_X = 8, [:50], range(100), limit=500) kept_file        - a kept JSON file read with json.loads(read_text) or written with write_text(json.dumps) instead of warp2/record/kept_file.py (only a missing file is a fresh start; writes whole) A fault is counted by file and kind.

- **Used by:** design/tests/test_no_new_faults.py (every worker's CHECK_FIXES run and the start gate), warp2/improve/proof.py (a candidate file with more faults than the live one is not proven), `python -m warp2.builders.faults` (the report; --rebase writes the baseline).
- **Uses:** design/plans/faults_baseline.json (the faults known on 2026-11-07, by file and kind); (stdlib) ast, json, pathlib, re, sys.
- **User intention:** "make sure there's no more bullshit ... like that in there"; 2026-11-07 04:01: "set the automation for Claude to look for errors like these and other common errors that are being made within the construction of the warp ... make sure that all of the automations follow that."

### `warp2/builders/keeping.py` (89 lines)

WHAT KEEPING A PART MEANS, PART ONE: THE HEADERS STILL TELL THE TRUTH. Andrew's standing rule for every file: "Each file will also have a header that will have all files that are using said file and what files it uses." warp2/integrity/discipline.py has always checked that the header FIELDS are there; nothing checked whether what they say is still true. A header that no longer matches the code is worse than a missing one, because it is read and believed. This reads one part of the tree and says which of its files import something their own header does not name, so the worker that answers for that part can see its own work (warp2/builders/owners.py). Only the imports at the TOP of a file are counted - what it needs before it can be loaded - because the warp imports inside functions on purpose to keep its load small, and no header has ever listed those.

- **Used by:** warp2/builders/tests/; (next) the turn step that hands each owner the state of its own part.
- **Uses:** warp2/integrity/discipline.py (uses_problems - the one copy of the per-file rules), warp2/builders/by_area.py (area_of - what part a file belongs to); stdlib pathlib.
- **User intention:** "when we build that model makes sure the parts of that part it is looking into is the best that can be there and follows the intentions of why it is there." (Project standard): "Each file will also have a header that will have all files that are using said file and what files it uses."

### `warp2/builders/last_good.py` (64 lines)

A copy of each watched source file as it was the last time the gate let the warp start — the tree that is known to run. One copy per file, under state/builders/last_good/<path>, refreshed for the files that changed at every good start; bounded by the tree's own size. When a start fails, a set-aside change is put back to this.

- **Used by:** warp2/integrity/source_watch.py (kept after every start the gate let through), warp2/builders/triage.py (restored when a start fails), warp2/builders/tests/.
- **Uses:** warp2/util.py (atomic_write_bytes); (stdlib) pathlib, shutil.
- **User intention:** "proven changes are swapped in at restart, never under a running warp"; (2026-10-31) "reduce ability based of of said scores". BUILD_LOG 1005.

### `warp2/builders/marks.py` (158 lines)

What the record says against a builder's entries — marks, each a thing that can be read off the record, never an opinion: * UNDONE — a later entry says this build was reverted, taken out or found not to be Andrew's; * FALSE HEALTH — the entry says the machine was healthy or advancing at a time when, by the receipts, a step had been open longer than it had ever taken to finish (state/deadlines.json `max`) with nothing out — motion reported as progress; * UNLOGGED — source changed with no entry naming it (recorded by the source watch as it finds it; the builder is "unknown").

- **Used by:** warp2/builders/scores.py, warp2/builders/tests/.
- **Uses:** warp2/builders/entries.py; state/receipts/receipts.jsonl and state/deadlines.json (read); (stdlib) json, re, datetime.
- **User intention:** "giving scores for the hourly models that make changes and reduce ability based of of said scores". Measured 2026-10-30: ten hourly entries called a seven-hour step with no result "continuous Eye pipeline execution" and "sustained supervisor health". BUILD_LOG 1005.

### `warp2/builders/notes.py` (209 lines)

WHETHER EVERY PART OF THE CODE SAYS WHY IT IS THERE. Every .py file the tree holds (tests and projects too - all of it goes to GitHub) is read and three things are counted, by file: header      - a field of the file's header that is not there: Pathway, Used by, Uses, Description, User intention (one for each field missing; all five when the file has no header at all) part        - a class or function with no note: no docstring, no comment on the line above it (above its decorators when it has them) and no comment as its first line unreadable  - a file Python cannot read at all, so its parts cannot be checked The baseline holds what was missing on the day this was written. A file may never have MORE missing than its baseline, and a file not in the baseline may have none - so nothing new goes out without its notes. A note written into an old file lowers its count; --rebase records that.

- **Used by:** design/tests/test_every_new_part_has_a_note.py (every worker's CHECK_FIXES run), `python -m warp2.builders.notes` (the report; --rebase writes the baseline).
- **Uses:** design/plans/notes_baseline.json (what was missing on 2026-12-04, by file and kind), warp2/record/kept_file.py (the baseline read and written whole); (stdlib) ast, pathlib, sys.
- **User intention:** "Intention notes of what a part of the code is meant to do and why it is there in reference to the code as a whole will be on every part of the code ... Each file will also have a header". (2026-12-04 22:32): "We need to make sure every part on GitHub has a not for reason and the code is commented."

### `warp2/builders/open_work.py` (162 lines)

EVERY THING NOT DONE, IN ONE FILE ANY BUILDER CAN READ. The build log says what is not done inside each entry ("Not yet:", "NOT FIXED:", "Still open", "Next:", "Not done", "**Open item**", and the numbered list of an entry headed STILL OPEN). This reads the whole log and writes each of those passages under the entry it came from, newest first, into docs/OPEN_WORK.md. An item is taken off only when a later entry says so in its own words: a line "Closes <entry>" (the whole entry's open passage) or "Closes <entry>.<n>" (item n of a numbered list). Nothing else is decided here: an item still listed may have been done without saying so - check the newer entries before starting it, and when you finish one, write its "Closes" line in your entry and run this again.

- **Used by:** `python -m warp2.builders.open_work` (writes docs/OPEN_WORK.md; run after every BUILD_LOG entry); the hourly WARP3 watch + relay run and every other builder (Muse, Grok, Codex, Claude) read docs/OPEN_WORK.md to pick up work; warp2/builders/tests/test_open_work_lists_every_not_done.py.
- **Uses:** docs/BUILD_LOG.md (read only); (stdlib) re, pathlib, sys.
- **User intention:** "are the thing not done being put in the build log"; (14:57): "make sure all of them are in there so other models can work on it as well".

### `warp2/builders/owners.py` (120 lines)

WHO ANSWERS FOR WHICH PART, GIVEN OUT BY THE RECORD. Nine workers build this tree under one set of rules and none of them has a part of its own, so the same part gets rebuilt by three hands and nobody answers for it. An owner here is not a right and not a fence: everyone may still change any part (that is Andrew's standing rule - "the models must be able to improve ALL parts of the warp itself"). The owner is the one that has to KEEP the part - to see that its pieces are the best that can be there and still do what their own notes say they are there for. Given out by HELD work: installed work in that part that no later entry had to come back to, which by_area reads from the same entries and marks the whole-tree score is read from. A part nobody has held work in has NO owner, and says so; none is guessed. Re-measured every time it is given out.

- **Used by:** warp2/builders/tests/; (next) the turn step that keeps the owners current and hands each worker its brief.
- **Uses:** warp2/builders/by_area.py (who has held what, part by part), warp2/builders/notes.py (header_of - a part's own stated intention), warp2/record/kept_file.py (the kept owners file), stdlib pathlib.
- **User intention:** "segregate models to continuous task such as one for the gui one for model research and one for another part and so on where when we build that model makes sure the parts of that part it is looking into is the best that can be there and follows the intentions of why it is there."

### `warp2/builders/scores.py` (108 lines)

Each builder's score from the record: of its entries, how many held (no mark against them) and how many were marked — the score is the share held less the share marked, in -1..1, weighed by how much evidence there is (n of n + 1, so one entry is a whisper and a hundred is a voice). Written to state/builders/scores.json each sitting, with a line of history, so the builders and Andrew can read it, and the relay can carry it. Unlogged changes count against "unknown".

- **Used by:** warp2/builders/triage.py, warp2/integrity/source_watch.py (refreshed every sitting), warp2/builders/tests/.
- **Uses:** warp2/builders/entries.py, warp2/builders/marks.py, warp2/util.py (atomic_write_bytes); (stdlib) json, time.
- **User intention:** "giving scores for the hourly models that make changes and reduce ability based of of said scores"; (2026-09-23) the gate measured "against the crowd of models that do not change, acting as a standard candle". BUILD_LOG 1005.

### `warp2/builders/triage.py` (233 lines)

When the start gate fails, the changes since the last good start are set aside builder by builder — the lowest-scoring builder's first — and the gate tried again, until it passes or nothing is left to set aside. A set-aside file is moved to archive/set_aside_by_gate/<when>/<builder>/ (nothing is deleted) and its last good copy put back; a file that was never kept good is left where it is (it cannot be put back). Who changed a file is the newest entry since the last good start that names it; a file no entry names is "unknown". Every set-aside is written to state/builders/set_aside.jsonl and to the build log, by the gate, so the builder sees what to prove again. NEVER WORSE (BUILD_LOG 1641c): a set-aside that leaves the gate failing worse than before it - more tests failing, or tests that can no longer be gathered at all - is put back at once, as it was, and the triage stops there.

- **Used by:** warp2/control/preflight.py (when the gate fails), warp2/builders/tests/.
- **Uses:** warp2/integrity/source_watch.py (SourceWatch — what changed since the last good start), warp2/builders/entries.py (who named the changed files), warp2/builders/scores.py, warp2/builders/ability.py, warp2/builders/last_good.py; docs/BUILD_LOG.md (an entry by the gate); state/diagnostics/tests.out.txt (how the gate failed - its own counts, BUILD_LOG 1641c); warp2/record/kept_file.py (read_kept - the last good start's line); (stdlib) json, re, shutil, time.
- **User intention:** "reduce ability based of of said scores"; (2026-09-25) "they just have to prove the new parts in a project first ... proven changes are swapped in at restart". BUILD_LOG 1004.

## Tests

- `warp2/builders/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/builders/tests/test_a_header_still_says_what_its_file_uses.py` - The per-file rules have always checked that a header HAS its fields; nothing checked whether what they say is still true, and a header that no longer matches the code is worse than a missing one because it is read and believed.
- `warp2/builders/tests/test_a_part_of_the_tree_is_given_to_whoever_keeps_it.py` - Nine workers, one set of rules, no part of their own - so the same part gets rebuilt by three hands and nobody answers for it.
- `warp2/builders/tests/test_builders_are_scored_and_set_aside_by_score.py` - The record scores the builders and the gate acts on the scores: the log is read into entries with authors and files; a later entry undoing an earlier one, and a health claim made while a step was open longer than it had ever taken, are marks; the score is the share held less the share marked, weighed by evidence; the ability is a gradient; and a failed gate sets aside the lowest-scoring builder's changes first, puts their good copies back, keeps the set-aside files, and logs it.
- `warp2/builders/tests/test_no_kept_bytecode_is_older_than_its_source.py` - NO KEPT BYTECODE IN THE TREE IS OLDER THAN THE CODE IT WAS MADE FROM.
- `warp2/builders/tests/test_open_work_lists_every_not_done.py` - Every not-done passage of the build log reaches docs/OPEN_WORK.md under its entry, newest first; the numbered items of a STILL OPEN entry each stand alone; and a later entry's "Closes" line - and only that - takes one off.
- `warp2/builders/tests/test_the_gate_never_makes_a_failed_start_worse.py` - A failed start is never made worse by the triage: a set-aside that leaves more tests failing, or tests that can no longer be gathered, is put back at once, as it was, and the triage stops; the gate's counts are read from its own output; an entry written in a builder's own series ("## 1638c.") is read, and what came after the last good start is read from where the log ended then, not from the numbers.
- `warp2/builders/tests/test_the_record_is_read_whole_and_part_by_part.py` - Two things the scoreboard could not do, both measured on 2026-12-18: * of 2,763 numbered headings it read 2,705 and missed 49, among them every entry from 3017 to 3064 - those are written "## 3044 - a title (2026-12-18, Claude session)", with no dot after the number, and the reader needed the dot.
