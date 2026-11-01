# Research survey — piece 14b: the eye as a master, and still a coder

**Path:** `WARP2/docs/research/14b_THE_EYE_AS_MASTER.md`

**Header**
- *Used by:* the areas of `projects/behemoth_eye/`; `docs/MASTER_BUILD_PLAN.md`; `BUILD_LOG.md`.
- *Uses:* `14_THE_MASTER.md` (every measurement is there and is not repeated here), `projects/behemoth_eye/docs/CANONICAL_ARCHITECTURE.md`, `apex/core/architecture.py`, `apex/core/impl_discovery_front.py`.
- *Description:* Why the eye becoming a master is not a second design but the same law at a second scale, what the eye already has that the master project was about to rebuild, and the one thing that has to be true before any of it can run.
- *User intention:* Andrew, 2026-08-31 — *"We need to make the eye a master model as well and still a coder."*

---

## 1. The finding that reorders everything: THE EYE DOES NOT IMPORT

Before any design question, a measured fact. `projects/behemoth_eye/apex/core/` cannot be imported in this tree:

```
ModuleNotFoundError: No module named 'warp'
  apex/core/tag_input.py:35   from warp.kg.dehydrate import encode_exact
```

Two files, three import lines, four symbols — `encode_exact`, `is_directed`, `known_relation`, and the sheaf's `GLUED / LOCALLY_TRUE / Section / j_stable` — all reaching into the **old** WARP package that WARP2 was a clean slate from.

The consequences are larger than the size of the break:

- **The eye's own architecture audit cannot run.** `BehemothArchitecture` carries `runtime_implementation_state` for every component and an `ArchitectureAudit` to check it — the eye already knows what is unbuilt in itself, and nobody can ask it.
- **Nothing in the eye can be tested**, which is why the 2026-08-31 run could only ever pick `impl_discovery_front.py`: it is stdlib-only and therefore the one part that imports.
- **Any build work derived for the eye is derived blind.**

So the first area is not a model at all. It is the bridge, and it is the precondition for the eye's own canonical architecture becoming the source of its build work instead of somebody's guess. **The eye should be told what to build by itself, not by me.**

---

## 2. The eye already has the master, and it is better specified than the new one

Reading `CANONICAL_ARCHITECTURE.md` against `14_THE_MASTER.md`, the design Andrew asked for on 2026-08-31 is largely already written down in the eye — and in two places it is *stronger* than the plan drafted for `projects/master/`.

| The master design says | The eye already has |
|---|---|
| Grow only when proven impossible at the current size | **Hidden pair**, "created when persistent uncertainty or a coherent underperforming subset requires specialization" |
| Reserve, then let a governed stage commit | **Creation cycle**: reserve identity → fork the affected subgraph → train → **measure held-out delta** → promote or **roll back** → publish a creation receipt |
| A controller that proposes routing, learned from evidence | **Meta pair**, "a mutable parameter, route, or layout needs an evidence-driven controller… propose structural and routing changes" |
| One always-on thing that gates everything else | **Master pair**, single active, "gate stabilized prime-space energy", "replace only with checkpoint and rollback proof" |
| Growth must be reversible or the proof burden is unmeetable | Every cycle ends in **commit or roll back**, and retirement is "only through measured replacement or reversible deduplication" |

**Two places the eye is ahead of the new plan.**

1. **Reversibility is already in the commit, not bolted on.** `14_THE_MASTER.md` §1.1 chose the nested slice *because* an irreversible commit makes the proof burden unmeetable. The eye reaches the same conclusion by a different road — fork, measure a held-out delta, promote or roll back — and it reaches it for pairs, which is the unit it actually grows in. The nested core is still the right answer for the small controller; **the eye does not need it, because rollback gives it the same property.**
2. **Retirement is specified.** The master plan noted that growth needs a symmetric shrink rule or it thrashes (the maturity threshold from *Nature* 632's continual backprop). The eye already states one per pair family: graduate, remain specialized, or **prune after a failed probe**.

**The reconciliation, in one line:** the small `master` is the controller **outside** — cheap, always on, over a fleet of off-the-shelf models it did not train. The eye's Master and Meta pairs are the same function **inside** its own architecture. They are not competitors and neither replaces the other; one routes the models the machine downloaded, the other gates the program the machine is building.

---

## 3. "Still a coder" — what the evidence permits, and what is a bet

`14_THE_MASTER.md` §1.2 established a hard floor: below ~950M parameters and trillions of tokens, code generation is not measurable. That is why the small master is a controller and never writes code. **The eye is not bound by that finding in the same way, and it is important to be exact about why.**

The floor was measured on models learning a **token vocabulary** — they must learn language before they can learn code. The eye consumes **formed nested WARP tags directly**: "stable identity, exact data, parentage, typed relations, directionality, and structural distance are not flattened into a fixed token vocabulary." A model that is handed structure does not have to spend capacity discovering it.

**Whether that lowers the floor is unmeasured. There is no published evidence either way, because nobody else has this input representation.** So it is stated here as what it is: **Andrew's research bet, and the single largest unknown in the eye.** It is not defended by the code-benchmark literature and it is not refuted by it — that literature is about a different input. What *is* certain is that if the bet is wrong, the eye is a controller with an expensive front end, and the fallback is the same one the small master already uses: route to a real coder.

What the evidence does say, and what therefore binds the eye:

- **Capability comes from distillation, not from retrying.** Verifier-driven training raises pass@1 while the base model still wins at pass@k — the loop sharpens the distribution and narrows exploration. So the eye's coding ability has to be **distilled from the local coders on proven work**, and the retry loop only makes it reliable at what it already reaches.
- **One teacher per task, never an ensemble.** Measured on students of 77M/248M/783M: adding teachers made the student monotonically worse. The eye has more than one coder available on the machine; it must route, not average.
- **On-policy: the eye generates, one teacher grades.** ~10× cheaper than the alternative and the best measured repair for forgetting.
- **The proof stays where it already is.** `gate/proof.py` runs the test against the artifact and binds the pass to the bytes. The eye's coding claim is settled by execution, like everything else.

---

## 4. What the master research adds to the eye as constraints

Not a redesign — five constraints from `14_THE_MASTER.md` that the eye's cycles must honour:

1. **The training cycle takes a stream.** β₂\* = β₂^(B\*/B): hold the gradient average's half-life constant in **tokens**, not steps. No gradient accumulation. No BatchNorm anywhere.
2. **Confidence is never self-reported.** Verifier outcome first, agreement across samples second. A 2B model's stated confidence was measured almost independent of its accuracy.
3. **Calibration is refit on a schedule** against a held-out set that is never trained on — it decays 3.4× faster than accuracy under exactly this regime, and it fails silently.
4. **Replay and consolidation**, because the stability gap at the start of every continual phase is the eye's steady state, not an edge case.
5. **Every evaluator carries a measured trust**, and execution gates everything. ~25–28% of a self-built code suite accepts a wrong answer.

---

## 5. Where the eye's build work should come from

Not from this document. **From the eye's own `ArchitectureAudit`**, once it can run — it already carries `runtime_implementation_state` (`PLANNED`, `STRUCTURE_ONLY`, `PARTIAL`, proven) for every pair family, training method, cycle, shared mechanism and lifecycle contract, and it is the executable source of truth with `CANONICAL_ARCHITECTURE.md` as its readable face.

That is why the areas registered for the eye are deliberately few and mostly structural. The bridge comes first because it unblocks the audit; the audit comes second because after that the eye can say what it needs, and a system that derives its own work from its own stated architecture is the whole point of the WARP.

---

## Sources

All measurements referenced here are cited in full in `14_THE_MASTER.md`. This document adds no new external sources; it adds one internal measurement — that `projects/behemoth_eye/apex/core/` raises `ModuleNotFoundError: No module named 'warp'` on import, from two files and three import lines, taken 2026-08-31.
