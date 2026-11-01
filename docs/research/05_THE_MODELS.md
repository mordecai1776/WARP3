# Research survey — piece 5: the models

**Path:** `WARP2/docs/research/05_THE_MODELS.md`

**Header**
- *Used by:* the build of `warp2/models/`; the `BUILD_LOG.md` entry for piece 5.
- *Uses:* WARP's `state/model_scorecard.jsonl` and its 752 judgements; `docs/research/04_THE_GATE.md` (what the work is judged by); the sources at the end.
- *Description:* What actually does the work — which model, chosen how, escalated when, and judged by what. Measured against WARP's 759 recorded generation attempts.
- *User intention:* Andrew — the tag network's weights are the scoreboard, and the same mechanism should pick a model. "find the best by use… well use and how well it did."

---

## 0. The numbers this piece answers to

WARP's own scorecard, **759 recorded attempts across six models**:

    model                          attempts   error rate   file size
    qwen2.5-coder-7b-gguf               268       0.813      4.68 GB
    qwen-coder-1_5b                     207       0.826         —
    qwen3-1.7b                          126       0.833      4.06 GB
    qwen3.5-9b-iq4xs-gguf               110       0.973      5.17 GB
    granite-4.1-3b                       44       0.795      6.81 GB
    qwen3.5-9b-gguf                       4       1.000      5.68 GB

Three things fall straight out of that table, and all three are uncomfortable:

**1. Nothing worked.** The best error rate on the board is **79.5%**. Across every model and every kind of work, roughly four attempts in five produced something the gate would not take.

**2. Size bought nothing.** From 1.5B to 7B the error rate moves **1.3 percentage points** — 0.826 to 0.813. That is noise. WARP escalated up a ladder ordered by size, and the ladder was flat.

**3. The biggest model was the worst.** The 9B quantised model failed **97.3%** of 110 attempts, and the unquantised one failed all four. This is not a mystery: **98 of WARP's 1,238 recorded complaints (7.9%) are deadline overruns**, named against `granite-4.1-3b` and `qwen3-1.7b` — *"exceeded 1176.00s hard deadline"*. On this hardware a bigger model does not answer worse; it mostly does not answer.

So the honest reading of WARP's model layer is: **the escalation ladder was ordered by the one property that did not predict anything, and the property that did — whether the thing finishes at all — was never in the ordering.**

---

## 1. Where the field is, 2026

### 1.1 What small models can actually do

The 2026 empirical study of small models on code generation, by size band:

    ≤1.5B    best 0.59 pass@1 (OpenCodeInterpreter 1.3B); Qwen2.5-Coder 1.5B 0.54
    ≤3B      best 0.59 pass@1 (Qwen2.5-Coder 3B); StarCoder2 3B 0.42
    ≤10B     best 0.67 pass@1 (OpenCodeInterpreter 6.7B); Qwen2.5-Coder 7B 0.65

and the cost of climbing: **"for 10% performance improvement, models can require nearly a 4x increase in VRAM"**. Certain 3B models match or beat some 7B ones.

Read against §0 this is reassuring in one way and damning in another. **Reassuring:** the 1.5B → 7B gap on a benchmark is about 11 points, not a category change, so WARP's flat ladder is roughly what the literature predicts. **Damning:** these models pass 54–67% of HumanEval-style problems and WARP measured them at 17–20% against its gate. The gate is not HumanEval. It asks for a file that realises a stated intention, uses every parameter it declares, keeps the names a paired test imports, and does its work when called rather than when imported. **A benchmark pass rate is not a forecast for this.**

### 1.2 Escalation, characterised

The 2026 decision-theoretic treatment of cascades finds:

- the optimal policy is a **single shadow price λ** equating the expected benefit of escalating to λ times the expected downstream cost — escalate when the quality gain justifies what it costs to get it;
- **a two-model pair is enough**: optimised longer cascades gave *"no practically meaningful held-out gains"* over two;
- at 90% of ceiling quality the pair reaches up to **79.5% cost reduction** versus always using the best model;
- and the sharpest result — **a lightweight pre-generation router beat the cascade on 4 of 5 datasets.** Cascades are limited by the cost of generating at all, not by routing signal.

**Choosing before generating beats escalating after.** That is the finding that decides this piece's shape, and it happens to be the mechanism WARP2 already has.

### 1.3 The mechanism already exists

`warp2/store/tagnet.py` picks a reading of the tag network by weight, where the weight is a running blend of *how much it has been used* and *how well it did*, drawn proportionally so a reading that is behind still gets its share of trials. Andrew asked for that on 2026-08-27 — *"add weights to tagnet configurations that way it can find the best by use"*, then *"well use and how well it did"*.

A model is a reading of the same kind: a named way of producing an answer, whose standing should come from what it has actually produced. **Purposes are separate scoreboards** in the tag network already, and *kind of work* is exactly a purpose — the model that writes a good test is not necessarily the one that repairs an artifact.

---

## 2. What this means for WARP2's models

### 2.1 The choice is made before generating, by measured weight, per kind of work

Not by size. Not by a hand-written order. `TagNet.choose(purpose=f"work:{kind}")`, and `record_use` afterwards with what the gate said. One mechanism, already built, already tested, already carrying its own prior so a model cannot be crowned on one lucky run.

### 2.2 Cost is measured seconds, not parameters

WARP's ladder was ordered by size and its worst model was its biggest. The thing that predicted failure was **not finishing**. `Deadlines` already measures the typical cost of a verb from its own history; a model's cost is measured the same way and it is part of the choice, not a footnote to it.

### 2.3 The ladder is two rungs, and the second one has to earn itself

Per §1.2, longer cascades gave nothing. So: one attempt with the chosen model; on a gate refusal, **one** escalation — and only when the refusal is of a kind that escalating plausibly fixes. §2.5 of the gate survey has the repair rates by error type: name errors ~77%, syntax ~66%, **logic ~45%**. A syntax error is worth another try; a file that does not realise its intention at all is a different model's problem or nobody's.

### 2.4 The model never closes its own work

Already true and worth stating here: the worker returns content, the gate judges it, the write gateway puts it down, and `truth.py` closes the unit only when the gap the unit was raised for has closed. **Nothing a model says about its own output counts.**

### 2.5 The backend is injected, and this piece does not care what it is

A model is a callable that takes a prompt and returns text. Whether that is a local server, a subprocess, or a person is not this file's business — which is also the only way any of it can be tested here, where there is no model at all.

### 2.6 The honest expectation to write down now

WARP's best measured acceptance was **20.5%**. If WARP2's first real run lands anywhere near that, the piece is working as designed and the ledger will move slowly. The gate's scoreboard (§3.2 of piece 4) is what will say whether a low number means the standard is right or the standard is unreachable — and that question, not the acceptance rate itself, is the one this piece has to keep answerable.

---

## Sources

- *Is Escalation Worth It? A Decision-Theoretic Characterization of LLM Cascades* (2026) — https://arxiv.org/html/2605.06350v1
- *Cluster, Route, Escalate: Cascaded Framework for Cost-Aware LLM Serving* (2026) — https://arxiv.org/html/2606.27457
- *Assessing Small Language Models for Code Generation: An Empirical Study with Benchmarks* (2026) — https://arxiv.org/html/2507.03160v4
- WARP, `state/model_scorecard.jsonl` (759 attempts) and `state/activity/events.sqlite3` (752 judgements), measured 2026-08-27.
