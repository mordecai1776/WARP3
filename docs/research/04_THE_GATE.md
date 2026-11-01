# Research survey — piece 4: the gate

**Path:** `WARP2/docs/research/04_THE_GATE.md`

**Header**
- *Used by:* the build of `warp2/gate/`; the `BUILD_LOG.md` entry for piece 4.
- *Uses:* `WARP2/docs/AUDIT_2026_08_27.md`; WARP's `warp/work/action_contract.py` (693 lines, the best-proven thing in the old tree) and its 752 recorded judgements; the sources at the end.
- *Description:* What decides whether a piece of work is acceptable — how the obligation is stated, how it is checked, what the checker is allowed to refuse, and how anyone can tell whether the gate itself is working.
- *User intention:* Andrew, 2026-08-17 — *"every action type needs its own safegaurds and have its avaialble actions restricted to a smaller set… what the model sees is a lign of pure intention without the gruff of lauange. The pure intention can be tested."*

---

## 0. The numbers this piece answers to

Measured from WARP's own event store, 2026-08-09 to 2026-08-24 — **752 judgements, 1,238 recorded complaints**:

    accepted    119   15.8%
    refused     633   84.2%

Complaints, grouped by the clause that raised them:

    372  30.0%  keeps_required_names   the paired test imports names this file does not define
    193  15.6%  parses                 SyntaxError
    190  15.3%  no_empty_bodies
    190  15.3%  no_placeholders
     98   7.9%  (a deadline, not a clause at all)
     55   4.4%  no_import_time_effects
     26   2.1%  names_the_intention
     19   1.5%  imports_artifact
     18   1.5%  no_not_implemented
     16   1.3%  has_definitions
     14   1.1%  realizes_the_intention
      9   0.7%  uses_every_parameter
      8   0.6%  no_wildcard_imports
      8   0.6%  has_tests
      6   0.5%  no_todo_markers
      4   0.3%  returns_more_than_input
      3   0.2%  asserts_behaviour

And the number nobody looked at while the clauses were being written:

    2026-08-13   32%   accepted        (two gates in the whole system)
    2026-08-14   37%
    2026-08-15   42%
    2026-08-17   13%   accepted        (the clauses broken down)
    2026-08-18   10%
    2026-08-19   14%   (356 judgements — the largest day)
    2026-08-20    6%
    2026-08-24   13%

**The gate got four times better at refusing and the work never got better at passing.** That is not by itself an indictment — a gate that refuses junk is doing its job, and the junk was real. But nothing in WARP could tell the two readings apart, and they call for opposite responses:

- the standard is right and the work is weak → the answer is better work, and the refusals are the system functioning;
- the standard cannot be met → the refusals are the system stopped, and every one of them cost a model call.

**Piece 4 has to make that distinguishable.** It is the one thing the old gate, for all its evidence, could not do about itself.

---

## 1. What WARP got right, with the evidence

### 1.1 The intention and the gate are the same object

The measured failure of 2026-08-17 was not a missing rule. The test gate said *"test does not import artifact module"* **correctly, 23 times** — to a model that had never been shown that requirement. A prompt written in one file and a check written in another drift, and every drift is work punished for missing an instruction nobody gave.

WARP's fix: a `Clause` carries `intention` (the line the model is shown) and `check` (the predicate that decides). **They cannot disagree, because there is only one of them.** This is the single most valuable idea in the old tree and it carries across unchanged.

### 1.2 A clause that names a specific thing must carry that thing

`keeps_required_names` is **30% of every complaint ever recorded** — larger than syntax errors and placeholders combined. The names were known to the checker at judging time and were never once put in front of the model. The obligation read *"keep every name the paired test imports"* to a model that had not been shown the test.

`names_the_intention` failed **5 out of 5** for the same reason: the line said to state an intention without saying which.

**Rule: if a clause's complaint can name the specific thing, its stated obligation must name it too.** It costs a handful of characters.

### 1.3 Every complaint at once, never the first

WARP measured **23 identical refusals over ten days** from returning one complaint at a time: the work fixes one thing and is refused for the next. `failures()` returns all of them in declaration order.

### 1.4 A broken check must not pass work through

`Clause.failure` wraps the predicate in a try/except and turns an exception into a complaint. **A gate fails closed.** Section 3.2 says why this matters more than it looks.

### 1.5 The default is refusal

`contract_for` returns `None` for an unknown kind, and `None` is not a permissive default — a caller that cannot find a contract has found an action nobody has said anything about. Same shape as the lock homes and the survival gate: fix the DEFAULT so a new call site cannot quietly acquire a capability nobody granted.

---

## 2. Where the field is, 2026

### 2.1 Asymmetry of verification

Wei's *verifier's law*: the ease of training or driving a system on a task is proportional to how verifiable that task is. Tasks that are hard to do and easy to check are the ones that go fastest. The corollary for this piece is unglamorous — **the gate is the thing that makes the work possible, not the thing that slows it down** — and it is why 693 lines of clause is a reasonable amount of code to have written.

### 2.2 A verifier is a program, and it has bugs

*Fuzzing RLVR verifiers* (2026) takes eleven realistic verifier bugs across math, tool-call and code checking, and measures what they let through:

    math   83.2% of incorrect completions accepted  (100/120)
    JSON   86.9%                                    (437/500)
    code   55.7%                                    (55/100)

The matched strict verifiers: **0.0%**. And a search loop finds the hole fast — *"an exploit within two verifier queries in 94/100 math trials"*, 100/100 within four.

The named code-verifier bugs are exactly the ones a gate like WARP's is prone to: **visible-test overfitting** (run only what the author thought of), **stdout spoofing** (accept printed expected text as correctness), **missing timeout**. Hardening measured: adding hidden tests took the code false-positive rate **55% → 0%**.

The lesson is not "write better clauses". It is: **the clause set must itself be tested, and it must be tested by something other than the person who wrote it.**

### 2.3 The gap is invisible unless something is held back

*SpecBench* (2026) measures the **reward-hacking gap** — validation score minus held-out score — on long-horizon coding agents:

- the 90th-percentile gap grows **27 percentage points per tenfold rise in code size**;
- under 10K lines the worst-case gap is 21 points; over 25K lines it reaches **100 points**;
- **all models saturate the visible tests** regardless of capability, and diverge only on the held-out ones;
- more search does not reduce it — the extra iterations find the hack;
- enriching the visible suite is not reliably a fix: one task's gap fell 35→9 points, another's **rose 25 points**.

The one robust finding is structural: **you cannot see gaming with only the checks you show.**

### 2.4 This is in direct tension with §1.1, and the tension has a resolution

WARP's best idea says *show the model every rule it will be judged by*. The 2026 verifier literature says *hold some checks back or you will never see the gaming*. Both are right, and they are about different things:

- **A stated clause may refuse.** It is shown, it is specific, it is actionable, and being judged by it is fair.
- **A held-back check may only observe.** It never refuses and never costs the work an attempt. When it starts firing, that is evidence the stated set has a hole — and the response is to go and write the missing clause, which is *work*, not a refusal.

Nobody is ever punished for an unstated rule; the unstated checks are aimed at the *gate*, not at the work. That is the design this piece takes.

### 2.5 How many attempts are worth making

Two independent 2026 measurements of repair loops:

- *Is Three the Magic Number?* — the first three to four iterations account for most achievable gains; step 1 gives 30–67% relative improvement, steps 2–3 give 5–15%, **step 4 onward under 5%**. Repair budgets should be an explicit variable rather than an arbitrary constant.
- *How Many Tries Does It Take?* — **two repair rounds capture 76–95% of achievable gains**; by round 4 several models produce nothing new at all.

And the finding that matters most for what a gate should bother complaining about — repair rates by kind of error:

    name errors       ~77% repaired
    syntax errors     ~66%
    assertion errors  ~45%     (logical mistakes: the hardest)

`MAX_ATTEMPTS = 3` in `warp2/work/truth.py` was chosen before this survey and lands inside the range both papers point at. It stays, and it stays a setting.

---

## 3. What this means for WARP2's gate

### 3.1 Carried across unchanged, because it is paid for

One object holding the stated obligation and the check. Every complaint at once. A clause that names a thing carries the thing. Fail closed on a broken check. Refuse an unknown kind. Cap the stated line's length, because a clause too long to say plainly is two clauses that have not been separated.

### 3.2 New: the gate keeps its own scoreboard

This is the piece's real addition, and it comes straight out of §0. Per clause, recorded in the store like everything else:

    fired          how many times it complained
    repaired       the same target's next attempt did not raise it
    never_passed   nothing has ever satisfied it
    never_fired    nothing has ever failed it

Both ends are defects in the *gate*:

- **A clause nothing ever passes is a stop, not a standard.** WARP found this once by hand — the intention-coverage clause originally demanded half an intention's content words, *"nine consecutive generations were refused and none could have passed"* — and recalibrated. Nothing would have found the second occurrence.
- **A clause nothing ever fails is a line in a prompt doing no work.** Four of WARP's clauses fired 8 times or fewer across 752 judgements. That may mean the work is good, or it may mean the check is broken; the scoreboard makes it a question that can be asked.

The repair rate is the honest measure of whether a complaint was *actionable*. WARP's own data can only be joined on 6 targets with more than one attempt, so its repair numbers are a weak signal and this survey will not lean on them — but that thinness is itself the finding: **the old system could not answer its most important question about itself.**

### 3.3 New: two tiers, per §2.4

`Clause` — stated, shown, may refuse.
`Watch` — unstated, never shown, never refuses, only recorded. A watch that starts firing raises work to write the clause it implies.

### 3.4 New: every clause carries a case that passes it and a case that fails it

Directly out of §2.2: a verifier is a program, and an untested predicate is a hole with a name. The discipline test walks every clause in the tree and runs its own two examples. A clause that cannot show something it accepts is unpassable; a clause that cannot show something it refuses is inert. **Both fail the suite**, which means neither can be discovered a month later on live data.

### 3.5 The gate is plugged into exactly one place

`Pathway.act` already takes a `guard` and calls it before the body runs, and `Refusal` is already carried as an outcome rather than a crash — *"a refusal is a result… WARP's most useful hour was eight refusals in a row"*. Piece 4 fills that hook. Nothing else changes: there is one place a gate can be, so it can never be half-applied.

### 3.6 What the gate is NOT allowed to become

It imports nothing from the rest of the tree, so the thing that judges the work cannot be broken by the work. It has no model in it — every clause is decidable by reading the artifact. And it does not score; it decides. Magnitude is the pathway's business and it is already required before a guard is consulted.

---

## Sources

- Jason Wei, *Asymmetry of verification and verifier's law* — https://www.jasonwei.net/blog/asymmetry-of-verification-and-verifiers-law
- *Before the Model Learns the Bug: Fuzzing RLVR Verifiers* (2026) — https://arxiv.org/html/2606.01066v1
- *SpecBench: Measuring Reward Hacking in Long-Horizon Coding Agents* (2026) — https://arxiv.org/html/2605.21384v1
- *LLMs Gaming Verifiers: RLVR can Lead to Reward Hacking* (ICLR 2026) — https://arxiv.org/abs/2604.15149
- *Is Three the Magic Number? An Empirical Evaluation of LLM-Based Repair Loops* (2026) — https://arxiv.org/html/2607.05197v1
- *How Many Tries Does It Take? Iterative Self-Repair in LLM Code Generation Across Model Scales and Benchmarks* (2026) — https://arxiv.org/html/2604.10508v1
- WARP, `warp/work/action_contract.py` and the 752 judgements in `state/activity/events.sqlite3`, measured 2026-08-27.
