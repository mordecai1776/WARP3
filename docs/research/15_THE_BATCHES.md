# Research survey — piece 15: the batches

**Path:** `WARP2/docs/research/15_THE_BATCHES.md`

**Header**
- *Used by:* the batch areas of `projects/master/`; `BUILD_LOG.md`.
- *Uses:* `14_THE_MASTER.md` (the stream, confidence, teachers, replay), `warp2/models/harvest.py` (whose header already records the failure this piece exists to avoid), and the sources at the end.
- *Description:* What the current research says about building a permanent, curated training set per specialty — how examples should be chosen, where negative examples belong, and how many times a fixed set may be trained on before it starts doing harm.
- *User intention:* Andrew, 2026-08-31 — *"a master batch and a batch for each specialty… all the training that the model will ever do in one big run… selected by how much they affect the models when training… all of the positive and negative examples."*

---

## 0. What was asked for, and what the evidence did to it

Three things were asked for. **Two are strongly supported and one is the part the 2024–2026 literature most consistently fails.**

| Asked for | Evidence |
|---|---|
| Permanent sets holding all the training the model will ever do | **Supported, and it is the right structure.** Accumulating rather than replacing is the proven fix for model collapse. |
| A master set plus one per specialty | **Supported**, with a specific construction that is worth +3.0 points over the obvious one. |
| Selected by how much each example moves the model | **Not supported at this scale.** Measured worse than embedding similarity, unaffordable at a 1× model ratio, and stale within one training cycle. |
| Positives and negatives together in the set | **Measured harmful**, and WARP has already done it once. |

Both open questions were put to Andrew on 2026-08-31 and decided; §4 and §5 record what he chose.

---

## 1. Accumulating is right, and it has a clean result behind it

*"All the training that the model will ever do in one big run"* describes a set that **accumulates and is never replaced**, and that is exactly the distinction the model-collapse literature turns on.

Shumailov et al. (*Nature*, July 2024) show collapse when each generation trains on data that **replaces** the last generation's. Gerstgrasser et al. (arXiv:2404.01413) show the fix and prove it: when data is **accumulated** across iterations instead, **test error is bounded by a finite constant independent of the number of iterations** — proven for linear regression and demonstrated on causal transformers, VAEs and diffusion models. Replacement gives linearly growing error; accumulation does not.

So the shape Andrew described is not merely acceptable, it is the one structure in this whole design with a theorem attached. **The batches accumulate. Nothing is ever dropped from them to make room.**

---

## 2. What selects an example — and why not influence

### 2.1 The direct negative result, at exactly this scale

*Do Influence Functions Work on Large Language Models?* (arXiv:2409.19998, EMNLP Findings 2025) measured influence methods on **Llama2-7B and Mistral-7B with LoRA r=4** — the closest published setup to this machine:

| Task | Influence methods | Plain embedding similarity |
|---|---|---|
| Harmful-data identification (8% contamination) | Hessian-free **0.1%**, LiSSA **0.3%**, DataInf **7.3%** | **97.7%** |
| Class attribution (Emotion) | 26.7–33.2% | **88.5%** |
| Backdoor detection | 26.0–42.6% | **95.7–100%** |

Three diagnosed causes, all of which apply here: when rank(H) ≪ n the Hessian term does nothing; a fine-tuned model is not at a converged optimum so the first-order derivation is invalid; and **parameter-change magnitude does not track behaviour change** — identical parameter deltas produced 0.24% and 90.71% attack success.

### 2.2 The cost argument, which is decisive on its own

*Compute-Constrained Data Selection* (arXiv:2410.16208), 600+ models, builds an explicit FLOP model and concludes that **complex selection methods are almost never Pareto-optimal under a compute constraint.** The break-even ratios of trained-model size to selector-model size: **perplexity selection ~5×, gradient selection ~10×.**

**On this machine the selector IS the trained model. The ratio is 1×** — a factor of ten below where gradient selection begins to pay for itself.

Two independent results say the same thing from the other end. *Chasing Random* (arXiv:2410.15225): across four datasets at 1k–10k budgets, *"no selection strategy beats random selection consistently"*, and **selection cost exceeded the cost of simply training on everything by up to 40×**. *Rethinking Data Selection at Scale* (ICLR 2025): seven scoring methods against random on Llama3-8B and Qwen2-7B — **the best result in the table was a random run**, and plain response-length selection (56.23%) beat training on all the data (54.58%).

### 2.3 And an influence ranking does not keep

MATES (NeurIPS 2024) measured it: a static influence model trained on one checkpoint scores **Spearman below 0.5** against oracle influences from a later checkpoint. **A frozen influence-ranked batch is wrong within one training cycle** — which is fatal for a set meant to be permanent.

### 2.4 Coverage, not importance, is what actually breaks

*Coverage-centric Coreset Selection* (ICLR 2023): importance-based selection suffers *"a catastrophic accuracy drop, performing worse than even random sampling"* at high pruning rates. Stratifying across difficulty bands instead beat prior methods by **≥19.56 points** and random by **7.04** on CIFAR-10 at 90% pruning.

And *Beyond neural scaling laws* (NeurIPS 2022) gives the rule that matters most for a small pool: **the optimal strategy inverts with data abundance — keep hard examples when data is plentiful, keep EASY ones when it is scarce**, because scarce data cannot cover the outliers and hard examples become noise. Every headline pruning result in the field was measured on pools of 10⁵–10⁶. This system's pool is 10³–10⁴.

### 2.5 What is free, and does not go stale

- **Execution pass/fail.** Already produced, a verifier rather than a proxy, and the only signal in this survey with production deployment behind it.
- **Forgetting counts** (Toneva et al., ICLR 2019). Cross-seed Pearson **89.2%** — the most stable score measured — 30% of CIFAR-10 removable with no loss, and, decisively for a permanent set, **re-measured every epoch by construction, so it cannot go stale.**
- **Loss/perplexity from a small reference model.** Superfiltering (ACL 2024): scores from a **124M** model rank-correlate with a 7B's at **Spearman 0.68–0.80**, about **20× cheaper**.
- **Re-verification.** The examples are code and tests. Re-running them catches the failure that actually matters — an example verified against a since-changed API — and costs CPU, not GPU.

### 2.6 What production actually ships

FineWeb-Edu (arXiv:2406.17557): a **linear head on an embedding model**, trained on 410k annotations, kept 8.7% of 15T tokens and moved **MMLU 33→37, ARC 46→57** — matching a baseline on ~10× fewer tokens. A tiny cheap classifier, not a gradient method. That is the template that has shipped.

**DECIDED (Andrew, 2026-08-31): correctness, coverage and forgetting.** Execution decides admission; coverage-preserving stratification across difficulty bands and specialties decides the shape; forgetting counts rank within a band. Influence is not built.

---

## 3. The master batch is a merge, not a pool

*Large-Scale Data Selection for Instruction Tuning* (arXiv:2503.01807) measured the aggregation question directly:

| How the multi-task set was built | Score |
|---|---|
| **Round-robin across per-task rankings** | **50.9** |
| Human-curated TÜLU 2 mixture | 49.5 |
| Mean-max score aggregation | 47.9 |
| Balanced random | 47.5 |

**Selecting per specialty and merging round-robin with explicit quotas is worth about +3.0 points over pooling the scores.** The master batch is therefore built *from* the specialty batches rather than beside them — which is also the cheaper thing to build.

Two supporting points. Specialty membership needs no inference: every example arrives from a labelled subsystem (test-writing, build code, describing, routing), and a label already held beats any similarity score at zero cost. And per-specialty **adapters** are what contain interference — *LoRA Learns Less and Forgets Less* (TMLR 2024) measured full fine-tuning on a code set costing **12 points** of general capability against LoRA's fraction of that, at equal target performance for instruction-style tuning.

---

## 4. Negatives: kept, and kept apart

Andrew asked for the negatives. The evidence says keep them and never put them in the training text.

**Every production pipeline discards failures from the SFT corpus.** Llama 3 keeps only rejection-sampled winners, feeding errors back as self-correction and keeping the *corrected* version. Qwen2.5-Coder drops anything failing AST checks or generated unit tests. **SWE-Gym** — the closest published analogue to this system — produced **491 successful trajectories against 5,557 unsuccessful, an 8.1% yield**, fine-tuned on the 491 for **SWE-Bench Verified 7.0% → 20.6%**, and used the failures **only to train the verifier.**

**The measured damage from doing otherwise.** Naive preference training on similar-looking pairs causes likelihood displacement (arXiv:2410.08847, ICLR 2025): refusal rate collapsed **Llama-3-8B 74.4% → 33.4%** and **Gemma-2B-IT 80.5% → 54.8%** — the smaller model was damaged too. Filtering the 5% most-similar pairs by hidden-state similarity prevented it, and beat adding an SFT regulariser.

**And WARP has already run this experiment.** `warp2/models/harvest.py` records it in its own header: WARP trained on **402 rows that were 82% examples of failing**, with **20 of 402** bound to a verified artifact, and a final harvest of `{"failed": 132, "passed": 1}` **while marking four skills "ready"**. The negative-example failure is not a hypothetical here; it is why that file has no trainer in it.

**The three sanctioned uses, each with its own evidence:**

1. **Verifier training** — SWE-Gym's design exactly, and the use with the best production evidence.
2. **KTO** (arXiv:2402.01306, shipped in HuggingFace TRL). Its contract is a **binary desirable/undesirable label, unpaired**, which is precisely the shape of an execution result. Matches or exceeds DPO from **1B to 30B** and matches it **using up to 90% fewer desirable examples** — i.e. it is built for the negative-heavy imbalance an 8% yield produces.
3. **Mistake-correction pairs** — wrong attempt, why it was wrong, the fix — trained as **positives**. Measured +1.5 to +3.4 points at 7B–70B (Findings EMNLP 2024), and that paper notes DPO underperforms here precisely because it discards the explanation.

**And a filter that is free.** Plausible near-miss negatives measured **+2.03%** average across seven benchmarks; negatives dominated by obvious errors **underperformed plain training** and caused an **11% drop on smaller models**. The distinction is available at zero cost from the execution trace: a negative that **compiles and runs and fails an assertion** is worth keeping; one that **fails to parse** is not.

**DECIDED (Andrew, 2026-08-31): a separate store, those three uses, and the near-miss filter on admission.**

---

## 5. How many times a fixed set may be trained on

Andrew's design trains continually against a fixed set, so the reuse bound is load-bearing.

*Scaling Data-Constrained Language Models* (NeurIPS 2023 best paper, 400 training runs): **up to 4 epochs of repeated data is essentially free**; beyond that returns decay, and with enough repetition the value of adding compute decays to zero.

*Unveiling Over-Memorization* (arXiv:2508.04117) gives the damage and its onset: **−2.1 points out-of-distribution accuracy, −1.7 under prompt perturbation, calibration error 0.204 against 0.145**, lower output diversity, and membership-inference AUROC rising to 70–75%. Onset is **epoch 3 at lr 2e-4**, delayed to 10+ epochs at lr 2e-5. It occurs from 0.5B to 9B and starts **earlier under full fine-tuning than under PEFT**. Mitigations that worked: **merging an early and a late checkpoint**, and down-weighting high-confidence tokens.

The counterweight is real and should be held alongside: *Data Repetition Beats Data Scaling* (arXiv:2602.11149, Feb 2026) found that at a **fixed update budget**, 32 epochs on 1,600 samples reached **39%** where 1 epoch on 51,200 reached **17%**, with gains plateauing at 32–64 epochs — and, usefully, that **training-token accuracy reliably signals when repetition has saturated.** But that is a single recent paper.

**The reconciliation:** heavy repetition buys in-distribution capability and costs out-of-distribution generalisation, diversity and calibration. For a system that must handle code it has never seen, the costs are the ones that bite. So the bound is **four passes by default**, a **small learning rate**, **saturation detected from training-token accuracy** rather than assumed, and an **out-of-distribution evaluation that is never in any batch.**

---

## 6. This does not contradict the stream

`14_THE_MASTER.md` established that nothing is trained in chunks: the gradient average's half-life is held constant in tokens so the batch size changes throughput and never the learning. This piece is about **batches in a different sense**, and the two never touch:

- **A batch here is WHAT is trained on** — a named, permanent, accumulating, curated set.
- **The stream is HOW it is fed** — one example at a time, weighted, with the decay derived from the rate.

A curated set is read *as a stream*. The two rules are orthogonal, and the word collides only in English. Where the code could be confused, this piece uses **batch** for the set and **cadence** for the feeding.

---

## 7. What has production evidence, and what does not

**Passes the bar.** Execution-based filtering of code training data (Llama 3, Qwen2.5-Coder, SWE-Gym). A tiny classifier over a large pool (FineWeb-Edu). Per-task quotas set by hand. LoRA adapters to contain interference. KTO on a binary pass/fail label (shipped in TRL, 1B–30B). Repetition at 2–4 epochs.

**Fails the bar and is not built.** Influence functions, TRAK, datamodels, DsDm, LESS, MATES, S2L, ADO, NFT, deliberate plausible-negative generation, and 32–256-epoch repetition.

**The sharpest thing in this survey:** the premise *"select by how much each example moves the model"* is the single part of the design the 2024–2026 literature most consistently fails to support at one consumer GPU with a few thousand verified examples. What the evidence says pays there is **verification, deduplication, coverage-preserving stratification, and per-specialty adapters.** Andrew's other two instincts — accumulate rather than replace, and one set per specialty — are both right and both have results behind them.

---

## Sources

Selection and cost: Do Influence Functions Work on LLMs? (arXiv:2409.19998, EMNLP Findings 2025) · Studying LLM Generalization with Influence Functions (arXiv:2308.03296) · DataInf (ICLR 2024) · TracIn (NeurIPS 2020) · TRAK (ICML 2023) · DsDm (ICML 2024) · LESS (ICML 2024) · Compute-Constrained Data Selection (arXiv:2410.16208) · Chasing Random (arXiv:2410.15225) · Rethinking Data Selection at Scale (ICLR 2025) · Large-Scale Data Selection for Instruction Tuning (arXiv:2503.01807)

Coresets and coverage: Beyond neural scaling laws (NeurIPS 2022) · Coverage-centric Coreset Selection (ICLR 2023) · Deep Learning on a Data Diet (NeurIPS 2021) and its reproduction (arXiv:2303.14753) · Example Forgetting (ICLR 2019) · Perplexed by Perplexity (arXiv:2405.20541) · Superfiltering (ACL 2024) · S2L (NeurIPS 2024) · FineWeb-Edu (arXiv:2406.17557)

Negatives: Llama 3 Herd of Models (arXiv:2407.21783) · Qwen2.5-Coder (arXiv:2409.12186) · SWE-Gym (arXiv:2412.21139, ICML 2025) · KTO (arXiv:2402.01306) · Unintentional Unalignment / likelihood displacement (arXiv:2410.08847, ICLR 2025) · Smaug/DPOP (arXiv:2402.13228) · Can LLMs Learn From Mistakes? (Findings EMNLP 2024) · How much do LLMs learn from negative examples? (arXiv:2503.14391) · Not All Negative Samples Are Equal (arXiv:2602.03516)

Repetition and staleness: Scaling Data-Constrained Language Models (NeurIPS 2023) · To Repeat or Not To Repeat (NeurIPS 2023) · Data Repetition Beats Data Scaling (arXiv:2602.11149) · Unveiling Over-Memorization (arXiv:2508.04117) · Is Model Collapse Inevitable? (arXiv:2404.01413) · Model collapse (Nature 631, 2024) · MATES (NeurIPS 2024) · Temporal Dependence of Training Data Influence (ICLR 2025) · LoRA Learns Less and Forgets Less (TMLR 2024)
