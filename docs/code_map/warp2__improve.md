# `warp2/improve`

6 files of code (433 lines), 3 test files (183 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/improve/__init__.py` (17 lines)

The models improving the warp itself. A change to any part of warp2 is written into the self project (projects/_warp_self/), proven in a full copy of the warp with the new part in place, and swapped into the live tree only at the next restart, with the old file archived.

- **Used by:** the modules below, as a package.
- **Uses:** nothing.
- **User intention:** "make sure that the models can improve all the parts of the warp itself they just have to prove the new parts in a project first." He chose: the swap happens at restart, never under a running warp.

### `warp2/improve/home.py` (73 lines)

Where an improvement of the warp lives before it is swapped in: the self project, projects/_warp_self/, holding each candidate at the same path it will have in the tree (projects/_warp_self/warp2/work/loop.py is the candidate for warp2/work/loop.py). And where the list of proven candidates waiting for the restart is kept.

- **Used by:** warp2/improve/{route,proof,promote}.py, warp2/record/guards.py (a path in the self project is not a governed path).
- **Uses:** stdlib pathlib.
- **User intention:** "prove the new parts in a project first".

### `warp2/improve/promote.py` (115 lines)

The swap. A proven candidate waits in state/improve/waiting.jsonl with the digest of its own bytes and of the live file it was proven against. At the next start, before the warp is built, each is swapped in only if both digests still hold; the old file goes to archive/<day>_improved/, and every swap is kept in state/improve/swapped.jsonl.

- **Used by:** warp2/work/loop.py (a proven candidate is put on the waiting list and a restart is asked for), warp2/run.py (at the start of a run, before anything is built, the waiting candidates are swapped in).
- **Uses:** warp2/improve/home.py, warp2/util.py (hashing, atomic writes).
- **User intention:** "prove the new parts in a project first". He chose: swapped in at restart, never under a running warp — the guard's reason (no change to what governs change from inside a run) still holds, because no run is live when the swap is made.

### `warp2/improve/proof.py` (115 lines)

Proves a new version of warp parts: the whole warp's code is copied into a sandbox, the candidate files are put in at their real paths, and the tests that belong to them run there. The live tree is never touched.

- **Used by:** warp2/work/loop.py (improve work: proven before it is kept).
- **Uses:** warp2/record/sandbox.py (a copy of the warp to prove it in), warp2/record/children.py (run_watched — a run bounded by silence), warp2/record/bytecode.py (no stale bytecode in the proof), warp2/improve/proving_tests.py (which tests must pass), warp2/gate/proof.py (TIMEOUT_SECONDS — the same silence bound).
- **User intention:** "they just have to prove the new parts in a project first."

### `warp2/improve/proving_tests.py` (71 lines)

Which tests a new version of a warp part must pass: every test named for it (test_<name>.py, in the warp's own tests and in projects/warp2_checks), any test the model wrote with it, and — for a part that governs change — the whole record and gate suites as well.

- **Used by:** warp2/improve/proof.py.
- **Uses:** warp2/record/guards.py (GOVERNED_PATHS), stdlib pathlib.
- **User intention:** "they just have to prove the new parts".

### `warp2/improve/route.py` (42 lines)

Which kind a unit of work that changes code should be. A change to any part of the warp itself is `improve`: written into the self project, proven in a copy of the warp, and swapped in at the next restart.

- **Used by:** warp2/work/sources.py (derive: a change to the warp becomes improve work instead of being dropped), warp2/work/side/self_repair.py (a broken step's file is offered as improve work, governing parts too).
- **Uses:** warp2/improve/home.py.
- **User intention:** "make sure that the models can improve all the parts of the warp itself".

## Tests

- `warp2/improve/tests/__init__.py` - The tests of the models improving the warp itself.
- `warp2/improve/tests/test_a_revision_that_adds_a_fault_is_not_proven.py` - The warp's own repair lane follows the same rules as every worker: a candidate file with more faults of the known kinds than the live file is not proven (before any test runs), and the sentence a repair has to meet says "at the cause, not by catching the error" and names the rules page.
- `warp2/improve/tests/test_improve.py` - A change to any warp part is improve work; the guard lets a candidate in the self project through but not a trick path; a candidate is proven in a copy of the warp (a good one passes, a bad one fails, the live file is untouched); a proven one is swapped in at start with the old one archived, and refused when the live file changed after the proof.
