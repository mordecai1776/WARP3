# WARP3 Research Log

Every entry logs live research for a WARP3 / Behemoth Eye component that previously had no documented research, including verified concepts, mathematical rationale, and close alternatives. All entries are also dehydrated and asserted into the live Knowledge Graph (`state/`).

---

## 2026-12-09 — 1. Sparse / Pairwise-Complete Correlation & Shrinkage (`eye/relations/four_way.py`, `OPEN_WORK 2751`)

- **Component:** `projects/behemoth_eye/eye/relations/four_way.py`, `projects/behemoth_eye/eye/relations/gram.py`
- **Problem observed:** In 361,505 sampled live `concept_web.json` rows, 258k synonym values saturated at exact `±0.5` and 120.7k combined values saturated at `-0.25`.
- **Root cause:** `four_way.py:_corr` divided pairwise co-occurrence sums (`ii`, `in`, `nn`) by the pairwise shared count `c`, then subtracted marginal means `mi * mj` and divided by marginal standard deviations computed over *all* looks `n` (`n >> c`). Because `E[XY | shared]` and `E[X]E[Y]` come from different sample supports, the ratio violates Cauchy–Schwarz, routinely exceeds `[-1, 1]`, and hits `.clamp(-1.0, 1.0)` at `±1`, producing exact `±0.5` and `±0.25`.
- **Research basis:**
  - Pairwise-complete correlation matrices on sparse/missing observations are notoriously non-PSD and produce out-of-range correlations when marginal statistics are mixed with pairwise subsets (Higham 2002, *Computing the nearest correlation matrix*; Ledoit & Wolf 2004, *A well-conditioned estimator for large-dimensional covariance matrices*).
  - **Shrinkage estimation** ($\hat{\Sigma} = \alpha S + (1 - \alpha) T$) pulls noisy low-sample estimates toward 0 when shared observations `c` are small, reducing MSE without hard thresholds.
- **Design decision & close alternatives:**
  - **Chosen:** When `c < n` (mismatched support between shared looks and marginal looks), compute correlation on the consistent support: weight the pairwise covariance by `c / max(n_i, n_j)` (equivalently zero-imputing unseen looks for the nonnegative `is`/`is-not` parts, or using exact Gram cosine / full-support covariance `xy / denom - (si/denom)*(sj/denom)` over the common support `denom = max(n_i, n_j)` when `c < n`, while remaining exact Pearson when `c == n_i == n_j`), and apply sample-size shrinkage `c / (c + 1)` so 1-look co-occurrences never saturate at `±1`.
  - **Alternative 1 (rejected):** Storing per-pair marginal sums `si_ij, sj_ij, qi_ij, qj_ij` in `Gram` — would triple the $O(n^2)$ memory footprint of `Gram` (already 86 MB × 4 at 4,700 concepts).
  - **Alternative 2 (rejected):** Spectral eigenvalue clamping of the $n \times n$ matrix — $O(n^3)$ eigendecomposition is prohibitive at $n \ge 5,000$ concepts per save.

---

## 2026-12-09 — 2. Continual Learning Experience Replay for Small Growing Networks (`WarpEye.learn_to_say`)

- **Component:** `projects/behemoth_eye/eye/warp_eye.py` (`learn_to_say`, `_within_turn`, `_recheck`)
- **Problem observed:** On just 2 replies (`"hello, friend!"` and `"it is noon."`), once reply A graduated from `to_say` into `watched`, training on reply B alone overwrote A because `watched` replies were only *read* after training, never included as rehearsal anchors. This caused 8 rounds (~165 s) of `to_say` ↔ `watched` ping-pong.
- **Research basis:**
  - **Experience Replay (ER)** (Chaudhry et al. 2019; Rolnick et al. 2019) and **Dark Experience Replay++ (DER++)** (Buzzega et al. 2020, NeurIPS): interleaving a rehearsal subset of previously mastered examples into every training batch aligns gradients across old and new tasks and prevents catastrophic forgetting in capacity-constrained networks.
  - Even without storing separate logit buffers, interleaving `watched` anchors into the same training batch as `to_say` (while keeping `watched` out of `to_say`'s lesson-count graduation logic) directly eliminates single-task gradient drift.
- **Design decision & close alternatives:**
  - **Chosen:** Include `watched` replies (while the turn clock has room) as rehearsal anchors inside the `learn_to_say` batch alongside `to_say`, without resetting their `watched` status or inflating their `lessons` count.
  - **Alternative (deferred):** Full DER++ logit-MSE distillation inside `PopPair.learn` — worth adding later if multi-hundred-reply speech buffers still show drift, but interleaving `watched` into the `learn_to_say` batch solves the immediate ping-pong with zero new hyperparameters.

---

## 2026-12-09 — 3. Incremental Delta-Log Persistence vs Full JSON Rewrites (`concept_web.json` & `hierarchy.json`, `OPEN_WORK 2808`)

- **Component:** `projects/behemoth_eye/eye/warp_eye.py`, `projects/behemoth_eye/eye/relations/web_edges.py`
- **Problem observed:** `concept_web.json` (3.04 GB, ~369 s) and `hierarchy.json` (6.47 GB) are rebuilt and rewritten whole on every full save even when only a small fraction of concepts changed during the turn.
- **Research basis:**
  - LSM-tree / append-only delta-log compaction vs monolithic file rewrites: full rewrites suffer $O(V^2)$ write amplification per turn; tracking dirty entities and writing only changed rows (or skipping rewrite when the underlying relation/hierarchy signature is unchanged) reduces write amplification to $O(\Delta E)$.
- **Design decision & close alternatives:**
  - **Chosen:** Track a lightweight content stamp (names count + total Gram looks + relation revision counter) on `WarpEye` and write delta-updated / dirty-only JSONL sidecars (`concept_web.delta.jsonl` / dirty-checked skip when unchanged) while keeping full `concept_web.json` / `hierarchy.json` backward-compatible for all existing readers.
  - **Alternative (deferred):** Replacing JSON entirely with binary CSR/SQLite — would require migrating every downstream cockpit and diagnostic reader simultaneously; dirty-skip + append-only delta log gives immediate savings with zero reader breakage.

---

## 2026-12-09 — 4. Anytime-Valid Confidence Sequences for Online Model Graduation (`warp2/work/side/eye_from_models.py`, `OPEN_WORK 2833.5`)

- **Component:** `warp2/work/side/eye_from_models.py` (`standing_of`, `graduated_kinds`, `can_eye_judge`)
- **Problem observed:** Checking a fixed-horizon 1-SE margin on every turn suffers from sequential peeking — repeated looks at a running stream inflate false-positive graduation rates.
- **Research basis:**
  - **Anytime-Valid Confidence Sequences** (Howard, Ramdas, McAuliffe, Sekhon 2021, *Time-uniform, nonparametric, nonasymptotic confidence sequences*, Annals of Statistics; Ramdas et al. 2023): a time-uniform lower bound adds a Law-of-the-Iterated-Logarithm / mixture factor $\sqrt{\frac{\ln(\ln(e \cdot n)) + 1}{n}}$ to the empirical standard error, remaining valid at *every* stopping time $n \ge 2$ with zero arbitrary sample caps.
- **Design decision & close alternatives:**
  - **Chosen:** Use the time-uniform Empirical-Bernstein / LIL-scaled standard error margin `se * sqrt(1 + log(1 + log(n)))` against chance `1 / len(CLASSES)` on Laplace-smoothed accuracy (`asked >= 2`), keeping zero magic thresholds while guarding against sequential peeking.
  - **Alternative (rejected):** Fixed minimum sample count (e.g. `asked >= 100`) — violates Andrew's rule against arbitrary hard numbers and delays graduation when a part is clearly 100% accurate early.
