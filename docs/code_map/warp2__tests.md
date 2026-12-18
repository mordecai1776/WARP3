# `warp2/tests`

0 files of code (0 lines), 16 test files (2,089 lines). Made by `bench/code_map.py` from each file's own header.

## Code

## Tests

- `warp2/tests/__init__.py` - Package marker. Empty on purpose — test modules import what they test directly, so nothing here should ever run at collection time.
- `warp2/tests/test_a_blank_subject_asks_nothing.py` - A unit of work with no thing named must not end the web lane.
- `warp2/tests/test_a_crashed_test_run_is_not_a_pass.py` - BUILD_LOG 607. A pytest that crashed or was cut off has no FAILED line; the old run_tests said ALL TESTS PASSED over it. Now it says INCOMPLETE.
- `warp2/tests/test_a_hung_start_up_test_is_cut_off.py` - BUILD_LOG 661. A start-up test that hangs used to hold the warp's start for ever. Now, in the start-up tests only, a test quiet past its limit is cut off, named, and counted as failed, so the gate ends.
- `warp2/tests/test_a_missing_measure_is_a_no.py` - Fix 7.7: a number filled in where a measure is missing never says yes.
- `warp2/tests/test_a_stack_dump_is_not_a_sign_of_life.py` - BUILD_LOG 1380. The start-up cut-off (BUILD_LOG 661) ends a test that has been quiet past its limit.
- `warp2/tests/test_every_runtime_module_imports.py` - The component tree is wired at its first boundary when every runtime module can be imported. This catches stale paths, missing dependencies, circular imports and renamed entry points before a live lane reaches them.
- `warp2/tests/test_failed_pytest_reports_are_retained.py` - a later passing run cannot replace a failed run's evidence.
- `warp2/tests/test_no_error_is_dropped_without_a_word.py` - Fix 7.6 (check H5): no broad `except: pass` in warp2/ or in the two projects the warp runs every day drops an error without a word — each reports it (swallowed.noted) or says why silence is right.
- `warp2/tests/test_no_test_reaches_the_internet.py` - Fix 7.5 (check H4). No test reaches the internet: a test that tries to look up or connect to anything but this machine is refused at once with a clear error, instead of reading Hugging Face page after page for over 40 minutes.
- `warp2/tests/test_project_files_keep_the_rule.py` - Fix 7.3 (check H2): every project file keeps the tree's rules — the pathway line, the header, a note on every part — unless it is on the grandfathered list (docs/project_rule_debt.json), and a listed file may not get worse than it was let off with.
- `warp2/tests/test_run_tests_reaches_every_project.py` - Fix 7.4 (check H3). RUN_TESTS.bat runs the project tests too — about 130 test files under projects/ never ran, the reader and dead-node fixes' tests among them.
- `warp2/tests/test_the_entry_surface.py` - The commands a person types, held to one rule each: they run on a tree with nothing in it, they say what they found in words, and the stop is reachable without thinking.
- `warp2/tests/test_the_tree_keeps_its_discipline.py` - Two structural laws, enforced mechanically rather than remembered: every file carries its pathway, header and intention notes; and nothing is built that nothing calls.
- `warp2/tests/test_the_window.py` - The page held to three things: it says the true numbers, it fetches nothing, and it never writes to the record.
- `warp2/tests/test_the_wiring_holds.py` - The wiring errors found on 2026-09-18, each held shut: a record read under a name nobody writes, a write refused and swallowed, a value read from a result that never carries it, and a door with no way to open it.
