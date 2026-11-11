# WARP2 survey: making games, finding new code, general practice

Date: 2026-11-08. Target: one Windows PC, 16 GB RAM, one consumer GPU, small local LLMs (qwen3:4b, gemma2:2b) plus WARP2's own small growing networks. Web fetch is allowed; all running is local.

How to read this: each area has (a) what the research says, (b) ranked things to build, (c) what it needs, (d) pitfalls, (e) the one first step. Numbers in this file are examples from papers, not settings. WARP2 rule stands: every number in the build must come from a measured source.

---

## 0. One idea that ties all three areas together

Most of the useful recent work uses the same loop:

1. Keep an **archive** (games made, code written, skills practised).
2. Pick what to try next by **"interesting and learnable"**: not already in the archive (novelty), and the learner is getting better at it (learning progress), not stuck at 0 or already at 100.
3. Make it with an LLM **in code**.
4. **Check it by running it** (tests, agents playing it), not only by asking an LLM.
5. Store graded scores (temperatures), and feed failures back as training.

OMNI-EPIC, Voyager, POET, MAGELLAN, Absolute Zero and FunSearch are all versions of this loop. WARP2 can build one loop engine and use it three times (games, code, practice).

---

## 1. Finding new games to make, and real reference material

### 1a. Where reference games come from (license-safe)

| Source | What it gives | License (check per file) | Fit for WARP2 |
|---|---|---|---|
| Gymnasium classic control + toy text | Small Python envs (CartPole, FrozenLake, Blackjack, Taxi, Cliff Walking) | MIT | Very good. Same step/observe/score/done shape as WARP2's `class Game`. |
| MiniGrid / BabyAI | Grid worlds with keys, doors, lava, goals; many named tasks | Apache-2.0 | Very good. Pure Python, small. |
| Procgen (16 games) | Coinrun, Bigfish, Maze, Heist etc. Game rules are short C++ files | MIT | Good as **rule reference** (read the rules, re-make in Python). |
| Arcade Learning Environment (Atari) | 50+ classic games, pixels + RAM | ale-py is GPL-2.0; ROMs now ship with ale-py under a licence for research use | Good as a **behaviour reference**: play the real game, record frames and events, compare with WARP2's remake. Do not copy ROM content. |
| GVGAI / VGDL games | ~100+ arcade games written in a short text language (sprites, interactions, win rules) | GVGAI framework open source (check repo) | Very good. Each game is a ~40 line text file: perfect "spec" for an LLM to turn into `class Game`. |
| PuzzleScript games | Hundreds of puzzle games, each one text file (objects, rules, levels) | Engine MIT; each game belongs to its author | Good as **design inspiration**; only re-make games whose author license allows it. |
| PICO-8 carts (Lexaloffle BBS) | Thousands of tiny games, Lua source visible | BBS default is CC BY-NC-SA 4.0 (non-commercial, share-alike) | OK for local, non-commercial study; keep the attribution. |
| pygame examples + GitHub clones | Snake, Tetris, Breakout, Pong, Flappy, Pac-Man clones in Python | Filter for MIT / BSD / Apache / GPL in the repo's LICENSE file | Very good. Use GitHub search with `license:mit language:python topic:pygame`. Skip repos with no LICENSE file. |
| Ludii / Ludax board games | 1000+ board games in a game description language | Ludii: check terms; Ludax is open source | Good for turn-based games later. |

Rule to build in: fetcher stores `source_url`, `license`, `author` next to every downloaded file and refuses files with no clear license.

### 1b. Game description languages (the "spec" layer)

- **VGDL** (GVGAI): sprites, interactions ("avatar touches wall → stepBack"), terminations. LLMs can write VGDL games; a 2024 study found LLMs produce runnable VGDL games more often when given examples in the prompt (Hu et al., arXiv 2404.08706).
- **PuzzleScript**: ScriptDoctor (2025) has an LLM write PuzzleScript games, compiles them, then uses tree search (a solver) to check the levels are actually solvable, and feeds errors back to the LLM. This is the clearest example of "LLM makes a game, a program checks it".
- **gg-bench** (2025): LLM writes a natural-language game description, then writes it as a Gym environment, then RL agents train by self-play on it. Games where self-play fails or the code breaks are dropped. Same pipeline WARP2 already has; useful as a template for the filter steps.

Takeaway: add a **middle step**. Reference game → short structured spec (objects, actions, rules, win/lose, score events) → `class Game`. The spec is what gets compared later (section 2) and what gets mutated to make new games.

### 1c. How to choose what to make next

Ranked by fit for a small PC:

1. **OMNI-EPIC style "interesting next task"** (Faldor et al., ICLR 2025). Keep an archive of made tasks. LLM proposes a new task given a few archive examples; a "model of interestingness" (an LLM asked "is this new and worth doing compared to these?") filters it; the task is written as code; an agent trains; success/failure is judged and stored. Small-PC version: use qwen3:4b as proposer, and replace the LLM interestingness judge with a **measured novelty score** (distance of the new game's spec/behaviour from its nearest neighbours in the archive) so it does not depend on a small model's taste.
2. **Learning-progress pick** (MAGELLAN, ICML 2025; also Teacher-Student Curriculum, Matiisen 2017). For each game, track the learner's recent score change. Pick games where score is moving (up or down). Games at 0 forever or flat at max get picked less. This directly fixes "Snake played 419k episodes": Snake's progress is flat, so its pick share should fall on its own.
3. **Voyager automatic curriculum** (Wang et al., 2023). LLM is shown "what I can already do / what I failed" and asked for the next task just beyond that. Easy to build; needs a good summary of the archive.
4. **POET / Enhanced POET** (Wang et al., 2019/2020). Make new environments by mutating old ones, keep only those that are "not too easy, not too hard" for current agents (a minimal criterion), and try transferring agents between them. Good idea for **variants of one game** (bigger board, faster enemies) — cheap, no LLM needed.

Mix: a share of picks from "re-make a reference game" and a share from "mutate/invent", with the share set by which side has given more learning progress lately (bandit, section 4).

### 1d. Needs, fit, pitfalls

- Compute: proposer + coder at 4B fits in GPU (Q4 ~3 GB VRAM). RL on tiny Python games runs on CPU. ALE needs `ale-py` (pip, no GPU needed).
- Pitfalls:
  - **Fake novelty**: renamed copies of Snake. Measure novelty on behaviour (section 2), not on names.
  - **Untrainable games**: game that no agent can score in. Use the "not too easy, not too hard" filter (POET minimal criterion).
  - **License**: no LICENSE file = do not use the code. Non-commercial (PICO-8 BBS) is fine locally but keep attribution.
  - Small LLMs write broken game code often. Keep the existing check step and add a self-repair loop with error text (ScriptDoctor-style).

### 1e. Ranked recommendations (games – finding)

1. Build a **reference library fetcher**: Gymnasium + MiniGrid + GVGAI VGDL files first (all small, clear licenses, pure text/Python). Store license and source per file.
2. Add the **spec layer** (reference → structured spec → game).
3. Replace "always Snake" with a **learning-progress pick** across all games in the archive.
4. Add **OMNI-EPIC-style proposer** with measured novelty filter.
5. Add **POET-style mutation** of existing games for cheap variants.

**First step:** fetch the ~10 Gymnasium classic/toy-text envs and ~20 VGDL games, have the LLM convert each to the WARP2 `class Game` shape, and keep the original next to it as the reference.

---

## 2. Judging "as good as it is seen, or better"

### 2a. Comparing a made game to its reference

Use several graded measures, each 0..1, never one pass/fail:

| Measure | How | Cost |
|---|---|---|
| **Runs** | Fraction of random-agent episodes with no crash over N steps | Tiny |
| **Mechanics coverage** | From the reference spec, list mechanics (e.g. "eat → grow", "hit wall → die", "score +1 on food"). For each, write a small scripted test or event check. Score = share of mechanics that happen in the made game | Small |
| **Behaviour similarity** | Run the same set of agents (random, greedy, trained) in both reference and remake. Record event counts, episode length, score curve, state-visit histogram. Compare distributions (e.g. Wasserstein / histogram overlap). | Small–medium |
| **Agent skill gap** ("skill depth") | Score of a strong agent minus a random agent, on both games. A good game rewards skill. GVGAI research used this "relative algorithm performance" to judge and evolve games (Perez-Liebana et al.; skill-depth paper arXiv 1703.06275). | Medium (needs training) |
| **Learnability** | Does the learner's score go up over training? Slope of learning curve. Flat at 0 = broken or too hard; instant max = trivial. | Medium |
| **Frame similarity** (only when reference renders) | Render both at fixed seeds/actions, compare with SSIM or perceptual hash. Use only as a weak signal; layouts can differ and still be the same game. | Small |
| **LLM/VLM judge** | Ask a model to compare spec vs code, or screenshots, with a checklist. Use only as one signal among many, and only with checks (below). | Medium |

"As good as" = each measure close to the reference's own value. "Better" = same mechanics coverage, plus higher skill gap, more varied behaviour, or longer learning progress before plateau.

### 2b. Improving beyond the reference

1. **MAP-Elites / quality-diversity over game designs.** Pick 2 behaviour axes (example: average episode length, number of distinct events), make a grid, keep the best game per cell (best = skill gap or learnability). Mutate games with the LLM ("change one rule"), drop the child into its cell, keep it if better. QDAIF (Bradley et al., 2023) and "LLMs as in-context QD generators" (2024) show LLMs work as the mutation step. ELM (Lehman et al., 2022) did this with code-as-genome.
2. **Skill-depth evolution** (arXiv 1703.06275): tune game parameters to maximise the gap between good and weak agents. Cheap: no LLM, just parameter search.
3. **Player-agent playtesting** (GVGAI framework): use several agent types (random, greedy, MCTS, learned) as "players". A game where all agent types score the same is shallow.

### 2c. Needs, fit, pitfalls

- Compute: all measures except "skill gap" and "learnability" run in seconds on CPU. Training agents for skill gap is the cost; use short fixed budgets and a cheap planning agent (MCTS over `step`) as the "strong" player.
- VLM judge needs a vision model; small ones (e.g. ~2–4B VLMs) fit but are weak. Keep optional.
- Pitfalls:
  - **Reward hacking by the game maker**: the LLM can write a game whose `score()` always returns high, or where `done` never fires. Fix: score comes from the evaluator's own event logs, not from the game's self-report; random-agent baseline must be low.
  - **LLM judge agreeing with itself**: LLM evaluators recognise and favour their own outputs (Panickssery et al., NeurIPS 2024, arXiv 2404.13076). Use a different model as judge than as maker (e.g. make with qwen3:4b, judge with gemma2:2b), shuffle order in pairwise compares, and weight the judge by how often it agrees with the measured signals.
  - **Similarity without fun**: a perfect copy can still be flat. Keep skill gap and learnability in the score.

### 2d. Ranked recommendations (games – judging)

1. **Event-log evaluator** that runs reference and remake with the same agents and outputs the graded measures above.
2. **Mechanics checklist** made from the reference spec, checked by event logs.
3. **Skill gap** with random vs short MCTS agent.
4. **MAP-Elites archive** over game variants.
5. Optional LLM/VLM judge, cross-model, weighted by measured agreement.

**First step:** build the event-log evaluator for Snake vs a reference Snake (e.g. an MIT pygame clone wrapped to `class Game`): random-agent stats, mechanics checklist, behaviour-histogram overlap.

---

## 3. Code: new kinds of code and new ways to write the same thing

### 3a. Finding examples safely

| Source | What | License | Notes |
|---|---|---|---|
| **Rosetta Code** | ~1,300 tasks, each solved in many languages and often several ways | GNU FDL 1.3 (copyleft docs licence) | Best single source for "same task, many ways". Fine for local study; keep attribution. |
| **Exercism problem-specifications** | Task descriptions + canonical test data (JSON) for ~300 exercises | MIT | Tests ready to run. Perfect for test-driven practice. |
| **The Stack v2 (BigCode)** | Huge code corpus with license labels per file; opt-out honoured | Per file; dataset terms require following each file's license | Too big to download whole; use small filtered slices (one language, permissive licenses only) from Hugging Face. |
| **GitHub search** | Any repo | Filter `license:mit`, `license:apache-2.0`, `license:bsd-3-clause` | Read LICENSE file before use. |
| **Python stdlib + docs examples** | Real idiomatic code | PSF license | Already on the PC if Python is installed. |

### 3b. Methods (ranked by fit)

1. **Test-driven iterate (AlphaCodium, 2024; Self-Debug, 2023).** Read task → write own tests → write code → run → feed failures back → repeat. AlphaCodium showed big gains for the same model just from this flow. Fits a 4B model well because the computer (running tests) does the hard checking.
2. **Generate tests too, pick by agreement (CodeT, 2022).** Make several solutions and several tests; pick solutions that pass the most tests and agree with other solutions. Gives a graded score (share of tests passed, share of agreeing solutions) — a "temperature", not a bar.
3. **Mine examples into tasks (OSS-Instruct / Magicoder, 2023; SelfCodeAlign, 2024).** Take a real code snippet from a licensed repo, ask the LLM "write a new task inspired by this snippet, plus tests, plus a solution", then **run** the tests and keep only those that pass. SelfCodeAlign did this end-to-end with the same small model (StarCoder2-15B, and showed it works down to smaller sizes) and no bigger teacher. This is exactly "look for examples and learn new types of code".
4. **Self-play proposer/solver (Absolute Zero, 2025).** One model proposes coding tasks (deduction, abduction, induction over small Python programs), a Python executor checks them, and the proposer is rewarded for tasks that are neither too easy nor too hard for the solver (learnability reward). Same "learning progress" idea as section 4, applied to code.
5. **Many ways to write the same thing (quality-diversity over programs).** For one task, keep a MAP-Elites grid where axes are style features you can measure from the AST: e.g. recursion vs loop, functional vs imperative, number of lines, uses of stdlib vs hand-written, runtime. Each cell keeps the best passing solution. Fill cells by asking the LLM "rewrite this using recursion / a generator / no loops / a class" and checking tests still pass. FunSearch (Nature 2023) and AlphaEvolve (2025) use an evolving archive of programs with an evaluator; ELM uses LLM as the mutation step.
6. **Finding new kinds of code.** Keep a map of "code kinds" (concept tags from Rosetta Code categories, Exercism topics, AST features). Novelty = a kind with few entries in WARP2's archive. Pick next kind by novelty × learning progress (section 4). This replaces "one recipe file per Wikipedia concept" with "tasks + tests + several working solutions per concept".

### 3c. Needs, fit, pitfalls

- Compute: all of the above run with one 4B model + Python subprocess. Run generated code in a sandbox (separate process, time and memory limits, no network, temp folder). On Windows: `subprocess` with timeout, a job object or a separate low-rights user; or WSL/Docker if available.
- Data: Exercism spec repo is small (tens of MB). Rosetta Code can be fetched task by task.
- Pitfalls:
  - **Weak self-made tests**: model writes tests that match its own bug. Fix: use Exercism/Rosetta outputs as ground truth where possible; CodeT-style cross-agreement; mutation testing (break the code on purpose, tests should fail).
  - **Reward hacking**: code that special-cases test inputs or edits the test file. Fix: hidden tests the generator never sees; the generator can't touch the test runner.
  - **Copying instead of learning**: mined snippet reproduced as is. Fix: measure overlap (n-gram / AST similarity) between output and source, prefer new tasks only "inspired by".
  - **License**: GPL/FDL is fine for private local study; if WARP2 ever publishes generated code, keep provenance so you can check.
  - **Running untrusted code**: always sandbox.

### 3d. Ranked recommendations (code)

1. **Exercism-backed test-driven loop** (AlphaCodium-style, real tests).
2. **SelfCodeAlign/OSS-Instruct miner** from licensed snippets → new task + tests + solution, execution-filtered.
3. **"Many ways" MAP-Elites** per task over AST style features.
4. **Novelty × progress picker** over code kinds.
5. **Absolute-Zero-style proposer** once 1–4 work.

**First step:** download Exercism `problem-specifications` (MIT), run qwen3:4b on 20 exercises in Python with a write→test→fix loop, store pass rate per exercise as a graded score.

---

## 4. General practice across everything

### 4a. Methods (ranked)

1. **Learning-progress bandit over skills** (Teacher-Student Curriculum, Matiisen 2017; MAGELLAN 2025; Absolute Zero learnability). Every skill (each game, each code kind, each model level) has a recent score history. Learning progress = absolute change in score over a recent window. Practice share for each skill ∝ its learning progress, plus a small exploration share so nothing is starved. Window size and exploration share should be set from measured noise in the scores (e.g. window = number of runs needed for the score's standard error to fall below its recent change), not fixed by hand.
2. **Prioritized Level Replay** (Jiang et al., 2021). Keep a buffer of seen tasks; replay tasks with high learning signal (they used value-loss / TD-error) mixed with staleness so old tasks are revisited. Direct fit for "re-practise games/tasks where the model is still making mistakes".
3. **ACCEL** (Parker-Holder et al., 2022): PLR plus small edits to tasks that are at the edge of ability. Same as POET mutation but inside the practice loop.
4. **Train on mistakes, weighted, then retest.** Ideas from: forgetting events (Toneva et al., 2019: examples that flip from right to wrong are the important ones), hard-example mining, and spaced repetition for neural nets (Amiri et al., 2017: review hard items more often, easy items at growing gaps). Build: each mistake gets a weight from how often and how recently it failed; retrain; retest; if still failing after a limit (limit = measured, e.g. when loss on that item stops falling across k retrains), mark "needs a different model" and trigger WARP2's change-model rule.
5. **Spaced re-checks** of things already learned so they don't silently decay. Interval grows each time a re-check passes, shrinks when it fails.

### 4b. Splitting practice time across all parts

- One scheduler for everything, not per-part. Items = (part, skill). Score each by learning progress (method 1) + replay priority (method 2) + due re-checks (method 5).
- Each part's total share is the sum of its items' shares: parts that are improving get more time automatically; stuck parts get a smaller share but never zero.
- This fixes "practice only looks at the top level": every level/part publishes its own skill scores into the shared scheduler.

### 4c. Needs, fit, pitfalls

- Compute: scheduler is cheap (a table and a few sums). Cost is only the practice itself.
- Pitfalls:
  - **Noisy progress**: small samples make progress look high by chance. Use a measured noise estimate per skill and only count change beyond it.
  - **Starving skills**: a skill at 0 progress gets no time and never recovers. Keep an exploration share.
  - **Catastrophic forgetting** when retraining on mistakes: always retest a random sample of old passed items after each retrain.
  - **Loops**: retraining on one mistake forever. The retrain limit + change-model rule handles this.

### 4d. Ranked recommendations (practice)

1. **Shared skill table** (every part writes graded scores per skill).
2. **Learning-progress bandit** to split time.
3. **PLR-style replay buffer** of mistakes with staleness.
4. **Weighted retrain → retest → limit → change model** loop.
5. **Spaced re-checks** for retention.

**First step:** add a skills table (skill id, part, timestamp, score 0..1) that games, code, and every model level write to; compute learning progress per skill and print the practice split it would give, before letting it control anything.

---

## 5. Summary of first steps (in build order)

1. Shared skills table + learning-progress split (section 4) — this unblocks everything else and stops the Snake rut.
2. Reference library fetcher with license records: Gymnasium, MiniGrid, VGDL, Exercism.
3. Event-log evaluator for games (graded measures vs reference).
4. Test-driven code loop on Exercism.
5. Then: spec layer + novelty proposer for games, snippet miner + MAP-Elites for code.

---

## Sources

Open-endedness and curricula
- OMNI-EPIC (Faldor, Zhang, Cully, Clune; ICLR 2025): https://arxiv.org/abs/2405.15568
- OMNI (Zhang, Lehman, Stanley, Clune; 2023): https://arxiv.org/abs/2306.01711
- Voyager (Wang et al., 2023): https://arxiv.org/abs/2305.16291 , https://voyager.minedojo.org/
- POET (Wang, Lehman, Clune, Stanley; 2019): https://arxiv.org/abs/1901.01753
- Enhanced POET (2020): https://arxiv.org/abs/2003.08536
- MAGELLAN (Gaven et al., ICML 2025): https://arxiv.org/abs/2502.07709
- Teacher-Student Curriculum Learning (Matiisen et al., 2017): https://arxiv.org/abs/1707.00183
- Prioritized Level Replay (Jiang, Grefenstette, Rocktäschel; ICML 2021): https://arxiv.org/abs/2010.03934
- ACCEL (Parker-Holder et al., 2022): https://arxiv.org/abs/2203.01302
- Absolute Zero (Zhao et al., 2025): https://arxiv.org/abs/2505.03335

Game generation and evaluation
- Game generation via LLMs / VGDL (Hu et al., 2024): https://arxiv.org/abs/2404.08706
- GVGAI-LLM (2025): https://arxiv.org/abs/2508.08501
- ScriptDoctor: PuzzleScript games via LLMs + tree search (2025): https://arxiv.org/abs/2506.06524
- gg-bench: Measuring General Intelligence with Generated Games (2025): https://arxiv.org/abs/2505.07215
- Ludax, GPU board-game DSL (2025): https://arxiv.org/abs/2506.22609
- GVGAI multi-track framework (Perez-Liebana et al.): https://arxiv.org/abs/1802.10363
- Evolving game skill-depth with GVGAI agents (Liu et al., 2017): https://arxiv.org/abs/1703.06275
- Procgen benchmark (Cobbe et al., 2019): https://arxiv.org/abs/1912.01588 , https://github.com/openai/procgen
- MiniGrid & Miniworld (Chevalier-Boisvert et al., 2023): https://arxiv.org/abs/2306.13831 , https://github.com/Farama-Foundation/Minigrid
- Gymnasium: https://github.com/Farama-Foundation/Gymnasium
- Arcade Learning Environment: https://github.com/Farama-Foundation/Arcade-Learning-Environment
- PuzzleScript: https://www.puzzlescript.net/ , https://github.com/increpare/PuzzleScript
- PICO-8 BBS licensing (CC BY-NC-SA default): https://www.lexaloffle.com/bbs/

Quality-diversity and program evolution
- QDAIF, Quality-Diversity through AI Feedback (Bradley et al., 2023): https://arxiv.org/abs/2310.13032
- LLMs as in-context QD generators (2024): https://arxiv.org/abs/2404.15794
- Evolution through Large Models, ELM (Lehman et al., 2022): https://arxiv.org/abs/2206.08896
- FunSearch (Romera-Paredes et al., Nature 2023): https://www.nature.com/articles/s41586-023-06924-6
- AlphaEvolve (2025): https://arxiv.org/abs/2506.13131

Code generation and example mining
- AlphaCodium (Ridnik et al., 2024): https://arxiv.org/abs/2401.08500 , https://github.com/Codium-ai/AlphaCodium
- CodeT (Chen et al., 2022): https://arxiv.org/abs/2207.10397
- Self-Debug (Chen et al., 2023): https://arxiv.org/abs/2304.05128
- Self-Instruct (Wang et al., 2022): https://arxiv.org/abs/2212.10560
- Magicoder / OSS-Instruct (Wei et al., ICML 2024): https://arxiv.org/abs/2312.02120
- SelfCodeAlign (Wei et al., NeurIPS 2024): https://arxiv.org/abs/2410.24198 ; StarCoder2-Instruct: https://huggingface.co/blog/sc2-instruct
- The Stack v2 / StarCoder2 (Lozhkov et al., 2024): https://arxiv.org/abs/2402.19173 , https://huggingface.co/datasets/bigcode/the-stack-v2
- Rosetta Code copyrights (GNU FDL): https://rosettacode.org/wiki/Rosetta_Code:Copyrights
- Exercism problem-specifications (MIT): https://github.com/exercism/problem-specifications

Judges, mistakes, retention
- LLM Evaluators Recognize and Favor Their Own Generations (Panickssery et al., NeurIPS 2024): https://arxiv.org/abs/2404.13076
- Forgetting events (Toneva et al., ICLR 2019): https://arxiv.org/abs/1812.05159
- Repeat before Forgetting: spaced repetition for neural nets (Amiri et al., EMNLP 2017): https://aclanthology.org/D17-1255/

Note: license facts above were current when checked; always read the LICENSE file of each repo/item at fetch time.
