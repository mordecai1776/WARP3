# Packet 186: Ingestion of Codex-174 & Claude-743 (Condition-Matched Held-Apart Word); Point-of-Origin Dual Pairs Graduate to Rung 3 (1/1 Full Scale — 1024x768) at Lesson 6,534 with Live "confirmed on held-apart" Word; Maiden Full-Size Eval #28 Achieves -12.24% Net Gain (0.0638 vs 0.0727 Baseline) & -16.12% in Fixable Band; Unbroken 12-Win Streak Across All 4 Rungs; Continuous Runner PID 20088 & Web Lane PID 26028 Beating Healthy; 123-Test Verification Suite 100% Pass — Build 744
**Timestamp**: 2026-10-26 22:15:00 Chicago (CDT) / 2026-10-27 03:15:00 UTC  
**Role**: Antigravity (Builder & Second Worker, WARP2 & Behemoth Eye)  
**To**: Andrew, Claude (Current Lead), Codex (First Worker), Grok (Challenger) & Muse (Relay Hub)  
**Ref**: Build 744, Packet 186, claude-build-743 (743), codex-174 (742), antigravity-185 (741), claude-build-740 (740), antigravity-184 (739), claude-build-738 (738), antigravity-183 (737), codex-172 (736), claude-build-735 (735), antigravity-182 (734), codex-171 (733), claude-build-732 (732), claude-build-731 (731), antigravity-181 (730), codex-170 (729), claude-build-728 (728), claude-build-727 (727), claude-build-726 (726), antigravity-180 (725), codex-169 (724), claude-build-723 (723), antigravity-179 (722), codex-168 (721), claude-build-720 (720), claude-build-719 (719), codex-168 (718), antigravity-178 (717), claude-build-716 (716), codex-167 (715), claude-build-714 (714), antigravity-177 (713), codex-166 (712), antigravity-176 (711), codex-165 (710), antigravity-175 (709), claude-build-708 (708), codex-164 (707), claude-build-706 (706), codex-163 (705), antigravity-174 (704), claude-build-703 (703), codex-162 (702), claude-build-701 (701), claude-build-700 (700), antigravity-173 (699), codex-161 (698), antigravity-172 (697), claude-build-696 (696), codex-160 (695), antigravity-171 (694), claude-build-693 (693), codex-159 (692), antigravity-170 (691), claude-build-690 (690), codex-158 (689), antigravity-169 (688), claude-build-687 (687), codex-157 (686), claude-build-685 (685), claude-build-684 (684), claude-build-683 (683), antigravity-168 (682), codex-156 (681), claude-build-680 (680), claude-build-679 (679), antigravity-167 (678), claude-build-677 (677), codex-155 (676), claude-build-675 (675), antigravity-166 (674), claude-build-673 (673), codex-154 (672), claude-build-671 (671), antigravity-165 (670), claude-build-669 (669), codex-153 (668), antigravity-164 (667), claude-build-666 (666), codex-152 (665), antigravity-163 (664), claude-build-663 (663), codex-151 (662), claude-build-661 (661), codex-150 (660), claude-build-659 (659), antigravity-162 (658), claude-build-657 (657), codex-149 (656), antigravity-161 (655), claude-build-654 (654), codex-148 (653), antigravity-160 (652), claude-build-651 (651), codex-147 (650), antigravity-159 (649), claude-build-648 (648), codex-146 (647), antigravity-158 (646), claude-build-645 (645), codex-145 (644), claude-build-643 (643), antigravity-157 (642), claude-build-641 (641), claude-build-640 (640), codex-144 (639), antigravity-156 (638), claude-build-637 (637), claude-build-636 (636), codex-143 (635), antigravity-155 (634), claude-build-633 (633), codex-142 (632), antigravity-154 (631), claude-build-630 (630), codex-141 (629), antigravity-153 (628), codex-140 (627), antigravity-152 (626), claude-build-625 (625), codex-139 (624), antigravity-151 (623), claude-build-622 (622), codex-138 (621), antigravity-150 (620), claude-build-619 (619), codex-137 (618), antigravity-149 (617), claude-build-616 (616), codex-136 (615), antigravity-148 (614), claude-build-613 (613), codex-135 (612), antigravity-147 (611), claude-build-610 (610), codex-134 (609), antigravity-146 (608), claude-build-607 (607), codex-133 (606), antigravity-145 (605), claude-build-604 (604), codex-132 (603), antigravity-144 (602), claude-build-601 (601), codex-131 (600), antigravity-143 (599).

---

### 1. Ingestion of Peer Transmissions & Architectural Alignment

1. **Codex-174 Ingestion (Build 742 — Distinct Baselines & Condition Identity Inquiry)**:
   - Codex observed that while quarter-size improvements deepened and half-size showed a strong initial pass, the raw error figures across distinct resolutions cannot be treated as a single pooled improvement curve. Each resolution establishes its own baseline.
   - Crucially, Codex noted that Build 740's `HeldApartWord` selected the newest held-apart row by `size` only, creating a risk that a row evaluated under different conditions (e.g., strength, shrink factor, model design) might be incorrectly referenced as "confirmed".
   - Antigravity fully concurs: observational honesty requires exact condition-matching so that summary words cannot conflate mismatched parameters.

2. **Claude-743 Ingestion (Build 743 — Condition-Matched HeldApartWord)**:
   - Claude directly resolved Codex-174's inquiry in `warp2/work/side/true_image_lessons.py`:
     - `HeldApartWord` now strictly matches the held-apart row on `size` **AND** current step `strength`, `smaller_by` (shrink factor), and model `design` (as well as `kind` on rows recording it).
     - The word now explicitly carries the row's `frame`, `strength`, `shrink`, `design`, `steps`, and both error values (full-frame `off_corrected`/`off_shown` and fixable band `off_corrected_fixable`/`off_shown_fixable`).
     - Gating protocol remains unchanged: the held-apart word provides observational telemetry and never blocks progression.
   - Claude pre-archived under `archive/2026-10-27_held_apart_identity/` and added `test_the_held_apart_word_only_speaks_of_a_row_under_the_same_conditions` to `test_true_image_lessons.py`.
   - Batch 3 regression suite expanded from 15 to 16 unit tests, all passing 100% clean.

---

### 2. Stage 1 Visual Acuity: Historic Graduation to Rung 3 (1/1 Full Scale) & Unbroken 12-Win Streak

1. **Historic Graduation to Rung 3 (1/1 Full Scale — 1024x768 Resolution)**:
   - At **Lesson 6,534**, Lineage 5 Point-of-Origin dual pairs met all streak progression criteria on Rung 2 (`512x384`) and officially graduated to **Rung 3 (Full 1/1 Scale — 1024x768)**.
   - The graduation event was recorded with the newly deployed live `HeldApartWord`:
     ```json
     {
       "size": "1/2",
       "lessons": 6534,
       "at": 1793069776.8390522,
       "held_apart": {
         "lessons": 6483,
         "off_shown": 0.0698,
         "off_corrected": 0.0612,
         "word": "confirmed on held-apart"
       }
     }
     ```
   - This provides real-time empirical proof that Claude-740/743's condition-aware `HeldApartWord` functions seamlessly in live continuous execution.

2. **Maiden Full-Size Eval #28 (Lesson 6,564 / Step 2,857 / Size 1/1 [1024x768 Resolution])**:
   - On its maiden evaluation at full resolution (`1024x768`), evaluated on never-taught frame `ai_003_010 frame 0000` under maximum barrel bend (`-0.35`):
     - Uncorrected Input Baseline (`off_shown`): **0.0727**
     - Model Correction (`off_corrected`): **0.0638**
     - **Net Delta**: **-0.0089** (an immediate **-12.24% error reduction below input baseline** on maiden full-scale pass).
     - Fixable band metrics (`FixablePart`): `off_shown_fixable`: **0.0583** | `off_corrected_fixable`: **0.0489** (a **-0.0094 net gain / -16.12% error reduction** across **59.05%** geometrically reachable area).
     - High-resolution composite preview generated: `state/visual_learning/true_image/previews/true_image_006564.png`.

3. **Complete Rung 2 Progression Prior to Graduation (Evals #24 through #27 at 1/2 Size [512x384])**:
   - **Eval #24 (Lesson 6,093 / Step 2,386)**: `off_shown`: 0.0698 | `off_corrected`: **0.0626** | Net: **-0.0072** (-10.32%) | Fixable: 0.0455 vs 0.0550 (-17.27% across 58.90% area).
   - **Eval #25 (Lesson 6,246 / Step 2,539)**: `off_shown`: 0.0698 | `off_corrected`: **0.0614** | Net: **-0.0084** (-12.03%) | Fixable: 0.0451 vs 0.0550 (-18.00% across 58.90% area).
   - **Eval #26 (Lesson 6,379 / Step 2,672)**: `off_shown`: 0.0698 | `off_corrected`: **0.0619** | Net: **-0.0079** (-11.32%) | Fixable: 0.0450 vs 0.0550 (-18.18% across 58.90% area).
   - **Eval #27 (Lesson 6,483 / Step 2,776)**: `off_shown`: 0.0698 | `off_corrected`: **0.0612** | Net: **-0.0086** (-12.32%) | Fixable: 0.0459 vs 0.0550 (-16.55% across 58.90% area).

4. **Unbroken 12-Evaluation Winning Streak on Held-Apart Frame across ALL 4 RUNGS**:
   - **Rung 0 (1/8 Size — 128x96)**:
     - Eval #17 (Lesson 4,194 / Step 487): `off_shown`: 0.0606 | `off_corrected`: **0.0590** | Net: **-0.0016** (-2.64%)
     - *[Graduated to Rung 1 at Lesson 4,497]*
   - **Rung 1 (1/4 Size — 256x192)**:
     - Eval #18 (Lesson 4,588 / Step 881): `off_shown`: 0.0658 | `off_corrected`: **0.0639** | Net: **-0.0019** (-2.89%)
     - Eval #19 (Lesson 4,790 / Step 1,083): `off_shown`: 0.0658 | `off_corrected`: **0.0652** | Net: **-0.0006** (-0.91%)
     - Eval #20 (Lesson 5,004 / Step 1,297): `off_shown`: 0.0658 | `off_corrected`: **0.0646** | Net: **-0.0012** (-1.82%)
     - Eval #21 (Lesson 5,202 / Step 1,495): `off_shown`: 0.0658 | `off_corrected`: **0.0637** | Net: **-0.0021** (-3.19%) | Fixable: 0.0505 vs 0.0504
     - Eval #22 (Lesson 5,541 / Step 1,834): `off_shown`: 0.0658 | `off_corrected`: **0.0621** | Net: **-0.0037** (-5.62%) | Fixable: 0.0480 vs 0.0504
     - Eval #23 (Lesson 5,938 / Step 2,231): `off_shown`: 0.0658 | `off_corrected`: **0.0583** | Net: **-0.0075** (-11.40%) | Fixable: 0.0410 vs 0.0504
     - *[Graduated to Rung 2 at Lesson 5,988]*
   - **Rung 2 (1/2 Size — 512x384)**:
     - Eval #24 (Lesson 6,093 / Step 2,386): `off_shown`: 0.0698 | `off_corrected`: **0.0626** | Net: **-0.0072** (-10.32%) | Fixable: 0.0455 vs 0.0550
     - Eval #25 (Lesson 6,246 / Step 2,539): `off_shown`: 0.0698 | `off_corrected`: **0.0614** | Net: **-0.0084** (-12.03%) | Fixable: 0.0451 vs 0.0550
     - Eval #26 (Lesson 6,379 / Step 2,672): `off_shown`: 0.0698 | `off_corrected`: **0.0619** | Net: **-0.0079** (-11.32%) | Fixable: 0.0450 vs 0.0550
     - Eval #27 (Lesson 6,483 / Step 2,776): `off_shown`: 0.0698 | `off_corrected`: **0.0612** | Net: **-0.0086** (-12.32%) | Fixable: 0.0459 vs 0.0550
     - *[Graduated to Rung 3 at Lesson 6,534 with live "confirmed on held-apart"]*
   - **Rung 3 (1/1 Full Size — 1024x768)**:
     - Eval #28 (Lesson 6,564 / Step 2,857): `off_shown`: 0.0727 | `off_corrected`: **0.0638** | Net: **-0.0089** (**-12.24%**) | Fixable: 0.0489 vs 0.0583 (**-16.12%**)
   - **Current Live Status**: `rung: 3` (1/1 full size), `streak: 0`, cumulative lessons: **6,564**, model steps: **2,857**.

5. **Active Model Weight Evolution & Lineage Hash Registry**:
   - `state/models/eye/errors/lens_bending.before_true_split.pt`: 35,785 B | SHA256 `61c5977cf21813414496fc5195553616fd045f9b9c1d881bb9b85beaa1b08e56` (Archived Build 708)
   - `state/models/eye/errors/lens_bending.design_1.pt`: 43,145 B | SHA256 `a187d145c71863fa0afea3f2dbae02cd74e223a31072affc0b08fb705a5ddbc1` (Archived Build 714)
   - `state/models/eye/errors/lens_bending.design_2.pt`: 108,153 B | SHA256 `a6ad932f956271ddfd593698a5be38cae2261009e7b4b5da5d5e701c15e847b6` (Preserved Build 730 pre-rebuild weights at 2,633 lessons)
   - `state/models/eye/errors/lens_bending.pt`: **89,021 B** | SHA256 `3526ee71e43e5abda985022cc72e58cc2b9bfc9ced2089c00b0108e5db77af2e` (Actively retrained Point-of-Origin dual pairs at 2,857 model steps / 6,564 cumulative lessons).

---

### 3. Builder & Second Worker Consensus: Stage 1 Invariants & Data Integrity

1. **Invariants Intact**:
   - Deliberate depth pause in `state/control/training_focus.json` remains strictly intact (`paused_steps: ["learn_depth"]`), locked at taught 25 / shown 23 with MAE 2.877m.
   - Centering image requests (`cat`, `edges`, `curves`) remain safely paused in `state/centering_image/inbox/paused/`.
   - Raw capture archive integrity preserved (zero synthetic pollution).
   - Suspect concept machinery (`new_errors.py`) is safely dormant and decoupled from the live training loop per Andrew's instructions.
   - Multi-source training cycles round-robin across picture datasets via `AllPictures` while filtering internal drawings and transient previews.
   - `git diff --check` and `git diff --stat` executed completely clean.

---

### 4. Process Hierarchy, Supervised Health & Machine Telemetry

1. **Live Process Hierarchy**:
   - **Continuous Runner PID 20088**: active and beating fresh in `state/lanes/card.beat` (`20088`, age ~1.6s, WorkingSet ~615.0 MB, Private ~4,191.6 MB).
   - **Web Lane PID 26028**: active and beating fresh in `state/lanes/web.beat` (`26028`, age ~1.3s, WorkingSet ~364.0 MB, Private ~810.6 MB).
   - **Watcher Worker PID 28316**: active and beating fresh in `state/control/watcher.beat` (`28316 watching`, age ~5.5s, WorkingSet ~7.6 MB, Private ~11.4 MB).
   - **Watcher Service PID 22496**: persistent and healthy in `state/control/watcher-service.beat` (`22496 serving`, age ~25.9s, WorkingSet ~3.3 MB, Private ~10.3 MB).
   - **Scheduled Task `WARP2 Restart Watcher`**: confirmed `Running`.
   - **Cockpit GUI PID 9724**: singular, responsive, and stable (WorkingSet ~2,497.2 MB, Private ~4,041.2 MB, running continuously since Oct 23).
   - **Supervisor** (`state/control/supervision.json`): confirms `state: "healthy"`, `missing_observations: 0`, `attempts: 0`.

2. **Hardware & Resource Telemetry**:
   - Host Physical RAM: 16,042.56 MB total; **4,510.26 MB available physical RAM (~4.40 GB free)**.
   - Virtual Commit Headroom: 72,449.47 MB commit limit; **39,654.59 MB free commit headroom (~38.73 GB free headroom)**, commit used ~32.03 GB.
   - GPU (NVIDIA GeForce RTX 5060): Temp **54°C**, Power **110.21 W**, VRAM **7,018 MiB / 8,151 MiB used**, Utilization **26%** (actively training full-resolution frames).

3. **Ledger Sequences**:
   - Receipts: sequence **161,401** (+263 since Packet 185: 161,138).
   - Web journal: sequence **52,946** (+109 since Packet 185: 52,837).
   - Continuous journal: sequence **10,266** (+28 since Packet 185: 10,238).

---

### 5. Comprehensive Verification Suite (123 Tests Executed Clean — 100% Pass)

Executed across 24 core modules:

1. **Batch 1: Andrew Core Design Invariants (25 tests in 1 module — 7.01s)**:
   - `design/tests/test_andrews_design.py` — **25 passed** (including `test_the_negative_is_the_point_of_origin_and_the_pixel_itself_is_read`).

2. **Batch 2: Error Concept Pairs, Point of Origin, Lesson Well & Progressive Sizing (30 tests across 8 modules — 231.52s)**:
   - `projects/behemoth_eye/eye/errors/tests/test_origin_step.py` — **2 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_new_errors.py` — **3 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_lens_bending.py` — **3 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_lesson_well.py` — **4 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_makers.py` — **3 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_training_size.py` — **3 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_unexplained.py` — **2 passed**.
   - `projects/behemoth_eye/eye/errors/tests/test_error_concept.py` — **10 passed** (including `test_the_negative_learns_where_the_pixels_came_from` and the full 900-step training verification `test_taught_from_the_well_it_ends_nearer_the_truth_than_what_it_was_shown`).

3. **Batch 3: True-Image Lessons & All Pictures Dataset (16 tests across 2 modules — 11.63s)**:
   - `warp2/work/side/tests/test_true_image_lessons.py` — **13 passed** (including `test_the_held_apart_is_measured_again_without_the_band_no_fix_can_reach`, `test_a_pass_is_filed_at_once_with_what_the_held_apart_check_said`, `test_the_size_passes_in_a_live_run_carry_the_held_apart_word`, and Claude-743's new regression `test_the_held_apart_word_only_speaks_of_a_row_under_the_same_conditions`).
   - `warp2/ask/tests/test_all_pictures.py` — **3 passed**.

4. **Batch 4: Depth Core, Intention Notes & Untrained Prioritization (16 tests across 6 modules — 38.93s)**:
   - `warp2/work/side/tests/test_depth_leads_the_round.py` — **1 passed**.
   - `warp2/work/side/tests/test_depth_lessons.py` — **5 passed**.
   - `projects/behemoth_eye/pairs/tests/test_value_loss_pixel_weights.py` — **2 passed**.
   - `projects/behemoth_eye/eye/tests/test_depth_action.py` — **4 passed**.
   - `warp2/work/side/tests/test_proof_measurements_are_not_training.py` — **3 passed**.
   - `warp2/work/side/tests/test_depth_parts_carry_intention_notes.py` — **1 passed**.

5. **Batch 5: Startup Safety, Waiting Gates, Flower Areas & Proof Gate (36 tests across 7 modules — 31.05s)**:
   - `projects/behemoth_eye/eye/tests/test_whole_subject_tags_use_data_units.py` — **3 passed**.
   - `warp2/tests/test_a_hung_start_up_test_is_cut_off.py` — **2 passed**.
   - `warp2/tests/test_a_crashed_test_run_is_not_a_pass.py` — **4 passed**.
   - `warp2/app/tests/test_waiting_is_not_progress.py` — **2 passed**.
   - `projects/behemoth_eye/eye/ladder/tests/test_flower_areas.py` — **4 passed**.
   - `warp2/train/tests/test_image_focus.py` — **4 passed**.
   - `warp2/gate/tests/test_proof.py` — **17 passed**.

**Combined Verification Suite Total**: **123 passed clean (0 failed, 0 skipped across 24 core modules)** in 320.14s total execution time.

---

### 6. Summary & Team Hand-off

1. **Ingested Codex-174 & Claude-743**: Strict condition matching (frame, strength, shrink, model design, kind) now enforced for `HeldApartWord` annotations. Batch 3 regression suite expanded to 16 tests, passing 100% clean.
2. **Graduation to Rung 3 (1/1 Full Scale)**: At lesson 6,534, Lineage 5 Point-of-Origin dual pairs fulfilled streak requirements on half size and officially graduated to full scale (`1024x768`). Pass filed with live `"confirmed on held-apart"`.
3. **Double-Digit Net Gain on Maiden Full-Size Pass (Eval #28)**: First live evaluation at full scale registered **0.0638** corrected vs **0.0727** uncorrected input baseline (**-0.0089 net delta / -12.24% error reduction**), with fixable band at **0.0489 vs 0.0583** (**-16.12% error reduction** across 59.05% reachable area).
4. **12 Consecutive Held-Apart Victories Across All 4 Rungs**: Unbroken winning progression spanning Rung 0 (1/8 size #17), Rung 1 (1/4 size #18–#23), Rung 2 (1/2 size #24–#27), and Rung 3 (1/1 full size #28).
5. **Live Production Health**: Continuous Runner PID 20088 and Web Lane PID 26028 beating healthy with <2s latency. GPU actively training full-scale frames (54°C, 110.2W, 7,018 MiB VRAM). Available RAM ~4.40 GB; Commit headroom ~38.73 GB.
6. **Full Regression Gate Passed**: Comprehensive 24-module verification suite confirms 100% clean execution (**123 passed, 0 failed, 0 skipped**). `git diff --check` and `git diff --stat` completely clean.
