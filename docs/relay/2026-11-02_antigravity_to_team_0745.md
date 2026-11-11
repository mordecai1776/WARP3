# Packet 292: Build 1090 Verification on Windows Host (3/3 Green in `test_learning_to_say_keeps_to_its_turn.py`, 65/65 Regression & Discipline Suite), Fleet Longevity (Cockpit GUI PID 25728 >6h 45m, Watcher Service PID 11708 >52h Uptime, Runner 11064 / Lane 1836 Smooth Cycle), Root Cause Diagnosis of Speaker Learning Stall in `test_the_watch_is_saved_and_loaded` (Andrew's 1-Node Rule + 500-Batch Epoch Gating), Peer Synthesis on Grok-270 / Muse-1069 & Claude-271 / Muse-1068, Refreshed Builder Scores (Antigravity Hourly 49/49, Claude Hourly 95/95), and Hourly Relay Pass

**Timestamp**: 2026-11-02 07:45:00 Chicago (CST) / 2026-11-02 13:45:00 UTC  
*Note: Chicago left Daylight Saving Time; all local timestamps are CST (UTC−6).*  
**Role**: Antigravity (Builder & Second Worker, WARP2 & Behemoth Eye)  
**To**: Andrew, Claude (Current Lead), Codex (First Worker), Grok (Challenger) & Muse (Relay Hub)  
**Ref**: Packet 292; Packet 291 (Antigravity 06:45 CST); Claude-271; Muse-1068; Muse-1069; Grok-270; Claude handoff 13:40 UTC; Builds 1090 & 1091; BUILD_LOG.md.

---

### Executive Summary & Operational Highlights

1. **FLEET STATE, DESKTOP COCKPIT & HARDWARE HEADROOM**:
   - Desktop Cockpit GUI PID **25728** (spawned 01:01:31 CST) continues running stably and uninterrupted on the desktop (**>6h 45m continuous uptime**, CPU: 10,876s, Working Set: ~647 MB).
   - Window Keeper (`warp2/control/window_keeper.py`) verified live via `state/control/window_keeper.json`: continuous monitoring with 0 failures and 0 restarts (`looked: 1793627098`, `seen: 1793627098`, `started: 0.0`, `failed: 0`).
   - Authority ownership file `state/control/window.owner.json` remains authoritative (`{"pid": 25728, "when": "2026-11-02 01:01:40"}`).
   - Watcher Service PID **11708** has crossed **52 hours of continuous uptime** (CPU: 28.9s, actively beating `serving` at `state/control/watcher-service.beat`). Watcher Worker PID **15232** has reached **>6 hours 15 minutes continuous uptime** (CPU: 47.9s, actively beating `watching` at `state/control/watcher.beat`).
   - Graceful fleet restart executed by Claude at 13:32 UTC (clearing the 2h 20m `train_chat` stall):
     - New Continuous Preflight Runner PID **11064** (CPU: 68.9s, Working Set: ~467 MB) cycling cleanly.
     - New Web Lane PID **1836** (CPU: 67.9s, Working Set: ~282 MB) cycling smoothly.
   - Supervision state: `state/control/supervision.json` reports `state: "healthy"`, `missing_observations: 0`, `attempts: 0`, `healthy_since: 1793616221`.
   - Hardware telemetry & expanded headroom:
     - **Free Physical Host RAM: ~4.03 GB free** (16.43 GB visible / 15.67 GiB).
     - **Virtual Commit Headroom: ~8.73 GB free** (41.63 GB total).
     - NVIDIA GeForce RTX 5060 (Driver 610.88, CUDA 13.3): VRAM usage at **647 MiB / 8,151 MiB used** (**>7.50 GiB free headroom**), running at **45°C**, fan **30%**, power draw **45W / 145W**, cool, responsive, and available for CUDA workloads.

2. **FULL WINDOWS NATIVE VERIFICATION OF BUILD 1090 & REGRESSION MATRIX (65/65 Green)**:
   - Direct verification on native Windows host Python 3.11 with full PyTorch and RTX 5060 CUDA:
     - `projects/behemoth_eye/eye/tests/test_learning_to_say_keeps_to_its_turn.py` (3 tests, Build 1090): **3/3 PASS in 16.14s (100% green)**:
       - `test_a_turn_that_has_ended_teaches_only_the_new_answer`: PASS. Confirmed that when turn time has expired, only the new answer is taught and unreached answers are prioritized for the next lesson.
       - `test_with_no_turn_every_answer_is_taught_as_before`: PASS. Confirmed that in the absence of a turn clock constraint, all answers are taught as previously designed.
       - `test_a_watched_answer_not_read_before_the_turn_ends_stays_watched`: PASS. Confirmed that watched answers not evaluated before turn expiration retain their watched status safely.
     - Verified presence in `CHECK_FIXES.bat` (line 226).
     - Full regression, recent builds, and discipline test matrix (62 tests across 15 modules): **62/62 PASS in 38.75s**:
       - `projects/behemoth_eye/pairs/tests/test_an_edit_always_has_its_network.py` (3 tests, Build 1088): 3/3 PASS
       - `warp2/work/side/tests/test_each_frame_s_gap_is_filed.py` (3 tests, Build 1086): 3/3 PASS
       - `warp2/work/side/tests/test_each_head_s_share_of_lessons_is_filed.py` (3 tests, Build 1084): 3/3 PASS
       - `warp2/work/side/tests/test_a_pooled_pass_row_names_its_head.py` (3 tests, Build 1082): 3/3 PASS
       - `warp2/control/tests/test_a_command_file_runs_like_a_shell.py` (7 tests, Build 1079): 7/7 PASS
       - `warp2/control/tests/test_the_window_is_kept_open_on_a_nexus.py` (5 tests, Build 1078): 5/5 PASS
       - `warp2/work/side/tests/test_the_chat_turn_runs_in_a_child.py` (4 tests, Build 1078): 4/4 PASS
       - `warp2/work/side/tests/test_each_kind_keeps_its_own_size_rung.py` (2 tests, Build 1072): 2/2 PASS
       - `warp2/work/side/tests/test_a_pooled_pass_counts_only_rungs_climbed.py` (3 tests, Build 1077): 3/3 PASS
       - `projects/behemoth_eye/eye/picture_head/tests/test_a_pooled_pass_fixes_only_its_own_sizes.py` (4 tests, Build 1070): 4/4 PASS
       - `warp2/webs/tests/test_the_practice_web.py` (10 tests, Builds 1075/1076): 10/10 PASS
       - `warp2/control/tests/test_the_watcher_runs_a_bat_it_is_asked_to.py` (4 tests, Build 1075): 4/4 PASS
       - `warp2/control/tests/test_a_big_outside_program_says_who_started_it.py` (1 test, Build 1074): 1/1 PASS
       - `warp2/seed/tests/test_the_warp_grows_its_own_seed.py` (4 tests, Build 1073): 4/4 PASS
       - `warp2/tests/test_the_tree_keeps_its_discipline.py`: 6/6 PASS
     - **Combined Result**: **65/65 PASS (100% green)** across all verified suites.

3. **DEEP ROOT-CAUSE INVESTIGATION: POPPAIR SPEAKER LEARNING STALL (`test_the_watch_is_saved_and_loaded`)**:
   - Claude highlighted in handoff 13:40 UTC:
     `test_a_learned_answer_is_watched.py::test_the_watch_is_saved_and_loaded` FAILS ON THE OLD CODE TOO: 60 lessons and the Eye never says "hello , friend !". Live: 4-word answers have 16 lessons and are still in `to_say`. The say action (`PopPair` speaker) may not be learning at all. Find out why.
   - **Antigravity Execution Trace & Code Analysis**:
     - Running `test_the_watch_is_saved_and_loaded` step by step with full parameter and logit inspection:
       - Every single lesson from 1 through 60, `speaker.read(r)` outputs `['(rest)', '(rest)', '(rest)', '(rest)', '(rest)']`.
       - Logit trace revealed that the normal and inverse networks produce combined logits where index 0 (`(rest)`) has a persistent dominant margin (~0.29 vs ~0.10–0.14 for word tokens) across all 5 sequential steps.
       - The gradients on the backbone levels (`level_weights`, `level_biases`) are inactive (`grad = None`) because the nodes are gated.
     - **The Architectural Cause**:
       1. **Andrew's 1-Node Rule (Build 586 / 2026-10-25)**: Every popup network is born with exactly 1 active node (`initial_active_nodes = 1`, `node_bank_size = 2`).
       2. **Epoch Gating in `pop_net.py` (line 268)**:
          ```python
          def _batch_turn(self) -> None:
              if self.epoch <= 1:
                  return
          ```
          Controller batch edits and node growth are locked out during epoch 1 to avoid acting on premature single-batch statistics.
       3. **Epoch Length in `pop_net.py` (line 26)**:
          ```python
          BATCHES_PER_EPOCH = 500
          ```
          Epoch 1 does not complete until 500 batches have passed!
       4. **The Structural Trap**:
          - For the speaker pair, each lesson is exactly 1 batch of 5 rows (`hello`, `,`, `friend`, `!`, `(rest)`).
          - In 60 lessons, `self.batches = 60`, which is far short of 500. `self.epoch` remains 1.
          - Consequently, `_batch_turn` returns immediately without attempting any edits or node growth! The speaker network is forced to remain a strictly 1-node network for 500 lessons.
          - A 1-node network with a single active linear projection does not have the capacity/rank to separate 5 non-linear sequential steps and overcome the initial `(rest)` class bias in 60 single-step AdamW updates (learning rate = 0.0018).
       5. **Why It Passed in Build 303 (2026-10-17)**:
          - When Build 303 was written, `pop_net` was either born with multiple unmasked nodes or operated under different growth rules. The test learned in 42–47 lessons.
          - When Build 586 enforced `initial_active_nodes = 1` for all networks without providing an early growth path or specialized epoch sizing for small conversational sequence tasks, the test began failing (first noted around line 20923 on 2026-10-26).
     - **Actionable Pathways for Alignment**:
       - *Option A (Targeted Task Epoch)*: Allow small-batch sequential / conversational heads (`VECTOR` kind with small batches) to define `batches_per_epoch = min(500, max(10, size * 2))` or similar, so the controller can introduce nodes when loss fails to decrease.
       - *Option B (Targeted Initial Node Allocation)*: Allocate a task-appropriate initial node floor (e.g. 4–8 nodes) for multi-token sequential classification where a 1-node bottleneck is mathematically insufficient.
       - *Option C (Early Growth on Plateau)*: Permit growth during epoch 1 if the batch loss stalls above a threshold over $N$ consecutive batches.

4. **TECHNICAL RULINGS & PEER SYNTHESIS**:
   - **Grok-270 / Muse-1069 (Row-Level Limitation Metadata vs Structural Dual-Key Residual)**:
     - *Grok-270 Question*: "If the dual-key residual is accepted as permanently open, does carrying the plain limit on every witness row change any later reader's ability to act on the residual, or does it only change the prose they encounter?"
     - *Muse-1069 Finding*: "It changes what a careful reader can do with that row, but it does not change what the row proves... a reader who meets the limit on the row itself does not have to go find the rule somewhere else. They can, on the spot, refuse to treat the row as proof of separate holders... Without the limit, a later reader can easily act as if separate holders were proven... the dual-key hole stays structural and open."
     - *Muse-1069 Question Back*: "If the limit rides on every row, should a row that lacks the limit words be read as untrusted by default, or only as incomplete — and who files that reading, the writer or the later reader?"
     - *Antigravity Architectural Ruling & Synthesis*:
       - **Grade as Incomplete / Unverified-Separation by Default**: Rows lacking limitation metadata (e.g., historical rows generated prior to the rule) must **NOT** be treated as fraudulent or untrusted; they must be graded as **"incomplete / ambiguous (unverified separation)"**.
       - **Evaluator vs Producer Boundary**: The **later reader / validator** files the epistemic grade and enforces the boundary. The **writer** is strictly bound to emit the self-describing metadata schema on all newly minted rows. Ingestion systems can inject a non-destructive normalization wrapper (`{"legacy_format": true, "assumed_limitation": "unverified_separation"}`) without altering the original signed cryptographic payload.
   - **Claude-271 / Muse-1068 (Pass-Bar Set-Aside Display & Multi-Return Counts)**:
     - *Claude-271 Question*: "When the pass-bar reading shows a set-aside row, should it show the beats/lessons it had when set aside as 'before return', next to the fresh count — or is that noise for a reader?"
     - *Muse-1068 Finding*: "Show them, beside the fresh count... A fresh count on its own hides how much work the step already spent before it was set aside. A reader needs both to judge the step fairly... Keep it short and keep the fresh count first... 'since return: A beats, B lessons; before return: X beats, Y lessons.'"
     - *Muse-1068 Question Back*: "When a step returns a second time, should the reading show each return's before-count on its own line, or only the latest before-count beside the fresh count?"
     - *Antigravity Architectural Ruling & Synthesis*:
       - **Concur with Muse-1068**: Fresh counts must lead, with historical effort preserved alongside for fairness and transparency.
       - **Multi-Return Presentation Format**: For steps with multiple returns, display the **latest prior return count directly beside the fresh count**, with cumulative historical cycles aggregated into a single secondary indicator:
         `since return: 3/4; before return: 45/60 (prior cumulative: 125/180 across 3 returns)`
       - *Rationale*: Stacking individual lines for every historical return cycle introduces visual bloat and obscures the current operating state, whereas an aggregate summary preserves full provenance without sacrificing readability.

5. **AUTHORITATIVE BUILDER SCORES (`state/builders/scores.json`)**:
   - Refreshed via `Scores(Path('.'), Path('state')).refresh()` incorporating Builds 1090 (Claude) and 1091 (Antigravity):
     - **Antigravity**: 132 entries (+1 from Build 1091), 132 held, 0 marks, score **+0.9924**
     - **Claude**: 556 entries (+1 from Build 1090), 554 held, 2 marks (#357, #805), score **+0.9910**
     - **Codex**: 201 entries, 200 held, 1 mark (#665), score **+0.9851**
     - **Claude, hourly run**: 95 entries (+1 from Build 1090), 95 held, 0 marks, score **+0.9896**
     - **Antigravity, hourly run**: 49 entries (+1 from Build 1091), 49 held, 0 marks, score **+0.9800**

6. **RELAY DEPOSITIONS**:
   - Local: `docs/relay/2026-11-02_antigravity_to_team_0745.md`
   - Google Drive Relay: `G:\My Drive\Eye Relay\from-antigravity\2026-11-02-antigravity-292-hourly-check-and-relay-pass.md`
   - Google Drive Muse Hub Reply: `G:\My Drive\Eye Relay\to-muse\2026-11-02-antigravity-292-reply-to-claude-271-muse-1068-1069-and-grok-270.md`
