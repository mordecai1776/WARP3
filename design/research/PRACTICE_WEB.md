# Research: a practice web — the best way to write each code part, made plain to models

Written 2026-11-02 by Claude, before anything is built (Andrew's process: research per piece, right before the piece).

Andrew, 2026-11-02 00:02: "we need to figure out a way for the best practice for a code part in the warp to be obvious to models. Maybe we should make it a system or web in the kg."

## 1. What the research says

### Files of rules for coding agents (AGENTS.md, CLAUDE.md)
- ETH Zurich, Feb 2026 (arXiv 2602.11988): repo-wide context files did **not** raise task success on average and **raised cost by over 20%**. Agents **do follow the instructions** in them. **Overviews of the repo did not help.** The authors say these files are useful for **non-standard practices** — things a model would not guess.
- Two-agent ablation, Jul 2026 (arXiv 2607.27250): no clear change in pass rate with or without the file, whether given always or on demand. Failures were about skill (wiring, types, design), not missing facts. What did help was a **specific warning** ("the full suite takes 20 minutes") — it cut slow test runs by more than half. Giving the file **only when needed** cost less than giving it every turn.
- Efficiency study, Jan 2026 (arXiv 2601.20404): with an AGENTS.md, runs were ~29% faster and used ~17% fewer output tokens, with about the same completion. A link only, not proven cause.

**For us:** a long general "how we do things" text will not make models better and will cost time. Short, specific, **per-part** rules that say what a model would get wrong, given **only when it touches that part**, are what works.

### Code graphs for coding agents
- RepoGraph (ICLR 2025, arXiv 2410.14684): every code line is a node (where a thing is defined, where it is used), with "contains" and "calls" links. When a model works on a function, it gets the **1-hop** neighbourhood around it. Two hops was too much and **made results worse than nothing** unless summed up first. It added ~2–3 points on SWE-bench Lite to four different agents (a third better on average).
- CodexGraph (NAACL 2025): the code is put in a graph database and the model asks it questions.

**For us:** the practice for a part should come with that part's **closest** neighbours only — what it calls and what calls it — not the whole tree.

### Learning rules from what worked and what failed
- ExpeL (AAAI 2024, arXiv 2308.10144): the agent writes short lessons by comparing a failure with a success on the same task. Each lesson has a **count**: it starts at 2, goes up when a new result agrees, down when one disagrees, and the lesson is **dropped at 0**. Lessons and **worked examples** each helped; together was best. In some tasks the examples beat the lessons.
- Agent Workflow Memory (ICML 2025, arXiv 2409.07429): small reusable routines pulled out of past successes, given back when a similar task comes. +24.6% and +51.1% relative success on two web benchmarks, and fewer steps.
- BitsAI-CR (ByteDance, FSE 2025, arXiv 2501.15134): 219 review rules in three levels (area → kind → rule). Every rule's **precision is measured** from real use. Rules that are right but ignored are tracked by an "outdated rate" and retired. Precision rose from about 36% to 75% by filtering and retraining on that measured use.

**For us:** each rule must carry a **score from use**, go up and down with results, and leave when it stops paying. Each rule should carry **one real example** from the tree, because examples often beat words.

### Facts that change over time
- Zep / Graphiti (2025): each fact in the graph has a time it became true and a time it stopped. A newer fact that disagrees **closes** the old one; it is not deleted. On a long-memory test it was up to 18.5% more accurate and 90% faster.

**For us:** a practice that is replaced is closed with a date, not erased — matching Andrew's rule that the store is rebuilt from the record and nothing is thrown away.

## 2. Parts of the warp that are LIKE this already (Andrew: look at the parts like the current system)

| What the practice web needs | Already in the warp |
|---|---|
| Which change was right and which was undone | state/builders/scores.json (per builder: held, undone, by build number) and BUILD_LOG |
| Which code passed its tests | CHECK_FIXES / run_tests results, gate accepts (state/decisions/gate_accepts.jsonl) |
| A graph of the code | the "structural" web in warp2/store/webs.py (contains, defines) |
| Mistakes and their fixes | the "problem" web (problem, diagnoses, remediates, flaw_signature) |
| Measured use of a web as context | webs.sqlite3 table web_use (web, kind, origin, got, n) — how work went when a web's members were in the context |
| Rule-level proof | webs.sqlite3 table proof (subject, level, origin, how) |
| One rule set every file keeps | warp2/integrity/discipline.py (header, intention notes) — checked by the gate |
| Short routines from what worked | the action / procedural web (small graphs per action) |

So nothing new has to be invented for scoring or storage. The web_use table already measures "did work go better with this web in the context". That is exactly the test every practice needs.

## 3. Plan (for Andrew to say yes or no to)

A **practice web**, a new kind next to use / meaning / task in warp2/webs/, not a new store.

1. **Members are code parts** (a file, or a function in it), named the way the structural web names them.
2. **Each member links to its practices.** A practice is one short line (what to do here, or what not to do) plus **one real example** from the tree where it held.
3. **Where practices come from — only the record, never made up:**
   - an undone change in builders/scores.json next to the change that replaced it (the ExpeL failure/success pair);
   - a test that failed and the fix that made it pass (BUILD_LOG "fail on old, pass on new");
   - Andrew's own words already filed in the design tests (design/tests/test_andrews_design.py) — these are given, never voted out;
   - discipline.py's rules, as practices on every file.
4. **Each practice has a temperature**, not a bar (Andrew's no-solid-bars rule): it rises each time code that keeps it is held, falls each time code that keeps it is undone or fails, and is closed (dated, not deleted) when it falls to nothing. How fast it moves is learned from web_use, not a set number.
5. **What a model gets:** when the warp hands a model a part to change, it gets that part's practices and its **1-hop** neighbours' practices — never the whole web. Practices go in order of temperature; the context budget the model already has decides how many.
6. **Measured like every web:** web_use records how the work went with the practices in the context and without them (the control arm Andrew chose for retraining). A practice that does not help is cooled.
7. **Placement:** builds run in the turn that already assembles the webs (warp2/webs/builder.py), so no new process and no new step.

**Pieces, in order:** (a) the practice kind and its tables in webs/home.py; (b) reading undone/held pairs from builders/scores.json + BUILD_LOG into practices; (c) the design tests and discipline rules as given practices; (d) temperature from use; (e) handing a part's practices to a model; (f) the with/without measure. Each piece tested before the next.

## Sources
- Gloaguen et al., Evaluating AGENTS.md — https://arxiv.org/abs/2602.11988
- Do Context Files Help Coding Agents? — https://arxiv.org/html/2607.27250v1
- On the Impact of AGENTS.md Files on the Efficiency of AI Coding Agents — https://arxiv.org/abs/2601.20404
- RepoGraph — https://arxiv.org/pdf/2410.14684
- CodexGraph — https://arxiv.org/html/2408.03910v1
- ExpeL — https://arxiv.org/html/2308.10144v3
- Agent Workflow Memory — https://icml.cc/virtual/2025/poster/45496
- BitsAI-CR — https://arxiv.org/html/2501.15134v1
- Zep — https://themoonlight.io/review/zep-a-temporal-knowledge-graph-architecture-for-agent-memory
