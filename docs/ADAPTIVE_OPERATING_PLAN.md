# WARP2 Adaptive Operating Plan

## Purpose

Make WARP2 allocate time, models, research, and training from measured gains
while preserving the existing guarded pathway, knowledge graph, and three tag
types as the only durable source of truth.

## Operating rule

Every meaningful action produces an evidence record and a tag-supported KG
fact. The scheduler consumes those facts; it does not maintain a competing
ledger of truth. A score is useful only when it points to a reproducible
outcome: closed work, a verified artifact, a held-out improvement, a reduced
failure rate, or a newly usable capability.

## Build sequence

### 1. Control plane and safety

- Keep one card runner and one web runner per state directory.
- Add a visible run state: `working`, `waiting`, `blocked`, `stopped`, or
  `degraded`, with the current action, age, and next fallback.
- Keep heartbeat, meaningful-output, circuit-breaker, and ALL_STOP behavior
  separate.
- Record every state transition through the pathway and tag it into the KG.

### 2. Evidence and evaluation

- Define one gain event shape for all parts and lanes.
- Link every gain to its action, inputs, model, cost, verification, and
  downstream effect.
- Separate activity metrics from outcome metrics in the observer.
- Add held-out probes for model, Eye, research, and code capabilities.

### 3. Adaptive allocation

- Extend the adaptive side-step scores to model selection, research topics,
  queue kinds, and training blocks.
- Use bounded exponential moving averages with cold-start exploration, minimum
  coverage, and a circuit breaker for repeated no-value attempts.
- Allocate by expected verified gain per unit time, with explicit reservations
  for user work, repair work, and exploration.

### 4. Work portfolio

- Give each queue kind a measured capacity and an admission score.
- Stop raising work when its expected value is below the current portfolio
  threshold, while preserving already-admitted work and urgent requests.
- Prefer small, verifiable wins when the queue is full.
- Make unresolved research cool down by concept family, not only by exact
  concept name.

### 5. Model fleet resilience

- Track usable-answer rate, latency, failure reason, and verified downstream
  value per model and purpose in tags and the KG.
- Add circuit-breaker states: `healthy`, `probing`, `degraded`, `open`.
- Fail over on heartbeat-only output, malformed output, repeated refusal, or
  poor verified gain; recover through bounded probes.
- Never let a model that is merely alive monopolize the loop.

### 6. Training and self-improvement

- Replace proxy-only training claims with actual checkpoint plus held-out
  evaluation records.
- Build training blocks from measured concept shifts, interaction gains, and
  negative interference.
- Promote a change only when the evaluator can reproduce the gain from the
  saved baseline.
- Make self-improvement consume the same allocator and evidence contract as
  ordinary work.

### 7. Observer and operations

- Show meaningful progress, current blocker, time in action, last gain, queue
  pressure, model health, and next fallback on one page.
- Add a `doctor` check that distinguishes alive, progressing, waiting, and
  wedged.
- Add restart-safe summaries so a stopped run can be resumed without guessing.

## Completion gates

Each stage is complete only when it has:

1. a KG/tag representation;
2. a pathway receipt;
3. a focused test;
4. a live smoke result;
5. a measurable improvement over the prior behavior.

The first implementation slice is the control plane: one-owner startup,
meaningful progress state, and model circuit-breaker evidence. Later slices
must build on those records rather than introduce parallel state.

## Current implementation status

- [x] Adaptive side-step allocation and KG gain observations.
- [x] Model health observations and circuit state.
- [x] Heartbeat-only model circuit breaking and failover.
- [x] Queue admission and completion evidence.
- [x] Read-only progress and model-health visibility.
- [x] Portfolio allocator consumes completion evidence to produce admission recommendations.
- [x] Held-out checkpoint evaluation becomes the promotion gate (available through `ModelWheel.promote_candidate`; CLI wiring remains).
- [ ] Research and training budgets consume verified gain per unit time.

## Refinement plan

The adaptive loop should now be improved against a fixed-schedule control. The
work is ordered so measurement and safety precede more autonomy:

- [ ] Record a fixed-schedule baseline beside adaptive runs.
- [ ] Add sample count, recency, and variance to adaptive evidence.
- [ ] Enforce bounded CPU, memory, GPU, and wall-time budgets per lane.
- [ ] Snapshot and restore the active policy, roster, and weights together.
- [ ] Isolate research/self-improvement quotas from user and maintenance work.
- [ ] Require repeated held-out passes before a candidate becomes default.
- [ ] Report verified work/hour, gain/hour, failure rate, starvation, and recovery.
