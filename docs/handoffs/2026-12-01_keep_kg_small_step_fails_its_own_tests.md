# Found, not mine: KeepKgSmallStep fails both its tests on the PC — 2026-12-01

`warp2/store/tests/test_the_upkeep_checks_the_kg_for_things_not_dehydrated.py` fails both of its
`KeepKgSmallStep(shared).body()` tests under the real pytest on the PC:

- `test_the_upkeep_step_makes_the_check_and_says_what_a_whole_sweep_found`
- `test_a_check_that_fails_is_said_and_the_turns_keeping_stays`

**It is not from the layered-KG work (BUILD_LOG 2499–2502).** Checked directly: the archived copy of
`warp2/store/overgraph.py` from before that work was put back in place and both tests failed identically, then
mine was restored and they failed the same way. Pre-existing on both sides.

Everything else in `warp2/store/tests` and `warp2/tags/tests` passes: **390 passed, 2 failed**.

## Where to start

The failure is inside `KeepKgSmallStep.body()`, which runs `WebTagDesignSearch(tags_dir).run(max_lines=256)` and
then asks `WholeLane` for form 2. The test writes a payload at
`state/store/evidence/00/aa.z` and runs the step inside `turn(600.0)`. Read the step's own BUILD_LOG note
(2410) first — it explains why the lane is asked for form 2 and not form 3, and the measurement behind it.

This step is the one that keeps the KG small, so a step that cannot run is worth more than a test that cannot
pass: check whether it is only the test's setup that has gone stale, or the step itself.
