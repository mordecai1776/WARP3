# Project: recursive_self_improvement_lab

**Path:** projects/recursive_self_improvement_lab/_project.md

- **What it is for:** research, simulate, test, and govern candidate recursive self-improvement methods before promoting proven methods into WARP2
- **State:** open
- **Areas:** 11 (6 files present, 55%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| baseline_and_ablation | compare each candidate against the current Warp and ablated variants to identify what caused any gain | `projects/recursive_self_improvement_lab/baseline_and_ablation.py` | no |
| candidate_catalog | define candidate self-improvement strategies, assumptions, prerequisites, expected benefits, and failure modes | `projects/recursive_self_improvement_lab/candidate_catalog.py` | yes |
| held_out_benchmarks | evaluate candidates on tasks and data withheld from their improvement loop | `projects/recursive_self_improvement_lab/held_out_benchmarks.py` | no |
| improvement_measurement | measure capability, reliability, speed, cost, regression, calibration, and generalization rather than self-reported progress | `projects/recursive_self_improvement_lab/improvement_measurement.py` | yes |
| isolated_experiment_sandbox | run candidate improvements against a disposable or versioned Warp copy without mutating the live system | `projects/recursive_self_improvement_lab/isolated_experiment_sandbox.py` | yes |
| live_canary_integration | introduce proven candidates through a narrow canary path with monitoring and automatic fallback | `projects/recursive_self_improvement_lab/live_canary_integration.py` | yes |
| promotion_protocol | define the evidence threshold and review process required before a candidate enters WARP2 | `projects/recursive_self_improvement_lab/promotion_protocol.py` | yes |
| recursive_loop_controls | bound recursion with budgets, stopping rules, depth limits, cycle detection, and human-visible checkpoints | `projects/recursive_self_improvement_lab/recursive_loop_controls.py` | no |
| research_ledger | record hypotheses, experiment configurations, results, failed attempts, evidence, and decisions in the KG | `projects/recursive_self_improvement_lab/research_ledger.py` | no |
| rollback_and_recovery | snapshot candidates, preserve receipts, restore the last known good state, and recover failed experiments | `projects/recursive_self_improvement_lab/rollback_and_recovery.py` | yes |
| safety_and_integrity_gates | prevent self-modification from weakening records, gates, stop controls, provenance, or test integrity | `projects/recursive_self_improvement_lab/safety_and_integrity_gates.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
