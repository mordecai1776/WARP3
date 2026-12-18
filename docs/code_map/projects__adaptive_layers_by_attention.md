# `projects/adaptive_layers_by_attention`

39 files of code (15,475 lines), 5 test files (1,152 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/adaptive_layers_by_attention/check_status.py` (100 lines)

A status checker that parses analysis data to report coverage, goals, and score distributions.

- **User intention:** To provide a comprehensive view of the 'all-analysis-v2' state, focusing on model families and score buckets.

### `projects/adaptive_layers_by_attention/front_rig/__init__.py` (9 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/carried.py` (62 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/centre.py` (58 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/circles.py` (115 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/fixed_fronts.py` (107 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/fronts.py` (93 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/grids.py` (68 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/matrix.py` (90 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/polar_head.py` (55 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/readers.py` (120 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/reading.py` (54 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/report.py` (89 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/run.py` (188 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/wall.py` (127 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/wall_matrix.py` (98 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/front_rig/wall_run.py` (208 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/run.py` (185 lines)

Top-level launcher for the Adaptive Layers test rig, bridging CLI args to modular execution.

- **User intention:** To bootstrap the environment once at import, then delegate specific tasks to subprocesses.

### `projects/adaptive_layers_by_attention/runs/front_rig/wait_for_first_pass.py` (9 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/runs/front_rig/wait_for_second_pass.py` (9 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/runs/front_rig/wait_for_third_pass.py` (9 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/runs/front_rig/wait_for_two.py` (9 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/runs/front_rig/wait_for_wall.py` (9 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/__init__.py` (4 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/__main__.py` (27 lines)

Starts the adaptive layers engine's command-line application when the package is run as a program.

- **Used by:** `python -m adaptive_layers` (the package's command-line start).
- **Uses:** adaptive_layers/cli.py (app — the command-line application).
- **User intention:** The project's own start, kept as it was built. Restored 2026-10-09: the warp's header fix had added `from . import __main__`, a file importing itself, which stopped the program starting (check R2); that version is kept in archive/2026-10-09_self_import_main/.

### `projects/adaptive_layers_by_attention/src/adaptive_layers/adaptive.py` (2,115 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/analysis.py` (3,307 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/automation.py` (528 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/cli.py` (95 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/config.py` (388 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/data.py` (606 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/desktop_gui.py` (2,480 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/flops.py` (45 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/group_graph.py` (264 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/model.py` (1,617 lines)

bring a file up to a rule it was made before

- **Used by:** projects/adaptive_layers_by_attention/front_rig/fronts.py projects/adaptive_layers_by_attention/src/adaptive_layers/trainer.py
- **Uses:** math dataclasses torch adaptive_layers.config adaptive_layers.group_graph
- **User intention:** bring a file up to a rule it was made before (from: practice)

### `projects/adaptive_layers_by_attention/src/adaptive_layers/reports.py` (214 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/trainer.py` (1,428 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/src/adaptive_layers/utils.py` (80 lines)

_(no description in its header)_


### `projects/adaptive_layers_by_attention/tools/plot_run.py` (406 lines)

Plot key training charts from a run directory.


## Tests

- `projects/adaptive_layers_by_attention/_retired_phantom_tests/test_001.py` - 
- `projects/adaptive_layers_by_attention/_retired_phantom_tests/test_002.py` - 
- `projects/adaptive_layers_by_attention/front_rig/tests/test_every_piece_fits_every_other_on_the_wall.py` - 
- `projects/adaptive_layers_by_attention/front_rig/tests/test_the_front_keeps_where_a_value_came_from.py` - 
- `projects/adaptive_layers_by_attention/tests/smoke_test.py` - Smoke test for all session changes.
