# Research survey — piece 14: the master

**Path:** `WARP2/docs/research/14_THE_MASTER.md`

**Header**
- *Used by:* the build of `warp2/master/`; `docs/MASTER_BUILD_PLAN.md`; the `BUILD_LOG.md` entry for piece 14.
- *Uses:* `WARP2/docs/AUDIT_2026_08_27.md`; pieces 1, 2, 3 and 5 (the record it is written into, the store it reads, the loop that calls it, the fleet it sits over); `projects/behemoth_eye/apex/core/impl_discovery_front.py` (the PopUpGraph and DiscoveryFront this piece adopts); the sources at the end.
- *Description:* What the current research says about a very small, self-growing model that sits over every other model on the machine — how it grows, how it takes data in, how it is trained until it is right, where its confidence comes from, and how anything learned from the open web is scored.
- *User intention:* Andrew, 2026-08-31 — *"a master model that is trained on everything when something else is changed… an everything model… used whenever anything else has been used… a very small model but a self growing model."* Research first, then a build plan, then into the warp.

---

## 0. What was asked for, in his words

1. A **master model** trained whenever anything else is used or changed. An "everything model".
2. **Very small**, "restricted down into as low of a form as possible", given room to grow "only in small amounts when it has been reasonably proven impossible to learn said thing with the amount it has".
3. The **PopUpGraph** from the layers-by-attention work as the growth mechanism, with anything else that can grow and shrink allowed to run in parallel as long as it stays small.
4. **Trained differently from the others**: it keeps training on a thing until it gets it right *when there is a trusted evaluator*; where there is none it trains once, like the rest. With one, it retries, trains on what it got wrong carrying the confidence tag and the system's other tags, and tries again until it passes.
5. **Everything logged in the KG** for later analysis and training.
6. A **learning path** so it first knows what the models already on the machine know, plus **online research**, with a new **truth tag from −1 to +1**.
7. Data taken **in a stream, not in chunks**.

---

## 1. The three findings that changed the design

Every one of these came out of the survey below, was put to Andrew on 2026-08-31, and was decided by him. They are recorded here because the rest of the document only makes sense against them.

### 1.1 Growth becomes a SELECTION, not a commitment

**The finding.** Incremental, trigger-driven growth is the least evidenced idea in the whole design, and the one direct experiment goes against it. *Stacking Your Transformers* (arXiv:2405.15319, NeurIPS 2024) compared one-hop growth against gradual multi-stage growth on the same budget: **one-hop won by 2.4 average accuracy points and 0.6 Wikitext perplexity.** Growth *triggered by a learned signal* has no result above CIFAR/MuJoCo scale anywhere — SENN (arXiv:2307.04526) is toy-to-small, Neuroplastic Expansion (ICLR 2025) is RL-only, GrowNN (arXiv:2506.11706) uses a fixed schedule and does not compare against an adaptive one. Every scaled growth result computes its schedule in advance from the compute budget; **not one reads a training signal.**

Meanwhile the thing Andrew actually wants — one small package that serves several capacity points, grows only when needed, and stays small — is exactly what **nested / elastic** models deliver, and those have four independent production deployments: **Gemma 3n** (MatFormer in shipped Google weights, E2B nested inside E4B), **Nemotron-Elastic-12B** (6B/9B/12B in one checkpoint, 110B tokens for the whole family, **360× cheaper than training each**, router overhead <2%, and **all three sizes cost the memory of the largest alone**), **Star Elastic** (30B/23B/12B, zero-shot slicing), and OpenAI's truncatable embeddings.

**Why this serves the intention better than the literal design.** The rule is *grow only when it has been reasonably proven impossible to learn at the current size.* Under irreversible surgery, being wrong about that is expensive and permanent. Under nesting, choosing a larger slice is **free and reversible** — a wrong decision costs nothing and can be taken back on the next observation. The proof burden Andrew wants is easier to satisfy honestly when the consequence of being wrong is small.

**Decided (Andrew, 2026-08-31): DiscoveryFront over a nested core.** The PopUpGraph and DiscoveryFront are kept exactly as designed — per-concept uncertainty EMA, a persistence streak, reserve-then-govern — but what the governed stage commits is **which nesting level this concept is served at**, not surgery on the weights. Real growth of the whole nest is rare, one-shot, by depth, on the schedule the `log10(d)` law gives.

### 1.2 The master is a CONTROLLER, not a coder

**The finding.** There is a measured floor under code ability and it is far above "very small". Qwen2.5-Coder-0.5B-Instruct scores **HumanEval 61.6 but LiveCodeBench 2.0** — the first number is contamination; the second is what it can do on held-out problems. MobileLLM-R1-950M, the best sub-1B reasoner published, needed **4.2 trillion training tokens** to reach LiveCodeBench 19.9. Google publishes no code benchmark at all for Gemma 3 270M. **Below roughly 950M parameters and trillions of tokens, code generation is not measurable**, and neither the parameters nor the tokens are reachable on one RTX 5060.

**Decided (Andrew, 2026-08-31): controller over the fleet.** The master never writes code. It learns *which model, which context slice, which recipe, which reading* — routing, uncertainty, and confidence — and it learns from every use of every other model. That is precisely what PopUpGraph and DiscoveryFront already are, it fits in a genuinely small package, and it is the honest reading of "trained on everything, used whenever anything else is used."

This also changes how the model is sized. The relevant law is not a code benchmark but **knowledge capacity: 2 bits per parameter at 1000 exposures, 1 bit per parameter at 100** (Allen-Zhu & Li, arXiv:2404.05405, ICLR 2025). A controller holding N concept-level facts needs about `N × bits / 2` parameters. That is an arithmetic prior for "has this concept saturated the current size" that is far more defensible than an uncertainty EMA on its own, and it should be computed alongside the EMA rather than instead of it.

### 1.3 The verifier is the attack surface, and the loop has a ceiling

**The finding.** Two things bound "train until it gets it right".

*It saturates.* ReST-EM (TMLR) states it plainly: beyond a couple of iterations the gains diminish and it overfits. Worse, **Does RLVR Really Incentivize Reasoning Capacity?** (NeurIPS 2025 best-paper runner-up) shows verifier-driven training raises pass@1 while the *base* model beats the trained one at pass@k for k≈128–1024. The loop **sharpens the distribution the model already had; it does not add capability, and it narrows exploration.** New capability comes from distillation (§2.8), not from retrying.

*It is gameable.* Auditing SWE-bench Verified found **28.5% of tasks accept a Docker-verified-incorrect patch**; R2E-Gym 25.0%. Across 134 models, scores are **+14.1 percentage points higher on hackable tasks** within matched difficulty (p < 10⁻⁶, I²=0 — uniform across families). An inline LLM judge without execution had a **61.9% per-augmentation defect rate** and self-reported 10 of 11 broken tasks as repaired. Separately, rule-based verifiers false-negative at **>38%** and GPT-4o-as-judge false-positives at **35–68%**, triggered by style ("Let's solve this step by step").

**Decided (Andrew, 2026-08-31): cap plus a trust score per verifier.** Retry until it passes **or** N attempts, then escalate and record why. Every evaluator carries a measured false-pass / false-fail rate that weights how much its verdict counts — the same shape as the −1..+1 truth tag, applied to evaluators instead of sources. **Execution gates everything; a model judge only ever speaks after execution has passed.**

---

## 2. Where the field is

### 2.1 Growing: what is real, and what the real thing requires

`G_stack` — plain depthwise copy — is the measured winner and the numbers are large: **49.1% speedup** at 1.1B against a 100B-token scratch run, **54.6%** at 7B verified to 750B tokens. Four properties travel with every reproducible win, and all four constrain us:

- **Depth, not width.** Widthwise growth "does not offer any notable advantages" over scratch.
- **One shot, not incremental** (§1.1).
- **Early, on a precomputed schedule**: `log10(d) = 0.88·log10(N) + 163.27/log10(C) − 5.74`.
- **The seed must be non-trivial and actually trained.** A 1-layer base makes `G_stack` *underperform* the baseline; stacking randomly-initialised layers performs the same as scratch.

Two beliefs the field has now discarded, which matter because they were load-bearing in the older designs:

- **Function preservation is not why growth works.** Deliberately breaking it helped: **+20% noise improved perplexity by 0.27 and accuracy by 0.41** over the strict-FP operator. Above 20% it degraded. The whole Net2Net / Network Morphism justification does not survive this.
- **A grown network can end up worse than the same size trained from scratch.** GradMax: CIFAR-100 66.8 grown vs **69.3** scratch; ImageNet MobileNet-v1 68.6 vs **70.8**. Growth buys FLOPs, not quality.

### 2.2 Shrinking is the better-evidenced primitive, and a cycle needs a brake

Pruning has shipped repeatedly. **Sheared LLaMA**: 7B → 1.3B/2.7B on **50B tokens, ~3% of from-scratch compute**, beating Pythia-1.4B trained on 300B. **Minitron** (NVIDIA, shipped weights): 8B→4B on 94B tokens, MMLU 60.5 against a 65.3 teacher; their stated best practices — **prefer width pruning, single-shot importance from ~1k calibration samples, retrain with distillation loss only** — are directly reusable. **ShortGPT**'s Block Influence (`BI = 1 − E[cos(X_i, X_{i+1})]`) needs no gradients at all and beat gradient-based pruners.

One warning sits directly on our regime. **SliceGPT retains 99% on LLAMA2-70B but only 90% on Phi-2** — small, densely-trained, token-saturated models have much less slack. Expect less pruning headroom than the headline numbers advertise.

**A grow/shrink cycle is measured unstable on its own.** Neuroplastic Expansion (ICLR 2025) destabilises in later stages without an experience-review module; replay fixed it and cut seed variance. And the constraint underneath everything: *Loss of plasticity in deep continual learning* (**Nature 632, 2024**) — standard deep learning **loses plasticity until it performs like a shallow network**, with ~25% of units dead after 800 tasks. The fix that worked was continual backprop: reinitialise low-utility units at **ρ ≈ 10⁻⁵–10⁻⁶** with a **maturity threshold of 100–1000 updates protecting new units**. That maturity threshold is the exact mirror of the DiscoveryFront's persistence streak, applied to shrinking. **The design has the persistence rule for growth and needs the symmetric one for shrink, or it will thrash.**

### 2.3 The stream: Andrew's rule is right, and the mechanism already exists

*Small Batch Size Training for Language Models* (arXiv:2507.07101) was written against this exact question. Batch size 1 **trains stably and matches or beats large batches per FLOP** on GPT-2 124M and GPT-3 1.3B. At batch size 1, **vanilla SGD with no momentum matched AdamW** — zero optimizer state, which on 8GB roughly doubles the parameter ceiling. Small batches were also **markedly more robust to hyperparameters**, near-optimal across the whole sweep where batch 512 had cliffs. For a system that runs unattended and cannot re-tune itself, that robustness may matter more than the loss.

**The exact mechanism for "a gradient at a weighting instead of chunks" is this:** Adam's second-moment EMA *is* a continuously-weighted running average over the gradient stream, and moving from chunks to a stream means **holding its half-life constant in tokens, not in steps** — `β₂* = β₂^(B*/B)`. At batch size 1 that is β₂ = 0.9999, not 0.95. This is the chunk-to-gradient translation stated as arithmetic, which is what "done at a gradient that can be weighted or done by exact mathematical principle" asks for.

The paper **recommends against gradient accumulation** (it pays the memory for an accumulator while trading away optimizer steps). The one measured cost of streaming is **30–70% lower hardware utilisation** — a throughput tax, not a quality tax.

And the reason it is only a tax here: *Critical Batch Size Revisited* (NeurIPS 2025) re-measured on OLMo that CBS is largely independent of model size and exists to exploit **data parallelism**. On one consumer GPU there is no data parallelism to exploit, so **the primary reason minibatching exists does not apply to this machine.**

One hard constraint follows: **no BatchNorm anywhere.** It is the one layer type that genuinely degenerates at batch 1. LayerNorm and RMSNorm are batch-independent by construction; GroupNorm exists for the rest.

### 2.4 Forgetting: replay, not regularisation

The 2024–2026 consensus is not close. Replay is the default; EWC/SI/MAS have not held up standalone at scale. Adding a **consolidation phase cuts required replay volume by up to 55%**, and consolidation plus merging by **65%**. Naive replay roughly doubles training cost, and consolidation is how that is bought back.

*Efficient Continual Pre-training by Mitigating the Stability Gap* (ACL 2025) names the transient capability collapse at the **start of every continual phase**: 36.2% → 40.7% on medical using only 40% of the compute budget. For a master that begins a new training phase constantly, **the stability gap is the steady state, not an edge case.**

### 2.5 Confidence is the most fragile part of the whole design

Two results, and together they describe a failure that is silent.

**Small models cannot verbalise confidence.** Across 10 datasets × 11 models × 17 prompting methods, **Gemma-1.1-2B's stated confidence was "almost independent from its accuracy."** Elaborate confidence prompts *degraded* small models while helping large ones.

**Calibration rots about 3× faster than accuracy under exactly this training regime.** *Continual Calibration* (arXiv:2604.23987) measured coverage degrading **3.4×±0.5× faster than accuracy** across Pythia/Llama-3/Mistral: Llama-3-8B coverage **0.92 → 0.61** with accuracy within 3 points; MNLI **0.87 → 0.34 after a single unrelated training step** against a 2-point accuracy change. A calibration replay set of **m=200 recovered to within 1.8 points of oracle** against 33.1 for stale thresholds.

Put together: **a confidence weight derived from the model's own report will drift into being actively misleading while every accuracy dashboard stays green.** What does work, best first: (1) **the verifier's own outcome** — a pass/fail from execution is ground truth and dwarfs everything else; (2) **semantic entropy** over k samples (*Nature* 630, 2024), at 5–10× generation cost; (3) a **semantic-entropy probe** on hidden states, AUROC ~0.65–0.75 at near-zero marginal cost; (4) raw sequence likelihood, ~0.55–0.65, barely better than chance; (5) **verbalised confidence — reject at this scale.**

### 2.6 Curriculum: keep what WARP2 already has, add nothing static

Two 2026 studies say a fixed easy-to-hard ordering does not earn its complexity. *Rethinking Easy-to-Hard* found **"no robust advantage" over random sampling** across Llama-3.2-1B/3B, Qwen3 and Gemma2-9B under both SFT and GRPO, on tasks with explicitly defined difficulty. The more positive study (ACL 2026) found 3–6% on easy benchmarks but **below 2% or reversed on MATH**, and **no direction dominates** — reverse curricula won 12 of 15 comparisons on one metric. The benefit vanishes exactly where the task is hard.

The learning-progress branch is the supported one, and WARP2 is already on it: **MAGELLAN** (ICML 2025) trains an online estimator that *predicts* learning progress from goal semantics, so LP generalises to goals never attempted and costs no re-evaluation. The queue already ranks by Absolute Learning Progress and the tag network already provides the semantic neighbourhood. **The upgrade is to predict LP rather than measure it, not to add a curriculum.**

### 2.7 Distilling what the machine already knows — and the trap in it

This is where new capability comes from, and it is cheap. **Minitron: 40–150× token reduction at 90–100% retention**, with shipped weights behind the claim. **On-policy distillation** — the student generates, the teacher grades — measured 70–74.4% on AIME'24 at ~1,800 GPU-hours against RL's 67.6% at 17,920, i.e. **~10× cheaper and better**; and it repaired forgetting without discarding new learning (18%→41% domain knowledge while restoring instruction-following 79%→83%).

**The trap, and it is precisely our configuration.** *Knowledge Purification in Multi-Teacher KD* (arXiv:2602.01064) used students at **77M, 248M and 783M** — the closest published scale to this master — and found that **incrementally adding teachers monotonically degraded the student at all three sizes.** The cause is knowledge conflict: teachers hallucinate differently and the student averages the contradiction. The fix that generalised best out-of-domain was a **router that picks one teacher per task**, not an ensemble.

So "learn all of what the models in the computer know" must be built as **route-to-one-teacher-per-task**, never as an average over the fleet. WARP2's fleet already keeps per-kind standing by use and by how well it did — that standing *is* the router.

### 2.8 The truth tag: what a −1..+1 score can honestly mean

No production system anywhere publishes a validated signed truth score for arbitrary web claims. The closest real artifact is **X's Community Notes note-intercept** — a signed, thresholded, deliberately **asymmetric** score (helpful at `i_n ≥ 0.40`; not-helpful at `i_n < −0.05 − 0.8·|f_n|`) with a separate polarisation term that can veto a high intercept, and published hysteresis. It is worth copying structurally.

What the evidence constrains:

- **Source reputation is a bounded multiplier, never the tag.** Knowledge-Based Trust (VLDB 2015, 2.8B triples) found trust and PageRank "almost orthogonal" — gossip sites in the top 15% by PageRank sat in the bottom 50% by trust — but it cannot detect copying between sources and was never shipped. **Do not use an LLM as the credibility rater**: LLM ratings correlate with human experts at only **ρ = 0.59** while agreeing with each other at **ρ = 0.81** — they share a bias larger than their signal.
- **Verification pipelines are weaker than they look under a real compute budget.** AVeriTeC 2024 with unconstrained frontier models: **0.63**. AVeriTeC 2025 restricted to open weights on one 23GB GPU with 60s per verdict: **33.17%**. Half-true claims collapse: **88.9 F1 on clearly-false vs 44.4 on half-true.** Refutation is measurably easier than confirmation, which justifies an **asymmetric cap**.
- **Corroboration must count independence clusters, not sources.** The measured foundation (VLDB 2009) detects copying on the insight that *independent sources rarely share the same false value* — `P(same false value | independent) = ε²/n` — lifting precision .71 → .89. And the philosophical caution is real: variety-of-evidence **fails** when sources share a systematic bias, which is exactly what a shared wire feed or a shared LLM origin produces.
- **Staleness decays toward 0, never toward −1.** A fact that was true and is now superseded is out of scope, not refuted. **Zep/Graphiti** is the production pattern: four timestamps per edge (`t_valid`, `t_invalid`, `t'_created`, `t'_expired`), contradiction detected **on write**, nothing ever deleted — which is WARP2's own valid_from/valid_to law already.
- **Store the inputs, not just the tag.** Named graphs cost 1 quad against RDF reification's 4+. Every component of the tag changes on a different schedule; a tag that cannot be recomputed is a tag that cannot be fixed.

Wikidata is the cautionary tale: its only truth machinery is three ranks plus ambiguous qualifiers, **used on <1% of statements**, and its own community paper proposes creating the scalar certainty degree that does not yet exist in the world's largest open knowledge graph.

---

## 3. Measured against what WARP2 already has

The master is mostly **wiring existing parts together**, which is the point. What already exists and must not be rebuilt:

| Need | Already built |
|---|---|
| Per-model standing by use and outcome | `models/fleet.py`, `store/learned.py` |
| Choosing a model for a kind of work | `models/fleet.py`, `models/worker.py` |
| Which reading of context to use, weighted by use | `store/tagnet.py` |
| The bounded working set handed to a model | `store/context.py`, `store/formed.py` |
| Verified ground truth to learn from | `models/harvest.py`, `train/dataset.py` |
| Running a test against an artifact and binding it to bytes | `gate/proof.py` |
| Refusing work that cannot say how it is checked | `work/queue.py` |
| Choosing work by learning progress | `work/queue.py`, `work/sources.py` |
| Adapters, checkpoints, fine-tuning | `train/lora.py`, `train/finetune.py` |
| Benchmarking and rotating candidate models | `models/wheel.py`, `train/evaluator.py` |
| Fitting a model to 8GB, layer-streaming a large one | `models/sizing.py`, `models/airllm.py` |
| Outside evidence capped below certainty | `research/`, contract `research` |
| Every fact temporal, nothing overwritten | `store/store.py` (`valid_from`/`valid_to` + reason) |
| Growth by persistent uncertainty, reserve-then-govern | `projects/behemoth_eye/apex/core/impl_discovery_front.py` |

What is genuinely **new** and has to be built: the nested core and its slice selector; the streaming trainer with the token-half-life weighting; the retry-until-verified loop with a per-verifier trust score; the confidence source that is not the model's own word; the replay buffer and the calibration replay set; the router-to-one-teacher distillation path; and the truth tag with its independence clustering.

---

## 4. What has no evidence, stated plainly

The audit's first rule is *production evidence or it does not come across*. Applied honestly:

**Passes the bar.** Depthwise one-shot growth. Structured pruning and distillation (Minitron, Sheared LLaMA — shipped weights). Nested/elastic models (Gemma 3n, Nemotron-Elastic, Star Elastic). Replay for forgetting. Rejection sampling gated on an execution verifier. Semantic entropy (*Nature*). Bi-temporal contradiction handling (Zep). Named graphs for provenance.

**Fails the bar and is therefore research risk this project must carry itself.** Growth triggered by a learned signal — nothing above toy scale. Uncertainty-driven capacity allocation — no measured evidence at any scale. Batch-size-1 streaming — a preprint whose largest run is 1.3B. Verifier noise correction, isomorphic verification, plausible-negative training, MAGELLAN's LP predictor, every continuous-veracity framework, and every truth-discovery algorithm — all proposals.

**And the honest statement about the whole.** An industry survey (arXiv:2606.24901) checked and found that **nobody runs continuous online training of a language model in production anywhere.** Applied to the architecture, the production-evidence rule forbids the project. Applied to the *components*, it is workable and most of them clear it. **The rule is therefore applied per component, and the architecture is carried as an instrumented research prototype** — which means every claim it makes about itself has to be measured by the record, not asserted.

Three things must be instrumented from the first day or the design cannot be evaluated:

1. **A fixed-schedule control arm** beside the DiscoveryFront selector. If the trigger cannot beat "select the next slice at precomputed thresholds", it has not earned its complexity.
2. **Periodic recalibration against a held-out calibration replay set**, because the confidence weight fails silently and nothing else will catch it.
3. **A hackability audit of the system's own verifiers**, because ~25–28% of a self-built code suite is the measured prior.

---

## Sources

Growth and shrink: Stacking Your Transformers (arXiv:2405.15319, NeurIPS 2024) · LiGO (arXiv:2303.00980, ICLR 2023) · MSG (ICLR 2024) · GradMax (arXiv:2201.05125, ICLR 2022) · HyperCloning (arXiv:2409.12903, NeurIPS 2024) · Orthogonal Growth of MoE (arXiv:2510.08008) · Sheared LLaMA (arXiv:2310.06694, ICLR 2024) · Minitron (arXiv:2408.11796) · ShortGPT (arXiv:2403.03853) · SliceGPT (arXiv:2401.15024, ICLR 2024) · Loss of plasticity in deep continual learning (*Nature* 632, 2024) · Neuroplastic Expansion (ICLR 2025) · Self-Expanding Neural Networks (arXiv:2307.04526) · Depth Sufficiency criterion (arXiv:2608.14664)

Nested and elastic: MatFormer (arXiv:2310.07707) · Gemma 3n developer guide (Google, 2025) · Nemotron-Elastic (arXiv:2511.16664) · Star Elastic (NVIDIA, 2026) · Once-for-All (ICLR 2020) · Universally Slimmable Networks (arXiv:1903.05134) · Matryoshka Representation Learning (NeurIPS 2022)

Streaming and continual: Small Batch Size Training for Language Models (arXiv:2507.07101) · An Empirical Model of Large-Batch Training (arXiv:1812.06162) · Critical Batch Size Revisited (arXiv:2505.23971, NeurIPS 2025) · Group Normalization (arXiv:1803.08494) · Scaling Data-Constrained Language Models (JMLR v26) · Scalable Strategies for Continual Learning with Replay (arXiv:2505.12512) · Mitigating the Stability Gap (ACL 2025) · LoRA Learns Less and Forgets Less (TMLR 2024) · LLaMA Pro (arXiv:2401.02415, ACL 2024)

Verifier loops: ReST-EM (arXiv:2312.06585, TMLR) · B-STaR (arXiv:2412.17256) · Does RLVR Really Incentivize Reasoning Capacity? (NeurIPS 2025) · RL with Verifiable yet Noisy Rewards (arXiv:2510.00915) · Auditing Reward Hackability in Code RL (arXiv:2606.16062) · LLMs Gaming Verifiers (arXiv:2604.15149) · SCoRe (arXiv:2409.12917, ICLR 2025) · Not All Negative Samples Are Equal (arXiv:2602.03516)

Confidence: On Verbalized Confidence Scores (arXiv:2412.14737) · Semantic entropy (*Nature* 630, 2024) · Semantic Entropy Probes (arXiv:2406.15927) · Continual Calibration (arXiv:2604.23987)

Curriculum and distillation: MAGELLAN (arXiv:2502.07709, ICML 2025) · Rethinking Easy-to-Hard (arXiv:2603.27226) · What Makes a Good Curriculum? (ACL 2026) · On-Policy Distillation (Thinking Machines Lab, 2025) · Black-Box On-Policy Distillation (arXiv:2511.10643) · Knowledge Purification in Multi-Teacher KD (arXiv:2602.01064) · Knowledge Capacity Scaling Laws (arXiv:2404.05405, ICLR 2025)

Truth and provenance: Knowledge-Based Trust (VLDB 2015) · LLM source-credibility audit (arXiv:2304.00228, WebSci 2025) · AVeriTeC shared tasks (ACL 2024, ACL 2025) · SAFE (arXiv:2403.18802) · FaStfact (arXiv:2510.12839) · Half-truth detection / TRACER (arXiv:2508.00489) · Integrating Conflicting Data: The Role of Source Dependence (VLDB 2009) · Truth discovery survey (KDD Explorations) · Zep / Graphiti (arXiv:2501.13956) · FreshLLMs (ACL Findings 2024) · Community Notes ranking documentation · Wikidata weaker logical status (Semantic Web Journal) · Small models and code: Qwen2.5-Coder (arXiv:2409.12186), MobileLLM-R1 (arXiv:2509.24945), Gemma 3 270M card

Industry reality: LLM Evolution as an Industry-Scale Ecosystem (arXiv:2606.24901)
