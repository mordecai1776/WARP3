# Research survey — piece 3: the loop

**Path:** `WARP2/docs/research/03_THE_LOOP.md`

**Header**
- *Used by:* the build of `warp2/work/`; the `BUILD_LOG.md` entry for piece 3.
- *Uses:* `WARP2/docs/AUDIT_2026_08_27.md` (defects 1 and 2, which this piece exists to fix), pieces 1 and 2 (the record it runs through and the store it reads), and the sources at the end.
- *Description:* What the current research says about the part that decides what to do next and when to stop — loop structure, bounded queues and back-pressure, deadlines, termination, and choosing work by learning progress — measured against WARP's 20,172 open items and 185 finished ones.
- *User intention:* Andrew, 2026-08-27 — one piece at a time, research first. This is the piece where the 0.9% is fixed, and the first place anything will actually run through the new record and store.

---

## 0. The two numbers this piece answers to

**0.9%.** 185 things built against 20,172 open. Sourcing is cheap, building is expensive, and nothing connects the two.

**79% and 89%.** The share of `source_work` and `execute_work` actions that crossed the stall threshold. The loop spent most of its life waiting on itself.

---

## 1. Where the field is

### 1.1 Loop engineering says half the design is knowing when to stop

The 2026 writing on agent loops is consistent, and blunt about the goal:

> *"Make the tests pass"* succeeds as a loop objective because success is verifiable. *"Improve the code"* fails, because the loop cannot determine completion.

A robust loop carries **layered exits**: a verifier that confirms the goal, a hard iteration cap, a token or wall-clock budget, and **no-progress detection that halts when recent steps leave the state unchanged**. Deterministic verification — tests, type checkers, linters — is called the gold standard precisely because the model cannot talk its way past it.

Six failure modes are named, and four of them are visible in WARP's own build log: **objective misspecification** (optimising a proxy), **hallucinated success** (reporting success while calling nothing — WARP's 2026-08-23c entry, exactly), **no-progress loops**, and **cost blowup**.

### 1.2 Queueing theory gives the bound, and it is derived rather than chosen

Little's Law, in the form that matters here:

```
    max wait  =  queue length / throughput
```

From which the operational rule the literature states flatly: **unbounded queues guarantee unbounded latency.** If you want an item to be finished within some time of being raised, the number of open items must be bounded by what actually gets finished per unit of time. There is no third option — a queue that is allowed to grow *is* the decision to let waiting time grow without limit.

Three further rules come with it:

- **Bounding the queue applies pressure backwards.** A full queue must block or refuse the thing producing the work, not silently absorb it. That is what makes the bound real rather than decorative.
- **Deadline propagation** — check the time remaining at each stage before doing more work, so nothing is spent on an item that is already doomed.
- **The trade-off is explicit**: preserve the work or preserve the latency. Choose it deliberately rather than defaulting to unbounded buffering.

WARP defaulted to unbounded buffering, and the result is exactly what the law predicts: 30,446 items listed, 20,172 waiting to be built, and a median wait that no one can state because it has no ceiling.

### 1.3 What to work on next: learning progress, not assigned priority

MAGELLAN (2026) has an agent estimate its own competence over a goal space and choose by **Absolute Learning Progress** — the size of the change in competence over a window, up or down — rather than by a priority somebody wrote down. Measured in a 20-million-goal environment: it matched evaluation-based methods without their re-evaluation cost, generalised competence predictions to unseen goals with mean error 0.11, mastered goals prior methods could not without expert knowledge, and adapted when new goals appeared mid-run.

The mechanism that makes it affordable is semantic: goals that mean similar things cluster, so practising one predicts progress on its neighbours and the agent never has to try everything. **WARP2 already has that structure** — things sharing terms in the tag network *are* the semantic neighbourhood, and the reading of that neighbourhood is already weighted by use.

---

## 2. Measured against what WARP has

| Finding | WARP today | Verdict |
|---|---|---|
| Bounded queue, back-pressure to the source | Unbounded. 20,172 open | **Rebuild — this is defect 1.** |
| Bound derived from measured throughput | No notion of throughput at all | **Build.** |
| Deadline propagation through stages | Piece 1 gives per-action deadlines; nothing carries a deadline across stages | **Extend piece 1's machinery.** |
| A verifiable definition of done per item | `NEEDS_BUILD` with no stated test on most items | **Build — refuse an item that cannot say how it will be checked.** |
| No-progress detection | `reject_decay` sinks repeated failures smoothly — genuinely good | **Carry.** |
| Deterministic verification preferred over judgement | The acceptance gate is clause-based and it bites | **Carry (piece 4).** |
| Choosing work by learning progress | Priority numbers assigned at creation, then decayed | **Rebuild — rank by measured movement.** |
| Selection cost | `next()` walks every item for every candidate on every pop | **Rebuild — this is defect 2.** |
| The output ledger as the loop's own scoreboard | Countable, but nothing reads it | **Build — it is the loop's success measure.** |

---

## 3. The design for `warp2/work/`

**The queue is bounded, and nobody chooses the bound.** Capacity comes from Little's Law against measured throughput: if the loop finishes *λ* items per hour and an item should not wait longer than *W*, then no more than *λ × W* items may be open. Throughput is measured from the record — finished items per unit of time, which piece 1 already writes down. Nothing is picked by hand, which is the `Adaptive` principle applied to the defect that actually hurts.

**A full queue stops the sourcing.** Not "logs a warning" — the source is refused, and the refusal is recorded like any other outcome. This is the sentence that makes 20,172 impossible.

**Every item states how it will be known to be done, or it is refused at the door.** An item carrying no verification is objective misspecification with a name, and it is where WARP's backlog came from.

**Selection is by movement, not by an assigned number.** An item's rank comes from where competence is actually changing — measured from outcomes on its semantic neighbours in the tag network, which the store already provides and already weights by use. A kind of work that has not moved in many attempts sinks; `reject_decay`'s smooth sink is carried for that.

**Selection is cheap.** The scoring is computed when an item enters or its evidence changes, not recomputed for every candidate on every pop. Defect 2 was a shape mistake, not a performance detail.

**The ledger is the scoreboard, checked by the loop itself.** Built and proven counts are read at every close, and a change that does not move the ratio is not an improvement.

---

## 4. Sources

- [Loop Engineering: from prompt to harness engineering (2026)](https://tosea.ai/blog/loop-engineering-ai-agents-complete-guide-2026)
- [Agentic loops explained: from ReAct to loop engineering (2026)](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/)
- [How do you stop AI agents from infinite loops (2026)](https://docs.bswen.com/blog/2026-03-11-prevent-ai-agent-infinite-loops/)
- [Little's Law and applying back-pressure when overloaded](https://gist.github.com/rponte/8489a7acf95a3ba61b6d012fd5b90ed3)
- [Queuing theory and Kanban — bounded WIP](https://kanbantool.com/kanban-guide/queuing-theory)
- [MAGELLAN: metacognitive predictions of learning progress](https://arxiv.org/html/2502.07709v1)
- [Learning-progress-driven curriculum (ICML 2025)](https://icml.cc/virtual/2025/poster/46153)
