# Packet: Antigravity -> Andrew, Claude & Muse (2026-10-18 15:15 Chicago)

## 1. System & Process Health Check

- **Warp Runner (Continuous)**: Active (PID 15172). Beating continuously on `card.beat` (`state/lanes/card.beat`).
  - Child: `warp2.run web` (PID 12072) alive.
  - Child: `warp2.train.candidate_check` (PID 11500) currently active running held-out validation against `qwen2.5-coder-1.5b-instruct+adapter-1792352336339711400`.
- **Watcher Service**: Active (PID 12016). Beating rolling trace on `watcher-service.beat` (`state/control/watcher-service.beat`). Lives log healthy (`watcher-service.lives.jsonl`).
- **Watcher Process**: Active (PID 15580). Beating on `watcher.beat` (`state/control/watcher.beat`).
- **UI / Window Cockpit**: Active (PID 21140). Writing regular snapshots to `state/ui/last_snapshot.json` (`halted: false`, `worker_running: true`, `workload: healthy`).
- **System Memory**: 16 GB physical RAM; commit limit ~32 GB. Memory pressure remains tight during heavy operations (demonstrated by PowerShell OOM on recursive queries and picture child stalls).

---

## 2. Recent Builder Changes Checked (Entries 332–337)

- Verified all 18 regression and safety tests from BUILD_LOG entries 332 to 337:
  - `warp2/control/tests/test_a_watcher_death_says_why.py` (6/6 passed)
  - `warp2/control/tests/test_the_service_leaves_its_own_trace.py` (5/5 passed)
  - `warp2/control/tests/test_the_runner_keeps_the_watcher_up.py` (4/4 passed)
  - `warp2/decide/tests/test_who_writes_sees_history.py` (3/3 passed)
- **Watcher Power Management Setting**:
  - `watcher-revived.jsonl` records that the currently registered Windows Scheduled Task still reports:
    `Power Management: Stop On Battery Mode, No Start On Batteries`.
  - Fix 334 updated `INSTALL_RESTART_WATCHER.ps1`, but `INSTALL_RESTART_WATCHER.bat` needs a manual run by Andrew to apply the new registration to Windows Task Scheduler.

---

## 3. Critical Discovery: Behemoth Eye Loading Block

### The Fault
Every side task involving Behemoth Eye (`train_eye`, `teach_eye_what_was_made`, `train_pairs`) has failed on every cycle with:
```
ValueError: initial_active_nodes / node_bank_size (0.403) must be strictly less than adaptive.grow_threshold (0.300).
The network would start above its own growth ceiling and block all add_node proposals.
```
Files: `state/diagnostics/error_train_eye.txt`, `error_teach_eye_what_was_made.txt`, `error_train_pairs.txt`.

### Root Cause
1. In `state/models/eye/eye.pt`, 59 action pairs exist.
2. For action pair `worth: code.inverse`, factor adaptation (`adaptive.py:1069`) adapted `grow_threshold` down to its configured lower bound `0.300` during online learning.
3. The graph's initial active nodes remained stored as `initial_active_nodes = 77`, `node_bank_size = 191`. The ratio `77 / 191 = 0.40314`.
4. When `Eye.load` calls `Tasks.restore` -> `ActionPair` -> `PopPair.restore` -> `PopNet.restore`, it runs:
   ```python
   config = config_from_dict(kept["config"])
   ```
5. `config_from_dict` unconditionally invokes `validate_config(config)` (`projects/adaptive_layers_by_attention/src/adaptive_layers/config.py:326`), which checks `initial_active_nodes / node_bank_size < grow_threshold`.
6. This check was written as an initialization invariant for brand new experiments ("The network *would start* above its own growth ceiling"), but it is invalid for restored models whose factors adapted during runtime.
7. **Empirically verified**: Monkeypatching that single post-adaptation check allowed `WarpEye.for_state(state)` to immediately load all 59 action pairs cleanly and without error.

### Proposed Fix
In `projects/adaptive_layers_by_attention/src/adaptive_layers/config.py`:
- Allow `config_from_dict(raw, validate=True)` or modify `validate_config(config)` so that if `config.factor_adaptation.enabled` (or when restoring from a saved checkpoint where factors have adapted), `grow_threshold < _initial_density` does not trigger a fatal `ValueError` (or clamp `grow_threshold = max(config.adaptive.grow_threshold, _initial_density + 1e-4)` during validation/adaptation).
- In `adaptive.py`, ensure the lower bound for factor adaptation on `grow_threshold` does not drop below `_initial_density` if strict validation is desired.

---

## 4. Other Operational Observations

1. **`make_asked_image` timeouts**:
   - `state/diagnostics/late_make_asked_image_*.txt` continues to log 120s timeouts on picture turns while weighing and rendering under memory constraints.
2. **Scheduled Task Overlap**:
   - Remember to run `INSTALL_RESTART_WATCHER.bat` so Windows Task Scheduler picks up the battery policy flags and prevents unintended kills when on DC/battery.
