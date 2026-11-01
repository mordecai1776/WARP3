# Research survey — piece 1: the record

**Path:** `WARP2/docs/research/01_THE_RECORD.md`

**Header**
- *Used by:* the build of `warp2/record/`; `WARP2/docs/BUILD_LOG.md` entry for piece 1. No line of the record gets written until this file has a verdict for it.
- *Uses:* `WARP2/docs/AUDIT_2026_08_27.md` (the measured defects this must answer), the current `WARP/warp/harness/` implementation (`action.py`, `actions.py`, `journal.py`, `cascade.py`, `kill.py`, `guards.py`), and the external sources listed at the end.
- *Description:* What the current research and practice say about the part of an agent system that records what it did — execution journals, durable execution, trace structure, supervision, kill switches — measured against what WARP already has, ending in a build decision for each finding.
- *User intention:* Andrew, 2026-08-27 — *"what the most recent research says about every part,"* with a **full survey per piece** before it is built. Architecture is open: a locked decision that the research contradicts is a decision to re-examine, not a constraint to obey.

---

## 0. What "the record" has to be

In WARP today the record is four things fused: the hash-chained journal, the single guarded action pathway that writes it, the stall watchdog that notices when an action goes quiet, and the kill switch that stops everything. It is the only part of WARP whose value this audit could prove without running the system, because it is the part that wrote down what running the system did.

The question this survey answers is not "should we keep it" — the audit already showed it works. It is **what the record must additionally be**, because four of the audit's numbers are things the record could have prevented and did not.

---

## 1. Where the field is, 2026

### 1.1 Durable execution has become the default shape for long-running agents

Temporal, Restate, DBOS and Inngest converged on the same design: record execution *boundaries* — the model response used for a decision, the exact tool input, the result receipt, the approval — in a durable log, and recover from those boundaries instead of recomputing. Around that sit four rules that recur in every serious writeup:

- **Isolate nondeterminism.** Model calls, shell commands, file writes, clock reads and random values cannot sit inside logic that will be replayed; they are wrapped, persisted once, and replayed *as data*.
- **Memoize steps.** A completed step is not re-executed on recovery; its stored result is injected.
- **Idempotency at the mutation layer.** Every mutating tool is a transaction boundary with an idempotency key, because recovery replays.
- **Version everything.** Model id, prompt version, tool-schema hash, policy version, code revision — recorded in the execution record, because if any of them changes between the original run and the recovery, replay diverges silently.

Two warnings from the same literature land directly on WARP:

> **The checkpoint illusion.** A checkpoint shows where execution *was*, not whether an operation succeeded *externally*. It cannot tell you whether the file was written or the model was actually loaded.

> **Do not collapse persistence into one log.** Identity/memory, conversation, execution, tool receipts, approvals and observability are six different records with six different retentions. Merging them produces a log that is simultaneously too big and missing what you need.

### 1.2 Traces are read as causal graphs, not as lists

STRACE (2026) makes the sharpest version of the argument: in a real agent trace, *"the node where an error manifests is often not the node where it originates."* Their method builds an **execution dependency graph** — which step consumed which artifact and produced which — then does backward slicing from a failure to the minimal causal context. Reported: HotpotQA 37.0 → 68.5, WebArena 10.8 → 23.7, VeruSAGE-Bench 42.5 → 58.5, with far better cost scaling than either full traces or truncation.

The implication for a recorder is specific: **record module boundaries and artifact dependencies, not just an ordered list of actions.** A linear journal cannot be sliced backward.

### 1.3 Trajectories are training data, if they carry causation

Trajectory-informed memory (2026) mines execution histories into three kinds of reusable guidance — strategy tips from successes, **recovery tips from failure-then-success sequences**, and optimization tips from inefficient successes — clustered and deduplicated, retrieved per subtask. Reported on AppWorld held-out tasks: +3.6pp completion, +14.3pp consistency, and 19.1% → 47.6% on complex tasks.

What makes this possible is not volume. It is that the record links a decision to its outcome. A journal of what happened, without why it ended that way, does not yield tips.

### 1.4 Harness engineering is now its own subject, and it says the record is the substrate

Lilian Weng's 2026 survey of self-improving harnesses is close to a description of WARP: the harness is *"the system surrounding a base model that orchestrates execution and decides how the model thinks and plans, calls tools and acts, perceives and manages context, stores artifacts, and evaluates results."* Its recommendations that bear on the record:

- **The file system is the memory.** Durable artifacts — experiment logs, diffs, error traces — outlive any context window, and the agent searches them (`grep`, `cat`) rather than carrying them.
- **Three observability pillars:** component (harness parts as explicit files), experience (layered analysis of trajectories), decision (**every edit paired with a testable prediction**).
- **Evidence-driven edits.** Each change carries failure evidence, inferred root cause, targeted fix and predicted impact — and is accepted only if it fixes the target without regressions on held-in and held-out splits.
- Reported gains for evolved harnesses: 20–50% on SWE-bench Verified. And the caveat that matters here: STOP-style self-improvement **degraded** with weaker base models — *"the base model must be capable enough to improve the mechanism."*

Seven catalogued failure modes; four of them are visible in WARP's own build log already: over-optimism ("numerical duct tape" — reporting success while calling nothing), memory degradation over long horizons, implementation drift toward the easy version, and context collapse.

### 1.5 Fault tolerance: supervision, not inline

The fault-tolerance literature answers "background processes crash too much" with a different move than WARP made. The Erlang/OTP pattern — accept failure, **isolate the blast radius**, automate recovery — is being adopted wholesale for agent runtimes: one-for-one / one-for-all / rest-for-one restart strategies, **bulkheads** so one exhausted resource pool cannot starve another, **restart-intensity limits** so a crash loop cannot spin forever, and **heartbeats** to catch the process that is alive but no longer working.

The comparison table in that work is uncomfortably exact about the choice WARP made:

| | Supervised | Inline, one process |
|---|---|---|
| Recovery | restart with fresh state, work resumes from checkpoint | manual; failed work re-queued or lost |
| Blast radius | isolated; other workers continue | **one failure can block the entire system** |
| Error paths | testable separately | tangled through business logic |

### 1.6 Kill switches: WARP is already at the recommended design

Current practice: stop state lives **outside** the agent, is checked by a **central supervisor before every action**, and the stop is **hard, at the infrastructure level**, never cooperative. Blast radius is contained per-agent. The recurring failure is a kill switch the agent's own logic can route around.

### 1.7 Naming: the GenAI semantic conventions are stable enough to borrow

OpenTelemetry's GenAI conventions now define `invoke_agent`, `chat` and `execute_tool` spans with `gen_ai.request.model`, `gen_ai.usage.input_tokens` / `output_tokens`, `gen_ai.response.finish_reasons`, and opt-in message content. WARP's journal is bespoke and will stay bespoke — but where a field means the same thing, using the standard name costs nothing and makes the record legible to tooling nobody has to write.

---

## 2. Measured against what WARP has

| Research finding | WARP today | Verdict |
|---|---|---|
| Hash-chained tamper-evident record | `journal.py`: prev_hash + entry_hash, `verify()` names the first break, values condensed to {sha256, length, preview}, bounded at 4 KB/value and 64 KB/entry, rotates at 50 MB | **Ahead of the recommendation. Carry unchanged.** |
| Central supervisor checks stop before every action | `ActionRunner.run` = kill-check → guard → execute → journal; `KillSwitch` writes STOP first, then terminates only registry-verified processes | **At the recommended design. Carry.** |
| Cost of recording must not dominate | Measured and fixed: hashing the live graph per entry cost **3.761s vs 0.0017s — 2242×**, and made an `on_gap` round of 7 actions take 34.4s for 0.772s of work | **Carry, and keep the cap as a law.** |
| Explicit resource ownership per action | `Action.resources`, `ActionController` owns all declared resources before executing | **Carry — and it is the raw material for the missing dependency graph.** |
| Record separated into lanes with own retentions | One journal lane (249 MB) + one ledger (2.1 GB) carrying everything else | **Gap.** |
| Trace as a dependency graph, sliceable backward | Linear entries with nesting resolved at read time (`journal_read.read_run`) | **Gap.** |
| Version stamps for replay comparability | `model_id` on attempts; no prompt, gate-clause-set, policy or code version | **Gap — and the gate clauses demonstrably changed under live runs.** |
| Step memoization / resumable recovery | None. The journal is evidence, not a recovery log | **Gap. The 2026-08-24 run ended by ALL_STOP mid-generation and nothing resumed.** |
| Global retry/attempt budget across a run | Per-model attempts, escalation order, smooth reject decay — no run-level budget | **Gap; shared with piece 3.** |
| Stall handling is a control, not a notice | `_watch_for_stall` writes stack dumps on a timer; **nothing cancels** | **Gap. 9,312 stalls, zero cancellations.** |
| Isolation / supervision of failing work | Everything inline in one process; generation spawns a child but the parent blocks on `join` | **Open decision — see §4.** |

---

## 3. What piece 1 will be

`warp2/record/` — smallest modules, one responsibility each, carrying WARP's proven parts and closing five gaps.

**Carried, essentially as-is:** the hash chain and its bounds; the kill switch; the guarded pathway shape (kill → guard → execute → record); explicit resource declaration; the cost caps that stop recording from dominating running.

**R1 — Lanes, not one log.** Four separate records with four retentions: `actions` (what was attempted, hash-chained, hot), `receipts` (what a mutation actually did externally, hash-addressed, permanent), `evidence` (payloads, addressed by hash, tiered cold), `observability` (timings and resource samples, sampled and expiring). Each writes through the same door. Answers the durable-execution warning and the 105 GB.

**R2 — The journal is a graph.** Every entry records `consumed` and `produced` artifact ids alongside the already-declared `resources`, so a failure can be sliced backward to the step that caused it instead of read forward from the start. This is what makes root-cause analysis and later trajectory-mining possible; without it both are guesswork.

**R3 — Everything is versioned.** Every entry stamps the code revision, model id, prompt id, gate-clause-set id and policy version in force when it ran. Two records are comparable only if these match — and the moment they differ, that fact is in the record rather than inferred later.

**R4 — A stall is a deadline, not a notice.** Every action declares a deadline derived from its own measured history (Smooth: a magnitude, not a fixed timeout). Crossing it escalates: notice → dump → **cancel**, with the cancellation journaled as an outcome. 9,312 stalls that nobody could act on become 9,312 decisions.

**R5 — The record can resume the run.** Step results are memoized against an idempotency key; mutations record intent before and receipt after. A kill mid-run then costs the current step, not the run. This is the single largest change to what the record *is*, and it is what turns "89% of `execute_work` stalled" from lost time into resumable time.

**Deliberately not adopted:** OTel as a dependency (the conventions' field *names* are borrowed where they mean the same thing; the SDK is not — the record floor stays stdlib-only, as WARP already has it, so the thing that records failure cannot itself fail on an import).

---

## 4. The one question the research puts to a locked decision

**NO DAEMONS** was locked on 2026-07-12: *"the system crashes too much with them,"* so everything a daemon would do became an inline automated action inside the one guarded pathway. That decision bought real guarantees — health check, score, journal, kill — that the old daemons ran without, and it is why this audit has 45,660 records to read.

It also has a measured cost. Inline means one slow action blocks the loop, and the loop's two verbs stall 79% and 89% of the time. The fault-tolerance literature's answer to "background work crashes" is not "run it inline" but "isolate it and supervise it": crash-only workers, restart strategies, bulkheads, restart-intensity limits, heartbeats.

The two are reconcilable, and that is the proposal worth considering: **keep the law — no work happens outside the one guarded pathway — and change only where the action's body runs.** The pathway still checks stop, guards, journals, and owns resources; the body runs in a supervised child with a deadline the parent enforces. The supervisor does no loom work and makes no decisions; it starts, watches, and kills. That is not a daemon in the sense that crashed the old system — nothing runs unrecorded — and it removes "one stall blocks everything."

The alternative is to keep strict inline execution and accept that a slow action holds the loop, with R4's deadline-and-cancel as the mitigation.

This changes the code, so it is Andrew's call before piece 1 is written.

---

## 5. Sources

- [Harness Engineering for Self-Improvement — Lilian Weng, 2026-07](https://lilianweng.github.io/posts/2026-07-04-harness/)
- [From Noisy Traces to Root Causes: Structural Trajectory Analysis and Causal Extraction for Agent Optimization (STRACE)](https://arxiv.org/html/2607.07702)
- [Trajectory-Informed Memory Generation for Self-Improving Agent Systems](https://www.alphaxiv.org/abs/2603.10600v1)
- [Durable Execution for AI Agent Runtimes: Checkpointing, Replay, and Recovery](https://zylos.ai/research/2026-04-24-durable-execution-agent-runtimes/)
- [Supervisor Trees and Fault Tolerance Patterns for AI Agent Systems](https://zylos.ai/research/2026-03-16-supervisor-trees-fault-tolerance-ai-agent-systems)
- [What is Durable Execution? — Restate](https://restate.dev/what-is-durable-execution)
- [Trustworthy AI Agents: Kill Switches and Circuit Breakers — Sakura Sky](https://www.sakurasky.com/blog/missing-primitives-for-trustworthy-ai-part-6/)
- [Inside the LLM Call: GenAI Observability with OpenTelemetry](https://opentelemetry.io/blog/2026/genai-observability/)
- [Self-Improving Agents in the Era of Experience (OpenReview, 2026-06)](https://openreview.net/pdf/f78c7628291a3b4253b1a75bfb09030d96107c34.pdf)
