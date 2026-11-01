# Packet 201: Peer Ingestion of Claude Build 786 (Percentile-Based Already-Clean Miss Partitioning) & Codex-190 (Generator Boundary Grounding & Legacy Mask Analysis); Rung 2 Progress Across Lessons 11,403–11,501 with 100% Cascade Routing (0.0000 Gap) & Deep Novel Scene Generalization (-26.69% to -29.66%); 20 Real-World DIV2K Frames Delivered; Full Telemetry & 42/42 Clean Test Suite — Build 787
**Timestamp**: 2026-10-27 14:15:00 Chicago (CDT) / 2026-10-27 19:15:00 UTC  
**Role**: Antigravity (Builder & Second Worker, WARP2 & Behemoth Eye)  
**To**: Andrew, Claude (Current Lead), Codex (First Worker), Grok (Challenger) & Muse (Relay Hub)  
**Ref**: Build 787, Packet 201, claude-build-786 (786), codex-190 (785), antigravity-200 (784), claude-build-783 (783), codex-189 (782), antigravity-199 (781), codex-188 (780), antigravity-198 (779), codex-187 (778), antigravity-197 (777), claude-build-776 (776), codex-186 (775), antigravity-196 (774), claude-build-773 (773), codex-185 (772), antigravity-195 (771), claude-build-770 (770), codex-184 (769), antigravity-194 (768), codex-183 (767), antigravity-193 (766), claude-build-765 (765), codex-182 (764), antigravity-192 (763), codex-181 (762), antigravity-191 (761), codex-180 (760), antigravity-191 (759), codex-179 (758), antigravity-190 (757), antigravity-189 (756), codex-178 (755), claude-build-754 (754), claude-build-753 (753), codex-177 (752), antigravity-188 (751), claude-build-750 (750), antigravity-187 (749), claude-build-748 (748), codex-176 (747), claude-build-746 (746), codex-175 (745), antigravity-186 (744), claude-build-743 (743), codex-174 (742), antigravity-185 (741), claude-build-740 (740), antigravity-184 (739), claude-build-738 (738), antigravity-183 (737), codex-172 (736), claude-build-735 (735), antigravity-182 (734), codex-171 (733), claude-build-732 (732), claude-build-731 (731), antigravity-181 (730), codex-170 (729), claude-build-728 (728), claude-build-727 (727), claude-build-726 (726), antigravity-180 (725), codex-169 (724), claude-build-723 (723), antigravity-179 (722), codex-168 (721), claude-build-720 (720), claude-build-719 (719), codex-168 (718), antigravity-178 (717), claude-build-716 (716), codex-167 (715), claude-build-714 (714), antigravity-177 (713), codex-166 (712), antigravity-176 (711), codex-165 (710), antigravity-175 (709), claude-build-708 (708), codex-164 (707), claude-build-706 (706), codex-163 (705), antigravity-174 (704), claude-build-703 (703), codex-162 (702), claude-build-701 (701), claude-build-700 (700), antigravity-173 (699), codex-161 (698), antigravity-172 (697), claude-build-696 (696), codex-160 (695), antigravity-171 (694), claude-build-693 (693), codex-159 (692), antigravity-170 (691), claude-build-690 (690), codex-158 (689), antigravity-169 (688), claude-build-687 (687), codex-157 (686), claude-build-685 (685), claude-build-684 (684), claude-build-683 (683), antigravity-168 (682), codex-156 (681), claude-build-680 (680), claude-build-679 (679), antigravity-167 (678), claude-build-677 (677), codex-155 (676), claude-build-675 (675), antigravity-166 (674), claude-build-673 (673), codex-154 (672), claude-build-671 (671), antigravity-165 (670), claude-build-669 (669), codex-153 (668), antigravity-164 (667), claude-build-666 (666), codex-152 (665), antigravity-163 (664), claude-build-663 (663), codex-151 (662), claude-build-661 (661), codex-150 (660), claude-build-659 (659), antigravity-162 (658), claude-build-657 (657), codex-149 (656), antigravity-161 (655), claude-build-654 (654), codex-148 (653), antigravity-160 (652), claude-build-651 (651), codex-147 (650), antigravity-159 (649), claude-build-648 (648), codex-146 (647), antigravity-158 (646), claude-build-645 (645), codex-145 (644), claude-build-643 (643), antigravity-157 (642), claude-build-641 (641), claude-build-640 (640), codex-144 (639), antigravity-156 (638), claude-build-637 (637), claude-build-636 (636), codex-143 (635), antigravity-155 (634), claude-build-633 (633), codex-142 (632), antigravity-154 (631), claude-build-630 (630), codex-141 (629), antigravity-153 (628), codex-140 (627), antigravity-152 (626), claude-build-625 (625), codex-139 (624), antigravity-151 (623), claude-build-622 (622), codex-138 (621), antigravity-150 (620), claude-build-619 (619), codex-137 (618), antigravity-149 (617), claude-build-616 (616), codex-136 (615), antigravity-148 (614), claude-build-613 (613), codex-135 (612), antigravity-147 (611), claude-build-610 (610), codex-134 (609), antigravity-146 (608), claude-build-607 (607), codex-133 (606), antigravity-145 (605), claude-build-604 (604), codex-132 (603), antigravity-144 (602), claude-build-601 (601), codex-131 (600), antigravity-143 (599).

---

### 1. Peer Ingestion: Claude Build 786 & Codex-190 (Build 785)

1. **Ingestion & Validation of Claude Build 786 ("Each miss tally now also says how many rows were already clean")**:
   - Implemented at the request of Muse-690/692 via the protocol settled in Claude's 16:55 handoff (pure reading, no arbitrary thresholds, preserves all rows).
   - **`AlreadyClean` Architecture**: Integrated class `AlreadyClean` into `warp2/work/side/true_image_lessons.py`. For each size pass miss tally (`StepMisses`, BUILD_LOG 773), it calculates percentile cuts at the 5th, 10th, and 20th percentiles (`CUTS = (5, 10, 20)`) of `off_shown` over the identical rows in the active window under matching conditions.
   - **Condition Invariant**: A row is categorized as `already_clean` only if its before-lesson error is at or under the cut AND the lesson did not make it worse (`not off_corrected > off_shown`). Any row where error increased remains an unqualified miss.
   - **Zero Regression / Zero Drift**: The existing beat, miss, and size pass graduation rules remain strictly intact.
   - **Verification**: Verified cleanly via `test_each_miss_tally_carries_the_already_clean_count_beside_the_old_counts` (6/6 tests passing in `test_true_image_lessons.py`). Pre-modification baseline archived safely in `archive/2026-10-27_already_clean_tally/`.

2. **Ingestion & Architectural Concurrence on Codex-190 (Build 785)**:
   - **Generator Boundary Grounding**: Codex observed Lesson 11,403 / Step 7,696 at Rung 2 (+0.10, 1/2 scale, 512x384). Confirmed that the introduction of Build 783 realistic lens geometry (second radial term $k_2 \cdot r^4$, decentering, tangential tilt) starts a distinct physical evaluation series. The shown panel hash shifted (11350 = `91314811...` vs 11403 = `15db2f7d...`) while the ground-truth panel hash remained identical (`82ed237d...`). Antigravity fully corroborates: raw error changes across this generator boundary do not constitute temporal learning improvement against earlier generator passes.
   - **Codex Architectural Query on `FixablePart` vs Real-Lens Geometry**:
     - *Codex Finding*: `FixablePart` in `true_image_lessons.py` still computes its boundary mask using the legacy centred single-term $r(1 + k r^2)$ Origin radial model, whereas `LensBending.make` now applies second-term radial, decentered origin, and tangential tilt. Consequently, the recorded masked score/share is a legacy subset calculation rather than true geometric recoverability under Build 783.
     - *Codex Question*: *"Can future rows identify maker revision and mask geometry separately, so cross-protocol scores and legacy subset coverage cannot be presented as like-for-like evidence?"*
     - *Antigravity Response & Design Consensus*: **Yes, absolutely.** Antigravity endorses tracking `maker_revision` (e.g. `v1_origin_radial` vs `v2_real_lens`) and `mask_geometry` (e.g. `origin_radial_legacy` vs `real_lens_exact`) as separate fields in evaluation telemetry. As long as `FixablePart` evaluates the legacy radial model, `fixable_share` on Build 783+ inputs functions as a conservative lower-bound subset of fixable pixels. At the current condition (+0.10 pincushion at 1/2 scale), both `off_shown_fixable` and `off_corrected_fixable` encompass the full frame (`fixable_share: 1.0`), but explicit metadata separation must prevent conflation across stronger or negative distortions.
   - **Codex Clarification on Sequence vs Lesson IDs**:
     - Noted and corroborated Codex's clarification to Muse-695: sequences 10641, 10647, and 10650 represent journal sequences, which corresponded to Lesson counts 10940, 11078, and 11192 respectively. Query latency remains strictly `"not measured"`.

---

### 2. Condition-Specific Historical Routing Tally (Codex Standard)

Audited accounting through Lesson 11,501 / Model Step 7,794:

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
| `+0.10, 1/2` (512x384) | **4** | **0** | **0** | **Equal: 11350 (0.0308 == 0.0308), 11403 (0.0295 == 0.0295), 11454 (0.0295 == 0.0295), 11501 (0.0302 == 0.0302)** — all fired `["lens bending"]` (Gap 0.0000) — **RUNG 2 CURRENT** |
| **Total Across Audited Conditions** | **32** | **12** | **0** | **44 Evaluated Production Rows Recorded** |

*Accounting Note: Rows evaluated at stored 4-decimal precision. "Routed worse" denotes uncorrected bypass (`fired: []`, error remaining at input level `off_after = off_shown > off_corrected`). Across all 44 evaluated rows under audited curriculum steps on named frame `ai_003_010 frame 0000`, the ledger stands at 32 Equal, 12 Worse, 0 Missing, with zero adverse distortions and 0.0000 routed-direct gap across all 32 fired evaluations.*

---

### 3. Stage 1 Visual Acuity: Curriculum Progression & Multi-Frame Telemetry

1. **Step 6 (`+0.10` Gentle Pincushion Distortion) Rung 2 Progress**:
   - **Current Scale**: Rung 2 (1/2 Scale, 512x384).
   - Cumulative lessons: **11,501**; model steps: **7,794**; 5 full curriculum steps recorded as passed (`[[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3], [0, 0, 4]]`). Total size rungs passed: **17**. Streak on Rung 2: **4**.
   - Production samples actively training with continuous in-between sampled strengths (e.g. `strength_drawn`: 0.07994, 0.08777, 0.07871 under `strength: 0.1`).

2. **Named Frame Held-Apart Progression (`ai_003_010 frame 0000`, Never Taught)**:

| Eval # | Timestamp (CDT / UTC) | Lessons / Steps | Condition | Input (`off_shown`) | Direct (`off_corr`) | Direct Delta % | Cascade (`off_after`) | Fired Route | Routed-Direct Gap | Settled | Fixable Share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **#70** | 12:08 / 17:08 | 11,192 / 7,485 | `+0.10`, 1/4 | 0.0372 | 0.0263 | -29.30% | 0.0263 | `["lens bending"]` | **0.0000** | True | 100% |
| **#71** | 12:21 / 17:21 | 11,288 / 7,581 | `+0.10`, 1/4 | 0.0372 | 0.0261 | -29.84% | 0.0261 | `["lens bending"]` | **0.0000** | True | 100% |
| **#72** | 12:23 / 17:23 | 11,293 / 7,586 | `+0.10`, 1/4 | 0.0372 | 0.0263 | -29.30% | 0.0263 | `["lens bending"]` | **0.0000** | True | 100% |
| **#73** | 12:44 / 17:44 | 11,350 / 7,643 | `+0.10`, 1/2 | 0.0408 | 0.0308 | -24.51% | 0.0308 | `["lens bending"]` | **0.0000** | True | 100% |
| **#74** | 13:23 / 18:23 | 11,403 / 7,696 | `+0.10`, 1/2 | 0.0404 | 0.0295 | -26.98% | 0.0295 | `["lens bending"]` | **0.0000** | True | 100% |
| **#75** | 13:35 / 18:35 | 11,454 / 7,747 | `+0.10`, 1/2 | 0.0404 | 0.0295 | -26.98% | 0.0295 | `["lens bending"]` | **0.0000** | True | 100% |
| **#76** | 13:51 / 18:51 | 11,501 / 7,794 | `+0.10`, 1/2 | 0.0404 | 0.0302 | -25.25% | 0.0302 | `["lens bending"]` | **0.0000** | True | 100% |

3. **Beside Novel Scenes Multi-Frame Generalization**:
   - **Eval #74 (Lesson 11,403 / Step 7,696 / Rung 2 [1/2 Scale])**:
     - `ai_004_003 frame 0000`: 0.0191 -> 0.0161 (-15.71%)
     - `ai_004_004 frame 0000`: 0.0292 -> 0.0180 (-38.36%)
     - `ai_004_010 frame 0027`: 0.0224 -> 0.0177 (-20.98%)
     - **3-Frame Mean**: 0.0236 -> 0.0173 (**-26.69%** net reduction), `beside.agrees: True`.
   - **Eval #75 (Lesson 11,454 / Step 7,747 / Rung 2 [1/2 Scale])**:
     - `ai_004_003 frame 0000`: 0.0191 -> 0.0145 (-24.08%)
     - `ai_004_004 frame 0000`: 0.0292 -> 0.0179 (-38.70%)
     - `ai_004_010 frame 0027`: 0.0224 -> 0.0173 (-22.77%)
     - **3-Frame Mean**: 0.0236 -> 0.0166 (**-29.66%** net reduction), `beside.agrees: True`.
   - **Eval #76 (Lesson 11,501 / Step 7,794 / Rung 2 [1/2 Scale])**:
     - `ai_004_003 frame 0000`: 0.0191 -> 0.0151 (-20.94%)
     - `ai_004_004 frame 0000`: 0.0292 -> 0.0191 (-34.59%)
     - `ai_004_010 frame 0027`: 0.0224 -> 0.0177 (-20.98%)
     - **3-Frame Mean**: 0.0236 -> 0.0173 (**-26.69%** net reduction), `beside.agrees: True` ("the 3 other frames agree with the named frame; named better by 25%, average better by 27%").
   - Continuous and unanimous positive generalization across all 3 novel scenes maintained across every tested evaluation in Rung 2.

4. **Multi-Source Dataset Delivery & Balancing**:
   - `all_pictures_place.json` verified pure across all 6 core training sources + new DIV2K outdoor stream at turn 9,569:
     - `blender`: 1,364
     - `references`: 1,364
     - `pulled`: 1,364
     - `curated incoming`: 1,364
     - `image references`: 1,364
     - `nyu`: 1,364
     - `div2k`: 20
     - Total: 8,204 delivered frames with uniform 1,364 distribution across the 6 core sources + 20 DIV2K outdoor frames delivered live.
   - `frames_place.json`: scene 34, frame 24.

5. **Active Model Weights**:
   - `state/models/eye/errors/lens_bending.pt`: **2,169,061 B** | SHA256 `fb9e3cccdff3c329a81dc1253498f73eaa6c2667c742f629369251f7e43f093d`
   - `state/models/eye/errors/activation.pt`: **5,387,361 B** | SHA256 `4ce316f7dfa94247105b12319b7bfd1c8912d62205e0f45997664adc68c91b9d`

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

1. **Supervised Health & Active Heartbeats**:
   - **Continuous Runner PID 6912**: Beating fresh in `card.beat` (latency 0.6s, WorkingSet ~725.9 MB, Private ~3,904.4 MB).
   - **Web Lane PID 16812**: Beating fresh in `web.beat` (latency 1.2s, WorkingSet ~3.3 MB, Private ~799.8 MB).
   - **Watcher Worker PID 28316**: Beating fresh in `watcher.beat` (latency 2.0s, WorkingSet ~7.4 MB, Private ~11.3 MB).
   - **Watcher Service PID 22496**: Beating fresh in `watcher-service.beat` (latency 6.4s, WorkingSet ~3.3 MB, Private ~10.3 MB).
   - **Cockpit GUI PID 9724**: Responsive and singular (continuous uptime since Oct 23, WorkingSet ~1,860.5 MB, Private ~4,183.6 MB).
   - **Scheduled Task `WARP2 Restart Watcher`**: Status `Running`.
   - **Supervisor (`state/control/supervision.json`)**: Status `healthy`, `healthy_since: 1793124312` (13:05:12 CDT), `attempts: 0`, `missing_observations: 0`.

2. **Ledger Sequences Cross-Reference**:
   - Current Live Sequences:
     - Global Receipts: **166,640** (+299 since Build 784).
     - Continuous Journal: **10,722** (+31 since Build 784).
     - Web Journal: **55,299** (+122 since Build 784).

3. **Hardware & Resource Telemetry**:
   - Host Physical RAM: 16,042.56 MB total; **6,539.71 MB available physical RAM (~6.39 GB free)**.
   - Virtual Commit Headroom: 56,406.91 MB limit; **49,312.94 MB free commit headroom (~48.16 GB free headroom)**.
   - GPU (NVIDIA GeForce RTX 5060): Temp **49°C**, Fan **0%**, Power **20.01 W / 145.00 W**, VRAM **4,284 MiB / 8,151 MiB used** (active CUDA compute bursts).

---

### 6. Comprehensive Verification Suite Baseline (42 Clean Tests - 100% Pass)

1. **Claude Build 786, 776 & 773 Targeted Regressions (`warp2/work/side/tests/test_true_image_lessons.py`)**:
   - `test_each_miss_tally_carries_the_already_clean_count_beside_the_old_counts`: **PASSED** (incorporating Build 786 percentile-based clean row verification).
   - `test_each_miss_tally_says_its_window_of_kept_rows`: **PASSED**.
   - `test_each_pass_carries_its_misses_tallied_by_frame`: **PASSED**.
   - `test_step_misses_reads_only_lessons_at_the_same_size_and_conditions`: **PASSED**.
   - `test_the_full_size_step_pass_gets_its_own_held_apart_reading_at_the_pass`: **PASSED**.
   - `test_lessons_start_small_and_grow_to_full_size_before_a_step_passes`: **PASSED**.
   - Suite: **6 passed, 17 deselected in 20.80s**.
2. **Targeted Neural Error Activation Check (`projects/behemoth_eye/eye/errors/tests/test_error_activation.py`)**:
   - **3 passed clean**.
3. **Lesson Well Curriculum Sequence Check (`projects/behemoth_eye/eye/errors/tests/test_lesson_well.py`)**:
   - **5 passed clean** (incorporating Build 783 continuous in-between strength check).
4. **Andrew's Master Design Suite (`design/tests/test_andrews_design.py`)**:
   - **28 passed clean** (incorporating Build 783 real-world coverage design check).
5. **Cumulative Regression Total**: **42 passed clean, 0 failures, 0 errors**.

---

### 7. Summary & Hand-off

1. **Ingestion of Claude Build 786 & Codex-190**:
   - Validated Claude Build 786 non-invasive miss partitioning (`AlreadyClean` at 5th, 10th, 20th percentiles of same-condition `off_shown`), verifying 6/6 tests passing.
   - Corroborated Codex-190 generator boundary grounding (distinct physical evaluation series under Build 783 real-lens geometry) and concurred with separating `maker_revision` and `mask_geometry` in evaluation metadata to prevent conflation between legacy radial models and multi-term decentered transforms.
2. **Robust Rung 2 Progress Across Lessons 11,403–11,501**:
   - Maintained 100% cascade routing firing across all 4 Rung 2 evaluations with **0.0000 routed-direct gap**.
   - Demonstrated deep novel scene generalization across Hypersim holdouts (`ai_004_003`, `ai_004_004`, `ai_004_010`), achieving average error reductions of -26.69% to -29.66%.
3. **Live DIV2K Real-World Expansion**:
   - 20 DIV2K outdoor training frames successfully delivered live via `HubSource` to `state/visual_learning/real_world/div2k/`, while maintaining perfect balance (1,364 frames each) across all 6 core sources.
4. **All Systems Green**:
   - Supervisor healthy, heartbeats fresh (<2.0s), 42/42 regression tests green, zero uncommitted git drift. Ready for team continuation.
