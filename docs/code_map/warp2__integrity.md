# `warp2/integrity`

9 files of code (1,177 lines), 10 test files (699 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/integrity/__init__.py` (15 lines)

Looking at the work after it is done. The twin scores, what they catch, and the root-cause probing that follows a measured weakness.

- **Used by:** the loop, which looks at what it just made; the test suite.
- **Uses:** nothing at import time, by design.
- **User intention:** Self-analysis is not a grade. It is a magnitude and a set of named failures, so the system can say what is likely wrong rather than how it feels about itself.

### `warp2/integrity/agree.py` (236 lines)

Judgements about the same bytes, kept together: who said it, what they judged, how far apart they are, and the refusal when one judge changes its answer about evidence that did not change.

- **Used by:** warp2/work/loop.py (a judgement is recorded through it), warp2/run.py (`agree`).
- **Uses:** warp2/store/store.py, warp2/util.py, warp2/settings.py.
- **User intention:** Every judgement must be attributable and no single opinion settles anything. THE NUMBER THIS FILE EXISTS FOR. WARP's scoring subsystem recorded 115 scores over 34 subjects that more than one scorer looked at — every scorer seeing the IDENTICAL bytes, confirmed by a matching fingerprint on every row. The confidence spread across those scorers had a **median of 815 out of 1000**, a mean of 564, and was 500 or more on 20 of the 34. Two judges on the same bytes, typically 815 points apart.

### `warp2/integrity/deepen.py` (150 lines)

Root-cause probing on a measured weakness. It produces hypotheses and what would settle each one — never a change, never a background watcher.

- **Used by:** the loop, when something it made comes back failing; a person, through `python -m warp2.run why <thing>`.
- **Uses:** warp2/integrity/twin.py, warp2/store/store.py (read only), warp2/settings.py.
- **User intention:** Diagnostic probing on measured weakness, without mutating anything and without spawning a watcher. A guess that says how to test itself is worth something; a guess that acts on itself is a second unaccountable writer.

### `warp2/integrity/discipline.py` (162 lines)

The per-file rules every WARP3 source file keeps: the pathway on the first line, the five header fields, and an intention note on every function and class, at any depth (methods and parts inside parts too). One copy of the rules, read by the test suite and by the running machine.

- **Used by:** warp2/integrity/source_watch.py (changed files, checked at the runner's start), warp2/tests/test_the_tree_keeps_its_discipline.py (the whole tree, checked by the suite), warp2/gate/checks.py (the same rules for every file the gate lets in).
- **Uses:** stdlib ast, pathlib; warp2/integrity/silence.py (silent_handlers — an error dropped without a word, fix 7.6).
- **User intention:** "Intention notes of what a part of the code is meant to do and why it is there ... will be on every part of the code ... Each file will also have a header that will have all files that are using said file and what files it uses." Andrew, 2026-09-18: "build things into the right system to keep those from happening again." Files written 09-15..17 broke these rules and nothing noticed until a person ran the suite; the machine now checks every changed file itself.

### `warp2/integrity/project_debt.py` (112 lines)

The project files that broke the tree's rules when the list was made, grandfathered with how many problems each had (docs/project_rule_debt.json). A file not on the list must keep the rules; a listed file may not get worse; the list only shrinks as files are mended; and one listed file at a time — the one with the most problems — is the next to be mended.

- **Used by:** warp2/integrity/source_watch.py (ChangedSourceCheck — one listed file offered to be mended each sitting, and the list settled), warp2/tests/test_project_files_keep_the_rule.py (the suite).
- **Uses:** warp2/integrity/discipline.py (header_problems, bare_parts — the tree's own rules), warp2/util.py (atomic_write_bytes); stdlib json, pathlib.
- **User intention:** grandfather what is already there, "but there should be a system to update things". Fix plan 7.3 (check H2): 312 project files broke the header or note rules on 2026-10-15.

### `warp2/integrity/runtime_audit.py` (57 lines)

Evidence-only audit of KG claims against the live WARP3 runtime.

- **Used by:** warp2/overview.py
- **Uses:** the standard library only
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/integrity/silence.py` (67 lines)

Finds every broad `except` (bare, Exception or BaseException) whose whole body is `pass` and that gives no reason — no comment on the `except` line or inside it. Such a handler drops an error without a word.

- **Used by:** warp2/integrity/discipline.py (check — the tree's rules, read by the suite and by the changed-files check at each start), warp2/tests/test_no_error_is_dropped_without_a_word.py.
- **Uses:** stdlib ast, pathlib.
- **User intention:** no silent degradation. Fix plan 7.6 (check H5): 226 such handlers in warp2/ and the two projects the warp runs every day; each now reports (warp2/record/swallowed.py) or says why silence is right.

### `warp2/integrity/source_watch.py` (205 lines)

Which of WARP3's own files changed since the last sitting, and whether each still keeps the tree's rules. A file that does not is written down, shown to Andrew, and offered as work. Source that changed with no build log entry is said too. And each sitting, the grandfathered project file with the most problems is offered to be mended (fix 7.3).

- **Used by:** warp2/run.py (`go`: once at the start of every sitting, through the pathway, as `check_changed_source`).
- **Uses:** warp2/builders/ (last_good, scores, entries — BUILD_LOG 1005), warp2/integrity/discipline.py (the rules), warp2/integrity/project_debt.py (the grandfathered project files, mended one a sitting), warp2/work/queue.py (work offered to fix a file), warp2/ask/thread.py (telling Andrew), warp2/util.py.
- **User intention:** "build things into the right system to keep those from happening again." Between 09-15 and 09-17 about fifty files changed. Twenty-seven lost their headers, six parts lost their intention notes, and none of it reached the build log. Nothing noticed until a person ran the suite. Every change now passes through here the next time the runner starts — and the runner restarts on every source change (see `_Reload` in warp2/run.py).

### `warp2/integrity/twin.py` (173 lines)

The twin scores. How complex a thing is, how sure we are it is right, and the risk that follows from both — plus the named failures they catch.

- **Used by:** the loop, after anything is built; warp2/integrity/deepen.py.
- **Uses:** stdlib ast, math, warp2/settings.py. Nothing from the store — a thing is judged on what it IS, not on what is recorded about it.
- **User intention:** Twin scores, and a continuous magnitude rather than a pass or a fail. A big gap between what the maker declared and what the thing measures is overconfidence, and overconfidence is itself a caught failure.

## Tests

- `warp2/integrity/tests/__init__.py` - Makes the integrity tests a package. Empty on purpose.
- `warp2/integrity/tests/test_agreement.py` - Holds agreement to the number WARP had and never read: on the 34 subjects more than one of its scorers looked at, the median confidence spread was 815 out of 1000, on identical bytes.
- `warp2/integrity/tests/test_batch_write_parts_noted.py` - BUILD_LOG 703 put new parts (journal sync_now, store writing_many) between an older part and the "Intention" comment above it, so Journal._rotate_if_needed and store._stamp_digest lost their notes and the warp's own change check said so at start-up (2026-10-26 14:25 UTC).
- `warp2/integrity/tests/test_every_method_has_a_note.py` - Fix 7.1 (check H1). The rule check looks at every function and class in a file — methods and parts inside parts too — not only the top level, where 359 methods in warp2/ had no intention note and nothing noticed.
- `warp2/integrity/tests/test_looking_at_the_work.py` - The twin scores and the probing, held to what makes them useful: two numbers rather than a grade, a risk that follows from both, and a guess that says how to settle itself.
- `warp2/integrity/tests/test_new_parts_noted_1029.py` - BUILD_LOG 894, 905-911 added parts with no intention note (front.py, rule_scores.py, worst_first.py, true_image_choice.py, graph_play paper.py and play.py) and two files with a short header; the warp's own change check said so at start-up (2026-10-29 07:58 and 08:40 UTC).
- `warp2/integrity/tests/test_project_debt.py` - Fix 7.3 (check H2).
- `warp2/integrity/tests/test_source_watch.py` - A changed source file that breaks the tree's rules is caught at the next start: written down, told to Andrew, and offered as work. The first start only records; an unchanged tree says nothing.
- `warp2/integrity/tests/test_the_files_the_runner_named_keep_the_discipline.py` - check_changed_source (2026-12-04 07:06 and 09:02 UTC) named eleven parts "breaking" (and the tree test two more): eleven functions with no intention note and two files with no header.
- `warp2/integrity/tests/test_the_flagged_files_keep_his_header_and_notes.py` - BUILD_LOG 2703 - check_changed_source (seq 24150) named three files as breaking: growing.py's two `change` parts had no intention note, and two house tests had headers without the padded field names.
