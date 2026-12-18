# `warp2/train`

62 files of code (15,247 lines), 60 test files (7,866 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/train/__init__.py` (47 lines)

Package entrypoint for training, LoRA management, and practice generation.

- **Used by:** warp2/run.py, callers.
- **Uses:** warp2.train.*
- **User intention:** Everything trainable when proven examples exist.

### `warp2/train/adaptive_budget.py` (44 lines)

Evidence-based allocation for research and training rounds.

- **Used by:** warp2/train/ (adaptive budget allocation)
- **Uses:** stdlib only.
- **User intention:** Allocate compute and research by measured verified gain per unit time.

### `warp2/train/anderson_darling.py` (71 lines)

The Anderson-Darling test for a normal shape, with the mean and the spread taken from the values themselves (Stephens 1974, the form G-means uses). statistic() is A*2: how far the values' sorted spread is from a normal one, weighted toward the tails, with the small-sample correction A2 * (1 + 4/n - 25/n^2). looks_normal() says whether that is within the critical value at the significance G-means uses.

- **Used by:** warp2/train/g_means.py (whether a group, seen along the line its two halves lie on, is one normal-shaped group).
- **Uses:** torch (the GPU when the values are there); (stdlib) math.
- **User intention:** "I saw an advancement in something it was for k search or k means and the advancenced one had a g instead of a k see if you can find it and add that to where we can use it" - then "yep g means can we use that". This test is the part of G-means that decides, from the data alone, whether a group is one group or more.

### `warp2/train/answer_loss.py` (79 lines)

One training example as the pieces it is taught in, and the loss over them. The answer is what is learned; the prompt's tokens count only a little. An example longer than the room is split into pieces, each with the end of the prompt before it, instead of being cut off.

- **Used by:** warp2/train/finetune.py (LoRATrainer.train_epoch — what one example is taught as, and the loss it is taught with).
- **Uses:** warp2/settings.py (fraction); torch (only in `weighted_loss`).
- **User intention:** train on the verified answer; a failed answer that a "judge it" row shows in its prompt is never taught as something to copy. Found 2026-10-09 (check A9): the loss covered every token, prompt included, and every row was cut at 1024 tokens from the right, so long answers lost their endings. Research: Huerta-Enochian and Ko 2024, "Instruction Fine-Tuning: Does Prompt Loss Matter?" (arXiv 2401.13586) — a small non-zero prompt loss weight beat both 0 and 1 for short answers.

### `warp2/train/arm.py` (122 lines)

Whether a training round uses the weights that were worked out, or the same weights attached to the wrong examples. One is the treatment; the other is the placebo, and without it nobody can say the weighting did anything.

- **Used by:** warp2/train/runner.py (which arm this training round is in).
- **Uses:** warp2/settings.py, warp2.util (sha256_hex); stdlib random.
- **User intention:** Asked directly whether to build this with a control arm, he chose to. WHY IT IS WORTH THE COST. arXiv 2607.12962 is a preregistered, placebo-controlled evaluation of exactly this idea — learned error-conditioned self-repair on frozen 0.5-1.5B code models — and it found fine-tuning adapters on error examples was an EIGHT-EIGHT TIE with the baseline (p = 1.0), while a randomised derangement placebo did slightly better at ten unlocks.

### `warp2/train/attempt.py` (118 lines)

Run a piece of work against the worked examples a skill names, in a child that can be stopped, and say what happened to each one.

- **Used by:** warp2/train/bible.py, which is the only thing that reads the result and turns it into a verdict.
- **Uses:** warp2/record/children.py (run_watched — the one supervised child runner), warp2/settings.py; stdlib json, sys, tempfile.
- **User intention:** A skill bible "just like the code bible" — and the code bible decides by running a check. This is the running half. It states nothing; it reports.

### `warp2/train/bible.py` (556 lines)

The skill bible. One entry per skill: the line it is said in, the check that decides it, and one example it must accept and one it must refuse. Same shape as a gate clause, for the same reason.

- **Used by:** warp2/train/proving.py (standing), warp2/train/practice.py, warp2/run.py (`skills`), the suite.
- **Uses:** warp2/gate/clause.py and warp2/gate/checks.py and warp2/gate/contracts.py — the code bible, reused rather than copied; warp2/train/attempt.py (running the worked examples).
- **User intention:** "we need to set up a skill bible that is just like the code bible already in the kg", and "the old warp had one if it is not in the new it needs to be." A skill is measured by "a check that decides, like a clause".

### `warp2/train/block_analyzer.py` (496 lines)

Analyzes what each training block does: inspects code syntax trees, logic proof steps, modality payloads, and graded outputs, pulls out its operations, capabilities, and soundness, and derives composite quality ratings and calibrated training weights. A rating always starts from the weight the block had at its first rating (`rated_from`, kept in its signals), so reading a block again never compounds its weight.

- **Used by:** warp2/train/training_blocks.py (TrainingBlockIngestor), warp2/train/learned_weight.py (LearnedWeight), warp2/train/dataset.py (GroundTruthSynthesizer), warp2/wise_men/tests (the vote weight kept through rating).
- **Uses:** warp2/util.py (now_iso, sha256_hex); stdlib ast, dataclasses, json, re.
- **User intention:** "it should get what the training blocks are form a system that anilizes what each one does through a system that pulls that out and use that to rate and weight things for training. something like that should be in there"

### `warp2/train/block_pairs.py` (261 lines)

Teaches the Eye from the training blocks. Each domain is a part of the WARP's one Eye with two classes: what the block holds up as right, and what it holds up as wrong. Every block is taught once, in order, then the walk goes round again; the Eye as a whole sees every block too. Refined distribution sampling draws minimal, non-repetitive swaths balanced across types and levels, updating movement scores. KEPT AS IT GOES (2026-11-08, BUILD_LOG 1453): the Eye is saved after each domain is taught, when a save is due by its own measured cost (eye/save_pace.py), so a turn that is stopped part way keeps what it had already taught. A DOMAIN IS NOT STARTED ONCE THE TURN IS OVER (2026-11-10, BUILD_LOG 1500): the domains the turn did not reach are not marked as taught.

- **Used by:** warp2/work/side/shared.py (Shared.pairs), warp2/work/side/pairs.py, warp2/train/tests/test_block_pairs.py.
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (EyeBook — each domain is a part of the WARP's one Eye), projects/behemoth_eye/pairs/ fronts.py (flat_features, VECTOR), warp2/train/training_blocks.py (the blocks), warp2/train/refined_sampling.py (RefinedDistributionSampler), warp2/util.py (atomic_write_bytes); torch; (stdlib) json, pathlib.
- **User intention:** This replaces the Eye and Master co-training. "rip all the eye parts out ... replace it by positive and negative popup networks (one trained normally and one trained on the inverse.) For every task and one pair trained on everything." Then: "get the eye in place of the pop network in all places where the master is the entire eye and all the rest are just parts." Andrew, 2026-09-26: "We need to build out a system that refines the training down to what is useful for improvement.

### `warp2/train/block_sides.py` (197 lines)

ONE BLOCK AS THE EXAMPLES THE EYE LEARNS FROM — right and wrong, as tags. Measured 2026-10-29 (BUILD_LOG 931): the Eye's `blocks: <domain>` parts sat at a coin flip after 4,403 answer blocks, because (1) an answer block names its prompt and answer by their evidence DIGESTS, so the Eye was reading sha strings, never the words; (2) its negative side is empty, so the same features were taught as both "right" and "wrong"; and (3) the grade the judges and the gate gave (3,594 of them) never became the label. Now: a digest side is read back from the evidence store and the Eye reads the words; an empty side is no example; an answer block's side is RIGHT when its grade passed, WRONG when it failed, and nothing at all while it is ungraded — the truth decides the label.

- **Used by:** warp2/train/block_pairs.py (train_pairs — each domain's pair), projects/behemoth_eye/eye/warp_eye.py (sync_from_kg_blocks), warp2/train/tests/test_block_sides.py.
- **Uses:** projects/behemoth_eye/pairs/fronts.py (flat_features), warp2/record/evidence.py (the prompt and answer bytes, by digest), warp2/tags/dehydrated/text_tree.py (records_of - a side's words as a tag tree); (stdlib) re.
- **User intention:** "All of the things that have been done should be training. So there should be no lack of that."; "The entire point of the knowledge graph and saving everything is to have a massive corpus to sit there and train off of."

### `warp2/train/candidate_check.py` (319 lines)

Checks the model a training round actually made: the base weights with the new adapter attached, in a process of its own. Also checks the base alone, once per benchmark, so every round can say whether it got better than what it started from.

- **Used by:** warp2/work/loop.py (Loop.prove_model, when a training round hands it the adapter it just made), which warp2/train/runner.py (TrainingRunner.graduated) calls after every finished round; warp2/train/lost_rounds.py (a round the warp stopped in the middle of, finished from the card its check kept).
- **Uses:** warp2/train/paired.py (the round's model against what it would replace, job by job - BUILD_LOG 1488), warp2/train/evaluator.py (BenchmarkEvaluator — the same three jobs, the same worker prompt, the same gate), warp2/train/ held_out.py (HeldOutBench — the warp's own held-out work, two points a job), warp2/gate/guard.py (Gate), warp2/models/backends.py (direct_model), warp2/models/ still_here.py (beats while an answer is written), free_card.py (the card to itself), warp2/train/ finetune.py (LoRATrainer._find_model_path — where the base weights are), warp2/record/children.py (run_watched), warp2/util.py, warp2/train/outputs.py (every answer under check kept and graded); stdlib json, hashlib, sys, pathlib.
- **User intention:** "How is the training even able to fail." Measured that morning: 26 training rounds, not one kept. The check after each round asked the fleet for "qwen3-1.7b", which no roster entry is called, so every round scored 0 of 3 with "no model named". A later alias pointed it at Ollama's qwen3:1.7b — the untrained model — so no round could ever be judged on what it had learned. 2026-09-25: "change it make it right".

### `warp2/train/centroid_cluster_training.py` (755 lines)

Centroid-based subgroup clustering and expansion training system: When reading achieves 100% certainty, switches from "little data out" to "big data in". Derives the true common group center (not assuming the 100% exemplar is the center), maps distances of all items, gates data labeled wrong, splits into main vs hidden concept subgroups, applies the first training's weighting system, and iteratively trains until all data reaches 100% fit.

- **Used by:** warp2/train/runner.py, warp2/train/dataset_curator.py, warp2/work/side/images.py, continuous loop.
- **Uses:** warp2/train/concept_space.py, warp2/ask/reference.py, warp2/train/training_blocks.py, warp2/util.py, warp2/train/g_means.py (the outliers grouped; as many groups as they hold).
- **User intention:** "When any training hits 100% certiny when reading something it should switch from a little data out to a big data in style. That one that is 100 is not the center of the main common group of that thing that it has encountered. By using the certiny of everyother thing in that label token or whatever it can use for it it should be able to map out how far everything is away from that center of that common label.

### `warp2/train/closeness.py` (61 lines)

How close each training step is to what needs to run first. Ring 1 is the stage being built (the true image); ring 2 the Eye's lessons on the dehydrated form (first in it, 2026-12-03) and what feeds the stage (pictures, their concepts, their datasets, image feedback, centering); ring 3 the rest of the Eye (its own pairs, depth, what it made, its tasks); ring 4 the models and the graph (chat, the wise men, graph play, datasets, the fleet); ring 5 the farthest (code, logic, maths, games). Training goes closest first: of the steps due, the closest ring runs before the farther ones, and within a ring the one that waited longest. A step that is not training keeps its usual place (ring 0).

- **Used by:** warp2/work/side/turns.py (which training step goes next), warp2/train/tests/test_closeness.py.
- **Uses:** nothing.
- **User intention:** "What about all of the training it should be doing"; "it should train the closest thing to what needs to be run first". BUILD_LOG 900.

### `warp2/train/code_front.py` (116 lines)

THE GATE'S RULES AS A FRONT FOR CODE. The gate's obligations (warp2/gate/checks.py) in one order, the simplest first — what a model must be able to do before anything else: answer at all, parse, carry the header, leave no placeholders, give bodies, import cleanly, use what it declares, say what it is for, change the right thing, prove it. A refusal's complaint lines are read back to the rule they belong to (`rule_of`), so what a model keeps failing can be measured per rule (rule_scores.py) and the simplest failing thing comes first. User intention (Andrew, 2026-10-29, choosing a hybrid of "a failed attempt closes the unit as learned from" and "the gate's rules become the front for code training the way the error kinds are for the Eye — simplest first"): "Maybe we can do A and B, or some sort of hybrid of the two."

- **Used by:** warp2/train/rule_scores.py, warp2/work/truth.py (what a refused attempt failed), warp2/work/reopen.py (the order learned units come back), warp2/train/tests/test_code_front.py.
- **Uses:** warp2/train/front.py; (stdlib) nothing else.

### `warp2/train/competence.py` (106 lines)

How much of what it is asked to do it actually manages, and from that how much of the machine's time training should have.

- **Used by:** warp2/work/loop.py (how much of the machine's time training gets).
- **Uses:** warp2/train/mistakes.py (the running tally at the door), warp2/settings.py.
- **User intention:** "Most of what it does should be training until it becomes more competent." And, asked how big the share should be: "it should be a training amount that is connected to how much it is able to do when it is asked to do somthing. So it will be a lot at first and then go down as it makes less mistakes." So the share is not a setting and not a schedule. It is one minus how well it is doing, between a ceiling and a floor.

### `warp2/train/concept_space.py` (525 lines)

Empirical concept space mapping and minimal training block reduction: takes a single saved state of a learner, trains each candidate item multiple times and in combinations from that baseline, maps the resulting concept space shifts and accuracy improvements, weights the training block by measured impact, and cuts the block down to the least needed.

- **Used by:** warp2/train/training_blocks.py, warp2/train/block_pairs.py, warp2/train/block_analyzer.py.
- **Uses:** warp2/util.py (now_iso, sha256_hex); numpy (the pair table); stdlib base64, copy, dataclasses, json, math.
- **User intention:** "it should be done from training results it is to map out the concept space the training is doing and the concept space that the a model improves by through looking at the results of traing each thing several time and then with others in combinations from a single saved stated for each to map out what they will do to said model to weight the training block and find out what things make the most to improve it. Its sould use all of that to make the training blocks.

### `warp2/train/cycle.py` (334 lines)

The round governor. Three questions, asked before a round is paid for: is there anything new in the corpus, has this corpus already had its rounds, and does this round start from the base model or from the adapter the last round proved.

- **Used by:** warp2/train/runner.py (whether this round has anything to learn, and what it starts from), warp2/work/loop.py (so a skipped round frees the time instead of spending it), warp2/train/ lost_rounds.py (carry_on, for a round finished after a stop).
- **Uses:** the store, warp2/settings.py, warp2/util.py.
- **User intention:** "we need to get this cycle continual." WHAT WAS ACTUALLY WRONG. The 2026-09-12 run trained five times and got 1.1976, 1.1949, 1.1910, 1.1914, 1.1964 — five rounds, no movement, 153 of 170 minutes. That is not a training failure. Each round loaded the same base, over the same verified corpus, for the same three epochs. The same sum came out because the same sum went in.

### `warp2/train/dataset.py` (254 lines)

Candidate dataset extraction from projects/ and warp2/. Parsing does not establish verification; source candidates remain explicitly unverified.

- **Used by:** warp2/run.py (train dataset), warp2/train/runner.py, callers.
- **Uses:** warp2.train.skills (prepare_skill_dataset), warp2.util, warp2/train/part_examples.py (the proven code, part by part), warp2/make/training_rows.py (what the make cycle did to make a proven file), warp2/tags/dehydrate.py (every row in dehydrated tags), warp2/train/tag_skill.py (reading and writing tags, as a skill), warp2/tags/grounding.py (each row weighted by how it is known).
- **User intention:** "Train models on verified ground truth to master the task."

### `warp2/train/dataset_curator.py` (570 lines)

Autonomous dataset search, quality curation ("keep the best"), and dynamic dataset generation for local models and the Eye. Searches web media (images, video frames) and code patterns, scores quality, discards noise, and packages standardized train/test splits.

- **Used by:** continuous loop, training runner, autonomous dataset discovery.
- **Uses:** warp2.train.skills (prepare_skill_dataset), warp2.util, PIL, projects.behemoth_eye.eye.turn_clock (the readers look while the turn lasts). warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c); warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "build a system to look for new datasets and keep the best of them and create new ones when needed from internet search of things like videos or images."

### `warp2/train/discovery.py` (455 lines)

Autonomous Skill Discovery Engine — continuously identifies new skills and capabilities from research concepts, proven cookbook code idioms, and task failure remediation patterns, registering them directly into the Skill Bible and Knowledge Graph.

- **Used by:** warp2/work/loop.py (during quiet passes or after research/cooking), warp2/run.py (`skills discover`).
- **Uses:** warp2/train/bible.py, warp2/store/store.py, warp2/util.py.
- **User intention:** "it should be training on and looking for new skills the same way it should be always be doing that for code that part should always be trying to expand its abalities"

### `warp2/train/evaluator.py` (228 lines)

Benchmark and evaluation suite for local models. Measures syntax validity, Quality Gate compliance, behavioral assertion presence, and side-effect freedom across standard benchmark tasks.

- **Used by:** warp2/run.py (train eval), warp2/train/runner.py, callers.
- **Uses:** warp2.models.fleet, warp2.gate.guard (Gate), warp2.gate.contracts, warp2.util, warp2/train/outputs.py (through the fleet's `outputs` — each benchmark answer kept with its grade).
- **User intention:** "If they are going in circles we need to make a training and test system to get the models to where they should be for a task."

### `warp2/train/example_features.py` (112 lines)

Turns one verified example into the item the trained weigher reads: how builds in its folder have gone, which kind of problem its file was last refused for, whether that is one of this model's own flaws, how often it has been taught, and how old it is.

- **Used by:** warp2/train/learned_weight.py (what the trained weigher is shown about one verified training example).
- **Uses:** warp2/train/mistakes.py (the refusal tally), warp2/store/problem_web.py (which kind of problem a refusal is), warp2/train/training_blocks.py (every build the gate judged), warp2/models/model_customizer.py (the model's own flaws).
- **User intention:** "This should be done by a model that is trained for the task and takes in how the current part is doing and how others have done on similar task." Andrew, 2026-09-18: feed the training blocks and the model's flaws into the trained weigher. The training TEXT stays verified code only.

### `warp2/train/finetune.py` (613 lines)

PyTorch LoRA fine-tuning runner for local models. Trains parameter-efficient adapter layers on local models using supervised ground-truth datasets.

- **Used by:** warp2/run.py (train finetune), warp2/train/runner.py, callers.
- **Uses:** warp2.train.lora, warp2.util, warp2/tags/dehydrate.py (hydrate_text), warp2/house/held_small/{door,text_base}.py (the model filled from its small form), warp2/train/teach_order.py (every row, ordered by weight), warp2/train/answer_loss.py (chat_parts — prompt and answer apart), warp2/train/teach_example.py (one example, answer-weighted, in pieces), warp2/train/validation.py (rows held back, read as the round goes; the best adapter kept and the round ended when they stop improving - BUILD_LOG 1488).
- **User intention:** "Get the models to where they should be for a task." 2026-11-09 21:46 (BUILD_LOG 1488): "let's get all that in there" - a round is read on rows held back from it, keeps its best adapter, and ends when they stop improving.

### `warp2/train/focus.py` (66 lines)

reversible, live-read human training focus; no model deletion.

- **Used by:** train/runner.py, work/side/step.py, Eye image integration.
- **Uses:** stdlib json/pathlib.
- **User intention:** pause small/specialist training; Eye images first.

### `warp2/train/front.py` (67 lines)

THE FRONT. One order of things to learn, the most basic first. A thing's weight is how near the front it is: (N - position) / N, so the first thing weighs 1 and the last weighs 1/N. Nothing here is a set number — every weight comes from the order's own length. A name not in the order is not a thing to learn here and weighs 0. The training steps' front is the rings of closeness.py read out flat (the true image first, then what feeds it, then the rest of the Eye, then the models and the graph, then code, logic, maths and games). The true-image well's front is its kinds in the order light travels (eye/errors/lesson_well.py KINDS); it builds its own Front from them.

- **Used by:** warp2/train/worst_first.py; warp2/work/side/turns.py; warp2/work/side/true_image_choice.py; warp2/train/tests/test_worst_first.py.
- **Uses:** warp2/train/closeness.py (RINGS — the order of the training steps, front first); (stdlib) nothing else.
- **User intention:** "set up the trainer to train the most basic concepts first. The most basic concepts in the front of the header. That way it learns the most basic concepts and folds out from there, and actually is able to do the more complex concepts when it gets to it."

### `warp2/train/g_means.py` (139 lines)

G-means (Hamerly & Elkan 2003, "Learning the k in k-means"): grouping where HOW MANY groups there are comes from the items, not from a set number. Start with all the items as one group. Each round, try each group: cut it in two with 2-means, starting the two halves from the group's mean pushed both ways along its widest direction, and look at it along the line between the two halves' centres. If it looks like one normal-shaped group there (Anderson-Darling, anderson_darling.py) its centre stays, else the two halves' centres take its place. Then k-means runs over all the items and all the centres, as in the paper, so a cut that went through a group is mended by the next round (measured: without this, five clouds came back as seven groups, two of them cut).

- **Used by:** warp2/train/centroid_cluster_training.py (SubgroupSplitter._cluster_outliers).
- **Uses:** warp2/train/anderson_darling.py (is a group one normal-shaped group?), warp2/train/geometric_k_means.py (every k-means run: plain k-means' answer, skipping the items that cannot move); torch (the GPU when there is one); (stdlib) math.
- **User intention:** "I saw an advancement in something it was for k search or k means and the advancenced one had a g instead of a k see if you can find it and add that to where we can use it" - then "yep g means can we use that". Project rule (adaptive): no set limit where the design can make the limit unneeded - the outliers were joined down to a set 3 groups.

### `warp2/train/geometric_k_means.py` (146 lines)

Geometric-k-means (Gk-means; Sharma, Malec, Kurban, Kulekci, Dalkilic, arXiv 2508.06353, 2025; Machine Learning 115(2), 2026): k-means that gives the same answer as plain k-means (Lloyd) from the same start, but works out far fewer distances. As k-means goes on, fewer and fewer items change group; geometry says which ones cannot, and those are skipped. - An item no further from its own centre than half the distance from that centre to the nearest other centre cannot be nearer any other centre (the triangle rule) - it is "low expressive" and no distance to another centre is worked out for it.

- **Used by:** warp2/train/g_means.py (every k-means it runs: each group's 2-means cut, and the k-means over everything between rounds).
- **Uses:** torch (the GPU when the items are there).
- **User intention:** "add that to where we can use it and add the research for it to the kg" - then, of Gk-means: "And I want it in there the things we work with will get bigger".

### `warp2/train/held_out.py` (373 lines)

The warp's own benchmark: jobs made from work the gate accepted and a test proved, held out from training — each held-out test to write again, and one function of each held-out file to write again, spliced in and run by that file's test. Each job is scored twice — does the gate accept what the model wrote, and does the test it wrote actually run and pass against the real artifact. Two points a job, so a round can move by a small amount and still be seen to move.

- **Used by:** warp2/train/candidate_check.py (run_here — every model a training round is judged by goes through these jobs as well as the three fixed ones).
- **Uses:** the held-out split warp2/train/skills.py writes (state/datasets/<skill>/test.jsonl — one artifact in five, chosen by a hash of its path, so it is never trained on), warp2/gate/ guard.py (Gate), warp2/models/worker.py (Worker.files), warp2/train/outputs.py (each answer graded, every fault kept), warp2/record/children.py (run_watched), warp2/record/bytecode.py (honest_cache), warp2/gate/grandfather.py (judged by the rules the proven answer meets), warp2/train/part_examples.py (the code jobs), warp2/parts/part_check.py, warp2/work/patch.py, warp2/train/reasoning_jobs.py (logic and maths jobs, checked exactly — added 2026-10-08) (splice_function); stdlib hashlib, json, shutil, sys, tempfile, textwrap, pathlib.
- **User intention:** find "what methods caused improvement and not just what improved". Measured that morning: the fixed benchmark is three jobs, so every round scored 0, 1, 2 or 3 of 3, and the live and control rounds could not be told apart. Absolute Zero (arXiv 2505.03335) checks every task by running code; this does the same with the warp's own accepted work.

### `warp2/train/held_out_guard.py` (54 lines)

No held-out jobs, no round. Before any training, the held-out bench must have at least one job to judge the round by; otherwise the round could never be shown better than the base and would never be kept. When there are none, the reason is returned (the round is refused) and written to the store as `training:<skill> blocked_by`, so the window and the KG can show it. When there are jobs again, the mark is cleared.

- **Used by:** warp2/train/runner.py (run_training, right after the dataset split is written), warp2/train/tests/test_held_out_guard.py.
- **Uses:** warp2/train/held_out.py (jobs), the store it is given (current, assert_fact).
- **User intention:** "when fixing loose ends, build the prevention into the system so they cannot recur" (2026-09-18), applied to the empty held-out set that stopped self-improvement for 11 days.

### `warp2/train/learned_weight.py` (129 lines)

The trained weigher for code rounds. It is taught from every finished round, then says how much each verified example should count for this model. Its answer is multiplied into the existing weight. The weigher is kept between runs and taught only the lessons it has not had; when the record no longer begins with the lessons it had, it is rebuilt from all. It lives in the state folder's own Eye and is saved with it (BUILD_LOG 318), so "kept between runs" holds across restarts of the runner. Its readings are used only once they rank held-out lessons better than chance (warp2/train/ranks.py); until then every weight is left as it was.

- **Used by:** warp2/train/runner.py (one more reading on each example's weight, from a trained model).
- **Uses:** warp2/train/weigher.py (Weigher — the trained pair), warp2/train/example_features.py, warp2/train/round_ledger.py, warp2/train/ranks.py (whether its readings are used), warp2/train/training_blocks.py (the judged builds), warp2/models/model_customizer.py + analysis.py (the model's own flaws and how it is doing), warp2/store/problem_web.py.
- **User intention:** "THE WEIGHTING MUST BE A TRAINED MODEL" — take in all data of the same type, weighted for most effect, decided by a model trained for that task which reads how the current part is doing and how others did. Andrew, 2026-09-18: feed the blocks and the model's flaws into it; the training text stays verified code only.

### `warp2/train/learners.py` (99 lines)

The models that train. The default base (qwen3-1.7b) always does; any roster entry marked `"learner": true` does too, when its weights are on this machine. They take turns: each round goes to the learner that has waited longest and has not yet trained on exactly this corpus. Each learner other than the default keeps its own skill key (gate_compliance__<model>), so its rounds, carry and readiness never mix with another's; the held-out split is by artifact, so every learner is judged on the same held-out jobs.

- **Used by:** warp2/work/loop.py (_training_turn — which model this round trains), warp2/train/tests/test_learners.py, warp2/wise_men/judges.py (is_learner — the one rule for who is a learner).
- **Uses:** warp2/models/roster.py (read — entries marked "learner"), warp2/train/runner.py (DEFAULT_BASE), warp2/train/finetune.py (LoRATrainer._find_model_path — whether the weights are here), warp2/train/lora.py (_safe_name), the store it is given.
- **User intention:** "go ahead" on making one more model trainable, so 3 wise men and the training check have two learners to compare, with the rest as fixed legacy judges.

### `warp2/train/lora.py` (161 lines)

LoRA adapter management, checkpoint persistence, and trajectory management. Handles loading, saving, injecting adapters on frozen base parameters, and tracking checkpoint iterations.

- **Used by:** warp2/train/runner.py, warp2/train/__init__.py, callers.
- **Uses:** (stdlib) json, pathlib, re; warp2.util.
- **User intention:** LoRA adapters are equipped from disk by a single naming contract, so a trained skill actually loads. 2026-11-09 21:46 (BUILD_LOG 1488): a new adapter is put on every linear layer.

### `warp2/train/lost_rounds.py` (140 lines)

Finds a training round the warp stopped in the middle of, and what it left behind: the adapter it saved and the training loss it finished on. A round that left no adapter is written down as lost. A round that left one is handed back to the runner, which checks it and finishes it.

- **Used by:** warp2/train/runner.py (TrainingRunner.finish_lost, at the start of every training turn).
- **Uses:** warp2/train/round_ledger.py (RoundLedger — which starts never ended), stdlib json, datetime, pathlib.
- **User intention:** 2026-09-25: "then change it make it right and I will run it". 2026-09-12: "if it promotes something it should use it." Measured 2026-09-24: round 28 trained to loss 1.2488 at 17:01, its check scored 1 of 3 fixed jobs against 0 of 3 for where it started, and the warp stopped before the round was written down. Rounds 27 and 28 were each started three times; every restart threw away what the last made.

### `warp2/train/mistakes.py` (298 lines)

How often each thing has been refused, for what, and how much of the machine's recent work the door has been accepting. Counted where it happens; read cheaply anywhere.

- **Used by:** warp2/work/loop.py (writes one on every refused write, reads the worst before a training round), warp2/train/weights.py (what a mistake is worth in the corpus), warp2/train/competence.py.
- **Uses:** the store, warp2/settings.py, warp2.util (sha256_hex).
- **User intention:** "when a mistake is made it should be added to the training weighted to where it needs to be." A COUNTER, AND HERE IS WHY IT HAS TO BE ONE. Two records already held refusals and NEITHER could be counted. The fact lane holds the complaint text, and the store refuses to record a restatement of something already exactly true — the fact key covers subject, relation, attribute and value, so a file refused sixteen times for one identical complaint is ONE row there for ever.

### `warp2/train/original_form.py` (62 lines)

Records a base model's original weights before it is first trained, and checks after every round that they are still the same bytes.

- **Used by:** warp2/train/runner.py (before and after every training round).
- **Uses:** warp2/models/backup.py (ensure_original_backup, verify_original), warp2/train/finetune.py (LoRATrainer._find_model_path, the one place that says where a base model's weights are).
- **User intention:** "They should have a back up of their original form and that needs to work with the hydrated forms but that is it." Andrew, 2026-09-18, chose to wire it in. Training is LoRA only, so the base must never change; this is what proves it did not.

### `warp2/train/outputs.py` (270 lines)

The record of everything every model does. Each answer is kept the moment it is given — who gave it, for what, the prompt and the answer — and graded later by whatever judged it: the gate (passed or not, and every fault it named), the judges (a score from every other model, weighted by each one's competence at that kind of work), or a check. Nothing is left out for being a failure; how much and in what way it failed is the part kept most carefully. Each kept answer also carries "repeats": how much of it says again what it already said (a loop).

- **Used by:** warp2/models/fleet.py (Fleet.ask — every answer any model gives is kept here), warp2/train/candidate_check.py (SingleModel.ask — the trained model under check), warp2/work/loop.py (the gate's verdict on a write grades what the model wrote for it), warp2/make/judges.py (the judges' competence-weighted score grades the answer they judged), warp2/train/evaluator.py and warp2/train/held_out.py (a check's verdict grades each answer), warp2/train/ outputs_web.py (puts it all into the training web), warp2/train/outputs_backfill.py (what was kept before this).
- **Uses:** warp2/record/evidence.py (the prompt and answer bytes, kept once by digest), warp2/store/store.py (store_home — where the evidence lives), warp2/util.py; stdlib hashlib, json, pathlib.
- **User intention:** "Everything every model does should be kept as training the fails can be just as important as the pass.

### `warp2/train/outputs_backfill.py` (89 lines)

What was kept before the record of everything existed, taken into it: every write the gate judged — refused or accepted — with the code that was written and every fault the gate named, from the journals. Which model wrote them was never recorded, so they are kept as "unknown". Done once; a marker says so.

- **Used by:** warp2/work/side/keep_outputs.py (KeepOutputsStep — once, the first time it runs).
- **Uses:** warp2/train/outputs.py (the record of everything), the journals under state/journals/; stdlib json, pathlib.
- **User intention:** "Nothing should ever be just gone from after creation." Measured that night: 339 refused writes were in the journals with their code and faults, used by nothing.

### `warp2/train/outputs_rows.py` (155 lines)

Every graded answer as a training example. One that was accepted teaches its answer to its ask, weighted by how good the other models judged it. One that was not accepted is NEVER taught as an answer to copy: it teaches judging it — the ask and the answer in, how good it was and every fault out — weighted by how far it fell short. An answer no one has graded yet stays in the record and the web, and is not trained on until something says how it did.

- **Used by:** warp2/train/runner.py (TrainingRunner.run_training — every graded answer joins the round's examples), warp2/refine/ sources.py (Sources.outputs — the same rows, so the refinery weighs them and thins the ones that teach least), warp2/work/side/eye_from_models.py (one_turn — light rows, read whole only when taught; BUILD_LOG 2892).
- **Uses:** warp2/train/outputs.py (the record of every answer and grade, and the evidence its bytes are in).
- **User intention:** "Everything every model does should be kept as training the fails can be just as important as the pass. How much did it fail and in what way all of that should be looked at when breaking down training." And his rule since 2026-09-11: "the mistake sets the weight and is never the lesson" — the old WARP trained on rows 82% failing and its models diverged.

### `warp2/train/outputs_web.py` (168 lines)

Every answer in the record goes into the training web in the KG as a training block, and every grade it is given afterwards goes onto that block as facts: passed or not, its score, how many faults and which, and what graded it. Read from where the last turn stopped, so each line is taken in once, in batches — the KG is written as the record grows, not once per model call.

- **Used by:** warp2/work/side/keep_outputs.py (KeepOutputsStep — a turn at a time, beside the other side steps).
- **Uses:** warp2/train/outputs.py (the record of every answer and grade), warp2/train/training_blocks.py (TrainingBlock, the training web in the KG, infer_modality_from_domain), warp2/store/action/ answers.py (each graded answer as an outcome in the action web), the store; stdlib json, pathlib.
- **User intention:** "everything the warp dose should go to the kg in one web or another for training or example or other use."

### `warp2/train/paired.py` (75 lines)

TWO MODELS JUDGED ON THE SAME JOBS, JOB BY JOB. Each job on a scorecard has a score (a point for the gate, a point for its test passing). The per-job differences between two cards are taken over the jobs both did; their mean is how much better the new model is, and the standard error of that mean is how far chance alone moves it. A round has shown it is better only when the mean is above nought by more than its own standard error. Measured 2026-11-09 on the record: 47 rounds were each judged by two whole-benchmark rates on 53 points, where one unpaired rate carries about 7 points of noise - rounds 2 points apart were being told apart by chance. (Adding Error Bars to Evals, arXiv 2411.00640: paired differences on the same questions.) How many jobs it would take to see a difference of a given size is said too (jobs_needed), from the spread already measured.

- **Used by:** warp2/train/candidate_check.py (a round's model set against what it would replace, job by job), warp2/train/runner.py (graduated: the promotion reads it).
- **Uses:** stdlib math.
- **User intention:** "we ought to be able to do it pretty well ... Maybe into exotic forms of testing or learning." 21:46: "Yeah, let's get all that in there." (BUILD_LOG 1488.)

### `warp2/train/part_examples.py` (134 lines)

Training examples made from CODE a test has proven, one per part: asked the way the worker asks for one part of a file — its place, what it is for, its connections, its first line — and answered with that part.

- **Used by:** warp2/train/dataset.py (GroundTruthSynthesizer._verified_examples — every proven artifact gives its parts as examples beside the test that proves it).
- **Uses:** warp2/parts/atoms.py (atoms — the file's parts and their places), warp2/parts/web.py (PartWeb — what each part connects to), warp2/gate/contracts.py (contract_for — the build rules a part can meet, in the lines the worker is shown); stdlib ast, textwrap.
- **User intention:** the models were trained only to write tests, never code — "that is wrong". Measured that day: 55 proven examples, all 55 test files; the 55 files of code they prove were never trained on, while most refused work is code. Broken to its smallest parts because "we have to start with the smallest parts of everything".

### `warp2/train/projects.py` (125 lines)

Failure-driven practice project generator and ground-truth specification validator. When needed tasks fail, generates structured practice projects to train models toward verifiable mastery.

- **Used by:** warp2/train/runner.py, warp2/work/loop.py, callers.
- **Uses:** (stdlib) hashlib, json, pathlib; warp2.util.
- **User intention:** When models fail on a needed task, the system creates targeted practice projects to train and repeat until mastery is achieved.

### `warp2/train/proving.py` (353 lines)

A learner's standing at a skill, and a skill's own standing, kept as facts in the store rather than in a file beside it.

- **Used by:** warp2/run.py (`skills`), warp2/train/practice.py, the loop when it wants to know what a worker is allowed to be given.
- **Uses:** warp2/train/bible.py, warp2/store/store.py, warp2/settings.py, warp2/util.py.
- **User intention:** "Curriculum = ability scale from 0." A model repeats a task until it is mastered, and what it is allowed to do next is decided by that and by nothing else.

### `warp2/train/ranks.py` (54 lines)

Whether a model's readings rank outcomes better than chance, from readings taken BEFORE each outcome was learned (so every one is held out). The measure is the rank score (AUC: the chance that a worthwhile case is read higher than a worthless one; 0.5 is chance) and its standard error (Hanley and McNeil, 1982). It beats chance when the score is above 0.5 by more than two standard errors — no set count of cases.

- **Used by:** warp2/train/learned_weight.py (whether the code weigher's readings are used at all).
- **Uses:** (stdlib) math.
- **User intention:** take the code weigher out of the weighting until it can do the job ("Code weigher decision"), and "we need to make sure that everything does steady improvements".

### `warp2/train/reasoning_jobs.py` (233 lines)

Logic and maths jobs for the training check, each checked exactly. A job asks for one small function (gcd, a prime test, a SAT solver, forward chaining ...). The answer is written to answer.py in a folder of its own and run against a fixed set of known results in a child process. Two points a job, like the others: one when the file loads and has the function, one when every known result comes out right. Known results never move, so a round that gets better at reasoning shows it here.

- **Used by:** warp2/train/held_out.py (HeldOutBench.run adds these jobs; jobs_print names them), warp2/train/tests/test_reasoning_jobs.py.
- **Uses:** warp2/record/children.py (run_watched — the written code runs in a child of its own), warp2/record/bytecode.py (honest_cache); stdlib json, os, sys, tempfile, textwrap, pathlib.
- **User intention:** "the training in logic math and known results will dig it out of them and not allow it to be too wrong for too long" — and "the rest seem fine go ahead", on adding logic and maths jobs to the check so it has more points to see small gains with.

### `warp2/train/refined_sampling.py` (412 lines)

Refined training history, movement scoring, repetitive data detection, and stratified distribution sampling across training types and levels.

- **Used by:** warp2/train/block_pairs.py, warp2/train/training_blocks.py.
- **Uses:** warp2/util.py (now_iso, sha256_hex); stdlib dataclasses, json, math, random.
- **User intention:** "We need to build out a system that refines the training down to what is useful for improvement. This should take the current estamate of improvement and the training data should get a tag that is updated that has the history of training that can be used to give a score of sorts of how much the data moves things and what it moves.

### `warp2/train/repair.py` (127 lines)

Train on the mistake, do the task again, and count. At the cap, the model changes and the count starts over for the new one.

- **Used by:** warp2/work/loop.py (whether to train on a refusal and try the same unit again, and when to stop and hand it to another model), warp2/models/worker.py (which model not to use again).
- **Uses:** the store, warp2/settings.py.
- **User intention:** "when a mistake is made it should be added to the training weighted to where it needs to be and then that training should be done and then the task should be done again and that should repeat until a set amount of times has been met and it changes models or it makes something useable." THE CAP IS THREE, AND IT IS NOT ARBITRARY.

### `warp2/train/round_ledger.py` (161 lines)

For every training round: what each example looked like to the weigher, the weight it was given, which arm the round was in, and later whether the round graduated the model. The weigher is taught from this.

- **Used by:** warp2/train/runner.py (writes each round and its outcome), warp2/train/learned_weight.py (reads them back to teach), warp2/train/lost_rounds.py (finds rounds that started and never ended, and writes how each was finished).
- **Uses:** warp2/util.py; stdlib json.
- **User intention:** "it would have been trained on all of the times that anything has tried to create an image and what it scored" — the same, for code rounds. Kept as a file under state/, not as store facts: dozens of example rows a round at about 51 ms per store append would be seconds of writing for a record only the weigher reads. 2026-09-25: "change it make it right". A round the warp stopped in the middle of is found again and finished, or written down as lost.

### `warp2/train/rule_scores.py` (91 lines)

HOW GOOD EACH MODEL IS AT EACH OF THE GATE'S RULES, read from the record of its writes. A write the gate took is 0 error on every rule; a write it refused is 1 on each rule its complaint named and 0 on the rest (the gate names every rule a write breaks). Smoothed the record's way, in order. From that: a model's level on a set of rules (1 - its mean error), the best level any model has on them, and each model's worst rule by worst times front (what it should practise first).

- **Used by:** warp2/work/truth.py (the level a unit is set down at), warp2/work/reopen.py (has any model risen past it), warp2/train/tests/test_code_front.py.
- **Uses:** warp2/train/outputs.py (the gate's grade of every write a model made: passed, and the faults named), warp2/train/code_front.py, warp2/work/side/progress.py (smoothed).
- **User intention:** the hybrid — a unit set down as learned from comes back "only when a model's score on that kind rises", and the gate's rules are the front for code, simplest first.

### `warp2/train/runner.py` (886 lines)

Gated training runner. Training execution is strictly gated behind the Harvest readiness verdict (proven positive share, sample counts, train/serve length alignment). Execution refuses until skill dataset bytes are bound to that evidence. Plans are readiness reports, not proof of training.

- **Used by:** warp2/run.py (train commands), warp2/train/__init__.py, callers.
- **Uses:** warp2.models.harvest (Harvest), warp2.util, warp2/models/free_card.py (Ollama puts its models down before a round), warp2/train/original_form.py (base weights kept and checked), warp2/refine/ (block.py — what a proven refinement kept, removed and weighed; recipe.py — each run weighted by the runs before; combine.py — other skills' rows from an accepted combination), warp2/train/candidate_check.py (tasks_print, measured), warp2/train/paired.py (through the check: job by job - BUILD_LOG 1488), warp2/train/lost_rounds.py (a round the warp stopped in, finished), warp2/train/outputs_rows.py (every graded answer as an example), warp2/train/held_out_guard.py (no held-out jobs, no round).
- **User intention:** "Are all of the models training?" — report missing evidence honestly; never substitute simulated losses or placeholder weights for training. 2026-11-09 21:46 (BUILD_LOG 1488): "let's get all that in there" - a round is promoted on its job-by-job gain over what it replaces, when that gain is clear of its own error. 2026-11-09 22:49 (BUILD_LOG 1490): a round that is working is not ended by the clock.

### `warp2/train/scratch_state.py` (29 lines)

A throwaway state folder for work that was given no state folder. It lives outside the tree, one per process, and is never the real state.

- **Used by:** warp2/train/centroid_cluster_training.py, projects/master/until.py, projects/behemoth_eye/eye/warp_eye.py.
- **Uses:** tempfile, pathlib.
- **User intention:** "when fixing loose ends, build the prevention into the system so they cannot recur" — a part with no state folder wrote into WARP3/state through a bare "state" path.

### `warp2/train/skills.py` (123 lines)

Specialized training dataset preparation for net-token skills and proven cookbook idiom skills.

- **Used by:** warp2/train/runner.py, warp2/train/__init__.py, callers.
- **Uses:** (stdlib) json, pathlib; warp2.util.
- **User intention:** "Specialists are trained to work all in dehydrated tags, one task each, starting with net_tokens."

### `warp2/train/speaking.py` (76 lines)

A training child that is busy with long work that prints nothing says so, once in a while, on its own output, so the parent's silence bound (warp2/record/children.py run_watched, quiet_seconds) reads it as alive.

- **Used by:** warp2/train/finetune.py (around the cluster expansion inside a training round).
- **Uses:** warp2/settings.py; stdlib threading, time.
- **User intention:** "we should take away the deadlines and have it more reactive ... and have a master deadline way after that that will take care of when it runs off the rails or freezes." Found 2026-10-17 (BUILD_LOG 305): round 39, the first training round in eight days, taught 5161 steps, hit a loss under 0.05, started the cluster expansion over 6382 rows (it prints nothing) and was killed 300 s later as "silent". Real work was read as a freeze. The master deadline still bounds it.

### `warp2/train/synthetic_inflator.py` (797 lines)

Synthetic Data Inflation Engine operating over the Knowledge Graph Training Web across all modalities (visual, video, spatial 3D, audio, action, code, logic, text, graph, and multimodal). Generates targeted synthetic contrastive training blocks to inflate sparse positive footprints or reinforce negative boundary counter-examples, preventing representation collapse and establishing exact decision surfaces.

- **Used by:** warp2/run.py, warp2/models/model_customizer.py, warp2/train/dataset.py, warp2/ui/snapshot.py.
- **Uses:** warp2/train/training_blocks.py, warp2/util.py, warp2/models/analysis.py.
- **User intention:** "we need to make the training block a web in the kg as well so we can use synthetic data when needed to inflate out positive or negative results to be trained against." "This should include data of all modalities."

### `warp2/train/tag_skill.py` (79 lines)

Reading and writing dehydrated tags, taught as a skill of its own: real facts from the KG, each as two rows — say it as a tag, and say what a tag means. Every row is checked by code before it is kept (the tag read back must be the same fact), so it is as proven as any other row.

- **Used by:** nothing now (BUILD_LOG 2649). warp2/train/dataset.py added these rows to every dataset until Andrew, 2026-12-04 18:51: the dehydrated form is for the Eye; language models get it hydrated and are not taught the tag form. Kept, not deleted.
- **Uses:** warp2/tags/dehydrate.py, warp2/tags/grounding.py (rows weighted by how the fact is known), the store (live facts, read only).
- **User intention:** "All of the models should be trained to work through dehydrated tags".

### `warp2/train/teach_example.py` (44 lines)

Teaches one example: each of its pieces is run forward, its answer- weighted loss scaled by the example's own weight, and the gradient added. Returns the example's plain (unweighted) loss, for the report.

- **Used by:** warp2/train/finetune.py (LoRATrainer.train_epoch — one example taught, as many pieces as it takes).
- **Uses:** warp2/train/answer_loss.py (pieces, weighted_loss); torch.
- **User intention:** everything known is taught, each thing at its own weight; a long answer is taught whole, in pieces (checks A2, A9, 2026-10-09).

### `warp2/train/teach_order.py` (46 lines)

Every example, every epoch, in an order drawn by weight: heavier examples tend to come earlier, every example comes once, and the same seed gives the same order. (Weighted random order: each example's key is u^(1/w), largest first — Efraimidis and Spirakis' weighted sampling without replacement.)

- **Used by:** warp2/train/finetune.py (LoRATrainer.train_epoch — the order each epoch visits every example in).
- **Uses:** stdlib math, random.
- **User intention:** "the training should be everything that is known with the added mistake but each thing should have its own weighting." Found 2026-10-09 (check A2): the trainer only ever took the first 50 rows of a 2,594-row dataset, in file order; weights chose none of them.

### `warp2/train/training_blocks.py` (1,485 lines)

Unified weighted training blocks. Captures everything WARP does, researches, or looks at (visual, games, code, logic, fleet trials, project builds), weights them, and reduces them down into optimal positive and negative boundary combinations in the potential space.

- **Used by:** warp2/run.py, warp2/train/block_pairs.py, warp2/work/side/shared.py, warp2/ui/snapshot.py (the window), warp2/models/model_customizer.py, warp2/train/dataset.py.
- **Uses:** warp2/util.py, warp2/store/store.py, warp2/train/block_analyzer.py, warp2/train/concept_space.py, warp2/train/refined_sampling.py.
- **User intention:** "The first thing that needs to be fixed is that everything it does or researches or looks at needs to placed into weighted training blocks. That is then weighted and reduced down into the combination that works best for convaying the positive and negative boundries in the potential space. These are customized and talored to individual models.

### `warp2/train/validation.py` (111 lines)

A ROUND READ ON ROWS IT IS NOT TAUGHT. Measured 2026-11-09 on the record: every round ran 3 passes over 2,501 rows, its training loss fell to 0.05-0.6, and the held-out jobs got no better or got worse - the model learned its rows and nothing carried over. So: - a slice of the rows is held back from teaching - the square root of how many there are, chosen by a hash of each row's own words, so the same row is always on the same side; - the loss on that slice is read as the round goes (how often follows the save share: checking takes about that share of the round), and at the end of every pass; - the adapter is kept each time that loss is the lowest so far; the first time it rises above the lowest, the round ends there and the kept adapter is the round's. A round with too few rows to hold any back is taught as before.

- **Used by:** warp2/train/finetune.py (LoRATrainer.train_epoch: the round is read on rows it is not taught, and the best adapter kept).
- **Uses:** warp2/train/answer_loss.py (pieces, weighted_loss - the same pieces and loss an example is taught with), projects/behemoth_eye/eye/save_pace.py (save_share: the share of a round's time that checking may take); stdlib hashlib, math.
- **User intention:** "Yeah, let's get all that in there." (the plan: stop the overfitting; BUILD_LOG 1488.)

### `warp2/train/weigher.py` (520 lines)

A trained model that decides how much one piece of training data counts, from everything of the same type the machine has ever tried, how the part asking is doing, and how similar attempts have gone.

- **Used by:** warp2/ask/visual.py (what each reference is worth before it is trained on, checked against the memory floor before each reading; BUILD_LOG 302 — trained on), and anything else that has to decide how much one piece of training data should count; warp2/train/learned_weight.py (code training rounds; it passes its state folder, so the part is kept in the WARP's Eye on disk — BUILD_LOG 318); warp2/train/tests/test_weigher.py.
- **Uses:** projects/behemoth_eye/pairs/fronts.py (VECTOR); readings go to the Eye as tag-tokens; projects/behemoth_eye/eye/warp_eye.py (EyeBook — worth is a part of the WARP's one Eye); torch; (stdlib) math, pathlib, time. warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c); warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "The data should take in all data it can find that is of the same type weighted in such a way it gives the most affect. This should be done by a model that is trained for the task and takes in how the current part is doing and how others have done on similar task. For the creation of an image as an example it would have been trained on all of the times that anything has tried to create an image and what it scored and its form type and size.

### `warp2/train/weights.py` (305 lines)

What one training example is worth for one task, and why. Six readings — the mistake, the time, the task, how often this example has been taught already, (for one part of code) how often parts of its SHAPE are blamed, and what the dataset refinery measured its group to be worth — each bounded, multiplied, and then normalised so the average example still counts one.

- **Used by:** warp2/train/runner.py (what each example is worth before the dataset is written), warp2/train/arm.py (which shuffles them).
- **Uses:** warp2/train/mistakes.py, warp2/settings.py, warp2/parts/blame.py, warp2/train/outputs_rows.py (the `temp_weight` it gives), (how often each part's shape is blamed), warp2/parts/atoms.py; stdlib datetime, posixpath.
- **User intention:** "The training should be everything that is known with the added mistake but each thing should have its own weighting to where it prioritizes what is needed for that task based off of previous actions and results along with time factors along with anything else we can use to adjust each weighting." EVERYTHING THAT IS KNOWN, NOT JUST THE MISTAKE. The corpus stays the whole verified set; the mistake moves where the weight sits in it.

### `warp2/train/worst_first.py` (126 lines)

WORST TIMES FRONT. Of the things that could train now, the one that is worst at its job, weighted by how near the front it is, goes first: weight = error x front + waited / mean waited - error: 0 good, 1 as bad as it gets. A thing never measured is as bad as it gets (1): unproven is tried, never skipped. - front: Front.weight — the first thing 1, the last 1/N. - waited: seconds since it last trained, over the mean wait of the things measured here; a thing never trained waits ONE MEAN LONGER than the longest, so it wins its first turn and is measured from then on (BUILD_LOG 2508 - "as long as the longest" tied it with whatever had waited longest, and a step at the back of the front lost every such tie, so three steps never ran at all).

- **Used by:** warp2/work/side/turns.py (which training step runs); warp2/work/side/true_image_choice.py (which kind of error the well teaches); warp2/train/tests/test_worst_first.py.
- **Uses:** warp2/train/front.py; (stdlib) dataclasses, math.
- **User intention:** "It should constantly train everything, but you're constantly trying to train the thing that was worst in accordance with training the things that are closest to the front." / "we need to not block it from learning higher concepts just because it hasn't proven something. The fact that it hasn't proven something shouldn't be a barrier".

## Tests

- `warp2/train/tests/test_a_busy_training_child_is_not_silent.py` - 2026-10-17: training round 39 taught 5161 steps, then started the cluster expansion (which prints nothing) and was killed 300 s later as silent; the record kept only "training child: timed_out".
- `warp2/train/tests/test_a_round_is_judged_job_by_job_and_stops_when_it_stops_learning.py` - The judge: two scorecards are compared over the jobs both did; a gain clear of its own standard error is "better", a gain inside it is not, and the same total reached on different jobs is told apart from the same jobs.
- `warp2/train/tests/test_a_short_answer_is_still_taught.py` - A short correct answer reaches the training text; an empty one does not.
- `warp2/train/tests/test_all_modalities.py` - Unit tests verifying data of all modalities across the Training Blocks, Knowledge Graph Training Web, and Synthetic Data Inflation Engine.
- `warp2/train/tests/test_arm.py` - That a control round has the same weights as a live one and no example keeps its own, and that the same round always lands in the same arm.
- `warp2/train/tests/test_block_analyzer.py` - Tests that BlockAnalyzer extracts what each training block does, pulls out its operations and capabilities, and correctly rates and weights it for training.
- `warp2/train/tests/test_block_sides.py` - An answer block's digests become the words; an empty side is no example; the grade is the label; an ungraded answer block teaches nothing; a plain block keeps its right and wrong sides.
- `warp2/train/tests/test_block_teaching_stops_with_its_turn.py` - The block teaching does not start another domain once its turn is over, and a domain the turn did not reach is not marked as taught.
- `warp2/train/tests/test_blocks_are_read_from_the_end.py` - The blocks file is read from its end a block at a time: every line comes back, newest first, whole across block edges, the same lines a full read gave — and a reader that stops early never reads the rest.
- `warp2/train/tests/test_candidate_check.py` - The check after a training round judges the model the round made, keeps the base's score once per benchmark, and calls a round better only when it passed more jobs than what it started from.
- `warp2/train/tests/test_centroid_cluster_training.py` - Comprehensive unit tests for the centroid cluster expansion training system: - Mislabel gating for falsely labeled data - True common centroid derivation (not assuming the 100% exemplar is center) - Distance mapping across tokens/labels - Subgroup splitting into hidden concepts - Consistent weighting system with CONFIRMED_LIFT - Mode switching (little data out -> big data in upon 100% certainty) - Iterative convergence until all data fits at 100% - Dataset curation integration
- `warp2/train/tests/test_closeness.py` - Training closest to what needs to run first goes first (BUILD_LOG 900): the true image is closest, then what feeds it, then the rest of the Eye, then the models and the graph, then code, logic, maths and games; of the steps due, the side turns run the closest; the focus "closest_first" pauses nothing (only the steps the file names).
- `warp2/train/tests/test_code_front.py` - The hybrid Andrew chose (2026-10-29): the gate's rules are a front, simplest first; a complaint reads back to its rule; a model's level per rule comes from the gate's grades of its writes; a failed code attempt sets the unit down as learned (not open, not sunk); it comes back when a model's level on its rules rises, ranked front first; open units with a refusal behind them are set down at once.
- `warp2/train/tests/test_competence.py` - That training's share of the machine's time is one minus how much of its work the door is accepting.
- `warp2/train/tests/test_composite_skills.py` - Skills made out of skills: a composite is discovered from the ones already proven, declared in the bible, and joined to its parts in the store.
- `warp2/train/tests/test_concept_space.py` - Tests empirical concept space mapping from saved state, combinatorial synergy/interference detection, cutting training blocks down to the least needed, and reducing all new data before training happens.
- `warp2/train/tests/test_cycle.py` - That a round only runs when something has actually moved, that one corpus gets a bounded number of rounds, and that only a benchmark-proved adapter is ever carried into the next round.
- `warp2/train/tests/test_dataset_curator.py` - Tests for autonomous dataset discovery, quality filtering, and creation.
- `warp2/train/tests/test_g_means_finds_how_many_groups_the_items_hold.py` - G-means finds the number of groups from the items: one normal-shaped cloud stays one group, two, three or five well-apart clouds come back as that many groups, each holding only its own cloud.
- `warp2/train/tests/test_geometric_k_means_gives_plain_k_means_answer_with_fewer_distances.py` - Gk-means ends with exactly the groups and centres plain k-means (every item against every centre, each round) ends with from the same start - in few and many places, few and many centres, clouds near and far, and with a centre that ends up holding nothing - while working out far fewer item-to-centre distances once the groups are apart; and the same start gives the same answer every time, on the GPU too.
- `warp2/train/tests/test_held_out.py` - The held-out jobs come from the held-out split in a fixed order, and a job earns one point for the gate and one for a written test that really runs and passes against the real artifact.
- `warp2/train/tests/test_held_out_guard.py` - A round with no held-out jobs is refused and the reason is written to the store; once there are jobs again, the round may go and the mark clears.
- `warp2/train/tests/test_honest_round_reports.py` - A training round's report says what happened: its gain is the checked pass rate over its bar, a failed round is a failure, and a round that taught nothing is not "completed".
- `warp2/train/tests/test_image_focus.py` - human pause stops external training before heavy work; images remain available.
- `warp2/train/tests/test_kg_training_blocks.py` - Tests that all training systems (BlockPairs, WarpEye, GroundTruthSynthesizer) pull weighted training blocks directly from the Knowledge Graph web and store.
- `warp2/train/tests/test_learned_weight.py` - The trained weigher on code rounds: neutral until a round has finished, taught only from the items a round leaned on, and it moves the weights once it has been taught.
- `warp2/train/tests/test_learners.py` - The default base and every roster entry marked a learner take turns, longest waiting first, each once per corpus; a learner without weights on the machine never gets a turn; the default keeps the skill's own name.
- `warp2/train/tests/test_logic_and_math_train.py` - A proven logic or maths block reaches the training text, with its proof as the response; an unproven one never does.
- `warp2/train/tests/test_lost_rounds.py` - A round the warp stopped in the middle of is found again: the one that saved an adapter is checked, written down as ended, and carried when it beat where training stood; every other unfinished start is written down as lost.
- `warp2/train/tests/test_measurement_blocks_do_not_train.py` - only a held-out check stays out of training; candidate checks, benchmark checks and fleet trials are things that have been done, so they train (BUILD_LOG 936; Codex 237's wider exclusion is in archive/2026-10-29_everything_done_trains/).
- `warp2/train/tests/test_mistakes.py` - That a refusal is counted where it happens, that the same refusal twice counts twice, and that the tally at the door forgets at a steady rate.
- `warp2/train/tests/test_original_form.py` - The base model's original form is recorded once, and a changed weight file is caught.
- `warp2/train/tests/test_outputs.py` - Nothing a model says is thrown away: every answer is kept as it is given, graded by the gate, the judges (weighted by competence) or a check with every fault, and taken into the training web in the KG once.
- `warp2/train/tests/test_outputs_measure_repeats.py` - Every answer kept in outputs.jsonl carries "repeats": the share of its lines and sentences that say again what was said before. A looping answer reads high, a clean one zero, a one-piece answer has no reading.
- `warp2/train/tests/test_part_examples.py` - The proven code held to being taught part by part: one example per function and method, asked in the worker's shape with its purpose and connections, answered with that part alone, carrying the same proof as the test, and never mistaken for a held-out job.
- `warp2/train/tests/test_practice_block_says_round.py` - A picture block says in plain words whether its round passed, and carries the readers' own evidence beside its weight (BUILD_LOG 837).
- `warp2/train/tests/test_ranks.py` - The rank score is 1 for a perfect ranking, 0.5 for none, counts ties a half, and "beats chance" needs more than two standard errors.
- `warp2/train/tests/test_readers_look_only_at_kept_pictures.py` - The readers are asked only about the pictures the curator keeps. The cut is by picture quality alone, so a reader's look past the cut was wasted time.
- `warp2/train/tests/test_readers_stop_when_the_turn_ends.py` - The readers look at kept pictures only while the step's turn lasts. When the turn ends, the picture being read is finished and kept; the pictures not reached are not kept (they are searched again next turn).
- `warp2/train/tests/test_reasoning_jobs.py` - Every logic and maths job can be passed (a right answer earns both points), a wrong answer loses the second point, no file loses both, and the jobs are part of the held-out bench and its print.
- `warp2/train/tests/test_refined_sampling.py` - Tests training refinement system: tracking block movement history, scoring displacement and saturation to flag repetitive data, classifying blocks into a 2D type and level matrix, and sampling minimal, tested swaths across all types and levels for stable, improving training.
- `warp2/train/tests/test_repair.py` - That a model gets a set number of train-and-try-again rounds on one unit, and then the work changes hands.
- `warp2/train/tests/test_skill_discovery.py` - Where a new skill comes from: a researched concept, a proven recipe, or a failure that keeps happening — each becomes a declared skill with a contract, and none is invented from nothing.
- `warp2/train/tests/test_skill_split.py` - The held-out split stays a split by artifact when some rows carry no artifact, so the held-out bench always has the proven tests it judges by.
- `warp2/train/tests/test_synthetic_inflator.py` - Unit tests verifying the Knowledge Graph Training Web and Synthetic Data Inflation Engine.
- `warp2/train/tests/test_the_skill_bible.py` - Runs every entry in the skill bible against the work it must accept and the work it must refuse, and checks the standing behaves.
- `warp2/train/tests/test_the_weigher_checks_memory_between_readings.py` - 2026-10-17 03:31-03:44 UTC: three picture children crashed natively (exit 3221225477), all while the weigher read references through the Eye — work the memory floor did not reach.
- `warp2/train/tests/test_the_weigher_is_kept_in_the_warps_eye.py` - The code weigher lives in the state folder's own Eye and asks it to save, so what it learned is there at the next round.
- `warp2/train/tests/test_train.py` - Verification suite for LoRA persistence, checkpoint manager rotations, practice project generation, skill datasets, and harvest gate enforcement.
- `warp2/train/tests/test_trainer_teaches_all.py` - The trainer teaches every row, by weight, the answer most of all, and a long answer whole in pieces rather than cut off.
- `warp2/train/tests/test_training_blocks.py` - Tests for warp2/train/training_blocks.py.
- `warp2/train/tests/test_training_data_honest.py` - Training data says what it is: an example's own weight reaches the trainer, a missing score is not a perfect one, answers to the checks are never trained on, and synthetic rows stand beside real ones without outweighing them.
- `warp2/train/tests/test_training_steps_past_are_named_apart.py` - Each error that TrainingRunner.run_training steps past is said by noted() under a place name, and that name is what lands on the step's journal entry.
- `warp2/train/tests/test_training_stopped_part_way_keeps_what_it_did.py` - Training that is stopped part way keeps what it had already done: the Eye is asked to save (paced by its own cost) after every domain of block teaching and every level of lessons, not once at the very end.
- `warp2/train/tests/test_universal_block.py` - Tests for warp2/models/model_customizer.py, warp2/train/block_pairs.py, warp2/train/training_blocks.py.
- `warp2/train/tests/test_unjudged_picture_is_not_called_unverified.py` - When no reader could look at a kept picture (judged False), the curator marks it "not_judged", the same word media.py, visual.py and picture_datasets.py use. "unverified" stays for a picture the readers DID look at and did not confirm.
- `warp2/train/tests/test_weigher.py` - That what a training item is worth comes out of a trained pair rather than an arithmetic formula, that it is shown everything the record holds about the item, and that it learns from every attempt of the same type.
- `warp2/train/tests/test_weighted_training.py` - That a weight survives the trip from the weighing to the trainer, and that what a round was — its arm, its loss, what it taught — is written down.
- `warp2/train/tests/test_weights.py` - That each training example is worth what the four readings say, and that the average example still counts one.
- `warp2/train/tests/test_worst_first.py` - The front weighs by place with no set numbers; worst times front picks the heaviest; never measured is as bad as it gets; waiting makes a thing heavier until it wins; nothing is gated.
