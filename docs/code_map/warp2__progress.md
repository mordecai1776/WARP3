# `warp2/progress`

16 files of code (1,446 lines), 7 test files (703 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/progress/__init__.py` (16 lines)

The readings that answer "is it improving?" and "is it healthy?" — each read from a file the warp already writes, never from a default. Plain Python, no window code, so every reading is tested on its own.

- **Used by:** warp2/ui/snapshot.py, warp2/app/pages/improving.py, warp2/app/parts/health_card.py.
- **Uses:** nothing.
- **User intention:** "I want to know if the entire system's improving as a whole"; "is the gui fit for the program"; "lets do that now so I can give feedback".

### `warp2/progress/changes.py` (41 lines)

The newest changes made to the warp, from the build log's own headings ("## 294. A picture round ... — 2026-10-16"): number, title, day. This is where the hourly runs and the chat both write what they changed.

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/files.py; reads docs/BUILD_LOG.md.
- **User intention:** "you should be telling me what's going on"; the hourly run reports what it changed.

### `warp2/progress/decisions.py` (93 lines)

Every decision point (the action models that never read text): how often it was asked, how often what really happened came back, and — over the newest settled cases — how often the fixed rule's pick and the action model's pick were right. When the model is right more often than the rule, it is on its way to taking over (warp2/decide/standing.py decides).

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/files.py; reads state/decisions/<point>.jsonl (warp2/decide/ledger.py — every question a decision point was asked, and what really happened).
- **User intention:** "a system to make and use action models that never use text"; 2026-10-16: self-improvement should improve those systems — this is where a person sees whether they are.

### `warp2/progress/disagreement.py` (234 lines)

How much the judges disagree with each other, measured next to the temperatures. For every judged answer with two or more judge scores, each judge's vote is "right" when its score is above one half (the judges' own PASS). For each pair of judges: how often they voted differently. For each judge: how often its vote went against the panel's weighted verdict. And the C-bound of Germain et al. (2015, "Risk bounds for the majority vote", arXiv:1503.08329): 1 - (1 - 2*e)^2 / (1 - 2*d) with e the mean vote error and d the disagreement of two judges drawn at random (a judge drawn twice agrees with itself). Here e is read against the panel's own verdict, not against the truth, which nobody knows yet — so it is a reading of how the panel hangs together, not a proven bound. MEASUREMENT ONLY: nothing steers on it.

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/{files,trend}.py; reads state/training/outputs.jsonl (the "judged:<level>" lines warp2/make/judges.py writes, whose "by" holds every judge's own score on that answer).
- **User intention:** pairwise disagreement next to the temperatures, as measurement only — "let's just get something in there to begin with".

### `warp2/progress/files.py` (142 lines)

How the readers open files: a JSON file whole, a JSON-lines file streamed row by row into a small result, or only the end of a large one. Each is worked out again only when the file changed (its size or time moved), so a window that asks every few seconds costs nothing while nothing happens, and only the small results are kept.

- **Used by:** every reader in warp2/progress/.
- **Uses:** stdlib json, os.
- **User intention:** the window never freezes the thing it watches.

### `warp2/progress/gather.py` (60 lines)

Every progress and health reading, gathered into one dict. A reading that fails says so under "failed" and the rest still come — one broken file never blanks the page.

- **Used by:** warp2/ui/snapshot.py (ObserverSnapshot._gather — the one reading the whole window draws from).
- **Uses:** warp2/progress/{training,graded,steps,decisions,health,session, changes,disagreement,verdict}.py, warp2/record/swallowed.py (noted).
- **User intention:** "lets do that now so I can give feedback ... put as much care to it as has been put to the rest of the warp."

### `warp2/progress/graded.py` (106 lines)

Every graded answer, by day: how many, what share passed, the mean score — and which way the daily pass share is going. A day with few answers says less, so the count is shown beside it.

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/{files,trend}.py; reads state/training/outputs.jsonl (warp2/train/outputs.py — every answer, graded).
- **User intention:** "everything every model does must be kept as training"; 2026-10-16: is it improving as a whole.

### `warp2/progress/health.py` (112 lines)

Is the machine well: is the runner beating, is the watcher there, when and why it last restarted, and how much memory is free — the last free figure the runner said (web.log) and the last the watcher measured (status.json), each with how old it is. Read only; it asks nothing.

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/files.py; reads state/control/{watcher.beat, restart.last.json, status.json}, state/lanes/{card.beat, web.beat, web.log}.
- **User intention:** tonight's 381 MB and the restart that left no window were invisible — "is the gui fit for the program". BUILD_LOG 3002: it also says how many vault look-ups were found broken and made again (warp2/progress/vault_remakes.py). BUILD_LOG 3004: and the last shelf re-read - files checked, how many not the same (warp2/progress/shelf_reread.py).

### `warp2/progress/per_thing.py` (101 lines)

WHAT A THING LEARNED COSTS, STEP BY STEP. For each learning step: how long its turns take, how many things one turn learns, and the seconds that makes per thing. Whatever the learning rate is, it is multiplied by this, so the worst row here is the best thing to fix. HOW MANY THINGS A TURN LEARNED is read from what each step already says of itself - the examples it trained, the clips it taught, the lessons it taught, the tags it taught. A step that says nothing of the kind is left out rather than guessed at.

- **Used by:** run by hand or by a tool: python -m warp2.progress.per_thing <state>; warp2/progress/tests/.
- **Uses:** the record itself (state/journals/continuous.jsonl) and nothing else - every step already says how long it took and how much it learned, so this reads, it does not measure again.
- **User intention:** "get it all done" - of the ways to improve things, counting the seconds a thing learned costs, because measured 2026-11-30 one train_eye turn was 1,214 seconds for 15 examples and one learn_sounds turn 970 seconds for 20 clips.

### `warp2/progress/session.py` (82 lines)

What this run of the warp has done since it opened: how many steps, how many ended well, each error with the file that says where it broke, the errors steps caught and stepped past (BUILD_LOG 295), and how long since the last entry — a long silence while the runner beats is a long step, a long silence while it does not is a stall.

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/files.py; reads the end of state/journals/continuous.jsonl (warp2/record/journal.py).
- **User intention:** no silent degradation; 2026-09-24: "tests must show visual cues ... what failed, where it is stuck".

### `warp2/progress/shelf_reread.py` (106 lines)

The shelf re-read as the card shows it: how many shelf files were read back and checked, how many did not come back the same, and when. A re-read still going shows its count so far. Zero reads as zero; no re-read filed yet reads as "not re-read yet"; a record that cannot be read says so. With the last re-read's measured length (BUILD_LOG 3006, Muse 3857) the card says how long ago it ended and how long it took, and "stale" first when the time since is more than twice its own length (its rest plus one more re-read) - the word never without its numbers. BUILD_LOG 3007 (Muse 3859): that length is the summed reading time, the wall time shown beside it, apart; with no reading time measured the card says "reading not measured" and "stale (by wall time)". Read only.

- **Used by:** warp2/progress/health.py (the health card down the right).
- **Uses:** warp2/pieces_book/reread_length.py (base_of, wall_seconds_of); reads state/store/pieces_book/{reread.json, reread.going.jsonl} (written by warp2/pieces_book/reread.py); warp2/record/kept_file.py (read_kept); warp2/pieces_book/shelf.py (lines_of).

### `warp2/progress/steps.py` (57 lines)

Each side step's measured progress: how many times it was measured, the running mean and spread (Welford, as turns.py keeps them), the smoothed progress and its rate. Only side_progress.json is read — side_gains.json holds the old rule's made-up gains and is left unread on purpose (turns.py, fix 6.1).

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/files.py; reads state/work/side_progress.json (warp2/work/side/turns.py — each side step's measured progress).
- **User intention:** "the GUI must not show things the system does not actually do." 2026-10-16: temperatures, not bars.

### `warp2/progress/training.py` (86 lines)

Every training round that finished: which skill, its held-out pass rate, what it had to beat, whether it was promoted — and, across rounds, how far each round came from what it had to beat, and which way that runs.

- **Used by:** warp2/progress/gather.py.
- **Uses:** warp2/progress/{files,trend}.py; reads state/training/round_ledger.jsonl (warp2/train/runner.py).
- **User intention:** "I want to know if the entire system's improving as a whole." Training that never promotes is the loudest sign.

### `warp2/progress/trend.py` (52 lines)

Which way a run of numbers is going: the slope of the straight line through them, and how sure that slope is next to the scatter around it. A temperature, not a bar — it says how strongly, not just yes or no.

- **Used by:** warp2/progress/{training,graded,verdict}.py.
- **Uses:** nothing.
- **User intention:** "Nothing is a solid bar. Everything is temperatures"; "is there any indication that we're on that route?"

### `warp2/progress/vault_remakes.py` (44 lines)

How many vault look-ups have been found broken, set aside and made again from their record, and when the last one was. Zero reads as zero; only a missing vault reads as not measured. Read only.

- **Used by:** warp2/progress/health.py (the health card down the right).
- **Uses:** reads state/vault/mined/broken/ (warp2/vault/mined/small.py moves a broken look-up there, BUILD_LOG 3001).
- **User intention:** a part that can go wrong with no sign gets a count on a face Andrew reads, so a second time cannot be missed.

### `warp2/progress/verdict.py` (114 lines)

The answer to "is it improving?" in plain words, from four signs read from the record: training rounds (promoted, or getting closer), graded answers (the daily pass share's heat), side steps (how many show measured progress) and decision points (whether an action model is right more often than its rule). Each sign says its own tone; the answer is "Yes", "Starting to", or "Not yet". A sign with nothing behind it says so — it is never counted as good.

- **Used by:** warp2/progress/gather.py, warp2/app/pages/improving.py.
- **Uses:** nothing — it reads the readings gather.py made.
- **User intention:** "I want to know if the entire system's improving as a whole. Like, is there any indication that we're on that route?" Muse, 2026-10-16: zero graduations is the loudest signal — said first, not hidden.

## Tests

- `warp2/progress/tests/__init__.py` - Package marker. Empty on purpose — test modules import what they test directly, so nothing here should ever run at collection time.
- `warp2/progress/tests/test_graded_answers_are_counted_for_each_model.py` - BUILD_LOG 2977: the graded answers by day are counted for each model apart, so the "Is it improving?" page can draw one graph a model.
- `warp2/progress/tests/test_live_memory_health.py` - current memory stays distinct from old watcher and image samples.
- `warp2/progress/tests/test_progress_readings.py` - Each reading is built only from what the files say: a number nobody measured stays None, the old made-up gains are never read, and the verdict never calls a sign good when nothing is behind it.
- `warp2/progress/tests/test_the_health_card_counts_vault_lookups_remade.py` - the health card counts vault look-ups found broken and made again; zero reads as zero, and only a missing vault reads as not measured (BUILD_LOG 3002).
- `warp2/progress/tests/test_the_health_card_shows_the_shelf_reread.py` - every shelf file is read back again and checked; each one that does not come back the same is named in the record, and the count checked / not the same is on the health card (BUILD_LOG 3004).
- `warp2/progress/tests/test_what_a_thing_learned_costs_is_read_from_the_record.py` - THE SECONDS ONE THING LEARNED COSTS, step by step, read from the record the steps already keep - no new measuring. A step that does not say how much it learned is left out rather than guessed at.
