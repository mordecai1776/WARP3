# `warp2/sweep`

6 files of code (683 lines), 6 test files (452 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/sweep/__init__.py` (17 lines)

The doctor's sweep: slop taken out of the work and the knowledge graph. Code that cannot work is archived (never deleted) and its build reopened so the make cycle makes it again; KG facts that are echoes, orphans, or judged wrong by every model are marked untrue with the reason, so the record still holds them and they can be put back.

- **Used by:** warp2/work/side/doctor.py, warp2/run.py (`sweep`).
- **Uses:** nothing itself — each file here is one small part.
- **User intention:** "we might need to have a doctor sweep of the work and the kg to get rid of slop." Chose: archive and remake; mark untrue and keep the history.

### `warp2/sweep/archive.py` (49 lines)

A slop file taken out of the tree and made again: moved (never deleted) to archive/_slop/<date>/<its path> (a folder the index sets aside), the store's claim that the loop built it ended with the reason, and its build unit reopened so the make cycle makes it from the start. An area whose file is gone is also found unbuilt by the next derivation, so the file comes back either way.

- **Used by:** warp2/sweep/work_sweep.py.
- **Uses:** warp2/work/queue.py (reopen — the one writer of a unit's state); stdlib shutil, time, pathlib.
- **User intention:** archive and remake — "old parts of code if saved will be moved to their own folder."

### `warp2/sweep/kg_sweep.py` (377 lines)

Slop taken out of the knowledge graph. There is no list of junk words (Andrew's rule, 2026-09-08); what is taken out is found three ways: 1. echoes — a concept whose name is words from the warp's own prompts, which a model copied back instead of saying something; 2. orphans — a concept with a name and nothing else: no definition, no link to anything, nothing that supports it; 3. judged wrong — the newest concepts, a batch a turn, with their definitions and links, judged by every model; the items most of the judges' weight calls wrong are taken out. Taken out means marked untrue with the reason (store.invalidate): the record keeps them, and they can be put back.

- **Used by:** warp2/work/side/doctor.py, warp2/run.py (`sweep`).
- **Uses:** warp2/store/store.py (current, pairs, invalidate — a fact is marked untrue with its reason, never deleted), warp2/store/retiring.py (may_go — the gate: a user intention is never retired, gathered data only when it tells nothing others do not), warp2/store/calibration.py (reckon — what each judge said against what turned out to be true, onto that model's own score), warp2/store/sureness.py (grade_what_is_judged — the verdict put on the grade, which is what reaches a model's context; measure_again — the old unmeasured magnitudes restated), warp2/make/ {judges,scoring,agents/*}.py (the prompts, and every model judging), warp2/sweep/seen.py.
- **User intention:** "a doctor sweep of the work and the kg to get rid of slop." Chose: mark untrue, keep the history. 2026-11-17 (BUILD_LOG 1714): the judges see the state here, as everywhere else they judge; a batch judged wrong is also noted as a mistake. 2026-12-09 (BUILD_LOG 2823): any_waiting_to_be_judged - a yes/no that stops at the first concept waiting, for the doctor's `behind` between steps.

### `warp2/sweep/made_by_the_loop.py` (48 lines)

The files whose bytes are exactly what the loop last wrote there. Only these are ever swept: code a person wrote, or changed after the loop, is never taken out — MEASURED 2026-09-24, the rules alone would have archived projects/behemoth_eye/eye/warp_eye.py (the Eye itself) for one deliberately empty method.

- **Used by:** warp2/sweep/work_sweep.py.
- **Uses:** state/writes/writes/writes.jsonl (every write the loop made, with the bytes it left); stdlib hashlib, json, pathlib.
- **User intention:** only change what is asked; the sweep is for the models' slop, not his work.

### `warp2/sweep/seen.py` (49 lines)

What the sweep has already looked at, by what it looked like then: a file by its bytes, a concept by its facts. The same thing is not judged twice; anything that changes is looked at again.

- **Used by:** warp2/sweep/{work_sweep,kg_sweep}.py.
- **Uses:** warp2/util.py (sha256_hex, atomic_write_bytes); stdlib json.
- **User intention:** clean — nothing done over for nothing.

### `warp2/sweep/work_sweep.py` (143 lines)

Slop taken out of the work. Two looks: Only files whose bytes are exactly what the loop wrote are looked at (made_by_the_loop.py) — never a person's code. 1. by code — every such file, each time its bytes change, against the rules that say code cannot work: it does not parse, defines nothing, has empty bodies, placeholders, TODOs, NotImplementedError, a value stored over its own method, values read that nothing sets, notes saying the work is not done, calls to things that do not exist; a test that has no tests or asserts nothing. (A missing header is not slop — that is an update, not a remake.) 2. by every model — one file the loop made a turn, newest first, judged whole against what its area is for; judged wrong (below half, and most of the judges' weight saying it is not right) is slop. Slop is archived and made again (archive.py).

- **Used by:** warp2/work/side/doctor.py, warp2/run.py (`sweep`).
- **Uses:** warp2/gate/owed.py (the project files, and each file's kind), warp2/gate/contracts.py (the rules), warp2/gate/calls_exist.py (missing_many — every file's calls looked up in one look), warp2/sweep/made_by_the_loop.py (only the loop's own files), warp2/sweep/{seen,archive}.py, warp2/make/judges.py (every model judges a made file).
- **User intention:** "we might need to have a doctor sweep of the work and the kg to get rid of slop." Chose: archive and remake. 2026-11-17 (BUILD_LOG 1714): the judges see the state here, as everywhere else they judge.

## Tests

- `warp2/sweep/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/sweep/tests/test_sweep.py` - The doctor's sweep: a file the loop wrote that cannot work is archived and its build reopened, a person's file is never touched, and the KG's echoes and orphans are marked untrue while real concepts stay.
- `warp2/sweep/tests/test_the_code_check_names_where_its_time_went.py` - BUILD_LOG 3058. Measured 2026-12-18 13:23 UTC: the KG code check took 421.6 s over 2,487 concepts and found nothing (0 echoes, 0 orphans); none of that time had a name.
- `warp2/sweep/tests/test_the_judging_keeps_up.py` - BUILD_LOG 2525. The judging is what the grade, the confidence and every judge's own score all rest on, and it went one batch per turn on every other turn of a step that comes round about once a day - months to go over 2,407 concepts once.
- `warp2/sweep/tests/test_the_judging_turn_names_where_its_time_went.py` - BUILD_LOG 3057. Measured 2026-12-18: the KG judging took 1,542 s to judge one concept; the panel was 617 s of it and the other 925 s had no name.
- `warp2/sweep/tests/test_the_sweeps_judges_see_the_state.py` - BUILD_LOG 1714: the doctor's sweeps give the judges the warp's state, as staging, the agents' review, the whole-file evaluation and practice do (1713) - so each judge's sight (1708) counts in the sweeps' verdicts too.
