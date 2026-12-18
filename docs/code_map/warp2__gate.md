# `warp2/gate`

19 files of code (4,781 lines), 12 test files (1,961 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/gate/__init__.py` (17 lines)

The gate. What a kind of work is allowed to be, stated in the same object that decides whether it was — plus the gate's own scoreboard, because a standard nobody measures is indistinguishable from a stop.

- **Used by:** the loop, which plugs a gate into the pathway's one guard hook; the test suite.
- **Uses:** nothing at import time, by design.
- **User intention:** "every action type needs its own safegaurds and have its avaialble actions restricted to a smaller set... what the model sees is a lign of pure intention without the gruff of lauange. The pure intention can be tested."

### `warp2/gate/calls_exist.py` (401 lines)

Every `module.a.b` the code reaches for is looked up for real: the module is imported in a child process and each name is asked for in turn. A name that is not there is a call that will crash the first time it runs — `bpy.data.asset_levels` on 2026-09-24 passed every check the gate had, and does not exist. Blender's modules (bpy, bmesh, mathutils, ...) only exist inside Blender, so they are looked up there. A module that cannot be imported at all is "could not tell", not a refusal: the names clause already catches names that come from nowhere.

- **Used by:** warp2/gate/checks.py (the clause ITS_CALLS_EXIST), warp2/gate/owed.py and warp2/gate/candles.py (BOOK - many files' looks answered a hundred at a time, BUILD_LOG 2998), warp2/sweep/work_sweep.py (missing_many).
- **Uses:** stdlib ast, json, sys, tempfile, pathlib; warp2/record/children.py (run_watched — the look happens in its own process, so nothing the code imports runs in the loop), warp2/models/patience.py (how long the look may be silent, learned; a look cut off is "could not tell", never a refusal), projects/image_video_to_blender/environment_and_compute_probe.py (detect_blender — Blender's own modules are looked up inside Blender).
- **User intention:** "is their output not slop?" — the gate must know whether the code works, not only how it looks.

### `warp2/gate/candles.py` (330 lines)

Standard candles for the gate. Two fixed yardsticks the gate is measured against every time its code changes: * PROVEN GOOD — code a test run proved (the verified training examples). A clause that refuses one of these is refusing work that is known to work: the gate is too tight there. * THE CROWD — every answer the record kept from the models whose weights never change, each with what the gate said then. The answers cannot move, so if the verdicts move the gate moved. Many flips one way is the gate swinging to an extreme.

- **Used by:** warp2/work/side/gate_candles.py (GateCandlesStep — weighs the gate once each time its code changes), warp2/gate/tests/ test_candles.py.
- **Uses:** warp2/gate/contracts.py (contract_for — the same clauses the gate judges with, called WITHOUT the gate's scoreboard, so weighing the gate never counts as the gate judging), warp2/record/ evidence.py (Evidence — the answers the record kept), warp2/gate/ mend.py (Mend — the door's own mechanical fixes), warp2/gate/ calls_exist.py (BOOK — the rows' calls looked up a hundred at a look, BUILD_LOG 2998), warp2/record/kept_file.py (read_kept, write_kept — the count of starts, BUILD_LOG 3000), the training datasets (state/datasets/<skill>/{train,test}.jsonl); stdlib hashlib, json, pathlib, time.
- **User intention:** "we have to find the sweet spot where it kicks out the bad and lets in the good and forms a knowledge of the different through the crowd that should be given by the models that do not change and all that act like a standard candle ... without that the entire system would just train to one extreme or another. Just make sure that is not the case."

### `warp2/gate/checks.py` (1,062 lines)

The checks, one obligation each, with the example each one accepts and the example each one refuses. Every check here fired at least once in WARP's production run; the count is on the clause.

- **Used by:** warp2/gate/contracts.py, which assembles them into contracts.
- **Uses:** stdlib (ast, builtins, re); warp2/gate/clause.py; warp2/gate/{self_reads,placeholder_notes,calls_exist}.py (the checks that read what the code does with itself, the notes it leaves, and whether what it calls exists), warp2/gate/self_import.py (whether a file imports itself).
- **User intention:** "break the clauses down further." A coarse check cannot see the commonest failure, and a check that reports two findings under one name teaches the work that one obligation is twice as important as it is.

### `warp2/gate/clause.py` (189 lines)

The three shapes the gate is made of. A clause is one obligation: the line the work is shown and the check that decides, in one object so they cannot drift. A watch is a check that may never refuse. A contract is what one kind of work is, in the only terms that can be enforced.

- **Used by:** warp2/gate/checks.py (which builds clauses), contracts.py, guard.py, scoreboard.py.
- **Uses:** stdlib only. IMPORTS NOTHING FROM warp2, deliberately — the thing that judges the work must not be breakable by the work.
- **User intention:** "a lign of pure intention without the gruff of lauange. The pure intention can be tested." The line and the test are the same thing here.

### `warp2/gate/contracts.py` (176 lines)

One contract per kind of work: the obligations it is judged by, the watches that only observe, what it may produce and where it may write.

- **Used by:** warp2/gate/guard.py; the models piece, which asks what a kind of work is obliged to do before it does any.
- **Uses:** warp2/gate/clause.py, warp2/gate/checks.py, warp2/gate/watches.py.
- **User intention:** "every action type needs its own safegaurds and have its avaialble actions restricted to a smaller set."

### `warp2/gate/grandfather.py` (82 lines)

Grandfathering. A rule a file already broke before a change is not the change's fault: the change is let through for it, and the file is noted as OWING that rule, so it is brought up to it as its own piece of work (warp2/gate/owed.py, warp2/work/sources.py `owed_updates`).

- **Used by:** warp2/gate/guard.py (Gate.judge — a change is judged on what it changes), warp2/gate/owed.py (what a file on disk still owes).
- **Uses:** nothing from warp2; the contract it is handed.
- **User intention:** "things should be grandfathered in but there should be a system to update things like that."

### `warp2/gate/guard.py` (209 lines)

The gate as the pathway sees it: one callable, given the action about to happen, which either says nothing or refuses with every unmet obligation.

- **Used by:** the loop, which builds one and hands it to the pathway as the single guard the door consults.
- **Uses:** warp2/gate/contracts.py, warp2/gate/scoreboard.py, warp2/gate/grandfather.py (a change is judged on what it changes), warp2/record/pathway.py (for Refusal alone).
- **User intention:** NO DAEMONS. There is one door and one place a gate can be plugged into, so it can never be half-applied — and the refusal is a recorded outcome, not a crash: "WARP's most useful hour was eight refusals in a row."

### `warp2/gate/header_mend.py` (174 lines)

Writes the header this tree requires onto a refused file, from facts only: the path, the file's own imports, the files in its project that import it, its own docstring, and the intention the work unit was raised with. When the intention is not known it does nothing — it never makes one up.

- **Used by:** warp2/gate/mend.py (Mend — tried after the other menders, when the refusal names a missing header and the loop handed in the unit's stated intention).
- **Uses:** stdlib ast, pathlib.
- **User intention:** "Each file will also have a header that will have all files that are using said file and what files it uses. As will as a general description of the file and a section for user intention notes ... The pathway of the file should be at the top of every file." 2026-09-23: "watch for errors and look for places that can be improved." Measured that morning: 19 of 134 refused writes in a week were refused for the header, and every field of it was already known to the loop.

### `warp2/gate/import_table.py` (82 lines)

Which import line each name has come in by, learned from the files the gate accepted. A name that has only ever come in one way has exactly one right import, and the import mend can add it without guessing.

- **Used by:** warp2/gate/mend.py (ImportMend asks it last), warp2/work/loop.py (teaches it every accepted file).
- **Uses:** stdlib ast, json, pathlib.
- **User intention:** "The warp should continually trying to make everything automations." Each accepted file turns a little more of what a model had to know into something code does exactly.

### `warp2/gate/mend.py` (427 lines)

Mechanical fixes for refusals that have exactly one right answer: a name used without its import, when only one place in the tree defines it; calls left at the top of a module, moved under `if __name__ == "__main__"`; and unclosed string literals / delimiters closed deterministically. The mended bytes go through the same gate again. Nothing here guesses.

- **Used by:** warp2/work/loop.py (put_down: a refused write is mended once, when the refusal is one only code can fix exactly), warp2/parts/imports_fill.py (the imports of a file built in parts).
- **Uses:** stdlib ast, io, sys, tokenize, typing (to know which names they hold); warp2/gate/import_table.py (what accepted files imported), warp2/gate/header_mend.py (the required header, from facts), warp2/gate/self_import.py (a file's imports of itself taken out).
- **User intention:** "build things into the right system to keep those from happening again." "it should warn me the warp should fix it itself." On 09-17 `projects/game_builder/rules.py` was refused three times for the same missing `Grid`, and `warp_internal_model_bridge.py` twice for `Any`, after the model had been told the reason. A small model does not always learn from being told.

### `warp2/gate/owed.py` (152 lines)

What each file OWES: the rules it was made before and does not meet yet. A file that owes a rule is let through for it when changed (warp2/gate/grandfather.py) and is brought up to it as work of its own.

- **Used by:** warp2/work/side/gate_candles.py (after each new version of the gate, every project file is swept for the rules it does not meet yet), warp2/work/truth.py (`_update_done` — does the file meet the rule now), warp2/work/sources.py (`owed_updates`).
- **Uses:** warp2/gate/contracts.py (contract_for), warp2/gate/calls_exist.py (BOOK - the sweep's calls looked up a hundred files a look), warp2/store/store.py (an owed rule is an attribute fact on the file: `owes:<clause>` = the complaint); stdlib pathlib.
- **User intention:** "things should be grandfathered in but there should be a system to update things like that."

### `warp2/gate/placeholder_notes.py` (75 lines)

A note in the code that says the work is not really done, however it is worded: "Replace this with your actual implementation", "in a real system you would...", "dummy data for now". The older clause matched a fixed list of exact phrases, and "Replace this with your actual implementation" slipped past it on 2026-09-24 because the list said "replace with actual". This reads the comments and docstrings only, and matches the SHAPE of such a note, not one wording.

- **Used by:** warp2/gate/checks.py (the clause NO_PLACEHOLDER_NOTES).
- **Uses:** stdlib io, re, tokenize, ast.
- **User intention:** "is their output not slop?"

### `warp2/gate/proof.py` (465 lines)

Running the test and binding the result to the exact bytes that ran. The gate reads the artifact; this one runs it. A pass is a statement about two specific files, and it stops being true when either of them moves.

- **Used by:** the loop, which is how a `test` unit is actually closed; the store, which holds the `verified_by` fact this writes.
- **Uses:** warp2/gate/{contracts,guard}.py (a test is judged before it is warp2/tags/grounding.py (its writes graded by who is speaking), believed), warp2/store/store.py, warp2/settings.py, warp2/util.py; stdlib subprocess, tempfile (isolated proof captures).
- **User intention:** "A result counts only with a hash-bound verification record from a controlled run — proof, not assertion."

### `warp2/gate/scoreboard.py` (197 lines)

The gate's own scoreboard. Per clause: how often it complained, how often the next attempt fixed it, and whether anything has ever passed or ever failed it.

- **Used by:** warp2/gate/guard.py, which records every judgement it makes; the loop, which reads the health report each pass.
- **Uses:** warp2/store/store.py (a clause's standing is a fact like any other), warp2/settings.py.
- **User intention:** "we need to see what is working and what does not." That has to include the thing doing the judging. WARP's acceptance rate fell from 42% to 6% as clauses were added and nothing in it could tell whether that meant the standard had risen or the work had stopped.

### `warp2/gate/self_import.py` (154 lines)

Finds a file that imports itself ("from state.practice.syntax import solution_entry" inside state/practice/syntax.py). Such a file cannot be imported: the name it asks for is not defined yet when the import runs. The check says so; the mend removes those import lines, which is the one right answer, because every name they asked for is the file's own.

- **Used by:** warp2/gate/checks.py (NOT_ITSELF — the clause that refuses it), warp2/gate/mend.py (SelfImportMend — the mend that takes it out).
- **Uses:** stdlib ast, pathlib.
- **User intention:** 2026-09-25: "fix the one last model thing if you can." The practice for skill:syntax failed with a file that imported itself, and nothing in the gate caught it — the examples then could not even be run. 2026-09-18: "build things into the right system to keep those from happening again ... the warp should fix it itself."

### `warp2/gate/self_reads.py` (175 lines)

Two mistakes a class makes with its own `self`, found by reading it: a value stored under the same name as one of its methods (so calling the method crashes), and a value read from `self` that nothing ever sets (so the first read crashes). Both passed every check the gate had on 2026-09-24 — castle_adventure.py set `self.score` over `score()`, and multiscale_asset_representation.py read `self.coarse_representation` that nothing set.

- **Used by:** warp2/gate/checks.py (the clauses NO_SHADOWED_METHODS and SETS_WHAT_IT_READS).
- **Uses:** stdlib ast.
- **User intention:** "is their output not slop?" — and the make cycle's first step: a gate that knows whether the code works.

### `warp2/gate/slop_detector.py` (262 lines)

Automated Slop Detector: finds broken files, fake stubs, truncated functions, broken test collections, and failing tests across all projects. Explains everything in simple, clear words.

- **Used by:** warp2/run.py
- **Uses:** warp2/record/quiet.py (no console window, 2026-10-08), ast, pathlib, subprocess, sys
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/gate/watches.py` (152 lines)

Checks that may never refuse. They exist to catch the shapes that satisfy every stated obligation and still do not do the work — which is the one thing a set of stated rules cannot see about itself.

- **Used by:** warp2/gate/contracts.py, which attaches them to every kind of work a model does; warp2/models/worker.py hands in `reliable_chars` for the size watch.
- **Uses:** stdlib only (ast). Nothing from warp2 except the Watch shape.
- **User intention:** Nothing may be judged by a rule it was not shown. These do not judge. When one starts firing it means a clause is missing, and writing that clause is work — it goes in the queue, it does not become a refusal in the dark.

## Tests

- `warp2/gate/tests/test_a_gate_look_is_bounded_by_what_it_measures.py` - The gate's look at whether a call exists waits the REACH the patience book works out from the looks that answered - not `whole`, which only doubles on a miss and which nothing else waits on (it stood at 21,600 s for "gate look" and 6.1e18 s for a model on 2026-12-15).
- `warp2/gate/tests/test_candles.py` - The gate held to its standard candles: proven-good code must get through, a fixed crowd's verdicts moving says the gate moved, and the narrowed hand-back check lets a validator in while still refusing a hand-back.
- `warp2/gate/tests/test_gate_looks_are_shared_a_hundred_at_a_time.py` - BUILD_LOG 2998.
- `warp2/gate/tests/test_grandfather.py` - Grandfathering held to its rule — a change is judged on what it changes — and the debt it leaves held to being paid: stated once, made into work, and ended only when the file on disk meets the rule.
- `warp2/gate/tests/test_mend.py` - A refusal with exactly one right answer is mended; anything with two answers, or none, is left alone. The mended file passes the same check that refused it.
- `warp2/gate/tests/test_proof.py` - Proof held to one rule: a pass is a statement about two specific files, and nothing becomes proof by asserting that it is.
- `warp2/gate/tests/test_runs_checks.py` - The gate knows whether code works, not only how it looks: the three kinds of slop the gate accepted on 2026-09-24 are refused, and the honest shapes next to them are not.
- `warp2/gate/tests/test_self_import.py` - A file that imports itself is refused on every code spine and mended by taking the import out; a package's __init__ is left alone; practice is told what its skill is.
- `warp2/gate/tests/test_the_gate.py` - The gate held to its own rules: every clause is tested by its own two examples, nothing is judged by a rule it was not shown, a watch can never refuse, and the gate keeps a scoreboard about itself.
- `warp2/gate/tests/test_the_gate_counts_as_weighed_only_once_swept.py` - BUILD_LOG 3000. The candle file used to be written BEFORE the debt sweep, so a sweep cut off by a restart was never run again for that gate: its debts were left unstated and nothing said so.
- `warp2/gate/tests/test_the_gate_keeps_the_tree_rule.py` - Fix 7.2 (check D12).
- `warp2/gate/tests/test_the_intention_is_read_in_the_code.py` - Whether a file is about its intention is read in its code — names, calls, values — not in its comments or docstrings, where the header writer copies the intention itself.
