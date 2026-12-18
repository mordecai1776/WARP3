# `warp2/makers`

11 files of code (1,271 lines), 5 test files (458 lines). Made by `bench/code_map.py` from each file's own header.

> Games, code and general practice: one loop, used three times.

## Code

### `warp2/makers/__init__.py` (39 lines)

THE MAKERS: one loop used three times (games, code, practice). An archive of what was made; a pick of what to try next by what is new and still being learned; it is made as code; it is checked by running it; its graded score (0..1, a temperature) goes into one skills table that every part writes to; and a miss is trained again until it is right, up to the point it stops getting better.

- **Used by:** warp2/work/side/{games,make_code,practice}.py, warp2/make/{practice,training_needs}.py, the tests beside it.
- **Uses:** nothing at import (each part is imported where it is used).
- **User intention:** "games should be trying to make games and play games ... look for new games that it wants to make, look for files they can find of those games, and try to make those games either as good as it is seen or better ... As far as practice ... general practice ... As far as code goes, it should be looking for new types of code. It should look at the codes it has seen and try to figure out different ways to write different types of codes.

### `warp2/makers/asker.py` (59 lines)

HOW A MAKER ASKS A MODEL. `ask(prompt) -> text`, one model the fleet chooses for that kind of work each time it is asked ("build" for writing code and reading games, as models.json names the kinds). No fleet, or no model willing to take that kind of work, is None - the maker then does what it can without a model and says so. Every ask is put on the fleet's record for that model and kind (BUILD_LOG 2146): an answer that comes back empty - nothing usable came through the tag door - counts as not answered, so a model that keeps giving nothing cools for that work (its circuit opens after 3 in a row, with a probe every fifth turn) and the fleet's choice moves to one that answers.

- **Used by:** warp2/work/side/{games,game_work,make_code}.py, warp2/makers/practise_skill.py, the tests beside them.
- **Uses:** the loop's fleet (warp2/models/fleet.py: names, choose, ask).
- **User intention:** "Build the whole system." (BUILD_LOG 1466.) Andrew 2026-10-16: get everything in working order.

### `warp2/makers/code_choice.py` (67 lines)

WHICH CODING TASK NEXT: what is new, and what is still being learned (research: OMNI / learning progress - design/research/ GAMES_CODE_PRACTICE_SURVEY_2026-11-08.md). For each task kept: novelty - 1 - its largest overlap of description words with any task already tried (Jaccard), so a new kind of task counts more than one like those done; worth   - a task never tried is worth trying (1); one tried is worth its need in the skills table (room left times how it moves or how long since it was tried, skills.py); score   - worth times novelty; the highest is worked. A task solved in full has no need, so it is not worked again for itself.

- **Used by:** warp2/work/side/make_code.py (which task is worked this turn), warp2/makers/tests/test_code_is_fetched_written_tested_and_rewritten.py.
- **Uses:** warp2/makers/{code_tasks,skills}.py; stdlib re.
- **User intention:** "it should be looking for new types of code." (BUILD_LOG 1466.)

### `warp2/makers/code_loop.py` (128 lines)

WRITE, TEST, FIX. A model is shown a task (what to write, the functions and the names of their arguments, and one case of each function) and writes it; the code runs against every case in the sandbox; the cases it failed, and why, go back to the model with its code, and it fixes it. That repeats while it still passes more cases each time - by at least one case, the finest step the cases can show (retrain.UntilRight) - and stops when every case passes or a round passes no more than the best before. The best code is kept (state/code/solutions/<task>.json, with its share passed and every round's share) and only replaced by code that passes more; a task worked again starts from its best. Its share passed goes into the skills table as "code: <task>" (a temperature, 0..1).

- **Used by:** warp2/work/side/make_code.py (one task worked a turn), warp2/makers/practise_skill.py (a code skill practised again), warp2/makers/tests/test_code_is_fetched_written_tested_and_rewritten.py.
- **Uses:** warp2/makers/{sandbox,retrain,skills,code_tasks}.py.
- **User intention:** "As far as code goes, it should be looking for new types of code"; 2026-11-08 "if it does the task wrong then it trains until it gets it right". (BUILD_LOG 1466.)

### `warp2/makers/code_tasks.py` (244 lines)

CODING TASKS, AND EXAMPLES OF CODE, FOUND AND KEPT WITH THEIR LICENCE. tasks    - Exercism's problem-specifications (MIT licence): each exercise's description and its canonical test cases. One new exercise is taken a turn, the next one not yet kept, and kept as state/code/tasks/<slug>.json: what to write, the cases it must pass (a newer case that re-implements an older one replaces it), and where it came from - repository, licence, author, address. examples - Rosetta Code (GNU Free Documentation Licence 1.3): one programming task's page a turn, its Python solutions taken out and kept as state/code/examples/<slug>.json - many ways of writing one thing, for the warp to read and learn ways from (code_ways.py). The list of what can be taken is read once and kept (state/code/listing_<source>.json); it is read again when everything on it has been taken.

- **Used by:** warp2/work/side/make_code.py (one task and one example looked for a turn), warp2/makers/{code_loop,code_ways,code_choice}.py, warp2/makers/tests/test_code_is_fetched_written_tested_and_rewritten.py.
- **Uses:** projects/game_builder/fetch_copy.py (Asker - the one place that talks to the network, so a test hands in its own), warp2/record/kept_file.py; stdlib json, re, time, urllib.parse.
- **User intention:** "As far as code goes, it should be looking for new types of code ... It should also be looking for examples as well, the same as games." Standing: the fetcher records source, licence and author. (BUILD_LOG 1466.)

### `warp2/makers/code_ways.py` (159 lines)

THE SAME TASK, WRITTEN OTHER WAYS. Code is read (by its syntax tree, not by a model) for the ways it is written: loop          - a for or while loop; recursion     - a function that calls itself; comprehension - a list, set or dict comprehension, or a generator; functional    - map, filter, reduce, or a lambda; class         - a class of its own. A task solved in full has its ways filled from its solution. Each turn, one task with a way not yet filled gets that way: the model is shown the passing code, and, when one of the examples (Rosetta Code, code_tasks.py) is written that way, that example too, and asked to write the task that way. The new code is kept (state/code/ways/<task>.json) only when it passes every case AND it is really written that way - read again by its syntax tree - so the cells fill only with code that works.

- **Used by:** warp2/work/side/make_code.py (one new way tried a turn), warp2/makers/tests/test_code_is_fetched_written_tested_and_rewritten.py.
- **Uses:** warp2/makers/{sandbox,code_tasks}.py; stdlib ast, time.
- **User intention:** "It should look at the codes it has seen and try to figure out different ways to write different types of codes." (BUILD_LOG 1466; research: MAP-Elites style cells kept only when they work.)

### `warp2/makers/judge_replay.py` (69 lines)

THE JUDGE'S MISSES, TAUGHT UNTIL RIGHT. The Eye's judgement part at a level (`judge: <level>`) was taught each new stage once - one "task" stage a turn, wrong before and wrong after, for days. Here it is taught every stage there has ever been at that level, passed and failed, weighted as teach_eye_what_was_made weighs them, and checked on all of them; again while its share right still rises by at least one stage (retrain.py). The Eye is saved, and the share right goes into the skills table as "judge: <level>". Run in a child process: plain values only cross. User intention (Andrew, retraining rule: "when a mistake is made, it goes into the training weighted to where it needs to be ... that repeats up to a limit"); 2026-11-08 20:44 "Go ahead and follow the fixes" (BUILD_LOG 1466).

- **Used by:** warp2/work/side/practice.py (PracticeStep.child, when the top need is a judge level), warp2/makers/tests/test_retrain_until_right.py.
- **Uses:** warp2/make/{lessons,eye_lessons}.py (every stage at a level, as the judgement part learns them), projects/behemoth_eye/eye/ warp_eye.py (EyeBook), projects/behemoth_eye/pairs/fronts.py (VECTOR), warp2/makers/{retrain,skills}.py.

### `warp2/makers/practise_skill.py` (119 lines)

GENERAL PRACTICE ON A SKILL FROM THE SKILLS TABLE, by its kind: play  - a coded game the player does worst at is played again, in its own process, for one turn's time; how it went is noted; game  - a made game that measures low is put back into the build work with what was measured and which parts were weakest, so the builder makes it better; only once each time the game's file changes, so the builder has its turn before it is asked again; code  - a coding task not yet passed in full is worked again from its best code (code_loop.py). The Eye's judgement part is practised in a child process instead (warp2/makers/judge_replay.py, from warp2/work/side/practice.py); the Eye's block domains are practised by their own step (train_pairs).

- **Used by:** warp2/make/practice.py (turn: a skill from the skills table is the biggest need), warp2/makers/tests/test_skills_and_practice.py.
- **Uses:** warp2/makers/{skills,asker,code_loop}.py, projects/game_builder/{cards,commission,game_spec}.py, projects/game_player/coded_arena.py (as a child process), warp2/work/side/game_work.py (Measures), warp2/record/children.py.
- **User intention:** "As far as practice, it was meant to practice on, well, I guess it would be general practice." (BUILD_LOG 1466.)

### `warp2/makers/retrain.py` (49 lines)

TEACH, CHECK, AGAIN - WHILE IT STILL GETS BETTER. A miss goes back in and is taught again, then checked again; this repeats until it is right, or until a round no longer makes it better. "Better" is by more than the check can tell apart: a share over n items moves in steps of 1/n, so a rise smaller than one item is no rise. So the number of rounds is never set by hand, and it cannot go on for ever (each counted rise is at least one item, and a share cannot pass all of them). What it says: each round's check, the best, how many rounds, and why it stopped - "right", or "stopped getting better", which is the sign to try another model.

- **Used by:** warp2/makers/judge_replay.py, warp2/makers/code_loop.py, warp2/makers/tests/test_retrain_until_right.py.
- **Uses:** nothing outside the standard library.
- **User intention:** "when a mistake is made, it goes into the training weighted to where it needs to be. The training runs, the task is done again, and that repeats up to a limit. Then it changes models or makes something usable." (BUILD_LOG 1466.)

### `warp2/makers/sandbox.py` (150 lines)

CODE A MODEL WROTE, RUN ON ITS OWN. The code and its test cases go into a fresh folder of their own, and a separate Python runs them there: - isolated (`python -I`): no user site, no environment paths, and the current folder is not put first, so nothing of the warp is imported; - no network: before the code is loaded, every socket and connection call is made to fail, so the code cannot reach out; - a deadline, from a setting: a loop that never ends is ended, and the stop ends it too; - each case on its own: one case that raises does not hide the others. A case is a function call: `property` names the function (written the Python way, snake_case), `input` its arguments by name, and `expected` what it must give back - or {"error": ...}, which means it must raise. What comes back is every case's pass or fail and why, and the share passed - a graded score, never only pass/fail.

- **Used by:** warp2/makers/{code_loop,code_ways}.py, warp2/makers/tests/test_code_is_fetched_written_tested_and_rewritten.py.
- **Uses:** warp2/record/{children,kept_file}.py (run_watched, write_kept); stdlib json, re, sys, tempfile, pathlib.
- **User intention:** "As far as code goes, it should be looking for new types of code." Standing: generated code runs in a separate process with a time limit and no network. (BUILD_LOG 1466.)

### `warp2/makers/skills.py` (188 lines)

ONE SKILLS TABLE. Every part that is trained writes how it did as a graded score from 0 to 1 (a temperature, never pass/fail): the Eye's block domains, its judgement part at each level, each game, each coding task. One line a score, in state/practice/skills.jsonl, never rewritten. WHERE PRACTICE GOES (research: Matiisen 2017, MAGELLAN 2025, Prioritized Level Replay - design/research/GAMES_CODE_PRACTICE_SURVEY_2026-11-08.md): to a skill with room left that is still moving, and to one not tried for a while.

- **Used by:** warp2/make/training_needs.py (each skill is a need, ranked with the rest), warp2/make/practice.py (practice goes to the top one), warp2/work/side/{games,make_code,pairs}.py and warp2/make/eye_lessons.py (they write their scores here), warp2/makers/tests/test_skills_and_practice.py.
- **Uses:** stdlib json, math, time, pathlib.
- **User intention:** practice "would be general practice"; 20:41 "What can we do about the rest of the training that is lacking"; standing: "temperatures, not solid bars", "most of what it does should be training until it becomes more competent" (BUILD_LOG 1466).

## Tests

- `warp2/makers/tests/__init__.py` - Makes the makers' tests a package, as the other test folders are, so two test files with one name in different folders never clash.
- `warp2/makers/tests/test_an_empty_answer_cools_the_model.py` - A maker's ask is put on the fleet's record (BUILD_LOG 2146).
- `warp2/makers/tests/test_code_is_fetched_written_tested_and_rewritten.py` - Coding tasks and examples are found and kept with their licence; code a model wrote runs apart, with a deadline and no network, each case on its own; a task is written and fixed while it passes more; a solved task is written another way and kept only when it passes and really is that way; the next task is the newest one still being learned.
- `warp2/makers/tests/test_skills_and_practice.py` - The skills table ranks where practice goes by room left, movement and time since tried; retraining stops when it stops getting better; every skill is a training need; and general practice takes a skill by its kind.
- `warp2/makers/tests/test_skills_split_by_series.py` - A skill whose ruler changed (the judge's guesses: asides on before 2491, measure-only since) stands on its newest series alone; the older rows stay in the table unchanged. A skill with no series stands as before.
