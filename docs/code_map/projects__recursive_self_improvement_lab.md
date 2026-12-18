# `projects/recursive_self_improvement_lab`

7 files of code (684 lines), 0 test files (0 lines). Made by `bench/code_map.py` from each file's own header.

> Recursive self-improvement research lab.

## Code

### `projects/recursive_self_improvement_lab/__init__.py` (14 lines)

Package root for the recursive self-improvement lab.

- **Used by:** projects/recursive_self_improvement_lab/*.py.
- **Uses:** nothing.
- **User intention:** "research, simulate, test, and govern candidate recursive self-improvement methods before promoting proven methods into WARP3"

### `projects/recursive_self_improvement_lab/candidate_catalog.py` (140 lines)

define candidate self-improvement strategies, assumptions, prerequisites, expected benefits, and failure modes

- **Used by:** nothing yet; written for its work unit
- **Uses:** os sys importlib inspect
- **User intention:** define candidate self-improvement strategies, assumptions, prerequisites, expected benefits, and failure modes (from: stated)

### `projects/recursive_self_improvement_lab/improvement_measurement.py` (177 lines)

measure capability, reliability, speed, cost, regression, calibration, and generalization rather than self-reported progress

- **Used by:** projects/recursive_self_improvement_lab/promotion_protocol.py.
- **Uses:** typing, time, sys, os, numpy, pandas.
- **User intention:** measure capability, reliability, speed, cost, regression, calibration, and generalization rather than self-reported progress (from stated)

### `projects/recursive_self_improvement_lab/isolated_experiment_sandbox.py` (73 lines)

run candidate improvements against a disposable or versioned Warp copy without mutating the live system

- **Used by:** nothing yet — it is new.
- **Uses:** os, sys, logging, projects.recursive_self_improvement_lab.warp_copy.
- **User intention:** run candidate improvements against a disposable or versioned Warp copy without mutating the live system (from stated)

### `projects/recursive_self_improvement_lab/live_canary_integration.py` (108 lines)

introduce proven candidates through a narrow canary path with monitoring and automatic fallback

- **Used by:** nothing yet — it is new.
- **Uses:** projects.recursive_self_improvement_lab.
- **User intention:** introduce proven candidates through a narrow canary path with monitoring and automatic fallback (from stated)

### `projects/recursive_self_improvement_lab/promotion_protocol.py` (68 lines)

define the evidence threshold and review process required before a candidate enters WARP3

- **Used by:** nothing yet — it is new.
- **Uses:** recursive_self_improvement_lab.
- **User intention:** define the evidence threshold and review process required before a candidate enters WARP3 (from stated)

### `projects/recursive_self_improvement_lab/rollback_and_recovery.py` (104 lines)

snapshot candidates, preserve receipts, restore the last known good state, and recover failed experiments

- **Used by:** nothing yet — it is new.
- **Uses:** projects.recursive_self_improvement_lab.snapshot, projects.recursive_self_improvement_lab.receipt, projects.recursive_self_improvement_lab.recovery.
- **User intention:** snapshot candidates, preserve receipts, restore the last known good state, and recover failed experiments (from stated)

## Tests

