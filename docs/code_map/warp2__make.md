# `warp2/make`

51 files of code (4,722 lines), 34 test files (2,830 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/make/__init__.py` (21 lines)

The make cycle: how a thing gets made. One stage — research, Socratic questions, a check for common problems, make, judge and tag, record — run at every level of the work: the task, its plan, the plan broken to its smallest parts, and each part. Every task is made three times (the models, the Eye's parts, the Eye master); every model tags; every stage is trained on; the whole is evaluated at the end. How guarded it is follows how well things are doing (trust). See docs/MAKE_CYCLE_PLAN.md.

- **Used by:** warp2/work/loop.py (the make cycle, for work that makes a new file), warp2/work/phases.py (the action cycle's phases).
- **Uses:** nothing itself — each file here is one small part.
- **User intention:** "When things are made they should not just be made that would not be breaking it down into its smallest parts." "The system is designed to be slow and to refine thousands of times more than it builds."

### `warp2/make/agent_review.py` (114 lines)

The agents' own work is judged and tagged by the other models, like anything made: the research agent's questions, the Socratic agent's doubts, the problems the common problem agent found, and the facts the KG agent planned — or its word that there is nothing. Each gets a score and tags from every other model (tempered by trust, as all judging is). The score goes straight into that model's record in that role. Work that passes is used without the items most of the judges said are wrong. Work that does not pass: its problems are not marked and its facts are not written — a wrong one does harm. Questions and doubts are only asked, so a research or Socratic answer that falls short is used by its temperature, not dropped at a bar (BUILD_LOG 1443): the share of its questions its score earns, first ones first, never the ones called wrong.

- **Used by:** warp2/make/stage.py (after the research, Socratic, common problem and KG agents each give their work).
- **Uses:** warp2/make/judges.py (the same judges, the same trust), warp2/make/agents/who.py (played — the role's record).
- **User intention:** "What were the confidence tags in the socratic agents like by the other models they should get tags to". 2026-11-08: "check to make sure the warp is doing its needed research." — from Nov 4 the judges scored nearly every research answer just under the bar (0.42-0.51), so nothing was looked up; temperatures, not solid bars.

### `warp2/make/agents/__init__.py` (16 lines)

The agents of a stage, one small file each: research, Socratic, common problems, the KG plan, and the makers of each level (understanding, plan, breakdown, part). Each asks one model one prompt and returns plain data; none writes anything itself.

- **Used by:** warp2/make/stage.py (each step asks its agent).
- **Uses:** nothing itself.
- **User intention:** "There should be a research agent that looks at what needs to be done and calls for research. Then the Socratic agent and a common problem agent look at it."

### `warp2/make/agents/breaker.py` (66 lines)

The breaker: takes the plan's outline and splits every part that does more than one thing into smaller parts — new functions, each with its signature and one Intention line — that the bigger part will call. Every part already in the plan stays, with its name and signature. An outline whose parts are each one small thing already comes back as it was.

- **Used by:** warp2/make/levels.py (what the breakdown level makes).
- **Uses:** warp2/parts/skeleton.py, warp2/work/patch.py (the parts of a file by name).
- **User intention:** "Then a agent breaks that plan down into its smallest parts and off it happens again".

### `warp2/make/agents/common_problems.py` (73 lines)

The common problem agent: looks at what is about to be done against every problem that has happened before, and says which could happen here and how to avoid each. A problem it finds that this node has not met before is marked on the node, becomes a check the judges must look for, and research is raised for how to avoid it — and the stage retries from its research, with that research in hand.

- **Used by:** warp2/make/stage.py (the step before anything is made).
- **Uses:** warp2/make/agents/{who,questions,known_problems}.py, warp2/chat_learning/asking.py (ask, json_in).
- **User intention:** "The common problem looks at their actions and stops any common problems and if there are any it marks them and it retries ... Every time the common problem agent finds a problem they will do research for solutions and that will be added to the judge cycle."

### `warp2/make/agents/kg_plan.py` (98 lines)

The KG agent: from what was learned and made at a stage, plans what to add to the knowledge graph — facts as subject, relation, object, with the relation one of a few plain kinds. Only well-formed facts are kept; they are written when the stage passes.

- **Used by:** warp2/make/stage.py (after a stage passes).
- **Uses:** warp2/make/agents/who.py, warp2/chat_learning/asking.py; warp2/store/schema.py through the store (its relation words), warp2/tags/dehydrate.py (answers read as dehydrated tags).
- **User intention:** "If not then it does all of the researched and a kg agent makes a plan to add it to the kg."

### `warp2/make/agents/known_problems.py` (55 lines)

Every problem that has happened before, worst first: the gate rules that refuse work (by the share of times they refused), the complaints that came back again and again, and what went wrong at this node before.

- **Used by:** warp2/make/agents/common_problems.py.
- **Uses:** warp2/research/weak_spots.py (the gate rules that refuse, and how often), warp2/train/mistakes.py (Mistakes — every complaint that came back more than once).
- **User intention:** "The common problem looks at their actions and stops any common problems".

### `warp2/make/agents/part_maker.py` (53 lines)

One part's body. Code writes it when code can (a part whose whole job is known from its name, or one the tree already writes one common way); otherwise a model is asked for that one part alone, with the whole outline and what the task is. A part that will not fit into the file, or is not finished, is not usable.

- **Used by:** warp2/make/levels.py (what the part level makes).
- **Uses:** warp2/parts/{body_ask,simple_body,skeleton,part_check}.py — the parts builder's own part-doers, kept as they are.
- **User intention:** "for each part of it happens again until all of it is done" — and every part tries automations first.

### `warp2/make/agents/planner.py` (52 lines)

The planner: the plan of a file is its outline — every class and function it needs with its signature and one Intention line, bodies left empty — made from what the task level understood. Code makes it when code knows it (a test); otherwise a model.

- **Used by:** warp2/make/levels.py (what the plan level makes).
- **Uses:** warp2/parts/outline_ask.py (TAIL — the outline the parts builder already asks for), warp2/parts/outline_of_a_test.py (a test's outline, when code knows it), warp2/parts/skeleton.py.
- **User intention:** "Then a planner agent comes in and makes a plan and this all happens again."

### `warp2/make/agents/proposal.py` (79 lines)

A way for the warp to improve itself, written as a project: a name, what it is for, and its areas — each a small thing to build, with what it is for. Made from one weak spot (a gate rule that keeps refusing, a task the Eye cannot do, a step that keeps failing).

- **Used by:** warp2/make/levels.py (what the proposal level makes).
- **Uses:** warp2/chat_learning/asking.py (json_in).
- **User intention:** "then check for any ways to self improve and make a project for them which should look like a action task".

### `warp2/make/agents/questions.py` (53 lines)

The shared half of every agent that calls for research: ask a model for a JSON list of questions, and raise each one as a need about the thing being made, saying which agent raised it. A question that is not a question is dropped by the need's own check. The web lane answers them.

- **Used by:** warp2/make/agents/{research,socratic,common_problems}.py.
- **Uses:** warp2/chat_learning/asking.py (ask, json_in), warp2/research/need.py (Needs.raise_need, NotAQuestion).
- **User intention:** "There should be a research agent that looks at what needs to be done and calls for research."

### `warp2/make/agents/research.py` (46 lines)

The research agent: reads what is to be done and what is already known, and says what must be looked up first — only what is not already known. Each question becomes a need; the stage waits until they are answered.

- **Used by:** warp2/make/stage.py (the first step of every stage).
- **Uses:** warp2/make/agents/{who,questions}.py.
- **User intention:** "There should be a research agent that looks at what needs to be done and calls for research."

### `warp2/make/agents/socratic.py` (46 lines)

The Socratic agent: questions the work itself — what it assumes, what would make it wrong, what it depends on, what is unclear. Its questions go to the knowledge graph as more research for this task.

- **Used by:** warp2/make/stage.py (the second step of every stage).
- **Uses:** warp2/make/agents/{who,questions}.py.
- **User intention:** "The soc agent sends its output to the kg for more research calls for the task."

### `warp2/make/agents/understand.py` (43 lines)

The task level's answer: before anything is made, the task said plainly — what it is for, what goes in and comes out, what is known that matters, what is not known, and how it will be known to be done. This is what the planner and every part are told the task is.

- **Used by:** warp2/make/levels.py (what the task level makes).
- **Uses:** warp2/models/worker.py (Worker.head — the same view of the work every ask about it shares).
- **User intention:** the cycle starts with the task itself, looked at and researched before any plan.

### `warp2/make/agents/who.py` (52 lines)

Which model plays an agent's role: while any model has no record in it, those models in turn (the one the fleet would most likely pick first), the turn moving along by how many times the role has been played; once all have records, the one whose record could be the best (mean plus one standard error), so every model earns (or loses) trust in every role.

- **Used by:** warp2/make/agents/{research,socratic,common_problems,kg_plan}.py.
- **Uses:** warp2/make/ledger.py (the role records it is handed).
- **User intention:** "tempered by how well things are doing."

### `warp2/make/agents/wiring.py` (78 lines)

The KG wiring plan: given one concept that is barely connected and the concepts it most likely belongs with, a model plans how they are wired — facts between them, with the store's own relations. Only facts between the concepts offered are usable: wiring joins what is there, it does not invent new things.

- **Used by:** warp2/make/levels.py (what the wiring level makes).
- **Uses:** warp2/chat_learning/asking.py (json_in), warp2/make/agents/kg_plan.py (RELATIONS — the store's words).
- **User intention:** "we need to add a stage that just works on wiring the kg it should have its plan tagged by all of the models."

### `warp2/make/assemble.py` (27 lines)

The finished parts put together into the file: the outline with every part written, the imports each name needs, and the file's header.

- **Used by:** warp2/make/cycle.py (when every part has passed).
- **Uses:** warp2/parts/{imports_fill,header_write}.py through the worker's PartsBuilder — the same imports and header the parts builder has always added.
- **User intention:** every file opens with its pathway, what uses it, what it uses, a description and his intention notes.

### `warp2/make/book.py` (64 lines)

The jobs on disk: one file each, read when asked for and written whole after every step, so a job is never half-saved and a restart carries on.

- **Used by:** warp2/make/cycle.py.
- **Uses:** warp2/make/{home,job}.py, warp2/util.py (atomic_write_bytes); stdlib json.
- **User intention:** clean and resumable — nothing kept in memory only.

### `warp2/make/context.py` (42 lines)

Everything one step of the make cycle works with, handed down in one piece: the tree, the state folder, the store, the fleet and the worker, the needs, the ledger, and this pass's work item with its narrowed view of the knowledge graph (the context slice the loop already builds).

- **Used by:** warp2/make/{cycle,stage,levels,final_eval}.py.
- **Uses:** nothing — it only holds what a step needs.
- **User intention:** "Previous data will be available to the model through the cockpit interface to the kg that is narrowed for the set task."

### `warp2/make/cycle.py` (233 lines)

The make cycle for one work item at a time: its job is found or started, waiting nodes whose research is in are woken, and one step of the next node is taken. While the job is making, the unit is left open and no attempt is counted — it is not being tried, it is being made. When every part has passed, the file is put together and evaluated whole; if it passes it is handed to the loop to write. After the loop has settled it, how it turned out goes back to every model and role that took part. (2026-11-03, BUILD_LOG 1119) With `whole_stage` set (the loop sets it), a turn takes the rest of the node's stage while the node can go on, so a job moves a stage a turn instead of a step.

- **Used by:** warp2/work/loop.py (work that makes a new Python file is done through it: one step each pass, then the finished file is handed back to be written, gated, proven and settled like any other), warp2/work/side/make_eye.py.
- **Uses:** warp2/make/{book,job,stage,assemble,final_eval,context,ledger, training_rows,limits}.py.
- **User intention:** "When something is made it should go like this ..." — and "It is fine if it is really slow we are reaching for quality not speed".

### `warp2/make/eye_judge.py` (80 lines)

The Eye judging. Its small parts vote with the judgement part for the level (`judge: <level>`) read together with the level's making part (`make: <level>`) — the parts that bear on this work, combined. Its master votes by reading the work with what those parts said, the way it makes. Each vote is the share it gives "passed" against "failed", 0 to 1, and counts like any judge's: weighted by the trust its record has earned at that level, and fed back when the work settles (warp2/make/final_eval.py). An Eye not yet taught a level does not vote.

- **Used by:** warp2/make/judges.py (Judges.judge — the Eye's two votes join the models', weighted by the Eye's own measured competence), warp2/make/stage.py (passes the Eye what it needs to read).
- **Uses:** warp2/make/eye_makers.py (tags_of, part_name, part_reading, EYE_PARTS, EYE_MASTER), warp2/make/eye_lessons.py (judge_name, VERDICTS — the judgement parts the Eye is taught from every stage), projects/behemoth_eye/eye/warp_eye.py (EyeBook), projects/behemoth_eye/pairs/fronts.py (VECTOR).
- **User intention:** add the Eye as a judge "and use the master and the relevant smaller combined parts for task". 2026-09-24: the Eye's point "is to take over all of the jobs and have the other models as backup."

### `warp2/make/eye_lessons.py` (203 lines)

The Eye taught from every stage that passed: its part for that level (`make: <level>`) learns which passed answer this work called for, and its master learns the same through the part — so the parts and the master both carry every level of making. The weight of a lesson is the score it passed with. Stages that failed teach nothing as an answer — but every stage, passed or failed, teaches a judgement part per level (`judge: <level>`) whether work like it passed. Each judgement part's guesses on the new stages are counted before and after it is taught, side by side in the step's one result row. KEPT AS IT GOES (2026-11-08, BUILD_LOG 1453): the Eye is saved after each level is taught, when a save is due by its own measured cost (eye/save_pace.py), so a turn stopped part way keeps what it had taught.

- **Used by:** warp2/work/side/make_eye.py (the general training phase).
- **Uses:** warp2/make/{lessons,library,eye_makers}.py, projects/behemoth_eye/eye/warp_eye.py (EyeBook), projects/behemoth_eye/pairs/fronts.py (VECTOR).
- **User intention:** "after every time it should train on what it has done no matter what" and every task by "the eyes small parts and ... the eye master".

### `warp2/make/eye_makers.py` (112 lines)

The Eye making: its small part for a level (`make: <level>`) and its master (the everything part) each choose, from the answers that once passed at that level, the one this work calls for. A level the Eye has not been taught yet has nothing to choose from, and says so. What the Eye reads is the work as tags: its level, what it is, its kind, and the part's own name.

- **Used by:** warp2/make/stage.py (two of every task's three makers), warp2/make/eye_lessons.py (the same inputs are taught).
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (EyeBook — the WARP's one Eye, its parts and its master), warp2/make/library.py, warp2/tags/dehydrate.py (what is known, as dehydrated tags).
- **User intention:** "every task should be done 3 times one by the normal models one by the eyes small parts and one by the eye master". The point of the Eye "is to take over all of the jobs and have the other models as backup."

### `warp2/make/final_eval.py` (93 lines)

The evaluation of the entire thing. Before the file is written: the gate's whole contract, then every model judges and tags the whole file (the one big lump, always all of them). After the loop has written and proven it: how it really turned out flows back to every model and role that took part — each judge by how near its score was to the outcome, each tagger by whether its tags were right and how many were agreed, each judge's right-or-wrong call by whether it was, each role by the outcome — and that is what trust is measured from. BUILD_LOG 1713: the judges are given the state, so each judge's sight (BUILD_LOG 1708) and the Eye's vote count here too.

- **Used by:** warp2/make/cycle.py.
- **Uses:** warp2/gate/contracts.py (the gate's whole contract for the kind), warp2/make/{judges,ledger,trust}.py, warp2/chat_learning/tagging.py (agree — the tags most of the judges' trust gave).
- **User intention:** "there should be a final evaluation of the entire thing. All models should give tags."

### `warp2/make/fires_before.py` (46 lines)

What fires before each of the Eye's parts. Every stage fires its agents and makers in order; for the Eye's part at that level, each model that fired before it is counted, run by run, as having come before a pass or not. When a model has come before the part's passes in more than half of all its runs — measured, at one spread below its record, so a few lucky runs are not enough — it is joined to the part: from then on, wherever the part is used, what that model said is part of what the part reads, and the two are taught together through the warp.

- **Used by:** warp2/make/{stage,eye_makers}.py.
- **Uses:** warp2/make/ledger.py, warp2/chat_learning/certainty.py (through the ledger's bounds).
- **User intention:** "when the eye trains smaller parts and places them into the master and the smaller parts find that a model is triggered before them in the activation enough times it should add those models in where the smaller parts are used in other places and trained through the warp."

### `warp2/make/home.py` (36 lines)

Where the make cycle keeps its things, in one place: the jobs, the library of answers that passed, the ledger of scores and tags, the learned limits, and the training rows.

- **Used by:** every file in warp2/make/ that keeps something on disk.
- **Uses:** stdlib pathlib.
- **User intention:** clean — nothing left where it can mix with new data.

### `warp2/make/job.py` (110 lines)

One job: one work item being made, as a tree of nodes. A node is one stage at one level — the task, the plan, the breakdown, or one part — with where it is in its steps, its tries, the answers each maker gave and what the judges said. Plain data, so it is saved as it is and a restart carries on exactly where it was.

- **Used by:** warp2/make/{book,stage,cycle,levels,assemble}.py.
- **Uses:** stdlib hashlib.
- **User intention:** "Then a planner agent comes in and makes a plan and this all happens again. Then a agent breaks that plan down into its smallest parts and off it happens again, then for each part of it happens again until all of it is done."

### `warp2/make/judge_sight.py` (165 lines)

A judge's SIGHT: how well its chance of "yes" tells plainly true questions from plainly false ones, asked through the same reader (and so the same tag door) its verdicts are read through. The sight is the mean chance on the true questions less the mean chance on the false ones, held between nought and one. A judge that says "yes" to everything has a sight near nought; one that tells them apart has a sight near one. Each judge's sight is kept in state/judges/sight.json with when it was read, and read again once it is older than FRESH_SECONDS, so a judge that learns is seen to learn. A judge that cannot be read on every question has no sight (None) and its weight is left as it was. BUILD_LOG 1715: the gap counts only past its own noise - NOISE_EDGES standard errors of it, read from the probes' spread, come off it.

- **Used by:** warp2/make/judges.py (Judges.judge - each fixed-option judge's weight carries its sight), warp2/make/tests/test_a_judge_that_cannot_tell_true_from_false_counts_little.py.
- **Uses:** (stdlib) time, pathlib; warp2/record/kept_file.py (read_kept, write_kept - only a missing book is a fresh start; an unreadable one stops the reading and is left as it is).
- **User intention:** a judge's output "should be weighted by their competence in said thing". (2026-10-16): no solid bars anywhere - temperatures, graded and adaptive. Measured 2026-11-17 19:00 UTC (state/control/commands/out/hc_1910.txt, hc_1911.txt; BUILD_LOG 1708): through the tag door every house judge's chance sat 0.70-0.98 whatever the question (true vs false gap 0.002-0.008), so a pass was noise.

### `warp2/make/judges.py` (471 lines)

Several models judge one answer: each gives a score, whether it is right, which items of a list are wrong, and tags. The verdict is the mean of the scores, each counted 1 + its judge's trust, so an untried judge still counts and a proven one counts more; it passes when that is above one half AND more than half of the judges' weight says it is right, AND the judges who gave a readable verdict (the Eye's votes included) hold more than half of the panel's weight — the same quorum as the 3 wise men. Items most of the weight calls wrong are named. The maker of an answer never judges its own.

- **Used by:** warp2/make/{stage,final_eval}.py.
- **Uses:** warp2/make/{scoring,trust,step_trust,ledger}.py, warp2/chat_learning/asking.py (ask — one model, one prompt), warp2/make/eye_judge.py (the Eye's votes: master and combined parts), warp2/train/outputs.py (through the fleet's `outputs`: the judged work and each judge's own answer, graded), warp2/wise_men/tally.py (heard_enough — the one quorum rule), warp2/models/backends.py (Unreachable — a judge that could not be asked at all), warp2/house/asking_now.py (PanelNow - the panel's work left, BUILD_LOG 2612), warp2/make/judge_sight.py (JudgeSight — how well each judge tells true from false, BUILD_LOG 1708).
- **User intention:** "All models should give tags." (2026-10-16, item f): "JUDGES BY FIXED-OPTION SCORING" — score the fixed options directly; keep the text path only where logprobs are not available, and record which path each verdict used. "as the models get more capable the tag phase should be more shifted to the end in one big lump to speed it up".

### `warp2/make/kg_wiring.py` (119 lines)

A stage that only wires the knowledge graph. The least connected concept not wired lately is picked, with the concepts whose names share the most words with it; a wiring plan is made, and — like anything made — it is researched, questioned, checked for common problems, then judged and tagged, here by EVERY model whatever trust says. A plan that passes is written: facts only between concepts that were already there. Either way the concept is marked as wired now, so the next turn goes elsewhere.

- **Used by:** warp2/work/loop.py (Loop.take_a_phase, the wiring phase).
- **Uses:** warp2/make/{runner,levels}.py, warp2/make/agents/{wiring, kg_plan}.py, warp2/store/store.py (degrees: each concept's count of relations, grouped in one query).
- **User intention:** "we need to add a stage that just works on wiring the kg it should have its plan tagged by all of the models."

### `warp2/make/ladder.py` (71 lines)

The smallest solution first. The rungs of the models' maker, in order: code that the tree already has (automations), then every model from the smallest to the biggest. A node climbs one rung each time it runs out of tries. A rung whose record at this level is certainly worse than a rung above it (its best is below the other's worst) is stepped over — so work starts where it has been done well, and moves down to smaller rungs as smaller rungs learn it.

- **Used by:** warp2/make/stage.py (who the models' maker is at this try).
- **Uses:** warp2/make/ledger.py (RUNG — how each rung has done at a level); stdlib re.
- **User intention:** "there should be a part in every part where it tries to find automations then action models or ml solutions then bigger and bigger things to do everything wanting to use smaller parts for everything."

### `warp2/make/ledger.py` (35 lines)

The make cycle's one ledger: every score every maker earned, every score every judge gave and how near it was to how things turned out, every rung's passes, and how many tries successes took. The same running-mean ledger the chat learning keeps, in its own folder.

- **Used by:** warp2/make/{limits,trust,judges,ladder,final_eval}.py.
- **Uses:** warp2/chat_learning/ledger.py (Ledger — running means with their spread, kept on disk), warp2/make/home.py.
- **User intention:** all models give tags and scores "so it can be used with all the other ones it has given with the scores of all other models to give a general view on capability and understanding."

### `warp2/make/lessons.py` (66 lines)

What every stage did, written down the moment it settles, pass or fail: the level, the work, who made what, every score, every tag, and which answer passed. Written to disk at once so nothing waits in memory for a save that a freed card could lose.

- **Used by:** warp2/make/stage.py (a lesson after every stage), warp2/make/eye_lessons.py (the Eye is taught them), warp2/make/training_rows.py (the models are trained on them).
- **Uses:** warp2/make/home.py; stdlib json, time.
- **User intention:** "after every time it should train on what it has done no matter what". A failed answer is kept as a score, and only what passed is ever taught as the answer.

### `warp2/make/levels.py` (126 lines)

What each level makes, and what comes after it. For every level: what code can make without a model (or nothing), what a model is asked, what makes an answer usable, and — when it passes — how the job changes and which nodes come next: the task → its plan → the plan broken to its smallest parts → one node per part.

- **Used by:** warp2/make/stage.py.
- **Uses:** warp2/make/agents/{understand,planner,breaker,part_maker,proposal,wiring}.py, warp2/make/job.py.
- **User intention:** "Then a planner agent comes in and makes a plan and this all happens again. Then a agent breaks that plan down into its smallest parts and off it happens again, then for each part of it happens again until all of it is done."

### `warp2/make/library.py` (57 lines)

Every answer that passed its judges, by level, each with an id. The Eye's makers answer by choosing one of these, and are taught which one was right — so what the Eye can give is only ever what once passed. Nothing that failed is ever kept here: a mistake sets a lesson's weight, it is never the lesson.

- **Used by:** warp2/make/{eye_makers,eye_lessons,stage}.py.
- **Uses:** warp2/make/{home,repeats}.py; stdlib json.
- **User intention:** "every task should be done 3 times one by the normal models one by the eyes small parts and one by the eye master".

### `warp2/make/limits.py` (50 lines)

How many tries a stage at a level gets before it goes to the next maker: what passes at that level have actually taken — their mean and one spread above it — so the limit moves with every outcome. Before any pass is on record it is two (one try and one retry), the least that is a retry at all. A rung that ran out of tries counts as needing twice as many, so failures raise it (2026-10-09).

- **Used by:** warp2/make/stage.py (how many tries a node gets at one rung).
- **Uses:** warp2/make/ledger.py (TRIES).
- **User intention:** "it retries (this is none to a set self-adjusted limit.)" — and no hard limits: the design sets it.

### `warp2/make/measure_read.py` (38 lines)

A read that only scores the Eye asks the book to change nothing (EyeBook.read(..., measure=True), BUILD_LOG 2489): no pair sets the reading aside for self-training and no use count moves. A book whose read has no `measure` (an older book, a stand-in in a test) is read plainly - it has nothing to set aside. BUILD_LOG 2491 (Claude 827 asked, Muse 2855 carried it): these three scoring reads still taught the Eye through the asides.

- **Used by:** warp2/capability/trial.py (the held-out test of a try), warp2/make/eye_lessons.py (the judge's guesses before/after), warp2/make/practice.py (the Eye answering passed work unseen).
- **Uses:** nothing but the book it is handed.
- **User intention:** a self-test is a measure and a store, never a training input.

### `warp2/make/outcomes.py` (47 lines)

How each settled job really turned out, one line each, so anything that judges or tags the job's work later can still be scored against the truth.

- **Used by:** warp2/make/cycle.py (a job settled), warp2/make/tag_catchup.py (late tags scored against how the work turned out).
- **Uses:** warp2/make/home.py; stdlib json.
- **User intention:** the tags "should also judge weather it was right".

### `warp2/make/practice.py` (158 lines)

Practice on what needs it most (training_needs.py), one turn at a time: - the Eye at a level: it answers every passed piece of work at that level again without being shown the answer; the ones it gets wrong are taught again, and how many it got right is its practice score; - the models at a level, or an agent role: the model with the weakest record there is asked again exactly what was asked for the newest passed piece of work, and every model judges its new answer with the passed one beside it; a pass is a lesson like any other; - a gate rule: the open updates that pay that rule go to the front of the queue, so the models practise exactly that fix. BUILD_LOG (2026-11-05): turn() can leave out kinds of need already tried this turn elsewhere (the Eye's, in a child process).

- **Used by:** warp2/work/side/practice.py (the general training phase).
- **Uses:** warp2/make/{training_needs,lessons,library,eye_makers,judges, ladder,ledger,scoring}.py, projects/behemoth_eye/eye/warp_eye.py, warp2/makers/practise_skill.py.
- **User intention:** "have a system to what needs the most training it should also look for what it needs to pratice on."

### `warp2/make/prompt_keeper.py` (33 lines)

The fleet, with the last prompt each model was asked kept. The models' maker is asked through it, so a lesson can carry exactly what was asked — which is what practice asks again of a model that needs it.

- **Used by:** warp2/make/stage.py (around the models' maker).
- **Uses:** nothing — it stands in front of the fleet.
- **User intention:** "it should also look for what it needs to pratice on."

### `warp2/make/repeats.py` (38 lines)

An answer is known by its words with spacing, blank lines and comments taken away, so the same answer said again with different spacing is the same answer. A node remembers every answer that failed; giving one of them again fails at once, without asking the judges.

- **Used by:** warp2/make/stage.py (an answer already failed is a fail).
- **Uses:** stdlib hashlib, re.
- **User intention:** "There will be checks for repeats and those will be treated as fails."

### `warp2/make/research_review.py` (87 lines)

Random research, handled like an action task. A question the web lane answered is picked at random from those not yet reviewed, and its finding goes through the same stage as anything made: the research agent and the Socratic agent raise what is still unknown about it, the common problem agent looks for known mistakes, and every model judges and tags it. A finding that passes is marked reviewed and its facts go to the KG; one that does not is opened again, so it is looked up again with what was learned.

- **Used by:** warp2/work/phases.py (the random research phase).
- **Uses:** warp2/make/{runner,levels}.py, warp2/research/need.py, warp2/research/grade.py (checked only once review passes it).
- **User intention:** "then do random research with it handled like in action task".

### `warp2/make/runner.py` (49 lines)

One step of a one-node job — the same stage every file goes through — for work that is not a file: a finding reviewed, a way to improve proposed. It says whether the node passed, is still going, or did not pass at its first rung (which, for these, is the end of it).

- **Used by:** warp2/make/{research_review,self_improve}.py.
- **Uses:** warp2/make/{book,job,stage,context,ledger}.py.
- **User intention:** research and self-improvement are "handled like in action task".

### `warp2/make/scoring.py` (160 lines)

What a judge is asked, and what is read back from its answer: one score from 0 to 1, whether it is right, which items of a list are wrong, and the tags it gives. An answer with no score it could give counts as no judgement at all, not as a zero; one that does not say right or wrong is read as right when its score is above one half. The same work can also be asked as one yes/no question (yes_prompt), read from the judge's token chances — the fixed-option path of item f.

- **Used by:** warp2/make/judges.py.
- **Uses:** warp2/chat_learning/asking.py (json_in), warp2/chat_learning/tagging.py (parse_tags — the same formed tags the chat learning keeps).
- **User intention:** "Then a set of models will all score their work and give tags."

### `warp2/make/self_improve.py` (65 lines)

Looks for a way to improve itself and makes a project for it, as an action task: the worst weak spot not yet worked on (a gate rule that keeps refusing, a task the Eye cannot do) is proposed as a project, researched, questioned, checked for common problems, and judged by every model. A proposal that passes is opened as a project with its areas — and from there each area is built through the make cycle like anything else.

- **Used by:** warp2/work/phases.py (the self-improvement phase).
- **Uses:** warp2/make/{runner,levels}.py, warp2/make/agents/proposal.py, warp2/research/weak_spots.py (what the warp is bad at), warp2/store/projects.py (Projects — open a project, add areas).
- **User intention:** "then check for any ways to self improve and make a project for them which should look like a action task, then repeat." "if it needs to make a new project it should do so."

### `warp2/make/stage.py` (473 lines)

One stage, the same at every level, one step a pass: research → Socratic → wait for the research → common problems → make (three makers) → judge and tag → record. A common problem not met before sends the stage back to its research with the problem marked. A stage that does not pass goes back to its research with why it failed; after as many tries as passes here have taken, the models' maker climbs to the next rung (code, then models from the smallest up); past the last rung a part is broken down again, and past that the node waits for a training round. Every settled stage is a lesson, pass or fail.

- **Used by:** warp2/make/cycle.py (one step of one node, each pass).
- **Uses:** warp2/make/agents/{research,socratic,common_problems,kg_plan,who}.py, warp2/make/{levels,ladder,eye_makers,judges,limits,repeats, library,lessons,trust,ledger,job,fires_before,agent_review, prompt_keeper}.py, warp2/tags/apply.py (the make family, via store.applier), warp2/tags/dehydrate.py (the Eye reads the context as dehydrated tags).
- **User intention:** the cycle as he set it out — "a research agent ... Then the Socratic agent and a common problem agent ... Then a set of models will all score their work and give tags. If that fails it restarts to a limit like before, if not it adds the things to the kg and all of its actions are added to the kg as training."

### `warp2/make/step_trust.py` (62 lines)

Judges earn trust at each step, not only from a finished job. After a step is judged, each judge is scored against what the OTHER judges decided (their mean above one half or not) — leaving itself out, so no judge grades itself — and that goes in the ledger as STEP_JUDGED. A judge's trust is the higher of its final-evaluation trust and half its step trust: agreeing with the others at a step is a weaker sign than being right about how the whole job turned out, so it can lift a judge only half way, and the final evaluation still decides the rest.

- **Used by:** warp2/make/stage.py (_record — after every judged step), warp2/make/judges.py (pool, judge — how far a judge is trusted), warp2/make/tests/test_step_trust.py.
- **Uses:** warp2/make/trust.py (of), warp2/make/ledger.py (JUDGED).
- **User intention:** chose "Earn trust at each step" — "Judges also earn trust from how each step turns out, not only from a finished job, so the fast mode can start sooner." (No make job had ever finished, so no judge had ever earned trust, so judging never thinned.)

### `warp2/make/tag_catchup.py` (107 lines)

Everything made that not every model has tagged yet, tagged by the ones that have not — newest first, one made thing a turn, every missing model asked. While trust is growing, judging thins out during the make cycle to save time; this is where the rest catch up, so every model's tags sit beside every other model's on every piece of work — the maker's own tags too, though its score of its own work is never counted. A late tag is scored against how the work turned out as soon as that is known.

- **Used by:** warp2/work/side/tag_catchup.py (the general training phase).
- **Uses:** warp2/make/{lessons,library,scoring,ledger,outcomes,home}.py, warp2/chat_learning/asking.py (ask).
- **User intention:** "lets have the newest things made during the run that were not tagged by everything be tagged by everything in the general training".

### `warp2/make/training_needs.py` (144 lines)

What needs training most, measured and ranked, one number each from 0 (fine) to 1 (can do nothing): each maker at each level of making (the models, the Eye's parts, the Eye's master) by the scores its answers earned, each agent role by the trust the models have earned in it, each gate rule by how often it refuses, and each task the Eye cannot do. A record with little in it counts for little either way (n/(n+1)), so an untried area reads as needing it. Written to state/make/training_needs.json each time so the cockpit can show it.

- **Used by:** warp2/work/loop.py (the training phase orders its round by it), warp2/make/practice.py (the top need is what is practised), warp2/ui/make_tab.py (shown).
- **Uses:** warp2/make/{ledger,trust}.py, warp2/research/weak_spots.py, warp2/record/kept_file.py (the Eye's tree reading, BUILD_LOG 2927), warp2/makers/skills.py (ranked).
- **User intention:** "have a system to what needs the most training it should also look for what it needs to pratice on."

### `warp2/make/training_rows.py` (69 lines)

What a finished job teaches the models: for every stage that passed, the work it was asked and the answer that passed, one row per role — the understanding, the plan, the breakdown, each part — each carrying the bytes of the file it went into. A row becomes a training example only when that exact file is later proven by its test (warp2/train/dataset.py checks the bytes), so nothing is taught that did not really work. Its weight is how well it scored, times how the whole turned out.

- **Used by:** warp2/make/cycle.py (when a job is settled), warp2/train/dataset.py (the rows of a file that is proven are taken into the training set).
- **Uses:** warp2/make/home.py, warp2/util.py (sha256_hex); stdlib json.
- **User intention:** "if not it adds the things to the kg and all of its actions are added to the kg as training" ... "Then it trains all of the models on all of the scores."

### `warp2/make/trust.py` (41 lines)

How far a model can be trusted in a role, from 0 to 1, measured: the low end of its record in that role (its mean less one spread), so a short record is trusted little and a long good one a lot. Nothing measured is trust 0 — the slowest, most guarded form. A pool's trust is the mean of its members'. Trust falls the same way it rises.

- **Used by:** warp2/make/{judges,stage,ladder}.py — every guard reads it.
- **Uses:** warp2/make/ledger.py.
- **User intention:** "This should be the slowest and most guarded plan for when there are no confident models ... All of this should also be tempered by how well things are doing."

## Tests

- `warp2/make/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/make/tests/test_a_blind_judge_gives_its_tags_at_the_end.py` - A judge whose kept sight is 0 is read by its chances only on a usual judging call; its text answer (tags) is asked only when everyone is asked - the final evaluation.
- `warp2/make/tests/test_a_blind_wait_wakes_after_the_sight_span.py` - A node that waits "for a judge that can see" (BUILD_LOG 1716) must not wait forever when nobody else judges: the sight book is only written when a judge judges, so if every node waited, nothing would wake them.
- `warp2/make/tests/test_a_blind_wake_leaves_a_mark.py` - When a node that waited "for a judge that can see" wakes (BUILD_LOG 1716/1717), the wake must be seen: its reason and time go in the node's whys, and the make cycle's journal line for that same step starts with "make cycle: <level> woke from waiting for a judge that can see: <why>".
- `warp2/make/tests/test_a_build_can_finish.py` - The build lane can finish a build (BUILD_LOG 1119): a turn takes the rest of the node's stage until the node waits, and no more than a stage's own steps; without whole_stage it is one step, as before; the stop ends it; and the loop carries a started job on while it can move, letting go of one that waits, ended, or was handed over.
- `warp2/make/tests/test_a_judge_that_cannot_tell_true_from_false_counts_little.py` - A judge read by its chances counts as far as it can tell plainly true questions from plainly false ones (its sight).
- `warp2/make/tests/test_a_panel_that_cannot_see_decides_nothing.py` - BUILD_LOG 1715. A judge's sight counts only past its own probe noise, and the verdict is a temperature over the whole panel: a judge's unseen part gives one half.
- `warp2/make/tests/test_a_retry_note_comes_from_the_judge_that_sees.py` - A failed stage's retry note takes its reason from the judge with the most sight, not from the first judge in the panel (BUILD_LOG 2259).
- `warp2/make/tests/test_a_split_part_finishes.py` - A part that failed and was broken smaller counts as done when the parts it was broken into are done, so the job can finish; and a part made by a split is not split again — it waits for training instead.
- `warp2/make/tests/test_a_torn_sight_book_is_left_as_it_is.py` - BUILD_LOG 1712. The judges' sight book (state/judges/sight.json) is a kept file: when it cannot be read it is left exactly as it is - never written over with a fresh book - and the verdict still comes, with that judge's weight as it was.
- `warp2/make/tests/test_a_verdict_needs_a_quorum.py` - A make-cycle verdict passes only when the judges heard hold more than half of the panel's weight: not on one judge of many, not on the Eye's votes alone.
- `warp2/make/tests/test_a_verdict_nobody_could_see_is_not_a_fail.py` - A stage whose every verdict came from a panel that could not see (seeing 0, BUILD_LOG 1715) is not recorded as a fail: no lesson with score 0 for the Eye, the answer is not marked as failed, the try is not counted and the ledger is not written.
- `warp2/make/tests/test_an_unreachable_judge_is_skipped.py` - A judge whose chance call raises Unreachable and whose text comes back empty could not be asked at all: it is counted as skipped, not listed as unreadable and not graded as a failed judge.
- `warp2/make/tests/test_each_sweep_judges_asks_keep_their_request_ids.py` - BUILD_LOG 2632 (Codex 785).
- `warp2/make/tests/test_every_model_plays_a_role_until_measured.py` - A role goes to every model until each has a record in it; then to the one whose record could be the best (its mean plus one standard error), so a model only loses turns once it is surely worse.
- `warp2/make/tests/test_eye_judge.py` - The Eye judges: its judgement part, read with the level's making part, votes for its parts, and its master — which reads every part's concepts — votes too. Each counts like any judge, weighted by trust, and never judges work it made itself.
- `warp2/make/tests/test_eye_judges.py` - Every stage, passed or failed, teaches the Eye a judgement per level: the fails the Eye was never shown before are taught as fails, the passes as passes, and each stage is taught once.
- `warp2/make/tests/test_eye_master_trains_a_missing_part.py` - The master pass reads every level's part over all passed lessons.
- `warp2/make/tests/test_judge_guesses_before_after.py` - teach_eye_what_was_made files, in its one result row, how many new stages each judgement part guessed right BEFORE it was taught them and AFTER — so whether teaching moved the Eye's pass/fail guesses toward what really happened is readable without joining two records (Muse-804, 2026-10-29; BUILD_LOG 917).
- `warp2/make/tests/test_judges_are_counted_once.py` - Each judge's verdict, and each role played, is counted once — against the first outcome after it — however many times the job settles.
- `warp2/make/tests/test_judges_keep_both_readings.py` - When a judge's verdict is read both from its token chances and from its text on the same call, both readings are kept: in the verdict ("readings") and in that judge's graded line in outputs.jsonl.
- `warp2/make/tests/test_judges_read_the_fixed_options.py` - A judge's score is read from its chance of "yes" on one fixed question when its model can give token chances, so a judge whose text cannot be read still gives a verdict; a judge without token chances is read from its text as before; every verdict says which path it used.
- `warp2/make/tests/test_kg_wiring_counts_degrees_in_one_query.py` - The wiring stage's "how connected is each concept" is counted by the store in one grouped query, not by pulling every pair of seven relations into Python.
- `warp2/make/tests/test_make_cycle.py` - The make cycle end to end with stand-in models: a new file goes through the task, the plan, the breakdown and each part — research, questions, common problems, three makers, judges — one step a call, and comes out whole, with every stage a lesson, every pass in the library, and every maker and judge in the ledger.
- `warp2/make/tests/test_make_parts.py` - The smaller parts of the make cycle, each on its own: judges tempered by trust, trust from the record, limits that learn, the ladder smallest first, what fires before a part, the action cycle's order, research reviewed as an action task, and a weak spot made into a project.
- `warp2/make/tests/test_practice_moves_on_from_what_is_right.py` - When the Eye already gets every piece of a level right there is nothing to practise there: the turn says so and goes on to the next need, instead of "practising" the same right answers turn after turn.
- `warp2/make/tests/test_research_falls_short_by_temperature.py` - Research by temperature, not by a bar (BUILD_LOG 1443): a research or Socratic answer the judges scored just short still raises the share of its questions its score earns, first ones first, never the ones called wrong; a score that earns none raises none; problems and facts that fall short are still not used; an answer that passes is used whole but for the wrong ones.
- `warp2/make/tests/test_retry_limits_learn_both_ways.py` - The tries a stage gets grow when a rung runs out of tries without a pass and shrink as passes come quickly — smoothly, from what happened. One first-try pass no longer locks the limit at one.
- `warp2/make/tests/test_review_research_is_queued_and_retried.py` - A question raised while a finding is reviewed is put on the work list like any other; and a finding that failed review, once looked up again, is reviewed again.
- `warp2/make/tests/test_scoring_reads_change_nothing.py` - BUILD_LOG 2491: the reads that only score the Eye (the judge's guesses, the practice answers, a try's held-out test) ask the book to change nothing (measure=True); a book with no `measure` is still read.
- `warp2/make/tests/test_step_trust.py` - Judges earn trust at each step (against the others, never themselves), which lifts them only half way; a judge that writes Python is read; and a research question make jobs wait on is lifted by how many wait.
- `warp2/make/tests/test_the_agents_ask_models_in_plain_json.py` - BUILD_LOG 2647. The three agents that asked a model to answer in dehydrated tags ask in plain words for plain JSON: no tag is in what the model is sent, a JSON answer is read, and an answer that still comes as tags is read too.
- `warp2/make/tests/test_the_judges_see_the_state_everywhere.py` - BUILD_LOG 1713: the judges are given the warp's state wherever the make side asks them (the agents' review, the whole-file evaluation, practice), as staging already did - so each judge's sight (BUILD_LOG 1708) and the Eye's own vote count there too.
- `warp2/make/tests/test_trust_is_read_where_it_is_written.py` - "Most trusted first" reads each judge's trust at the level it is being asked to judge — where trust is written — not at "*", which nothing writes (so the order was alphabetical).
