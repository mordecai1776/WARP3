# LoRA training, restarted: what the record says and the plan

Andrew, 2026-11-09 21:37: "we also need to look into setting up things like LoRAs, like there was there before ... we have all that text data and the knowledge graph. We need to use that to supercharge it ... Maybe into exotic forms of testing or learning. Maybe we could find something special."

## What the record says (state/training/round_ledger.jsonl, progress.jsonl)

- 47 LoRA rounds ended between September and 2026-10-18. None was promoted.
- The trained model scored at or below the base on the held-out jobs: 0.42 to 0.51 against 0.53 for qwen3-1.7b; 0.53 against 0.47 to 0.53 for qwen2.5-coder-1.5b.
- Each round: about 2,400 steps a pass, 3 passes, learning rate 2e-4, on 2,501 rows. Training loss fell to between 0.05 and 0.6. The model learned its rows and did not carry it over: overfitting.
- The held-out benchmark is 53 points. One point is 1.9 percentage points, and the noise of one unpaired score at that size is about 7 points. A round that was 2 points better or worse could not be told from chance, so rounds were being judged on noise.
- Training has been paused since 2026-10-20 (state/control/training_focus.json: pause_external_training true).
- The whole pipeline is still in the tree: runner, cycle, finetune, lora, candidate_check, held_out, round_ledger, learners, weigher.

## What the literature says (read 2026-11-09)

- Plain LoRA is the right tool. A 2026 comparison of LoRA, DoRA, VeRA, AdaLoRA and PiSSA found no variant beat plain LoRA on the target task; adapters on all linear layers beat adapters on a few; rank 8 to 32. (Which LoRA?, arXiv 2606.10428)
- Train on what the model does not know. GraphGen builds questions from a knowledge graph, measures the model's confidence on each fact (yes/no, with paraphrases and negations), and trains on the facts it is least sure of: the top 30% by that loss beat the bottom 30%, and under 5% of the data kept most of the gain. Three question kinds: one fact, a group of facts, and several hops. (arXiv 2505.20416)
- Keep what it already knows. Self-distillation fine-tuning has the model rewrite each target answer in its own words (kept only when the answer still checks), then trains on the rewrites: HumanEval 9.8 with plain fine-tuning, 15.2 with it. (arXiv 2402.13669)
- One adapter, carried for ever. SLAO keeps a single LoRA: each round starts its A matrix orthogonal to the last, and merges B by 1/sqrt(round). Constant memory; beat the per-task-adapter methods it was compared with. (arXiv 2512.23017)
- Judge with paired scores. Score base and adapter on the same jobs, take the per-job difference, and use the standard error of that difference; resample answers; use token chances where the answer is one token; work out how many jobs are needed before trusting a result. (Adding Error Bars to Evals, arXiv 2411.00640)
- Exotic, and within reach:
  - Test-time training: before a hard task, a short throwaway LoRA on the nearest solved examples. 50.5% to 57.8% on BBH, and up to 6x on ARC. (arXiv 2411.07279)
  - Metamorphic testing: rewrite a held-out job without changing its meaning (rename, reorder, loop form). A model that passes the original and fails the rewrite memorised it. Drops of 4 to 16 points were measured on a memorised benchmark. (arXiv 2604.21579)
- Exotic, not within reach yet: Text-to-LoRA and Doc-to-LoRA (a network that writes a LoRA from a task description or a document in one pass). They need hundreds of trained LoRAs to learn from. The tag adapters and round adapters the WARP keeps from now on are that training set, later. (arXiv 2506.06105, 2602.15902)

## The plan, in order

1. The judge first. Paired scoring of base against adapter on the same held-out jobs, several answers a job, token chances where the answer is one token; the difference with its standard error on every round's record; a round is promoted when the difference is above nought by more than its own measured error. The number of jobs needed is worked out from the differences already on record, and the held-out set is grown to it from the knowledge graph.
2. Stop the overfitting. A validation slice held out of every round; the loss on it read through the round; the adapter kept is the one where that loss was lowest, not the one after a set number of passes.
3. Data from the knowledge graph. For each fact: the model's own chance of "yes" on it and on its negation (the house gives token chances). Rounds are built from the facts it is least sure of, as one-fact, grouped and several-hop questions, in words and in the Eye's tags. Each target answer rewritten by the model itself and kept when it still checks.
4. One adapter per model, carried: orthogonal start, merged by 1/sqrt(round).
5. Metamorphic twins of the held-out jobs, scored beside the originals, so memorising shows.
6. Test-time training in the house: a throwaway adapter from the nearest proven examples before a task the model has failed.
7. Lift the pause in training_focus.json once 1 and 2 are in, so no more hours go to rounds that cannot be judged.

Sources: arXiv 2606.10428, 2505.20416, 2402.13669, 2512.23017, 2411.00640, 2411.07279, 2604.21579, 2506.06105, 2602.15902.
