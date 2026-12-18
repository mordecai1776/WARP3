# `warp2/parts`

19 files of code (1,768 lines), 7 test files (541 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/parts/__init__.py` (20 lines)

Doing a task in its smallest parts. A file is not asked for whole: its outline, its header, its imports and every function are parts, and each part is done by the smallest thing that can do it — code where code knows the answer, a model for one function at a time where it does not.

- **Used by:** warp2/models/roster.py (hands the worker a PartsBuilder).
- **Uses:** warp2/parts/builder.py.
- **User intention:** "it should also be trying to do every part of a task with smaller or simpler parts." Chosen: per part of the file; file work first, as one general parts system other steps can join later.

### `warp2/parts/atoms.py` (143 lines)

A file broken into its smallest separable parts: every definition, and inside every definition every statement, down to the single statement. Each part carries where it is, how big it is, what names it uses and defines, and its SHAPE — its structure with every name replaced by the place it first appears, so two parts that do the same thing with different names have the same shape.

- **Used by:** warp2/parts/patterns.py (the shapes the whole tree is made of), warp2/parts/web.py (what one part connects to), warp2/work/side/break_down.py (the side step that keeps the tree broken down).
- **Uses:** stdlib ast, hashlib.
- **User intention:** "we need to break down things into as small of parts as we can in order to automate the smallest and divide the work and data to that form ... Every command, action ect, is a extension of a base made of smaller parts combined usually from a common set or series.

### `warp2/parts/blame.py` (168 lines)

Blame that lands on the part. Every judged answer is broken into its functions: each one's SHAPE is counted as judged, and blamed when the gate's complaint names it. And every answer that changed an existing file records which of its parts changed TOGETHER — the groups parts really work in.

- **Used by:** warp2/models/worker.py (every answer the gate judges is counted here, part by part), warp2/parts/web.py (a part's shape record and the parts it changes with), warp2/train/weights.py (a part example of a shape models get wrong weighs more), warp2/work/side/break_down.py (the record goes into the KG).
- **Uses:** warp2/parts/atoms.py (atoms), warp2/gate/grandfather.py (items — the names a complaint lists); stdlib json, pathlib.
- **User intention:** self-improvement "through refining of the smallest parts and how they interact". His retraining rule (2026-09-11): the mistake sets the weight.

### `warp2/parts/body_ask.py` (48 lines)

Asks a model for ONE part of a file: one function or method, with the whole outline shown so it knows what the rest will be. The answer is cut down to that one definition and checked alone.

- **Used by:** warp2/parts/builder.py (each part code cannot write itself).
- **Uses:** warp2/parts/part_check.py; the worker it is handed (its fleet and its fit of text to a model's room).
- **User intention:** "do every part of a task with smaller or simpler parts." A small model writes one function far better than a whole file.

### `warp2/parts/builder.py` (142 lines)

A new file, built part by part, each part by the smallest thing that can do it: the outline by code when code knows it (a test), else by a model; each function by code when code can write it, else by a model, one at a time and checked alone — a refused part is asked again at once, from the other model; the imports and the header by code. The joined file then goes through the whole gate like any other.

- **Used by:** warp2/models/worker.py (a new file is built in parts before it is ever asked for whole), warp2/parts/__init__.py.
- **Uses:** warp2/parts/{piece,skeleton,outline_of_a_test,outline_ask, simple_body,body_ask,imports_fill,header_write,part_check}.py; warp2/parts/from_siblings.py (a part the tree already writes one common way), handed in by warp2/models/roster.py.
- **User intention:** "it should also be trying to do every part of a task with smaller or simpler parts." Per part of the file, file work first.

### `warp2/parts/fold.py` (121 lines)

A view of one file that fits a budget: the part the work is about in full, then the parts nearest to it in full while there is room, and every other part folded to its first line. As the file grows the view folds more of it, a part at a time — never all at once.

- **Used by:** warp2/models/worker.py (Worker.prompt — a file too big to write back is SHOWN in its parts, folded to fit what the model can read).
- **Uses:** stdlib ast; the connection web warp2/parts/web.py makes, handed in by the worker.
- **User intention:** "This should be a smooth system" — "nothing is done in chunks. Everything is done at a gradient that can be weighted or done by exact mathematical principal for the situation." Measured that day: the model asked to connect `curve` in spot/expressible.py was shown the first 15,651 characters of the file — all of it the opening comment — and never saw `curve` at all.

### `warp2/parts/from_siblings.py` (96 lines)

A new part written by code from the COMMON SET: when the tree already has the same part — same name, same parameters — written the same way in more than one place, the new one is written that way too, with its own signature and intention note kept. Only when there is no such common part, or it fails the part's own check, is a model asked.

- **Used by:** warp2/parts/builder.py (PartsBuilder._part — tried after code's own simple bodies and before any model is asked).
- **Uses:** warp2/parts/patterns.py (Patterns.by_sig — every definition called the same way, with its shape), warp2/parts/blame.py (exact — reading one definition back out of its file); stdlib ast, textwrap, pathlib.
- **User intention:** "automate the smallest"; "Every command, action ect, is a extension of a base made of smaller parts combined usually from a common set or series ... that distribution makes a pattern that we can take advantage of"; "take as much load off of everything as possible". Measured that day: 65% of the tree's 46,851 parts share a shape with another part; `Game.done` is written the same way in many of the games.

### `warp2/parts/header_write.py` (68 lines)

The header every file carries — its path, who uses it, what it uses, what it is for and what Andrew intended — written by code from what is known: the path, the imports actually in the file, and the stated intention.

- **Used by:** warp2/parts/builder.py (the last part of every file it builds).
- **Uses:** stdlib ast, textwrap.
- **User intention:** "Each file will also have a header that will have all files that are using said file and what files it uses... The pathway of the file should be at the top of every file." A part no model needs to write.

### `warp2/parts/imports_fill.py` (50 lines)

The imports of a joined file, done by code: every name used and never bound gets the one import it can only mean — typing, the standard library, the one place in the project that defines it, or the one way accepted files have always imported it. A name with no single answer is left for the gate to name.

- **Used by:** warp2/parts/builder.py (after the parts are joined).
- **Uses:** warp2/gate/checks.py (which names have no source), warp2/gate/mend.py (the one import each can only mean).
- **User intention:** "make everything automations." Imports are a part code can do.

### `warp2/parts/outline_ask.py` (43 lines)

Asks a model for the outline of a file only: its imports, and every class and function with its signature, a one-line docstring and a body of `...`. A short answer, easy to check, and it turns one big ask into many small ones.

- **Used by:** warp2/parts/builder.py (when code does not know the outline).
- **Uses:** warp2/parts/skeleton.py; the worker it is handed (its prompt head, its fleet, its reading of answers).
- **User intention:** "do every part of a task with smaller or simpler parts."

### `warp2/parts/outline_of_a_test.py` (61 lines)

The outline of a test file, written by code: import the artifact's public names, and one test per name. No model is needed to know WHICH tests a file needs — only to write what each one checks.

- **Used by:** warp2/parts/builder.py (the outline of a test, when code knows it).
- **Uses:** stdlib ast, pathlib, re.
- **User intention:** "make everything automations, if not action models, if not those bigger models." The outline of a test is an automation.

### `warp2/parts/part_check.py` (61 lines)

One part checked on its own by the gate's own clauses: it parses, it is the part that was asked for, it has a real body, and it leaves nothing unfinished. A part that fails is asked for again at once, alone — rather than the whole file failing later for one function.

- **Used by:** warp2/parts/builder.py (every written part, before it is kept).
- **Uses:** warp2/gate/checks.py (the gate's own clauses), stdlib ast, textwrap.
- **User intention:** "do every part of a task with smaller or simpler parts."

### `warp2/parts/patterns.py` (189 lines)

The distribution of parts across the whole tree: which shapes recur, how often, and one place each is found. A shape that recurs is the "common set" work is built from; a part can be written from a proven sibling of the same shape instead of from nothing.

- **Used by:** warp2/work/side/break_down.py (keeps it current, one changed file at a time), warp2/parts/web.py (a part's same-shaped siblings), warp2/work/sources.py (`parts_to_split` reads the part sizes it states).
- **Uses:** warp2/parts/atoms.py (atoms), warp2/store/store.py (the KG — recurring shapes and every definition's size and shape are stated there); stdlib hashlib, json, pathlib.
- **User intention:** "that distribution makes a pattern that we can take advantage of and to do that to the most we have to start with the smallest parts of everything." "The point of all of that is to take as much load off of everything as possible." Measured that day on projects/: 46,851 parts; 30,407 of them (65%) have a shape found somewhere else too, in 3,948 recurring shapes.

### `warp2/parts/piece.py` (38 lines)

The record of one part of a task: what it was, who did it (code or which model), how many tries it took, and why it was turned down if it was.

- **Used by:** warp2/parts/builder.py.
- **Uses:** stdlib dataclasses.
- **User intention:** "do every part of a task with smaller or simpler parts." The record is what shows which parts code already does and which still need a model.

### `warp2/parts/reach.py` (91 lines)

Which proofs a change can reach. A proof binds an artifact and its test by their bytes, so a change to either one is already seen. A change to a file EITHER OF THEM USES is not: the test still reads as proven while the code under it moved. This finds those — a proven pair, a file it depends on, changed since the pair was last checked — so only they are run again.

- **Used by:** warp2/work/side/proofs.py (ProofStep — the proofs a change can reach are run again, and nothing else).
- **Uses:** warp2/store/store.py (`verified_by` — what is proven and when; `depends_on` — what each file's parts use); stdlib datetime, json, pathlib.
- **User intention:** "how they interact" and "how they work in groups"; and performance — only the tests a change can reach are run.

### `warp2/parts/reliable_size.py` (207 lines)

The size of answer each model has PROVEN it can write: measured from every answer it gave, how big it was and whether it was accepted. A part of a file may grow to that size; past it, a model cannot reliably write it back, so it is asked for in smaller parts.

- **Used by:** warp2/models/worker.py (Worker.do — a file bigger than its model's proven size is asked for in parts, not whole; the size is handed to the gate's watch as `reliable_chars`), warp2/models/roster.py (hands the worker one ReliableSize).
- **Uses:** the journals the loop writes (state/journals/*.jsonl — every `do_work` entry keeps the model's answer and what the worker's gate check said about it), warp2/record/evidence.py (Evidence), warp2/models/fleet.py (Fleet.answer_room — what the roster says a model can write); stdlib json, pathlib.
- **User intention:** "there was a system to break code down to its smallest working separable parts ... then there was supposed to be a limit they could grow to where that limit was their proven reliable size and there should be a check for this in the final common problem sweep of each file."

### `warp2/parts/simple_body.py` (35 lines)

Parts code can write exactly. Today: an `__init__` whose job is to keep what it was given. Each new kind of part code learns to write goes here.

- **Used by:** warp2/parts/builder.py (tried before any model on each part).
- **Uses:** nothing.
- **User intention:** "It should use the smallest and simplest forms of what it has."

### `warp2/parts/skeleton.py` (78 lines)

A file's outline: every class and function with its signature and a body of `...`. It says which parts are still empty, shows one part as it stands, and takes a finished part in its place.

- **Used by:** warp2/parts/builder.py.
- **Uses:** warp2/work/patch.py (the spans of functions and methods, and splicing one in), stdlib ast.
- **User intention:** "do every part of a task with smaller or simpler parts." The outline is what makes a file into parts.

### `warp2/parts/web.py` (109 lines)

The connection web of the part being worked on: what it uses, what uses it (in its file and across the tree), the file-level names it reads, and proven parts of the same shape. It travels with the part, so the model changing it knows what else it touches.

- **Used by:** warp2/models/worker.py (every ask about one part of an existing file is shown the part's web), warp2/parts/fold.py (the parts in the web are the ones opened first).
- **Uses:** warp2/parts/atoms.py (atoms — what the file's parts use and define), warp2/parts/patterns.py (Patterns.siblings — parts of the same shape elsewhere), warp2/store/store.py (`depends_on` facts — who across the tree uses it), warp2/parts/blame.py (what it has changed together with; how its shape has fared).
- **User intention:** the part being worked on "should have a connection web that goes with the part it is working on to tell it what other parts interact with it make sure that is in there."

## Tests

- `warp2/parts/tests/__init__.py` - Package marker for the tests of building a file in parts.
- `warp2/parts/tests/test_blame.py` - Blame held to landing on the part: a complaint that names a function blames that function's shape and nothing else; parts that change together are remembered as a group and shown in the web; a part example of a shape that keeps getting blamed weighs more in training.
- `warp2/parts/tests/test_break_down.py` - The breakdown held to its promises: every part down to one statement, the same shape for the same structure whatever the names, the tree's parts and shapes kept in the KG and cleaned when they go, a part's connection web read from what it really touches, and a split raised for a part past the best proven size and closed when it fits.
- `warp2/parts/tests/test_fold.py` - The folded view held to being smooth: the part the work is about is always whole, nearer parts open before farther ones, and more room opens more of the file a part at a time.
- `warp2/parts/tests/test_from_siblings.py` - A new part written by code from the common set: only when the tree writes it one way in more than one place, with the new part's own signature and intention note kept, and with no model asked.
- `warp2/parts/tests/test_parts.py` - A new file is built in parts: the outline by code when code knows it, each function by code when it can and otherwise by one model at a time, a refused part asked again from the other model, and the imports and header by code.
- `warp2/parts/tests/test_reliable_size.py` - The proven size held to the record: it follows where answers start to fail, one lucky answer proves little, the table is read on and never read again, and a model with no record of its own borrows the crowd's only up to what its roster says it can write.
