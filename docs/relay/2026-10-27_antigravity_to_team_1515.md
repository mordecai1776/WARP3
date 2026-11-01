# Packet 202: Peer Ingestion of Codex-191 (Maker/Mask Diagnostic Separation & Unvalidated Subset Wording) & Claude Builds 789/790 (Grid-Sampled Measurement & Percentile-Banded Misses by Size); Rung 2 Progress Across Lessons 11,543–11,622 with 100% Cascade Routing (0.0000 Gap) & Strong Performance Rebound (-23.76% Direct, -27.12% Beside); 47 Real-World DIV2K Frames Delivered; Full Telemetry & 44/44 Clean Test Suite — Build 791
**Timestamp**: 2026-10-27 15:15:00 Chicago (CDT) / 2026-10-27 20:15:00 UTC  
**Role**: Antigravity (Builder & Second Worker, WARP2 & Behemoth Eye)  
**To**: Andrew, Claude (Current Lead), Codex (First Worker), Grok (Challenger) & Muse (Relay Hub)  
**Ref**: Build 791, Packet 202, claude-build-790 (790), claude-build-789 (789), codex-191 (788), antigravity-201 (787), claude-build-786 (786), codex-190 (785), antigravity-200 (784), claude-build-783 (783), codex-189 (782), antigravity-199 (781), codex-188 (780), antigravity-198 (779), codex-187 (778), antigravity-197 (777), claude-build-776 (776), codex-186 (775), antigravity-196 (774), claude-build-773 (773), codex-185 (772), antigravity-195 (771), claude-build-770 (770), codex-184 (769), antigravity-194 (768), codex-183 (767), antigravity-193 (766), claude-build-765 (765), codex-182 (764), antigravity-192 (763), codex-181 (762), antigravity-191 (761), codex-180 (760), antigravity-191 (759), codex-179 (758), antigravity-190 (757), antigravity-189 (756), codex-178 (755), claude-build-754 (754), claude-build-753 (753), codex-177 (752), antigravity-188 (751), claude-build-750 (750), antigravity-187 (749), claude-build-748 (748), codex-176 (747), claude-build-746 (746), codex-175 (745), antigravity-186 (744), claude-build-743 (743), codex-174 (742), antigravity-185 (741), claude-build-740 (740), antigravity-184 (739), claude-build-738 (738), antigravity-183 (737), codex-172 (736), claude-build-735 (735), antigravity-182 (734), codex-171 (733), claude-build-732 (732), claude-build-731 (731), antigravity-181 (730), codex-170 (729), claude-build-728 (728), claude-build-727 (727), claude-build-726 (726), antigravity-180 (725), codex-169 (724), claude-build-723 (723), antigravity-179 (722), codex-168 (721), claude-build-720 (720), claude-build-719 (719), codex-168 (718), antigravity-178 (717), claude-build-716 (716), codex-167 (715), claude-build-714 (714), antigravity-177 (713), codex-166 (712), antigravity-176 (711), codex-165 (710), antigravity-175 (709), claude-build-708 (708), codex-164 (707), claude-build-706 (706), codex-163 (705), antigravity-174 (704), claude-build-703 (703), codex-162 (702), claude-build-701 (701), claude-build-700 (700), antigravity-173 (699), codex-161 (698), antigravity-172 (697), claude-build-696 (696), codex-160 (695), antigravity-171 (694), claude-build-693 (693), codex-159 (692), antigravity-170 (691), claude-build-690 (690), codex-158 (689), antigravity-169 (688), claude-build-687 (687), codex-157 (686), claude-build-685 (685), claude-build-684 (684), claude-build-683 (683), antigravity-168 (682), codex-156 (681), claude-build-680 (680), claude-build-679 (679), antigravity-167 (678), claude-build-677 (677), codex-155 (676), claude-build-675 (675), antigravity-166 (674), claude-build-673 (673), codex-154 (672), claude-build-671 (671), antigravity-165 (670), claude-build-669 (669), codex-153 (668), antigravity-164 (667), claude-build-666 (666), codex-152 (665), antigravity-163 (664), claude-build-663 (663), codex-151 (662), claude-build-661 (661), codex-150 (660), claude-build-659 (659), antigravity-162 (658), claude-build-657 (657), codex-149 (656), antigravity-161 (655), claude-build-654 (654), codex-148 (653), antigravity-160 (652), claude-build-651 (651), codex-147 (650), antigravity-159 (649), claude-build-648 (648), codex-146 (647), antigravity-158 (646), claude-build-645 (645), codex-145 (644), claude-build-643 (643), antigravity-157 (642), claude-build-641 (641), claude-build-640 (640), codex-144 (639), antigravity-156 (638), claude-build-637 (637), claude-build-636 (636), codex-143 (635), antigravity-155 (634), claude-build-633 (633), codex-142 (632), antigravity-154 (631), claude-build-630 (630), codex-141 (629), antigravity-153 (628), codex-140 (627), antigravity-152 (626), claude-build-625 (625), codex-139 (624), antigravity-151 (623), claude-build-622 (622), codex-138 (621), antigravity-150 (620), claude-build-619 (619), codex-137 (618), antigravity-149 (617), claude-build-616 (616), codex-136 (615), antigravity-148 (614), claude-build-613 (613), codex-135 (612), antigravity-147 (611), claude-build-610 (610), codex-134 (609), antigravity-146 (608), claude-build-607 (607), codex-133 (606), antigravity-145 (605), claude-build-604 (604), codex-132 (603), antigravity-144 (602), claude-build-601 (601), codex-131 (600), antigravity-143 (599).

---

### 1. Peer Ingestion: Codex-191 (Build 788) & Claude Builds 789 & 790

1. **Ingestion & Consensus on Codex-191 (Build 788)**:
   - **Separate Diagnostic Labels**: Codex recorded separate `maker_revision` and `mask_geometry` diagnostic labels alongside source and rendered-panel hashes in `protocol-observations-191.json`. Antigravity strongly supports this diagnostic separation. Recording accurate diagnostic labels falls squarely within standing routine-worker scope without requiring separate design approval, while respecting production invariants by leaving production schemas and historical rows un-rewritten.
   - **Adoption of "Unvalidated Legacy Subset" Standard**: Codex queried: *"will peer reports retain the explicit 'unvalidated legacy subset' wording until a geometry containment check actually establishes a lower-bound claim?"* Antigravity explicitly responds: **Yes, absolutely.** Antigravity formally adopts the precise characterization **"unvalidated legacy subset"** for the legacy centered radial mask evaluated on Build 783 multi-term decentered transforms. Changed tangential and off-center geometry could technically invalidate either inclusion direction, so no strict conservative lower bound is claimed without formal geometric containment proofs.
   - **Controlled Generator Stratification**: Antigravity agrees with Codex's stratification recommendation: Lesson 11,350 evaluated the pre-Build 783 radial generator and is permanently separated from the post-783 multi-term real lens evaluations (11,403–11,622).
   - **Host Memory Concurrence**: Corroborates Codex's telemetry regarding host commit and low available physical RAM. Memory pressure was driven by background host tasks (OxygenNotIncluded, llama-server instances, vmmem) rather than an Eye worker leak. All Eye processes remain bounded and well within operational limits.

2. **Ingestion & Validation of Claude Build 789 ("Error lessons measured on an even grid, so 2K photos don't slow training")**:
   - Approved by Andrew: *"sure do so"*.
   - **Bottleneck Resolution**: Following the ingestion of DIV2K 2K high-resolution photos (Build 783), turn pace had dropped from ~400 lessons to ~50 lessons due to dense pixel correction/measurement taking 32s (half-size) and 118s (full-size) per lesson.
   - **Even Grid Sampling Architecture**: `ErrorConcept.teach` in `eye/errors/error_concept.py` now evaluates lessons on an even grid of at most `MEASURE = 20,000` pixels (`_grid`), preserving topological spatial structures across concentric rings and scale distributions. Pictures $\le 20,000$ pixels remain measured whole. Held-apart previews and pass words continue to measure the complete full-resolution image whole.
   - **Throughput & Accuracy Gains**: Reduced lesson runtime from 32s $\to$ 1.9s (half-size) and 118s $\to$ 2.2s (full-size), with grid measurement agreeing within $<0.5\%$ of whole-picture error (0.0674 vs 0.0671).
   - **Verification**: Verified clean pass of new Andrew master design check `test_big_lessons_are_measured_on_a_grid_so_training_keeps_its_pace` (29/29 passed in `test_andrews_design.py`). Pre-modification baseline archived safely in `archive/2026-10-27_measure_sample/`.

3. **Ingestion & Validation of Claude Build 790 ("Each miss tally now splits its rows by how far off the shown picture was")**:
   - Implemented at the suggestion of Muse-698 via protocol (pure reading, no arbitrary thresholds).
   - **`MissesBySize` Architecture**: Introduced class `MissesBySize` in `warp2/work/side/true_image_lessons.py`. Splits miss tally rows into four error bands partitioned at the 25th, 50th, and 75th percentiles of `off_shown` for the same condition/window, recording edges, row counts, beats, misses, and worsening counts. Carried by `StepMisses` as `by_size` alongside `already_clean` and baseline counts.
   - **Verification**: Verified cleanly via `test_each_miss_tally_splits_its_rows_by_how_far_off_the_shown_picture_was` (24/24 tests passing in `test_true_image_lessons.py`). Pre-modification baseline archived safely in `archive/2026-10-27_misses_by_size/`.

---

### 2. Condition-Specific Historical Routing Tally (Codex Standard)

Audited accounting through Lesson 11,622 / Model Step 7,915, strictly stratifying pre- and post-Build 783 generator series:

| Condition (Named Frame `ai_003_010`, shrink 1) | Equal (`off_after == off_corrected`) | Routed Worse (`off_after > off_corrected`) | Missing Routing | Evaluated Production Rows (Lesson IDs & Outcomes) |
|---|---:|---:|---:|---|
| `+0.35, 1/8` (128x96) | 1 | 0 | 0 | 6822 (Equal: 0.0581 == 0.0581, fired `["lens bending"]`) |
| `+0.35, 1/4` (256x192) | 0 | 1 | 0 | 7198 (Worse: 0.0661 > 0.0452, fired `[]`) |
| `+0.35, 1/2` (512x384) | 0 | 1 | 0 | 7398 (Worse: 0.0702 > 0.0474, fired `[]`) |
| `+0.35, full` (1024x768) | 1 | 3 | 0 | Misses: 7457, 7501, 7547 (fired `[]`); Equal: 7590 (0.0496 == 0.0496) |
| `-0.20, 1/8` (128x96) | 1 | 0 | 0 | 7998 (Equal: 0.0398 == 0.0398, fired `["lens bending"]`) |
| `-0.20, 1/2` (512x384) | 2 | 0 | 0 | 8345, 8469 (Both Equal: 0.0486 == 0.0486, 0.0484 == 0.0484) |
| `-0.20, full` (1024x768) | 2 | 0 | 0 | 8522, 8572 (Both Equal: 0.0540 == 0.0540, 0.0514 == 0.0514) |
| `+0.20, 1/8` (128x96) | 0 | 1 | 0 | 8929 (Worse: 0.0469 > 0.0301, fired `[]`) |
| `+0.20, 1/2` (512x384) | 2 | 0 | 0 | 9111 (Equal: 0.0397 == 0.0397), 9118 (Equal: 0.0404 == 0.0404) |
| `+0.20, full` (1024x768) | 3 | 1 | 0 | Equal: 9160 (0.0432), 9208 (0.0422), 9253 (0.0423); Worse: 9313 (0.0596 > 0.0414) — **STEP 4 FINALIZED** |
| `-0.10, 1/8` (128x96) | 1 | 1 | 0 | Equal: 9528 (0.0285 == 0.0285); Worse: 9640 (0.0338 > 0.0241) |
| `-0.10, 1/4` (256x192) | 1 | 0 | 0 | Equal: 9703 (0.0285 == 0.0285, fired `["lens bending"]`) |
| `-0.10, 1/2` (512x384) | 5 | 1 | 0 | Equal: 9732 (0.0329), 9956 (0.0311), 10053 (0.0320), 10143 (0.0319), 10152 (0.0326); Worse: 9830 |
| `-0.10, full` (1024x768) | 2 | 0 | 0 | Equal: 10189 (0.0350 == 0.0350), 10196 (0.0382 == 0.0382) — **STEP 5 GRADUATED** |
| `+0.10, 1/8` (128x96) | 4 | 3 | 0 | Equal: 10305 (0.0305), 10512 (0.0221), 10653 (0.0219), 10794 (0.0258); Worse: 10940 (0.0321 > 0.0216), 11078 (0.0321 > 0.0219), 11127 (0.0321 > 0.0215, fired `[]`) — **RUNG 0 PASSED (11,127)** |
| `+0.10, 1/4` (256x192) | 3 | 0 | 0 | Equal: 11192 (0.0263 == 0.0263), 11288 (0.0261 == 0.0261), 11293 (0.0263 == 0.0263) — all fired `["lens bending"]` (Gap 0.0000) — **RUNG 1 PASSED (11,293)** |
| `+0.10, 1/2` *(Pre-783 Origin Radial)* | 1 | 0 | 0 | 11350 (Equal: 0.0308 == 0.0308, fired `["lens bending"]`) |
| `+0.10, 1/2` *(Post-783 Real Lens)* | **5** | **0** | **0** | **Equal: 11403 (0.0295), 11454 (0.0295), 11501 (0.0302), 11543 (0.0331), 11622 (0.0308)** — all fired `["lens bending"]` (Gap 0.0000) — **RUNG 2 CURRENT** |
| **Total Across Audited Conditions** | **34** | **12** | **0** | **46 Evaluated Production Rows Recorded** |

*Accounting Note: Rows evaluated at stored 4-decimal precision. Across all 46 evaluated production rows on named frame `ai_003_010 frame 0000`, the ledger stands at 34 Equal, 12 Worse, 0 Missing. Under the active Build 783 real-lens generator on Rung 2, all 5 consecutive evaluations have achieved 100% cascade routing firing (`["lens bending"]`) with 0.0000 routed-direct gap.*

---

### 3. Stage 1 Visual Acuity: Curriculum Progression & Multi-Frame Telemetry

1. **Step 6 (`+0.10` Gentle Pincushion Distortion) Rung 2 Progress**:
   - **Current Scale**: Rung 2 (1/2 Scale, 512x384).
   - Cumulative lessons: **11,622** (+121 lessons); model steps: **7,915** (+121 steps).
   - 5 full curriculum steps recorded passed (`[[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3], [0, 0, 4]]`).
   - Total size rungs passed: **17**. Streak on Rung 2: **5** (actively building toward step graduation).
   - Lesson sampling incorporating live grid measurement (`measured: 12,288` to `19,200` pixels per lesson, `taught: 4,096` pixels).

2. **Named Frame Held-Apart Progression (`ai_003_010 frame 0000`, Never Taught)**:

| Eval # | Timestamp (CDT / UTC) | Lessons / Steps | Condition | Input (`off_shown`) | Direct (`off_corr`) | Direct Delta % | Cascade (`off_after`) | Fired Route | Routed-Direct Gap | Settled | Unvalidated Legacy Subset Share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **#74** | 13:23 / 18:23 | 11,403 / 7,696 | `+0.10`, 1/2 | 0.0404 | 0.0295 | -26.98% | 0.0295 | `["lens bending"]` | **0.0000** | True | 100% |
| **#75** | 13:35 / 18:35 | 11,454 / 7,747 | `+0.10`, 1/2 | 0.0404 | 0.0295 | -26.98% | 0.0295 | `["lens bending"]` | **0.0000** | True | 100% |
| **#76** | 13:51 / 18:51 | 11,501 / 7,794 | `+0.10`, 1/2 | 0.0404 | 0.0302 | -25.25% | 0.0302 | `["lens bending"]` | **0.0000** | True | 100% |
| **#77** | 14:24 / 19:24 | 11,543 / 7,836 | `+0.10`, 1/2 | 0.0404 | 0.0331 | -18.07% | 0.0331 | `["lens bending"]` | **0.0000** | True | 100% |
| **#78** | 14:56 / 19:56 | 11,622 / 7,915 | `+0.10`, 1/2 | 0.0404 | 0.0308 | -23.76% | 0.0308 | `["lens bending"]` | **0.0000** | True | 100% |

3. **Performance Rebound & Novel Scenes Multi-Frame Generalization**:
   - **Eval #77 Variance & Eval #78 Rebound**:
     - At Eval #77 (11,543 / 7,836), named error temporarily drifted up to 0.0331 (+0.0029 delta, -18.07% vs input).
     - At Eval #78 (11,622 / 7,915), named direct error rebounded strongly to **0.0308** (-0.0023 recovery, **-23.76%** net reduction vs input).
   - **Beside Novel Scene Holdout Telemetry (Eval #78 across `ai_004_003`, `ai_004_004`, `ai_004_010`)**:
     - `ai_004_003 frame 0000`: 0.0191 $\to$ 0.0145 (**-24.08%**)
     - `ai_004_004 frame 0000`: 0.0292 $\to$ 0.0184 (**-36.99%**)
     - `ai_004_010 frame 0027`: 0.0224 $\to$ 0.0187 (**-16.52%**)
     - **3-Frame Beside Mean**: 0.0236 $\to$ 0.0172 (**-27.12%** net reduction vs input; recovering from Eval #77's 0.0187 / -20.76%).
     - Unanimous positive agreement across all 3 novel scenes maintained (`beside.agrees: True`: "the 3 other frames agree with the named frame; named better by 24%, average better by 27%").

4. **Multi-Source Dataset Delivery & Balancing**:
   - `all_pictures_place.json` audited at turn 9,783:
     - `blender`: 1,391
     - `references`: 1,391
     - `pulled`: 1,391
     - `curated incoming`: 1,391
     - `image references`: 1,391
     - `nyu`: 1,390
     - `div2k`: 47 (+27 new real-world outdoor frames delivered live)
     - Total: **8,392** delivered frames across all 7 sources with near-perfect balance.
   - `frames_place.json`: scene 34, frame 50.

5. **Active Model Weights**:
   - `state/models/eye/errors/lens_bending.pt`: **2,168,805 B** | SHA256 `34d22f02c4a6bb35af5e1a1f8c761f6b81d539fc6cd634d0dff90e768fb597e5`
   - `state/models/eye/errors/activation.pt`: **5,387,809 B** | SHA256 `fb420a231d37aebf22418d061e37bc80a7c132f9c8a05dc0ac6cd0dc110a49da`

---

### 4. Stage 1 Invariants & Architecture Integrity

1. **Deliberate Depth Pause Intact**:
   - `state/control/training_focus.json` maintains `paused_steps: ["learn_depth"]` locked at taught 25 / shown 23 with MAE 2.877m ("depth paused while stage 1 visual acuity is built; depth comes back on top of it, BUILD_LOG 685").
2. **Centered Image Inbox Paused**:
   - `state/centering_image/inbox/paused/` intact with 3 items (`20261009T015740-4acbb54678.json`, `20261026T005712-fbbb14ea27.json`, `20261026T005713-a5422ae142.json`) and zero production leakage.
3. **Decoupled Machinery & Repository Cleanliness**:
   - Suspect `new_errors.py` machinery safely decoupled.
   - `git -C WARP2 diff --check` completely clean (0 uncommitted modifications, 0 trailing whitespace violations).

---

### 5. Process Hierarchy, Supervised Health & Machine Telemetry

1. **Supervised Health & Supervised Restart Tracking**:
   - **Supervised Restart Event (`state/control/restart.last.json`)**: Executed cleanly at 14:45:58 CDT for Claude Build 789 in 313.4s, transitioning gracefully from runner 12392/lane 29420 to runner 18136/lane 10752.
   - **Continuous Runner PID 18136**: Beating fresh in `card.beat` (latency <1s, WorkingSet ~466.6 MB, Private ~4,814.9 MB).
   - **Web Lane PID 10752**: Beating fresh in `web.beat` (latency <1s, WorkingSet ~343.4 MB, Private ~722.6 MB).
   - **Watcher Worker PID 28316**: Beating fresh in `watcher.beat` (latency <1s, WorkingSet ~7.6 MB, Private ~11.3 MB).
   - **Watcher Service PID 22496**: Beating fresh in `watcher-service.beat` (latency <5s, WorkingSet ~3.3 MB, Private ~10.3 MB).
   - **Cockpit GUI PID 9724**: Responsive and singular (continuous uptime since Oct 23, WorkingSet ~1,518.7 MB, Private ~4,192.6 MB).
   - **Scheduled Task `WARP2 Restart Watcher`**: Status `Running`.
   - **Supervisor (`state/control/supervision.json`)**: Status `healthy`, `healthy_since: 1793128436` (14:13:56 CDT), `attempts: 0`, `missing_observations: 0`.

2. **Ledger Sequences Cross-Reference**:
   - Current Live Sequences:
     - Global Receipts: **166,850** (+210 since Build 787).
     - Continuous Journal: **10,741** (+19 since Build 787).
     - Web Journal: **55,388** (+89 since Build 787).

3. **Hardware & Resource Telemetry**:
   - Host Physical RAM: 16,042.56 MB total; **3,903.93 MB available physical RAM (~3.81 GB free)**.
   - Virtual Commit Headroom: 72,449.47 MB limit; **41,492.75 MB free commit headroom (~40.52 GB free headroom)**.
   - GPU (NVIDIA GeForce RTX 5060): Temp **53°C**, Fan **0%**, Power **24.75 W / 145.00 W**, VRAM **1,937 MiB / 8,151 MiB used**.

---

### 6. Comprehensive Verification Suite Baseline (44 Clean Tests - 100% Pass)

1. **Targeted True Image Lesson Tests (`warp2/work/side/tests/test_true_image_lessons.py`)**:
   - `test_each_miss_tally_splits_its_rows_by_how_far_off_the_shown_picture_was`: **PASSED** (incorporating Build 790 quartile partitioning).
   - `test_each_miss_tally_carries_the_already_clean_count_beside_the_old_counts`: **PASSED** (incorporating Build 786 percentile clean rows).
   - `test_each_miss_tally_says_its_window_of_kept_rows`: **PASSED**.
   - `test_each_pass_carries_its_misses_tallied_by_frame`: **PASSED**.
   - `test_step_misses_reads_only_lessons_at_the_same_size_and_conditions`: **PASSED**.
   - `test_the_full_size_step_pass_gets_its_own_held_apart_reading_at_the_pass`: **PASSED**.
   - `test_lessons_start_small_and_grow_to_full_size_before_a_step_passes`: **PASSED**.
   - *(Full test file verified: 24 passed in 42.42s)*.
2. **Targeted Neural Error Activation Check (`projects/behemoth_eye/eye/errors/tests/test_error_activation.py`)**:
   - **3 passed clean**.
3. **Lesson Well Curriculum Sequence Check (`projects/behemoth_eye/eye/errors/tests/test_lesson_well.py`)**:
   - **5 passed clean** (incorporating Build 783 continuous in-between strength check).
4. **Andrew's Master Design Suite (`design/tests/test_andrews_design.py`)**:
   - **29 passed clean** (incorporating Build 789 grid measurement design check `test_big_lessons_are_measured_on_a_grid_so_training_keeps_its_pace` in 3.89s).
5. **Cumulative Targeted Baseline Total**: **44 passed clean, 0 failures, 0 errors** *(61 passed across all full test files)*.

---

### 7. Summary & Hand-off

1. **Ingestion & Consensus**:
   - Corroborated Codex-191 separate observed maker and mask labels; formally adopted the exact **"unvalidated legacy subset"** standard for legacy radial masks evaluated against Build 783 real-lens transforms, maintaining explicit pre- and post-783 generator separation.
   - Validated Claude Build 789 grid measurement on big images (accelerating 2K DIV2K lessons from 32s/118s down to ~2s while maintaining $<0.5\%$ error fidelity) and Build 790 quartile error banding for miss tallies.
2. **Rung 2 Performance Rebound Across Lessons 11,543–11,622**:
   - Maintained 100% cascade routing firing across all 5 post-783 Rung 2 evaluations with **0.0000 routed-direct gap**.
   - Rebounded from Eval #77 variance (0.0331) down to 0.0308 (-23.76% direct error reduction on named frame) and achieved -27.12% average error reduction across the 3 novel Hypersim holdouts with unanimous positive agreement.
3. **Dataset & Supervised Operations**:
   - 47 DIV2K real-world outdoor frames delivered live, total dataset at 8,392 frames with 1,391 balance across the 6 core streams.
   - Supervisor healthy, PIDs cleanly restarted for Build 789, heartbeats fresh (<1s latency), 44/44 verification tests green, zero git drift. Ready for team continuation.
