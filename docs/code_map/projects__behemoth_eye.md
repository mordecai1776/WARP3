# `projects/behemoth_eye`

334 files of code (57,163 lines), 428 test files (40,174 lines). Made by `bench/code_map.py` from each file's own header.

> BEHEMOTH_EYE.

## Code

### `projects/behemoth_eye/__init__.py` (16 lines)

BEHEMOTH_EYE: `pairs/` (the pop-network pairs standing in for the Eye in the WARP for now) and `eye/` (the Eye itself, being built out).

- **Used by:** Python's importer — makes `behemoth_eye` one package, so the Eye's parts (eye/) can reach the pairs (pairs/) by relative import however they are loaded, the test runner included.
- **Uses:** nothing.
- **User intention:** "Then we you and me will build out the fucking eye to a working state."

### `projects/behemoth_eye/eye/__init__.py` (43 lines)

The Eye, rebuilt from claude/eye_build_plan.md and eye_design_rules.md: modality heads, the ladder, adapters, the continual activation loop with concept and hidden pairs tagging smaller parts into the competitive prime space, the master pair, and the action system that mirrors it. Every network is a pair of pop networks.

- **Used by:** whatever uses the Eye (the WARP, when it is wired in); eye/tests.
- **Uses:** eye/eye.py, heads/.
- **User intention:** "build out the eye ... We will start with the modality heads." "ok I think we can get the main thing built." 2026-11-09 (BUILD_LOG 1480): "look for more things to make the warp run leaner". Measured that day: a part that only needs a small piece of the Eye (save_pace, asked for by the window's memory floor) loaded all of it and torch - 8 s and a few hundred MB, in every process that asked. The Eye's names are now loaded when first used, not when any part of the package is.

### `projects/behemoth_eye/eye/action_cycle.py` (231 lines)

One cascade on the action side, mirroring the concept side. Each cycle the action side's activation layer reads everything there is — the master's answer, the actions already taken, the action side's prime space — and activates action pairs. Each activated pair chooses; a choice other than rest is carried out (by its effect, when it has one), written into the action prime space, and kept as an action taken, with what it was taken on top of recorded as a dependency. A pair acts once per cascade pass. A pass ends when the layer no longer activates anything, or nothing it activated acted; then it is looked at again while the pass changed enough, guarded by temperature, and the actions the layer gives together go in the order learned to settle soonest (eye/loops.py, BUILD_LOG 891).

- **Used by:** eye/eye.py.
- **Uses:** eye/actions.py, eye/activation.py, eye/prime_space.py, eye/dependencies.py, eye/space.py, eye/master_order.py; torch.
- **User intention:** "all the things that were maped to the data with the vector space is then sent to the master pair and that leads out into the action system that works the same way with actions". "then that will be mirrored by the action system that will do things."

### `projects/behemoth_eye/eye/actions.py` (155 lines)

The action side's pairs, mirroring the concept side. An action pair is two separate pop networks choosing among its choices — plus "rest", doing nothing — from the master's answer and the actions already taken in this cascade. Whatever the Eye produces (a word, a number, a sound, a picture's pixels) is produced by action pairs. They are made when a need for one appears; each can carry the effect that carries it out. The Eye notices needs it keeps meeting from outside (needs.py); a person approves each new action (Eye.approve_need).

- **Used by:** eye/action_cycle.py, eye/eye.py, eye/keeping.py, eye/actions_kept.py. (BUILD_LOG 2279): besides actions made by need, the action side has HIDDEN networks (made by the Eye at a gap in the master's order) and SYNTHETIC ones (named, not yet defined) - each with its own activation node; they only work inside the Eye (no effect) until a need makes them an action.
- **Uses:** pairs/pop_pair.py, pairs/fronts.py, eye/space.py, eye/activation.py (REST); torch; (stdlib) dataclasses.
- **User intention:** "the production will be handled by a action pair. Which should be able to be created and trained by need." (2026-09-08) "that leads out into the action system that works the same way with actions".

### `projects/behemoth_eye/eye/actions_by_kind.py` (52 lines)

For each of the Eye's actions, by the kind of piece it was looking at (picture, text, sound ... - the piece's modality as the Eye saw it): how many pieces the WARP did NOT do the action on ("rest pieces"), and on how many of those the Eye still picked the action ("rest picks"); and how many it did do, with how many the Eye got right. So a rate per kind can be read off the face: "300 picks out of 400 picture pieces, 137 out of 787 others". answers.json keeps its whole counts unchanged; this is a second, separate file (answers_by_kind.json).

- **Used by:** eye/warp_eye.py (WarpEye.answer_with_actions counts each answer here; save_actions and the whole save write answers_by_kind.json beside answers.json), eye/tests/test_actions_are_counted_by_kind.py.
- **Uses:** eye/activation.py (REST).
- **User intention:** the two sides are counted apart. Muse 3938 (her suggestion, taken on its merits): "carry the count of rest pieces of each kind beside the picks of that kind ... Rate per kind, both numbers on the face."

### `projects/behemoth_eye/eye/actions_kept.py` (48 lines)

The Eye's actions (each action pair and its choices) and the action side's activation layer, kept in their own small file beside the Eye (actions_taught.pt), the way the depth pair is (depth_action.pt). A child that taught the actions writes this file at once, without the whole Eye's save (26-160 s); the whole save writes it too, right after eye.pt, so it is never older than the actions inside eye.pt. When the Eye opens, the file's actions are put over the ones read from eye.pt.

- **Used by:** eye/warp_eye.py (WarpEye.save_actions, _write_all, and the Eye's opening), eye/tests/test_actions_are_saved_alone.py.
- **Uses:** eye/actions.py (ActionPair), pairs/pop_pair.py (PopPair).
- **User intention:** "we need to get the action side fixed". Measured 2026-11-23: answers.json showed draw/depth did 0 after 1,070 answers; the depth child taught the actions, then its paced save was held back and never written. Muse 2200: "Save the actions' answers and pairs alone, the way the depth pair is."

### `projects/behemoth_eye/eye/activation.py` (476 lines)

The activation layer — an adaptive layer, not a concept pair. It takes in all the data there is at that point and activates the networks; it is trained to do only that. It is built from the same pop networks as everything else in the Eye (a normal one and an inverse one), answering with a share for every pair it can activate plus one for "rest" (none). A pair is activated when its share is at least an even share, it has not already fired in this cascade, and it is not "rest". When nothing is activated, the loop that asked has settled. The same layer is used in two places, as two instances: * after the heads — it takes the continual input and lets it settle into a conclusion, activating the concept side's pairs; * on the action side — it activates the action pairs. How continual input truly settles is still open: eye/NOTES.md, open §1.

- **Used by:** eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py (ActivationNodes, NodeStore), eye/keeping.py (NodeStore - kept beside eye.pt), eye/readings/use.py, eye/errors/error_activation.py.
- **Uses:** pairs/pop_pair.py, pairs/fronts.py; torch.
- **User intention:** "That is not a concept pair that is a fucking adaptive layer ... That layer just takes in all data at that point that is there and activates the networks and it is trained to only do that." (2026-09-08) "that loop should continue until that layer no longer activates".

### `projects/behemoth_eye/eye/adapters.py` (232 lines)

One adapter pair per side of every head (a modality's data, and its metadata), each reading what its looks see and where they are, and answering in the shared space. A new modality needs no code here: the first time its side is looked at, its adapter is made for its shape. What a look lands on is a fixed map that keeps how different looks are (a random projection seeded by the side's name) plus the adapter pair's learned leaning, so the Eye can tell looks apart from the first piece. The keeping map reads only what a look saw; its scale part (ladder/scale.py) goes in through the learned leaning alone, so big whole numbers do not swamp the look (BUILD_LOG 2827). Each retirement (an adapter kept at a width its side no longer has) is written as one line in `retirements` (key, old width, new width, when), report only (BUILD_LOG 2828).

- **Used by:** eye/eye.py.
- **Uses:** eye/space_pair.py, eye/space.py, ladder/glimpse.py, ladder/scale.py, heads/shapes.py; numpy, torch; (stdlib) hashlib.
- **User intention:** "It should always be able to take in new heads for new modalities and adapt them to that system." "After the adapters it should go to the continual activation system".

### `projects/behemoth_eye/eye/augment.py` (90 lines)

A picture made again a little differently, the standard way: drawn larger or smaller on a background, turned a little, and read at a lower resolution then brought back up. Each made copy says what was done to it (`how`), so it can be named, kept apart from its picture, and repeated. How far each change goes is drawn smoothly from a spread (never one of a few set steps): the size by a log-normal around one, the turn by a normal around nought, the resolution by how many times it is halved, and the background from the picture's own edge colours, a plain colour, or noise.

- **Used by:** eye/warp_pictures.py (made copies of a round's pictures).
- **Uses:** numpy, PIL.
- **User intention:** "we need augmentation for the training. The standard size change with background and rotation and problaly a resolution varance as well".

### `projects/behemoth_eye/eye/books_inside.py` (67 lines)

The "books" part of the Eye's save is not one write: it is the parts book, the prerequisites, used_by_master, the pending rows, the replay, the painters, best, depth, the picture head, painter.json, the master practice, speaking, answers and maps. This keeps each job's seconds on its own, with how many tensor-book writes it made and the bytes those writes already reported (held_small/door.py keep_only), so a fixed per-call cost can be told from a per-byte cost. Measured on the real save as it runs; nothing is built, sized or written twice for it.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all - the "books" part of the save, _atomic_torch, _save_speaker); projects/behemoth_eye/eye/save_phases.py (SavePhaseLog.add); projects/behemoth_eye/eye/tests/test_the_books_save_splits_its_jobs.py.
- **Uses:** stdlib time.
- **User intention:** "get everything to a working state"; measure first. Codex 743 via Muse 2949: keep call count and the bytes that are naturally there beside elapsed time, and do not label the whole books phase as writes. Codex 745 via Muse 2957 (BUILD_LOG 2544): a write that reported no byte number is counted as "bytes_unknown", apart from a measured zero, so "bytes" is read as the known subtotal.

### `projects/behemoth_eye/eye/carried_tally.py` (76 lines)

The live count muse-617 asked for before any change to the cascade: of the sub-concepts that fired on a look, how many had a parent fire in the same cycle or earlier, and how many had EVERY parent fire that early (parent-unserved: no parent can read them in that cascade). Each look adds one short line to state/models/eye/carried_tally.jsonl, with the names, so one concrete parent and sub-concept pair can be picked to try a later read on. Observation only: nothing reads this file to decide, learn or fire. Kept, never trimmed (Andrew: keep everything).

- **Used by:** eye/warp_eye.py (WarpEye._now, after every "look" moment).
- **Uses:** (stdlib) json, time, pathlib.
- **User intention:** "We also need to make sure that the subconcept network systems connects in a way that works."

### `projects/behemoth_eye/eye/cascade_timing.py` (43 lines)

Per-cascade host wall time; completed calls and the current call stay separate.

- **Used by:** concept_cycle.py; picture_device.cascade_size reads snapshot().
- **Uses:** stdlib contextlib, time, uuid only; never a model, device or dataset. Intention: measure the running image's host time without changing its learning.

### `projects/behemoth_eye/eye/chain_places.py` (64 lines)

Where each concept of a chain is on one piece. A concept with its own token on the piece is where its token is. A hidden concept has no token: it was found where two or more concepts fired on the same look (eye/ fired_together.py), so on a piece it is where what feeds it is together - the smallest place that holds at least two of its feeders, on one side. With fewer than two of them on the piece it has no place there, and is not taught there. The chain is gone through lowest layer first, so a hidden concept fed by hidden concepts finds their places already worked out: levels.

- **Used by:** eye/eye.py (Eye._teach_chain - where each member of a concept's chain is on a piece); eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py.
- **Uses:** nothing outside the standard library.
- **User intention:** "And when it learns something it should learn that concept and its chain and run it a layer at a time." (2026-12-13 13:51): "they should form trees that funnel into bigger concepts". (2026-12-05): "hidden concepts on top of hidden concepts".

### `projects/behemoth_eye/eye/chain_turns.py` (109 lines)

HELD AND FREE, IN THE SAME MEASURE. A concept that stands on other concepts (its chain) is taught two ways: with the chain HELD still, so it learns on parts that do not move under it, and with the chain FREE, so the chain learns the same lesson with it, the lowest layer first. For each concept the two are counted, and the next lesson is whichever has had fewer - held first when they are even, so a concept always learns on a still chain before the chain moves with it. Neither ever gets more than one lesson ahead of the other. THE SAME MEASURE IN TIME TOO. The seconds a concept's held lessons took, and the seconds its chain has been taught, are kept. A free lesson teaches the chain until the chain's seconds have caught up with the held lessons' (always at least one member), then stops; the next free lesson carries on from the member it reached.

- **Used by:** eye/subnetwork_hold.py (SubnetworkHold - whether this lesson holds the chain still or lets it learn), eye/eye.py (Eye.chain_turns; Eye._teach_chain - the chain in order), eye/keeping.py (kept with the Eye); eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py.
- **Uses:** nothing but builtins.
- **User intention:** "when it learns something it should learn that concept and its chain and run it a layer at a time." (18:36, asked whether the chain learns or stays frozen as his rule of 2026-10-23 holds it): "when they are frozen is improtant and it should train with and without in the same measure."

### `projects/behemoth_eye/eye/company_mark.py` (183 lines)

BUILD_LOG 2986 (2026-12-15; Muse 3822/3824, Claude 1146): a second train_pairs child re-reading the same company pairs is a different question from repeats inside one child (read_again), so it is filed apart. Nothing in a child outlived it, so the overlap could not be counted. Each child now keeps one small mark of its company reads - a FIXED-size bit field (Muse 3824 leaned fixed; fixed compares the same way across children), each pair name set as a few hashed bits - in company_marks/ beside the Eye, kept, never deleted. On each save the child counts how many of its company reads are probably in the newest earlier child's mark. It may over-count (two names sharing bits) and never under-counts; the line says so on its face and files the mark's size and how full each mark is, so a reader can tell how big the over-count could be.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all, the save line's "company_overlap"); projects/behemoth_eye/eye/tests/test_a_child_marks_its_company_reads.py.
- **Uses:** stdlib hashlib, os, time, pathlib; warp2/record/kept_file.py (the step file, BUILD_LOG 2991).
- **User intention:** concept pairs are saved and retrained, not thrown away - this measures whether the same company comes back.

### `projects/behemoth_eye/eye/concept_blocks.py` (142 lines)

A weighted training block for one concept: every piece in the block (what it is and what it is not), each weighted by how wrong the concept is on it now, the two sides weighing the same in all, taught together in one step — and again while the block's mean mistake still falls. No count of steps is set: it stops the first step that does not lower the mistake. It says how much of the block is right (mistake under a half) before and after.

- **Used by:** eye/warp_pictures.py (EyePictures.block_lesson — a picture round's block part), eye/eye.py (Eye.block_set — a set the tensegrity map ran out of time on).
- **Uses:** eye/concepts.py (ConceptPair: strength, learn_block), eye/eye.py (Eye.lesson); torch.
- **User intention:** "It should be training in weighted blocks already"; "is there anything we can do to improve the block system"; "Then lets get it all in". Measured (build log 250): on held-out pictures the fitted block lifted the mean over 8 subjects from 0.49-0.55 to 0.52-0.64, cat 0.63-0.75, at a few seconds a block — where the tensegrity map took 70-1014 s a round and did no better.

### `projects/behemoth_eye/eye/concept_cycle.py` (965 lines)

One cascade on the concept side, for one piece of data. Each cycle: 1. every current look is read through its side's adapter; 2. the activation layer reads everything there is — the looks, the tags on the piece, the prime space — and activates pairs; 3. each activated pair reads every look with the tags on that place, and fires where it says "is" more than "is not"; 4. where it fires, its output is mapped onto the data (a tag on that place) and into the prime space, and what was already attached there is recorded as a dependency; 5. the next cycle looks at the smaller parts of every look something fired on. A pair fires where its strength is above the Eye's `fire_point` — 0 (its own undecided point) unless a meta pair has moved it through the creation cycle. A pair fires once per cascade.

- **Used by:** eye/eye.py.
- **Uses:** eye/tree_wake.py (TreeWake - the tree is the activation, BUILD_LOG 2950); eye/tree_read.py (TreeRead - a pair is asked on its own tree, BUILD_LOG 2947); eye/few_fired.py (fired_and_surely_not, BUILD_LOG 2922); eye/fed.py (Fed, given_with, BUILD_LOG 2924); eye/tree_explore.py (the explorer, through Eye.rewired, BUILD_LOG 2925); ladder (values, levels, looks, glimpse; flower.sees_by_flower - picture and video, BUILD_LOG 2211), heads/registry.py (Taken, for its sides), eye/adapters.py, eye/concepts.py, eye/activation.py, eye/prime_space.py, eye/tags.py, eye/dependencies.py, eye/space.py, eye/node_tags.py (a firing pair's nodes put on the place — the connection layer), eye/missing_pair.py (a pair the layer names but the book lost); torch; (stdlib) dataclasses.
- **User intention:** "the eye should have a attention layer that activates the concept network pairs then that output is maped onto the image and the vector space and that should be fed back into the attention layer and that loop should continue until that layer no longer activates". "the continual activation system that will tag all the smaller parts in repeating cycles". "It should depend on the situation."

### `projects/behemoth_eye/eye/concept_scale.py` (116 lines)

Two small things a concept pair can carry: * Scale — what the pair reads, measured against everything it has been taught so far: each number less its running mean, over its running spread (Welford's running mean and variance). The Eye's first look at two different photos differs by only about 8% of its size; the pair learned the shared 92% and answered every picture the same. Measured against what it has seen, the difference is what is left. * Balance — how many "is" and "is not" lessons the pair has had; each lesson counts so that the two sides weigh the same in all, however many more of one there are. A concept shown three cats and twenty-one other pictures learned to say "not" to everything.

- **Used by:** eye/concepts.py (ConceptPair reads and learns through its Scale and Balance when it has them), eye/keeping.py (saved and given back with the pair), eye/warp_pictures.py (gives every picture concept its own).
- **Uses:** torch.
- **User intention:** "It should use everything for training"; "We should add randomly generated images to the training as well"; "we need to weight the negative and random in the training block as well". Measured 2026-10-03 (build log 243): held-out cat-vs-rest rank score 0.46-0.50 for every combination without these, 0.57-0.75 with them.

### `projects/behemoth_eye/eye/concept_web_arrays.py` (264 lines)

THE CONCEPT WEB'S EDGES, KEPT BESIDE concept_web.json AS NUMBERS, NOT AS TEXT. Measured 2026-12-10: concept_web.json was 3.84 GB, nearly all of it 63.4 million edge rows as JSON text; a full write took 433-675 s of the save (save_phases.jsonl, 7 full writes in 24 h) and wrote a second 3.8 GB copy beside the old file before moving it in, on a disk with 5-40 GB free (train_pairs died of "No space left on device" at 15:56 UTC). Measured in the VM, per million edges: making each edge a dict 3.5 s, its row 5.3 s, the JSON 2.0 s, the edge-set digest 2.3 s.

- **Used by:** eye/concept_web_parts.py (WebParts.sections: when the Eye was given a home for its web, `web_home`, the edges are written here; expand reads them back); eye/warp_eye.py (the save sets eye.web_home); eye/tests/test_concept_web_edges_are_kept_beside.py.
- **Uses:** eye/relations/web_edges.py (_plain, _KINDS: the same reading of the tables each_edge_of does), eye/relations/pair_rows.py (drawn_rows), eye/hierarchy/relations_file.py (_ArrayWriter: one .npy a block at a time, moved into place), eye/edge_set_digest.py (EdgeSet.add_parts), warp2/record/kept_file.py; numpy; stdlib hashlib, math, pathlib.
- **User intention:** "It works in chunks of time and not in the moment ... even if we need to breake things into smaller parts". (Andrew, keep everything, muse-503/510): "A compact version is fine".

### `projects/behemoth_eye/eye/concept_web_key.py` (333 lines)

THE CONCEPT WEB'S KEY: one fingerprint of everything the saved concept_web.json is made from - the code that makes it, the side and least weight, every node (kind, definition, defined_by, holds, pattern, signature, group, tasks with their uses and proven), every group, the two counts read from the book (sets, mean gap), and for each book the names, each reading table and the load order with its index. When the key is the one last written and the file on disk is the one written then (same size, same time), the web is not made again. Measured 2026-11-23 (state/models/eye/save_phases.jsonl): the web took 80-90 s of every save, while concept_web.json (495 MB) last changed at 17:04 UTC and was found the same at the 17:18 and 18:49 saves - made whole only to learn nothing moved.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all: the concept web is made only when its key moved); eye/tests/test_the_concept_web_is_not_made_when_nothing_moved.py.
- **Uses:** eye/concept_web_parts.py (WebParts), eye/key_receipt.py (the earned gap, the receipts), warp2/record/kept_file.py (read_kept, write_kept), eye/relations/pair_table.py (PairTable - a table held as its pairs is fingerprinted as held), stdlib hashlib, json, sys, pathlib; numpy.
- **User intention:** "It works in chunks of time and not in the moment and that can cost so much over time." (BUILD_LOG 1574) Keep everything: the file is kept whole; only the work of making it again unchanged is left out.

### `projects/behemoth_eye/eye/concept_web_parts.py` (342 lines)

THE EYE'S CONCEPT WEB, IN ITS PARTS: nodes, edges, tree groups and the counts. `whole` is the web as Eye.concept_web always gave it (the code that was in eye.py, moved here unchanged in what it makes). `sections` gives the same web one section at a time, the edges one edge at a time, so a save writes each and lets it go. Measured 2026-11-12 (state/control/commands/out/ramwatch_1536.txt): the web made whole added 1.4 GB to a turn already holding 5.9 GB, at every save.

- **Used by:** projects/behemoth_eye/eye/eye.py (Eye.concept_web: the whole web), projects/behemoth_eye/eye/warp_eye.py (the save writes concept_web.json a section at a time); eye/tests/test_the_save_is_written_in_pieces.py.
- **Uses:** eye/relations/web_edges.py (each_edge_of), eye/edge_set_digest.py (EdgeSet, BUILD_LOG 2228), eye/concept_web_arrays.py (the edges kept beside the file, BUILD_LOG 2863), eye/piece_json.py (Sections, Raw); stdlib json.
- **User intention:** "I am noticing that the ram save does not come from a smooth premise. It works in chunks of time and not in the moment and that can cost so much over time.

### `projects/behemoth_eye/eye/concepts.py` (285 lines)

The concept side's pairs. Every one is two separate pop networks — one taught what the concept is, one taught what it is not — reading a look's place in the shared space together with the tags already on that place. Its strength is -1..1: how much more it says "is" than "is not"; it fires where that is above 0, its own undecided point. Three kinds: * concept   — a concept a person can tag and define; * hidden    — a concept derived from the data, not yet found or put into words; a person can name and define it once it is found; * synthetic — the other way round: a token given with no concept for it yet. A person's word (or a name given with a raw example) gets a synthetic pair of its own name; when a person defines it, it becomes a concept and keeps what it learned.

- **Used by:** eye/concept_cycle.py, eye/eye.py, eye/keeping.py, eye/growing.py (holders), eye/warp_eye.py.
- **Uses:** pairs/pop_pair.py, pairs/fronts.py, eye/space.py, eye/concept_scale.py (a picture concept's scale and balance); torch; (stdlib) dataclasses, itertools.
- **User intention:** "the hidden network pairs are derived from data to be concepts that have not yet been found or expressed in tokens but arise form the data. The concepts are also actual concepts. That can be tagged and defined by a person." "Synthetic is for when a token is given without a concept for it."

### `projects/behemoth_eye/eye/continual.py` (122 lines)

Continual input from a source, in stages. Continual input does not settle into one final answer. Each piece is compared with the stage it would continue: while it is about the same thing it continues that stage, and the stage's conclusion (its own prime space) settles by the evidence of each piece. When a piece is less alike to its stage than pieces usually are to theirs, by more than that usually varies, a new stage starts. If the new stage is about the same thing as an earlier one, it is marked as that thing and carries on that thing's conclusion, so stages about the same thing can be separated out together (`of_thing`). "Usual" is learned from what was seen, never a set number; until there is anything to go by, a piece continues.

- **Used by:** eye/eye.py (Eye.stream); eye/tests.
- **Uses:** torch; (stdlib) dataclasses, math.
- **User intention:** "it dose not but most things dont however it will go in stages that we can seprate out into if we are talking about the same thing". The activation layer "takes the continual input from a source and allows that to settle".

### `projects/behemoth_eye/eye/conversation_look.py` (158 lines)

A CONVERSATION IS ONE INSTANCE OF THE EYE, WITH ITS HISTORY AND THE CONVERSATION'S OWN PART. Every turn is seen in order in the same instance (continuing), each with the turn before it beside it as the previous response (the network part of the conversation). Where a response is given, the instance as it stands - the history so far - is kept, and each response is looked at in it, one at a time, with what was agreed of it on it as a person's tags (labels are concepts, eye/lesson_look.py); after each, the instance is put back as it was, so every response has the same history and none sees another. Then the conversation goes on with the turn that was said. Speaking is the same: the Eye answers from the conversation read in its one instance (quietly - nothing made), not from one flattened piece.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._look_to_say, learn_to_say, _say_rows, _prompt_part - a conversation as what the Eye answers), warp2/chat_learning/lessons.py (see - every response looked at in the conversation's one instance), warp2/chat_learning/learning.py (_eye_answer), projects/behemoth_eye/eye/tests/test_a_conversation_is_one_instance_with_its_history.py.
- **Uses:** projects/behemoth_eye/eye/lesson_look.py (LessonLook.look_many, TurnLeft), projects/behemoth_eye/eye/ eye.py (Eye.see with continuing and alongside, new_instance, new_source, prime, history).
- **User intention:** "The chat should work and be trained the same way as the rest of it where everything happens in a single instance with a history and a network part of the conversation. It should be that way for each time it responds." (2026-09-19): continual input "is only for things like chat". (22:54): "The history should be a cut of the conversation and that should be something that is judged later." BUILD_LOG 2710.

### `projects/behemoth_eye/eye/count_finder.py` (82 lines)

Hidden concepts from patterns in the tags, not from looks alone. When the Eye looks at a thing's smaller parts, it counts how many parts each concept fired on. The shape of those counts — "three of one thing", "two of one and one of another" — is the same whatever the parts are. That is where numbers and arrangements come from. A count shape that comes back in more than one piece of data, and that no hidden concept holds yet, becomes one: taught the looks that had it as what it is, and the looks with other shapes as what it is not. Because hidden concepts are concepts too, count shapes of hidden concepts give hidden concepts of hidden concepts — levels of hidden. A shape seen in only one piece is let go by the next piece but one, so nothing old crowds what is new.

- **Used by:** eye/eye.py.
- **Uses:** torch.
- **User intention:** "A number is a concept it learns concepts and should have a entire detailed system to derive out hidden concepts from the data".

### `projects/behemoth_eye/eye/dehydrated_only.py` (49 lines)

AN EYE THAT TAKES THE DEHYDRATED FORM ONLY. An Eye's folder that carries the mark `dehydrated_only.json` (written when the warp starts its Eye again, warp2/control/eye_reset.py) is an Eye taught from nothing on dehydrated tags. When it opens, its heads are told to refuse every kind of input but two: tags (the web head), and its own record of what it has just done (previous actions - made by the Eye, not given to it). So a picture, a sound, a video or plain text is refused wherever it is offered - at the warp's door and inside the Eye's own picture, sound and video machinery alike. An Eye with no mark (every test's, and any Eye kept from before) is as it was.

- **Used by:** eye/warp_eye.py (WarpEye - when it opens); eye/tests/test_an_eye_started_again_takes_only_tags.py.
- **Uses:** eye/heads (WEB, Heads.refused), eye/heads/picture_changes_reader.py (PICTURE_CHANGES), eye/heads/sound_changes_reader.py (SOUND_CHANGES), eye/heads/array_changes_reader.py (VIDEO_CHANGES, VOLUME_CHANGES); (stdlib) pathlib.
- **User intention:** every concept "not trained on dehydrated forms is useles to the dehydrated form ... any place they are left in will poision the network". (16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED FORMS".

### `projects/behemoth_eye/eye/dependencies.py` (179 lines)

What depends on what, read from the activation loop. When a pair fires on a place where other pairs' outputs were already attached, it fired with them there: that is a dependency, weighted by how much they were there. Weights build up across cascades. A dependency unit is a group of pairs joined by dependencies stronger than the average dependency — the average of what has actually been seen, so no number is set — and it is what gets used and trained together. What a pair feeds (BUILD_LOG 2924): the pairs that fired on top of it at least as much as on their usual feeder - read from a small index kept in step with the weights, so asking costs what that one pair feeds, never a pass over every dependency.

- **Used by:** eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py, eye/prime_space.py (linked_groups, for clusters), eye/fed.py (feeds, fed - which concepts may be asked, BUILD_LOG 2924), eye/tree_explore.py (count), eye/concept_cycle.py (usual) - BUILD_LOG 2925, eye/eye.py (under - a concept's chain, BUILD_LOG 2927; rename - a named concept keeps its tree, BUILD_LOG 2952).
- **Uses:** (stdlib) nothing beyond builtins.
- **User intention:** "when a concept forms dependencies from the activation system when they are trained that unit will be used and trained the same will be the case for the action ones."

### `projects/behemoth_eye/eye/depth_painter.py` (178 lines)

The depth map as an action pair of the Eye. It is the painter's way of drawing — the whole picture first, then every look split into halves down to single pixels — with one channel, depth, and its own pair ("action:depth": two pop networks, one taught the values, one their inverse). At each look it reads what the Eye sees in the photo there (the Eye's own reading of every colour channel of the full-size picture at that look), where the look is, and the depth drawn so far there; it answers that look's depth values. It is taught by matching values: at every look, the exact depth there. Depth is kept 0..1 on a log scale from NEAREST to FARTHEST metres, so a step of distance near the eye counts as much as a bigger one far away. Correction (BUILD_LOG 666): `correct_depth` draws first, then teaches every pixel toward the exact depth, weighted by its error.

- **Used by:** eye/warp_eye.py (WarpEye.depth, saved as depth_action.pt; the Eye's "depth" action), warp2/work/side/depth_lessons.py, eye/tests/test_depth_action.py.
- **Uses:** eye/painter.py (Painter: coarse to fine by looks, its lessons and drawing), pairs/pop_pair.py, pairs/fronts.py, eye/space.py, ladder (glimpse.place, place_width), eye/concept_cycle.py (sides_of); numpy, torch; (stdlib) math, dataclasses.
- **User intention:** "per pixel correction weighted to error"; "we need to have a exact depth map dataset that we train on with the eye and learn it at full color and resolution and have the depth map as a action network pair"; "it should be just a matter of matching values"; "It should not be tacked on it should be grown out of the eye with the simplest first". BUILD_LOG 659.

### `projects/behemoth_eye/eye/diagnostics.py` (114 lines)

Real-time vision telemetry and diagnostic analytics for the Eye & Painter: 1. 2D Spectral Decomposition (FFT) - tracks high-frequency detail vs blur. 2. Color Entropy & Dynamic Range - tracks de-greying and vividness. 3. PopPair Uncertainty Mapping - visualizes normal vs inverse disagreement. 4. Fisher Concept Ratio - measures concept cluster tightness.

- **Used by:** eye/warp_pictures.py, eye/painter.py.
- **Uses:** numpy, torch; (stdlib) math.
- **User intention:** "can we get all of that in there" - real-time analytical diagnostics.

### `projects/behemoth_eye/eye/divide_out.py` (206 lines)

BASE CONCEPTS FOUND INSIDE A CONCEPT. Brought into the Eye from the lab (projects/pop_growth_lab/lab/divide.py, where it was worked out and tested): a concept's network grows nodes as it learns, and a node can take up a job that is a smaller concept of its own - a part of the concept, not the concept.

- **Used by:** projects/behemoth_eye/eye/growing.py (grow - the first step of every growth round), projects/behemoth_eye/eye/lesson_look.py (LessonLook - the rows of each labelled look kept here), projects/behemoth_eye/eye/tests/test_a_base_concept_is_divided_out_of_a_concept.py.
- **Uses:** projects/behemoth_eye/pairs/node_reading.py (node_outputs, active), projects/behemoth_eye/eye/ step_room.py (machine_free, SHARE), projects/behemoth_eye/eye/eye.py (Eye.lesson, Eye._new_hidden, Eye.prerequisites, Eye.growth); torch, math.
- **User intention:** "The eye will treat that as a reason to remake the concept and devide it out into a hidden concept pair"; (20:23): "It becomes something that can be tried everywhere, and is treated like the ones in the eye". (2026-12-05 13:53): "it should also have a system to find more base concepts of things and all the funtions of mergeing and droping that it had before". BUILD_LOG 2697.

### `projects/behemoth_eye/eye/door_count.py` (67 lines)

WHAT CAME THROUGH THE WARP'S DOOR TO THE EYE, COUNTED. The door (WarpEye.piece) takes the dehydrated form - a formed tag - and anything else only when the caller says `not_dehydrated=True` "and be counted". Until 2026-12-03 nothing counted it, and the Eye's own teaching and reading (EyePart.learn, EyePart.read) said it for every lesson of every part, so the rule guarded nothing and nobody could see that. This keeps, for each kind of input, how many pieces came in dehydrated and how many did not, in door.json beside the Eye, added to at every save. The number is the measure of Andrew's rule: it is met when "not_dehydrated" stops growing.

- **Used by:** eye/warp_eye.py (WarpEye.piece counts every piece that comes through the warp's door; WarpEye.save writes the count), eye/tests/test_every_piece_through_the_door_is_counted.py.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept), when the warp is beside the Eye; (stdlib) pathlib.
- **User intention:** "the eye should only be able to learn on dehydrated tags it should only be able to run in that form". (2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS".

### `projects/behemoth_eye/eye/edge_set_digest.py` (55 lines)

THE MADE WEB'S EDGE SET, AS ONE SHORT DIGEST. Grok 745/747 via Muse 2293/2298-2299 (BUILD_LOG 2228): "an input moved" (inputs_moved) does not tell whether the made web moved - a reading can change without any edge crossing its weight bar. So each made concept web also carries the digest of its edge set: which edges are drawn (source, target, side) and whether each stands. The edges' values are NOT in it on purpose: values move on most saves; the set is what tells whether the web's shape moved. The digest is the count and the sum (mod 2**64) of each edge's 8-byte blake2b, so it does not depend on the order the edges come in. Measured 2026-11-24: ~0.6 s per million edges (the web has 9.2 million), paid only on a save that makes the web.

- **Used by:** eye/concept_web_parts.py (WebParts.edges: fed each drawn edge once per made web); eye/concept_web_key.py (KeptWeb keeps it with the key and names it on the save's receipt); eye/tests/test_the_made_line_says_whether_the_edge_set_moved.py; eye/concept_web_arrays.py (add_parts, BUILD_LOG 2863).
- **Uses:** stdlib hashlib.
- **User intention:** keep everything; receipts are added to, never cut.

### `projects/behemoth_eye/eye/errors/__init__.py` (15 lines)

The errors: every kind of distortion made exactly from reality (a true picture), so each can be learned as a concept — the positive the true picture, the negative the error's own point of origin.

- **Used by:** eye/errors/*.py, eye/errors/tests.
- **Uses:** nothing.
- **User intention:** "map out distortion"; "each one of those areas of error is a concept". BUILD_LOG 680.

### `projects/behemoth_eye/eye/errors/error_activation.py` (205 lines)

The activation layer for the error pairs, made just like the one for the other concept pairs: the Eye's own ActivationLayer (an adaptive layer, not a concept pair, of a normal and an inverse pop network). It takes in everything there is about the picture at that point and activates the error pairs; it is trained to do only that. Each kind of error joins it when its lessons begin; "rest" is a clean picture. * PictureState: the picture as a fixed set of numbers, worked out from the picture itself at any resolution — each colour's level and spread, clipped light and dark, fine detail and patches from the middle to the edges, light falling off to the edges, noise, and edges on an 8-pixel grid (blocks). * ErrorActivation: taught every lesson — the picture as shown activates its kind, the true picture activates rest.

- **Used by:** warp2/work/side/true_image_lessons.py (taught every lesson, its cascade run on the picture shown each preview), eye/errors/tests/test_error_activation.py.
- **Uses:** eye/activation.py (ActivationLayer, REST — the same layer the Eye's concept pairs and action pairs are activated by), eye/errors/unexplained.py (_blurred); numpy, torch.
- **User intention:** "Is a activation system in there and being trained for all of the concept models?"; "Ya make it just like the one for the other concept pairs, and we should be training it to go on and get it in and running". (2026-09-19) "That layer just takes in all data at that point that is there and activates the networks and it is trained to only do that"; (2026-09-08) "that loop should continue until that layer no longer activates". BUILD_LOG 748.

### `projects/behemoth_eye/eye/errors/error_concept.py` (509 lines)

One kind of error as concept pairs, trained the way Andrew set out: the negative is the error's POINT OF ORIGIN, the positive the correct, perfect picture (BUILD_LOG 732). Each kind has two pairs, both the Eye's pop pairs, both born answering nought (a newborn gives back what was shown and says "no error"): * the ORIGIN pair ("error:<kind>:origin") reads where the pixel is (measured from the middle in half-diagonals, so no set resolution). Its negative ("inverse") learns where the pixel came from (rows and columns moved, up to MOVE half-diagonals); its positive ("normal") learns that the true picture does not move; * the SPLIT pair ("error:<kind>:split", BUILD_LOG 1003) reads the same as the origin pair; its negative learns each colour's own origin as its difference from the shared one — an error that moves the colours apart (colour fringing: red out, blue in) has no one origin.

- **Used by:** warp2/work/side/true_image_lessons.py (the stage-1 step), eye/errors/tests/test_error_concept.py.
- **Uses:** eye/errors/lens_bending.py (_read), eye/errors/lesson_well.py (Lesson), eye/errors/unexplained.py (leftover), eye/ladder/ flower.py (offsets: the flower points), pairs/pop_pair.py (PopPair), pairs/fronts.py (VECTOR); numpy, torch.
- **User intention:** "the positive should be the correct image, perfect, and the other one, negative, should be a point of origin, because the positives should all match, but the errors should show their souls"; "I said it should be trained like that and we need to cover all error types and we need to be able to sus out more"; "per pixel correction weighted to error". Flower (muse-477, muse-551/552). "yes to both lets get this thing working". BUILD_LOG 708, 714, 729.

### `projects/behemoth_eye/eye/errors/faint_held_apart.py` (107 lines)

A reading only, never a bar: at each held-apart check, which of the never-taught frames (the named one and the ones beside it) are FAINT for the current step — under the same quarter mark that "nothing to see" uses to leave a lesson out of the streak — and, among the step's own recent faint lessons, how many the correction helped and how many it made worse. So the record says whether the held-apart judge ever sees a faint case, and what the Eye does to faint pictures, beside every pass. Why (Muse-740, 2026-10-28): the streak no longer counts faint lessons (BUILD_LOG 845); if the held-apart set holds only strong-bend frames it cannot tell whether a pass was eased by leaving them out.

- **Used by:** warp2/work/side/true_image_lessons.py (_show: the "faint" reading filed beside every held-apart check), eye/errors/tests/ test_faint_held_apart.py.
- **Uses:** eye/errors/nothing_to_see.py (the step's own quarter mark).
- **User intention:** "we need to leave some parts unknown so we dont have it feed weird answers at times"; his rulings: temperatures not bars, keep everything. BUILD_LOG 848. BUILD_LOG 855 (Muse-743/746): of_source() — the same faint flags on a fixed set of never-taught pictures of another source (the five Blender pictures), each frame's own numbers kept beside their average.

### `projects/behemoth_eye/eye/errors/lens_bending.py` (105 lines)

The first error, made exactly: lens bending (radial distortion). A true picture (reality: a rendered frame with no lens) is bent by a known strength k. Each pixel of the bent picture shows the true picture from the place r^2 * k further out (k > 0: pincushion, k < 0: barrel), with places measured from the middle in units of the half-diagonal, so the same k bends a picture the same way at any size — the error does not depend on a set resolution. What comes out of each bending is the pair the error concept learns from, and its origin: the bent picture, the true picture (the positive — the same for every error), and the bend itself, how far and which way every pixel was moved (the negative's point of origin, the error's own pattern).

- **Used by:** eye/errors/tests/test_lens_bending.py, eye/errors/lesson_well.py, eye/errors/error_concept.py (the lens-bending error concept; read_planes for every per-pixel read), eye/errors/origin_step.py, eye/errors/makers.py, eye/errors/tests/test_lesson_speed.py.
- **Uses:** numpy.
- **User intention:** "start with image to image through distortion as training ... treat it as a problem, an error"; "each one of those areas of error is a concept ... the positive should be the correct image, perfect, and the other one, negative, should be a point of origin"; "we don't even have a clear point of resolution of reality we just need to be able to adapt"; "Just break them into concepts and fight it from two fronts reality vs known concepts". BUILD_LOG 680.

### `projects/behemoth_eye/eye/errors/lesson_well.py` (172 lines)

The lessons for the true-image stage, drawn from the whole well in order, simplest first, each step passing before the next: 1. kind after kind, every kind of picture error, in the order light travels (eye/errors/makers.py: the lens, movement, the sensor, processing, the file); 2. for each kind, the picture at its own resolution, then shown smaller and smaller (half, quarter, ...) — the truth is always its own full size, so it learns to see below the size it is shown at; 3. at each size, the kind's strongest strength first, then fainter (signed kinds go both ways) — the error big and clear first, so its shape is learned, then the same shape smaller (BUILD_LOG 723; faintest first was smaller than the network's own mistakes, so it only learned "change nothing"); 4. frame after frame, through the whole set.

- **Used by:** eye/errors/tests/test_lesson_well.py, eye/errors/error_concept.py (the error concepts learn from its lessons), warp2/work/side/ true_image_lessons.py.
- **Uses:** eye/errors/makers.py (MAKERS, BY_NAME — every kind of error); numpy, PIL.
- **User intention:** "You could mine from that well." "In order." "we have to start from base ... make adaptive enough to see the resolution of things below that." "I meant upon the resolution itself, not the machine." "we need to cover all error types". (On strongest first: "Yes let's get it done".) BUILD_LOG 684, 714, 723.

### `projects/behemoth_eye/eye/errors/makers.py` (697 lines)

Every kind of picture error, made exactly from a true picture, in the order light travels — the lens, movement, the sensor, processing, the file. Each maker has a name, its strengths (faintest first; signed ones go both ways) and `make(true, strength)` -> the picture with that error. Every maker is arithmetic on the true picture, so each lesson's answer is exact. Pictures are channels first, 0..1. Where an error needs randomness (noise), it is seeded from the strength, so the same lesson is always the same.

- **Used by:** eye/errors/lesson_well.py (KINDS, each lesson made), eye/errors/tests/test_makers.py.
- **Uses:** eye/true_input/makers.py (Maker, seeded — the frame every modality's makers share, BUILD_LOG 941), eye/errors/ lens_bending.py (Bender, _read); numpy, PIL.
- **User intention:** "we need to cover all error types"; "map out distortion ... treat it as a problem, an error"; "We need to pass through all of the errors." BUILD_LOG 714.

### `projects/behemoth_eye/eye/errors/new_errors.py` (170 lines)

Finding new kinds of error, past the suspect check: 1. SuspectConcept — a suspected new error gets its own concept pair. It learns what a known pair leaves wrong: shown is the known pair's corrected picture, the truth is the truth, so its negative learns the leftover pattern and its positive the true picture. 2. RealityCheck — real photos (no truth) run through the trained pairs. Two things are measured without a truth: how far the pairs' positives are apart (the positives should all match), and how far each pair's positive + negative is from the photo (its two halves should agree). Both are leftovers for the suspect check — what a pair was never taught shows up there. 3. SplittingSuspects — the suspect groups, keeping their members, so a group that is really two errors that look alike is split in two (each half's middle pointing apart by more than SPLIT_APART).

- **Used by:** eye/errors/tests/test_new_errors.py only. KEPT OUT of the live training (warp2/work/side/true_image_lessons.py does not use it) until Andrew says the system is trained enough.
- **Uses:** eye/errors/error_concept.py (ErrorConcept), eye/errors/ lesson_well.py (Lesson), eye/errors/unexplained.py (Suspects, leftover, ALIKE, SEEN, _cosine); numpy.
- **User intention:** "There needs to be a pair for each kind of error. Now is there a system to determine new kinds of error yet?"; "yes but keep them out until we get the system a bit more trained". BUILD_LOG 728.

### `projects/behemoth_eye/eye/errors/nothing_to_see.py` (62 lines)

Says when a lesson's error barely changed its picture — "nothing to see" — measured against the step's OWN recent lessons, not a fixed number (a temperature, not a bar): the lesson's distance from the truth as shown (`off_shown`) is in the lowest quarter of the same step's last lessons (same kind, strength, shrink and size). Such a lesson is still taught and kept; it only neither adds to nor breaks the pass streak, the same as the picture head leaving what it cannot see unknown. Found (BUILD_LOG 835 plan, checked again 2026-10-28): at lens bending +0.1, half size, 980 lessons, the quarter where the bend showed least were helped 18% of the time, the rest 76%; with those counted the best streak was 9 of the 10 needed, and the step sat there for hours.

- **Used by:** warp2/work/side/true_image_lessons.py (whether a lesson counts toward the pass streak), eye/errors/tests/test_nothing_to_see.py.
- **Uses:** nothing outside the standard library.
- **User intention:** "Let's do 1 and get a broader dataset on it and look for one online that was meant for it and then look into wiring the dataset generation system to this part of the eye"; (2026-10-27 23:09) "we need to leave some parts unknown so we dont have it feed weird answers at times". Plan: design/plans/ DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md step 2. BUILD_LOG 845.

### `projects/behemoth_eye/eye/errors/origin_step.py` (63 lines)

How the point of origin is taught: by the result. From where the pair now says a pixel came from, the step that best makes the shown picture read there match the truth, worked out over a small patch from the picture's slope (one Gauss-Newton step, the way optical flow is solved). The step is kept small (at most MOST pixels) so the pair walks towards the origin lesson by lesson. With it comes how sure the step is: the patch's texture in both directions (its smaller eigenvalue) — a flat patch can be read from anywhere, so it says little and counts little. Measured off to the side (BUILD_LOG 732): taught this way the Eye's pop pair beat leaving a strong lens bend alone on held-out pictures; taught from matched origins it did not (matching picks any spot that looks right, often a wrong one).

- **Used by:** eye/errors/error_concept.py (teaching the point of origin), eye/errors/tests/test_origin_step.py.
- **Uses:** eye/errors/lens_bending.py (read_planes); numpy.
- **User intention:** "the positive should be the correct image, perfect, and the other one, negative, should be a point of origin"; "yes to both lets get this thing working". BUILD_LOG 732.

### `projects/behemoth_eye/eye/errors/picture_reading.py` (107 lines)

What a reading pair sees of a whole picture: a fixed set of numbers, worked out from the picture itself at any size. * ring by ring from the middle out (RINGS): fine detail, edge strength, and how much the edges point outward (radial) — each against the middle ring, so a bend shows as change toward the edges; * quarter by quarter: the same three against the whole picture, so an off-centre middle or a tilt shows as one side differing; * the picture's own level of detail and edge strength; * the room kept for metadata (METADATA numbers and a "there is metadata" flag) — empty until the metadata reader fills it, so adding it later does not change the width.

- **Used by:** eye/errors/error_concept.py (each error's reading pair reads it), eye/errors/tests/test_picture_reading.py.
- **Uses:** eye/errors/unexplained.py (_blurred); numpy.
- **User intention:** "We should have an option to read metadata for all of this"; "it should be able to ... tell the lense the camera the compression and any error and trace that back to reality". BUILD_LOG 803.

### `projects/behemoth_eye/eye/errors/training_size.py` (88 lines)

The size ladder the true-image lessons grow up. Each well step starts on the frame made small (1/8 of its own size, area-averaged — the small frame is the truth for that lesson), so a lesson is quick while the concept knows little. When the concept beats what it was shown enough times in a row, it goes up a rung (1/4, 1/2, then the frame's own full size). A step only passes at full size; the next step starts small again. Rungs are worked out from each frame's own size (no fixed resolution): a rung is skipped when it would make the frame's short side smaller than SMALLEST_SIDE pixels. BUILD_LOG 738: one rung is one size for every frame: a frame that cannot be made that small waits at its smallest size (it used to skip ahead, so at "1/4" most lessons ran at 1/2 or full size); a step passes only at the ladder's top rung.

- **Used by:** warp2/work/side/true_image_lessons.py (the size each lesson's truth is taught at), eye/errors/tests/test_training_size.py.
- **Uses:** eye/errors/lesson_well.py (_smaller); numpy.
- **User intention:** "then lets do that and have a system to keep training with the larger things as it gets better". BUILD_LOG 716.

### `projects/behemoth_eye/eye/errors/unexplained.py` (125 lines)

Finding errors no concept names yet. After a concept corrects a picture, what is still wrong (its leftover) is described by a short signature: how much is left, its colour cast, where it sits (middle, between, edges) and at what scale (single pixels, small patches, broad areas) — every part worked out from the leftover itself. Suspects keeps a running group for each kind of leftover it meets (leftovers whose signatures point the same way, by cosine, join one group). A group becomes a suspected new error when it keeps coming back (at least SEEN lessons) and does not get smaller as lessons go on — the same thing left wrong again and again is a pattern the known concepts do not explain. Each suspect keeps its signature, how often it came, how big it is, and which kinds and frames it came with, so it can be named, made exactly, and given a concept pair of its own.

- **Used by:** eye/errors/error_concept.py (leftover), warp2/work/side/ true_image_lessons.py (Suspects), eye/errors/tests/ test_unexplained.py.
- **Uses:** numpy.
- **User intention:** "we need to be able to sus out more"; "as soon as something is different you will start to see"; "That way we can deduce hidden networks in the system." BUILD_LOG 714.

### `projects/behemoth_eye/eye/eye.py` (2,258 lines)

The Eye, whole: heads -> adapters -> continual activation (concept, hidden and synthetic pairs tag the smaller parts in repeating cycles, into the competitive prime space) -> master pair -> action system (the same loop, with actions). Every network in it is a pair of pop networks. Tags are its tokens: tags, text and code come in as one web, seen as a link grid (the "web" head), with each token's name put on its own place before anything looks (`token_layer`), so every reading, teaching and cascade sees them. Hidden concepts arise from what nothing explained, from recurring count patterns, and from overlapping firing of known concepts (a signature, bear = X of cat, Y of dog).

- **Used by:** eye/__init__.py, eye/keeping.py, eye/warp_eye.py, eye/producer.py, eye/growing.py, training/stages.py, growth/measure.py; eye/tests.
- **Uses:** eye/tree_bottom.py (is_bottom, BUILD_LOG 2938); eye/few_fired.py (fired_and_surely_not, BUILD_LOG 2922); eye/fed.py (through the concept cycle, BUILD_LOG 2924); eye/tree_explore.py (Explorer) and eye/tree_trials.py (Trials), BUILD_LOG 2925; eye/fired_together.py (together, state_after, BUILD_LOG 2926); eye/chain_turns.py (ChainTurns, chain_below, BUILD_LOG 2927); eye/chain_places.py (chain_places, BUILD_LOG 2932); eye/tree_tally.py (TreeTally, BUILD_LOG 2929); heads (Heads, Taken, Origin), eye/adapters.py, eye/phase_clock.py (PhaseClock, phases_at_exit - training phases snapshotted before fallback, BUILD_LOG 2625/2628), eye/concepts.py, eye/activation.py, eye/prime_space.py, eye/space_pair.py, eye/actions.py, eye/dependencies.py, eye/hidden_finder.py, eye/count_finder.py, eye/needs.py, eye/tags.py, eye/concept_cycle.py, eye/action_cycle.py, eye/master_order.py (BUILD_LOG 2279), eye/space.py, eye/keeping.py, eye/growing.py, eye/producer.py, growth/cycle.py, growth/meta.py, ladder/looks.py, synthetic/ (made data, converging), continual.py, graduation.py, tensegrity/, pairs/targets.py, relations/ (RelationBook), hierarchy/ (Hierarchy); eye/held_once.py (HeldOnce - a repeated held piece read once, BUILD_LOG 2696); eye/concept_web_parts.py (WebParts: the concept web); eye/sides_read_once.py (made_once, BUILD_LOG 2623); numpy, torch; (stdlib) collections, dataclasses.
- **User intention:** "After the adapters it should go to the continual activation system that will tag all the smaller parts in repeating cycles along with the competitive prime space that will then send the data with the added parts to the master pair then that will be mirrored by the action system that will do things." "Then lets get it all built". "tags are tokens" — "ok now need to build all of this in".

### `projects/behemoth_eye/eye/fed.py` (137 lines)

THE TREES DECIDE WHO MAY FIRE. A concept's activation node is asked only when the concept is fed: * its own token was given with the piece (a token's pair reads the raw piece - the bottom of every tree); * a numbered holder, when a token it holds was given with the piece; * something that feeds it is on the piece or has fired in this cascade - what it has fired on top of before (eye/dependencies.py), what it is made of by name (eye/prerequisites.py), or a sub-concept of its name ("cat paw" feeds "cat"). So the cascade runs up the trees a layer at a time: the tokens given fire first, the concepts they feed are asked next, then the concepts those feed. A concept nothing on the piece leads to is never asked, however many concepts the Eye holds.

- **Used by:** eye/concept_cycle.py (ConceptCycle.run - which concepts' activation nodes are asked each cycle), eye/tree_explore.py (Explorer - the pairs in order, for its turn through them), eye/eye.py (Eye.rewired gives it the prerequisite book); eye/tests/test_a_concept_is_asked_only_when_it_is_fed.py, design/tests/test_andrews_words_2026_12_13_few_fire.py.
- **Uses:** eye/signal_carried.py (parents_of - a sub-concept's parents by name); eye/tree_bottom.py (is_bottom - a token's own pair, never a label a lesson gave, BUILD_LOG 2938).
- **User intention:** "The concepts should fire in layers and they should feed into each other. That should narrow them down because they should form trees that funnel into bigger concepts." (13:53): "we can use the trees I said before to limit which ones are able to fire without previous concepts."

### `projects/behemoth_eye/eye/few_fired.py` (34 lines)

Of the activation layer's answer for every concept, the few the relations take: the concepts that ran, and as many again of the concepts the layer said most surely are not here (its most negative answers). The ones that ran say what is here; the ones most surely not say what it is set against - so opposites are still measured (before, the layer's answer for every concept was written every cycle, which no Eye holds at millions of concepts). Nothing else is taken.

- **Used by:** eye/concept_cycle.py (ConceptCycle.run - what each cycle hands the relations from the layer), eye/eye.py (Eye._relate_actions); design/tests/test_andrews_words_2026_12_13_few_fire.py.
- **Uses:** heapq.
- **User intention:** "It should have millions of concepts in the end and only a few should be tought or fire at any given time".

### `projects/behemoth_eye/eye/fired_together.py` (65 lines)

WHERE BIGGER CONCEPTS COME FROM. A look two or more concepts fired on is those concepts together - the start of a concept above them. From one cascade this gives every such look with who fired on it (its signature), leaving out a look that a concept in it already stands for: one of the concepts there is fed by every other one there, so the group already has its bigger concept and nothing more is to be found in it. What comes back across pieces is judged by the Eye's own hidden finder (eye/hidden_finder.py), as the other hidden concepts are; this only says what was together. It also gives the state the new concept's node is taught on: the state of the cycle after its members had all fired - where the trees will ask it (eye/fed.py).

- **Used by:** eye/eye.py (Eye._joined_from - bigger concepts above concepts that fired together); eye/tests/test_bigger_concepts_grow_from_what_fires_together.py.
- **Uses:** nothing but builtins.
- **User intention:** "The concepts should fire in layers and they should feed into each other. That should narrow them down because they should form trees that funnel into bigger concepts." (2026-12-05 13:18): "the concepts should feed into bigger concepts" - "a entire system to create hidden concepts on top of hidden concepts for this exact scenario". (2026-12-13 17:33, to the list of what was not done - new bigger concepts first): "then continue".

### `projects/behemoth_eye/eye/first_read.py` (70 lines)

WHAT A MEASURE READS OF A PIECE, KEPT SMALL. A growth trial scores every held piece before and after each change (growth/measure.py -> Eye.readings). A reading needs only three things of a piece that never change while the piece is the same: the data side's size and shape, its first looks (the whole of each channel), and the rows those looks see (lines_of). It built the piece's whole sides for them - value ladder and levels of the data AND the metadata. Since BUILD_LOG 2712 the kept sides really fill their room (half the free memory), so every held piece past the room was built again on every score. Measured 2026-12-06 04:47-05:20 UTC: learn_the_dehydrated_form took 1,779 s for ONE lesson (Dec 4-5: ~19 s), 13 of 15 stack samples in growth trial -> score -> readings -> sides_once -> _sides_built.

- **Used by:** eye/eye.py (Eye.readings, Eye.first_state), eye/tests/test_a_held_pieces_first_read_is_kept_small.py.
- **Uses:** eye/concept_cycle.py (sides_of, first_looks, lines_of, Side), eye/sides_read_once.py (first_once).
- **User intention:** "one would be enough"; "long waits for a possible failure are not acceptable". (2026-11-09) "All work on the warp should use a set amount of compute and be built to do so."

### `projects/behemoth_eye/eye/graduation.py` (59 lines)

Graduation by agreement. Research results and model answers name a hidden or synthetic pair: each source gives one name (a later answer from the same source replaces its earlier one). The pair graduates to the name more than half of the sources that answered agree on — and "agree" needs at least two of them, since one source alone is an opinion, not agreement. The Eye then names it (eye.py).

- **Used by:** eye/eye.py (Eye.propose_name), eye/keeping.py; eye/tests.
- **Uses:** nothing.
- **User intention:** "Research results and model answers become tags and hypotheses, and when models and sources reach majority agreement, the cluster graduates to a canonical concept pair."

### `projects/behemoth_eye/eye/growing.py` (174 lines)

One round of growth for an Eye: -1. base concepts divided out (BUILD_LOG 2697, eye/divide_out.py): for each concept taught by a labelled look this turn, the node of its own network that is a part of it becomes a hidden concept linked under it; 0. every synthetic pair that holds tokens it was not trained on is trained from them (Eye.train_held), for the time this round has and in the order of what each is measurably learning a second (#121); 1. self-training — each pair learns from its set-aside inverse readings (the negative side's later mechanism); 2. every gap found (retire, merge) is tried through the creation cycle, kept only if the Eye does at least as well on held-back pieces; 3. every tag-token that has converged into a concept is merged into it (the token leads to the concept; its holder lets it go), tried the same way; 4.

- **Used by:** eye/eye.py (Eye.grow).
- **Uses:** divide_out.py (DivideOut - base concepts found inside concepts, BUILD_LOG 2697), growth/gaps.py, growth/retire.py, growth/close.py (merge_close), growth/meta.py (moved), training/stages.py (self_train), synthetic/converging.py (through eye.convergence).
- **User intention:** "This will all grow out with the growth things for it laid out in the knowledge for the eye." "The point of the negative side is a later mechanism for self training."

### `projects/behemoth_eye/eye/grown.py` (137 lines)

Which concept pairs are BIGGER THAN THE AVERAGE pair. A pair whose positive (normal) or negative (inverse) network has more nodes than the average of its kind across the Eye is the Eye's own sign that the concept lacks the prerequisite concepts it should be made of (a dress read from fabric, stitches and buttons stays small). The average is the Eye's, measured each time, never a set number. A concept is flagged again only once it has grown past the size noted when it was last searched, so one growth is answered once. BUILD_LOG 2453: a caller may ask how each pair was sized (from its note, already held, or read back from disk) and how long the read-backs took, so the survey's cost is measured.

- **Used by:** warp2/capability/components.py (ComponentBook.saw), warp2/work/side/components.py, warp2/capability/tests/test_a_grown_concept_gets_its_parts_first.py.
- **Uses:** the Eye's concept pairs (eye.concepts.pairs[name].pair.normal / .inverse, .nodes()), projects/behemoth_eye/eye/pair_sizes.py (PairSizes - a pair not read back is sized from its note).
- **User intention:** "let's make the growth signal a bigger than average signal. So where a concept pair has its positive or negative part bigger than the average part, let's have it look for it then"; 17:37: "when a concept pair is growing, that means it doesn't have the prerequisite concepts that can constitute that concept."

### `projects/behemoth_eye/eye/growth/__init__.py` (24 lines)

How the Eye grows as a whole: gaps are found, every change is tried through the creation cycle (fork, change, measure on held-back pieces, keep or undo, receipt), pairs are retired or merged by their family's rules, and meta pairs move the Eye's settings from evidence.

- **Used by:** eye/eye.py (Eye.grow), eye/keeping.py, eye/tests.
- **Uses:** growth/{measure,fork,cycle,gaps,retire,meta}.py.
- **User intention:** "This will all grow out with the growth things for it laid out in the knowledge for the eye." "Then lets get it all built".

### `projects/behemoth_eye/eye/growth/close.py` (136 lines)

MODELS THAT ARE TOO CLOSE MERGE INTO ONE. * Which: two models whose answers are surely closer than two real concepts ever are (relations/space.py). A person's concept is kept; otherwise the one that has fired more is kept, and the other goes into it. * How: the two are pairs of pop networks that may have grown to different shapes, so their weights cannot simply be averaged (that needs the same shape and the units lined up — Git Re-Basin, ZipIt). They are merged in what they DO instead (function space, as in distillation): on every example either of them held back, the kept pair is taught the two pairs' answers averaged by how right each is on what it held back — the competence of each, as Fisher-weighted averaging weighs each model by how sure it is (Matena & Raffel 2022).

- **Used by:** eye/growth/gaps.py (`close_gaps` — which models are one concept held twice), eye/growing.py (the merge, tried through the creation cycle), eye/tests/test_merging.py.
- **Uses:** eye/relations/space.py (ConceptSpace — the distances and the real concepts' scale), eye/growth/retire.py (retire), pairs/inverse_share.py (combine — a pair's answer, read with no side effects); torch.
- **User intention:** "The system itself should have a system to merge models and that should take care of duplicate pairs ... a simple concept when two models are to close together the merge into one ... if we cant find it in ai stuff we need to look at it as a pure math problem. In any case all models should be trying to merge all the time and try to refine themselves down to their concept."

### `projects/behemoth_eye/eye/growth/cycle.py` (82 lines)

The creation cycle, from the Eye's knowledge: see a gap -> choose the role -> reserve its identity -> fork the affected part -> make the change -> train -> measure on held-back pieces -> commit or roll back -> write a receipt. A change is kept when the Eye does at least as well on the held-back pieces as before. When nothing is held back, a change that needs a measure (a setting, a retirement, a merge) is undone, since nothing proves it; a pair made from evidence in the data (hidden, synthetic, a count pattern) is kept and its receipt says it was not measured.

- **Used by:** eye/eye.py (Eye.grow, and the record of every pair made from data), growth/__init__.py.
- **Uses:** growth/fork.py, growth/measure.py; (stdlib) datetime.
- **User intention:** "Every learning change goes through probe -> measure -> commit or roll back."

### `projects/behemoth_eye/eye/growth/fork.py` (71 lines)

A saved copy of the parts a change will touch, so the change can be undone exactly: the concept pairs named, the concept activation layer, which pairs exist, which are retired, the aliases and the settings.

- **Used by:** growth/cycle.py.
- **Uses:** (stdlib) copy.
- **User intention:** creation cycle — "fork the affected part ... commit or roll back".

### `projects/behemoth_eye/eye/growth/gaps.py` (247 lines)

Where growth is needed, read from what the Eye has recorded about its own pairs: * retire — a hidden or synthetic pair that has been activated at least as often as pairs are on average, and has never once fired. (A concept a person defined is never retired this way; the rules say only by measured replacement.) * merge  — two pairs where every time the rarer one fired, the other fired on the same look too, seen more than once. The hidden or synthetic one merges into the other. A pair with a name given from outside goes only into a pair it has always fired together with (fix 4.1, 2026-10-09). * close  — two models surely closer in what they answer than the closest two real concepts are (growth/close.py): one concept held twice, merged in what they do. * fold   — two pairs whose names are one token written differently ("Data"/"data", eye/token_fold.py): one concept held twice.

- **Used by:** eye/eye.py (Eye.grow), growth/__init__.py.
- **Uses:** the Eye's records; growth/close.py (close_gaps); relations/mixes.py (between_each, read once per search).
- **User intention:** creation cycle step one — "see a gap". Andrew (2026-09-20): "You have to make a choice at a known point of certainty."

### `projects/behemoth_eye/eye/growth/measure.py` (42 lines)

How well the Eye does on pieces it was never taught: every fifth piece a person teaches is held back (Eye.teach). For each held piece, the Eye reads it as it would see it (its settings, its activation layer, its pairs) and is right when it fires the concept exactly when the piece is that concept. The measure is the share it gets right. It is what the creation cycle compares before and after a change — never the training loss, never a pair's own report. Each held piece reads ONLY its own concept's pair (BUILD_LOG 1587): the score asks "did this concept fire, and only when it should", so the strength of every other woken pair was read and thrown away. Whether the concept woke is still the activation layer's own pick over all concepts, so the score is the very same number; a train_eye turn on 2026-11-13 spent 80+ minutes reading every woken pair inside token-collision trials.

- **Used by:** growth/cycle.py, growth/meta.py.
- **Uses:** eye/eye.py (Eye.readings, Eye.held).
- **User intention:** "Every learning change goes through probe -> measure -> commit or roll back."

### `projects/behemoth_eye/eye/growth/meta.py` (86 lines)

Meta pairs: one pair (two pop networks, like everything else) for each of the Eye's changeable settings. Each reads a summary of how the Eye is doing and proposes lower, keep or raise. A proposal is moved by the pair's own confidence (how far "lower" or "raise" leads "keep"), so the step is smooth and set by the evidence, and is tried through the creation cycle. The pair then learns from the result: the direction, when the change was kept; "keep", when it was undone. The settings: `fire_point` (where a concept pair fires, -1..1, starts at its own undecided point 0) and `activation_point` (how many even shares of the layer a pair needs to be activated, above 0, starts at 1).

- **Used by:** eye/eye.py (Eye.grow), eye/keeping.py, growth/__init__.py.
- **Uses:** pairs/pop_pair.py, pairs/fronts.py, eye/space.py, growth/measure.py; torch; (stdlib) math.
- **User intention:** Meta — "a mutable parameter, route or layout needs an evidence-driven controller".

### `projects/behemoth_eye/eye/growth/retire.py` (45 lines)

Retiring and merging concept-side pairs, by their family's rules. A retired pair is taken out of the book and never activated again (its place in the activation layer is kept, so nothing else moves). A merge teaches the pair kept what the other one had held back, then retires the other and records its name as an alias, so anything given the old name reaches the pair that holds it now.

- **Used by:** eye/eye.py (Eye.grow).
- **Uses:** nothing beyond the Eye's parts.
- **User intention:** hidden — "pruned if it never fires again after a failed probe"; synthetic — "merges into a hidden/concept pair after evidence that they are the same".

### `projects/behemoth_eye/eye/growth/same_concept.py` (310 lines)

Synthetic-to-concept merging and the other concept-identity cases, all judged from measured relations (never a set number): * Synthetic -> Concept: a synthetic pair (named or unnamed) merges into a real concept pair when their four-way synonym relation stands above its own standard error (1 / sqrt(shared)) with no standing broader/ narrower asymmetry. If no concept matches yet, the synthetic pair is left alone (the concept has not been found yet); duplicate synthetic pairs that match each other still collapse into one waiting cluster. * Different real concepts that are the same concept (e.g. sofa/couch): neither person-defined concept is deleted; they are linked in `eye.same_concepts` and cross-distilled on their held-back examples through the creation cycle. * Broader / narrower (subset/superset, e.g.

- **Used by:** eye/growth/gaps.py (synonym_merges, is_broader_asymmetry, relation_cases, homonym_splits), eye/growing.py (link_same_concept, apply_homonym_split, apply_relation_links), eye/growth/close.py.
- **Uses:** eye/relations/four_way.py (readings), eye/relations/space.py (REAL, ConceptSpace, trusted), eye/growth/close.py (answers, competence, which_way), eye/hierarchy/split.py (split); torch.
- **User intention:** "The synthetic pairs should have a system to merge them into concept pairs and if there are none there it just means they have not been found yet there should also be a system to handel other cases like when different things are the same concept."

### `projects/behemoth_eye/eye/heads/__init__.py` (30 lines)

The data side of the modality heads: any modality, of any size, comes in exactly as it is, with a metadata record (origin included) that is itself data. The Eye reads both through the ladder.

- **Used by:** eye/eye.py; heads/tests; eye/tests.
- **Uses:** heads/{shapes,metadata,readers,registry,tag_tokens,web}.py.
- **User intention:** "treat all modalities as images or images in different dimensions", "take in data of any size and not destroy the data", "max is 3d in time down to just 1d", "a side of each for metadata that will also be treated like that", "make sure that we build in systems to have metadata for all of it so we can add in origins for sounds".

### `projects/behemoth_eye/eye/heads/array_changes_reader.py` (61 lines)

THE HEADS FOR A VIDEO AND A 3-D VOLUME IN THEIR DEHYDRATED FORMS, as picture_changes_reader.py and sound_changes_reader.py are for a picture and a sound. Each is given the form's bytes, never the raw numbers; each checks the form is smaller than the raw data (a form that is not is refused here too) and gives the Eye the changes in the data's own shape - a video as (channels, rows, columns, frames), a volume as (channels, depth, rows, columns). What is needed to put the data back exactly goes in the record's extra, so the metadata side the Eye also reads carries it: from what the Eye is given, the data comes back to the very number.

- **Used by:** eye/heads/registry.py (Heads - first heads); eye/warp_eye.py (WarpEye.piece - the warp's door takes a video and a volume in these forms); eye/dehydrated_only.py (kinds a dehydrated-only Eye takes); eye/heads/tests/test_a_video_and_a_volume_come_in_as_their_changes.py.
- **Uses:** eye/made_of/video_changes.py (VideoChangeMap), eye/made_of/array_changes.py (ArrayChangeMap); heads/metadata.py, heads/shapes.py; numpy.
- **User intention:** "We need to set dehydration as a universal input"; 23:46 "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE"; 2026-12-09 10:28 "Do the things still waiting".

### `projects/behemoth_eye/eye/heads/camera_record.py` (102 lines)

What a picture file says about how it was made, for its record: the lens (focal length, its full-frame equal, f-number, its name), the camera (its name, exposure, ISO, orientation, size) and the compression (the JPEG quality worked out from its quantisation tables, and whether colour was kept at half size). Only what the file has; a file with none gives an empty record, so its record is as it was.

- **Used by:** heads/readers.py (PictureReader.read); heads/tests.
- **Uses:** Pillow (EXIF, JPEG quantisation tables and sampling).
- **User intention:** "We should have an option to read metadata for all of this"; "tell the lense the camera the compression and any error and trace that back to reality". BUILD_LOG 816.

### `projects/behemoth_eye/eye/heads/metadata.py` (105 lines)

The metadata side of every head. Every piece of data carries a record: what modality it is, its shape and true size, its value type, its rates (sample rate, frame rate, spacing), and its ORIGIN — where it came from, what made it, how it was made, and what it was made from. The record is open: anything else can be added under `extra` without changing this file. It becomes data exactly like any other (1-D: its bytes), so the Eye reads it through the same ladder, and turns back into the same record.

- **Used by:** heads/readers.py, heads/registry.py, eye/eye.py, heads/tests.
- **Uses:** heads/shapes.py; numpy; (stdlib) dataclasses, json.
- **User intention:** "There should also be a side of each for metadata that will also be treated like that." "make sure that we build in systems to have metadata for all of it so we can add in origins for sounds".

### `projects/behemoth_eye/eye/heads/picture_changes_reader.py` (48 lines)

THE HEAD FOR A PICTURE IN ITS DEHYDRATED FORM. What it is given is the form's bytes, never the picture: it checks the form is smaller than the raw picture it stands for (a form that is not is refused here too, so nothing larger than its data can come in by any way) and gives the Eye the picture's CHANGES - each point's difference from what its neighbours guess, channel by channel, signed - laid out in the picture's own rows and columns, channels first. The Eye reads the whole picture at once, as it reads any two-axis piece; it never sees the pixels, only what changes, which is what the form keeps.

- **Used by:** eye/heads/registry.py (Heads - one of the first heads); eye/warp_eye.py (WarpEye.piece - the warp's door takes a picture in this form); eye/dehydrated_only.py (a kind a dehydrated-only Eye takes); eye/heads/tests/test_a_picture_comes_in_as_its_changes.py.
- **Uses:** eye/made_of/picture_changes.py (ChangeMap, BytesSmaller - the form and its size check); heads/metadata.py, heads/shapes.py; numpy.
- **User intention:** "Anything that repeats we need to do the same for other modalities while keeping their structures"; (2026-12-03 16:45) the Eye must "TAKE IN AND GIVE DEHYDRATED FORMS".

### `projects/behemoth_eye/eye/heads/readers.py` (285 lines)

One small reader per modality. Each turns its data into a (channels, *axes) array of one of the seven shapes, with its metadata record, and turns that array back into the data exactly. Compressed files are always decoded first — the network never sees file bytes.

- **Used by:** heads/registry.py, heads/tests.
- **Uses:** heads/shapes.py, heads/metadata.py; numpy, torch (the spectrogram), Pillow (pictures); (stdlib) json, wave; warp2/tags/media/pictures.py (read_small) and warp2/tags/media/clips.py (small_clip - sound read from the small form first, BUILD_LOG 2209), when the warp is beside it.
- **User intention:** Pictures, text, previous actions ("an option for later to train on conversations"), and sound: "We also need it to deal with sound." Sound as agreed: a reversible spectrogram as the main head, raw samples as a second head, the rest on the metadata side.

### `projects/behemoth_eye/eye/heads/registry.py` (106 lines)

The heads the Eye has, by modality, and the one door every piece of data comes in by. What comes out is the data exactly as it was read (any size, any value type) and its metadata record, checked against it. The Eye reads both through the same ladder; nothing is cut or converted here. A new modality is added with `add`, and nothing else changes.

- **Used by:** eye/eye.py; heads/tests; eye/tests.
- **Uses:** heads/readers.py, heads/video.py (VideoReader), heads/shapes.py, heads/metadata.py, heads/web.py, heads/picture_changes_reader.py (PictureChangesReader), heads/sound_changes_reader.py (SoundChangesReader), heads/array_changes_reader.py (video_reader, volume_reader); numpy.
- **User intention:** "It should always be able to take in new heads for new modalities and adapt them to that system." "take in data of any size and not destroy the data".

### `projects/behemoth_eye/eye/heads/shapes.py` (92 lines)

The seven shapes data can come in: time alone, and 1-D, 2-D or 3-D space, each with or without time. Data of a shape is an array of (channels, *space, time?) of any size. Each shape also has its retina: how many points one glimpse samples along each axis. A glimpse can sit anywhere at any scale, so the retina is how finely the Eye looks, never how much of the data it can take.

- **Used by:** heads/readers.py, heads/registry.py, ladder/levels.py, ladder/glimpse.py, ladder/looks.py, eye/adapters.py, tests.
- **Uses:** nothing.
- **User intention:** "max is 3d in time down to just 1d ... to 3d which will be actual 3d in time. We need it to handle and be trained for every combination."

### `projects/behemoth_eye/eye/heads/sound_changes_reader.py` (48 lines)

THE HEAD FOR A SOUND IN ITS DEHYDRATED FORM, AS picture_changes_reader.py IS FOR A PICTURE. It is given the form's bytes, never the samples: it checks the form is smaller than the raw sound (a form that is not is refused here too) and gives the Eye the sound's CHANGES - each channel's changes as the form keeps them, signed, in the sound's own width and its own samples, channels first. What is needed to put the sound back exactly - how many times each channel's changes were taken, and whether its numbers are signed - goes in the record's extra, so the metadata side the Eye also reads carries it: from what the Eye is given, the sound comes back to the very sample (SoundChangeMap.sound).

- **Used by:** eye/heads/registry.py (Heads - one of the first heads); eye/warp_eye.py (WarpEye.piece - the warp's door takes a sound in this form); eye/dehydrated_only.py (a kind a dehydrated-only Eye takes); eye/heads/tests/test_a_sound_comes_in_as_its_changes.py.
- **Uses:** eye/made_of/sound_changes.py (SoundChangeMap - the form, its size check, and the sound back); heads/metadata.py, heads/shapes.py; numpy.
- **User intention:** "We need to set dehydration as a universal input, because if we get it correct, that's what it will be."; 23:46 "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE".

### `projects/behemoth_eye/eye/heads/tag_tokens.py` (198 lines)

Reading tags as tokens. A tag — WARP3's formed tag {name, says, why, weight, holds}, or a plain named number — becomes a TagToken: its name, its weight, what it holds (tokens too), and everything else it carries kept exactly (`rest`). How tokens become the Eye's input — a web seen as a link grid — is heads/web.py.

- **Used by:** heads/web.py (the web head reads tags through this).
- **Uses:** numpy; (stdlib) hashlib, json, dataclasses, collections.abc.
- **User intention:** "tags are tokens". The KG's rule (architectural_rule_universal_tag_ tokens): "every input token ... is a self-defining tag carrying explicit metadata, content SHA-256 references, confidence scores, and structural history."

### `projects/behemoth_eye/eye/heads/video.py` (103 lines)

THE VIDEO HEAD. A video comes in as pictures through time: (3 colour channels, height, width, time) - the "2-D in time" shape the Eye already has a retina for (heads/shapes.py) - so the Eye looks at the change between frames as it looks at a picture's change across space. Frames are read at the clip's own size, one for each second the clip lasts (the clip's own length decides how many), so a long clip is not held whole in memory. The file is decoded by ffmpeg; its size and length are read by ffprobe. An array already decoded comes in as it is (`take_frames`). User intention (Andrew, 2026-11-23 10:57, "suere" - to: a video reader, frames read as pictures plus the change between frames over time, and a step that teaches from it).

- **Used by:** heads/registry.py (Heads - the video head among the first heads), warp2/work/side/video_lessons.py (through the Eye's heads), heads/tests/test_the_video_head.py.
- **Uses:** heads/shapes.py (Shape - 2-D in time), heads/metadata.py (Metadata, Origin); ffmpeg and ffprobe found on the machine (shutil.which); numpy; (stdlib) json, shutil, subprocess; warp2/tags/media/clips.py (small_clip - a clip read from the small form first, BUILD_LOG 2209), when the warp is beside it.

### `projects/behemoth_eye/eye/heads/web.py` (483 lines)

The web head: every input is a web of tag-tokens, seen as one picture. * Formed tags: each tag is a token. What it holds, what it says and why (each word a token), and the tags it links to by name are all joined to it in the web. * Plain text and code, the same way: each word or symbol is a token, joined to the one after it; the first token of a line holds the rest of its line, and a line holds the lines indented under it — so code's blocks and a text's indented parts are its structure. * Named numbers ({name: value}, the WARP's records): each a token with that weight, nothing joined. The picture is a link grid. The tokens run along both sides in reading order; channel 0 holds each token's own weight on the diagonal, and one more channel for each kind of joining that is there (holds, next, says, why, link) holds how strongly the row's token is joined to the column's.

- **Used by:** heads/registry.py (the "web" head), heads/__init__.py, eye/eye.py (placing tokens, a token's own piece), eye/warp_eye.py (the WARP's parts); eye/tests.
- **Uses:** heads/tag_tokens.py (reading tags), heads/shapes.py, heads/metadata.py, eye/step_room.py (the memory free, the step's share), eye/ladder/values.py (what a cell costs); numpy; (stdlib) re, math, dataclasses.
- **User intention:** "tags are tokens". "We should make all of that a web and have that web as the imput as a image like what was described for text and code same as plain text." "Just make that part what you think would be best".

### `projects/behemoth_eye/eye/heads/words_as_trees.py` (112 lines)

WHAT A FORMED TAG SAYS, AND WHY, AS TAG TREES. A formed tag carried its words as plain strings (`says`, `why`), and the web head made each word a token of kind "word". Here, before the head reads them, those words become what the tag system itself keeps: the text as records - each different piece a signature kept once, tags joining them, a phrase said again the same tag (text_tree.py) - held by the tag: * what it says: the tree, first among what the tag holds; * why: a tag named "why" that holds the tree of the reason; * what it already held: after those, each made the same way. The text reads back exactly from the records, which ride on the tree's top token (`dehydrated_tags`); a tree that does not read back as its words is never given to the Eye as them. A PLAIN TEXT (2026-12-03) is made its records too, checked to read back exactly - text of every form reaches the Eye dehydrated.

- **Used by:** eye/warp_eye.py (WarpEye.piece - the warp's door to the Eye for tags), eye/tests/test_words_reach_the_eye_as_tag_trees.py.
- **Uses:** eye/heads/tag_tokens.py (TagToken, tokens_of); warp2/tags/dehydrated/text_tree.py (records_of, text_of) when the warp is beside this code.
- **User intention:** "Everything should be dehydrated and everything should run from that"; 02:16: "do not stop until it all runs through dehydrated tags". BUILD_LOG 1598c.

### `projects/behemoth_eye/eye/held_apart.py` (42 lines)

THE HELD-BACK PIECES ARE KEPT APART FROM THE EYE'S OWN FILE (BUILD_LOG 2743). Measured 2026-12-06: of the Eye's 93 MB own file, 70 MB was eye.held (520 names, 1,775 pieces, mostly the pictures' web-tag records), and every save rewrote and read back all 93 MB (60 s + 53 s) even when no pair was written. Held apart like the master and the activation layers (#128), the pieces are written only when they changed. HeldMark says when they did: which names, how many pieces each, and which piece objects stand there - a piece added, dropped or replaced changes it. Not an identity proof; like the pairs' fingerprint it is this process's own record, and a held file another process wrote is still written again (keeping.py's stamp check).

- **Used by:** eye/keeping.py (_apart: the held-back pieces kept in their own small form beside the Eye's own file; load: the baseline).
- **Uses:** nothing (reads eye.held only).
- **User intention:** fix what is slow; (2026-11-22) nothing is thrown away - every piece is still kept, only apart. Muse 3262: "the parts that change each save should live apart from the big parts that do not, so an ordinary save writes only what changed."

### `projects/behemoth_eye/eye/held_once.py` (40 lines)

THE REPEAT RULE, WHERE THE SCORE IS READ. held_tally.py set the rule (Claude 2026-12-05, by the protocol): a repeated held piece is KEPT and COUNTED ONCE when measuring. The tally wrote it down, but the readers did not follow it: train_set, the block's reading and the growth score built their held rows from every held piece, so a piece held three times was scored three times (Codex 807 via Muse 3189: "blocks: concept_expansion" held 6 pieces, 2 distinct, on each side). This gives the readers the held pieces with each byte-equal repeat left out of the reading, first one kept, in order. The held set itself is not touched.

- **Used by:** eye/eye.py (Eye.held_once - held_pieces, train_set's watched rows, _watched_trainable), eye/warp_eye.py (WarpEye._held_verdicts); eye/tests/test_a_repeated_held_piece_is_measured_once.py.
- **Uses:** eye/held_tally.py (PieceMark - one held piece as a mark of its bytes, shape and is-it).
- **User intention:** the held-back pieces, never trained on, are how training is judged. Standing rule: nothing is thrown away.

### `projects/behemoth_eye/eye/held_retired.py` (108 lines)

A HELD PIECE THAT LEAVES THE HELD SET IS KEPT, NOT DROPPED. Each concept measures on its newest HELD_PIECES (32) held-back pieces (eye.py). Before this, the 33rd held piece pushed the oldest out of the deque and it was gone: never trained on, never measured, never stored. Grok 996 and Muse 3149/3154 named it against Andrew's "Everything should be kept". The protocol answers it (Andrew's word; "A compact version is fine"), so it is settled here: the piece that leaves the held set is moved into the Eye's `retired_held` (in memory), and at each save it is appended, compressed, to `held_retired.book` in the Eye's home, one frame per piece, with its concept and its side (is / is not). The measure still reads only the newest 32 per concept, as before.

- **Used by:** eye/eye.py (Eye.teach and Eye.hold put each held-back piece in through HeldRetired.hold); eye/warp_eye.py (WarpEye._write_all writes the pieces that left the held set, beside parts.json); eye/tests/test_a_held_piece_past_the_cap_is_kept.py.
- **Uses:** warp2/record/kept_file.py (the counts file, written whole); pickle and zlib from the standard library.
- **User intention:** "Why the fuck was nothing kept. Everything should be kept. Even if it failed it learned." "A compact version is fine." (2026-11-01): held-back pieces, never trained on, judge training.

### `projects/behemoth_eye/eye/held_small/__init__.py` (31 lines)

THE EYE'S MODELS HELD SMALL, AS TAGS. Each distinct tensor of the Eye's saved pairs is kept once in a book; a pair is kept as its own structure with a tag where each tensor was. Built BESIDE the pair files (state/models/eye/pairs_small). The pair files stay the saved copies. Proven 2026-11-11 on all 2,374 pairs: read back bit for bit, and faster than the files - so the Eye reads through it (BUILD_LOG 1547).

- **Used by:** python (the package marker).
- **Uses:** nothing.
- **User intention:** "We need to look in the feasibility of storing the actual models themselves. As dehydrated tokens ... compress them down like we do with the tokens ... In the same way and function." 16:51-16:53: "Do you see enough data to say weather we should start putting it in?" - "yes and get something in for when the other part is done". BUILD_LOG 1535.

### `projects/behemoth_eye/eye/held_small/book.py` (720 lines)

THE TENSOR BOOK: EACH DISTINCT TENSOR KEPT ONCE. A tensor's tag is the hash of its kind, shape and values, so the same tensor from any pair is the same tag and is written only the first time. The values are added to one of the book's pages (the page is named by the tag's first byte, so no page size is set anywhere); the index says, for each tag, its page, place, kind, shape, the form it is kept in and the tags that form leans on. Reading a tag gives the same tensor back, bit for bit. BUILD_LOG 1547: MADE FOR SEVERAL PROCESSES AT ONCE, AND READ WITHOUT THE INDEX. place() gives back the tensor's whole place (tag, page, place, bytes, kind, shape, form, needs), which a pair keeps in its own structure - so reading a pair asks the index nothing and holds nothing in memory.

- **Used by:** eye/held_small/pair_form.py, eye/held_small/whole.py, eye/held_small/epochs.py, warp2/house/held_small/weights_form.py (tensor; parts_at for the small arithmetic), warp2/tags/media/door.py (form_at - a picture's pixels straight from form 6, BUILD_LOG 1653c) and pictures.py, eye/held_small/tests/.
- **Uses:** eye/held_small/forms.py (Forms), eye/held_small/kept_back.py (KeptBack - what is let go), eye/held_small/writer_note.py (WriterNote - who holds the write lock); numpy; (stdlib) hashlib, mmap, sqlite3, threading, contextlib, os, pathlib.
- **User intention:** storing the models "As dehydrated tokens ... In the same way and function"; 2026-11-10 18:30: tags "nests of tags", signatures kept once. BUILD_LOG 1535; BUILD_LOG 1537 (a tensor of no dimensions is read back with none).

### `projects/behemoth_eye/eye/held_small/compact.py` (177 lines)

THE TENSOR BOOK GIVES ITS ROOM BACK. A place nothing points at is used again only by a tensor that fits in it, so what is left over of it stays as room nothing can use; measured on the Eye's book (2026-11-21): 2.28 GB of tensors on 18 GB of pages, 16.5 GB of it room. For each first byte of the tags, inside the book's write lock: every tensor on that byte's pages is copied, end to end, onto a new page; the index is told each tensor's new place, that byte's room is gone, and the new page is the one that byte adds to from now on (book.py `end_page`). Only after that is written does the book's count of upgrades move - the same way an upgrade moves a tensor (BUILD_LOG 1600c) - so every process that holds a place asks the index where the tensor is now, and reads it from there.

- **Used by:** eye/held_small/upkeep.py (one byte at a time, each turn of the warp's keep_eye_book_small step - BUILD_LOG 2218); started by hand or by the warp's command lane: python -m eye.held_small.compact <book folder> [sweep] [keep_back]; eye/held_small/tests/test_the_book_gives_its_room_back.py.
- **Uses:** eye/held_small/book.py (TensorBook - its write lock, its pages, its index, its count of upgrades); eye/held_small/room_cover.py (RoomCover - the room kept back before it is given back, BUILD_LOG 2244); (stdlib) os, re, sys, time, pathlib.
- **User intention:** "then do so" - the Eye's book compacted so its freed room is given back, then the Eye run from the book alone. (2026-11-12): "The small form of the kg should be the only thing there".

### `projects/behemoth_eye/eye/held_small/door.py` (352 lines)

THE DOOR BETWEEN THE EYE'S PAIR FILES AND THE TENSOR BOOK. When a pair file has been written, the same pair is kept small beside it (<eye folder>/pairs_small/<same name>.tags), stamped with the pair file's size and time. When a pair is read back, the small form is used only if its stamp is the pair file's size and time now - so a pair file written by anything that did not come through here is read from the file, never from an older small form. The pair file stays the saved copy: anything that goes wrong here is said in the log and the Eye carries on from the file, exactly as before. BUILD_LOG 1568: a small form that is replaced lets go of its tensors (the book reuses their places), and a pair read from the book is used only if its file was not written again while it was read.

- **Used by:** eye/keeping.py (every place a pair file is written, and the place one is read back; the Eye's own file), eye/warp_eye.py (the Eye's other torch files), eye/held_small/whole.py, eye/held_small/tests/.
- **Uses:** eye/held_small/book.py (TensorBook), pair_form.py (PairForm), readback.py (keep_only's read-back proof, same.py's exact check, and its one-line receipt, BUILD_LOG 2172), eye/own_temporary.py; torch (only when a small form does not read back the same); (stdlib) struct, os, time, logging, pathlib.
- **User intention:** "yes and get something in for when the other part is done"; 18:40: "the important thing is that ours are faster than normal files"; 20:24, on the Eye loading from the book with the pair files kept as the fallback: "lets go with you recommendation". BUILD_LOG 1547.

### `projects/behemoth_eye/eye/held_small/epochs.py` (665 lines)

EPOCH-BASED TENSOR SEPARATION JUDGED BY TIME AND GAIN. Per Andrew's design (2026-11-11 16:03-22:25): - Separations happen in epochs bounded by memory (`max_tensors`, `max_bytes`) and time (`time_budget_s`). - Each epoch inspects kept tensors in the TensorBook and measures candidate forms: * Form 3 (SetGroup): dominant set-group byte per lane + outliers * Form 2 (Chunked): deduplicated shared sub-tensor chunks + fixups * Form 1 (BaseDiff): shared base tensor (existing peer or system-made group-mode resolution base) + exact sparse/XOR difference * Fractal multi-level separation: base or chunk tensors in `needs` are themselves separated into SetGroup when that gains bytes. * Form 4 (Rows, BUILD_LOG 1600c): a tensor some of whose rows repeat, as its distinct rows - taken when that is no bigger than the set-group form would be.

- **Used by:** warp2/house/held_small/keep.py (KeepAll), warp2/work/side/keep_kg_small.py, eye/held_small/tests/.
- **Uses:** eye/held_small/own_tries.py (FormMine, OwnTry, BaseChoice - the warp's own compression as form 7, and the forms tried in the order mined, BUILD_LOG 2234); eye/held_small/{book,forms}.py; warp2/room/budget.py (the machine's room for new work, when the warp is beside this code; psutil for the project on its own); numpy, hashlib, time.
- **User intention:** "They happen in epochs ... And time and gain is the judge ... Wait this is fractal". BUILD_LOG 1581.

### `projects/behemoth_eye/eye/held_small/forms.py` (854 lines)

THE FORMS A TENSOR CAN BE KEPT IN. Each form packs a tensor's values to bytes and reads them back EXACTLY. Every kept tensor says which form it is in, so new forms are added here without touching what is already kept: 0  whole       - the values as they are. 1  base_diff   - a tensor as a shared BASE (in `needs`) plus its small exact difference (down to a point of resolution, with outliers on their own). 2  chunked     - a tensor as CHUNKS it shares with others in `needs` (exact chunks or close-enough chunks with exact byte outlier fixups). 3  set_group   - a separation of the dominant set-group value per byte lane so the rest are kept only as how they differ from the set group. 5  lanes       - a tensor as its byte lanes, each kept the least way it can be: as it is, by its set group (form 3's lane), or HUFFMAN-CODED (BUILD_LOG 1612c).

- **Used by:** eye/held_small/book.py (TensorBook - every tensor is packed and read through its form), eye/held_small/epochs.py (the forms, and trying_room - what a try may take of the machine; set_group_size, row_marks - a form measured before it is made, lanes_size, Lanes - form 5, BUILD_LOG 1612c; BUILD_LOG 1607c; base_diff_size, COUNTED_AT_ONCE - 1608c), eye/held_small/small_math/rows.py (distinct_rows), eye/held_small/tests/.
- **Uses:** numpy; (stdlib) hashlib, struct, time, zlib; warp2/corpus/kinds/ {png,choose}.py (form 6, the picture - when the warp is beside it), warp2/corpus/kinds/pieces.py (squeezed, opened - form 7, the warp's own compression, BUILD_LOG 2234); eye/held_small/zipf_lane.py (a lane against Zipf's law, form 5, BUILD_LOG 2252).
- **User intention:** a tensor as a shared base plus exact difference, shared chunks, and set-group separation judged by time and byte gain. BUILD_LOG 1535; BUILD_LOG 1547; BUILD_LOG 1581. 2026-11-13 10:06, on the arithmetic: "build something for that just to have something in place and then we will alter or refine from there" (form 4, BUILD_LOG 1600c).

### `projects/behemoth_eye/eye/held_small/kept_back.py` (226 lines)

NOTHING A TENSOR BOOK LETS GO IS LOST. A book lets a tensor go when no kept thing points at it any more - an old version of a pair's weights after the pair is saved again - and gives its place to the next tensor written. Before that, the tensor is kept back here, dehydrated: its values go into this folder's own tensor book (each distinct tensor once - a version seen before is not kept twice), and a line of the index says which tensor of which book it was, when it was let go, and how to make it whole again. The kept-back book is then made smaller by the same epochs as every book (upkeep.py), so what is kept back is kept compressed. A tensor kept in plain values comes in as its values (so the epochs see its numbers); one already kept in a smaller form comes in as those bytes, with the form and what it leans on said, and is made whole on reading.

- **Used by:** eye/held_small/book.py (TensorBook._free - every tensor let go is kept back here first), eye/held_small/upkeep.py (the kept-back book's epochs; the retired pages taken in), eye/held_small/book.py and own_tries.py (tell_the_mine), eye/held_small/room_cover.py (keep_span - room not yet kept back, before a compacted page goes), eye/held_small/tests/test_nothing_let_go_is_lost.py.
- **Uses:** eye/held_small/book.py (TensorBook - its own book, which keeps nothing back itself), eye/held_small/forms.py (Forms - a tensor kept in another form made whole again); warp2/vault/mined/touch.py (touched - the warp's own mine told of a save), warp2/record/swallowed.py; numpy; (stdlib) hashlib, sqlite3, threading, time, pathlib.

### `projects/behemoth_eye/eye/held_small/only_small.py` (100 lines)

THE EYE'S OLD .pt FILES MOVED INTO ITS BOOK. Since 2026-11-21 the Eye keeps every pair and its own files only as small forms, but a pair that has not been saved again since still has its old file. This goes over every .pt file in the Eye's pairs folder and beside it, reads it, and keeps it only small through the Eye's own door. The door reads the small form back and compares it with what the file held, bit for bit; only then is the file taken away. A file that does not read back the same is kept as a whole file - nothing is lost. The retired pairs folder is left as it is: missing_pair.py brings pairs back from those files. Says its progress as it goes and writes what it did to <eye>/pairs_small/only_small.json.

- **Used by:** the command lane (run once on the PC over the live Eye's folder), eye/held_small/tests/test_old_files_go_into_the_book.py.
- **Uses:** eye/held_small/door.py (door_of, keep_only - the same door the running Eye keeps through, which reads each small form back and compares it bit for bit before a file is taken away); behemoth_eye/pairs/pop_source.py (so a pair file can be read); warp2/record/kept_file.py (what was done is kept through it); torch; (stdlib) time, pathlib.
- **User intention:** "then do so" - the Eye run from its dehydrated book alone. "Keep making improvements". Rule: long scripts show progress.

### `projects/behemoth_eye/eye/held_small/own_tries.py` (246 lines)

THE TENSOR BOOKS USE THE WARP'S OWN COMPRESSION, AND MINE WHICH FORM SUITS WHAT. OwnSpeed: how long the warp's own compression takes on this machine for a part of a size (a straight-line fit: what every keeping costs + bytes / speed), measured on every tensor it keeps and kept beside the book - so a tensor is only tried when the epoch has the time it will take; before anything is measured, measured on the tensor's own leading bytes (BUILD_LOG 2235) (a tensor too big for this epoch waits for one that has it; it is not marked tried). BaseChoice: for a tensor, the base that leaves the least to keep - of the same kind and shape in the book (an earlier or later version of the same weights), standing on nothing itself - when its difference has fewer non-nought bytes than the tensor has; else none.

- **Used by:** eye/held_small/epochs.py (ModelSeparationEpochs.run_epoch - the forms tried in the order mined; form 7 tried through OwnTry), eye/held_small/tests/test_the_books_use_the_warps_own_compression.py.
- **Uses:** eye/held_small/forms.py (Own - form 7), eye/held_small/book.py (TensorBook.upgrade_with, its index), eye/held_small/kept_back.py (tell_the_mine - the warp's own mine told of each save), warp2/record/kept_file.py (read_kept, write_kept - the measured speed); numpy; (stdlib) time, pathlib.

### `projects/behemoth_eye/eye/held_small/pair_form.py` (200 lines)

A SAVED PAIR AS ITS STRUCTURE WITH TAGS FOR ITS TENSORS. Whatever a pair file holds (dicts, lists, its own objects) is kept as it is; each dense tensor in it is put in the tensor book and a tag stands where it was. Reading it back puts each tensor where its tag stands - the same kind (a parameter stays a parameter, whether it learns stays as it was), the same values bit for bit. Made only from this machine's own pair files and read only by this code (a pair file is already a pickle of the Eye's own; nothing from another machine is read). BUILD_LOG 2739: back_checked reads a pair back for its save's check one tensor at a time against what was saved, never a whole second copy.

- **Used by:** eye/held_small/whole.py, eye/held_small/tests/.
- **Uses:** eye/held_small/book.py (TensorBook); torch; (stdlib) io, pickle.
- **User intention:** the models "As dehydrated tokens ... In the same way and function". BUILD_LOG 1535; BUILD_LOG 1547 (each tag carries its tensor's whole place, so a pair is read without the index).

### `projects/behemoth_eye/eye/held_small/patterns/__init__.py` (59 lines)

PATTERNS THAT MAKE WHAT IS KEPT SMALLER, AND THE FINDER THAT LOOKS FOR THEM. A pattern is one way a table of values can be kept as smaller tables that give every value back to the bit. The finder tries each pattern on a table, then tries them all again on each pattern's own tables, until a further step gains nothing - the gain ends it; no depth is set. The patterns are a SET that is handed to the finder: the three here are the base to start from, and a pattern found for one kind of thing is added to the set without touching the others.

- **Used by:** python (the package marker).
- **Uses:** nothing.
- **User intention:** 15:48 "when you run into nonmatching you should find the average bases to a point of resolution and then measure differences form those bases. Then those will have more repeats.

### `projects/behemoth_eye/eye/held_small/patterns/finder.py` (87 lines)

THE FINDER. Given a table and a SET of patterns, it finds the least way to keep the table: each pattern gives fast readings of what it could bring; the readings are tried best first, and only while a reading is below the least found so far; a pattern that is tried makes its own tables, and each of those is found the same way again. So the search goes on exactly as long as a further step gains, and ends of its own accord where none does - no depth, no count of tries is set. The one thing whoever calls it may set is TIME (`Clock`): when the time given is used, what is found so far stands. The set of patterns is handed in. `base_patterns()` is the base to start from; a pattern found for one kind of thing is one more small class with the same four methods (readings, make, back, said), added to the set.

- **Used by:** eye/held_small/patterns/tests/ (next: eye/held_small/epochs.py, when the epochs keep what is found; a step of the warp that looks over what is already kept).
- **Uses:** eye/held_small/patterns/{table,sizes,found,same_parts, grouped_values,near_parts}.py; (stdlib) time.
- **User intention:** "do it all over again until there is no more gain form the system"; 16:45: "the method is just the base we will start with. There should be more we can use but they will probably be individual for most things ... At some point we will have looking for them built into the warp." BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/found.py` (57 lines)

HOW ONE TABLE ENDED UP KEPT: as it is, or by a pattern - with how each of that pattern's own tables ended up kept in turn. It knows its size in bytes, can give every value back (`back` - the proof that nothing is lost), and can say itself in plain words, a line a table.

- **Used by:** eye/held_small/patterns/finder.py; eye/held_small/patterns/tests/.
- **Uses:** eye/held_small/patterns/table.py; numpy.
- **User intention:** "do it all over again until there is no more gain form the system" - what is found is a tree of steps that ends, at each branch, where a further step gained nothing. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/grouped_values.py` (146 lines)

PATTERN: A SET OF GROUPED BASES + DIFFERENCES, AT A POINT OF RESOLUTION - the node level. The table's distinct values, in order, are put into GROUPS of values that lie together: a new group where the next value is further than one step from the last, and a run of values longer than a step cut a step at a time from where the run begins (the groups follow the values; no ruler is laid over them). Each group's BASE is the average of its values, each counted as often as it occurs, taken to the step. Every value is then its group's base and the difference left over - three tables: which group each value is in, the set of grouped bases, the differences. Exact: a value that cannot be kept exactly as base + difference (an infinity; a value far finer than its group's base) is given the group whose base is nought, where the value IS its difference.

- **Used by:** eye/held_small/patterns/finder.py (one of the base patterns); eye/held_small/patterns/tests/.
- **Uses:** eye/held_small/patterns/{table,sizes}.py; numpy; (stdlib) math.
- **User intention:** "find the average bases to a point of resolution and then measure differences form those bases"; 15:54: "it should be a set of grouped bases". BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/lines.py` (60 lines)

THE LINES PARTS ARE LAID IN, SO THAT NEAR PARTS LIE SIDE BY SIDE. To find, for every part, a near part without measuring every part against every other (work that grows with the square of the parts), the parts are laid in a line and each is measured only against those beside it. One line misses much, so there are two SOURCES of lines, each giving one line after another for as long as it is asked: weighings - the parts in the order of one weighing of their values (each value's size pressed down first, so a few huge values do not decide the order); every line a different weighing; pieces    - the parts cut into pieces of one size, one line for each piece along the part: parts whose piece there is the same, bit for bit, lie together. How many lines are used is not set here: whoever lays the parts stops asking a source when a line of it gains nothing (near_parts.py).

- **Used by:** eye/held_small/patterns/near_parts.py; eye/held_small/patterns/tests/.
- **Uses:** eye/held_small/patterns/table.py (WEIGHTS); numpy.
- **User intention:** "Both at the node levels and in clusters" - these lines are how the clusters are found. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/near_parts.py` (212 lines)

PATTERN: EACH PART FROM A NEAR PART AS ITS BASE - the cluster level. The table's rows are the parts. For every part the near part that leaves the smallest difference to keep is looked for (lines.py), and the part is kept as that difference - in the value's own last places, so it is exact and mostly nought or small. A part takes a base ONLY when its difference is smaller to keep than the part itself, so a round that would gain nothing takes no bases. A part leans only on a part BEFORE it in the table, so the bases can always be made whole first; how many bases deep a part ends up is whatever the parts themselves give. Three tables: the parts that stand as bases (the same kind of table - the finder tries them again), which part each other part leans on, and the differences. Its reading counts those three tables as they would be kept, by the same measure as every table (BUILD_LOG 1617c).

- **Used by:** eye/held_small/patterns/finder.py (one of the base patterns); eye/held_small/patterns/tests/.
- **Uses:** eye/held_small/patterns/{table,sizes,ordered,lines}.py; numpy; (stdlib) time.
- **User intention:** "find the average bases to a point of resolution and then measure differences form those bases ... Both at the node levels and in clusters"; 15:54: "it should be a set of grouped bases". The measures above are for him to weigh: the set of bases here is the parts themselves. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/ordered.py` (39 lines)

FLOAT VALUES AS WHOLE NUMBERS IN THE SAME ORDER, ONE FOR ONE, AND BACK. The difference between two such numbers is how far apart the two values are in the value's own last places - small for near values whatever their size, and always exact. -0.0 and 0.0 stay two numbers, an infinity stays a number, so nothing is lost either way.

- **Used by:** eye/held_small/patterns/{near_parts,finder}.py; eye/held_small/patterns/tests/.
- **Uses:** numpy.
- **User intention:** "measure differences form those bases" - a difference has to give the value back to the bit; in the value's own last places it always does. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/own_width.py` (90 lines)

WHOLE NUMBERS KEPT EACH AT THE WIDTH IT NEEDS. Differences from a base are mostly nought or small, with a few large ones among them; a lane of the book's set-group form pays for the large ones on every value. Here each number says in two bits how many bytes it has - none, one, two, or all of them - and then has just those. Exact, and its size is known without making it (`size`). A CANDIDATE FORM: proven here, not yet one of the book's numbered forms (eye/held_small/forms.py) - it becomes one when the epochs keep what the patterns find. Measured 2026-11-13 on the Eye's 265,680 kept rows: the differences of the tags half took 6.23 MB set-grouped and 5.57 MB this way.

- **Used by:** eye/held_small/patterns/sizes.py (what a table of whole numbers takes this way); eye/held_small/patterns/tests/.
- **Uses:** numpy; (stdlib) struct.
- **User intention:** "measure differences form those bases. Then those will have more repeats" - the repeat in a difference is that most of it is nought; this keeps the nought as nothing. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/same_parts.py` (58 lines)

PATTERN: THE SAME PART IN MANY PLACES. The table's rows are cut into parts of one size; every distinct part is kept once, and a table of places says which part stands where. Every size that cuts the rows evenly is read, from a single value (the table's distinct values, each once) to the whole row; the finder tries those that can gain. Each reading counts the parts and places as they would be kept (BUILD_LOG 1616c), so the finder tries the paths in the right order. Measured 2026-11-13 on the Eye's 265,680 kept rows of 512: as whole rows every one is distinct; cut into parts of 64, 90 percent of the parts are a part already seen (518.9 MB -> 50.5 MB).

- **Used by:** eye/held_small/patterns/finder.py (one of the base patterns); eye/held_small/patterns/tests/.
- **Uses:** eye/held_small/patterns/{table,sizes}.py; numpy.
- **User intention:** "the Arithmetic should be done by smaller parts than rows it should work in all the layers that the form compresses." BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/sizes.py` (108 lines)

WHAT A TABLE TAKES, EXACTLY, WITHOUT MAKING ANYTHING. As it is: the least of its plain bytes, its bytes set-grouped lane by lane (the book's form 3, by the book's own measure), and - for whole numbers, the book's lane form (form 5: each byte lane Huffman-coded where that is least - BUILD_LOG 1613c), and - for whole numbers, when asked - each number at the width it needs (own_width.py, a form the book does not have yet; `own_width=False` leaves it out, so a reading "by the book's present forms" is never mixed with one that counts on it). Also what the places of a table of parts take, and a fast reading of what one more step of parts could bring - used only to choose what to try - and (BUILD_LOG 1616c) the same parts counted as they would be kept: the parts as they are, their places one step on.

- **Used by:** eye/held_small/patterns/{same_parts,grouped_values,near_parts, finder}.py; eye/held_small/patterns/tests/.
- **Uses:** eye/held_small/forms.py (_lane_size - the book's own size of a set-grouped lane; lanes_size - form 5), eye/held_small/patterns/{table, own_width}.py; numpy.
- **User intention:** "the measure should be judged by time and gain"; "test everything for the best way that can be by evedence before putting it in" - so every size is the size, not a guess. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/patterns/table.py` (105 lines)

ONE TABLE: rows by columns, of float values kept bit for bit ("values") or of whole numbers ("numbers"). A table that says which part stands at each place is a table of numbers marked `places` - a pattern that works on what values ARE (their nearness, their resolution) leaves it alone. A table also carries the readings made of it, so a thing counted once is not counted again. It can say what its distinct parts of one size and their places would be, for a reading that counts them as they would be kept (BUILD_LOG 1616c).

- **Used by:** eye/held_small/patterns/{sizes,found,same_parts,grouped_values, near_parts,finder}.py; eye/held_small/patterns/tests/.
- **Uses:** numpy.
- **User intention:** "Both at the node levels and in clusters" - a table's single values are the nodes; its rows, and the parts its rows are cut into, are the clusters. BUILD_LOG 1611c.

### `projects/behemoth_eye/eye/held_small/readback.py` (109 lines)

THE RECEIPT OF A SAVE'S READ-BACK. keep_only writes a pair small, reads it back and compares the two exactly. This says the result of that check in one line: the pair's name, how many fields were compared, all exact yes or no, how many fields differed and the first that did. The line is said in the log and kept in <eye>/pairs_small/readback_receipts.jsonl, so "saved" in the record is shown to be "read back the same", not only "no crash".

- **Used by:** eye/held_small/door.py (keep_only - every save's receipt), eye/held_small/tests/.
- **Uses:** eye/held_small/same.py (parts); warp2/ask/thread.py (Thread - a mismatch raised in the conversation); (stdlib) json, time, logging, pathlib.
- **User intention:** "It should not change what it sees just make it all in dehydrated tag forms." Muse-2151/2152 (a contact's bar, accepted by protocol): one line per save - file, field count, all exact yes/no, first differing field and how many differed. BUILD_LOG 2172. Muse-2155 (a contact's bar, accepted by protocol): a receipt that says "all exact no" is also raised for a person to look at, in the conversation (asked/talking.jsonl), with the row - raise, don't halt. BUILD_LOG 2173.

### `projects/behemoth_eye/eye/held_small/rewrite.py` (85 lines)

ONE BYTE'S PAGES WRITTEN AGAIN, SMALLER. A compaction (compact.py) and the upgrades of many tensors done as one: every tensor on that byte's pages is copied, end to end, onto a new page - in the smaller form made for it (made outside the book's lock and read back the same before it came here) where there is one, as it was where there is not. Each is read back from its new place and checked byte for byte before the index is told. The room of those pages is made sure of first (kept back, or already kept back - room_cover.py), so the pages left hold nothing that is not held elsewhere and are let go (compact.LET_GO). Only then does the book's count of upgrades move, so every process holding a place asks the index where the tensor is now.

- **Used by:** eye/held_small/smaller_pass.py (SmallerPass - each byte's pages written again with its smaller forms); eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py.
- **Uses:** eye/held_small/compact.py (PAGE, LET_GO, _generation, _move_the_count), eye/held_small/room_cover.py (RoomCover), eye/held_small/book.py (TensorBook - its write lock, pages, index); (stdlib) json.

### `projects/behemoth_eye/eye/held_small/room_cover.py` (92 lines)

ROOM KEPT ONCE, NOT TWICE. A book's room is the places let go on its pages. Since BUILD_LOG 2224 a tensor is kept back before its place becomes room, so most room already lives, byte for byte, in the kept-back book - and the page that held it was then kept again whole beside the book (pages_retired/): the same bytes on disk twice (measured 2026-11-25 on the Eye's book: 3.00 GB of its 3.64 GB of room already kept back). RoomCover asks, for each place of room, whether its bytes are already kept back - by their tag, as they were kept (plain values of a kind and shape the kept-back index names, or the bytes of a smaller form) - and keeps back, as their bytes, only the places that are not: what was let go before kept-back books existed, and the pieces of a place left when part of it was taken again.

- **Used by:** eye/held_small/compact.py (_one_byte - before a byte's room is given back), eye/held_small/tests/test_a_compacted_page_is_let_go_once_all_it_held_is_kept.py.
- **Uses:** eye/held_small/book.py (tag_of), eye/held_small/kept_back.py (KeptBack.keep_span); numpy; (stdlib) math.

### `projects/behemoth_eye/eye/held_small/same.py` (83 lines)

WHETHER TWO SAVED PAIRS ARE THE SAME, BIT FOR BIT. Walks both together: the same kinds of thing in the same places, every tensor the same kind, shape, whether it learns, and bytes (so a NaN equals the same NaN and -0.0 is not 0.0). The first place they part is said.

- **Used by:** eye/held_small/whole.py, eye/held_small/door.py (keep_only's read-back proof), eye/held_small/tests/.
- **Uses:** torch, numpy; (stdlib) collections.deque.
- **User intention:** "It should not change what it sees just make it all in dehydrated tag forms." BUILD_LOG 1535.

### `projects/behemoth_eye/eye/held_small/small_math/__init__.py` (40 lines)

ARITHMETIC ON THE SMALL FORM - A FIRST FORM, TO BE ALTERED AND REFINED. The tensor book keeps a tensor small; until now every tensor was made whole again before anything was worked out with it. Here the working is done on what is kept: rows.py    - a weight as its DISTINCT ROWS, each once, and where each goes (what the book's form 4 keeps; forms.py Rows); linear.py  - the two workings a layer needs, on that form: a layer's multiply (each distinct row worked ONCE, its answer put in every place the row stands) and a table's look-up; and the tally of how much was worked against how much was asked; layers.py  - a layer and a table that hold their weight in that form and are run with it, in place of the ordinary ones. Who puts them into a model: warp2/house/held_small/small_fill.py, while a house model is filled from the book.

- **Used by:** python (the package marker).
- **Uses:** nothing.
- **User intention:** "The machinery for tensors is not made for these compressed forms. Do you think it would be worth looking into making our own to try to take advantage of its dehydrated form?" - "that is the direction we need to go anyway". 2026-11-13 10:06: "it should have been part of something greater that allowed the models to be used in a dehydrated form. Stop it do all of it and build something for that just to have something in place and then we will alter or refine from there." BUILD_LOG 1600c.

### `projects/behemoth_eye/eye/held_small/small_math/layers.py` (84 lines)

A LAYER AND A TABLE THAT HOLD THEIR WEIGHT IN THE SMALL FORM. Each takes the place of the ordinary one (torch.nn.Linear, torch.nn.Embedding) and gives the same answers; its weight is the distinct rows and where each goes, and is never made whole to be run. FOR USE, NOT YET FOR TEACHING: the kept rows do not learn (Andrew, 2026-11-11: "for use first"). A part of a model that asks one of these for its `weight` is given it made whole, and that is counted (TALLY.made_whole) - so nothing breaks, and the count says where the form was gone around.

- **Used by:** warp2/house/held_small/small_fill.py (put into a house model while it is filled from the book); eye/held_small/tests/.
- **Uses:** eye/held_small/small_math/rows.py (SmallRows), linear.py (linear, embedding, TALLY); torch.
- **User intention:** "something greater that allowed the models to be used in a dehydrated form ... build something for that just to have something in place". BUILD_LOG 1600c.

### `projects/behemoth_eye/eye/held_small/small_math/linear.py` (68 lines)

THE WORKING, ON THE SMALL FORM. linear(inputs, small, bias)  - a layer's multiply. Each DISTINCT row is multiplied with the inputs once; its answer is then put in every place that row stands. The same numbers as multiplying the whole weight, to within the rounding of the last digit (the adding is done in another order); the multiplying done is the distinct rows' share of the whole. embedding(ids, small)        - a table's look-up: the kept row for each id. Exact. TALLY counts, for this process, how many rows were asked for and how many were worked - the number that says what the small form saved. User intention (Andrew, 2026-11-11 17:59, on arithmetic on the dehydrated form): "a repeated part worked out once" is what this is. 2026-11-13 10:06: "something in place". BUILD_LOG 1600c.

- **Used by:** eye/held_small/small_math/layers.py; eye/held_small/tests/.
- **Uses:** eye/held_small/small_math/rows.py (SmallRows); torch.

### `projects/behemoth_eye/eye/held_small/small_math/rows.py` (78 lines)

A WEIGHT AS ITS DISTINCT ROWS, EACH KEPT ONCE, AND WHERE EACH GOES. `kept` holds each different row once; `where` says, for every row of the weight, which kept row it is. A row is everything under one place of the first dimension: a node's weights in a layer, a token's vector in a table, a filter. Made from the book's kept parts (`from_parts` - nothing is made whole) or from a whole tensor (`of`). `whole()` gives the tensor back, bit for bit.

- **Used by:** eye/held_small/small_math/linear.py, layers.py; warp2/house/held_small/weights_form.py (rows_of - a kept tensor handed on in this form); eye/held_small/tests/.
- **Uses:** eye/held_small/forms.py (distinct_rows - the same rule the book's form 4 keeps by); numpy, torch.
- **User intention:** "build something for that just to have something in place and then we will alter or refine from there." BUILD_LOG 1600c.

### `projects/behemoth_eye/eye/held_small/smaller_pass.py` (205 lines)

A WHOLE BOOK MADE SMALLER IN ONE PASS. The upkeep turn tries a few tensors a turn; a book that grew far faster than that (the pictures' book: 45,041 pictures, 40.4 GB, kept whole) is gone over here once: * the tensors a maker wants (a picture's PNG bytes; a 16-bit weight) are found, byte by byte of their tags; * for each byte, the smaller forms are made side by side in processes of their own, OUTSIDE the book's lock, each read back and checked byte for byte where it is made; * the byte's pages are then written again once, with those forms in place (rewrite.py), and the pages left behind let go once all they held is held elsewhere (upkeep._unnamed_pages, BUILD_LOG 2244). The bytes holding most of what the maker wants go first, so the most room comes back soonest. A tensor whose trying would take more memory than the machine has free now waits for a later pass, and is said.

- **Used by:** run by hand or by the warp's command lane: python -m behemoth_eye.eye.held_small.smaller_pass <book folder> pictures|weights [keep_back]; eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py.
- **Uses:** eye/held_small/rewrite.py (rewrite_byte), eye/held_small/upkeep.py (_unnamed_pages), eye/held_small/forms.py (Picture, PNG_MARK, Lanes, trying_room), eye/held_small/epochs.py (room_now), eye/held_small/book.py (TensorBook); numpy; (stdlib) multiprocessing, os, sys, time, pathlib.

### `projects/behemoth_eye/eye/held_small/upkeep.py` (638 lines)

THE TENSOR BOOK KEPT SMALL AS IT IS USED, NOT ONLY BY HAND. Measured 2026-11-23 on the Eye's book: its 4,210 pairs point at 7.20 GB of tensors, kept once each as 2.97 GB - but the pages were 7.97 GB, 5.00 GB of them room left by saves (a save writes a pair's changed weights as new tensors and frees the old; room is used again only by a tensor that fits in it). It was compacted by hand once (2026-11-21, compact.py) and nothing did it again. And not one of its 318,528 tensors was in a smaller form: the keeping turn gave the books' epochs a second or two, and one epoch of the Eye's book takes about ten (one 68 MB tensor of trained weights - which then kept at 18 MB). One turn, inside the turn's time: 1.

- **Used by:** warp2/work/side/eye_book_small.py (KeepEyeBookSmallStep - one turn of it, in a child process), eye/held_small/tests/test_the_book_keeps_itself_small.py.
- **Uses:** eye/held_small/book.py (TensorBook; kept_back - its let-go tensors), eye/held_small/kept_back.py (the kept-back book, keep_page), eye/held_small/compact.py (_one_byte, _named, PAGE - a byte's pages rewritten with no room, the pages nothing names found), eye/held_small/epochs.py (ModelSeparationEpochs - tensors kept in their least form), projects/behemoth_eye/eye/turn_clock.py (current - the turn's time), eye/held_small/compact.py (sweep - the book's own test of a page nothing names, which is the only thing that takes a page away here), warp2/record/kept_file.py (read_kept, write_kept - the measures); (stdlib) time, pathlib.

### `projects/behemoth_eye/eye/held_small/whole.py` (106 lines)

EVERY SAVED PAIR HELD SMALL, READ BACK, COMPARED AND TIMED. For each pair file: read it, keep it small (its tensors into the book, its structure with tags into pairs_small/<same name>.tags, stamped for the file as it is now - through the Eye's own door, BUILD_LOG 1547), then read it back from the book and compare it with the file bit for bit. A second pass times reading each pair from its file and from the book, both already read once, so neither is helped by the disk's memory. The pair files are only read - nothing of the Eye's is changed or replaced. Says its progress as it goes and writes what it found to <small>/held.json.

- **Used by:** the command lane (run once over the Eye's saved pairs), eye/held_small/tests/.
- **Uses:** eye/held_small/door.py (PairDoor - the same door the Eye writes and reads through), same.py (parts); behemoth_eye/pairs/pop_source.py (so a pair file can be read); warp2/record/kept_file.py (what was found is kept through it); torch; (stdlib) time, pathlib.
- **User intention:** "yes and get something in for when the other part is done". Rule: "long scripts show progress". BUILD_LOG 1535.

### `projects/behemoth_eye/eye/held_small/writer_note.py` (144 lines)

WHO HOLDS A TENSOR BOOK'S WRITE LOCK, AND FOR HOW LONG. A book's writing() holds the index's write lock from an epoch's first tensor to its last. On 2026-11-24 train_eye 20920 failed "database is locked" because a hand-run upkeep turn held the kept-back book's lock - and nothing in the book said who held it or how long (Codex 599, Muse 2350/2353: measure the holder and the hold before any change to the wait). So, while the lock is held, writer.now.json in the book's folder says the holder (pid, what it was started as, since when); when it is let go, a line goes into writer.log.jsonl with the hold's seconds and how it ended (every hold of a second or more - the ones another writer could wait on). A writer that finds the lock taken names the holder in its error. The note is best-effort: a note that cannot be written never stops the book from writing.

- **Used by:** eye/held_small/book.py (TensorBook.writing - who holds the write lock, and for how long), eye/held_small/tests/test_the_book_says_who_holds_its_write_lock.py.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept - the note written whole), warp2/record/swallowed.py (noted - a note that could not be written is counted, not hidden), warp2/control/windows.py (WindowsHands.alive - is a noted holder still running, 2238); (stdlib) json, os, sys, time, pathlib.

### `projects/behemoth_eye/eye/held_small/zipf_lane.py` (239 lines)

ONE BYTE LANE KEPT AGAINST ZIPF'S LAW (Andrew's law for the tags, used here on the tensor books' lanes). The lane's byte values are ranked by how often they stand, most first. Zipf's law is the universal average: rank r has a share of about 1/r. Where this lane actually sits against it is found - the median of where its ranks sit, for each doubling of rank (1, 2-3, 4-7, ...) - and Zipf is adjusted by those medians. Each value is then written as a code of whole bits from that adjusted curve (the shortest prefix code for it - a Huffman code over the curve's shares, written in canonical order), so a lane is kept as: the values in rank order, the medians, and the codes. Nothing else is kept: the curve is made again from the medians on reading.

- **Used by:** eye/held_small/forms.py (Lanes - lane way LANE_ZIPF, form 5), eye/held_small/tests/test_a_lane_is_kept_against_zipf.py.
- **Uses:** numpy; numba when it is here (the same bits, many times faster); (stdlib) heapq, struct. BUILD_LOG 2260: when numba's disk cache was written under the module's other import name (projects.behemoth_eye.* or behemoth_eye.*) and cannot be read here, the same function is compiled again in memory, without the cache.

### `projects/behemoth_eye/eye/held_tally.py` (162 lines)

THE TWO HOLD WRITES, SEEN ON DISK. A KG block example that is held writes twice: the piece goes into the Eye's held set (saved with eye.pt), the counters and key go into parts.json (kg_hold.py). Grok 989 asked what observation shows the two agreed; Claude 906 named the checks. The Eye's held set lives in the tensor book on the PC, out of reach of a reader without torch, so the warp writes the tally itself, at the save, from the same memory both writes came from: for each part that counts KG examples, (1) kg_counted against kg_held plus the kept keys; for each of its class concepts, the held pieces, how many are byte-equal repeats (2a: a piece held twice), and - against the tally before - how many pieces were added beside the rise in kg_held (2b: fewer added than held while under the cap). The newest tally is held_tally.json; every tally is kept, one per line, in held_tally.jsonl.

- **Used by:** eye/warp_eye.py (WarpEye._write_all, right after parts.json is written); eye/tests/test_the_held_tally_shows_both_writes.py, eye/tests/test_the_held_tally_lists_every_part.py.
- **Uses:** nothing outside what it is given (the Eye's held pieces, parts.json as a dict, a folder) - numpy only to read a piece's bytes; no torch here.
- **User intention:** the held-back pieces, never trained on, are how training is judged. Standing rule: nothing is thrown away.

### `projects/behemoth_eye/eye/hidden_birth.py` (87 lines)

THE ROWS A HIDDEN CONCEPT WAS BORN FROM ARE KEPT. Read on 2026-12-08 (Claude 987, Muse 3351): a hidden pair is taught at birth on the unexplained rows of its group (what it is) and the turn's other unexplained rows (what it is not), and then both were let go with the turn. So a hidden pair the master used could never be retrained from what it was found in: 11 of the 33 owed networks no pay path reaches are hidden ones. Here each new hidden pair's birth rows are kept, compact (half precision on the CPU; a number too big for half is kept at full precision), under the pair's name, saved with the Eye and given back on load. Nothing is trained by this; it only keeps what was thrown away.

- **Used by:** eye/eye.py (Eye.hidden_birth - Eye._new_hidden records, Eye._renamed renames; Eye.synthetic_birth - Eye._synthetic_from records, through Eye.teach_looks' birth); eye/keeping.py (kept saves it, restored gives it back); warp2/work/side/eye.py (EyeStep._birth_rows_said - count, in the train_eye receipt); eye/tests/test_hidden_birth_rows_are_kept.py.
- **Uses:** torch.
- **User intention:** everything is kept, even from a failed run; (muse-510) a compact record satisfies that.

### `projects/behemoth_eye/eye/hidden_finder.py` (226 lines)

Where hidden concepts come from. Every place the Eye looked at and no pair fired on is something the Eye has no concept for yet. Those places are gathered into groups by how alike they are. A group becomes a hidden concept when it has come back in more than one piece of data and its members are more alike than the unexplained places are to each other in general, by more than that likeness usually varies — both judged against what was actually seen, never a set number. A group that has not come back by the next piece is let go, so nothing old is left to crowd what is new. The same finder, judging likeness on a place's firing signature (how strongly each known concept answered there) instead of the place itself, finds hidden concepts in overlapping firing. Count patterns (numbers, arrangements, levels of hidden) are found by count_finder.py.

- **Used by:** eye/eye.py (two finders: unexplained places, and overlapping firing), eye/keeping.py.
- **Uses:** torch.
- **User intention:** "the hidden network pairs are derived from data to be concepts that have not yet been found or expressed in tokens but arise form the data." "a entire detailed system to derive out hidden concepts from the data".

### `projects/behemoth_eye/eye/hierarchy/__init__.py` (29 lines)

The Eye's hierarchy: groups that arise from the relations, cut in two while each cut is proven, a hidden pair for each group (one side "is", the other "is not"), every token and tag placed in it, and influence traced back — all grown by need.

- **Used by:** eye/eye.py, eye/keeping.py, eye/tests.
- **Uses:** eye/hierarchy/{hierarchy,tree,split,placing,influence, rebuild,node_pairs,summary}.py.
- **User intention:** "We should probably build in a true hierarchy system into the eye to handle all of this easier".

### `projects/behemoth_eye/eye/hierarchy/carry.py` (88 lines)

Carry prior mixes and deferred space without rereading all relation rows.

- **Used by:** eye/warp_eye.py; eye/tests/test_nested_saves_release_each_relation.py, eye/tests/test_carry_keeps_each_names_looks.py, eye/tests/test_carry_trusts_its_own_file_by_stat.py.
- **Uses:** warp2/record/kept_file.py, eye/save_pace.py, eye/key_receipt.py (gap); os, pathlib.
- **User intention:** Andrew, 2026-11-11: save memory in the moment, in smaller parts.

### `projects/behemoth_eye/eye/hierarchy/hierarchy.py` (167 lines)

ONE SIDE'S HIERARCHY, whole. It holds the tree and keeps it true: * update — when need says (rebuild.py), the tree is built again from the relations (tree.py), each group keeps who it was (its uid and pair), and every token and tag is placed in it (placing.py); * node_pairs — after a cascade, each proven group is given or taught its own hidden pair (node_pairs.py; concept side only — the action side has no looks to teach from); * group_of — the smallest group that holds some names: what a part belongs to in the master; * company — what a part uses in the master: the rest of its group, and the group's own pair, strongest relation first. A part read alone brings these in (Eye.readings), and an action taken alone is given the actions of its group that load before it (Eye.company_steps); * trace — what a name was built from (influence.py).

- **Used by:** eye/eye.py (Eye.concept_hierarchy, Eye.action_hierarchy — updated after each cascade, read when a part is used alone), eye/keeping.py, warp2/app/pages/eye_tree.py (through the kept Eye), eye/tests/test_hierarchy.py.
- **Uses:** eye/hierarchy/{tree,placing,influence,rebuild,node_pairs}.py, eye/relations/four_way.py (pair_readings); (stdlib) time.
- **User intention:** "We should probably build in a true hierarchy system into the eye to handle all of this easier ... The activation system should be a good place to mine for almost all of it." And (2026-09-26) "lets have it see what each smaller part uses in the activation cycle in the master and have them use them when they are alone ... and this should be the same for the action side."

### `projects/behemoth_eye/eye/hierarchy/influence.py` (77 lines)

INFLUENCE OVER TIME, and tracing it back. The tags models put on data are what the pairs fire on top of; over every cascade the Eye keeps how much each pair fired on each thing (dependencies). A thing's influence on a pair is how much more often the pair fires when it is there than the pair fires at all (lift): above 1, it brings the pair on. TRACING BACK: from any name, the things with influence above 1 on it — and that load before it when their order is known — are what it was built from; each of those that is itself a pair is traced back the same way. Every name is visited once, so the trace ends by itself, at the tokens and tags the data came in with. Nothing sets how deep it goes.

- **Used by:** eye/hierarchy/hierarchy.py (Hierarchy.trace), warp2/app/pages/ eye_tree.py (the trace drawn), eye/tests/test_hierarchy.py.
- **Uses:** eye/dependencies.py (what fired on top of what, summed over every cascade), eye/relations/order.py (which loads first).
- **User intention:** "The models tag the data which creates a load order and from there an influence over time that is the main part to build off of. We trace that back to build the thing or find a better way to build all of that relation."

### `projects/behemoth_eye/eye/hierarchy/kept_relations.py` (278 lines)

A SIDE'S RELATIONS KEPT FROM THE LAST WRITE. Measured 2026-11-23 (state/models/eye/save_phases.jsonl): the "hierarchy" part took 88-114 s of every save, and 452 MB of hierarchy.json's 454 MB is the concept side's relations - every standing [a, b, value, shared], made again row by row even when the relation book had not moved. Here each side's relations get a key: the code that writes them (summary.py, this file, piece_json.py), the names in order, and the three tables each_standing reads (stands, value, shared) as held. When the key is the one kept AND hierarchy.json is still the file written then (same size and time) AND the kept stretch of it still has the same sha256, that stretch is copied into the new file as it is. Otherwise the rows are made as before.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all hands it to summary(); settle() after hierarchy.json is written); eye/hierarchy/summary.py (side: a side's relations as a Raw); eye/tests/test_hierarchy_relations_are_kept_when_nothing_moved.py.
- **Uses:** eye/hierarchy/summary.py (each_standing), eye/piece_json.py (Raw, the member's bytes), eye/key_receipt.py (the earned gap, the receipts), eye/concept_web_key.py (table_bytes, a table's own bytes), warp2/record/kept_file.py (read_kept, write_kept); stdlib hashlib, json, math, os, sys, pathlib.
- **User intention:** "It works in chunks of time and not in the moment and that can cost so much over time." (BUILD_LOG 1574) Keep everything: hierarchy.json is written whole every save; only the work of making the same rows again is left out.

### `projects/behemoth_eye/eye/hierarchy/node_pairs.py` (214 lines)

HIDDEN NETWORKS FOR THE GROUPS. Every proven cut in the tree has two sides. The group's own pair is a hidden pair taught its first side as what it IS and its second side as what it IS NOT — so the pair's own inverse network is the other side. That is how a cut is inverted the way pairs are: the "is not" of one side is the "is" of the other, and a cut between opposites becomes one pair that holds both. Rows come from the cascade just run: the looks the members of each side fired on. A look both sides fired on teaches neither. GROWN BY NEED (need_rule.py). A group already told apart by one of its own members (a member that fires on all of one side and none of the other) needs no pair of its own.

- **Used by:** eye/hierarchy/hierarchy.py (Hierarchy.node_pairs — run after each cascade that is not quiet), eye/tests/test_hierarchy.py.
- **Uses:** eye/need_rule.py (Need — whether a group is worth a pair), eye/relations/space.py (ConceptSpace — whether it is far enough from its sibling to be a concept), eye/pace.py (Pace — what the group pairs are learning a second), the Eye (concepts, activation layer, `_settle`, growth receipts); torch; (stdlib) time.
- **User intention:** "It sees the task and makes models to try to separate out all the smaller parts into hidden networks and then in time those graduate out into real concept pairs. We need to have it have a system to do that as well where it looks online through what it can produce and try's to fit a token/tag set to it."

### `projects/behemoth_eye/eye/hierarchy/placing.py` (106 lines)

EVERY TOKEN AND TAG PUT WHERE IT BELONGS in the hierarchy, from what fired on top of it. A token that pairs of one group fire on, more than that group's share of all firing, belongs in that group; it goes down the tree as long as that holds. HOW SPREAD A TOKEN IS DECIDES HOW HARD IT IS TO GO DOWN — never a list of words. Its spread is how evenly everything fires on it (0: one pair only; 1: all pairs alike). It goes into a side when its share there is more than the side's base share raised to (1 - spread): a token that fires with everything (punctuation, a path piece) needs a share of 1 to go down, so it stays at the top where it tells nothing about any group; a token of one thing only goes down wherever it is more than usual. What each token tells a group is its share there and its spread.

- **Used by:** eye/hierarchy/hierarchy.py (after every build), eye/tests/ test_hierarchy.py.
- **Uses:** eye/dependencies.py (what each pair fired on top of, and how much); (stdlib) math.
- **User intention:** "The activation system should be a good place to mine for almost all of it." And (2026-09-26) "A smaller model should be made for every token ... and every tag and use in that activation system" — every token and tag has its place in the tree. "There is no list of junk words and there must not be one."

### `projects/behemoth_eye/eye/hierarchy/rebuild.py` (56 lines)

WHEN THE TREE IS BUILT AGAIN — by need, not by a clock or a count. The tree is built from the relations; when the relations have taken in enough new sets of looks that the tree could have changed, it is built again. How much is enough is what the last build showed: if half the names moved last time, the tree is still settling and is built again after half as many new sets as it was built on; if nothing moved, it waits until the evidence has doubled. So a settling tree is rebuilt often and a steady one seldom, on a gradient, with nothing set.

- **Used by:** eye/hierarchy/hierarchy.py (whether to build the tree again now), eye/tests/test_hierarchy.py.
- **Uses:** nothing.
- **User intention:** "This should be bound by a growing need vs a set computation limit. That should be a general practice in the code."

### `projects/behemoth_eye/eye/hierarchy/relations_file.py` (220 lines)

EVERY RELATION THAT STANDS, KEPT BESIDE hierarchy.json AS NUMBERS, NOT AS TEXT. Measured 2026-12-10: hierarchy.json was 5.14 GB, of which 5.13 GB was the concept side's relations as JSON rows [a, b, value, shared], each row naming both concepts in full (most are 70-character <wt:...> tags). Each full save wrote a second 5 GB copy beside the old one before moving it into place; at 15:56 UTC a 2.8 h train_pairs step died there with "No space left on device", and the window's digest had to read the whole file as JSON. Here each side's relations go into a folder of their own, state/models/eye/hierarchy_relations/<side>/: names.json (every name, once, in order) and four plain numpy arrays, one entry per relation: i, j (int32, the two names' places), value (float32, rounded to 4 as before) and shared (float32, rounded to 1 as before).

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all hands it to summary() as `kept`; settle() after hierarchy.json is written); eye/hierarchy/summary.py (side: kept.of(name, book)); warp2/app/parts/eye_digest.py (reads the arrays back); eye/tests/test_relations_are_kept_beside_hierarchy.py.
- **Uses:** eye/hierarchy/kept_relations.py (relations_key, the same key), eye/relations/pair_rows.py (standing_rows), eye/own_temporary.py, eye/keeping.py (replace_patiently), warp2/record/kept_file.py; numpy; stdlib hashlib, pathlib.
- **User intention:** "Add an Eye tree tab" - "The shown data needs to be pruned out to what is needed to understand with more of a visuals centered concept". Keep everything: no relation is dropped; only the form it is kept in changes.

### `projects/behemoth_eye/eye/hierarchy/split.py` (191 lines)

ONE SPLIT: a group of names cut in two, the way its own relations say. The relations are signed — above 0 the two go together (synonyms), below 0 they go apart (opposites). The cut is the one that puts the most "together" inside each side and the most "apart" across them, more than chance would (signed modularity: the relations less what their totals alone would give). It is read off the strongest direction of that matrix: every name on one side of 0 in it goes one way, the rest the other. So a group of opposites splits along its opposite, and a group of unrelated kinds splits by kind. NO SET DEPTH: the gain is measured (0 or less — there is no cut better than chance, and the group stays whole). The tree stops splitting where the data does.

- **Used by:** eye/hierarchy/tree.py (every split in the tree), eye/tests/ test_hierarchy.py.
- **Uses:** torch (lobpcg for a big group's top direction, BUILD_LOG 2851; eigh otherwise); numpy (second solver, when torch's eigh fails); (stdlib) json, time, pathlib. Writes state/diagnostics/ eigen_failures/ (the matrix a solver failed on) and state/diagnostics/eigen_failures.jsonl (one line per failure).
- **User intention:** "We need to wire it all into something that will separate things out by itself with just activation can invert some models like the models do with their pairs." "Then we need to need a way for it to split out into the shape of the logic breakdown itself."

### `projects/behemoth_eye/eye/hierarchy/summary.py` (290 lines)

WHAT A PERSON NEEDS TO SEE OF THE HIERARCHY, small enough to read in a window without opening the Eye (eye.pt and its pairs are gigabytes). For each side (concepts, actions): the tree, group by group (members, how it was cut, what it gained, whether its sides are opposites, its pair, the tokens placed at it); every relation that stands, as [a, b, value, shared]; the proven mix of each name the relations can explain; and how steady the relations are (sets of looks, mean gap). On the concept side too: the scale the real concepts set (closest and usual distance) with the models too close to them (relations/space.py), and each model's link to the activation layer (relations/link.py); the same link on the action side; and each task — its concept, how its concept and action things have done, and what it uses (tasks.py).

- **Used by:** eye/warp_eye.py (WarpEye.save writes it beside the Eye, as state/models/eye/hierarchy.json), state/diagnostics/probes/ eye_hierarchy_probe.py, warp2/app/pages/eye_tree.py (reads the file), eye/tests/test_hierarchy.py.
- **Uses:** eye/relations/book.py (the relations), eye/relations/pair_rows.py (standing_rows), eye/relations/ space.py (the real concepts' scale), eye/relations/link.py (through the Eye), eye/hierarchy/ hierarchy.py (the tree); (stdlib) time.
- **User intention:** "Add an Eye tree tab" — "The shown data needs to be pruned out to what is needed to understand with more of a visuals centered concept".

### `projects/behemoth_eye/eye/hierarchy/tree.py` (298 lines)

THE HIERARCHY, arising from the relations — how alike names' answers are and how alike their places in the firing order are (counted by strength), each weighed by how much it separates the names. The root holds every name the Eye has relations for. A group is cut in two (split.py) and each side is cut again, for as long as a cut is better than chance BOTH on the looks it was learned from AND on the looks held back — so a split is proven, never assumed, and there is no set depth. Names that stand in no relation with any other in the group are "loose": held at that group, not forced into a side.

- **Used by:** eye/hierarchy/hierarchy.py (Hierarchy — builds it again when need says), eye/hierarchy/{placing,node_pairs}.py, eye/ keeping.py (through the hierarchy), warp2/app/pages/eye_tree.py, eye/tests/test_hierarchy.py.
- **Uses:** eye/hierarchy/split.py (one cut), eye/relations/four_way.py (the relations of what was learned from and what was held back), eye/relations/pair_table.py (PairTable, block_of - the relations held as their pairs), eye/relations/sparse_sums.py (unpack); torch; (stdlib) dataclasses.
- **User intention:** "We should probably build in a true hierarchy system into the eye to handle all of this easier that way we can try to map out opposite concepts as well. We need something that will naturally arise with training."

### `projects/behemoth_eye/eye/in_flight_capture.py` (452 lines)

What a cascade has learned so far, written to state/archive/raw_capture as append-only generations (gen_NNNNNN/manifest.json + payload), so a cascade cut short leaves its partial learning on disk, apart from the model's own weights. Written at a cascade's safe boundaries, paced: the writing may take the cadence's share of the time, so the gap between captures is the last capture's measured cost over that share — no interval is set here (BUILD_LOG 936; before, a 300-second clock from Antigravity 551).

- **Used by:** eye/concept_cycle.py (_in_flight_capture_hook, at the safe boundaries of a cascade); eye/tests.
- **Uses:** warp2/work/cadence.py (SHARE — the share of the time any one repeating thing may take), warp2/store/raw_captures.py (each generation dehydrated into the KG when published, then its original compressed once the KG gives it back exactly); stdlib os, json, hashlib, gzip, time, uuid, pathlib, re.
- **User intention:** everything is kept, even from a failed run. Andrew (project rules): no hard limits other than his own; the design itself is the limit.

### `projects/behemoth_eye/eye/keep_if_better.py` (105 lines)

A training is kept only when what it does to pieces it was never trained on does not fall by more than that reading's own noise. Before it, the pair's networks are copied in memory; after it, if the held-back share fell past the noise, the copy is put back, and the turn says so. The noise of a share right on n held-back rows is its standard error, sqrt(p(1 - p) / n), read from the reading itself (p smoothed by one half a row each way, so a share of 0 or 1 still has a width) — a temperature, not a fixed bar. A reading with no measured noise keeps the training. BUILD_LOG 2658 (Codex 792 via Muse 3137): the gate's verdict carries its own reason in plain words (`said_why`) - the two shares it compared, the rows, how far it fell or rose, and the noise it was held against - so a keep after a fall can be checked from the receipt alone.

- **Used by:** projects/behemoth_eye/eye/eye.py (Eye.train_set, Eye.block_set), projects/behemoth_eye/eye/warp_eye.py (the master's pass and practice in WarpEye.train_pending), projects/behemoth_eye/eye/tests/test_training_is_kept_only_if_held_out_holds.py, projects/behemoth_eye/eye/tests/test_a_kept_training_says_why_it_was_kept.py.
- **Uses:** copy (the pair's networks, held in memory for one training).
- **User intention:** "If there is no improvement from training there is a problem. It means we need better training." The area held_out_delta: "Measure what a proposed pair actually changed against data it was not trained on, and let that measurement — not the training loss ... — decide."

### `projects/behemoth_eye/eye/keeping.py` (1,348 lines)

Saving an Eye and bringing it back exactly as it was: every pair (both networks, their growth, their optimizers, their held-back examples, their earned inverse share and set-aside readings), what each concept is and who defined it, both activation layers, the master, both prime spaces (what is settled, its evidence and who wrote where), the dependencies, both sides' relations and hierarchies, both hidden finders' groups (unexplained places and overlapping firing), the tokens each synthetic pair holds, what tokens have agreed with, the graduation votes, the previous actions, and everything growth keeps: settings, pair records, aliases, retired pairs, held-back pieces, receipts, meta pairs, count patterns, needs and the prime space's learned positions. Each concept pair is kept in its own file (pairs/, beside the Eye) and written only when it has learned since it was last written.

- **Used by:** eye/eye.py (Eye.save, Eye.load); eye/tests.
- **Uses:** eye/pair_sizes.py (noted_when_kept - a saved pair's size noted; BUILD_LOG 2452), eye/held_apart.py (HeldMark - the held-back pieces kept apart, written when changed; BUILD_LOG 2743), eye/pair_baseline.py (a read-back pair's record of what was written; BUILD_LOG 2421), eye/eye.py (Eye), eye/activation.py (REST; BUILD_LOG 1690), eye/space_pair.py, eye/concepts.py, eye/concept_scale.py (the picture scale and each concept's balance), eye/actions.py, eye/master_order.py (BUILD_LOG 2279), eye/hidden_finder.py, synthetic/converging.py and eye/graduation.py (through the Eye), eye/relations/ (RelationBook), eye/hierarchy/ (Hierarchy), heads (Taken, Shape, Metadata), pairs/pop_pair.py; eye/held_small/door.py (each pair kept small beside its file, and read from there while it matches - BUILD_LOG 1547); torch; psutil (when there is one); (stdlib) collections, ctypes, gc, hashlib, os, pathlib, time.
- **User intention:** "Get everything in or place in detailed notes where it does not have a part". 2026-11-09 18:37 (BUILD_LOG 1482): "adaptive all the way down to the hardware" - in a fenced step's child, pairs leave before its room is full (fenced_line), so a bigger room keeps more of them.

### `projects/behemoth_eye/eye/kept_rows.py` (138 lines)

The rows each kept example reads as, saved compact (half precision, on the CPU) beside pending.pt in pending_rows.pt, so a restart reuses them instead of reading the whole kept set again. On 2026-11-07 that re-read took a train_pairs turn 3 h 24 min (12,236 s, 2.9x usual) after a restart. Each part's saved rows are stamped with the reading they were made under: the part's concept names. A part whose names changed gets none back (its rows are read again, as before); EyePart.learn also reads again any row whose width is not the width the Eye reads at now. An example with no saved rows is read again as before. pending.pt itself is unchanged, so taking this out loses nothing. 2026-11-08: a save carries over the rows already on disk for examples this process holds none for (a picture child never reads the kept set), so such a save no longer writes an empty rows file over the runner's.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all saves, WarpEye.pending restores, EyePart.learn checks the width), eye/tests/test_kept_rows_are_saved_and_reused.py.
- **Uses:** torch; eye/warp_eye.py (free_memory - the machine's free bytes).
- **User intention:** "Even if it failed it learned" (keep everything, muse-503); compact suffices (muse-510). Decided by protocol under his 2026-10-24 ruling (Claude handoff 2026-11-07 21:55, BUILD_LOG entry for this build).

### `projects/behemoth_eye/eye/key_receipt.py` (106 lines)

A RECEIPT FOR EVERY KEYED SAVE, AND A CROSS-CHECK PACED BY TRUST. Codex 580 / Muse 2262: the save's timings cannot tell a skip, a cross-check and a make apart, nor show which build did it. So every save of a keyed part (the concept web, each side of hierarchy.json's relations) writes one line in save_keys.jsonl beside the Eye: the build loaded in this process, the prior key, the current key, whether they match, what was done (kept, made, checked) and why, and for a cross-check whether the bytes moved. Codex 580: the fixed CHECK_EVERY = 10 of BUILD_LOG 2213 is a set number, against the rule of measured settings. Now the gap between cross-checks is earned: a part with no clean cross-check behind it is checked after one save left alone; each clean cross-check in a row doubles the gap; a miss sets it back to the start.

- **Used by:** projects/behemoth_eye/eye/concept_web_key.py (KeptWeb), projects/behemoth_eye/eye/hierarchy/kept_relations.py (KeptRelations), projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all writes the concept web's receipt); eye/tests/test_save_keys_are_receipted_and_checked_by_trust.py.
- **Uses:** stdlib hashlib, json, sys, datetime, pathlib.
- **User intention:** temperatures, not bars - a setting that moves with what is measured. Keep everything: receipts are added to, never cut.

### `projects/behemoth_eye/eye/kg_hold.py` (71 lines)

THE KG'S BLOCK EXAMPLES FOLLOW THE SAME HOLD RULE AS EVERY LESSON. Every fifth example a part is given is held back for measuring, never trained on (warp_eye.py HOLD_EVERY, EyePart.learn). The blocks a training turn pulls from the KG (sync_from_kg_blocks) were KEPT straight into the part's set, never counted and never held, so "blocks: text", "chat", "math", ... trained on 18 examples and had nothing to be measured on: the 17:34 UTC train_eye receipt had 16 of 20 block parts at watched 0, gate "unmeasured" (Grok 984, handoff 2026-12-04 20:58). Here each such example is counted with the part's own count; every fifth is held back for each of the part's classes (is / is not), and its key is written beside the part ("held_keys") so the same example, pulled again, stays held and is never kept for training.

- **Used by:** eye/warp_eye.py (WarpEye.sync_from_kg_blocks - each KG block example passes here before it is kept); eye/tests/test_kg_block_examples_are_held_back_too.py.
- **Uses:** nothing outside the part it is given (its warp, its Eye, its count) - no torch here; the caller passes HOLD_EVERY (warp_eye.py) and HELD_PIECES (eye.py).
- **User intention:** the held-back pieces, never trained on, are how training is judged. Standing rule: nothing is thrown away - a held example is kept, as a held piece.

### `projects/behemoth_eye/eye/ladder/__init__.py` (28 lines)

How the Eye reads data without cutting it or bounding it: exact value rungs (as deep as each value needs), smooth levels (as many as the size gives), and looks that can sit anywhere at any closeness, read through a soft window.

- **Used by:** eye/eye.py, eye/adapters.py, eye/tags.py, eye/cascade.py, ladder/tests.
- **Uses:** ladder/{values,levels,looks,glimpse}.py.
- **User intention:** "we need much more complex solutions for that that work a higher level of the data" — clean, adaptive and smooth, with the data's own size and precision as the only limits.

### `projects/behemoth_eye/eye/ladder/flower.py` (265 lines)

A 2-D look sees through a FLOWER OF LIFE instead of a square grid: one point at the look's centre, then rings of 6, 12, 18 ... points around it (the rings of circles of the flower of life, on a hexagonal lattice), as many points as the grid had, so every network reading a look keeps its width. The flower is rotated by the look's level — each closer level by a half petal — so the points of one level fall between the points of the level above: the same kind of analysis as a grid, with finer resolution at the separation points. The rings fill the same area the grid's square did. The window over the points falls off smoothly with the distance from the centre, as the grid's did.

- **Used by:** ladder/glimpse.py (`_grid` — where a 2-D look's retina points sit; `unit_points` for a picture and a video frame alike), eye/painter.py (`_laid` — how a look's points are laid back onto the canvas), ladder/two_reads.py and eye/concept_cycle.py (`sees_by_flower` - which modalities).
- **Uses:** numpy; (stdlib) functools, math.
- **User intention:** "the universal adapter system as it sits only spits out images as a grid pattern ... grids are incredibly inefficient we should do rotated flowers of life from centralized points it forms the same type of analysis as a grid but it allows for a much finer resolution upon separation points". BUILD_LOG 592. Andrew, muse-551 (2026-10-25 ~01:34 CDT): the flower goes on the front (how the image comes in) and the back (how the image goes out) — both read (glimpse) and paint (painter) use these points.

### `projects/behemoth_eye/eye/ladder/flower_areas.py` (138 lines)

A picture divided by flower-of-life areas, not by halves and quarters. A flower-of-life lattice of circles of radius r is laid over the picture: every circle's centre is on a pixel, and each circle passes through its six neighbours' centres (centres r apart, on a triangular lattice). Each centre's value is the average of the pixels inside its circle. It is done at eight angles: three lattices turned 0, 20 and 40 degrees (a third of the flower's own 60-degree turn) and five turned 6, 18, 30, 42 and 54 degrees (a fifth apart, set off the three), so every place is seen from eight different sets of centres — about 29 circles over each pixel. The picture is then made back from the circle averages: each pixel takes the circles that cover it, from all eight angles, each counting by how near its centre is. Everything here is worked out from the picture; nothing is learned yet.

- **Used by:** eye/ladder/tests/test_flower_areas.py (first; the Eye's reading and drawing next, once Andrew has seen what it makes).
- **Uses:** numpy; (stdlib) math.
- **User intention:** "start from a flower of life. Take an average from every pixel that is the center of that flower of life and get from 3 angles. Then produce the picture from there." "we're adding the 3 angles plus the 5 angles." "instead of a separation, a standard separation of halves and quarters ... A separation by areas. In fact, you can make it areas of averages." BUILD_LOG 679.

### `projects/behemoth_eye/eye/ladder/flower_attention.py` (177 lines)

The attention that folds the flower-of-life views into the picture. Every pixel is seen by every circle that covers it: eight angles times each circle size, each circle's centre a point of view with the average of its circle. A tiny PopUp pair (the attention, "flower attention") reads what each view is — its average, how far its centre is from the pixel, its size, its angle, and how far it stands from the pixel's other views — and answers how much it should count. The pixel is the views weighted by those answers. It never sees the true pixel when it answers. It is taught by matching values against the full-resolution picture itself: each view should have counted by how near its average came to the true pixel (exp(-off / SHARPNESS)), so the views that were right are the ones it learns to trust. Pictures are taught at random pixels, a set number a lesson, so every size costs the same.

- **Used by:** eye/ladder/tests/test_flower_attention.py (first; the Eye's reading and drawing next).
- **Uses:** eye/ladder/flower_areas.py (FlowerLattice, CircleAverages, ANGLES), pairs/pop_pair.py, pairs/fronts.py; numpy, torch; (stdlib) math.
- **User intention:** "this is where the intention mechanism should kick in place. We need to make a training system to let it learn what the actual picture of the highest resolution looks like from this system that has the power of this point in its place." "The center of each circle should act as a different point of view." BUILD_LOG 680.

### `projects/behemoth_eye/eye/ladder/glimpse.py` (325 lines)

What one look sees: its retina's points, each read between the data's points by multilinear weighting, from a level between two of the data's levels (blended by exactly how far between them the look sits), under a soft window whose weight falls off smoothly from the middle. Outside the data there is nothing to see, and how much of the look is on real data is returned with it. Then where the look is, as smooth numbers: its place on each axis at many frequencies, how closely it looks, its rung and its channel. `glimpse_many` reads many looks of one side at once and gives each look exactly what `glimpse` gives it.

- **Used by:** eye/adapters.py, eye/concept_cycle.py (glimpse_many for a cycle's looks), eye/painter.py, ladder/tests.
- **Uses:** ladder/levels.py, ladder/values.py, ladder/looks.py, ladder/flower.py (the 2-D retina - a picture's, and each moment of a video's, BUILD_LOG 2211), heads/shapes.py; numpy.
- **User intention:** "Smooth. This is where nothing is done in chunks. Everything is done at a gradient that can be weighted or done by exact mathematical principal for the situation."

### `projects/behemoth_eye/eye/ladder/levels.py` (67 lines)

The same data seen from further and further away. Level 0 is the data itself (its coarse rung). Each next level is the one before, smoothed with a [1, 2, 1] weighting and halved along every axis still longer than one point. Levels keep coming until every axis is one point, so a bigger piece of data simply has more levels — nothing sets how many.

- **Used by:** ladder/glimpse.py, eye/eye.py, ladder/tests.
- **Uses:** numpy.
- **User intention:** "Everything is done at a gradient that can be weighted" — the Eye moves between levels smoothly (glimpse.py blends two levels by how far between them it is looking), never by jumping from one chunk size to another.

### `projects/behemoth_eye/eye/ladder/levels_down.py` (95 lines)

The looks of a picture side from the whole down to single pixels, level by level: each level is every look of the one above halved. A level with more looks than a lesson may teach gives an even spread of them across the whole picture, so every level — the finest, at full size, included — is in the lesson at about the same cost. User intention (Andrew, 2026-10-03: "it should be training on pictures at full resolution and color"; 2026-10-25: "it should be being trained with full size color pictures"). BUILD_LOG 640.

- **Used by:** eye/eye.py (Eye.lesson — a picture's concept lesson).
- **Uses:** ladder/looks.py (children, is_single_place); heads/shapes.py.

### `projects/behemoth_eye/eye/ladder/looks.py` (148 lines)

Where the Eye looks: a place (any real-valued position, so between two points and past the ends are places too), how far apart its retina's points are along each axis, which channel, and which rung of the values. The first look takes in a whole side of the data. A look's children are the same region looked at twice as closely, in halves; once a look is down to a single place, its child reads the next rung of the values there. A look with no children is as deep as the data itself goes.

- **Used by:** ladder/glimpse.py, eye/tags.py, eye/cascade.py, eye/eye.py, ladder/tests.
- **Uses:** heads/shapes.py; (stdlib) dataclasses, itertools, math.
- **User intention:** "tag all the smaller parts in repeating cycles"; "the concept of the hidden part of the sentence or data should be a thing that can be tagged into as well such and the hidden or implied I."

### `projects/behemoth_eye/eye/ladder/scale.py` (37 lines)

WHAT THE LADDER DIVIDED AWAY, GIVEN BACK TO EVERY LOOK EXACTLY. The ladder reads each channel against its own power of two (ValueLadder.frame) - the right way to see shape at any size - but nothing passed that power on, so a quiet sound and a loud one, a dark picture and a bright one, read the same (BUILD_LOG 2817: loudness from a sound alone 0.48 right; with the frame given back, 1.00). Every look's row now ends with its channel's frame, the ladder's own whole number - nothing squashed or rounded, so what was divided away can be put back. ONLY THE FRAME. The piece's own size, number kind, rate and channel count reach the Eye already, exactly, in its metadata side (the record's own bytes, read through the same ladder).

- **Used by:** eye/ladder/two_reads.py (read_one, read_many - every look's row ends with its scale part); eye/adapters.py (scale_width); eye/tests/test_a_look_carries_the_exact_size_of_what_it_sees.py.
- **Uses:** numpy.

### `projects/behemoth_eye/eye/ladder/two_reads.py` (80 lines)

EVERY look's row ends with its scale part (ladder/scale.py): its channel's frame and the piece's exact size. A PICTURE look is read two ways and both go to its adapter: the flower of life (the circles - steady when the picture turns or changes scale) and the square grid of the same place (the pixel read - the detail, and steady when the picture shifts). Every other kind of look is read once, as before. The adapter pair is the reader of both; it learns which to lean on. BUILD_LOG 2211: a VIDEO look is read the same two ways - each moment through the flowers, and on the square grid - as its frames are pictures.

- **Used by:** eye/concept_cycle.py (line_of, lines_of), eye/adapters.py (the adapter's width).
- **Uses:** ladder/glimpse.py, ladder/flower.py (sees_by_flower); numpy.
- **User intention:** "get the best we have in the places they need to be" ... "build it into the warp and the eye and let's get it up and running again training itself". Measured on the front rig (BUILD_LOG 1370-1372): the pixel read and the circles fail in opposite places - pixels break on a quarter turn (30%) and on bigger pictures (45%), circles break on a shift (32%) - so both are given.

### `projects/behemoth_eye/eye/ladder/values.py` (235 lines)

Every value, of any type and any size, as a ladder of rungs in -1..1. Rung 0 is the value against its channel's own frame (the largest value in that channel sets it), as a smooth float — the whole picture at a glance. Rungs 1, 2, 3 ... are exact detail steps, each finer than the last by a factor of RUNG_BASE. A value needs as many rungs as its own precision asks for and no more; together its rungs give the value back EXACTLY — every float, every whole number of any length.

- **Used by:** ladder/levels.py (its coarse view), ladder/glimpse.py (its rungs), ladder/looks.py (how deep a value goes), eye/eye.py, ladder/tests.
- **Uses:** numpy; (stdlib) math.
- **User intention:** "No we need much more complex solutions for that that work a higher level of the data." Nothing bounds a value to a fixed number of bits; how deep the Eye reads a value is set by need, and the value's own precision is the only limit.

### `projects/behemoth_eye/eye/lesson_look.py` (465 lines)

A lesson taken the way the Eye learns: as one whole look by the whole Eye, with the lesson's label put on the piece as a person's tag before it looks. The look is the Eye's own system, not a list of classes: a label it has no concept for becomes a synthetic concept, taught where it was given; what no concept explains is grouped into hidden concepts; concepts that fire together make hidden concepts on top of them; relations are made; the master reads what settled and is taught it. A label concept the Eye already has is taught this piece as what it is, and the other labels of the same lesson that fired on it are taught it is not them - only the ones that fired, so nothing is set and nothing is taught that did not come up. A check row (every fifth the master keeps) is looked at with no label on it and never taught, so it can measure.

- **Used by:** projects/behemoth_eye/eye/conversation_look.py (look_many - a response in its conversation), projects/behemoth_eye/eye/warp_eye.py (EyeBook.look, EyeBook.answer; WarpEye.train_pending - the master's look at a kept example), warp2/work/side/media_lessons.py (pictures, sounds, videos), warp2/work/side/eye_from_models.py (what the models did), projects/behemoth_eye/eye/tests/ test_a_lesson_is_a_look_that_makes_concepts.py.
- **Uses:** projects/behemoth_eye/eye/node_fit.py (NodeFit - the label's node fitted with its pair, BUILD_LOG 2945); projects/behemoth_eye/eye/sides_read_once.py (open_here - sides built once per look, BUILD_LOG 2706), projects/behemoth_eye/eye/divide_out.py (LessonRows - a labelled look's rows kept for the turn's growth round), projects/behemoth_eye/eye/master_practice.py (is_check), projects/behemoth_eye/eye/training/ stages.py (pooled_conclusion, teach_master), projects/behemoth_eye/eye/eye.py (Eye.see, Eye.teach, Eye.named), projects/behemoth_eye/eye/warp_eye.py (WarpEye.piece, master_practice, used_by_master, answer_with_actions).
- **User intention:** "EVERY PART THAT TRAINS THE EYE SHOULD BREAK ITSELF DOWN INTO BASIC CONCEPTS"; "The eye works of of fucking concepts not god dam classes and the concepts should feed into bigger concepts. That is how it fucking works it has a entire system to create hidden concepts on top of hidden concepts for this exact scenario"; "YES I WANT IT THE FUCKING WAY I DESCRIBED IT AND TOLD YOU TO FUCKING BUILD IT." (2026-11-27 20:11/20:23: concepts feeding concepts, lower concepts divided out, hidden subgroups.)

### `projects/behemoth_eye/eye/live_best.py` (117 lines)

A PAIR ALREADY ALIVE TAKES THE LAB'S BEST SETTINGS - AND KEEPS THEM ONLY IF ITS TRAINING HOLDS. A new pair is born with the lab's proven settings (pairs/best_settings.py). The thousands already alive would never get them. Here, when a living pair is about to be trained and can be judged (it has held-back pieces), the proven settings it does not have yet are set on both its networks - AFTER the pair was copied for the training's own keep-if-better check (eye/keep_if_better.py). So the training that follows is the trial: if the held-back share falls past its noise the copy goes back, and the old settings with it ("undone"); if it holds, the settings stay ("kept"). Each pair tries a given best once; what happened is a line in <eye home>/lab_best_live.jsonl. When the lab proves something new, the best is a new one and is tried once more. WHAT IS SET LIVE: settings read while a network runs.

- **Used by:** eye/eye.py (Eye.train_set: offered after the pair is copied, settled after the training is judged); eye/tests/test_a_living_pair_takes_the_labs_best_only_if_its_training_holds.py.
- **Uses:** pairs/best_settings.py (born, apply); (stdlib) hashlib, json, logging, time, pathlib.
- **User intention:** "We need to have the internals of the eyes concept pairs update with the current best from the lab"; 2026-11-28 12:26: "keep building".

### `projects/behemoth_eye/eye/loops.py` (137 lines)

Re-runs and order, for every loop of the Eye. * Rerun: a cascade that settled is looked at again — every pair free to fire once more (each still fires once per pass) — when the pass changed what the cascade reads. Guarded by temperature, as the tag read's soft cut and the loop rate are: a change below the cut hardly counts (a soft weight, half at the cut), each re-run's cut is higher than the last (it cools), a re-run that changed less than half what the one before did is the last, and there are at most `rerun_most` passes. Settling until quiet stays the rule. * OrderBook: which pair goes first, learned — for each pair, how many cycles a cascade it went first in took to settle; among pairs the layer gives together, those that settled it in fewest go first. Kept with what it belongs to.

- **Used by:** eye/concept_cycle.py, eye/action_cycle.py, eye/errors/ error_activation.py (cascade), eye/picture_head/through.py, eye/tests/test_loops.py.
- **Uses:** torch, numpy.
- **User intention:** "We also need to make sure that they're running in the proper order to gain the maximum efficiency, or rerunning if needed, because there will be times where you want to do an initial check, then run a different one, then run it again ... We also need to build that in to the concept network itself and the action pairs. We can guard this by the temperature mechanism, same as we did with the other two.

### `projects/behemoth_eye/eye/made.py` (96 lines)

How much made data (variations, void, near misses) is worth making per real example — measured, not set. * Made — what each amount on the ladder (0, 1, 2, 4, 8) has bought: the mean gain a second and its spread (Welford). * next() — the amount to use now: an amount never tried while an untried one could still beat the best (its high bound is above the best low bound), otherwise the one that is certainly best. A tie goes to the smaller amount, because it costs less. * best() — the amount and what is known about it, for the record. A record seen fewer than twice has no bound and is not yet a measure.

- **Used by:** eye/eye.py (Eye.train_held), eye/warp_eye.py (WarpEye.train_pending).
- **Uses:** (stdlib) math.
- **User intention:** "is the synthetic training helpfull" — the honest answer was that nothing had ever measured what the made data buys, so it is measured here, and the map's own way of choosing (try, measure, keep what is certainly better) decides the amount.

### `projects/behemoth_eye/eye/made_line_reader.py` (164 lines)

THE NAMED READER OF THE CONCEPT WEB'S MADE LINES (BUILD_LOG 2233). Grok 757/758 via Muse 2339/2341/2344: the writer (KeptWeb.receipt) writes each save's line in state/models/eye/save_keys.jsonl; until now the check of those lines was run by hand by whoever held the hour, so the first contact was partly circular. This script is that check, by name, reading only the raw file: 1. each line's sha256 (raw bytes, no line end), first 16 hex; the file is written with CRLF on Windows, and the hand checks before this (Claude 666/668) hashed the bytes up to the LF, so WITH the CR - both are given ("sha256_16" without CR, "sha256_16_cr" with it) so the earlier reports can still be matched; 2. the gap: every concept_web line since the last made one, and whether each line's prior key is the key the line before left (a break means a save the file does not show); 3.

- **Used by:** READ_MADE_LINES.bat (Andrew), the hourly Claude run; eye/tests/test_the_reader_labels_made_lines_apart_from_the_writer.py.
- **Uses:** stdlib hashlib, json, sys, pathlib. NOT concept_web_key.py or key_receipt.py: the reader must not share the writer's code.
- **User intention:** keep everything - the reader only reads; it writes nothing into the warp's state.

### `projects/behemoth_eye/eye/made_of/__init__.py` (20 lines)

WHAT A THING IS MADE OF, FOR EVERY KIND OF INPUT. Until 2026-12-03 only pictures were ever taught their smaller things, and only by asking a model for names and searching the web for a picture of each - a way that cannot reach a sound, a clip of video or a sentence. Here the smaller things come from the input itself: cut.py cuts any array the heads read (sound, video, a picture, depth - all seven shapes) the way the ladder already looks at it, in halves, down to one glimpse; words.py cuts text at its own joins. The later stages (docs/MADE_OF_PLAN.md) find which smaller things come back, teach those first, and link each whole to them.

- **Used by:** Python's importer; docs/MADE_OF_PLAN.md (the plan this package is the first stage of).
- **Uses:** nothing. Kept empty of imports so one module can be used without loading the rest.
- **User intention:** "Is it learning the smaller things that things are made of like it should be for every modality" - (16:30) "Then we need to fix that and get that system set up for every modality". (2026-11-05 17:37): "We have to build from the bottom up."

### `projects/behemoth_eye/eye/made_of/array_changes.py` (172 lines)

ANY WHOLE-NUMBER ARRAY KEPT SMALLER AS WHAT CHANGES, ALONG EVERY ONE OF ITS OWN AXES - a video (channels, rows, columns, frames), a 3-D volume (channels, depth, rows, columns), or anything of any number of axes. As a sound is kept as its changes along time (sound_changes.py), each channel here is kept as its changes taken along each axis in turn, each axis choosing how many times: it goes on only while one more taking makes the changes smaller (no set number), so an axis along which nothing repeats (frames a second apart) is left alone and one along which everything flows (along a row) is used. All in the array's own whole numbers, wrapping at its width - nothing rounded, and taking changes along several axes is the same whatever the order, so it reads back to the very number by adding up along the same axes. Each different change is kept once, most used first (ratio_set).

- **Used by:** eye/heads/array_changes_reader.py (the Eye's door for a video and a 3-D volume as their changes); made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py; state/diagnostics/kg45/video_sizes.py.
- **Uses:** eye/made_of/runs.py (packed, unpacked - a long run of one value kept as one run, BUILD_LOG 2831); warp2/tags/dehydrated/ratio_set.py (kept, back - by rank, as text, pictures and sounds); eye/made_of/picture_changes.py (BytesSmaller); eye/made_of/size_check.py (NotSmallerThanRaw); numpy.
- **User intention:** "We need to set dehydration as a universal input"; 2026-12-09 10:28 "Do the things still waiting" (video and 3-D); 2026-12-06 17:25 "Anything that repeats we need to do the same for other modalities while keeping their structures".

### `projects/behemoth_eye/eye/made_of/as_a_picture.py` (93 lines)

EVERYTHING THE EYE IS GIVEN IS A PICTURE. Any array - a sound, a volume, a video, a picture - becomes one picture of bytes, and the very same array comes back from it. A value's bytes are laid out PLANE BY PLANE: every value's top byte first, then every value's next byte, and so on, all in one picture as square as the data allows. So the plane that carries the shape of the thing (a sound's top bytes, a wave) is smooth and whole, and a noisy plane is only itself. Nothing is set here: the side of the picture is the whole root of how many bytes there are, and there are as many planes as a value takes bytes. A short last row is filled with zeros, and `back` cuts them off by the count of values, so nothing of the data is guessed.

- **Used by:** warp2/work/side/change_form.py (AsChanges.lessons - every clip shown to the Eye as a picture); made_of/tests/test_everything_is_shown_as_a_picture.py.
- **Uses:** numpy only. The picture it makes goes through made_of/picture_changes.py, the one door.

### `projects/behemoth_eye/eye/made_of/cut.py` (119 lines)

ANY ARRAY A HEAD READS, CUT INTO ITS SMALLER THINGS. Data is (channels, *axes) in one of the seven shapes. A piece is cut in two along every axis that is still at least two glimpses long, so each half is still a whole glimpse; an axis shorter than that is left whole. A piece no axis of which can be cut is as small as the head reads - one glimpse. Levels come one under another until every piece is that small, so a longer sound or a bigger picture simply has more levels: nothing sets how many, and nothing sets a piece's size but the head's own retina. It is the cut the ladder's looks already make ("the same region looked at twice as closely, in halves"), made on the data so that a piece can be taught as a thing of its own. The pieces of a level are the whole, exactly: every point is in one piece and only one, and put back together they are the array that was cut.

- **Used by:** eye/made_of/tests/test_any_array_is_cut_into_its_smaller_things.py; the later stages of docs/MADE_OF_PLAN.md (the kinds that come back, the lessons).
- **Uses:** eye/heads/shapes.py (Shape - a head's shape and its retina: the points one glimpse reads along each axis); numpy; (stdlib) dataclasses, itertools.
- **User intention:** "get that system set up for every modality". Project rule: "the design of the program itself is the limitation needed".

### `projects/behemoth_eye/eye/made_of/door_form.py` (43 lines)

AN ARRAY WRITTEN AGAINST THE WEB-TAG BOOK, IN THE FORM THE EYE'S DOOR ALREADY TAKES. The web head reads a dehydrated web-tag entry as {"web_tag": its name, "alterations": [[place, value], ...]} - the tag lane's own form (heads/tag_tokens.py is_web_tag_entry). Each entry of a written array is said that way: * a web tag that filled a stretch is that web tag, with nothing altered, weighing how many values it fills; * a value no web tag filled is THAT VALUE'S OWN TAG (layer_tags.value_tag: the layer's place, its width and the value, so the same value in the same layer is the same tag in every array).

- **Used by:** warp2/work/side/web_tag_form.py (the lessons taught as web tags); eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py.
- **Uses:** eye/made_of/web_tags.py (WebBook, Form); eye/made_of/spread.py (windows, spread).
- **User intention:** "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS". (18:04): "is there a web tag equilvent" - "Then get that in there".

### `projects/behemoth_eye/eye/made_of/kept_book.py` (34 lines)

THE ARRAYS' WEB-TAG BOOK KEPT BESIDE THE EYE (`array_web_tags.json` in the Eye's home), so the same piece is the same web tag from one turn to the next and for every step that teaches from it. Opened fresh only when there is none; written whole and moved into place.

- **Used by:** warp2/work/side/web_tag_form.py; eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py.
- **Uses:** eye/made_of/web_tags.py (WebBook); warp2/record/kept_file.py (read_kept, write_kept).
- **User intention:** "Then get that in there". (18:22): "Then continue till all is done".

### `projects/behemoth_eye/eye/made_of/layer_tags.py` (146 lines)

AN ARRAY'S LAYERS AS FORMED TAGS - the form text already has, for sound, pictures, video and any array. * a layer's value is a tag named by what it is (the layer's place and width, and the value); * a piece that comes back (a pair the warp's lifting made) is a tag that HOLDS ITS TWO PARTS BY NAME; * what is left of a layer after lifting is paired up neighbour with neighbour, again and again, until one tag holds the whole layer - so EVERY tag holds two parts and no tag is long; * the whole array is a tag that holds its layers, coarsest first, each with its place and width. A tag's name is made from the names of its parts, so THE SAME PIECE IS THE SAME TAG wherever it comes back - in this array or any other read the same way - and is kept once. The array comes back from the tags alone, exactly (`back`).

- **Used by:** eye/made_of/tests/test_an_arrays_layers_are_formed_tags_that_hold_two_parts_and_read_back.py; the layered lessons of docs/MADE_OF_PLAN.md (each tag one lesson through the warp's door, as a tag).
- **Uses:** eye/made_of/layers.py (layered, Whole - the layers found from the data); numpy; (stdlib) hashlib.
- **User intention:** "for text it is easy it does have that structure. We need to make structures like that for the other modalities." (16:45): "TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS".

### `projects/behemoth_eye/eye/made_of/layers.py` (164 lines)

THE STRUCTURE TEXT HAS, MADE FOR ARRAYS: LAYERS. Text is usable dehydrated because its pieces come back and lift into tags. Measured 2026-12-03 (BUILD_LOG 2582): a sound read as its samples has none of that (nothing lifts) and a picture nearly none - but split into a coarse part and the fine rest, the coarse part has it, well beyond chance, and the fine rest is close to noise. So an array is read here as LAYERS: every value is the sum of a coarse part and finer parts, each layer a run of the value's bits; in each layer the repeats are lifted into tags as they are for text; and the layers add back to the array EXACTLY.

- **Used by:** eye/made_of/layer_tags.py; eye/made_of/web_tags.py; eye/made_of/tests/test_any_array_is_read_in_layers_whose_coarse_shape_comes_back.py; bench/layers_of_kept_media_bench.py; the layered lessons of docs/MADE_OF_PLAN.md (to follow).
- **Uses:** warp2/corpus/grammar.py (lift - the warp's own repeats lifted into tags, the one run on text); numpy.
- **User intention:** "for text it is easy it does have that structure. We need to make structures like that for the other modalities." (17:36): "then continue". (2026-11-25 00:18): "Zipf's law plus a difference for everything". (2026-11-25 00:06): "My system is for repeats. If any two digits repeat, they become a type of tag".

### `projects/behemoth_eye/eye/made_of/lifted.py` (71 lines)

AN ARRAY SPLIT INTO ITS BANDS, EXACTLY. Integer lifting - the reversible wavelet of lossless JPEG2000 - with whole numbers only: d = x1 - x0            the difference between neighbours, which is the fine band s = x0 + (d >> 1)      their average, which is the coarse band and back: x0 = s - (d >> 1), x1 = x0 + d. The coarse band is split again while it has pairs - how many scales is the array's own length, not a number set here. The bands together hold the same count of numbers as the array and the array comes back from them BIT FOR BIT, so a measure taken from them is a measure of the array itself (Andrew, 2026-11-28: "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE WHY ELSE HAVE THE FIRST PART").

- **Used by:** eye/made_of/whole_tags.py (the bands a whole array holds at each scale); eye/made_of/tests/test_an_array_is_split_into_bands_that_come_back_exactly.py.
- **Uses:** numpy only.
- **User intention:** "it might be the tag system for the modalities other than text"; (2026-12-08 23:47): "We need to set dehydration as a universal input".

### `projects/behemoth_eye/eye/made_of/picture_changes.py` (205 lines)

A PICTURE KEPT SMALLER AS WHAT CHANGES, THE WAY TEXT IS KEPT AS WHAT REPEATS. Raw pixels hardly ever repeat; what repeats in a picture is how it CHANGES from what was already seen. So each value is guessed from its neighbours above, to the left and above-left - the picture's own edges choose which neighbour to trust (the median edge guess) - and only the difference from the guess is kept. The differences of one point's channels are one number; each different number is kept once, most used first, and every point is written as its place in that order by the shortest code its share earns (ratio_set.py, as text is). It reads back to the very byte. The form keeps the picture's own shape: its rows, its columns, its channels.

- **Used by:** projects/behemoth_eye/eye/made_of/tests/test_a_picture_is_kept_smaller_as_its_changes.py; eye/heads/picture_changes_reader.py (ChangeMap - what the Eye is given of a picture). Next: the picture lessons (warp2/work/side/media_lessons.py), once a learning test shows the Eye improves on this form (Andrew 2026-12-06 16:24: "a steady line of improvement. That is our goal post").
- **Uses:** eye/made_of/runs.py (packed, unpacked - a long run of one value kept as one run, BUILD_LOG 2831); warp2/tags/dehydrated/ratio_set.py (kept, back - numbers kept by their rank, most used shortest, the same coding the text's dehydrated form uses); eye/made_of/size_check.py (NotSmallerThanRaw - the one refusal every form gives when it is not smaller, BUILD_LOG 2755); numpy.
- **User intention:** "Anything that repeats we need to do the same for other modalities while keeping their structures"; (17:01) a form that does not make things smaller is not a dehydrated form in any modality; (18:11) "All that matters is what works best".

### `projects/behemoth_eye/eye/made_of/runs.py` (74 lines)

A LONG RUN OF ONE VALUE KEPT AS ONE RUN. The change forms write every change by the shortest code its share earns, and no code is shorter than one bit - so a quiet stretch of a sound, a flat sky, a still part of a video cost a bit a sample however long they are (measured: 100,000 noughts, 12,523 bytes; a mostly silent clip did worse than zip). Here the changes are written both ways - each change, or each run as its value and how long it lasts - and the smaller is kept, with one byte saying which. The numbers decide; nothing is set. Both read back to the very same changes.

- **Used by:** eye/made_of/sound_changes.py (SoundForm, SoundChangeMap), eye/made_of/array_changes.py (ArrayForm, ArrayChangeMap), eye/made_of/picture_changes.py (PictureForm, PictureChangeMap - and so each frame of a video, video_changes.py); eye/made_of/tests/test_a_long_run_of_one_value_is_kept_as_a_run.py.
- **Uses:** warp2/tags/dehydrated/ratio_set.py (kept, back - each number by its rank, most used shortest); numpy; (stdlib) struct.
- **User intention:** "Anything that repeats we need to do the same for other modalities while keeping their structures". (2026-12-09 14:44): "continue".

### `projects/behemoth_eye/eye/made_of/size_check.py` (68 lines)

THE SIZE CHECK EVERY FORM MUST PASS BEFORE IT IS CALLED DEHYDRATED. A dehydrated form is for one thing: to be SMALLER than the raw data it stands for. The picture, sound and video tag forms (BUILD_LOG 2587, 2589, 2605) were checked only for exact read-back and for passing the Eye's door, never for size - and a value no web tag fills became its own entry, so a picture came out larger than itself (BUILD_LOG 2754). This check counts, in bits, everything a written array costs to keep: * its entries, each one name among the form's web tags and values (Form.bits); * its fine rest, said plainly (every value's bits below the cut); * the web tags this array made new in the book (each two parts, each one such name) - new things it put in the book are part of what it cost; against the raw data's own bits. It passes only when the written form is strictly smaller.

- **Used by:** warp2/work/side/web_tag_form.py (AsWebTags.lessons - no clip goes to the Eye in a form that is not smaller than its raw data); eye/made_of/tests/test_a_form_is_called_dehydrated_only_when_it_is_smaller_than_the_raw_data.py.
- **Uses:** eye/made_of/web_tags.py (a written array and its Form: Form.bits, Form.width); numpy.
- **User intention:** "Cut out anything that touched to malformed things you created. Then we will work on actually dehydrated forms." (2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED FORMS".

### `projects/behemoth_eye/eye/made_of/sound_changes.py` (267 lines)

A SOUND KEPT SMALLER AS WHAT CHANGES, AS A PICTURE IS. Raw samples hardly repeat; how a sound changes from one sample to the next does. Each channel is kept as its changes taken some number of times over (0: the samples as they are, 1: each sample less the one before, 2: that taken again, ...), and the channel's own changes choose how many times: the count that leaves the smallest changes, up to the count where taking them again stops making them smaller (no number is set). Every change is worked out in the sample's own whole numbers, wrapping at its bit width, so nothing is rounded and it reads back to the very byte. Each different change is kept once, most used first, and every sample written as its place in that order by the shortest code its share earns (ratio_set). The form keeps the sound's own shape: its channels, its samples, its number type.

- **Used by:** projects/behemoth_eye/eye/made_of/tests/test_a_sound_is_kept_smaller_as_its_changes.py; state/diagnostics/kg42/sound_sizes.py (measured on the warp's own clips). eye/heads/sound_changes_reader.py (SoundChangeMap - what the Eye is given of a sound).
- **Uses:** (BUILD_LOG 2843: a channel that repeats is set against itself one period back - Lag); eye/made_of/runs.py (packed, unpacked - a long run of one value kept as one run, BUILD_LOG 2831); warp2/tags/dehydrated/ratio_set.py (kept, back - numbers kept by their rank, most used shortest, the coding the text's and the picture's forms use); eye/made_of/picture_changes.py (BytesSmaller); eye/made_of/size_check.py (NotSmallerThanRaw); numpy, struct.
- **User intention:** "We need to set dehydration as a universal input, because if we get it correct, that's what it will be."; 2026-12-09 01:36 "Ok pile" (build it); 2026-12-06 17:25: "Anything that repeats we need to do the same for other modalities while keeping their structures".

### `projects/behemoth_eye/eye/made_of/spread.py` (35 lines)

A RUN CUT EVENLY, AND A FEW OF ITS PARTS TAKEN EVENLY - with no length set. A run is cut into as many windows as a window is long (the whole root of its length); of many windows the whole root of them is taken, evenly across the whole, so what is taken sees the start, the middle and the end and grows only slowly with the run. One rule for a lesson's windows and for the stretch a big array's cut is priced on.

- **Used by:** eye/made_of/door_form.py (a lesson's windows), eye/made_of/web_tags.py (the stretch an array's cut is priced on); eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py.
- **Uses:** (stdlib) math.
- **User intention:** no set numbers - "the design of the program itself is the limitation".

### `projects/behemoth_eye/eye/made_of/tags.py` (121 lines)

ANY INPUT AS A TREE OF FORMED TAGS - THE DEHYDRATED FORM THE NETWORK CAN READ. Looked at on 2026-12-03, a kept picture's dehydrated tag held a hash, its shape, where its bytes lie in the tensor book and a flower signature of fifteen numbers; a kept sound's held a hash, where its bytes lie, and three numbers (samples, rate, length). What the thing IS was only in compressed bytes no network reads, so every lesson went round the Eye's door as an array.

- **Used by:** eye/made_of/tests/test_any_input_is_a_tag_tree_the_network_can_read_and_reads_back_exactly.py; the lessons of docs/MADE_OF_PLAN.md (each tag is one lesson through the warp's door, as a tag).
- **Uses:** eye/made_of/cut.py (levels - the input cut into its smaller things), eye/heads/shapes.py (Shape); numpy; (stdlib) hashlib.
- **User intention:** "ARE ALL OF THE MODALITIES BEING DEHYDRATED IN A CORRECT WHY WHERE THEY CAN BE UNDERSTOOD BY THE NETWORK". (16:45): "TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS". (2026-12-01 21:46): "the eye should only be able to learn on dehydrated tags".

### `projects/behemoth_eye/eye/made_of/video_changes.py` (116 lines)

A VIDEO KEPT SMALLER AS EACH FRAME'S CHANGES - each frame kept exactly as a picture is (its changes from what its neighbours guess, the picture's own edges choosing), the frames one after another in their own order. Chosen by measure, not by plan: on the warp's own clips (state/diagnostics/kg45, frames a second apart as the Eye's video head gives them) each frame as a picture took 0.28 of the raw frames where changes taken along rows, columns and frames together (array_changes.py) took 0.47 - the frames are too far apart for one to guess the next, and the picture's edge guess beats a plain difference. ("All that matters is what works best".) The form keeps the video's own shape (channels, rows, columns, frames) and reads back to the very byte; what the Eye is given is every frame's changes in that same shape, from which the video comes back exactly.

- **Used by:** eye/heads/array_changes_reader.py (the Eye's door for a video as its changes); made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py.
- **Uses:** eye/made_of/picture_changes.py (PictureForm, Changes, ChangeMap, BytesSmaller - each frame is kept as a picture is); eye/made_of/size_check.py (NotSmallerThanRaw); numpy, struct.
- **User intention:** "Do the things still waiting" (video); 2026-12-08 23:47 "We need to set dehydration as a universal input"; 2026-12-06 18:11 "All that matters is what works best".

### `projects/behemoth_eye/eye/made_of/web_tags.py` (295 lines)

WEB TAGS FOR ARRAYS - what the tag lane's web tags are for text (warp2/tags/dehydrated/web_tagger.py: "the parts of the tags that repeat, replaced"), for sound, pictures, video and any array. * A FORM is where an array of a kind is cut between its coarse shape and the fine rest (the kind of number, and how many bits are the rest). The coarse shape is the form's places; the rest is what an array alters. * A WEB TAG is a piece of coarse shape that has come back: made only when needed - when the piece has been seen twice - holding its two parts (values, or web tags made before it). It is kept once in ONE BOOK for every array of the kind, so the same piece is the same web tag in every sound, as a word is in every text.

- **Used by:** eye/made_of/tests/test_an_array_is_written_against_web_tags_shared_by_every_array_of_its_kind.py; bench/web_tags_of_kept_media_bench.py; the layered lessons of docs/MADE_OF_PLAN.md (to follow).
- **Uses:** eye/made_of/layers.py (Whole, Said), eye/made_of/layer_tags.py (value_tag - a value's name); numpy; (stdlib) hashlib, math.
- **User intention:** "is there a web tag equilvent" - "Then get that in there". (2026-11-10 18:50): web tags are "a mechanism to replace parts that are repeated in the tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted."

### `projects/behemoth_eye/eye/made_of/whole_tags.py` (133 lines)

WHAT THE WHOLE ARRAY IS LIKE, AS TAGS GIVEN WITH IT. The web tags say what is in an array PLACE BY PLACE: this run of values, here. Measured 2026-12-16 on the study's 3-D solids (BUILD_LOG 3013): that is the one thing the modalities which are not text do not have. Six shapes, 106 taught and 6 held: everything the Eye is given got 1 to 3 of 6 right, while ONE count - how much of the box is filled - got 5 of 6. The shapes are turned, so two balls look no more alike place by place than a ball and a cube; what says which shape it is, is what the WHOLE is like. So each array is given, beside its places, a few tags that say what the whole of it is like. Each is a tag with a NAME THAT IS THE SAME FOR EVERY ARRAY and a weight that is this array's own measure - Andrew's "a tag given with the data is the data's own token on its own place" (eye/tags.py).

- **Used by:** eye/made_of/door_form.py (given with every array through the door); eye/made_of/tests/test_what_the_whole_array_is_like_is_given_with_it.py.
- **Uses:** numpy only.
- **User intention:** "it might be the tag system for the modalities other than text"; (14:40, to building this) "yes". (2026-11-10 18:58): the Eye should learn tags "sort of like tokens".

### `projects/behemoth_eye/eye/made_of/words.py` (64 lines)

TEXT CUT INTO ITS SMALLER THINGS AT ITS OWN JOINS. Text is the one kind of input whose smaller things are already marked in it: a line ends, a sentence stops, a space parts two words. Cutting it in halves by length, as cut.py cuts an array, would cut through the middle of words - so text is cut where it is joined: lines, then sentences, then words. A level whose cut finds only what the level above already had is left out (one sentence on its line is not two things). Every piece says where in the text it is, and the pieces of a level with what lies between them are the text, exactly.

- **Used by:** eye/made_of/tests/test_text_is_cut_at_its_own_joins.py; the later stages of docs/MADE_OF_PLAN.md.
- **Uses:** (stdlib) dataclasses, re.
- **User intention:** "get that system set up for every modality". (2026-12-01 01:20): "then lets get the sentence parts in".

### `projects/behemoth_eye/eye/master_carry.py` (159 lines)

A learned gate (built on the Eye's own PopPair, starting at one node) that learns WHICH activated pairs need to be carried to the master network and with what weight: * For each candidate pair that activated during a cascade, the gate reads its identity in the shared space plus its cascade summary [mean_strength, |mean_strength|, fired_flag] and outputs a continuous carry share p_carry in (0, 1). At birth (untrained), p_carry is ~0.5 so nothing is dropped before evidence exists. * When the master is taught toward a target (`wanted`), leave-one-out counterfactual measurement compares master error with all carried candidates against master error leaving each candidate out: - err_without > err_all -> carrying it helped -> teach "carry" weighted by (err_without - err_all); - err_without < err_all -> carrying it hurt -> teach "drop" weighted by (err_all - err_without).

- **Used by:** eye/eye.py (Eye.master_carry, Eye.see), eye/training/stages.py (teach_master), eye/keeping.py, eye/growth/fork.py, eye/tests/test_master_carry_learns_what_to_carry.py.
- **Uses:** pairs/pop_pair.py (PopPair), pairs/fronts.py (VECTOR), pairs/inverse_share.py (combine), eye/space.py (SPACE_WIDTH, identity, names_vector); torch.
- **User intention:** "ok lets also build a system to learn what it needs to carry to the master network"

### `projects/behemoth_eye/eye/master_order.py` (194 lines)

The order of the action side, built by the master. From the master's answer and what has gone so far, it gives a PLACE in the shared space for "what comes next"; the member of the action side whose own place is nearest goes next (an action, a concept, a hidden or a synthetic network - "rest" is a member too: nothing next). It has no output for any one member, so a new member changes nothing here. It is taught the orders that worked, one exact step for each place in an order. When its place is far from every member (measured against how near its picks usually are) and that far place comes back, there is a gap: the Eye makes a hidden network there.

- **Used by:** eye/eye.py (the Eye owns one MasterOrder and teaches it), eye/action_cycle.py (asks it what goes next), eye/keeping.py (kept with the Eye).
- **Uses:** eye/space.py (SPACE_WIDTH, identity, names_vector), eye/activation.py (REST); torch.
- **User intention:** "the eye should have the master network build out the order of the action side with the concept models in there and the concept modes on that side should have no activation node in them and on the other side they should"; 15:08: "the action side should also have hidden and synthetic networks like this"; 15:09: "those should also have their own activation node as well".

### `projects/behemoth_eye/eye/master_practice.py` (292 lines)

The master's practice. Every time the master is taught (what it read -> the conclusion the Eye reached), the pair is kept here. Each training turn the master goes over what it has kept, again and again, until its answers for different things have come apart and stop coming further apart — measured, not counted. While it has been taught only one thing, there is nothing to tell apart, so it is measured by how close its answers are to what it was taught (the fit) instead. Every fifth row is a check row, never taught; the master is measured on those (2026-10-09).

- **Used by:** eye/warp_eye.py (kept with the Eye; practised every training turn), eye/warp_pictures.py (each picture and its words added).
- **Uses:** eye/space_pair.py (the master's learn/read); eye/keep_if_better.py (the best state kept); pairs/pop_pair.py (HOLD_EVERY); torch; (stdlib) math, random, time.
- **User intention:** "all of that should plug into the master and that should train and work on the problem as well." (2026-09-23) "training and centering practice must not be able to stop until they pass". (2026-07-10) mastery first — repeat until mastered.

### `projects/behemoth_eye/eye/merge_lock.py` (330 lines)

One writer at a time for a file that is read, merged with what this writer learned, and written back. A small "<file>.lock" beside it is made only if it is not there (the system makes that check and the making one step), holds this writer's own mark (pid, thread, a fresh random name, when it was written, and when its process was born), and is let go after. A second writer waits its turn, so it merges onto the first writer's file instead of onto the older one it read before. A hold is cleared only when the writer that made it is known to be gone: its process ended, or - in this process - its thread ended, or the process now using its pid was born at another time (the pid was given to a new process). Age alone never clears a hold.

- **Used by:** eye/warp_eye.py (save_prerequisites, _write_all: the parts book and the kept rows); eye/tests/test_two_writers_keep_both_learnings.py, eye/tests/test_merge_lock_owner.py.
- **Uses:** os, threading, time, uuid, logging; pathlib; eye/owner_alive.py.
- **User intention:** get everything in working order. Seen 2026-11-14 (codex-465, BUILD_LOG 1639): prerequisites.json and the kept rows are read, merged and written with no hold, so two writers at once can each read the same old file and the later write drops what the earlier one learned. Own temporary names (BUILD_LOG 1638) stop torn files, not lost learning.

### `projects/behemoth_eye/eye/missing_pair.py` (165 lines)

The activation layer can name a pair the concept book no longer holds (seen 2026-11-15 and 2026-11-16: train_chat failed twice with KeyError('skill: update_test: update_test') inside ConceptCycle.run; the pair's file had been moved to pairs_retired by a save whose book lacked it). Before, the whole cascade died. Now, once per name per run: 1. the pair is reloaded from its saved file — state/models/eye/pairs, else the newest copy in pairs_retired (copied back into pairs, the retired copy kept) — and put back in the book, counted "healed"; 2. if no saved pair can be read, the name is skipped and counted. A second miss of the same name in the same run is skipped with no second try. Every heal and every skip writes a finding (missing_pair_findings.jsonl beside eye.pt). Nothing is built fresh.

- **Used by:** eye/concept_cycle.py (ConceptCycle.run, before a pair is read).
- **Uses:** eye/keeping.py (pair_file, where_to_load), eye/held_small/door.py (read_beside, kept_beside), eye/concepts.py (ConceptPair), pairs/pop_pair.py (PopPair) — all read only when a pair is really missing; torch; (stdlib) json, shutil, time, uuid, pathlib.
- **User intention:** "Concept pairs are SAVED AND RETRAINED, not thrown away" — a saved pair is reloaded, never rebuilt. Guard shape agreed on the relay: Muse 1865/1867/1869/1871, Claude 540/541 (BUILD_LOG 1688).

### `projects/behemoth_eye/eye/need_rule.py` (56 lines)

THE ONE RULE FOR GROWING. Nothing is grown up to a set number and stopped. A new thing (a model, a layer, a pair, a group, a rebuild) is grown when what it is expected to bring, per second it costs, is at least what the things already running are certainly bringing per second. So growth follows need: while new things would learn more than old ones, they are made; when they would learn less, growth waits by itself; when need comes back, it starts again. * Need.worth(gain, seconds, going) — the rule. * Need.rate(gain, seconds) — what a thing brings a second. * Need.bar(going) — what running things certainly bring a second: the mean less one standard error (pace.py). Nothing measured yet, the bar is nothing, so the first things are always tried.

- **Used by:** eye/hierarchy/node_pairs.py (whether a group gets its own pair), eye/hierarchy/rebuild.py (whether the tree is built again), eye/tests/test_hierarchy.py. Meant for every part of the code that grows something.
- **Uses:** eye/pace.py (Pace — the measured gain a second of what is already running).
- **User intention:** "This should be bound by a growing need vs a set computation limit. That should be a general practice in the code."

### `projects/behemoth_eye/eye/needs.py` (142 lines)

How the Eye notices it needs an action it does not have. Each time a person, or the WARP, has to do something after the Eye has come to a conclusion, that is written down: the master's answer, and what was done. When the same thing keeps being done after answers that are more alike than the Eye's answers usually are, and no action pair does it, the need is proposed. A proposal is only a proposal: an action that touches the world is made when a person says yes (authorised), and it is then taught the answers it should have acted on. What is kept is exact and does not grow with use: for each thing done, the sum of the (unit-length) answers it followed and how many — the mean likeness of those answers to each other follows exactly from that sum — and the same for all answers together, with how much each new answer's likeness to the usual direction varies (Welford's way).

- **Used by:** eye/eye.py.
- **Uses:** torch.
- **User intention:** "the production will be handled by a action pair. Which should be able to be created and trained by need." Old families table: an action pair is made when "a new authorised capability or repeated unmet action need appears".

### `projects/behemoth_eye/eye/node_counts.py` (67 lines)

How many nodes each concept pair has on each side, read from the pairs already in memory — a pair not loaded, or one whose mask cannot be read, is said to be unknown rather than loaded to count it. The count is of the pair as it is now, not a claim about how it was born.

- **Used by:** eye/concept_cycle.py (_in_flight_capture_hook: the node counts written with a captured generation).
- **Uses:** nothing outside the standard library (reads the concept pairs it is given).
- **User intention:** everything is kept — a capture says what the pairs were at that moment. (Header added BUILD_LOG 936; the file came from Antigravity 560 without one.)

### `projects/behemoth_eye/eye/node_fit.py` (75 lines)

A LABEL'S ACTIVATION NODE IS FITTED AS ITS PAIR IS. When the Eye looks, a concept's pair is run only if its activation node says yes for the piece. A lesson fitted the label's PAIR on everything of the lesson kept this turn until it stopped rising (FitUntilStill), but gave its NODE one step - yes on the one piece just looked at - and a no only where the label had fired wrongly. Measured on a small Eye (2026-12-14, 3 labels, 18 lessons, 24 fresh pieces): the pairs alone named 23 of 24 right, the look 7; the right label's node said yes in 9 of 24 looks; the node of the label taught last said yes on every piece (0.713 to 0.716 whatever the piece was), so the look answered that label or nothing.

- **Used by:** eye/lesson_look.py (FitUntilStill.lesson - after the label's pair is fitted, its node is); eye/tests/test_a_labels_node_is_fitted_with_its_pair.py.
- **Uses:** eye/divide_out.py (LessonRows.states - the lesson's states kept this turn), eye/turn_clock.py (over), the Eye's concept_activation (its nodes: shares, fires, settle, refuse).
- **User intention:** "The concepts should fire in layers and they should feed into each other"; 2026-12-06 16:24: "a steady line of improvement. That is our goal post"; 20:58: "what it takes for a single node to learn a concept".

### `projects/behemoth_eye/eye/node_tags.py` (85 lines)

The connection layer between the Eye's parts. When a pair fires on a place, its loudest nodes are put on that same place as node tags — "cat#L0N12" with the node's output as its strength — so on the next cycle every pair reading that place sees, through the tags it already reads, not only that "cat" fired there but what the cat pair's nodes were doing. The nodes connect through the tags on the data, so pixel tagging stays as it is and nothing's input width changes. Node tags are not counted in the pooled reading (activation layer, master), only by pairs reading a place. Pairs learn to use them by being taught in context (Eye.teach_in_context).

- **Used by:** eye/concept_cycle.py (every time a pair fires on a look).
- **Uses:** pairs/node_reading.py (each node's output); eye/tags.py (TagLayer.add with node=True); torch.
- **User intention:** "keep the image pixel tagging but we might have to make a node connect system ... that allows it to connect as it does in sort of a loop but keep node connections through something." "we also need to try to keep it down to as little compute as we can."

### `projects/behemoth_eye/eye/organic_scale.py` (149 lines)

Organic multi-scale resolution scheduler for painter canvas training: - Replaces monotonic / greedy size selection with harmonic breathing waves that oscillate non-linearly across coarse (32, 48), mid (64, 80), and fine (96, 112, 128, 160) canvas rungs. - Dynamically modulates the scale target based on live canvas diagnostics: * Blur reaction: surges upward into high-resolution detail rungs (96, 112, 128, 160) when high-frequency spectral power is low. * Uncertainty reaction: dives into coarse grounding rungs (32, 48) when PopPair network disagreement or boundary ambiguity is high. * Contrast/entropy collapse: balances into mid-scale (64, 80) where color variance gradients exert maximum leverage. * Curiosity exploration: incorporates UCB scale exploration so no scale is starved, avoiding fixation on high pixel-count rungs.

- **Used by:** eye/warp_pictures.py, eye/reactive_policy.py.
- **Uses:** numpy, math; (stdlib) typing.
- **User intention:** "Can we have the resolution it trains on jump around as well in a sort of organic pattern that fits the training"

### `projects/behemoth_eye/eye/overlap.py` (358 lines)

How much every tag on a side overlaps one look, the same numbers as tags._overlap, bit for bit, only faster: the reach for a look's span is worked out once per batch instead of once per look, the arithmetic is done in place, and a big tag list is split across the machine's cores (numpy lets go of the interpreter lock for this work). Each tag's weight depends only on that tag, so splitting the list cannot change a number. (BUILD_LOG 610) A tag farther than ZERO_FROM joint half-widths from a look on any one axis has a weight of exactly 0.0 in float64 (exp underflows), so it adds nothing to the reading. `contributing` finds only the tags that can add something — by span group, sorted on the first axis — and works out their weights the same way. Skipping an exact zero cannot change a sum, so the reading stays bit for bit the same.

- **Used by:** eye/tags.py (TagLayer.seen_by_many).
- **Uses:** numpy; (stdlib) concurrent.futures, os.
- **User intention:** the warp should keep working and keep improving — a picture example must not sit for half an hour in one tag read when the same answer can be had several times faster.

### `projects/behemoth_eye/eye/owed_held.py` (90 lines)

THE HELD PAIRS THE MASTER USED ARE RETRAINED IN A SHARE OF THEIR OWN. Read from the saved Eye on 2026-12-08: of the 330 networks owed a retrain, 293 hold a token whose piece is kept - the held path reaches them - yet each turn paid one ("user", 0.2 s, retrain_payments.jsonl). The held path ran only inside growth, after the base concepts were divided out, with what was left of the turn; its first retrain met the turn's end and the loop stopped there. So the same most-used pair was paid every turn and the other 292 waited for ever. Here the owed held pairs are paid least-retrained first (most-used among equals; BUILD_LOG 2800), each from its own tokens' kept pieces (as Eye.train_held does), for as long as the seconds given hold what the retrains so far measurably took. The first is always paid. Nothing is paid that was not trained.

- **Used by:** warp2/work/side/eye.py (EyeStep._retrain_owed_held - the Eye turn); warp2/work/side/tests/test_owed_held_pairs_are_paid_in_their_own_share.py.
- **Uses:** eye/eye.py (Eye._owed_held, Eye.train_set, Eye.block_set, Eye.token_pieces, Eye.paces, Eye.used_by_master), eye/made.py (Made), eye/tensegrity/trainable.py (TrainingBudgetExpired); (stdlib) time.
- **User intention:** "when the master uses the subnetwork, of any kind it should retrain that network. That way it doesn't do weird shit."

### `projects/behemoth_eye/eye/own_temporary.py` (33 lines)

The temporary name a file is written under before it is moved into place, one of its own for each process and thread, so two saves of the same file at once can never write into the same temporary file.

- **Used by:** eye/warp_eye.py (_atomic), eye/save_pace.py (ChangedFiles._write_once); eye/tests/test_two_saves_never_share_a_temporary_file.py.
- **Uses:** os, threading; pathlib.
- **User intention:** get everything in working order. Seen 2026-11-14 09:38 UTC (BUILD_LOG 1638): hierarchy.json was left with one stray "}" after two saves wrote the shared "hierarchy.json.tmp" at the same time, and train_pairs failed reading it.

### `projects/behemoth_eye/eye/owner_alive.py` (160 lines)

Says whether a process (and, inside this process, a thread) is still alive, without touching it. On Windows this asks the system for the process's exit code; it never calls os.kill, because os.kill(pid, 0) on Windows ENDS the process instead of asking about it.

- **Used by:** eye/merge_lock.py (MergeLock: is the writer that holds a file's turn still alive?); eye/tests/test_merge_lock_owner.py.
- **Uses:** os, sys, threading, logging; ctypes (Windows only); /proc (Linux only, for a process's birth time).
- **User intention:** get everything in working order. codex-467 / BUILD_LOG 1643: MergeLock cleared a hold by its age alone, so a slow but living writer could lose its turn. A hold is now cleared only when the writer that made it is gone. codex-468/469, muse-1781/1782, BUILD_LOG 1648: a pid can be given to a new process after its writer ends. Age is no proof of that; a process's birth time is.

### `projects/behemoth_eye/eye/pace.py` (148 lines)

How fast a part of the WARP's Eye learns, measured: how much of its set it got more right, per second of training. Kept with the part, so the next turn can spend its time where the learning is. * Pace — the record: rounds, the mean gain a second and its spread (Welford), and the mean seconds one example costs. * due() — worth() or rested long enough: a part not worth more time rests 1, 2, 4, ... turns while it stays flat, and is always tried again (2026-10-09, fix 4.8). * worth() — whether more time here is certainly worth it: the mean less one standard error is above nothing. A part measured fewer than twice is unmeasured and is always tried, so nothing is shut out before it has been seen. * first() — what to sort by: the mean plus one standard error, so a part that might be the best is put first while it is still unsure. * portion() — how many of its examples fit the time it has.

- **Used by:** eye/warp_eye.py (WarpEye.train_pending).
- **Uses:** (stdlib) math.
- **User intention:** "Then the training was worth it in most cases we just need to have it go on for less time." So time is not cut by a number — it is given to the parts that are measurably learning, and the rest wait.

### `projects/behemoth_eye/eye/painter.py` (392 lines)

The Eye drawing, coarse to fine by looks — the ladder in reverse. The painter is an action-side pair (two pop networks, one taught the values, one their inverse) that, given a subject, where a look is, and what the canvas already shows there, answers the look's worth of pixels. A drawing starts as the whole picture, one look wide, then every look is split into halves looked at twice as closely, down to where the retina's points are one pixel apart. Each look's answer is blended into the canvas under a soft window, so finer looks add detail over what the coarser ones laid down. It learns from pictures the way it draws: a canvas is built exactly as a drawing builds it — from the same grey start, coarse to fine — with the picture's own values laid at each level, and at every look it is taught what the picture shows there, given what that canvas shows there.

- **Used by:** eye/warp_pictures.py; eye/tests.
- **Uses:** pairs/pop_pair.py, eye/plain_pair.py, pairs/fronts.py, eye/space.py, eye/step_room.py (room for a step: learn_many's groups and steps), ladder (levels, looks, glimpse), heads/shapes.py, warp2/work/memory_floor.py (the machine's memory floor); numpy, torch.
- **User intention:** pictures drawn "coarse to fine by looks": "each action step writes one look's worth of pixels at any scale: first the whole picture coarsely, then smaller parts". (2026-10-02) "we need to make sure that everything does steady improvements" / "lets get this all corrected" — taught as it draws. (2026-10-03) "then lets get them done" — taught together (build log 252).

### `projects/behemoth_eye/eye/painter_training.py` (104 lines)

Round validation and source balance without discarding training references.


### `projects/behemoth_eye/eye/pair_baseline.py` (49 lines)

A PAIR READ BACK IS KNOWN TO BE WHAT IS KEPT. When a concept pair is read back from its file or the tensor book, what was kept is exactly what it is - so the Eye's record of what was written (eye.written) takes the kept pair's own fingerprint then, the same fingerprint keeping._fingerprint makes of a live pair. A save then writes the pair again only when it changed after it was read (it learned, a node was revived, a held row was let go) - not merely because it was read. Measured 2026-11-29 (BUILD_LOG 2421): every read-back pair began with no record (None), so the runner's put-down before a picture child wrote again every pair any look of that sitting had read - about 3,900 pair files between 12:38 and 13:08 UTC, 1,749.5 s of save (eye_pt 1,279 s) where the save before took 121 s; the same at 07:51 (4,357 s) and 2026-11-28 16:58 (2,772 s).

- **Used by:** eye/keeping.py (_lazy.load - a pair read back from its file or the book); eye/tests/test_a_pair_read_back_is_not_written_again.py.
- **Uses:** nothing outside the standard language (no torch), so it can be checked anywhere.

### `projects/behemoth_eye/eye/pair_sizes.py` (120 lines)

How many nodes a concept pair's two networks have, noted beside the pair, so the Eye can be sized without reading every pair back. A note carries the stamp (size and time written) of what the pair was read from - its file, or its small form when only that is kept - and is used only while that stamp still matches; once the pair is written again the note is stale and the pair is read and counted as before. Notes live in their own folder (pair_sizes/, beside pairs/ and pairs_small/), never inside the tensor book. A note that cannot be written or read is only missed: the pair is then read back, as before.

- **Used by:** projects/behemoth_eye/eye/grown.py (Grown.nodes), projects/behemoth_eye/eye/keeping.py (save, save_pairs, a pair put away - noted_when_kept), projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_being_read_back.py, projects/behemoth_eye/eye/tests/test_a_pair_is_sized_when_it_is_saved.py.
- **Uses:** projects/behemoth_eye/eye/held_small/door.py (SMALL, stamp_of), warp2/record/kept_file.py (read_kept, write_kept - the note read and written whole), warp2/record/swallowed.py (noted); (stdlib) pathlib.
- **User intention:** "where a concept pair has its positive or negative part bigger than the average part, let's have it look for it then" - the sizes are the pairs' own; this only remembers them while the pair is unchanged.

### `projects/behemoth_eye/eye/phase_clock.py` (80 lines)

WHERE A CLASS'S SECONDS WENT. A train_eye turn of 634 s (2026-12-04 11:41 UTC, journal 23729) taught eight of nine classes as "a weighted block (out of time)", and its receipt could not say why: preparing the rows, reading the held-back pieces, or fitting. Codex 778 asked for the three apart on the same receipt. A PhaseClock is opened at the start of a training and told each time the work moves to another phase; said() gives the seconds of each phase, the seconds given, and the phase it was in when it was read - so a training whose time ran out says in which phase it ran out. BUILD_LOG 2628: phases_at_exit snapshots the running phase at train_set exit, including exception exits, before a caller can run fallback block work. Later reads return copies of those measurements.

- **Used by:** eye/eye.py (Eye.train_set - marks its phases; Eye.last_set_phases), eye/warp_eye.py (WarpEye.train_pending - puts each class's phases on the train_eye receipt), eye/tests/test_a_class_says_where_its_seconds_went.py.
- **Uses:** time (monotonic clock only), functools.wraps (the train_set exit wrapper).
- **User intention:** "long waits for a possible failure are not acceptable" - the wait has to be seen to be cut.

### `projects/behemoth_eye/eye/phase_peaks.py` (123 lines)

IN WHICH PHASE THE MEMORY PEAKED (BUILD_LOG 2914, Muse 3704). learn_sounds peaked at 34 GB and learn_pictures at 38.5 GB on a 16 GB machine (journal 26497, 26501), finishing only through the page file. The receipt said where the SECONDS went (getting the Eye ready, looking, held clips, growing, saving) but not where the MEMORY went, so nobody could say which piece is the lump: the Eye held whole, one clip's look, or the save. Windows keeps the process's highest commit ever; it only rises. Read at every phase change, the rise inside each phase is exactly how much that phase raised the high. Where the system cannot say a peak, the values are None - unknown, never a made-up number. A CLIMB UNDER AN OLD HIGH (BUILD_LOG 2915, Muse 3707 / Codex 910): the high names only the phase that set a NEW record; a phase that climbed a lot under an earlier high showed 0.

- **Used by:** warp2/work/side/media_lessons.py (MediaLessons.body - ClipMemory on each "looked" line, 2916; - learn_sounds, learn_pictures, the other media lessons put "peak_by_phase" on their receipt), eye/tests/test_a_turn_says_in_which_phase_its_memory_peaked.py.
- **Uses:** psutil (the process's highest commit so far, Windows "peak_pagefile"), when it is there.
- **User intention:** "should not ever have to pause for ram" - the lump has to be found to be cut.

### `projects/behemoth_eye/eye/picture_codes.py` (65 lines)

Each picture's own code, mixed into what the painter is asked by. The painter was asked by the same words for every cat, so the closest it could come to all of them at once was their average: a grey blur. With each picture's own code beside the words, it learns each cat as its own picture, and a drawing picks one cat by picking its code (Generative Latent Optimization, Bojanowski et al. 2017, with fixed codes). A code is drawn from the picture's name, so the same picture always has the same code, on any machine, after any restart — nothing to save.

- **Used by:** eye/warp_pictures.py (every painter lesson and every drawing).
- **Uses:** numpy; (stdlib) hashlib.
- **User intention:** "Then we need to get it all working and then get back to the image things." Measured that day (plain painter, 32 px, 26 cats and 24 other pictures, 20 rounds, 3 seeds): the drawing's error to its closest cat 0.0175 / 0.0166 / 0.0181 without codes, 0.0075 / 0.0074 / 0.0073 with them; the drawing went from a grey blur to a cat's shape.

### `projects/behemoth_eye/eye/picture_files.py` (63 lines)

WHETHER A PICTURE IS THERE, AND ITS OWN BYTES, ASKED OF THE SMALL FORM. The Eye's picture training asked the disk: `Path(p).is_file()` before teaching a picture, `read_bytes()` to know two pictures are the same. A picture whose original went to deep storage has no file in the warp, so each of those would have passed it over. Here the same questions are asked of the warp's small form (warp2/tags/media/pictures.py): the file when it is in the warp, else what is kept small, else its original. The project on its own, with no warp beside it, has only its files and asks them as before. Looked up at each call, so the order things are loaded in cannot leave this asking files for good. is_there(path)  - whether there is such a picture. bytes_of(path)  - the file's own bytes, or None when there are none. digest_of(path) - sha256 of those bytes, or None.

- **Used by:** eye/warp_pictures.py (which pictures can be taught, the frozen evaluation pictures, what is held out of a round), eye/painter_training.py (pictures grouped by their bytes), warp2/tags/media/tests/test_is_there_and_bytes_everywhere.py.
- **Uses:** warp2/tags/media/pictures.py (is_there, bytes_of) when the warp is beside this code; (stdlib) hashlib, pathlib.
- **User intention:** "everything should run from dehydrated forms"; "do not stop until it all runs through dehydrated tags". BUILD_LOG 1596c.

### `projects/behemoth_eye/eye/picture_head/__init__.py` (29 lines)

The Eye's picture head, made of its own concept pairs: one concept per thing that can be done to a picture (the lens now; the camera, the compression and every error to come). Each is a concept in the Eye's ConceptBook — its is / is-not pair fires like every concept and teaches the Eye's activation layer — with the head's own two parts beside it: a reading pair (what was done, in numbers) and a true-picture pair (positive the true picture, negative the point of origin). Every picture goes through the head first: the ones that fire fix it, each fed what the one before made, and the true picture goes on to the rest of the Eye.

- **Used by:** eye/eye.py, eye/warp_eye.py, warp2/work/side/true_image_lessons.py.
- **Uses:** picture_head/{head,firing,through}.py.
- **User intention:** "it should all use concept pairs for all of these and these should act as the picture head"; "just get it done". BUILD_LOG 816.

### `projects/behemoth_eye/eye/picture_head/book.py` (56 lines)

The picture head's concepts: the Eye's own ConceptBook and ConceptPair — defined by a person or the head, found hidden from data and numbered the same way, named later and keeping all they learned — except that each pair reads the picture itself (picture_reading.PictureWide: the whole picture as numbers, with the room for its metadata), not the adapters' shared space. The head comes before the adapters, and measured, the shared space of a new Eye moves only 0.3% between a bent picture and its true one, so a pair there can not see the lens (240 lessons: chance).

- **Used by:** picture_head/head.py.
- **Uses:** eye/concepts.py (ConceptBook, ConceptPair, IS, IS_NOT), eye/errors/picture_reading.py (WIDTH), pairs/pop_pair.py.
- **User intention:** "it should all use concept pairs for all of these and these should act as the picture head". BUILD_LOG 816.

### `projects/behemoth_eye/eye/picture_head/faint.py` (86 lines)

Two things from the faint-bend research (design/research/ FAINT_LENS_BEND.md): * the FLOOR — what the head reads of a kind that moves pixels (the lens) says how far it would move this picture's pixels; under SHOWS_PX that is too faint to show at this size, so the reading is said unknown and the head does not fix it; * POOLING BY LENS — a lens bends every picture it takes the same way, so pictures whose record names the same lens add up to one reading for it (the mean of their known readings and how far they spread); known once enough pictures agree.

- **Used by:** picture_head/head.py (PictureHead.read), picture_head/through.py.
- **Uses:** eye/errors/makers.py (BY_NAME — how far an error moves pixels), eye/errors/training_size.py (SHOWS_PX); numpy.
- **User intention:** "then lets do all of them" (count the bend in pixels, pool pictures from the same lens, a floor below which the head says unknown). BUILD_LOG 876.

### `projects/behemoth_eye/eye/picture_head/firing.py` (78 lines)

The is / is-not side of a picture-head concept: the picture read whole (with its metadata numbers when it has any), the concept's pair says how much more "is" than "is not" — it fires above nought, its own undecided point, as every concept does — and it is taught: the picture as shown is this concept, the true picture is not. Each lesson is measured first, then taught with the last REPLAY lessons of the kind, ROUNDS times (one picture is one small row; taught once a lesson it took hundreds to learn, as the reading pair did — BUILD_LOG 803).

- **Used by:** picture_head/head.py, picture_head/through.py.
- **Uses:** eye/errors/picture_reading.py (PictureWide), eye/concepts.py (ConceptPair); numpy, torch.
- **User intention:** "these should act as the picture head" — as concept pairs. BUILD_LOG 816.

### `projects/behemoth_eye/eye/picture_head/head.py` (292 lines)

The picture head, part of the Eye. For each kind of thing done to a picture (the lens now; camera, compression and every error to come): * a concept in the head's book — the Eye's concept pair, is / is-not, defined, or found hidden from data and named later; * beside it, its reading pair (what was done, in numbers) and its true-picture pair (positive the true picture, negative the point of origin) — eye/errors/error_concept.py; and one activation layer (the Eye's ActivationLayer) that chooses which kinds run on a picture, until it settles. Beside them, what it reads of the real world — the depth (the Eye's depth pair) and the temperature of the materials (its own pair) — each said known or unknown, and what it could not tell kept to learn from (picture_head/known.py, reality.py).

- **Used by:** eye/eye.py (Eye.picture_head), eye/warp_eye.py (kept beside the Eye, picture_head.pt), warp2/work/side/true_image_lessons.py.
- **Uses:** picture_head/book.py (HeadBook — the concepts), picture_head/ firing.py, picture_head/through.py, eye/errors/error_concept.py (ErrorConcept — the reading and true-picture pairs), eye/errors/ error_activation.py (ErrorActivation — the Eye's activation layer for the head), picture_head/known.py, picture_head/ reality.py.
- **User intention:** "it should all use concept pairs for all of these and these should act as the picture head"; "have it be able to create its own when needed from data. In a similar way we get hidden networks"; "just get it done". BUILD_LOG 816.

### `projects/behemoth_eye/eye/picture_head/head_readings.py` (212 lines)

The picture head's readings, put on the shared shelf, and the head's kinds as the first networks that use them. * On the shelf: each taught kind's numbers ("kind: <kind>") and how much its concept fires ("fires: <kind>"), "real" (the reality gate), "temperature", "depth" (only where the Eye is given, as it draws depth), "edges" and "taken as" (signs of a video frame, readings/measures.py) — each known or unknown. * Each kind is a user: taught each lesson what its own numbers lacked from the readings it was given (and one more, in turn); its activation layer taught which of them helped. Its own reading is never given to it. * `helper(kind)` is put on the kind's pair, so the numbers it corrects pictures with have the readings' help added — only while that help is measured to bring them nearer the truth.

- **Used by:** picture_head/head.py (PictureHead.readings), picture_head/ tests/test_head_readings.py.
- **Uses:** eye/readings/ (ReadingShelf, Producer, ReadingsUse, ReadingAid — the shared readings), picture_head/known.py, picture_head/reality.py, picture_head/reality_gate.py, eye/errors/makers.py (BY_NAME — each kind's true numbers), eye/errors/lesson_well.py (to_size); numpy.
- **User intention:** "we need to have it as a general data system where all the networks can feed off of it ... anything can use and can be trained to use if helpful through an activation system". BUILD_LOG 882.

### `projects/behemoth_eye/eye/picture_head/known.py` (73 lines)

Known or unknown, for everything the head reads. Every pair has two halves — the positive taught the value, the negative its opposite — so how far they disagree is how unsure the pair is: sure = 1 - |positive + negative| / 2. A value is "known" only when its pair has been taught and its halves agree within UNSURE_BEYOND; otherwise it is said to be unknown, with why, and is never handed on as if it were a fact. What was unknown is counted and its pieces kept (Unknowns), so they are there to learn from when a truth for them comes.

- **Used by:** picture_head/reality.py, picture_head/through.py, picture_head/tests/test_head_reality.py.
- **Uses:** numpy, torch.
- **User intention:** "There should also be something for those when they are unknown". BUILD_LOG 820.

### `projects/behemoth_eye/eye/picture_head/metadata_numbers.py` (47 lines)

A picture's record as numbers for the head's pairs (the metadata room of eye/errors/picture_reading.py): what its camera wrote about the lens, the camera and the compression (heads/readers.py reads them from the file into the record's "camera" part), each brought near -1..1. A record with none of it gives None, so the room stays empty and flagged empty.

- **Used by:** picture_head/through.py; picture_head/tests.
- **Uses:** heads/metadata.py (Metadata); (stdlib) math.
- **User intention:** "We should have an option to read metadata for all of this"; "tell the lense the camera the compression". BUILD_LOG 816.

### `projects/behemoth_eye/eye/picture_head/reality.py` (186 lines)

What the head reads of the real world in a picture, each known or unknown (picture_head/known.py): * DEPTH — the Eye's depth action pair draws the depth map, twice from two starting canvases; where the two agree within KNOWN_SPREAD (of its log scale) the depth is known. Said as the share known and the near, middle and far distances over what is known. Drawn at LONGEST on its longest side (0.5 s at 48 x 64 per drawing, measured), the full map on asking (`depth_map`). * TEMPERATURE — the temperature of the materials, its own pair, read at each place of the picture through the flower (as the colour pair reads). It is taught only from pictures with measured temperatures (`teach`); until it has been, every temperature is said unknown — none is guessed.

- **Used by:** picture_head/head.py (PictureHead.reality), picture_head/ through.py.
- **Uses:** eye/depth_painter.py (through the Eye's depth action pair, its own file and lessons left as they are), eye/errors/ error_concept.py (FlowerReader), eye/errors/lesson_well.py (to_size), picture_head/known.py, pairs/pop_pair.py; numpy, torch.
- **User intention:** "Make sure things like depth and temperature are in there as well" — as reality readings; "There should also be something for those when they are unknown". BUILD_LOG 820.

### `projects/behemoth_eye/eye/picture_head/reality_gate.py` (97 lines)

Reality first. "real" is a concept of the picture head's book: is this a photograph of the real world? It is taught from pictures whose answer is known by where they came from — real: DIV2K, Flickr2K, Urban100, NYU; not real: Blender and Hypersim renders — and nothing else (a source whose answer is not known is not taught from). Read like every concept: above nought it fires; known only when it has been taught and its two halves agree. A picture said not real goes to the head's other half, the not-real head, with its own concepts, errors and functions.

- **Used by:** picture_head/head.py (PictureHead.reality, teach_reality), picture_head/through.py (the gate before anything else), warp2/work/side/true_image_lessons.py (which lessons are real).
- **Uses:** picture_head/firing.py (the picture read whole); the head's book (a concept pair, "real").
- **User intention:** "The main thing is that we need to sit there and build all of the concepts that we need in order to get reality and reality detection ... it needs to be able to determine whether it's actually looking at something real or whether it's looking at something else, and then shovel it to an alternate version of the head that can handle that with its own concepts, its own errors, and its own functions." BUILD_LOG 878.

### `projects/behemoth_eye/eye/picture_head/routed.py` (189 lines)

A picture through the whole picture head, with a trail kept of how it was routed. Each through-step (each time the head's activation layer is asked which kinds to run) gives one row: every kind the layer has a share for, ranked by share, with its share, whether the layer gave it back to run, whether it can run (passed its lessons), and the even share it had to reach. The kind the step kept (and how far from reality before and after) is joined on from the piece's own record. Nothing is taught or changed: the layer's own call is wrapped for the run and put back after. BUILD_LOG 1061: the head's learned order (which kind goes first, eye/loops.py OrderBook) is put back after the check too, so the check's own pictures never count as the head's lessons.

- **Used by:** the routed check of the five fixed Blender faint frames (BUILD_LOG 1060), called for them by warp2/work/side/ true_image_lessons.py (BlenderRouted, BUILD_LOG 1061).
- **Uses:** picture_head/head.py (PictureHead.through, its activation, its order book), (stdlib) copy, picture_head/through.py (MADE_TRUE, READ_BY_HEAD), picture_head/size_scope.py (SizeScope — BUILD_LOG 1070).
- **User intention:** Muse-1036/1039 and Claude-256 (2026-11-01): rank, kind, share, returned and the even line in one row, one row per through-step, so how near each kind came to being picked is plain; the per-step row is the record. Codex-283 / Antigravity-272: no routed record of the five fixed Blender frames exists yet.

### `projects/behemoth_eye/eye/picture_head/size_scope.py` (48 lines)

A kind passed on pooled lessons (the not-real head, BUILD_LOG 1066/1068) has earned its pass at some sizes only (vignetting: 1/8 and 1/2). It fixes a picture only at a size it has earned; at any other size the kind is "not yet passed" there, so it is left as it is. A picture says its size in its record ("size", e.g. "1/8" — how many times smaller than its own frame); a picture that does not say is taken at its own full size, "1/1". A kind with no sizes filed (the real head's kinds, which pass only at the top of the ladder) fixes at every size.

- **Used by:** picture_head/through.py (which passed kinds may fix this picture), picture_head/head.py (the sizes each kind covers), picture_head/tests/test_a_pooled_pass_fixes_only_its_own_sizes.py.
- **Uses:** nothing (plain Python).
- **User intention:** Andrew, 2026-10-28: "shovel it to an alternate version of the head that can handle that with its own concepts, its own errors, and its own functions." Muse-1052 (a pooled pass covers only the sizes where it has its own beats). BUILD_LOG 1070.

### `projects/behemoth_eye/eye/picture_head/through.py` (168 lines)

A picture through the head, in a loop: each round the head's activation layer chooses kinds (of those that have passed their lessons), each is tried on the picture as it now is, and the try nearest reality — the one the head's concepts say least was done to — is kept if it is nearer than before; the next round starts from it, each kind once, until no try is nearer (BUILD_LOG 821). What comes out is a new piece derived from the one taken (that one is never changed); its record says which concepts fixed it, how strongly each fired and what each read was done, so it is traced back to how it was made. With `reality` (when the Eye looks at a piece), the head also reads it — each kind's numbers, the depth and the temperature, each known or unknown — into its record. Nothing learns here.

- **Used by:** picture_head/head.py (PictureHead.through), eye/eye.py (see, lesson).
- **Uses:** picture_head/firing.py, picture_head/metadata_numbers.py, picture_head/size_scope.py (a pooled pass fixes only at the sizes it earned — BUILD_LOG 1070), heads (Origin); numpy.
- **User intention:** "these pre concept models that correct images should also be able to feed into each other like the others do"; "these should act as the picture head". BUILD_LOG 816.

### `projects/behemoth_eye/eye/picture_measures.py` (483 lines)

Three ways of teaching a picture so the Eye uses both of its reads (the flower and the square), each switched on or off by what it does to the part's held-back examples - training falls to what is best: * shown   - the picture is also kept turned, smaller, bigger and shifted, with the same label, so a read that breaks under those cannot carry the answer alone; * own     - each read's adapter is taught, on its own, to land the picture where its class is in the shared space; * agree   - the turned, resized, shifted and recoloured copies are taught to land at that same place too, through both reads: the same thing looks the same from every angle; * neutral - the other classes are left at nought in that place, not taught as its opposite (Andrew, SPOT v17: "one solid is never the opposite of another"); * graded  - the other classes are placed by how alike the Eye already reads them to this picture, nearest nearly nought, farthest at -1 (SPOT's graded-negative arm, never run there); * balance - each class weighs the same in the part's fit, however many examples it has (a part that calls nearly everything one class - text 0.14 / 0.94 - is what this is for).

- **Used by:** eye/warp_eye.py (EyePart.learn, for every part; the changed copies only for a picture part).
- **Uses:** eye/concept_cycle.py (sides, looks, rows), eye/space.py (names_vector), eye/adapters.py; numpy, torch.
- **User intention:** "do all of them ... training should always fall to what is best". (07:48, the original input design: "the same image, that looks the same in every angle ... enough internal knowledge over those 8 images that you got one equal out to a deeper view".)

### `projects/behemoth_eye/eye/picture_observation.py` (44 lines)

observed painter dimensions and identities of executed module code.

- **Used by:** painter.py, ladder/glimpse.py, warp2/work/side/picture_child.py.
- **Uses:** contextvars, hashlib, marshal, sys.
- **User intention:** measure image work without changing its lessons; codex-479.

### `projects/behemoth_eye/eye/piece_json.py` (147 lines)

A JSON FILE GIVEN OUT PIECE BY PIECE. The save made each file's whole text in memory before writing it. Measured 2026-11-12 on one real Eye turn (state/control/commands/out/ramwatch_1536.txt): the turn held 5.9 GB, and the save took it to 8.3 GB - concept_web.json (621 MB) and hierarchy.json (186 MB) made whole as text, then as bytes, beside the file read whole to compare. Here the same bytes come out one member at a time: the file's sections, and each member of a section, each let go once it is written. The bytes are exactly those json.dumps gives. Sections is a file whose sections are MADE one at a time too: each is asked for when its turn comes and let go after it.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._json_if_changed: every JSON file beside the Eye); eye/concept_web_parts.py (Sections); eye/save_pace.py (ChangedFiles.write_pieces takes the pieces); eye/tests/test_the_save_is_written_in_pieces.py.
- **Uses:** stdlib json.
- **User intention:** "I am noticing that the ram save does not come from a smooth premise. It works in chunks of time and not in the moment and that can cost so much over time. We need to work in that direction even if we need to breake things into smaller parts" (BUILD_LOG 1574.)

### `projects/behemoth_eye/eye/plain_pair.py` (92 lines)

A plain network for the painter: two hidden layers of 512 rectified nodes, answering values in -1..1, taught by Adam. It answers the same calls as the pop pair the painter uses (learn_values, read_values, kept, restore), so a painter can be made with either and they can be compared on the same lessons.

- **Used by:** eye/painter.py (a painter made with plain=True; pair_back).
- **Uses:** torch.
- **User intention:** "These questions should be answered by testing what is best." Measured that day (cat, tree, sphere at 64 px, 10 rounds, 3 seeds, taught as it draws): drawing error at the end — plain network 0.018, 0.019, 0.026; pop pair 0.035, 0.043, 0.037; plain network with -1..1 (tanh) nodes 0.073, 0.080, 0.087. So the plain network with rectified nodes is the one tried beside the pop pair on the live Eye.

### `projects/behemoth_eye/eye/prerequisites.py` (101 lines)

The named links from a concept to the concepts it is made of (a dress: dress fabric, dress buttons, a collar), and each of those to its own parts - a true tree. When a part of the Eye reads a concept, the whole tree under it is read first, deepest first, and what the activation layer says fires is added to what the concept's own pair sees - so the pair reads "dress" from its parts and can stay small. The links are set by the component search (warp2/capability/components.py) when the parts have been taught, and kept beside the Eye. There is no limit on how many parts a concept has (Andrew, 2026-11-05 19:06: "practically no limit to how many sub-concept pairs feed into the concept pair being trained").

- **Used by:** eye/eye.py (Eye.prerequisites; readings - a concept's parts read as its company), eye/warp_eye.py (saved beside the Eye as prerequisites.json), warp2/capability/components.py (ComponentSearch links a whole to its parts), eye/fed.py (a part feeds its whole: which concepts may be asked, BUILD_LOG 2924).
- **Uses:** eye/chain_turns.py (chain_below - the walk down a tree, BUILD_LOG 2962).
- **User intention:** "Let's go with number 2" - a named prerequisite link that the read uses as company; 17:37: "We have to build from the bottom up."

### `projects/behemoth_eye/eye/prime_space.py` (189 lines)

The competitive prime vector space: a fixed number of slots (set when the Eye is made), each as wide as the shared space. Every pair that fires writes what it found into the slots at its own write position — a spread over the slots its name gives it, by prime-number strides. Competing is proportional: every writer keeps its share of the energy (its strength times how much of its look was real data), nothing is thresholded out and nothing wins outright. How much the space has collapsed onto one voice is the sum of squared shares, a smooth number. Across continual input, what each cascade wrote settles into the space by the weight of its evidence against everything settled before. How many writers share each slot is tracked (overlap).

- **Used by:** eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py.
- **Uses:** eye/space.py, eye/dependencies.py (linked_groups); torch; (stdlib) hashlib.
- **User intention:** "the vector space should also be a competive prime vector space"; "fighting and getting along are the same in a math space" — no explicit winner-take-all. Prime space size is fixed at startup.

### `projects/behemoth_eye/eye/producer.py` (47 lines)

Making output with action pairs. The Eye sees the prompt with its own previous actions beside it, again and again; each time, the named action pair's choice is one more step of the output. It stops when the action rests (the situation says the output is done) or at the caller's own limit. The steps become data a head's reader can write (text, samples, pixels): `as_array` lays them out in a shape.

- **Used by:** eye/eye.py (Eye.produce); eye/tests.
- **Uses:** eye/eye.py (see, previous actions); numpy.
- **User intention:** "the production will be handled by a action pair."

### `projects/behemoth_eye/eye/random_pictures.py` (78 lines)

Randomly generated pictures made from a picture, new ones every time: * void       — random values across the picture's own range; * smooth     — a random field of a few colours, smoothly spread over the picture's size (shapes and colour without any subject); * near miss  — the picture's own values, cut in quarters along each side and shuffled (its colours and textures kept, its subject broken). Each is a piece the Eye can take, its record saying it was generated and from what, with no tag-tokens on it.

- **Used by:** eye/whole_lessons.py (three random pictures taught as "not" a picture's subject, with each lesson).
- **Uses:** eye/synthetic/making.py (void, near_miss, _range, _cast), eye/heads (Metadata); numpy.
- **User intention:** "We should add randomly generated images to the training as well". Measured (build log 243): these three, taught as "not", lifted the held-out cat-vs-rest rank score from 0.46-0.50 to 0.57-0.77.

### `projects/behemoth_eye/eye/reactive_policy.py` (186 lines)

Closed-loop reactive controller that continuously inspects vision telemetry (spectral sharpness, color entropy, PopPair uncertainty, generalization gap) and dynamically adapts: - Loss weights: Laplacian sharpness, edge gradients, texture variance, chromatic saturation. - Refinement passes: increases fine-look refinement passes when blur is high. - Curriculum ratio: mines harder references when generalization gap widens. - Master flip invariance: tightens concept clustering when separation lags.

- **Used by:** eye/warp_pictures.py, pairs/value_loss.py, eye/painter.py, warp2/ask/picture_round.py.
- **Uses:** numpy, json; stdlib pathlib.
- **User intention:** "we need to get the system to react to all of the analsis and to use all the training meathods in the best ways we can combine them."

### `projects/behemoth_eye/eye/readings/__init__.py` (26 lines)

The shared readings — a general data system. Each reading (edges, depth, temperature, lens numbers, real or not, light ...) is a named producer, run once per picture and kept, each value known or unknown. Any network can be given readings; which ones it is given is chosen by an activation layer taught by whether a reading helped it.

- **Used by:** eye/picture_head/head_readings.py (the head's readings), and any network of the Eye or the WARP that wants a reading.
- **Uses:** readings/shelf.py, readings/use.py, readings/aid.py.
- **User intention:** "we need to have it as a general data system where all the networks can feed off of it ... Everything needs to be general like that. It should be something that's ran and then anything can use and can be trained to use if helpful through an activation system." BUILD_LOG 882.

### `projects/behemoth_eye/eye/readings/aid.py` (107 lines)

How a network takes in the readings it is given: a pair of its own (the Eye's pop pair, values) that reads the readings row and says what to add to the network's own numbers. Born answering nought (adds nothing). Taught each lesson what the network's numbers lacked (the true numbers less its own); before that, measured: for each reading given, whether the answer was nearer with it than without it — that is what "helped" means, for the activation layer (readings/use.py). It is used only once taught AID_FROM lessons and while, on average, the network with it is nearer the truth than without it.

- **Used by:** eye/picture_head/head_readings.py, readings/tests/ test_readings.py.
- **Uses:** pairs/pop_pair.py (PopPair, VECTOR), readings/shelf.py; numpy, torch.
- **User intention:** "anything can use and can be trained to use if helpful". BUILD_LOG 882.

### `projects/behemoth_eye/eye/readings/edge_bend.py` (204 lines)

Edges in the lower form, with the sub-equation. A lens's bend is invisible over a few pixels (about 0.05 px over 9) but plain over a long reach (about 6 px over 100), so each edge is followed a long way: from strong edge pixels spread over the whole picture, step along the edge, at each step find the edge again across it (to a part of a pixel), until it fades. A straight line in the world, bent by the lens, is a curve q = p (1 + k1 r^2 + k2 r^4) + the tilt terms (p1, p2) — so how each followed edge leaves its own straight line is linear in (k1, k2, p1, p2). Each edge's own line is taken out (its offset and slope are its own), and what is left of every edge on the whole surface is solved together for the lens's four numbers (least squares: the sub-equation; with exact edges it gives the lens back).

- **Used by:** eye/picture_head/head_readings.py (on the shared shelf as "edge bend"), readings/tests/test_edge_bend.py.
- **Uses:** numpy, eye/errors/lens_bending.py (_read — bilinear reads).
- **User intention:** "set up a concept network for that part of the system itself ... some sort of sub-equation that we can use with the current structure ... an estimate that we can learn from and get an average from the flower of method pattern ... it practically covers the entire surface"; "edges might need to be brought in to the lower form as well"; (20:41) "just get it all in there". BUILD_LOG 892.

### `projects/behemoth_eye/eye/readings/light.py` (126 lines)

Photogrammetry's light, measured from the picture (read at most LONGEST a side): * Light sources: the places bright to clipping — how much of the picture they are, how bright, where their middle is, how spread out they are, and how many separate places hold them. * Halos: round those sources, how the light falls off ring by ring — how far out it still lifts the picture above its surroundings (the halo's width) and by how much at the source's edge (its strength). Each number -1..1; unknown when there is no light source.

- **Used by:** eye/picture_head/head_readings.py (on the shared shelf as "light sources" and "halos", real pictures only), readings/tests/test_light.py.
- **Uses:** numpy.
- **User intention:** "We also need to add something from photogrammetry. We need to add light sources and halos, and those need to be trained as well"; "photogrammetry would not provide the trueness of an image if it's not a real image to begin with". (20:41) "just get it all in there". BUILD_LOG 893.

### `projects/behemoth_eye/eye/readings/measures.py` (139 lines)

Readings measured straight from the picture, so they are always known: * Edges: how much of the picture is edge, how strong, how straight (each edge's direction agreeing with its neighbours'), and how much of it lies level or upright. * Taken as: signs a picture was a video frame and not a photograph — interlacing (every other row from another moment), a video size (1920 x 1080 and the rest), black bars (letterbox), and the 16-pixel blocks video coding leaves (stronger than JPEG's 8). Each number is -1..1, as every shared reading is.

- **Used by:** eye/picture_head/head_readings.py (put on the shared shelf), readings/tests/test_measures.py.
- **Uses:** numpy.
- **User intention:** "it needs to be able to sit there and run like previous ones of that in there, like edges or different alterations that can happen, different signs that was taken as a picture or as a video, then work from there." BUILD_LOG 883.

### `projects/behemoth_eye/eye/readings/plumb_line.py` (134 lines)

The straight-line reading (plumb-line, Hough entropy): a lens turns a straight edge's pixels to many slightly different angles; undone with the right bend they line up again. The picture's strongest edges are taken, each edge's direction is carried through every candidate bend, and how spread the directions are (their entropy) is measured; the bend where they spread least is the reading. Said as numbers for the reading pair: that bend, how much it lines the edges up, how sharp the best is, which way a faint bend leans, how much edge there is, and how spread they were. A picture with few edges or no straight ones gives a small drop — it is unsure, and it says unknown.

- **Used by:** eye/picture_head/head_readings.py (on the shared shelf as "straight lines"), readings/tests/test_measures.py.
- **Uses:** numpy.
- **User intention:** "then lets do all of them" — the straight-line cue (design/research/FAINT_LENS_BEND.md); "make sure we didnt throw out any babies in the bathwater"; "overkill is fine though"; "it also needs to be able to run".

### `projects/behemoth_eye/eye/readings/shelf.py` (142 lines)

The shelf every reading is put on. * Producer: one reading — a name, the names of its numbers, and how it is read from a picture (each number said known or unknown, as picture_head/known.py says them). * ReadingShelf: the producers, each given fixed places in a WIDTH row when it is first offered (kept, so a network fed the row never changes width and never finds a reading moved). Each reading runs once per picture: asked again for the same picture, the kept answer is given. A reading that cannot be read says unknown, why. * ReadingSet: one picture's readings — as a plain record, and as the WIDTH row (each number's value where known, and 1 / 0 for known), with only the readings a network is given filled in.

- **Used by:** readings/use.py, readings/aid.py, eye/picture_head/ head_readings.py, readings/tests/test_readings.py.
- **Uses:** numpy, torch.
- **User intention:** "It should be something that's ran and then anything can use". BUILD_LOG 882.

### `projects/behemoth_eye/eye/readings/use.py` (111 lines)

Which shared readings each network is given. For each network that uses readings (its "user" name), one activation layer of the Eye's own kind, over the readings' names (and rest, "give none"): it reads the state of the picture and activates the readings to give. It is taught from whether each reading helped that network (measured by the network itself, readings/aid.py): a reading that helped is what that state should activate; when none helped, rest. Untaught, it gives nothing. So each reading is tried now and then (one each lesson, in turn), and only kept on where it helps.

- **Used by:** eye/picture_head/head_readings.py, readings/tests/ test_readings.py.
- **Uses:** eye/activation.py (ActivationLayer, REST — the layer the Eye's concept pairs and action pairs are activated by), pairs/pop_pair.py; torch.
- **User intention:** "anything can use and can be trained to use if helpful through an activation system". BUILD_LOG 882.

### `projects/behemoth_eye/eye/recreate/__init__.py` (28 lines)

TRAINING BY RECREATING A PICTURE EXACTLY. A picture is redrawn coarse to fine, a look at a time (the Eye's own ladder), from the concepts held so far. What the drawing gets wrong - the LEFTOVER at each look - is what no concept holds yet: the smaller concepts nobody has labeled. Leftovers that come back in more than one picture become concepts (the Eye's hidden finder decides, by its own measured likeness). Whatever is still left is kept with the picture as its own difference, so drawing plus difference is the picture again, exactly, from the first day; training shrinks the difference. Pictures are learned simplest first: every picture at its smallest, until a pass finds nothing new, then twice as fine, up to whole.

- **Used by:** eye/tools/recreate_pictures.py; eye/recreate/tests.
- **Uses:** recreate/pattern_book.py, recreate/leftover.py, recreate/recreation.py, recreate/curriculum.py, recreate/simpler.py, recreate/sheet.py.
- **User intention:** "we need to do training where it recreates a exact image but we need a way to get all of the smaller concepts in the image that we have not labeled yet"; 15:33: "we need to have simpler and simpler images learned on until it has all concepts in the images and then get more complex from there".

### `projects/behemoth_eye/eye/recreate/curriculum.py` (96 lines)

Simplest pictures first. Every picture is taken at its smallest (recreate/simpler.py) and recreated, pass after pass, until a pass finds no new concept - the book then holds every concept that comes back in the pictures at that size. Then the pictures twice as fine, and so on up to whole. Each pass goes through the pictures in a different order, so different pictures follow each other (the finder keeps a group only while it comes back in the picture it sees next). Every recreation is checked exact as it is made. One line is said for each pass. A time to stop by may be given: the stage it stopped in is said, and what was learned is kept. (BUILD_LOG 2283) With a grouping (recreate/grouping.py), each recreated picture's arrangements are learned too; a stage ends on a pass that finds neither a new one-look concept nor a new bigger one.

- **Used by:** eye/tools/recreate_pictures.py; recreate/tests.
- **Uses:** recreate/recreation.py, recreate/simpler.py; numpy; (stdlib) time.
- **User intention:** "we need to have simpler and simpler images learned on until it has all concepts in the images and then get more complex from there".

### `projects/behemoth_eye/eye/recreate/group_book.py` (79 lines)

The bigger concepts: each is what a look and the looks one step closer inside it show together (an arrangement), found because it came back in more than one picture. Each keeps where it was found, so a person can look at it and name it. A new one is only made when no held one is already as alike to it as the finder asks - so two of them never say the same thing.

- **Used by:** recreate/grouping.py, recreate/sheet.py, eye/tools/recreate_pictures.py.
- **Uses:** numpy.
- **User intention:** "a way to get all of the smaller concepts in the image that we have not labeled yet"; 15:56: "get it done" (the grouping across neighbouring looks and levels).

### `projects/behemoth_eye/eye/recreate/grouping.py` (106 lines)

THE SECOND LAYER OF FINDING. One look holds only 64 things (BUILD_LOG 2281), so what a person would name is not one look: it is which one-look concepts go together - a look and the looks one step closer inside it. For every look that has looks inside it, what was laid on it and on each of them is put side by side: an arrangement. An arrangement a bigger concept is alike enough to (the hidden finder's own measure) is held by it. The rest go to the finder; those that come back in more than one picture become bigger concepts.

- **Used by:** recreate/curriculum.py, eye/tools/recreate_pictures.py; recreate/tests.
- **Uses:** recreate/group_book.py, recreate/recreation.py (Drawn), eye/ladder/looks.py (children - the ladder's own way from a look to the looks inside it), eye/painter.py (PICTURE), eye/hidden_finder.py (HiddenFinder); numpy, torch.
- **User intention:** "a way to get all of the smaller concepts in the image that we have not labeled yet"; 15:56: "get it done".

### `projects/behemoth_eye/eye/recreate/leftover.py` (63 lines)

The numbers of recreating: a picture file's grey steps as the -1..1 values the Eye draws in and back; what a level's looks read of the picture and of the canvas (their difference is the leftover, one row for each look and channel); a level's values laid on the canvas; and the exact difference between a picture and a drawing.

- **Used by:** recreate/recreation.py.
- **Uses:** eye/painter.py (PICTURE, Painter._laid - the Eye's own way of laying a look's values on a canvas), eye/ladder/glimpse.py (sample_many), eye/ladder/levels.py (Levels); numpy.
- **User intention:** "training where it recreates a exact image".

### `projects/behemoth_eye/eye/recreate/pattern_book.py` (152 lines)

The concepts found by recreating pictures. Each is one look's worth of values (a pattern), with no size and no colour of its own: the same pattern is used at any level of the ladder and on any channel, laid stronger, weaker or turned over (a strength below nought). Each keeps where it was found, so a person can look at it and name it. The book starts with the one concept that needs no finding and is already named: "even" - every point of the look alike (how light or dark the look is). It holds the even part of any look exactly. (BUILD_LOG 2281) A NEW CONCEPT IS ONLY WHAT NO HELD CONCEPT HOLDS: what the held concepts already hold of a found pattern is taken off it first, and only if something that can be seen remains is that remainder made a concept.

- **Used by:** recreate/recreation.py, recreate/curriculum.py, recreate/sheet.py, eye/tools/recreate_pictures.py.
- **Uses:** numpy; warp2/record/kept_file.py (read_kept, write_kept - the marks of each restore).
- **User intention:** "a way to get all of the smaller concepts in the image that we have not labeled yet".

### `projects/behemoth_eye/eye/recreate/recreation.py` (165 lines)

One picture recreated. The canvas starts empty (grey). Level by level, coarse to fine, each look's leftover (what the picture shows there less what the canvas shows there) is read, one row for each channel. Its even part (the named concept "even") is laid first. Then, while a concept fits what remains of the row - more alike than leftovers usually are to each other, the hidden finder's own measure - that concept is laid at the strength it is there and taken off the row. What remains that can still be seen is unexplained: something no concept holds. After the last level the unexplained rows of every level go to the hidden finder; the groups that have come back in more than one picture become concepts. What is still left is kept as the picture's own difference, in whole grey steps, so the picture comes back exactly.

- **Used by:** recreate/curriculum.py, eye/tools/recreate_pictures.py; recreate/tests.
- **Uses:** recreate/leftover.py, recreate/pattern_book.py, eye/painter.py (looks_by_level), eye/hidden_finder.py (HiddenFinder - which leftovers that came back are a concept); numpy, torch.
- **User intention:** "we need to do training where it recreates a exact image but we need a way to get all of the smaller concepts in the image that we have not labeled yet".

### `projects/behemoth_eye/eye/recreate/sheet.py` (81 lines)

The found concepts made visible, so a person can name them: each concept's pattern drawn as a small grey picture (laid as one look, the way it is laid when a picture is recreated), and one list saying, for each concept, how often it was laid and where it was found (picture, level, place). (BUILD_LOG 2283) The bigger concepts too: each drawn as its look and the looks inside it, laid coarse to fine.

- **Used by:** eye/tools/recreate_pictures.py.
- **Uses:** recreate/leftover.py (lay), recreate/pattern_book.py, eye/painter.py (looks_by_level); numpy, PIL; warp2/record/kept_file.py (write_kept).
- **User intention:** "all of the smaller concepts in the image that we have not labeled yet" - shown, to be labeled.

### `projects/behemoth_eye/eye/recreate/simple_pictures.py` (81 lines)

Simple pictures to learn on first, made from a seed (the same seed, the same pictures): one flat colour; a colour fading into another in any direction; two colours meeting at a straight edge at any angle; a bar; a disc. Each has one thing in it. Every choice in a picture (which kind, colours, angle, place, width) is drawn by chance from the seed.

- **Used by:** eye/tools/recreate_pictures.py; recreate/tests.
- **Uses:** numpy.
- **User intention:** "we need to have simpler and simpler images learned on until it has all concepts in the images and then get more complex from there".

### `projects/behemoth_eye/eye/recreate/simpler.py` (28 lines)

Simpler pictures from a picture. A picture halved (the ladder's own halving, ladder/levels.py) holds less: its finest detail is gone. Halved again and again down to one pixel, the smallest is the simplest picture there is of it. The stages run back from there: the smallest first, each twice as fine, the whole picture last.

- **Used by:** recreate/curriculum.py; recreate/tests.
- **Uses:** eye/ladder/levels.py (Levels - the ladder's own halving); numpy.
- **User intention:** "we need to have simpler and simpler images learned on until it has all concepts in the images and then get more complex from there".

### `projects/behemoth_eye/eye/recreate/through_the_eye.py` (128 lines)

RECREATING A PICTURE THROUGH THE EYE ITSELF (the first trainer in this folder ran beside the Eye and used none of its set up - Andrew, 2026-11-26 16:09: "that tells us fucking nothing"). One lesson on one picture: 1. the Eye SEES the picture - heads, adapters, concept pairs woken by their own nodes, the master, the master's order on the action side; looks no concept explains go to the Eye's own hidden finder; 2. the Eye's draw pair DRAWS from the master's answer alone; 3. the drawing is taken from the picture: the DIFFERENCE, in whole grey steps - kept, so drawing plus difference is the picture exactly; 4. the Eye SEES the difference as a picture of its own: what the drawing got wrong is what the Eye does not hold yet, and what of it comes back across pictures becomes hidden concept pairs, by the Eye's own rule; 5.

- **Used by:** eye/tools/recreate_through_the_eye.py; recreate/tests.
- **Uses:** eye/eye.py (Eye: see, teach_order - the heads, adapters, concept pairs with their activation nodes, the master, the master's order), eye/painter.py (Painter - the Eye's draw action pair, asked by the master's answer), eye/heads (Metadata), recreate/simpler.py (stages_of); numpy; (stdlib) time.
- **User intention:** "training where it recreates a exact image ... a way to get all of the smaller concepts in the image that we have not labeled yet"; "simpler and simpler images learned on until it has all concepts in the images and then get more complex from there".

### `projects/behemoth_eye/eye/refined_intake.py` (165 lines)

HOW A CONCEPT PAIR REFINED IN THE LAB COMES INTO THE EYE. The lab (projects/pop_growth_lab) refines a copy of a kept pair and, when the copy is more right with less, leaves a PROPOSAL in the Eye's inbox (<eye home>/refined_in/<mark of the pair's name>.pt): the refined network's kept form and the marks of the rows it was taught on. The Eye takes it in by its own hand, here, the next time that pair is about to be taught - by a set (train_set), a piece (teach), rows (teach_rows) or looks (teach_looks); it is awake, nothing else is changing it, and the teaching's own flow saves it after. `waiting` keeps the look cheap: 1. JUDGED IN PLACE on the pair's own held-back rows that the proposal was NOT taught on. With none, it waits. 2.

- **Used by:** eye/eye.py (Eye._take_refined: before a concept pair is taught by any of the Eye's teachings); projects/pop_growth_lab/lab/refine_run.py (inbox, mark_of, row_mark: how a proposal is named and delivered); eye/tests/test_a_refined_pair_is_taken_in_only_if_it_holds.py.
- **Uses:** eye/keep_if_better.py (share_noise, worse), pairs/pop_net.py (PopNet.restore); torch; (stdlib) hashlib, json, logging, time, pathlib.
- **User intention:** "We need to have the internals of the eyes concept pairs update with the current best from the lab and have the lab as a way to refine concept pairs." 22:24: "start transforming the eye as data on structure comes in."

### `projects/behemoth_eye/eye/relations/__init__.py` (26 lines)

How every two of the Eye's names go together, read from the cascades: synonym, opposite, broader, load order — each a weight, never a label — and a name as a proven weighted mix of others, with plus and minus weights. What is there now is compared with what the Eye has.

- **Used by:** eye/eye.py, eye/keeping.py, eye/hierarchy/, eye/tests.
- **Uses:** eye/relations/{book,gram,four_way,order,mixes}.py.
- **User intention:** "we need to be able to do combined opposites and weighted opposites as well along with synonyms and other differentiations in all sorts of combinations."

### `projects/behemoth_eye/eye/relations/book.py` (489 lines)

WHAT THE EYE HAS: every relation between every two of its names, kept and reaffirmed as it goes. Every set of looks the cascades read is written into it (`saw`): the pairs that were active and how strongly each answered on each look. Every fifth set is held back — written into a second set of sums — so a split or a mix is proven on looks it never learned from (the same "every fifth" each pair holds back). WHAT IS THERE vs WHAT IT HAS: before a set is written in, its own relations are read and compared with the kept ones on the same names, weighted by how much each kept relation rests on. That difference is the set's `gap`: 0, the Eye already knew this; 1, it is all new. The kept relations then take the set in, so a relation that keeps being seen is reaffirmed and one that is contradicted moves. The gap is also what the piece is worth to training (Eye.see gives it back).

- **Used by:** eye/eye.py (Eye.concept_relations, Eye.action_relations — fed by both cascades, read when a part is used alone), eye/concept_cycle.py and eye/action_cycle.py (what fired how strongly, together), eye/hierarchy/ (the tree is built from it), eye/keeping.py, warp2/app/pages/eye_tree.py (through the kept Eye), eye/tests/test_relations.py.
- **Uses:** eye/relations/{gram,four_way,order,mixes,pair_table}.py; torch.
- **User intention:** "It needs to be able to represent the logic of what is there with the logic of what it has and learn and reaffirm that through the training of the master then individual thing cycle."

### `projects/behemoth_eye/eye/relations/four_way.py` (223 lines)

Every relation between every two names, read from the sums at once. `readings` gives them as full tables (names by names), worked a band of rows at a time (BUILD_LOG 2930) - for a small block of names. `pair_readings` gives the very same numbers held only for the pairs that have sums (BUILD_LOG 2931): two names never written together have no relation, and no table as wide as every name squared is made to say so. Two names A and B are compared four ways, each a correlation over the looks they shared: * A is  with B is      — they are on in the same places; * A not with B not     — they are off in the same places; * A is  with B not     — one is on where the other is off; * A not with B is      — the other half of that. From these: * synonym  = the first two together; * opposite = the last two together; * value    = synonym less opposite, halved: -1 (opposite) .. 1 (same).

- **Used by:** eye/relations/book.py (RelationBook.table - pair_readings; gap_of - readings of a small block), eye/hierarchy/hierarchy.py (pair_readings of the held-back sums), eye/growth/ same_concept.py (readings), eye/tests/test_relations.py, eye/tests/ test_relations_are_read_a_band_of_rows_at_a_time.py, eye/tests/ test_relations_are_read_only_for_pairs_with_sums.py.
- **Uses:** eye/relations/gram.py (the sums), eye/relations/sparse_sums.py (rows of the pairs kept; pack, unpack), eye/relations/pair_table.py (PairTable); torch.
- **User intention:** "what does it do to derive opposites and we need to be able to do combined opposites and weighted opposites as well along with synonyms and other differentiations".

### `projects/behemoth_eye/eye/relations/gram.py` (242 lines)

The running sums every relation is read from. Every pair's strength on a look is -1..1: its "is" part is how far above 0 it is, its "is not" part how far below. For every two names seen on the same looks it adds up how their "is" and "is not" parts went together — is with is, is with is not, is not with is not — and how many looks they shared; for every name alone, the sums and sums of squares of both parts and its looks. Nothing is kept of the looks themselves, so it costs the same after a million looks as after one. The sums of two names are kept only once the two are written together (relations/sparse_sums.py, BUILD_LOG 2922): nothing grows with how many names there are, only with how many pairs fired together - so millions of names cost what their firing costs.

- **Used by:** eye/relations/book.py (RelationBook — one Gram for what is learned from, one for what is held back), eye/relations/ four_way.py and mixes.py (read from it), eye/keeping.py (through the book); eye/tests/test_relations.py, eye/tests/test_relations_grow_only_with_what_fires_together.py.
- **Uses:** eye/relations/sparse_sums.py (SparseSums); torch.
- **User intention:** "we need to be able to do combined opposites and weighted opposites as well along with synonyms and other differentiations in all sorts of combinations."

### `projects/behemoth_eye/eye/relations/link.py` (79 lines)

HOW ALIKE THE MASTER'S ACTIVATION LAYER AND EACH SMALL MODEL ARE. For every name, each cycle of every cascade gives two answers: the activation layer's (is this here — relations: ActivationLayer.signed) and the name's own pair's (how strongly it answered on that cycle's looks). Their running correlation over cycles is the name's link: 1, the layer already knows what the model will say; 0, it does not; below 0, they disagree. It is measured first, so that what is done with it — the layer standing in for a model it agrees with, or each teaching the other where they part — can be proven against it.

- **Used by:** eye/eye.py (Eye.concept_link — fed after every cascade that is not quiet), eye/keeping.py, eye/hierarchy/summary.py (for the window), eye/tests/test_merging.py.
- **Uses:** (stdlib) math.
- **User intention:** "we also need to link the small models and the masters activation layers somehow to take advantage of how similar they are."

### `projects/behemoth_eye/eye/relations/mixes.py` (376 lines)

COMBINED AND WEIGHTED RELATIONS. A name's strength can be explained as a weighted mix of other names' strengths, with weights above and below 0 — cold = -1 × hot; lukewarm = ½ hot + ½ cold; "nearly X" = X less a little of Y. The mix is found from the sums alone: every name's signed strength correlated with every other's, then names are added one at a time, each the one that explains most of what is still unexplained. PROVEN, NOT CAPPED: a name joins the mix only while the mix explains more of the held-back looks than it did without it. When a new name stops helping on looks it never learned from, the mix is done — there is no set number of parts. The opposite of a mix is every part at the opposite weight (`opposite_of`).

- **Used by:** eye/relations/book.py (RelationBook.mix), eye/tests/ test_relations.py.
- **Uses:** eye/relations/gram.py (the sums), eye/relations/pair_table.py (PairTable, block_of - the covariance and correlation held only for the pairs that have sums, BUILD_LOG 2931), eye/relations/sparse_sums.py (pack, unpack); torch.
- **User intention:** "we need to be able to do combined opposites and weighted opposites as well along with synonyms and other differentiations in all sorts of combinations." (2026-09-25) "it should be able to do this with combinations of models as well".

### `projects/behemoth_eye/eye/relations/order.py` (136 lines)

LOAD ORDER, from the cascades. In one cascade each name first fires at some cycle; for every two that both fired, the one that fired first loaded first. Kept as running sums: for every two names, how often A came before B less how often after, and how often both fired. The order of A over B is that sum over the count: 1, A always loads first; -1, B always does; 0, no order. Each two are counted at how strongly both fired. On the action side the step an action was taken at is its cycle. `stages` says how alike every two names' places in the order are — the Eye's hierarchy is read mostly from it.

- **Used by:** eye/relations/book.py (RelationBook — load order), eye/ hierarchy/tree.py and influence.py (which side loads first), eye/tests/test_relations.py.
- **Uses:** torch.
- **User intention:** "The models tag the data which creates a load order and from there an influence over time that is the main part to build off of." (2026-09-26) "Their order of firing in activation when accounting for strengthen of concepts. That is where most of it should come form."

### `projects/behemoth_eye/eye/relations/pair_rows.py` (101 lines)

A relation table walked a name at a time: for each name, the later names it has an edge to (`drawn_rows`) or a standing relation with (`standing_rows`), and those numbers. A table held as its pairs (PairTable) is walked through its pairs alone - what it costs is how many pairs there are. A table held in full is walked as it always was (every row of the full table), so small full tables read the same. Two names with no pair have no edge: they never shared a look, and every number of theirs would be nothing.

- **Used by:** eye/relations/web_edges.py (each_edge_of) and eye/concept_web_arrays.py (book_blocks) - the drawn edges of the concept web; eye/hierarchy/summary.py (each_standing) and eye/hierarchy/ relations_file.py (each_row_block) - the relations that stand; eye/tests/test_relations_are_read_only_for_pairs_with_sums.py.
- **Uses:** eye/relations/pair_table.py (PairTable); numpy; torch.
- **User intention:** "It should have millions of concepts in the end and only a few should be tought or fire at any given time". (2026-11-11 21:31): "It works in chunks of time and not in the moment" - the edges are read and saved in the moment.

### `projects/behemoth_eye/eye/relations/pair_table.py` (213 lines)

One table as wide and as tall as every name, held only for the pairs of names that have a number. A pair with no entry reads as nothing (0, or False). It is read the ways a full table was read - one number (`t[i, j]`), one row (`t[i]`), some columns of one row (`t[i, js]`), a block of rows and columns (`block`, `index_select`), its diagonal - and each read costs what the asked pairs hold, never the whole table. `dense()` gives the full table for a small set of names. A table may carry its own diagonal (`diag`): then the number of a name with itself is read from there, whatever the entries say.

- **Used by:** eye/relations/four_way.py (pair_readings - every relation, for the pairs that have sums); eye/relations/mixes.py (the covariance and correlation of the pairs that have sums); eye/relations/book.py, eye/relations/pair_rows.py, eye/hierarchy/tree.py, eye/concept_web_key.py (reads of one); eye/tests/test_relations_are_read_only_for_pairs_with_sums.py.
- **Uses:** eye/relations/sparse_sums.py (pack, unpack - a row and a column as one key); operator; torch.
- **User intention:** "It should have millions of concepts in the end and only a few should be tought or fire at any given time". (2026-12-13 19:44, to the list of what was left not done): "continue".

### `projects/behemoth_eye/eye/relations/space.py` (172 lines)

THE CONCEPTUAL SPACE, AND ITS SCALE. Every name the Eye has sits in one space: two names are as far apart as their answers differ over the looks they shared — the distance of their correlation, √(2(1 − r)): 0, they always answer alike; √2, unrelated; 2, always opposite. Each distance is only known to the looks' own error, 1/√(looks shared). THE SCALE IS SET BY THE REAL CONCEPTS — the ones a person defined, which are known to be different things, and which the Eye can already tell from what they are not (better than chance on what they held back). How close two real concepts ever come (`closest_real`) is how close two different concepts can be.

- **Used by:** eye/growth/close.py (which models are too close and merge), eye/hierarchy/node_pairs.py (whether a group is far enough from its sibling to be a concept of its own), eye/hierarchy/ summary.py (the scale, for the window), eye/tests/ test_merging.py.
- **Uses:** eye/relations/mixes.py (signed_corr, between — every two names' whole answers, and any two combinations'); torch.
- **User intention:** "when two models are to close together the merge into one." "The point is to fill out conceptional space with the model. That should look like real known concepts that can be derived from things we can give examples of ... Then the hidden concepts are things that are as far away from each other as normal concepts usually are down to the minim the real ones are."

### `projects/behemoth_eye/eye/relations/sparse_sums.py` (263 lines)

The sums two names keep together, held only for the two names that were ever written together. Each entry is one pair of names (a row and a column, packed in one whole number) and its four sums (is with is, is with is not, is not with is not, looks shared). A pair never written has no entry and costs nothing; nothing here grows with how many names there are, only with how many pairs fired together. New entries go to a small sorted "fresh" list and are merged into the main sorted list once the fresh list has grown to the square root of the main one - where merging and searching cost about the same. Read back, the sums can be given as a full table for a set of names (`dense`), or as a smaller store of their own (`block`). `mirror` gives a pair kept one way round only its other way round (BUILD_LOG 2931).

- **Used by:** eye/relations/gram.py (Gram.pairwise - the sums every two names keep together); eye/tests/test_relations_grow_only_with_what_fires_together.py.
- **Uses:** threading; torch.
- **User intention:** "And when it learns something it should learn that concept and its chain and run it a layer at a time. It should have millions of concepts in the end and only a few should be tought or fire at any given time".

### `projects/behemoth_eye/eye/relations/spilled.py` (307 lines)

Tables that can leave memory and come back. A set of named tensors that is used like a dict. Told to `spill`, it writes each tensor to a plain file of its own numbers (no packing of any kind) in a folder of this process and drops them from memory; the next time any of them is touched they are read back, exactly as they were, and the files are removed. It says whether it was touched since it was last asked, so only tables nobody is using are let go - one in use stays. `busy` is held around any change made in place, so a table is never written out half changed. While spilled, a block of a table can be read, and amounts added at places of it, in the file itself (block, add_at - BUILD_LOG 2880), so a few numbers never bring every table back; and a new name widens every table in its file (grow - BUILD_LOG 2913).

- **Used by:** eye/relations/gram.py (the pairwise sums of a Gram).
- **Uses:** numpy, torch; warp2/record/kept_file.py (write_kept); stdlib atexit, collections.abc, os, shutil, tempfile, threading.
- **User intention:** "the ram use should be adaptive and all the models should all be spread out like air llm it should not ever have to paws for ram"; 21:36: "The memory should be able to be adaptive moment to moment"; 22:07: "Get all of it done and working".

### `projects/behemoth_eye/eye/relations/web_edges.py` (105 lines)

The edges of the Eye's concept web, for one relation book. Each reading (value, synonym, opposite, broader, shared, stands, and the load order) is read out of its tensor ONCE as plain numbers, and only the twos that are drawn are visited. The old way read every number of every two, one tensor index at a time, and held the runner for more than two minutes after a child (stuck_stacks 2026-11-05 23:50:47, eye.py line 773). Same edges, same numbers, same order. Each row's drawn twos are read at once (BUILD_LOG 2751). A book whose table is held as its pairs is walked through its pairs alone (BUILD_LOG 2931): two names that never shared a look have no edge. each_edge_of gives the same edges one at a time, so a save can write each and let it go (BUILD_LOG 1574; Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment"); edges_of is all of them.

- **Used by:** eye/concept_web_parts.py (WebParts.edges); eye/tests.
- **Uses:** eye/relations/pair_rows.py (drawn_rows - the drawn twos, a name at a time); numpy, torch.
- **User intention:** "It works in chunks of time and not in the moment" - the web's edges are read and saved in the moment.

### `projects/behemoth_eye/eye/replay.py` (68 lines)

Each part's replay store: a fair sample of the examples that have left its kept set — let go once training stopped moving them, or pushed out by newer ones. A training turn teaches some of them beside the new examples, so new learning does not wipe out old. The store holds as many as the most the part has held in its kept set at once (its room), and every example that left has the same chance to be in it (reservoir sampling).

- **Used by:** eye/warp_eye.py (WarpEye.keep, train_pending, save, replay).
- **Uses:** stdlib random.
- **User intention:** never throw concepts away; keep learning without losing what was learned. 2026-10-09, "ok lets get it done" — fix 4.7 of claude/warp2_fix_plan_2026_10_09.md. Method: experience replay for continual learning (Rolnick et al. 2019, arXiv 1811.11682); reservoir sampling (Vitter 1985, Algorithm R).

### `projects/behemoth_eye/eye/room_cycle.py` (69 lines)

BUILD_LOG 2968 (2026-12-15; Muse 3803): before any fix to the pairs' coming and going, measure the cycle itself - how many distinct pairs this process read back, how many times a pair it had let go was read back again, and how many pairs were in memory when room had to be made (the card's size, counted in pairs). Measured 2026-12-15: one teach step's child read back 44,305 pairs in 1 h 42 min against 14,844 kept pairs; whether that is a company too big for the room or the same few coming and going could not be told. These three numbers tell it. BUILD_LOG 2970 (Muse 3807: "how many held pairs were company versus parts, apart?"): each read is also counted by why it was read - "part" (the tree of parts under a concept), "company" (the hierarchy's company), "own" (any other read) - set by eye.Eye._company_in.

- **Used by:** projects/behemoth_eye/eye/keeping.py (release, the deferred load, make_room); its counts ride keeping.ROOM onto the save line (save_phases.ReadsSinceSave); projects/behemoth_eye/eye/tests/test_the_room_cycle_is_measured.py.
- **Uses:** nothing outside the standard library.
- **User intention:** measure and store only; never supply training input or direction.

### `projects/behemoth_eye/eye/save_inside.py` (48 lines)

The inside of the Eye's own save (what the save line calls "eye_pt"), timed in its stages - the concept pairs, the master and activation layers ("apart"), tidying leftover files, building the Eye's kept form, keeping it in the book - with how many pairs and apart parts were looked at, left lazy (not woken) and written. Measured on the real save as it runs; nothing is built, counted or written twice for it.

- **Used by:** projects/behemoth_eye/eye/keeping.py (save - the Eye's own save), projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all puts it on the save line); projects/behemoth_eye/eye/tests/test_the_eye_save_times_its_inside.py.
- **Uses:** stdlib time.
- **User intention:** "get everything to a working state"; measure first. Codex 738 via Muse 2931: keep the changed-pair/apart counts and the kept-construction/persistence intervals on the receipt, so the next change aims at the measured cost, not payload size alone.

### `projects/behemoth_eye/eye/save_pace.py` (292 lines)

How often the Eye writes itself, and which of its files need writing. SavePace lets a save happen only when the time since the last one is large next to what saving itself costs, so saving stays a small share of the work. The pace is measured, not set: a fast save is always due, a slow one waits longer. ChangedFiles writes a file only when its bytes are not the ones it already wrote there. A file can be given in pieces (eye/piece_json.py): its fingerprint is taken piece by piece and it is written piece by piece, so the whole text is never held; the file already on disk is fingerprinted block by block, not read whole (BUILD_LOG 1574; Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment").

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye.save).
- **Uses:** stdlib hashlib, io, os, time; eye/own_temporary.py (each writer's own ".pieces" file, BUILD_LOG 1638).
- **User intention:** the work lives in OneDrive — "Do not move the fucking loom" — so work with it by writing less. 2026-10-16: "lets do that now and get everything to a working state." Measured that day: every Eye save wrote about 1.2 GB (eye.pt 426 MB, pending.pt 326 MB, maps.json 114 MB, concept_web.json 77 MB ...), about 40 s, every 3 min.

### `projects/behemoth_eye/eye/save_phases.py` (225 lines)

The seconds each part of one Eye save took, by name: the Eye's own file, the books beside it, hierarchy.json and concept_web.json. A save that was not due records nothing. The chat turn puts these seconds in its receipt, so a save's total time and each file write show apart. BUILD_LOG 2206 (2026-11-23): every written save also adds one line to save_phases.jsonl beside the Eye (SavePhaseLog), whichever step saved - train_chat runs seldom, so its receipt alone left the 2201 marks unseen. BUILD_LOG 2737: callers can attach the save timer's UTC started_at beside the existing writer PID and at. BUILD_LOG 2968 (2026-12-15; Muse 3803): and the room cycle - reads of a pair let go before, distinct pairs read back, and pairs in memory when room was made (eye/room_cycle.py).

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all), warp2/work/side/chat.py (ChatStep.body — the save's receipt); projects/behemoth_eye/eye/tests/test_every_written_save_logs_its_parts.py, projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_reads.py, projects/behemoth_eye/eye/tests/test_the_save_line_names_files_written_or_skipped.py.
- **Uses:** stdlib json, os, time, datetime, pathlib.
- **User intention:** "It works in chunks of time and not in the moment ... even if we need to breake things into smaller parts" — the save's parts are measured so the slow one can be found.

### `projects/behemoth_eye/eye/set_aside.py` (70 lines)

PARTS OF THE EYE SET ASIDE. A part taught on arrays instead of the dehydrated form cannot be carried into the final Eye, and going on training it is work to be thrown away. Such a part is SET ASIDE: named in `set_aside_parts.json` beside the Eye with why and when. A part set aside is not taught (a lesson for it is refused, saying why) and not trained (the Eye's training turn passes it over). NOTHING IS DELETED: its pairs, its kept examples and its name stay where they are, and taking its name out of the file brings it back exactly as it was.

- **Used by:** eye/warp_eye.py (WarpEye - parts set aside are not trained; EyePart - they are not taught); bench/set_aside_array_parts.py; eye/tests/test_a_part_set_aside_is_not_taught_or_trained_and_is_kept.py.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); (stdlib) time, pathlib.
- **User intention:** "IF PARTS OF THE EYE ARE NOT BEING TRAINED IN THAT FORM THEY ARE USELESS AND CANT BE USED IN THE FINAL FORM". (17:16): "WE ARE GOING TO HAVE TO GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT FORM IN THE EYE ... SO GO ON AND DO THAT." Standing rule: nothing is thrown away.

### `projects/behemoth_eye/eye/sides_read_once.py` (269 lines)

A PIECE'S SIDES BUILT ONCE WHILE ONE JOB TEACHES THEM OVER AND OVER. A clip's smaller things (its web tags) are each taught on the same pieces, one concept after another. Each lesson built every piece's sides again (its value ladder and levels) - the same work, once per smaller thing. Measured 2026-12-04 07:13-07:49 UTC: a picture turn sat 36 minutes in BuildUp.teach, 17 of 19 stack dumps there and 9 of them inside sides_of building ladders. While a SidesOnce is open, a piece's sides are built the first time and handed out again (a fresh dict each time, so a caller adding to it changes nothing kept). Closed, nothing is kept. The piece is held while open, so its id names it and no other. KEPT ONLY WITHIN ROOM (BUILD_LOG 2620): what is kept is counted in bytes and held to a share of the machine's free memory (read once, when the first piece is kept; step_room.SHARE of it).

- **Used by:** eye/concept_cycle.py (sides_of - asks here first), eye/eye.py (Eye.piece_rows and Eye.lesson - ask here first, BUILD_LOG 2623), eye/tests/test_a_clips_rows_are_read_once_for_all_its_smaller_things.py. (BUILD_LOG 2697: BuildUp, which opened one for a clip's smaller things, is retired; a SidesOnce is open only where a caller opens one.)
- **Uses:** numpy (bytes of what is kept); psutil (free memory, when there is one).
- **User intention:** "one would be enough" (a piece is read once and the reading handed to each lesson); (2026-10-02) "long waits for a possible failure are not acceptable".

### `projects/behemoth_eye/eye/signal_carried.py` (218 lines)

A check that each sub-concept connection carries its signal. A sub-concept ("cat paw" under "cat") reaches the rest of the network only through the tag it puts on the place where it fired: every pair that later reads that place gets it in its input. Here, each time a pair fires on a look where a sub-concept's tag is present, the same look is read again by that pair with only that sub-concept's tag left out, as a measuring read (aside False: nothing is learned from it). How much the pair's answer moved is the signal that connection carried. Per sub-concept the book keeps whether it fired, how many reads by other pairs it was in, and how far it moved them in all. A sub-concept that fired but moved nothing anywhere is "silent": its connection does not carry. Observation only: not an input, target or growth signal.

- **Used by:** eye/concept_cycle.py (ConceptRun.carried, filled as pairs fire), eye/eye.py (Seen.carried and the "look" record), eye/warp_eye.py (run_internal_model report "carried").
- **Uses:** eye/space.py (names_vector — the tag reading a look gets); torch.
- **User intention:** "We also need to make sure that the subconcept network systems connects in a way that works." and "If it fires once in that time, it's wired to wherever it needs to go. Matter of fact, it fired means it sent somewhere. ... it only fires itself once and gives that data to those 80 different places."

### `projects/behemoth_eye/eye/small_device.py` (72 lines)

Where the Eye's small concept pairs live: on the graphics card or on the processor, whichever this machine measures as faster for them. Measured once a sitting by teaching a fresh concept pair the same steps on each, never set by hand. User intention (Andrew, 2026-11-08 09:55: "take a look and look for possible improvements"; 08:41: "in training, what works is what should happen"). Measured on this PC (BUILD_LOG 1431): a real concept pair (1-2 nodes) takes 20-25 ms a learn step on the card and 5.5-6.8 ms on the processor, and 3 ms against 0.6 ms to read; a whole tensegrity round on a test concept 41.7 s against 16.2 s. A network this small spends the card's time starting work, not doing it.

- **Used by:** eye/concepts.py (where new concept pairs are made), eye/keeping.py (where saved concept pairs are read back).
- **Uses:** pairs (PopPair, VECTOR, targets), eye/concepts.py (IS, IS_NOT, CONCEPT_INPUT); torch; (stdlib) time.

### `projects/behemoth_eye/eye/sound_head/__init__.py` (24 lines)

THE SOUND HEAD — the picture head's shape, for sound (BUILD_LOG 941): the Eye's concept pairs reading a whole sound (book.py), open to any name. What is specific to sound lives here: the fixed numbers read from a whole sound at any length and the wave read around a point — itself and its neighbours over the wave's own period there (reading.py; Andrew: "a simpler concept ... that more fits the modality", not the picture's flower); every kind of thing done to a true sound in the order sound travels — exact lessons for the concepts of their names, one source among any (makers.py); the ladder of lengths a sound is shown at (showing.py).

- **Used by:** the frame (eye/true_input/) as the sound plug; eye/tests.
- **Uses:** sound_head/book.py, sound_head/makers.py, sound_head/reading.py, sound_head/showing.py.
- **User intention:** "We need to build that out to every other modality. We need to keep the same format styles, like the same vibe, but we need to have it for each modality."

### `projects/behemoth_eye/eye/sound_head/book.py` (51 lines)

The sound head's concepts — the general shape (true_input/book.py) with the sound's own reading. It starts with nothing confined: the kinds a maker can make exactly are added as concepts as their lessons begin (`with_makers`), and anything else is added by name at any time (`add`), or found hidden in sounds and named later.

- **Used by:** the sound head (its lessons and side step, coming); sound_head/tests.
- **Uses:** eye/true_input/book.py (InputBook), sound_head/reading.py (WIDTH — a whole sound as numbers), sound_head/makers.py (TRAVEL — exact lessons for the concepts named after them).
- **User intention:** "a concept is anything. It is something that we can put a name to ... It should be the same as the image that's already made. And it should have the ability to add new things to it."

### `projects/behemoth_eye/eye/sound_head/makers.py` (407 lines)

Every kind of sound error, made exactly from a true sound, in the order sound travels: the SOURCE (too quiet, too loud), the ROOM (echo, reverberation, distance), the MICROPHONE (proximity, clipping, handling rumble, hiss), the MAINS (hum), SAMPLING (a lower rate, fewer bits, dropouts), PROCESSING (compression, a tone tilt, a speed change, a gate), the FILE (cut off, lost blocks, a wrong rate, a level offset). A sound is (channels, samples), signed, -1..1, at a rate the plug carries. Each maker is arithmetic on the true sound, so each lesson's answer is exact; where one needs randomness it is seeded from the strength. A strength that moves samples in time (echo, speed, a wrong rate, dropouts) says how far (`moves`, in samples), as the picture makers say in pixels.

- **Used by:** sound_head/plug.py (TRAVEL), sound_head/tests.
- **Uses:** eye/true_input/makers.py (Maker, Stage, Travel, seeded, strongest_first); numpy; (stdlib) math.
- **User intention:** "we need to cover all error types"; 2026-10-29: the picture head's shape "for each modality".

### `projects/behemoth_eye/eye/sound_head/reading.py` (161 lines)

What a reading pair sees of a WHOLE sound (SoundWide): a fixed set of numbers, worked out from the sound itself at any length and any rate, each near -1..1 — the picture head's rings and quarters, for time and frequency: * part by part along the time (PARTS): the level and the share of high against low in each part, against the whole — so a change over time (an echo's tail, a cut off end, a gate) shows as parts differing; * band by band up the frequency (BANDS, octaves up from the top, so no rate is set): the energy of each band against the whole — a tilt, a lower rate, a hum show here; * the sound's own level, its peak against its level (crest), how much is at the ceiling (clipping), how much is nought (dropouts, a gate), its offset, and the noise floor (its quietest part); * the room kept for metadata (METADATA numbers and a flag), as the picture reading keeps.

- **Used by:** sound_head/plug.py (reading, state, local), sound_head/tests.
- **Uses:** eye/errors/picture_reading.py (METADATA — the same room for metadata numbers every head keeps); numpy, torch.
- **User intention:** the picture head's shape "for each modality", "keep the same format styles, like the same vibe".

### `projects/behemoth_eye/eye/sound_head/showing.py` (61 lines)

How a sound is shown for a lesson: the ladder of lengths, smallest first, the last its own — the rate made 1/8, 1/4, 1/2, then its own (as a picture is shown 1/8, 1/4, 1/2, full) — the truth always at its own rate; a rung is skipped when it would leave the sound's longest wave fewer than two samples — the wave would be gone — worked out from the sound itself (no number set here). `shown_at` reads exactly between the samples; the truth is never touched. User intention (Andrew, 2026-10-26: "then lets do that and have a system for it" — the size ladder; 2026-10-29: the same shape for each modality).

- **Used by:** the sound head's lessons (coming); sound_head/tests.
- **Uses:** sound_head/makers.py (_read), sound_head/reading.py (period_at — the wave's length at a point); numpy.

### `projects/behemoth_eye/eye/space.py` (67 lines)

The shared concept space every head reads into and every pair reads from, and the one way a name becomes a place in it. A name always lands on the same place with the same sign, on every machine, so a concept is the same concept whichever head it came in by.

- **Used by:** eye/space_pair.py, eye/tags.py, eye/prime_space.py, eye/concepts.py, eye/actions.py, eye/activation.py, eye/hidden_finder.py, eye/eye.py.
- **Uses:** pairs/fronts.py (named_vector); torch, numpy; hashlib, math, functools (bounded immutable name-location cache).
- **User intention:** "All concepts will be shared across modalities."

### `projects/behemoth_eye/eye/space_pair.py` (76 lines)

A pair whose answer is a place in the shared space rather than a class: two separate pop networks, no gate between them — one trained normally, one on the inverse — and the answer is the normal one plus the inverse one reversed at its earned share, each number squashed into -1..1. It is how a head's side is adapted into the shared space, and what the master is. An adapter is taught to land a piece where its concept is in the shared space (so a concept is the same whichever head it came by); the master is taught the conclusion the whole unit came to (training/stages.py).

- **Used by:** eye/adapters.py (one per head side), eye/eye.py (the master).
- **Uses:** pairs/pop_pair.py, pairs/fronts.py, pairs/inverse_share.py, eye/space.py; torch.
- **User intention:** "every network in the fucking eye should be that fucking network" — a pair of pop networks; "If things dont fit we will just build universal adapters for input and output but we should only do that were needed."

### `projects/behemoth_eye/eye/step_room.py` (113 lines)

How much a step may take: the memory free where it runs (the graphics card's own, or the machine's), and what one row of a step was measured to cost there. A step is given half of what is free — the other half is left for everything else running beside it — so its size follows the memory there is, never a count set by hand. User intention (Andrew, 2026-10-03: "ok how is it now"; measured the same night: teaching 226 pictures in one step per level took the runner to 23 GB of committed memory on a 16 GB machine, the card spilling into the machine's memory and the machine paging).

- **Used by:** eye/painter.py (Painter.learn_many: how many pictures' lessons are built at once, and how many rows one step teaches).
- **Uses:** torch; psutil (when there is one).

### `projects/behemoth_eye/eye/subnetwork_hold.py` (111 lines)

While a labeled concept pair trains, the subnetwork it is built from is held still, so the parts it stands on do not move under it while it learns. Its subnetwork is (1) its sub-concepts by name — every concept named "<it> ..." (cat -> cat paw, cat paw pads; the sub-concept guesses are named that way, warp2/ask/subconcept_tries.py) — and (2) every pair it has fired on top of in the cascades (eye/dependencies.py). Only pairs already awake are held: holding a sleeping one would wake it, and a sleeping one cannot be trained in this step anyway. Whatever was frozen before stays frozen after; only what this hold froze is let go. HELD AND FREE IN THE SAME MEASURE (BUILD_LOG 2927).

- **Used by:** eye/eye.py (Eye.teach, teach_rows, teach_looks), eye/concept_blocks.py (fitted_block).
- **Uses:** eye/tree_bottom.py (is_bottom - who has no chain to hold or free, BUILD_LOG 2938); eye/dependencies.py (what a pair fired on top of — read from the Eye's concept_dependencies); (stdlib) nothing else.
- **User intention:** "the subnetwork of any labeled concept pair should freeze when training and part of a subnetwork concept hierarchy to prevent internal drift." BUILD_LOG 589. (2026-12-13 18:36): "when they are frozen is improtant and it should train with and without in the same measure."

### `projects/behemoth_eye/eye/synthetic/__init__.py` (22 lines)

Synthetic data for small sets: variations of a raw example (what it is), void and near misses (what it is not). And when a tag-token held by a synthetic pair has converged into a concept (converging.py).

- **Used by:** eye/eye.py (train_set, learn_raw, made_from, tokens held by synthetic pairs), eye/keeping.py, eye/tests.
- **Uses:** synthetic/making.py, synthetic/converging.py.
- **User intention:** "use synthetic data"; raw concept training is "one raw example + synthetic", as in SINGLE_POINT_OF_TRUTH.

### `projects/behemoth_eye/eye/synthetic/converging.py` (129 lines)

When a tag-token nobody owns has converged into a concept. Each time a piece is seen, every held token's tags are compared with every known concept's tags on the same side: how much the places and strengths agree, by a smooth overlap (a kernel cosine, -1..1: 1 is the same places with the same sign). The agreement of every token with every concept is kept as a running mean, and so is the usual agreement of all of them and its spread. A token has converged into a concept when it has agreed with it in more than one piece, and on average more than tokens usually agree with concepts, by more than that usually varies — judged against what was seen, never a set number. The merge itself is tried through the creation cycle (growing.py): kept only if the Eye does no worse on its held-back pieces.

- **Used by:** synthetic/__init__.py, eye/eye.py (after each piece is seen), eye/growing.py (merges tried through the creation cycle), eye/keeping.py; eye/tests.
- **Uses:** eye/tags.py (_overlap); numpy; (stdlib) math.
- **User intention:** "hold, process, and ultimately merge these unassigned tokens into the canonical concepts they belong to once convergence is reached."

### `projects/behemoth_eye/eye/synthetic/making.py` (120 lines)

Three kinds of made data, all in the example's own shape and value type: * variation — the same thing moved, turned and recoloured: a shift along every space and time axis (up to an eighth of its length, edges filled from the nearest point), a flip along a random set of space axes, and its values scaled and moved within its own range. Text, actions, records and webs are never varied: moving their values changes what they say. * void — random values across the example's own range. From SPOT: "Random cannot be memorized ... It is the COMPLETE negative." * near miss — the example's own values in a different arrangement: each axis cut in quarters and the pieces shuffled. The same statistics, a different thing. Everything is drawn from a generator seeded from the example's own bytes, so the same example always gives the same made data.

- **Used by:** synthetic/__init__.py, eye/eye.py.
- **Uses:** heads/shapes.py; numpy; (stdlib) hashlib.
- **User intention:** "One raw example + synthetic".

### `projects/behemoth_eye/eye/tags.py` (354 lines)

The tag layer over one piece of data. The data is never changed; tags sit on places over it. A tag says which concept, how strongly (-1..1), where (any real-valued place, so between points and past the ends too — the hidden places), over how much, and who put it there: a pair as the Eye saw it, or a person. What a look sees of the tags is every tag weighted by how much it overlaps the look, smoothly — so what was tagged before is fed back in with the data.

- **Used by:** eye/concept_cycle.py, eye/eye.py, synthetic/converging.py.
- **Uses:** eye/space.py, eye/overlap.py (also its CUT_WEIGHT temperature and CutGuard, BUILD_LOG 641), ladder/looks.py, heads/shapes.py; numpy, torch; (stdlib) dataclasses.
- **User intention:** "It should treat text like a image with all of the tokens being pixels that can be tagged with data when it sees it." "the concept of the hidden part of the sentence or data should be a thing that can be tagged into as well such and the hidden or implied I."

### `projects/behemoth_eye/eye/tasks.py` (159 lines)

THE SMALLER ONES: A CONCEPT THING AND AN ACTION THING. The master is the concept side, then the master network, then the action side. Each smaller one — each part of the WARP's Eye, a task such as decide, worth, judge or blocks — is just the two things, with no master between: * its concept thing: its own concepts, read on the piece (with its group, Eye.readings), and the concept of the task itself ("task: <part>") — taught that this task's pieces are it and other tasks' pieces are not; everything the task uses is kept under it (`used`); * its action thing: an action pair of its own that chooses among the task's classes from what its concepts answered (the answers as one place in the shared space), taught by what the WARP did.

- **Used by:** eye/eye.py (Eye.tasks), eye/warp_eye.py (EyePart — each part is a task: made, read and taught through here), eye/keeping.py, eye/hierarchy/summary.py (each task for the window), eye/tests/test_tokens_and_tasks.py.
- **Uses:** eye/actions.py (ActionPair, ACTION_INPUT), eye/activation.py (REST), eye/space.py (names_vector), pairs/pop_pair.py; torch; (stdlib) math.
- **User intention:** "the master should be the concept thing then master network then action thing then the smaller ones should be just the concept thing and the action thing." He chose: each part's action thing is its own choice. "It should try to spawn new concepts from the tokens they see ... to all be under the concept of that task." "the action side should have all of the functions as the concept side".

### `projects/behemoth_eye/eye/taxonomy.py` (644 lines)

Multi-concept taxonomy, subtype discovery, and ability balancer: 1. Connected Concepts: Identifies and reinforces associative concepts already connected to the primary subject (e.g., feline, mammal, pet). 2. Named Subtypes: Maps out distinct, named varieties and breeds of a thing (e.g., tabby cat, siamese cat, black cat, kitten) from dataset tags and taxonomy trees. 3. Structural & Anatomical Parts: Maps out explicit component parts (e.g., cat ears, cat eyes, cat whiskers, cat paws, cat tail) and their named subtypes (pointed ears, striped tail, green eyes). 4. Ability Balancer: Tracks competence across all known concepts, subtypes, and parts, calculating equalizing weights to train up all aspects to the same level of ability.

- **Used by:** eye/warp_pictures.py, warp2/ask/picture_round.py.
- **Uses:** numpy, json; stdlib pathlib, collections, re.
- **User intention:** "and just try to have everything at the same level of abality and try to train up all it knows equaly also we should have it try to learn concepts that it already has connection to as well and have it try to map out subtypes that it can get names for when training on things. We should also do the same for parts of a thing."

### `projects/behemoth_eye/eye/tensegrity/__init__.py` (26 lines)

Tensegrity training: learning from small sets by measuring how training on each example (and each group) pulls every other, at 1, 2, 3, 5, 10, 20 ... trains, until the pattern is clear, then training all of them to one level with the weights that knowledge gives, and keeping the best.

- **Used by:** eye/eye.py (train_set, learn_raw), eye/warp_eye.py (parts), eye/tests.
- **Uses:** tensegrity/{counts,trainable,influence,level,groups,objective, field_map,trainer}.py.
- **User intention:** see claude/tensegrity_training.md. "The point is to get a knowledge of how and what trains to the desired goal. It will of course take the best that will do so."

### `projects/behemoth_eye/eye/tensegrity/counts.py` (28 lines)

The pattern of how many trains each round tries: 1, 2, 3, 5, then ten times those — 10, 20, 30, 50 — then 100, 200, 300, 500, and on. The same pattern gives the group sizes.

- **Used by:** tensegrity/trainer.py.
- **Uses:** nothing.
- **User intention:** "1 time 2 times 3 times 5 times then 10 then 20 and on in that patten". "in small groups in numbers of the same pattern".

### `projects/behemoth_eye/eye/tensegrity/field_map.py` (226 lines)

The map of what each training does to the whole. It holds: * every measured unit (one example, or a group trained together): at each count, how the loss of every example of the set changed, and how every watched example changed — examples never trained on (the concept's held-back pieces), so the map also shows what a training does beyond what it was taught; * every plan that was tried for real: its weight on each example, what the map predicted, and what actually happened. A prediction adds each unit's measured change together. Training several examples at once is not the sum of training each alone, so every real trial also measures that difference (its residual), and the map corrects later predictions by it, smoothly: near a tried plan the correction is what was measured there, fading with distance in weight space (a Gaussian whose width is the usual spacing of the tried plans).

- **Used by:** tensegrity/trainer.py, tensegrity/__init__.py; eye/tests.
- **Uses:** tensegrity/level.py (response), tensegrity/objective.py; torch; (stdlib) math.
- **User intention:** "the point was to have a analysis done on the results and how they affect the model ... You need to map how things change and use that to see what each training does the the whole that is the entire point."

### `projects/behemoth_eye/eye/tensegrity/groups.py` (50 lines)

Small groups of examples, for measuring what groups pull. Examples that pull each other are put side by side (ordered along the strongest direction of the mutual pull), then cut into groups of the size asked for. The last group takes whatever is left over, so every example is in exactly one group. Groups are then grouped the same way, by the pull between groups (`unit_pull`), and so on until it stops.

- **Used by:** tensegrity/trainer.py.
- **Uses:** torch.
- **User intention:** "It will do this in small groups in numbers of the same pattern. Then it will do that same thing with the groups."

### `projects/behemoth_eye/eye/tensegrity/influence.py` (102 lines)

How much everything changes everything. For each unit (one example, or a group of examples trained together), from the checkpoint: train it a number of times (as a weight), measure the change in loss on every example — and on every watched example, never trained on — and go back. The rows of the table are the units, the columns the examples; a negative number is a pull toward being right. Whether the pattern is clear is read from the tables themselves: each table divided by its count is what one train does; when that stops becoming more alike from one count to the next, the pattern has shown itself.

- **Used by:** tensegrity/trainer.py.
- **Uses:** torch, tensegrity/simulated.py (the tables worked out on copies of the weights, checked against one real unit).
- **User intention:** "it will take that data and see how much everything changes everything" — "until it gets a clear pattern of what and how what pulls what".

### `projects/behemoth_eye/eye/tensegrity/level.py` (98 lines)

Level training from the map. For each unit, what training it any number of times does to every example is known at the counts measured (and nothing at zero). Between two measured counts the field is known, so a part-count there is read by straight-line interpolation; beyond the last measured count nothing is known, so no weight goes there. A plan gives each unit a weight. Its predicted losses come from the map (field_map.py): the units' changes added together, corrected by what real trials showed training together does. The plan starts from the level move — every unit together, each kind brought to one level, at every amount the map knows — and is then refined one unit at a time, over and over, trying every whole count measured and a part-count halfway between neighbours, keeping any change that brings the predicted score closer to the goal (objective.py), until none does.

- **Used by:** tensegrity/trainer.py (plan), tensegrity/field_map.py (response); eye/tests.
- **Uses:** torch.
- **User intention:** "use that data to try to do level training on all examples" — "it will only do partials when a field is known to just give a mathematical clarity to a desired point of resolution of the situation."

### `projects/behemoth_eye/eye/tensegrity/objective.py` (80 lines)

What "the desired goal" is, measured on a set's losses. Every example is answered right once its loss is below the undecided point — the loss of answering every class equally, ln(number of classes). How far the set is from the goal is how far above that point each example still is, each class's mean taken and the classes averaged, so a class with few examples counts as much as one with many, and pushing one class over the line to bring another down is seen as the step back it is. Two sets equally far from the goal are told apart by the mean loss (how surely they are answered). A score is (distance, mean); lower is better, the distance first.

- **Used by:** tensegrity/level.py, tensegrity/field_map.py, tensegrity/trainer.py.
- **Uses:** torch; (stdlib) math.
- **User intention:** "The point is to get a knowledge of how and what trains to the desired goal. It will of course take the best that will do so." "a desired point of resolution of the situation".

### `projects/behemoth_eye/eye/tensegrity/simulated.py` (274 lines)

What training each unit would do, worked out instead of trained out. The map measures, for every unit, the change in loss on every example after training that unit `count` times from the checkpoint. Each of those trainings is the optimizer's own Adam(W) steps, so they can be done on a copy of the weights: the same steps, the same moments, the same share moves, and nothing restored, because nothing was changed. One unit is always also trained for real and compared; if the two differ (a growth turn or an edit the copy cannot follow), the real way is used for the whole table.

- **Used by:** tensegrity/influence.py (measure).
- **Uses:** torch (torch.func.functional_call), pairs/targets.py, pairs/inverse_share.py (combine).
- **User intention:** tensegrity shows what makes improvements so training goes to what helps - "use the best of everything", "as deep as possible for all the knowledge before us". Measured (BUILD_LOG, 2026-11-08): the simulated step reproduced the measured map at correlation 1.0 for 1, 3, 10 and 20 trains.

### `projects/behemoth_eye/eye/tensegrity/trainable.py` (281 lines)

What tensegrity training needs from a model, for a pair of pop networks and a small set of examples: a checkpoint and a way back to it, training some examples each as many times as its weight (real steps, a part-weight as a part of a step; a network with no node gets one before the checkpoint), and the loss on every example of the set and on every watched example (measured, never trained on). The loss is of the pair's own output — the normal network plus the inverse reversed at its earned share — since that is what it answers.

- **Used by:** tensegrity/trainer.py, eye/eye.py, eye/warp_eye.py.
- **Uses:** pairs/pop_pair.py, pairs/pop_net.py (each network's _keep_one, at the checkpoint), pairs/inverse_share.py (combine), pairs/targets.py; torch; (stdlib) copy, math.
- **User intention:** "make a checkpoint for a model and then it takes the limited trainset and trains on one example then see the the loss then it will test how it then does on all the examples".

### `projects/behemoth_eye/eye/tensegrity/trainer.py` (342 lines)

One round of tensegrity training on a small set. Everything it does is written into one map of what each training does to the whole (field_map.py), and every decision is made from that map: 1. checkpoint; measure every example's loss, and every watched example's (never trained on); 2. singles — for each count in 1, 2, 3, 5, 10, 20 ...: train each example that many times (real steps) from the checkpoint and put its change on every example, and on every watched one, into the map; stop when the pattern is clear and more trains no longer help (or at the caller's limit); 3. groups — group sizes 2, 3, 5 ... ordered by the measured pull, measured the same way; then the groups of the best grouping are grouped again by the pull between them, level after level, until two groups can no longer be made ("until it stops"); 4.

- **Used by:** tensegrity/__init__.py, eye/eye.py, eye/warp_eye.py.
- **Uses:** tensegrity/{counts,influence,level,groups,field_map, objective}.py; torch.
- **User intention:** see claude/tensegrity_training.md — "You need to map how things change and use that to see what each training does the the whole that is the entire point."

### `projects/behemoth_eye/eye/token_collision.py` (80 lines)

TWO PAIRS CLAIMING ONE TOKEN. A numbered synthetic pair made before BUILD_LOG 1508 can hold a token that another pair is already named for. Making the token's pair a second time was a name collision, and train_eye died on it (2026-11-11 11:16: "there is already a pair for 's5'"). BUILD_LOG 1517 stopped the crash by teaching the named pair and letting the token go, unmeasured. Here the two are settled by evidence: * tried as THE SAME concept: the pair of that name is taught the token here and the holder lets the token go - one change, through the creation cycle's trial, so it is measured on held-back pieces and kept only if the score did not drop (growth/cycle.py); * if the trial is undone, they are DIFFERENT: both stay as they are, the token stays with its holder, and the token is not tried again this run.

- **Used by:** eye/token_concepts.py (TokenConcepts.spawn - a held token whose name is already another pair's), eye/tests/ test_two_pairs_claiming_one_token.py.
- **Uses:** the Eye (growth.trial - one change, measured on held-back pieces, kept or undone; teach_looks).
- **User intention:** "Build a proper system for when two concepts take the same token. Never crash on a name collision ... Decide by evidence whether the two are the same concept ... or different concepts ... Gate every merge on held-out pieces and keep it only if the held-out score doesn't drop. Log each decision in the journal." BUILD_LOG 1531.

### `projects/behemoth_eye/eye/token_concepts.py` (164 lines)

EVERY TOKEN THE EYE KEEPS SEEING GETS A CONCEPT OF ITS OWN. A token no concept owns is first held, with others, by a numbered synthetic pair (eye.py `_held_from`). Here a held token is given a concept of its own name — the concept of that token — when need says so: * it has come back (held on more than one piece); * it is not a hub: its spread (how evenly everything fires on it, hierarchy/placing.py) is no more than the usual token's — a token that fires with everything names nothing; * its holder answers its place poorly: what a concept of its own would bring is how far the holder is from saying "is" there; * that, per second a token concept costs, is at least what the token concepts already made are learning a second (need_rule.py). The new concept is taught its token's place as what it is and the rest of the piece as what it is not, and its holder lets the token go.

- **Used by:** eye/eye.py (Eye.token_concepts — after each look that is not quiet), eye/keeping.py, eye/tests/test_tokens_and_tasks.py.
- **Uses:** eye/token_collision.py (two pairs claiming one token), eye/need_rule.py (Need), eye/pace.py (Pace), eye/turn_clock.py (whether the turn has ended), the Eye (its holders, the hierarchy's spreads, `here_and_away`, `teach_looks`, receipts); torch; (stdlib) time.
- **User intention:** "It should try to spawn new concepts from the tokens they see and that should be the concept of that token that should activate higher more in-depth concepts for the task at hand to all be under the concept of that task."

### `projects/behemoth_eye/eye/token_fold.py` (83 lines)

One concept, more than one way of writing its token. "Data" and "data", "cat paw" and "cat_paw", a full-width letter and its plain one are the same word written differently: two tokens for the same concept. The fold key is the name with its Unicode forms made one, its case folded, trimmed, and every run of spaces, underscores and hyphens made one space. A name with no letter or digit in it (".", "-", "?") is a token of its own and is kept exactly as written. Plurals ("cubes"/"cube") are not folded here: whether they are one concept is for evidence (synthetic/converging.py), not for spelling.

- **Used by:** eye/eye.py (Eye.named), eye/token_concepts.py, eye/growth/gaps.py (fold gaps); eye/tests.
- **Uses:** (stdlib) re, unicodedata.
- **User intention:** "There are no junk concepts those are meant to be there, and there should be a system to fold capital letter duplicates and things like that as 2 different tokens for the same concept." "It is probably meant to happen through concept pair merging." The KG: InputBook.add - "a name already there is the same concept (nothing is made twice)"; Graduation.vote - names compared "trimmed and in lower case, so 'Bear' and 'bear ' agree"; WARP1 architecture - synthetic pairs merge into hidden/concept pairs ("merged after convergence"), a concept retires when "redundant with canonical concept".

### `projects/behemoth_eye/eye/tools/recreate_pictures.py` (89 lines)

The recreating curriculum run on a folder of pictures: simplest first, one line said for each pass. The book of found concepts is kept (book.pt, picked up again by the next run), with each concept as a small picture and a list of where it was found, for naming. `minutes` is how long it may run (0: until it is done); `stages` how many stages to go from the simplest (0: all). (BUILD_LOG 2281) `simple`: that many simple pictures (recreate/simple_pictures.py, `side` pixels) are learned first, all their stages; the folder's pictures come after - simple first, more complex from there. (BUILD_LOG 2314) `who asks`: a kept book without the stamp is taken only when a person's name is given here; every restore, taken or refused, leaves a line in restores.json beside the book.

- **Used by:** by hand (BUILD_LOG 2280): python recreate_pictures.py [picture folder] [minutes] [out folder] [stages] [simple] [side] [who asks].
- **Uses:** eye/recreate (Curriculum, Recreation, PatternBook), recreate/sheet.py; numpy, torch, PIL.
- **User intention:** "training where it recreates a exact image ... a way to get all of the smaller concepts in the image that we have not labeled yet"; "simpler and simpler images learned on until it has all concepts in the images and then get more complex from there".

### `projects/behemoth_eye/eye/tools/recreate_through_the_eye.py` (58 lines)

The recreating curriculum run THROUGH AN EYE on a folder of pictures (a new Eye, so the live one is not touched): simplest first, one line said for each pass - how far the drawing made from the master's answer is from the picture, the hidden concepts the Eye made, what fired, what the master's order placed.

- **Used by:** by hand: python recreate_through_the_eye.py [picture folder] [minutes] [stages].
- **Uses:** eye/recreate/through_the_eye.py (EyeRecreation), eye (Eye); numpy, PIL.
- **User intention:** the trainer must use the Eye in its correct set up.

### `projects/behemoth_eye/eye/tools/see_pictures_with_nodes.py` (87 lines)

A fresh Eye taught one concept on real pictures (the first picture is it, the others are not), then shown each picture: which concepts fired before the master (each cycle), which concepts were woken on the action side after it, and every concept node's answer. Shows the detached activation nodes working on real pictures. (BUILD_LOG 2279): the "say" action is then taught on each picture ("it" on the first, "not it" on the others), which also teaches the master's order (the concepts that fired, then the action); each picture is shown again and the order the master built on the action side is printed.

- **Used by:** by hand (BUILD_LOG 2253 image check).
- **Uses:** eye/__init__.py (Eye), eye/heads/readers.py (PictureReader via eye.heads.readers).
- **User intention:** "ok get it done and test it out on a image".

### `projects/behemoth_eye/eye/training/__init__.py` (26 lines)

Training the Eye in the stages Andrew named: each pair on its own, then with the master, then as dependency units — plus teaching at places, teaching "nothing here", and self-training from the negative side. First version; its open points are in training/NOTES.md.

- **Used by:** eye/growing.py, eye/warp_eye.py, eye/tests.
- **Uses:** training/stages.py.
- **User intention:** "The concept pairs and the action pairs will be trained independently then with the master and when a concept forms dependencies from the activation system when they are trained that unit will be used and trained the same will be the case for the action ones."

### `projects/behemoth_eye/eye/training/stages.py` (180 lines)

The training stages, first version: * on its own — `Eye.teach` (whole pieces) and `teach_at` (the places in a piece where the concept is, against the parts away from them); `teach_nothing` teaches the activation layer that a piece holds nothing it knows; * with the master — `teach_master` teaches the master the conclusion the unit came to on a piece (its tags, pooled); `train_with_master` runs a set of pieces through the whole unit, teaching the concepts on each, then the master on what the unit then concludes; * as dependency units — `teach_unit` teaches every pair of a unit on the same pieces in the same pass, so what depends on what stays true; * self-training — `self_train` turns each pair's set-aside inverse readings into examples for its normal network, weighted by how sure the inverse network was and by the share of the output the pair has earned for it (the better the pair has done, the more the inverse is trusted), then lets those readings go.

- **Used by:** training/__init__.py; eye/growing.py (self-training each round of growth); eye/tests.
- **Uses:** eye/eye.py (Eye), eye/space.py (names_vector), eye/concepts.py, eye/concept_cycle.py (sides, looks, adapter rows), (IS, IS_NOT), eye/activation.py (REST); torch.
- **User intention:** "All concepts will be shared across modalities." "The point of the negative side is a later mechanism for self training." "the negative network is trained on the world so the better the system does the more likely its inverse is the right answer."

### `projects/behemoth_eye/eye/tree_bottom.py` (50 lines)

WHICH PAIRS ARE THE BOTTOM OF A TREE. A token's own pair is: it is made for something in the data itself, nothing feeds it but its own token, and it has no chain. A label a lesson or a person put on a piece ("cat", "sphere", "can_opening") is NOT - it is what the trees are for: it is made of smaller concepts, it is asked when what feeds it is on the piece, it is given what it rests on, its chain is taught, and it is counted above the tokens. Both kinds of pair are made the same way (ConceptBook.add_synthetic, kind "synthetic") and differ only in who gave them, which each pair keeps in `defined_by`.

- **Used by:** eye/eye.py (Eye.teach_looks - who is given what it rests on), eye/fed.py (Fed - who waits for feeders, who is asked by its own token only), eye/tree_shape.py (tree_shape - who is counted above the tokens), eye/tree_explore.py (Explorer - who is tried outside its tree), eye/subnetwork_hold.py (SubnetworkHold - who has a chain to hold or free); eye/tests/test_a_label_a_lesson_gave_is_not_the_bottom_of_a_tree.py.
- **Uses:** nothing but builtins.
- **User intention:** "every concept is bore out of smaller and smaller concepts" (design/ANDREW_DESIGN.md); 2026-12-05 13:18: "EVERY PART THAT TRAINS THE EYE SHOULD BREAK ITSELF DOWN INTO BASIC CONCEPTS"; 2026-12-13 13:51: "they should form trees that funnel into bigger concepts"; 2026-12-13 23:48, of a tree growing from few looks: "AND IT COULD GROW FROM TWO".

### `projects/behemoth_eye/eye/tree_explore.py` (105 lines)

WHO IS TRIED OUTSIDE ITS TREE. The trees decide who may fire (eye/fed.py), so a concept nothing on a piece feeds would never be met there again - and no tree could grow. Each cycle a few such concepts are read quietly (their pair answers; nothing is tagged, fed or said), to see whether they fire here: * first, every concept with a link on trial under something on the piece (eye/tree_trials.py) - a trial is proven or dropped only by being read again; * then new ones, as many as were asked this cycle times what exploring pays (Trials.pay), so it costs with what fires, never with how many concepts the Eye holds. Half are the concepts closest to what is here - those that ran together with it before - the thinnest trees first (need: a concept with few feeders has the most to gain); the rest are taken in turn through every concept above the tokens, so each is tried as little as any other.

- **Used by:** eye/concept_cycle.py (ConceptCycle._explore - which concepts are read quietly each cycle), eye/eye.py (Eye.rewired makes it from the Eye's own books); eye/tests/test_the_eye_explores_to_grow_its_trees.py.
- **Uses:** eye/tree_bottom.py (is_bottom - a label a lesson gave is tried like any concept, BUILD_LOG 2938); eye/fed.py (Fed.order - the pairs, in the order they were made), eye/tree_trials.py (Trials), eye/dependencies.py (Dependencies.count - how thin a concept's tree is); math.
- **User intention:** "does it explore the rest of the concepts to see if it can grow its tree" (16:20): "lets get it done".

### `projects/behemoth_eye/eye/tree_read.py` (91 lines)

IN A LOOK A CONCEPT READS ITS OWN TREE (BUILD_LOG 2947). Every pair asked in a cycle read the same rows, and those rows carry every tag on the piece: the tokens, and every concept that has fired - whether or not it has anything to do with the pair being asked. A label's pair is fitted on the piece's tokens; asked a cycle after another label fired, it read that label's tag, which it had never been taught with, and answered anything. Measured on small Eyes (2026-12-14, _claude_scratch/node_fit_1214/final_seed1.jsonl): on pieces where the pair alone said -0.98 ("not this"), the same pair fired at 0.95 one cycle after another label had fired there, and the look named it. Here a pair above the tokens is asked on the rows with this taken off: its own tags, and the tags of every concept above the tokens that is not under it in the trees.

- **Used by:** eye/concept_cycle.py (ConceptCycle.run - the rows a pair above the tokens is asked on); eye/tests/test_a_pair_reads_its_own_tree_in_a_look.py.
- **Uses:** eye/space.py (names_vector - a name's place in the part of a row that carries the tags), eye/tree_bottom.py (is_bottom), eye/chain_turns.py (chain_below); torch.
- **User intention:** "The concepts should fire in layers and they should feed into each other. That should narrow them down because they should form trees that funnel into bigger concepts." "every concept is bore out of smaller and smaller concepts".

### `projects/behemoth_eye/eye/tree_shape.py` (60 lines)

HOW MUCH OF WHAT THE EYE KNOWS FUNNELS INTO SOMETHING BIGGER (a link into a token's own pair is not a funnel and is not counted, BUILD_LOG 2929). Counted over every concept: how many feed a concept above them (the tree's links, eye/dependencies.py, and the named parts, eye/prerequisites.py), how many are above a token (not a token's own pair), and how many of those have anything feeding them. `thin` is the share of all concepts that feed nothing: 1 when nothing has grown above the tokens, falling as trees form (the few at the top always feed nothing). It is what the warp's chooser reads as the Eye's need to grow its trees.

- **Used by:** eye/warp_eye.py (WarpEye.save writes it beside the Eye as trees.json), warp2/make/training_needs.py (reads trees.json - thin trees are a need); eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py.
- **Uses:** eye/tree_bottom.py (is_bottom - a label a lesson gave is counted above the tokens, BUILD_LOG 2938).
- **User intention:** "they should form trees that funnel into bigger concepts." (18:36, to making thin trees part of what counts as worst when lessons are chosen): "do so".

### `projects/behemoth_eye/eye/tree_tally.py` (66 lines)

WHAT THE TREES DID, COUNTED. Running counts over every look the Eye has made since the trees decided who fires: how many looks and cycles; how many concepts the trees asked, how many ran and fired; how many quiet reads exploring made, how many fired, how many links it proved and dropped, and the seconds it took beside the seconds the cascade's own pairs took; and how many bigger concepts were made from what fired together. Kept with the Eye and written beside it at every save, so the live Eye can be read without opening it. User intention (Andrew, 2026-12-13 19:44, to the list of what was not yet done - the counts from the live Eye first): "continue". (2026-10-16): "you should be telling me what's going on, not asking".

- **Used by:** eye/eye.py (Eye.tree_tally - counted after every look that is not quiet), eye/keeping.py (kept with the Eye), eye/tree_shape.py (written beside the Eye in trees.json); eye/tests/test_what_the_trees_did_is_counted_and_written.py.
- **Uses:** nothing but builtins.

### `projects/behemoth_eye/eye/tree_trials.py` (173 lines)

THE TRIALS A TREE GROWS BY. When a concept that nothing on a piece feeds is read quietly (eye/tree_explore.py) and fires where some name was present, a link "that name feeds this concept" goes ON TRIAL - it is not yet a link of the tree. From then on the concept is read quietly whenever that name is on a piece, and the trial counts how often it was read with the name there and how often it fired where the name was. * PROVEN: its rate of firing with the name there stands above its rate without it (or, never read without it, above what quiet reads usually do) by more than its own error, 1 / the root of its reads - the rule the Eye's relations use for "stands". The caller then writes it into the tree for good.

- **Used by:** eye/tree_explore.py (Explorer - how much to explore, who is waiting on a trial), eye/concept_cycle.py (ConceptCycle._explore - every quiet read is told here), eye/eye.py (Eye.tree_trials), eye/keeping.py (kept with the Eye), eye/warp_eye.py (WarpEye.save - trials whose name did not come back are let go); eye/tests/test_the_eye_explores_to_grow_its_trees.py.
- **Uses:** math.
- **User intention:** "does it train for the trees formation does it explore the rest of the concepts to see if it can grow its tree" (16:20, to the plan kept in design/ANDREW_DESIGN.md): "lets get it done". (2026-12-06, the rule the balance follows): precedent kept, new knowledge from exploring past it, the balance judged by whether it gains progress.

### `projects/behemoth_eye/eye/tree_wake.py` (143 lines)

THE TREE IS THE ACTIVATION (BUILD_LOG 2950). Which concepts are run in a cycle was decided by an activation node for each concept - one small learner that read the whole state of the look, with learning of its own beside the pair's. Here there is no learner: a concept wakes by how much of its OWN TREE is on the piece, measured against its own usual, and the pair then says is or is not. * A token's own pair (and a holder of tokens) wakes when its token is given with the piece - as before. * A concept whose own name is given with the piece (a lesson's label) wakes: the lesson says it is here. * A concept with a named part, or a sub-concept of its name, on the piece wakes - as the trees ask it.

- **Used by:** eye/concept_cycle.py (ConceptCycle.run - which of the concepts the trees ask are run each cycle; comes_raw - where a pass is measured from, BUILD_LOG 2956), eye/keeping.py (kept with the Eye and put back); eye/tests/test_a_concept_wakes_by_its_own_tree.py.
- **Uses:** eye/dependencies.py (Dependencies.share - how much of what feeds a concept is on the piece), eye/signal_carried.py (parents_of), eye/tree_bottom.py (is_bottom).
- **User intention:** "We should also sit there and figure out a better system than the node activation system for actually activating the concept pairs, since we're doing it in trees." (17:59, to "The tree is the activation. A concept wakes by how much of its own tree has fired, measured against its own usual. The pair then says is or is not. No learned node."): "lets go with one". 2026-12-13 13:53: "we can use the trees I said before to limit which ones are able to fire without previous concepts".

### `projects/behemoth_eye/eye/true_input/__init__.py` (31 lines)

THE PICTURE HEAD'S SHAPE, FOR EVERY MODALITY. The picture head is a set of concepts: makers (every kind of thing done to a true piece, in the order it travels), an origin pair and a value pair for each kind, the kind as an is / is-not concept, an activation layer that picks kinds, the lesson well, known / unknown, reality, the through-loop. It is not a planned-out system: it is a formation from one general shape — the Eye's concept pairs (true_input/book.py), reading a modality's whole piece, open to any name, with new concepts added at any time. The picture head came first (its code stays where it is and is moved onto this shape piece by piece — nothing good thrown out, no rule written twice); sound is the first new one (eye/sound_head/).

- **Used by:** eye/errors/makers.py (the Maker base), eye/sound_head/, the heads to come (web, actions, records).
- **Uses:** true_input/makers.py, true_input/book.py.
- **User intention:** "We need to take the image head that we built as a set of concepts. We need to build that out to every other modality. We need to keep the same format styles, like the same vibe, but we need to have it for each modality." And: "It should not be some sort of system that is planned out. It should be a formation of systems that come from a general shape. So it should be concept pairs. Now, a concept is anything. It is something that we can put a name to.

### `projects/behemoth_eye/eye/true_input/book.py` (78 lines)

THE GENERAL SHAPE A HEAD FORMS FROM: the Eye's own ConceptBook, whose pairs read a modality's whole piece as numbers (the reading given when the book is made — the picture's PictureWide, the sound's SoundWide). A concept is anything that can be named: defined by a person or the head (`define`), given as a token with no concept yet (`add_synthetic`), or found hidden in the data and numbered, then named later keeping all it learned (`add_hidden`, `name_hidden`) — all of that is the ConceptBook's already. Nothing here is a confined set: a maker (an error made exactly) is one SOURCE of lessons for a concept of its name, not the list of what the head may know; new concepts are added at any time.

- **Used by:** eye/sound_head/book.py (the sound head's book), the books of every head to come; eye/picture_head/book.py is the same shape (its HeadBook came first; it moves onto this one next).
- **Uses:** eye/concepts.py (ConceptBook, ConceptPair, IS, IS_NOT), pairs/pop_pair.py (PopPair), pairs/fronts.py (VECTOR).
- **User intention:** "It should not be some sort of system that is planned out. It should be a formation of systems that come from a general shape. So it should be concept pairs. Now, a concept is anything. It is something that we can put a name to. It isn't necessarily some sort of confined set of things. So, they're still concept pairs. It should be the same as the image that's already made. And it should have the ability to add new things to it."

### `projects/behemoth_eye/eye/true_input/makers.py` (107 lines)

What every maker is, whatever the modality: a kind of thing done to a TRUE piece, made exactly by arithmetic so each lesson's answer is exact — a name, its strengths (signed ones go both ways), `make(true, strength)`, the exact numbers of what was done (`parameters`) that a reading pair is taught to see, and what it destroyed (`lost`) so nothing is guessed there. Where a maker needs randomness it is seeded from the kind and strength (`seeded`), so the same lesson is always the same. `Travel` is the order the thing travels — the stages, each with its makers — which is the order the lesson well takes the kinds in (errors/lesson_well.py: "kind after kind, in the order light travels"). A maker is one SOURCE of exact lessons for a concept of its name; the head's concepts are not confined to the makers (true_input/book.py).

- **Used by:** eye/errors/makers.py (the picture makers are these, with the picture's own extras), eye/sound_head/makers.py, the makers of every head to come; the heads' books (Travel — the order exact lessons come in).
- **Uses:** numpy; (stdlib) zlib, dataclasses.
- **User intention:** "we need to cover all error types"; 2026-10-29: the picture head's shape "for each modality".

### `projects/behemoth_eye/eye/turn_clock.py` (120 lines)

The clock a turn hands the Eye. A turn is given its seconds by the warp (its measured share of the machine, warp2/work/side/eye.py `_earned`); everything the Eye does inside that turn reads this one clock and stops at its end — at the next place it can stop cleanly — keeping what it did so far. No clock (None) is no limit, as a look outside a turn has always been.

- **Used by:** eye/eye.py (Eye.within — the turn a look or a training runs inside), eye/concept_cycle.py (the cascade stops at the turn's end), projects/behemoth_eye/eye/warp_eye.py (train_pending), warp2/work/side/eye.py, warp2/work/side/chat.py, eye/tests/test_a_cascade_ends_at_its_turn.py.
- **Uses:** (stdlib) time (monotonic; perf_counter within one coarse tick of a turn's end - BUILD_LOG 2231).
- **User intention:** "is there anything we can do to improve training" / "go on and start making changes". Measured the same day: train_eye ran 2:58 pm-10:00 pm (7 h) inside ONE look at a dense tag side — the turn's seconds reached the training but the cascade inside a look had no clock — and was abandoned at restart with nothing kept.

### `projects/behemoth_eye/eye/turn_split.py` (49 lines)

A training turn's seconds split among what wants them — the raw concept, each part due, the master — in proportion to what each one's due work costs by its own measured pace (seconds an example times the examples waiting). Nothing is a set number: a claimant not yet measured claims what the measured ones claim on average; with none measured, all claim alike.

- **Used by:** projects/behemoth_eye/eye/warp_eye.py (WarpEye.claims, train_pending), warp2/work/side/eye.py (the raw concept's part of the turn), eye/tests/test_the_turn_is_split_by_pace.py.
- **Uses:** (none).
- **User intention:** "If there is no improvement from training there is a problem. It means we need better training." Measured 10-29..11-01: the raw concept took what was left of each turn first, the parts then ran out of time on 2-4 examples ("a weighted block (out of time)") and the master was taught 1 piece a turn while its backlog grew 28 -> 349. Andrew (2026-09-24): "if a limit really has to exist, make it adaptive".

### `projects/behemoth_eye/eye/use_looks.py` (163 lines)

THE LOOKS A PAIR FIRED ON ARE KEPT WHEN THE MASTER USES IT, AND IT IS RETRAINED FROM THEM. Read on 2026-12-08 (BUILD_LOG 2812, Muse 3373/3375): used_by_master.json keeps only counts, so a hidden pair the master used, born before its birth rows were kept (2799), had nothing to be retrained on - 11 owed hidden pairs no path reached. Here, for a pair with no birth rows (hidden or synthetic), each look's cascade hands over the pair's OWN inputs (the rows it read and fired on: what it is) and rows from the same cascade it did not fire on (what it is not, as many as it fired on). They are kept only when the master is then taught on that look, compact; every used look is kept, none replaced (everything is kept), and no count is set by hand. The owed pair is retrained from all its kept looks of the width it reads now (OwedLooked), in a share of the turn, and its debt paid.

- **Used by:** eye/eye.py (Eye.use_looks - Eye.see holds the look's candidates, Eye._renamed renames); eye/lesson_look.py (MasterTaught.teach - keeps them when the master is taught on the look); eye/keeping.py (kept saves it, restored gives it back); warp2/work/side/eye.py (EyeStep._retrain_owed_held pays OwedLooked; _birth_rows_said counts it); eye/tests/test_looks_kept_at_master_use.py.
- **Uses:** torch; eye/hidden_birth.py (_compact); eye/subnetwork_hold.py (SubnetworkHold); (stdlib) time.
- **User intention:** "when the master uses the subnetwork, of any kind it should retrain that network. That way it doesn't do weird shit."; (muse-503) everything is kept; (muse-510) a compact record satisfies that.

### `projects/behemoth_eye/eye/used_by_master.py` (157 lines)

Which networks the master has used. A concept pair that fired in a cascade whose conclusion the master was then taught on was USED by the master. Each one used is owed a retrain on its own kept examples: the next training turn trains it even when its pace says it is not due yet, and then the debt is paid. How many times each was used, and how many retrains it got, is kept so it can be read. Each retrain given is also written as its own line (retrain_payments.jsonl): which concept, by which path, how long it took, and how many were owed after it, so a turn's payments can be read one by one, not only as a total.

- **Used by:** eye/warp_eye.py (WarpEye.train_pending).
- **Uses:** (stdlib) json, time, pathlib.
- **User intention:** "when the master uses the subnetwork, of any kind it should retrain that network. That way it doesn't it doesn't do weird shit". BUILD_LOG 590.

### `projects/behemoth_eye/eye/warp_eye.py` (2,804 lines)

The one Eye the WARP has. The master is the entire Eye; everything the WARP used a pop-network pair for is now a PART of it — a set of the Eye's own concepts ("decide: <point>: <choice>", "worth: <kind>: <band>", "blocks: <domain>: right" ...), taught and read through the Eye, in the one shared concept space, so the Eye can derive concepts from all of them together. * WarpEye — the Eye for a state folder (one per process), its parts, what each part has been taught since its last tensegrity round, the painter; saved whole under state/models/eye. * EyePart — a part, answering the way a pair did (a share per class) so the WARP's callers keep working unchanged. * EyeMaster — the "everything" part: the Eye itself. What it is taught is kept; at the WARP's Eye step the whole Eye sees each, and the master is taught the conclusion.

- **Used by:** warp2/decide/model.py, warp2/train/weigher.py, warp2/train/block_pairs.py, warp2/work/side/eye.py (and its tests, test_eye_needs_and_names), eye/warp_pictures.py; eye/tests.
- **Uses:** eye/actions_by_kind.py (ActionsByKind - the action answers counted by kind of piece, BUILD_LOG 3041), eye/sides_read_once.py (open_here - train_pending's held pieces built once, BUILD_LOG 2709), eye/conversation_look.py (Conversation, ConversationLook - a conversation as one instance, for saying and learning to say, BUILD_LOG 2710), eye/lesson_look.py (LessonSet, LabelTaught, MasterTaught, WholeTag - a lesson as a whole look with its label on it, BUILD_LOG 2697), eye/kg_hold.py (KgHold - KG block examples held back every fifth, BUILD_LOG 2633), eye/phase_clock.py (PhaseClock - where a class's seconds went, BUILD_LOG 2625), eye/carried_tally.py (CarriedTally — per-look sub-concept counts, muse-617), eye/depth_painter.py (DepthPainter — the depth action pair, BUILD_LOG 659), eye/save_pace.py (SavePace, ChangedFiles — saves paced by cost, files written only when changed), eye/eye.py (Eye, RAW_MADE), eye/painter.py (Painter — the pop pair; and the best drawing so far, kept apart), eye/master_practice.py, eye/replay.py (old kept examples taught beside new, 2026-10-09), pairs/rest.py (idle networks rest at each save), eye/pace.py (Pace — how fast a part learns, measured), eye/made.py (Made — how much made data is worth making), eye/training (teach_master), heads (ArrayReader, Shape, Metadata, Origin), pairs/fronts.py (IMAGE, VECTOR), eye/hierarchy/summary.py (hierarchy.json, for the window), eye/hierarchy/kept_relations.py (its relations copied when nothing moved, BUILD_LOG 2214), eye/own_temporary.py (each save's own temporary file, BUILD_LOG 1638), eye/piece_json.py (PieceJson) and eye/concept_web_parts.py (WebParts) - the save's JSON written a piece at a time (BUILD_LOG 1574); numpy, torch; (stdlib) json, math, os, time, pathlib.
- **User intention:** "get the eye in place of the pop network in all places where the master is the entire eye and all the rest are just parts. That it will use to derive concepts." "The eye will be trained by the warp". (2026-10-05) "it should just be the pair and the master" — the pop pair is strictly the painter.

### `projects/behemoth_eye/eye/warp_pictures.py` (1,206 lines)

Pictures through the WARP's one Eye, in place of the stand-in picture pairs, answering every call the WARP makes of an image model: * a subject is a concept of the Eye by its own name ("cat"), so it is the same concept whichever head it came in by; * a picture taught is read by the picture head at its own size, taught to the subject's concept (is, or is not), kept for the subject's tensegrity round, and taught to the painter; * a picture of its subject is also taught through pictures made from it and as not every other subject, each part weighed by how wrong the Eye is on it; picture concepts read through one running scale and weigh "is" and "is not" the same (build log 243); a round's pictures are also taught as one weighted block per subject (250); * the painter is taught a round's pictures together, each under its own subject (Painter.learn_many, build log 252); * drawing is the painter's: coarse to fine by looks; the finished picture is read back by the subject's concept, so whoever looks can see how sure the Eye is; * the painter is always taught with what it is asked to draw by (the master's answer for the words), and how far its drawings are from the subject's pictures can be measured, held and put back, so a round that made drawing worse can be undone; * any size: a picture asked for at a size is drawn at exactly that size, and taught and measured at it (Andrew, 2026-10-03); * the painter is the pop pair (Andrew, 2026-10-05: "it should just be the pair and the master"); what draws is a copy of the best drawing so far, kept apart while the painter goes on learning (build log 242).

- **Used by:** warp2/ask/media.py (get_or_load_eye_model), warp2/ask/visual.py (through media), warp2/ask/picture_round.py (train_example with side=False, then teach_side), projects/centering_image/experiment.py; eye/tests.
- **Uses:** eye/warp_eye.py (WarpEye), eye/painter.py (through WarpEye; looks_by_level for how many looks a lesson teaches), eye/whole_lessons.py (a picture taught as its subject, its made pieces and as not every other subject, weighed by mistake), eye/concept_blocks.py (a round's pictures as weighted blocks), eye/picture_codes.py (each picture's own code beside the words), eye/augment.py (pictures made again for the concept blocks), heads (PictureReader), pairs/pop_pair.py (a held painter put back); numpy, torch, PIL; (stdlib) io, json, os, pathlib, time.
- **User intention:** "get the eye in place of the pop network in all places"; pictures drawn "coarse to fine by looks".

### `projects/behemoth_eye/eye/whole_lessons.py` (82 lines)

A picture's whole lesson, weighed by how wrong the Eye is on each part: * the picture, as its subject; * three random pictures made from it (a void, a smooth random field and a near miss), as not it — new ones every lesson; * the picture, as not each other subject the Eye draws whose concept claims it now (fires on it). Each part's rate is the lesson's weight times its mistake: how far the concept's strength on that piece is from what it should be, 0..1. A piece the concept already answers right teaches it little; one it gets wrong teaches it fully. Nothing is a set amount.

- **Used by:** eye/warp_pictures.py (train_example: every picture taught to its subject is taught as all it is not, too).
- **Uses:** eye/eye.py (Eye.lesson, Eye.teach), eye/concepts.py (ConceptPair.strength), eye/random_pictures.py (three random pictures made from the picture).
- **User intention:** "It should use everything for training"; "We should add randomly generated images to the training as well"; "we need to weight the negative and random in the training block as well". Measured (build log 243).

### `projects/behemoth_eye/pairs/__init__.py` (30 lines)

The pop-network pair every network of the Eye is made of: two separate pop networks, one trained normally, one trained on the inverse. (The stand-in pair book and picture pairs that took the Eye's place for a day are archived in archive/2026-09-19_stand_in_pairs/.)

- **Used by:** the Eye (projects/behemoth_eye/eye) — every network in it — and the tests in this folder.
- **Uses:** pop_source, fronts, targets, pop_net, pop_pair.
- **User intention:** "rip all the eye parts out except for the project and we will replace it by positive and negative popup networks (one trained normally and one trained on the inverse.) For every task and one pair trained on everything. That will serve for now and those will take the eyes place for now.

### `projects/behemoth_eye/pairs/ability_probe.py` (63 lines)

The batches a pop network's ability is measured on: the most recent ones, and an even sample of everything it has ever been taught (a reservoir — every batch seen so far has the same chance to be in it). So "does as well" means as well on what it was taught long ago as on what it was taught just now — an edit cannot buy the present with the past.

- **Used by:** pairs/pop_net.py (fed every batch), pairs/task_guard.py (an edit's effect on ability is measured on these batches).
- **Uses:** (stdlib) collections, random.
- **User intention:** "the ability should be the measure". (2026-09-25) "nothing the warp does is ever just thrown away".

### `projects/behemoth_eye/pairs/balanced_hold.py` (32 lines)

A NETWORK'S HELD-BACK ROWS KEEP BOTH ANSWERS. A network checks itself on the rows it holds back. When its hold is full the oldest row used to go, whatever it said - so a concept that meets one answer far more than the other ended up holding almost only that answer, and a check on such rows says nothing: always saying the commoner answer passes it. Measured on the live Eye 2026-11-28 (projects/pop_growth_lab results/RELATE.md): of the 30 biggest pairs holding rows, the pair's own held check was a sound yardstick for 5; "dog" held 88% one answer. Here, when the hold is full, room is made by letting go the oldest row OF THE COMMONER ANSWER. The rarer answer's rows stay until the two are level; then it is the oldest row, as before. No more rows are held than before and nothing is set: the balance comes from what arrives.

- **Used by:** pairs/pop_net.py (PopNet.hold, for a network of two answers); pairs/tests/test_held_rows_keep_both_answers.py.
- **Uses:** torch.
- **User intention:** "Measure what a proposed pair actually changed against data it was not trained on"; 2026-11-28 12:15: "build the rest and fix it".

### `projects/behemoth_eye/pairs/best_settings.py` (72 lines)

A NEW CONCEPT PAIR IS BORN WITH THE BEST SETTINGS THE LAB HAS PROVEN. The lab (projects/pop_growth_lab, lab/mine.py) reads one changed setting at a time against the current best on the Eye's own pairs, and writes what it proves to <eye home>/lab_best.json: {"settings": {"part.field": {"value": ...}}}. `born` reads that file each time a pair is born, so the newest best is used with no restart. With no file, or none proven, it gives nothing and the pair is born exactly as before. `apply` sets each named setting on a network's config; a name the config does not have, or a file that cannot be read, is said in the log and passed over - a pair is never stopped from being born. Pairs already alive are not touched here.

- **Used by:** pairs/pop_net.py (PopNet built with `settings`), eye/concepts.py (a new concept pair is born with them), eye/warp_eye.py (says where the file is); projects/pop_growth_lab/lab/best.py (writes the file); pairs/tests/test_a_new_concept_pair_is_born_from_the_labs_best.py.
- **Uses:** (stdlib) dataclasses, json, logging, pathlib.
- **User intention:** "We need to have the internals of the eyes concept pairs update with the current best from the lab".

### `projects/behemoth_eye/pairs/compensate.py` (207 lines)

When a node is removed, its work is folded into the remaining node that best stands in for it. Over recent inputs the removed node's output is fitted as (scale x another node's output + a constant); the other node takes over its outgoing weights times the scale, and the constant goes into the biases it fed. So removing a node changes the answer only by what that fit could not explain — and the guard sees that, not the whole loss of the node.

- **Used by:** pairs/pop_net.py (wraps the model's apply_edit, so every edit — tried by the guard or applied for real — is compensated).
- **Uses:** pairs/node_reading.py; torch; (stdlib) weakref.
- **User intention:** "The point of the pop networks are to have the smallest networks for the job." Research basis: Neuron Merging (Kim et al., NeurIPS 2020) and Optimal Brain Surgeon (Hassibi & Stork, 1992) — compensate the remaining weights for what was removed.

### `projects/behemoth_eye/pairs/coverage_map.py` (120 lines)

THE MAP OF WHAT IS KNOWN AND WHAT IS NOT, ONE BINARY NODE AT A TIME. Every node of a pop network is a cut through the space: its tanh answer says which side a row is on, and how far from zero it is says how sure the node is. Read over some rows, the nodes together give: - each row's REGION: the sides it falls on at every node (the cells the cuts make), and each region's share of the rows - the probability of that part of the space; - each row's SURENESS: how far, on average, the nodes are from undecided on it (0 none decided, 1 all sure); - KNOWN: the mean sureness over the rows - how much of what was read the network has decided on; - LEAST KNOWN: the rows ordered from least sure, and within that from the thinnest region - where the deep work should go first; - each node's own reading: the share of rows on its positive side and how sure it is.

- **Used by:** projects/behemoth_eye/pairs/tests/test_the_coverage_map_shows_what_is_known.py. Next: the deep-thought odd job (claude/deep_thought_in_quiet_time_2026_12_06.md) reads `least_known` to choose where to go.
- **Uses:** pairs/node_reading.py (node_outputs, active - what every node does on some inputs); torch.
- **User intention:** "My original concepts were from a single binary nodal level ... The point is to map out the entire space and its probabilities in a way that can be done in a reasonable amount of time"; (01:18) "map out that space to the point where we would know what we don't know"; (01:23) "As long as we can cover all the spaces, we're good. If we can get that coverage, to go from chunked to smooth, we're fine."

### `projects/behemoth_eye/pairs/fronts.py` (145 lines)

How a task's input reaches a pop network. Pictures go through the pop network's own tested picture front. Anything else — numbers with names — is turned into a fixed-length vector and goes through a small vector front whose output has the same width the pop network expects.

- **Used by:** pairs/pop_net.py; the Eye (warp_eye.py, space_pair.py, and every pair that reads named numbers).
- **Uses:** torch; (stdlib) hashlib.
- **User intention:** One kind of network for every task. A task that is not a picture still gets the pop network; only the front that feeds it differs.

### `projects/behemoth_eye/pairs/importance.py` (80 lines)

How much each node matters to the task, measured while it trains: the size of (node output x the loss's gradient at that output), averaged over the batch and smoothed over steps — the first-order estimate of how much the loss would change if the node were taken out. The controller decides from how nodes fire together; this is the reading of the task, so the network can offer for removal exactly the nodes the task does not need.

- **Used by:** pairs/pop_net.py (read after every step; at every epoch turn the least important nodes are offered for removal, through the guard).
- **Uses:** pairs/signed_model.py (keeps each step's node outputs with their gradients); adaptive_layers group_graph.EditProposal; torch.
- **User intention:** "the ability should be the measure ... it should prefer when smaller models do better." Research basis: Molchanov et al., "Importance Estimation for Neural Network Pruning", CVPR 2019 (first-order Taylor; >93% correlation with real removal cost).

### `projects/behemoth_eye/pairs/inverse_share.py` (145 lines)

How much the negative network's reversed output counts in the pair's output, set on the fly while it trains. Several amounts are tried side by side on every batch BEFORE the pair learns from it; each amount's record of how well it did is kept; the amount used is the amounts weighted by those records. The better the reversed negative has done, the more it counts; if it hurts, it fades. It stays under the normal network's own weight, and a batch whose loss is not a number is refused (2026-10-09).

- **Used by:** pairs/pop_pair.py; the Eye (space_pair.py, tensegrity).
- **Uses:** torch; (stdlib) math.
- **User intention:** "have the negative output the inverse of those nodes weighted to how well the entire set up had done previously. The negative network is trained on the world so the better the system does the more likely its inverse is the right answer." "give the negative a multiple output system to where we can test the amount that is changed" and "have the negative weights self adjusted and weighted on the fly as it goes with the multiple output during training."

### `projects/behemoth_eye/pairs/kept_once.py` (95 lines)

IN MEMORY AS IN THE BOOK: EACH DISTINCT TENSOR ONCE. The tensor book keeps a tensor once however many kept things point at it. Read back, each kept thing used to get its own copy: measured 2026-11-13 on all 2,591 kept pairs and Eye files, 3.00 GB of tensors pointed at for 1.27 GB of distinct ones (state/control/commands/out/ms_1045.txt). `KEPT.same(tensor)` hands back the one tensor this process already holds with those values (the same kind, shape and bytes - told by a tag made as the book makes its tags), or keeps this one as that one. Held only as long as something uses it: when the last user lets go, it is gone. ONLY FOR WHAT IS NEVER CHANGED IN PLACE. A tensor handed to two holders is one tensor; changing it for one changes it for both. It is used for examples that are only kept and read - the set-aside inputs and the held-back examples (1,269 MB pointed at, 515 MB distinct).

- **Used by:** pairs/pop_pair.py (a pair's set-aside inputs, when it is brought back), pairs/pop_net.py (a network's held-back examples, when it is brought back), warp2/work/side/eye.py (the counts, in the Eye's watch line each turn); pairs/tests/.
- **Uses:** torch; (stdlib) hashlib, threading, weakref.
- **User intention:** "it should have been part of something greater that allowed the models to be used in a dehydrated form ... build something for that just to have something in place and then we will alter or refine from there." BUILD_LOG 1600c.

### `projects/behemoth_eye/pairs/mould.py` (81 lines)

A SAVED NETWORK IS NOT BUILT FROM NOTHING TO BE WRITTEN OVER. Bringing a network back used to build a whole fresh one - every layer filled with its starting random weights - and then write the saved weights over all of them. Measured 2026-11-09: 6.3 ms to bring back a concept network, of which 4.8 ms was building; a copy of one already built takes 0.8 ms. The mould keeps the last network built for each kind of input. A saved network of the same settings whose saved tensors fill EVERY tensor of the mould, at the same shape, is cast from a copy of it; the saved weights then go in as before, so what comes back is the same, number for number. Anything else - other settings, a saved file missing a tensor or holding one of another shape - is built from nothing as before, and becomes the mould. The network itself is not changed.

- **Used by:** pairs/pop_net.py (PopNet.restore), pairs/tests/test_a_saved_network_comes_back_without_being_built_from_nothing.py.
- **Uses:** torch; (stdlib) copy, json.
- **User intention:** "fix the popup network to[o]" - on the measured waste when a saved pair is loaded. (BUILD_LOG 1498.) 2026-11-11 20:24, on skipping the unused random fill: "lets go with you recommendation". BUILD_LOG 1546: the seed is left out of what two networks must share, so the mould is used at all.

### `projects/behemoth_eye/pairs/node_birth.py` (67 lines)

What happens to a node's weights and optimizer memory after the growth controller edits the graph. A node that is ADDED or PUSHED keeps the weights the edit just gave it and only has its optimizer memory cleared. A node that is RETIRED is zeroed so its slot is clean for later.

- **Used by:** pairs/pop_source.py (as `reset_for_edits`), so pairs/pop_net.py calls it after every growth edit.
- **Uses:** adaptive_layers trainer helpers (_reset_node_optimizer_state, _zero_node_weights) through sys.path set by pop_source.
- **User intention:** the pop pairs must actually learn — the gray pictures and the master "not working" both came from networks that had died. "When fixing loose ends, build the prevention into the system so they cannot recur" (2026-09-18).

### `projects/behemoth_eye/pairs/node_identity_owner.py` (129 lines)

bootstrap active nodes and refuse schema/cursor drift before links read.

- **Used by:** opt-in connection callers and tests; not the live growth loop yet.
- **Uses:** pairs/node_lifetimes.py. Model masks are read, never changed.
- **User intention:** smaller concepts feed larger ones through learned connections that preserve node identity and activation levels during growth.

### `projects/behemoth_eye/pairs/node_lifetimes.py` (139 lines)

preserve birth identities separately from reusable node slots.

- **Used by:** opt-in connection callers and tests; not installed in the live loop.
- **Uses:** stdlib copy, re, uuid. No model, optimizer or Store imports.
- **User intention:** learned smaller-to-larger connections must retain node levels and survive growth without inheriting a retired node's weights.

### `projects/behemoth_eye/pairs/node_reading.py` (44 lines)

What every node of a pop network does on some inputs: the front's features and each level's node outputs, the same way the network's own forward computes them (tanh nodes, soft gates, gated connections). The parts that compensate, measure importance and grow read this.

- **Used by:** pairs/compensate.py, pairs/importance.py, pairs/useful_growth.py.
- **Uses:** pairs/signed_model.py's forward (its steps, read out); torch.
- **User intention:** the pop network's change mechanisms must deal with what the task needs — "add new parts in" if need be.

### `projects/behemoth_eye/pairs/one_node_at_a_time.py` (50 lines)

The PopUp network's own growth, held to one of each change per step: one node grown (add_node), one node promoted (push_node) and one merge (merge_groups). A second of the same kind in the same step is refused. It is not a growth system; it only says no to a second of a kind. Other changes (shrinking, splitting) are not touched.

- **Used by:** pairs/task_guard.py (TaskEffectGuard.validate), pairs/pop_net.py (_rebuild).
- **Uses:** nothing.
- **User intention:** "It should be able to promote a node merge nodes and grow one node each step"; "The pop up network already has a groth system don't make some weird other thing". BUILD_LOG 654.

### `projects/behemoth_eye/pairs/optimizer_memory.py` (95 lines)

Idle optimizer history is kept losslessly packed, and restored for a step or checkpoint.

- **Used by:** pairs/rest.py when a network rests.
- **Uses:** torch optimizer hooks; stdlib io, zlib.
- **User intention:** Andrew, 2026-11-19: all stored parts remain remembered.

### `projects/behemoth_eye/pairs/pop_net.py` (1,046 lines)

ONE pop network that learns a batch at a time and grows while it learns, the way the adaptive layers trainer grows it: after every batch the growth controller may change the graph, and when the graph is full it is rebuilt bigger with everything learned carried over.

- **Used by:** pairs/pop_pair.py.
- **Uses:** pairs/revive.py (restarts dead-born nodes), pairs/rest.py (optimizer state let go while not learning), pairs/task_guard.py (every edit tried against the task first), pairs/ability_probe.py (what ability is measured on), pairs/compensate.py (a removed node's work handed on), pairs/importance.py (what the task needs least is offered for removal), pairs/useful_growth.py (new nodes start useful; growth where it helps), pairs/pop_source.py (the tested pop network, its controller and helpers), pairs/signed_model.py (its -1..1 nodes), pairs/mould.py (a saved network is cast from the last one built, not built from nothing - BUILD_LOG 1498), pairs/fronts.py, pairs/targets.py (soft_loss); pairs/kept_once.py (held-back examples, one tensor each); torch; (stdlib) collections, copy, dataclasses, hashlib.
- **User intention:** Every network in the Eye is the pop network. It learns from what the machine sees, a batch at a time, not from a fixed dataset. 2026-11-09 23:15: "fix the popup network to[o]" - a saved network is not built from nothing to be written over (BUILD_LOG 1498).

### `projects/behemoth_eye/pairs/pop_pair.py` (259 lines)

Two separate pop networks for one task. The normal one is taught what a thing is. The inverse one is taught what it is not. There is no gate between them. The pair's OUTPUT is the normal network plus the inverse network REVERSED, the reversed part counting by a share that is tested and set on every batch as the pair trains (inverse_share.py): the better the reversed negative has done, the more it counts. The inverse network's raw reading is also set aside for later self-training. BUILD_LOG 1600c: a pair brought back from what was kept holds its set-aside inputs as the ONE tensor the process has for each (kept_once.py) - they are only ever kept, and most are the same piece set aside by many pairs.

- **Used by:** eye/concepts.py, eye/actions.py, eye/space_pair.py, eye/painter.py, eye/activation.py (the Eye's pairs).
- **Uses:** pairs/pop_net.py, pairs/targets.py, pairs/fronts.py, pairs/kept_once.py (one tensor in memory for each distinct example), pairs/inverse_share.py (how much the reversed negative counts); torch.
- **User intention:** "There should be no gate between them they are two separate networks to give a better resolution by having a network trained normally and one it inverse." "The output of the negative is either ignored and used later for training or is reversed with it weighted less for the output in the case of images.

### `projects/behemoth_eye/pairs/pop_source.py` (113 lines)

The one door to the pop network. Nothing here is rewritten: the network, the controller that grows it and the helpers that rebuild it are the ones the adaptive layers project designed and tested.

- **Used by:** pairs/pop_net.py.
- **Uses:** pairs/node_birth.py (reset_for_edits — WARP's own, see there); projects/adaptive_layers_by_attention/src/adaptive_layers (model.py PopUpGraphModel + build_model, adaptive.py the growth controller, config.py, trainer.py the rebuild and optimizer helpers); pairs/pop_config.toml (the tested run's config, copied in 2026-10-09).
- **User intention:** Every network in the Eye is "the popup network ... designed and tested in the adaptive layers project".

### `projects/behemoth_eye/pairs/rest.py` (191 lines)

A network's optimizer state is its learning in motion — two more copies of every weight (AdamW's running means). It is kept while the network is learning and losslessly packed when the network has not learned for a whole turn (from one save of the Eye to the next). Its moments and step counts are restored before the next update and included in checkpoints. The list of networks is weak, so it never keeps one alive, and it is one list however many names this package is imported under. A resting network's epoch statistics (how its nodes fired, kept by the tested pop network as full node-by-node tables) are also packed down to the entries that are not nought — exactly, nothing is lost — and opened back out before it next learns.

- **Used by:** pairs/pop_net.py (every network enlists when made, says when it has taken a step, and wakes its statistics before one); eye/warp_eye.py (rests the idle ones each time the Eye is saved).
- **Uses:** torch; stdlib weakref.
- **User intention:** "then lets fix it" — the memory. Measured that day: 798 concept pairs held 7.7 GB on an 8 GB card, two thirds of it optimizer state, though only a few of them learn at a time.

### `projects/behemoth_eye/pairs/resting_rows.py` (190 lines)

A NETWORK'S HELD-BACK EXAMPLES THAT CAN REST ON DISK. Every pop network keeps its newest examples to check itself on (up to its limit). Measured in the live runner 2026-11-27 02:22: 326,601 such rows of 512 numbers, 638 MB, and about as much again in the objects around them - the largest thing the runner held; all its weights together were 180 MB. They are only kept and read, never changed in place. Here they are held as they were (the same order, the same limit, each row the very same numbers), and a set that has not been touched since the room last looked can rest: its rows are written to one plain file of their own numbers (no zip) with a note of each row's kind and shape, and dropped from memory. Anything that touches the set - a new example, a check, a save - reads them back first, exactly.

- **Used by:** pairs/pop_net.py (a network's held-back examples: held_x, held_t), tests.
- **Uses:** warp2/room/lets_go.py (HOLDINGS - told once a process, when the warp is beside it); numpy, torch; stdlib atexit, json, shutil, tempfile, threading, weakref, collections, pathlib.
- **User intention:** "the ram use should be adaptive ... it should not ever have to paws for ram"; 2026-11-27 03:27: "Get it done". BUILD_LOG 2320.

### `projects/behemoth_eye/pairs/revive.py` (183 lines)

Finds active nodes whose incoming weights are all zero — nodes that can never learn, because no gradient reaches them — and starts them again the way the pop network starts a node: an entry node from a fresh draw, a deeper node wired to the nodes it reads. Their output column is zeroed so the answer does not jump; they earn their effect by training. A network left with NO active node at all answers nought for everything and cannot learn (no gradient reaches anything); `keep_one` starts one entry node in it again. And a node gone dormant — its effect on the loss under one node's share of the average — is started again, one a step (`refresh_dormant`, 2026-10-09).

- **Used by:** pairs/pop_net.py (on restore, before every step, at every epoch turn, and after every step for dormant nodes).
- **Uses:** pairs/node_birth.py (silence_output), pairs/importance.py (each node's reading, for refresh_dormant); the pop network's own `_configure_connections_for_node` and adaptive_layers trainer's `_reset_node_optimizer_state`; torch.
- **User intention:** networks that died must come back, and the system must keep them from dying again without anyone noticing.

### `projects/behemoth_eye/pairs/signed_model.py` (103 lines)

The pop network with nodes that run from -1 to 1. Everything else — the graph, the gates, the growing, pruning, merging and splitting — is the tested PopUpGraphModel, inherited unchanged. Only a node's activation differs: tanh instead of ReLU. The growth statistics are read from how STRONGLY a node fires (its size), so a node firing at -0.9 counts as busy, as it should.

- **Used by:** pairs/pop_net.py.
- **Uses:** pairs/pop_source.py (PopUpGraphModel); torch.
- **User intention:** "the pop network should be made out of -1 to 1 nodes have the negative output the inverse of those nodes" and "the pop networks in the warp need this". The adaptive layers project itself is not changed.

### `projects/behemoth_eye/pairs/targets.py` (69 lines)

What each network of a pair is taught. The normal network is taught what a thing is. The inverse network is taught what it is not: every class except the true one, shared equally.

- **Used by:** pairs/pop_pair.py.
- **Uses:** torch.
- **User intention:** "the negative trains on the negative examples as positive." "One model is trained on said thing and the other trains on everything that it sees that is not said thing."

### `projects/behemoth_eye/pairs/task_guard.py` (287 lines)

The pop network's edits checked against the task. Before the controller applies an edit, the edit is tried on the network as it is, the loss on the network's probe batches (pairs/ability_probe.py: the most recent and an even sample of all it was taught) is measured with and without it — the same examples both times, so the comparison is paired — and the network is put back exactly as it was. An edit that makes the task measurably worse is refused; one that does not is let through to be applied for real. The tested growth check (QuickValidationGuard) still runs first.

- **Used by:** pairs/pop_net.py (set as the growth controller's validation policy for every pop network).
- **Uses:** adaptive_layers automation.QuickValidationGuard and group_graph.ValidationDecision (through pop_source's sys.path); pairs/node_birth.py (silence_output), pairs/ability_probe.py (through the net); pairs/one_node_at_a_time.py; torch; (stdlib) copy, weakref.
- **User intention:** "make the internal change mechanisms of the pop network be able to deal with that situation. If need be we need to add new parts in."

### `projects/behemoth_eye/pairs/useful_growth.py` (142 lines)

Growth that is useful from its first step, and growth where it helps. A new node starts with nothing coming in — so the answer does not change at all — and with its outgoing weights pointed along the direction in which the loss's gradient would pull hardest on what comes in: the top singular direction of (the loss's gradient at the answer) x (what the node would read). Its gate starts open. So it changes nothing at birth and learns fastest from its first step. Where to grow is read the same way: each level the network could grow on is scored by the largest such singular value — how fast a new node there could cut the loss — and it grows on the level that scores highest.

- **Used by:** pairs/pop_net.py (every grown node is started this way; when the network stops improving, it grows where this says growth helps most).
- **Uses:** pairs/node_reading.py; adaptive_layers group_graph.EditProposal; torch.
- **User intention:** "Growth that starts useful" and "Grow where it helps" — and "throw in anything that works with the current system". Research basis: GradMax (Evci et al., ICLR 2022), Firefly neural architecture descent (Wu et al., NeurIPS 2020), Cascade- Correlation (Fahlman & Lebiere, 1990).

### `projects/behemoth_eye/pairs/value_loss.py` (84 lines)

Value regression shared by the plain and pop painters and their probes.


## Tests

- `projects/behemoth_eye/eye/errors/tests/test_error_activation.py` - The error activation layer is the Eye's own ActivationLayer; the picture state is the same width at any size and tells a bent picture from its truth; taught, it activates the kind for the bent picture and nothing for the clean one; its cascade fires each pair once and settles; kept and restored.
- `projects/behemoth_eye/eye/errors/tests/test_error_concept.py` - The lens-bending error concept: the exact origin makes the true picture back from the bent one; the concept, taught lessons from the well, ends nearer the truth than what it was shown (its positive); it reads through the flower of life, not a grid; it comes back as it was when kept; a lesson shown smaller is still made back at the truth's own size.
- `projects/behemoth_eye/eye/errors/tests/test_error_reading.py` - Each error concept has a reading pair that tells the error's own numbers (for a lens: main bend, second bend, middle, tilt) from the whole picture; it is taught each lesson's exact numbers and learns them; the origin pair reads where the pixel is plus those numbers; each maker gives its exact numbers; a concept of the older design keeps its colour pair.
- `projects/behemoth_eye/eye/errors/tests/test_faint_held_apart.py` - The faint reading flags a held-apart frame as faint only when it is under the step's own quarter mark, says plainly when none is, tallies how the step's faint lessons fared, and says nothing is faint while too few lessons are kept.
- `projects/behemoth_eye/eye/errors/tests/test_flower_rows_keep_the_picture_as_a_view.py` - sparse pixel rows do not copy the full picture to expand channels.
- `projects/behemoth_eye/eye/errors/tests/test_lens_bending.py` - Lens bending is made exactly: strength nought changes nothing; the bend grows with the square of the distance from the middle and points out for pincushion, in for barrel; and the same strength bends a picture the same way at any size (no set resolution).
- `projects/behemoth_eye/eye/errors/tests/test_lesson_speed.py` - The quicker reads of BUILD_LOG 1000 give exactly the numbers the slow ones did: every channel read at once equals the channels read one by one; a picture's whole reading is the same the second time (remembered) and the same as a fresh one; and metadata still fills its own room each time.
- `projects/behemoth_eye/eye/errors/tests/test_lesson_well.py` - The well goes in order — kind, then size (own resolution first, then smaller), then strength (faintest first, both ways) — and moves on only when a step passed; every passed step is checked again; a lesson's truth is always the frame at its own resolution while what is shown is smaller by the step's size.
- `projects/behemoth_eye/eye/errors/tests/test_makers.py` - Every kind of picture error is made: in the order light travels, each changes the picture at its faintest strength and more at its strongest, keeps the picture's size and 0..1 range, and is the same every time; a few are checked against their arithmetic exactly.
- `projects/behemoth_eye/eye/errors/tests/test_new_errors.py` - A suspect gets its own pair that learns what a known pair leaves; a real photo through the pairs gives leftovers without a truth (pairs apart, halves against the photo); a group that is two errors is split in two, and one that is one error is not.
- `projects/behemoth_eye/eye/errors/tests/test_nothing_to_see.py` - A lesson is "nothing to see" only when its error changed the picture less than the step's own lowest quarter of recent lessons — same kind, strength, shrink and size; rechecks and other steps are not counted; with too few earlier lessons nothing is left out.
- `projects/behemoth_eye/eye/errors/tests/test_origin_step.py` - For a picture moved by a known amount, the step points the right way and walking it brings the origin near; it is never more than MOST; a flat patch is not sure, a textured one is.
- `projects/behemoth_eye/eye/errors/tests/test_picture_reading.py` - The same width at any size; a barrel and a pincushion bend read differently; the metadata room is empty and flagged off without metadata, filled and flagged on with it.
- `projects/behemoth_eye/eye/errors/tests/test_the_positive_alone_runs_one_side.py` - Asking an error concept for its positive (the corrected picture, what `correct` gives the true-image turn) runs the positive side only: the negative's network is not run, and the picture is exactly the one the whole answer gave.
- `projects/behemoth_eye/eye/errors/tests/test_training_size.py` - The size ladder starts small and ends at the frame's own full size; its rungs come from the frame's own size (a small frame skips the rungs that would make it too small); the truth at a rung is the frame area-averaged to that size.
- `projects/behemoth_eye/eye/errors/tests/test_unexplained.py` - A leftover's signature says how much is left, its colour cast, where it sits and at what scale; leftovers that point the same way join one group; a group that keeps coming back without shrinking is a suspected new error, and one that shrinks (being learned) is not.
- `projects/behemoth_eye/eye/growth/tests/test_score_reads_only_the_held_concept.py` - The held-back score reads only the held concept's own pair on each held piece, and gives the same number it gave when it read every woken pair.
- `projects/behemoth_eye/eye/heads/tests/test_a_picture_comes_in_as_its_changes.py` - A picture's dehydrated form comes in by its own head as its changes - signed, channels first, in the picture's own rows and columns - a form that is not smaller than its picture is refused at the head, and an Eye started on the dehydrated form takes this kind while still refusing a plain picture.
- `projects/behemoth_eye/eye/heads/tests/test_a_sound_comes_in_as_its_changes.py` - THE GATE FOR THE DEHYDRATED DOORS: from only what the Eye is given - the piece's changes and its record, the record read back from its own bytes as the metadata side carries it - the sound comes back to the very sample and the picture to the very byte.
- `projects/behemoth_eye/eye/heads/tests/test_a_video_and_a_volume_come_in_as_their_changes.py` - THE GATE FOR THE VIDEO AND VOLUME DOORS: each comes in by its own head as its changes in its own shape, and from only what the Eye is given - the changes and the record read back from its own bytes - the video comes back to the very byte and the volume to the very number.
- `projects/behemoth_eye/eye/heads/tests/test_heads.py` - The heads' promise, checked by running it: data of any size comes in exactly as it is; every piece carries a metadata record with its origin, and that record comes back exactly from its own bytes; readers give back what they read.
- `projects/behemoth_eye/eye/heads/tests/test_web_folds_to_its_room.py` - a web with more tokens than the grid has room for is folded, deepest blocks first, into what holds them; nothing is lost from the metadata side; a web that fits is untouched (BUILD_LOG 936).
- `projects/behemoth_eye/eye/held_small/patterns/tests/test_patterns_keep_less_and_give_every_value_back.py` - Proves: - whole numbers kept each at the width it needs come back exactly, and `size` is the size packing takes, for every width; - float values as ordered whole numbers come back bit for bit (-0.0, infinities, the smallest and largest values) and keep the order of the values; half precision too; - each base pattern gives every value back to the bit - the same part in many places, a set of grouped bases + differences (with infinities, -0.0 and values far finer than their group), each part from a near part; - a part takes a near part as its base only when that leaves less to keep, and only a part before it in the table; - the finder keeps a table smaller only when that is smaller, gives every value back, keeps a table with nothing to find as it is, and ends of its own accord; given no time, it keeps the table as it is; - a table of places is never read as values that lie together; - the same-part and near-part readings count the tables the pattern makes as they would be kept (BUILD_LOG 1616c, 1617c); - a set of grouped bases keeps none of the tables it made on the table it read (BUILD_LOG 1615c: they took a look past 6 GB); - a reading by the book's present forms never counts the form the book does not have yet.
- `projects/behemoth_eye/eye/held_small/tests/test_a_byte_with_real_tensors_is_compacted_in_its_turn.py` - The Eye's book measured its copying speed as 1.1 MB in 33 s, because many compactions of near-empty bytes each cost seconds whatever they copied; so a byte with 19 MB of tensors looked like ten minutes and was never compacted, and 55 GB of room stayed on C:.
- `projects/behemoth_eye/eye/held_small/tests/test_a_compacted_page_is_let_go_once_all_it_held_is_kept.py` - BUILD_LOG 2244: a compaction makes sure of every place of room (already kept back, or kept back now as its bytes) and the pages it leaves are let go, not kept again whole beside the book - nothing read back differently, nothing lost, and the bytes on disk once, not twice.
- `projects/behemoth_eye/eye/held_small/tests/test_a_failed_rollback_still_lets_go_of_the_lock.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_a_file_kept_only_small_waits_out_a_locked_book.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_a_file_kept_only_small_waits_out_a_page_still_being_written.py` - a file kept only small waits out a short read of a page still being written.
- `projects/behemoth_eye/eye/held_small/tests/test_a_kept_back_books_own_retired_pages_are_given_back.py` - BUILD_LOG 2506: the kept-back book's OWN retired pages. A page the index names nothing of is given back - by being put where the BOOK'S OWN SWEEP judges it, not by any new way of deleting a page. A page the index DOES name stays retired.
- `projects/behemoth_eye/eye/held_small/tests/test_a_lane_is_kept_against_zipf.py` - BUILD_LOG 2252: a byte lane kept against Zipf's law adjusted to its own median place - read back exactly, the size known before it is made, the same bits with or without numba; trained-like 16-bit weights kept smaller by form 5 with no zip coder; a form-5 tensor kept that way is not moved to form 7, one kept by the zip coder is.
- `projects/behemoth_eye/eye/held_small/tests/test_a_lane_reads_under_either_import_name.py` - BUILD_LOG 2260: zipf_lane is imported as projects.behemoth_eye.* by the runner's children and as behemoth_eye.* by others.
- `projects/behemoth_eye/eye/held_small/tests/test_a_let_go_keeps_back_in_one_turn.py` - Every tensor one let-go frees is kept back in ONE write turn of the kept-back book, not two turns for each tensor (BUILD_LOG 2413: the Eye's save of 1,384 trained pairs took 3,897 s, nearly all of it those turns).
- `projects/behemoth_eye/eye/held_small/tests/test_a_pair_held_small_reads_back_the_same.py` - Proves the Eye's pairs held small: a tensor shared by two pairs is kept once; a pair reads back bit for bit (parameters stay parameters, NaN and -0.0 keep their bits); a changed value is caught by the compare; the whole folder is held beside the pair files, which are not touched; and a new form can be added and used without touching what is already kept.
- `projects/behemoth_eye/eye/held_small/tests/test_a_place_kept_before_compaction_reads_in_a_new_process.py` - A pair's small form (.tags) keeps each tensor's whole place, written before the book was compacted.
- `projects/behemoth_eye/eye/held_small/tests/test_a_save_reads_back_one_tensor_at_a_time.py` - keep_only's read-back check holds no whole second copy of the pair: a tensor the book holds exactly is the saved one itself in the read-back, and one the book does not hold exactly is still named as different.
- `projects/behemoth_eye/eye/held_small/tests/test_a_try_is_measured_before_it_is_made.py` - Proves: - `set_group_size` says the bytes the set-group form would take EXACTLY - the same number as packing it - for every width of value, every way a lane is packed, and a lane counted over many pieces; - a tensor the set-group form cannot make smaller is never packed: it is measured, noted as tried, and nothing else is made of it; - a tensor none of whose rows repeat is told so by its rows' marks, without every row being named; one whose rows do repeat is still measured exactly; - a tensor none of whose chunks repeat is told so by hashes, and no copy of its chunks is made; one whose chunks repeat is still kept as chunks; - the keeping takes half of the machine's room for new work, so as much is left for the rest of the warp as it takes; - (BUILD_LOG 1608c) `base_diff_size` says the bytes the base-and-difference form would take EXACTLY; a cohort's base made a piece at a time is the base it always was; a cohort with nothing to gain is measured and no form is made of it; a cohort that gains is still kept as base and difference and reads back the same; - (BUILD_LOG 1609c) a cohort is as many members as the epoch's time allows, by how fast the machine compares and measures; the members left out are not tried on their own - they come up in the next epoch and are tried together, and the epochs still come to an end.
- `projects/behemoth_eye/eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py` - BUILD_LOG 2252: the pictures' book gone over once - every PNG kept whole made into form 6 in helper processes, each byte's pages written again once with those forms in place, every tensor read back the same, the pages left behind let go, and a tensor the form cannot make smaller kept as it is.
- `projects/behemoth_eye/eye/held_small/tests/test_a_writer_note_clears_only_itself.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_a_writer_waits_past_the_longest_hold.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_an_epoch_names_the_tensors_it_upgraded.py` - BUILD_LOG 2230 (relay Codex 595 / Muse 2326, 2333): an epoch's receipt used to give only how many tensors it made smaller and the total gain.
- `projects/behemoth_eye/eye/held_small/tests/test_an_epoch_takes_only_what_the_machine_has_room_for.py` - Proves: - `trying_room` says what trying every form on a tensor may take: five times its bytes, or three times and eight bytes an element of one byte lane, whichever is more; - an epoch takes on only the tensors the machine has room to try now: one too large for the room is passed over, NOT noted as tried, the smaller ones behind it are still reached, and it is taken once there is room; - with no room at all an epoch does nothing and says so; - a cohort is as many members as fit the room together - each held once, their base once, and a piece of working (BUILD_LOG 1608c); - left to itself the epoch measures the room (a whole number of bytes).
- `projects/behemoth_eye/eye/held_small/tests/test_every_save_says_its_read_back.py` - Every keep_only save writes one receipt line: the pair's name, the field count, all exact yes/no, how many fields differed and the first. Fails on the old door.py: the success path wrote no receipt at all.
- `projects/behemoth_eye/eye/held_small/tests/test_home_save_splits_its_stages.py` - keep_only gives the seconds of its own stages (write, read_back, let_go) and the small form's bytes, and the Eye's save puts them on its inside as "home_parts".
- `projects/behemoth_eye/eye/held_small/tests/test_left_places_side_by_side_are_used_as_one.py` - Proves (BUILD_LOG 2865): - a tensor bigger than every single left place, but not bigger than places side by side on one page, is written over them and the page does not grow (before, it went to the page's end every time); - what is over of the run stays room, and every tensor reads back bit for bit; - left places with a tensor between them are not taken as one; - each left place still keeps its own row until it is taken (nothing is merged ahead of time).
- `projects/behemoth_eye/eye/held_small/tests/test_nothing_let_go_is_lost.py` - A tensor a book lets go is kept back first and reads back the same values - from plain values, and from a smaller form it was kept in - while its place in the book is given to the next tensor; every time it is let go is counted.
- `projects/behemoth_eye/eye/held_small/tests/test_old_files_go_into_the_book.py` - Proves the Eye's old .pt files go into its book and nothing is lost: - every pair file and every file of the Eye's own is taken away, and each reads back from the book the same as its file held; - a file that cannot be read is said and left where it is; - the retired pairs folder is not touched.
- `projects/behemoth_eye/eye/held_small/tests/test_room_of_any_size_is_used_again.py` - Proves: - a tensor is written over the smallest left place that holds it, and what is over of that place stays room (it used to need a place of exactly its size, or the page grew); - an upgrade with no room to move into is written at a page's end only while the book's room stays within its largest tensor; past that the tensor stays as it is - and everything still reads back bit for bit; - separation epochs over a book of model-like weights make what is kept smaller WITHOUT the pages on disk growing past one tensor's worth (measured before: 3 percent off what was kept, the pages doubled); - an epoch always gets somewhere, whatever its time, and an epoch with nothing left to try does nothing and says so (it used to divide by nought); - a base made for a cohort that no member came to lean on is let go.
- `projects/behemoth_eye/eye/held_small/tests/test_rotated_lanes_deflate_and_basediff_lanes.py` - PROVES THE FORM 5 (LANES) AND FORM 1 (BASEDIFF) SIZE UPGRADES: 1. 1-bit sign-exponent rotation (ROT1_FLAG) shrinks bf16-like (<i2) weights further than unrotated Lanes and unpacks bit-for-bit. 2.
- `projects/behemoth_eye/eye/held_small/tests/test_rows_form_and_upgrades_every_process_sees.py` - Proves: - form 4 (Rows) keeps each distinct row of a tensor once and reads it back bit for bit (fractions, half fractions, whole numbers, three dimensions; -0.0 is not 0.0; the same NaN bytes are one row), and `parts` hands back the distinct rows and the places without making the tensor whole; - a book opened EARLIER (as another process has it) still reads a tensor right after a second book upgraded it and something else was written over the place it left - the fault this entry closes; - the place an upgrade leaves is not given away until the index says the new place and the count of upgrades has moved; - separation epochs go on from where the last one stopped, reach the bottom of the book, and start again at the top.
- `projects/behemoth_eye/eye/held_small/tests/test_sameness_is_exact_and_never_coerced.py` - same.parts compares numpy scalars by kind and bytes, and refuses (says, never crashes) a thing whose == gives many answers. Fails on the old same.py: a float32 NaN read as different, and an array-like crashed.
- `projects/behemoth_eye/eye/held_small/tests/test_separation_forms_and_epochs.py` - Proves: - Form 1 (BaseDiff), Form 2 (Chunked), and Form 3 (SetGroup) pack and read back bit-for-bit across float32, float16, int16 (bfloat16), int64, NaN, and -0.0; - ModelSeparationEpochs separates tensors in a TensorBook by cohort BaseDiff, shared Chunked blocks, and SetGroup byte lanes (including fractal separation of the base/chunk tensors), shrinking the book and preserving bit-for-bit readback via both `get(tag)` and `at(place)`; - PairDoor, Eye.load, _lazy, and WarpEye load and run from `pairs_small` alone after the original `.pt` files are removed to deep storage.
- `projects/behemoth_eye/eye/held_small/tests/test_tag_hashes_the_buffer_without_a_tensor_sized_copy.py` - preserve every tag byte while avoiding the full-size bytes temporaries that failed train_pairs 25946 in book.tag_of.
- `projects/behemoth_eye/eye/held_small/tests/test_the_book_gives_its_room_back.py` - A book with room nothing can use is compacted: every tensor reads back the same - by its tag, and by the place a reader opened earlier still holds - the room is gone, the pages are smaller, a new tensor goes on the new page, and the sweep takes away the old pages once nothing names them.
- `projects/behemoth_eye/eye/held_small/tests/test_the_book_keeps_itself_small.py` - A book that saves have left room in is kept small by one turn: room is given back and the tensors are made smaller (trained-like weights in their least form), in turns; every tensor reads back the same, and the next turn moves the old pages out of the book, kept whole beside it (never deleted), so the book's pages are smaller than before and the tensors take less than their plain values.
- `projects/behemoth_eye/eye/held_small/tests/test_the_book_lets_go_of_what_nothing_points_at.py` - Proves the tensor book does not grow with every save: - a pair saved again and again with new values leaves the book's pages at two savings' size however often it is saved (each freed place is written over by the next tensor of its size), and the newest saving reads back exactly; - a tensor two pairs point at stays while either does; - a book that grew before the counting began frees nothing until it has been settled against everything that points into it, and after settling holds only what is pointed at, every pair still reading back exactly; - a pair written again while it is being read from the book is not used from the book (the file is read).
- `projects/behemoth_eye/eye/held_small/tests/test_the_book_says_who_holds_its_write_lock.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_the_books_use_the_warps_own_compression.py` - The tensor books keep tensors by the warp's own compression (form 7): a tensor's byte lanes through the pieces book, read back the same, alone or as its difference from a base (another version of the same weights) - which is far smaller for a version saved again; no new lane is coded by the zip coder.
- `projects/behemoth_eye/eye/held_small/tests/test_the_books_whole_weights_are_made_smaller_by_the_warps_own_turn.py` - One turn of the book's own upkeep puts its whole weights in the lane form: the tensors that can be kept smaller are, every tensor reads back the same bit for bit, the bytes kept go down and the turn says how many and by how much; a second turn finds nothing left to make smaller; a tensor of single bytes is left as it is; and with no time left in the turn nothing is touched.
- `projects/behemoth_eye/eye/held_small/tests/test_the_lane_form_keeps_trained_weights_smaller.py` - Proves (BUILD_LOG 1612c): - the lane form (form 5) gives back every tensor bit for bit - every width of value, empty, one value, all one byte, noise, weights; - `lanes_size` is exactly what packing gives; - it is never more than the set-group form by more than the bytes that say how each lane is kept, and on weights shaped like trained ones (small values around nought) it is far smaller; - an epoch tries it before the set-group form, keeps it only on a gain, and a tensor it keeps reads back the same from the book; - a tensor of noise is measured and never made; - a tensor already in another form is taken to the lane form by the book's own upgrade when that is smaller, and still reads back.
- `projects/behemoth_eye/eye/held_small/tests/test_the_small_arithmetic_works_each_distinct_row_once.py` - Proves, on weights made here with repeated rows: - a weight as its distinct rows is made whole again bit for bit (full, half and double fractions; a weight of three dimensions); - a layer's multiply on the distinct rows gives the numbers the whole weight gives (to the rounding of the last digit), with and without a bias, for one input and for a batch of sequences - and the tally says only the distinct rows were worked; - a table's look-up on the kept rows is exact; - the layer and the table that hold their weight in the small form answer as the ordinary ones do, move and change kind as modules do, and count it when a part asks them for the whole weight; - the form is made straight from what the tensor book keeps (form 4), a half-fraction kind the book keeps as whole numbers included.
- `projects/behemoth_eye/eye/held_small/tests/test_upgrade_names_are_not_truncated.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_upkeep_stops_at_an_expired_clock.py` - 
- `projects/behemoth_eye/eye/held_small/tests/test_zipf_read_ranks_use_one_byte_each.py` - decoded byte-alphabet ranks stay exact at rank255 and use one byte per symbol.
- `projects/behemoth_eye/eye/ladder/tests/test_a_big_picture_is_halved_without_full_copies.py` - learn_pictures broke with MemoryError inside levels._halve on a 3 x 2460 x 3693 picture (2026-12-11 02:51 UTC): the old halving made a padded copy and three full-size shifted copies.
- `projects/behemoth_eye/eye/ladder/tests/test_a_levels_looks_are_sampled_together.py` - Reading many looks' values at once (`sample_many`) gives every look exactly what `sample` gives it, channel after channel, bit for bit - on whole full-size pictures of odd sizes, every level, and on odd looks hanging off the picture's edge.
- `projects/behemoth_eye/eye/ladder/tests/test_a_look_is_laid_in_bands.py` - A look laid back onto the canvas (flower.laid) is worked a band of rows at a time: the numbers are exactly the same as laying it all at once, and the working memory stays small however large the picture is.
- `projects/behemoth_eye/eye/ladder/tests/test_a_look_is_laid_row_part_times_column_part.py` - A look laid back onto the canvas (flower.laid) works its smooth kernel as a row part times a column part, never one number per pixel and point.
- `projects/behemoth_eye/eye/ladder/tests/test_a_picture_look_is_read_two_ways.py` - Intention (BUILD_LOG 1373): a picture look's row carries both reads - the flower and the square of the same place - and its adapter is made the width of both; other looks are read once, as before; an adapter kept at the old width is retired, not read with the wrong width.
- `projects/behemoth_eye/eye/ladder/tests/test_a_video_sees_through_the_flower.py` - A video look (2-D in time) sees each of its moments through the same three flowers a picture look sees through - the same points across space at every point along time, turned by the look's level in space - with the round window times the time window; as many points as its grid had, so the adapter's width is the grid's.
- `projects/behemoth_eye/eye/ladder/tests/test_flower_areas.py` - The flower-of-life areas: eight angles (the three, and five set off them, none the same); each lattice is a true flower of life (every circle passes through six neighbours' centres); a centre's value is the average of the pixels in its circle; the picture made back from the circles has no square grid in it, and smaller circles make it back closer.
- `projects/behemoth_eye/eye/ladder/tests/test_glimpse_many.py` - Reading many looks at once (`glimpse_many`, `lines_of`) gives every look exactly the numbers reading it alone gives — bit for bit, in the same order — for picture (flower) and non-picture sides, rung 0 looks between levels and deeper rungs, and looks hanging off the data's edge.
- `projects/behemoth_eye/eye/ladder/tests/test_ladder.py` - The ladder's promise, checked by running it: every value of every type comes back exactly from its rungs alone, however long; each value is as deep as its own precision and no deeper; levels come until the data is one point; looks reach every smaller part, between points and past the ends, and end where the data ends; glimpses move smoothly.
- `projects/behemoth_eye/eye/ladder/tests/test_the_retina_is_a_flower_of_life.py` - A 2-D look's retina is a flower of life — a centre point, then rings of 6, 12, 18 ...
- `projects/behemoth_eye/eye/ladder/tests/test_three_flowers_see_each_look.py` - A picture look is seen through THREE flowers of life: three centres around the look's centre (their middle is the look's centre), each a centre point and a ring of six, each turned to a different angle; the look keeps its 64 points; the painter lays the same points back.
- `projects/behemoth_eye/eye/made_of/tests/__init__.py` - The made_of tests as one package.
- `projects/behemoth_eye/eye/made_of/tests/test_a_form_is_called_dehydrated_only_when_it_is_smaller_than_the_raw_data.py` - The size check (BUILD_LOG 2755): noise that nothing in the book fills is written LARGER than itself and is refused by name, never handed to the Eye; data that comes back again and again is written smaller and passes.
- `projects/behemoth_eye/eye/made_of/tests/test_a_large_picture_is_worked_a_band_at_a_time.py` - A picture's changes are worked out, and read back, a band of rows at a time (BUILD_LOG 2928): the numbers are the very same as working the whole picture at once, and the memory used is about the joined changes alone, not many full-size working copies.
- `projects/behemoth_eye/eye/made_of/tests/test_a_long_run_of_one_value_is_kept_as_a_run.py` - The changes are written each way - each change, or each run - and the smaller kept. A long quiet stretch costs a few bytes, not a bit a sample; changes with no runs cost one byte more than before, no more.
- `projects/behemoth_eye/eye/made_of/tests/test_a_measure_of_the_whole_is_named_by_its_value.py` - holds the law that a measure of the whole array is also given as a tag NAMED BY ITS VALUE, placed in the spread that measure has shown across the arrays the book beside the Eye has seen, with as many steps as the whole root of how many arrays that is.
- `projects/behemoth_eye/eye/made_of/tests/test_a_new_form_only_when_no_form_the_book_has_makes_the_array_smaller.py` - BUILD_LOG 2960: an array took a form of its own cut whenever its own cut was cheaper than the book's forms, which was nearly always, and a web tag's name carries its form - so two sounds cut at different places shared no web tag (12 real clips: 6 cuts, 0.145 of a clip's web tags in another clip of its label).
- `projects/behemoth_eye/eye/made_of/tests/test_a_picture_is_kept_smaller_as_its_changes.py` - The picture form reads back to the very byte (colour, grey, odd shapes), a picture with smooth parts comes out smaller than its raw bytes and passes the size check, pure noise does not pass it, and only byte pictures are taken.
- `projects/behemoth_eye/eye/made_of/tests/test_a_sound_is_kept_smaller_as_its_changes.py` - A whole-number sound comes back to the very sample from its change form - 16-bit stereo, 8-bit, signed and not - and a smooth sound's form is far smaller than its raw bytes.
- `projects/behemoth_eye/eye/made_of/tests/test_a_sound_that_repeats_is_kept_by_its_period.py` - A channel that repeats is set against itself a whole number of periods back.
- `projects/behemoth_eye/eye/made_of/tests/test_a_web_tags_run_is_kept_once_and_compared_only_where_it_can_fill.py` - BUILD_LOG 2692. A web tag's run is kept once - the array a web tag stands for is read from the very bytes the book finds it by, not a second copy.
- `projects/behemoth_eye/eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py` - A written array's entries are the door's own web-tag entries: the web head's reader takes the list as "dehydrated web tags", a web tag with nothing altered and a plain value as the form with one place altered.
- `projects/behemoth_eye/eye/made_of/tests/test_an_array_is_written_against_web_tags_shared_by_every_array_of_its_kind.py` - Arrays of every kind of number and shape, written one after another against one book, each come back exactly.
- `projects/behemoth_eye/eye/made_of/tests/test_an_arrays_layers_are_formed_tags_that_hold_two_parts_and_read_back.py` - Any array made into layer tags comes back from the tags alone exactly. No tag is long: a value holds nothing, a pair holds two parts by name, and only the whole holds its layers. Every part is in the order before what holds it.
- `projects/behemoth_eye/eye/made_of/tests/test_any_array_is_cut_into_its_smaller_things.py` - Every one of the seven shapes is cut the same way: each level is the whole input exactly (put back together it is the array that was cut, no point lost or held twice); the smallest pieces are at least one glimpse along every axis and cannot be cut again; a longer input has more levels and nothing else changes; an axis already too short for two glimpses is left whole while the others are cut; odd lengths lose nothing; bottom-up gives the smallest first and the whole last, each piece once; a piece is a view, not a copy; and data that is not the shape's is refused.
- `projects/behemoth_eye/eye/made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py` - A whole-number array of any number of axes - a 3-D volume, 16-bit data - comes back to the very number from its change form, and each axis chose its own count (an axis along which nothing repeats is left alone).
- `projects/behemoth_eye/eye/made_of/tests/test_any_array_is_read_in_layers_whose_coarse_shape_comes_back.py` - Any array comes back from its layers exactly, whatever its kind of number and shape; the layers are runs of the value's bits, each bit in one layer and no more; a coarse shape that repeats under fine noise is cut apart from the noise, and the coarse layer's repeats lift into tags; noise alone is not cut; an array of one value has no layers and still comes back.
- `projects/behemoth_eye/eye/made_of/tests/test_any_input_is_a_tag_tree_the_network_can_read_and_reads_back_exactly.py` - For every one of the seven shapes and several kinds of number, the input made into tags comes back from the tags alone exactly.
- `projects/behemoth_eye/eye/made_of/tests/test_everything_is_shown_as_a_picture.py` - holds the law that any array - whatever its kind, shape or size of value - is shown to the Eye as ONE picture of bytes, that the very same array comes back from it, and that the picture goes through the picture door.
- `projects/behemoth_eye/eye/made_of/tests/test_text_is_cut_at_its_own_joins.py` - Text is cut into lines, sentences and words, never through a word; every piece is where it says it is in the whole text; a level that makes nothing smaller is left out; a full stop inside a number does not end a sentence; and bottom-up gives the words first and the whole text last.
- `projects/behemoth_eye/eye/made_of/tests/test_what_the_whole_array_is_like_is_given_with_it.py` - What the whole of an array is like is worked out from the array itself, is the same tag names for every array with this array's own weights, tells two shapes apart that look alike place by place, and rides with every clip the lessons give the Eye.
- `projects/behemoth_eye/eye/picture_head/tests/test_a_pooled_pass_fixes_only_its_own_sizes.py` - A kind passed on pooled lessons fixes a picture only at a size it has earned its own beats at. A picture that does not say its size is taken at its own full size ("1/1"); a kind with no sizes filed (the real head's) fixes at every size.
- `projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_keeps_a_row_per_step.py` - The routed check keeps one row per through-step: every kind ranked by its share, with the share, whether the layer gave it back, whether it can run, and the even share; the step the head kept is joined on; a step that kept nothing says so; the layer is put back as it was.
- `projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_leaves_the_order_as_it_was.py` - A routed check teaches nothing: head.through records which kind went first in the head's order book; after the check the book (and the not-real head's) is exactly as it was, even if the head fails.
- `projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_watches_the_not_real_head.py` - A picture the reality gate calls not real goes to the not-real head.
- `projects/behemoth_eye/eye/picture_head/tests/test_head_readings.py` - The picture head's readings on the shared shelf (BUILD_LOG 882): a taught kind's numbers, "real", "temperature" and "depth" are on it and in what the head reads; each lesson teaches the kind's aid and its layer, never giving a kind its own reading; the kind's pair takes the help only while it helps; all of it is kept with the head.
- `projects/behemoth_eye/eye/picture_head/tests/test_head_reality.py` - The head's reality readings, each known or unknown: a picture the Eye looks at has in its record each kind's numbers, its depth and its temperature, and the data is untouched; anything never taught is said unknown with why, never guessed; depth is known where the depth pair's two drawings agree, with its near, middle and far distances; the temperature pair, once taught measured temperatures, says them; what the head could not tell is kept to learn from, but not on a quiet look; the head keeps all of it.
- `projects/behemoth_eye/eye/picture_head/tests/test_picture_head.py` - The picture head is part of the Eye and made of concept pairs: a kind joins as a concept of the head's book (the Eye's ConceptBook and ConceptPair, reading the picture itself) with its reading and true-picture pairs, and joins the head's activation layer; its is / is-not pair learns to tell a shown picture from its true one; an unpassed kind never changes what the Eye sees; passed kinds that the layer chooses and that fire fix the picture into a new derived piece, each fed what the one before made; a kind found from data is a hidden concept; the head is kept beside the Eye and comes back; a picture file's lens, camera and compression go in its record and are read.
- `projects/behemoth_eye/eye/picture_head/tests/test_reality_gate.py` - Reality first: the sources say which lessons are real; the "real" concept is a concept of the head's book, unknown until taught, and learns to tell photographs from renders; a picture it knows is not real goes to the not-real head — its own book, kinds and pairs, empty to start — and the real world's readings are unknown there; both heads are kept.
- `projects/behemoth_eye/eye/readings/tests/test_edge_bend.py` - Edges in the lower form (BUILD_LOG 892): long straight edges bent by a lens are followed, and the sub-equation over all of them gives the lens's main bend back — the faint -0.05 and +0.05 included, the way and size right; unbent edges say no bend and are not claimed known; a picture with no long edges says unknown; it is on the shared shelf.
- `projects/behemoth_eye/eye/readings/tests/test_light.py` - Light sources and halos (BUILD_LOG 893): a light halo is its own kind (after flare, in the order light travels), trained like every kind; the light sources are found where they are; a halo's width and strength rise with the halo; nothing bright says unknown; both are on the shared shelf and unknown in the head for pictures that are not real; the picture needs ask for pictures with lights for it.
- `projects/behemoth_eye/eye/readings/tests/test_measures.py` - The measured readings (BUILD_LOG 883): edges tell straight level lines from noise; the video signs find interlacing, a video size, black bars and 16-pixel blocks, and say little for a plain photograph; the head puts edges, "taken as" and each taught kind's firing on the shelf, and a kind is never given its own firing.
- `projects/behemoth_eye/eye/readings/tests/test_readings.py` - The shared readings (BUILD_LOG 882): each runs once per picture, keeps its places in the row, says unknown when it cannot be read; the activation layer gives a network the readings that helped it and nothing untaught; a network's aid learns from a reading that carries what it lacks, is used only once it helps, and says which reading helped.
- `projects/behemoth_eye/eye/recreate/tests/test_a_picture_is_recreated_exactly_and_its_leftovers_become_concepts.py` - BUILD_LOG 2280.
- `projects/behemoth_eye/eye/recreate/tests/test_a_picture_is_recreated_through_the_eye.py` - The recreating lesson goes through the Eye itself.
- `projects/behemoth_eye/eye/recreate/tests/test_a_restored_book_leaves_a_mark.py` - A kept book carries the stamp and comes back with a "taken" mark; a book without the stamp is refused when nobody is named, and the refusal leaves its own mark first; named, it is taken and the mark says who asked.
- `projects/behemoth_eye/eye/recreate/tests/test_concept_sheets_are_atomic_and_tool_imports.py` - 
- `projects/behemoth_eye/eye/recreate/tests/test_pattern_book_rounding_is_not_a_concept.py` - (BUILD_LOG 2287) A pattern the book already holds fully must not become a new concept from rounding dust; a pattern with a real new part still must. Fails on the old pattern_book.py (200 of 200 false concepts).
- `projects/behemoth_eye/eye/sound_head/tests/__init__.py` - 
- `projects/behemoth_eye/eye/sound_head/tests/test_sound_makers_are_exact.py` - every sound maker makes a sound of the same shape, the same every time, different from the truth at every strength; the ones that move samples say how far; the ones that destroy say where; the whole-sound reading is a fixed width at any length and tells a bent sound from its truth (BUILD_LOG 941).
- `projects/behemoth_eye/eye/tests/test_a_base_concept_is_divided_out_of_a_concept.py` - A part of a concept is told from the concept itself by the lab's measure; a labelled look's rows are kept for the turn and let go when the growth round takes them; every concept taught by a look is searched for a part, and a part found is a hidden concept of the Eye linked under the concept.
- `projects/behemoth_eye/eye/tests/test_a_big_split_finds_only_its_top_direction.py` - Measured 2026-12-10: one learn_sounds turn spent 50 of 71 minutes rebuilding the concept hierarchy, most of it in torch.linalg.eigh working out every direction of a 3,925-name matrix when a split reads only the strongest.
- `projects/behemoth_eye/eye/tests/test_a_book_concept_the_layer_lacks_is_joined.py` - train_eye 19520 (2026-11-19, Codex-527..530): the saved concept book held 55 names the concept activation layer had no place for, and teaching one raised ValueError in PopPair.index.
- `projects/behemoth_eye/eye/tests/test_a_cascade_ends_at_its_turn.py` - A look taken inside a turn stops at the turn's end: the cascade that would have run a second cycle ends after its first with "out of time", keeping what the first cycle did; outside a turn nothing changes; a turn inside a turn keeps the sooner end; and the rows a cascade keeps for the hierarchy stop at the room there is for them, their firings with them.
- `projects/behemoth_eye/eye/tests/test_a_cascades_sets_are_written_in_one_go.py` - A cascade's sets written in one go (saw_many) leave exactly the sums the same sets leave written one at a time (saw): the learned-from, held-back and own sums, and the count of sets - so the one write a run of sets costs instead of one a set changes nothing the Eye knows.
- `projects/behemoth_eye/eye/tests/test_a_chain_is_walked_however_deep_it_is.py` - BUILD_LOG 2961: chain_below called itself once a layer, so a chain deeper than the interpreter's limit ended a lesson in RecursionError - met 2026-12-15 on a sound's web tags, where each web tag holds the one before.
- `projects/behemoth_eye/eye/tests/test_a_child_marks_its_company_reads.py` - BUILD_LOG 2986 (Muse 3822/3824): each child keeps a fixed-size mark of its company reads beside the Eye, and the next child's save line counts how many of its company reads the earlier child probably read too - never under-counted, said so on its face, with the mark's size and fill.
- `projects/behemoth_eye/eye/tests/test_a_class_receipt_keeps_its_own_seconds.py` - Codex 784 (carried by Muse 3102): a class entry on the train_eye receipt said seconds_used, which counts from part_began - the part's seconds so far, all its classes - next to phase totals that cover only that class's train_set.
- `projects/behemoth_eye/eye/tests/test_a_class_says_where_its_seconds_went.py` - A train_eye turn (2026-12-04 11:41 UTC, 634 s) taught eight of nine classes as "a weighted block (out of time)" and could not say where the seconds went. Codex 778 asked for preparing, held reading and fitting apart on the same receipt.
- `projects/behemoth_eye/eye/tests/test_a_clips_rows_are_read_once_for_all_its_smaller_things.py` - A piece's rows (Eye.piece_rows read whole) and its lesson reading (Eye.lesson) depend only on the piece, yet a clip's smaller things made them again one concept after another: 7 of 11 stack samples of a 22-minute picture turn (2026-12-04 10:56-11:16 UTC) were inside them.
- `projects/behemoth_eye/eye/tests/test_a_combination_reads_only_its_own_columns.py` - BUILD_LOG 2808. A combination's correlation with every name is read from the combination's own columns of the covariance, not from a whole-table multiply.
- `projects/behemoth_eye/eye/tests/test_a_concept_is_asked_only_when_it_is_fed.py` - The trees decide who may be asked (BUILD_LOG 2924).
- `projects/behemoth_eye/eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py` - A concept is taught with its chain held and with it free, in the same measure (BUILD_LOG 2927).
- `projects/behemoth_eye/eye/tests/test_a_concept_wakes_by_its_own_tree.py` - The tree is the activation (BUILD_LOG 2950).
- `projects/behemoth_eye/eye/tests/test_a_concepts_parts_are_read_as_its_company.py` - A concept linked to its parts reads the whole tree under it first as its company, deepest first; whether a part fires is the activation layer's rule with no cap on how many; the links are saved beside the Eye and come back; a network held from growing refuses a grown node and does not grow where it helps; and the hold is kept with the network.
- `projects/behemoth_eye/eye/tests/test_a_conversation_is_one_instance_with_its_history.py` - A conversation is one instance of the Eye: its turns seen in order with the turn before beside each, every response looked at from the same history with its agreed tags on it (the instance put back after each, so no response sees another), and the Eye's speaking reads the conversation the same way, keeping it as its turns.
- `projects/behemoth_eye/eye/tests/test_a_drawing_is_read_in_its_dehydrated_form.py` - BUILD_LOG 3036: every drawing ended in "a piece of 'picture' is refused" after it was drawn, because the reading of how sure the subject's concept is went through the raw picture head the warp's Eye refuses.
- `projects/behemoth_eye/eye/tests/test_a_drawing_keeps_its_draw_lesson.py` - When the WARP draws a picture, the Eye's draw action is taught that drawing was right, and that lesson is written to answers.json at once - even while the Eye's paced whole save is held back.
- `projects/behemoth_eye/eye/tests/test_a_drawing_too_big_to_read_still_finishes.py` - BUILD_LOG 3042: a drawing whose change form was not smaller than its pixels raised NotSmallerThanRaw after it was drawn and saved, and the whole practice step failed, so the practice count was never kept.
- `projects/behemoth_eye/eye/tests/test_a_dropped_not_a_number_name_is_counted.py` - BUILD_LOG 2946. A name that answered not-a-number is dropped from its set before anything is read. It used to vanish from the record.
- `projects/behemoth_eye/eye/tests/test_a_failed_solver_keeps_its_matrix.py` - The 16:22 UTC eigh failure kept only its message.
- `projects/behemoth_eye/eye/tests/test_a_first_save_waits_for_the_teaching.py` - Inside a turn, in a process that has not yet measured a save, a lesson does not save between examples (a fresh child's first save was measured at 306 s and used the whole turn, so "blocks: action" was taught 0 steps on 0 rows).
- `projects/behemoth_eye/eye/tests/test_a_flat_part_is_tried_again.py` - A part whose training showed no gain rests, and is tried again: after one turn, then two, four, ... while it stays flat, and at once again on its usual turns when it gains. It is never shut out for good.
- `projects/behemoth_eye/eye/tests/test_a_flat_step_is_not_the_end_of_a_fit.py` - holds the law that one step which does not lower the mean mistake no longer ends a fit - the fit goes on until every row is right, until it has been flat for as many steps in a row as the block has rows, or until the turn ends.
- `projects/behemoth_eye/eye/tests/test_a_gap_never_measured_is_not_zero.py` - The relation book's mean gap is over the sets whose gap was measured (BUILD_LOG 2940). A set with nothing kept to compare it with - its names never met before - is counted apart as not measured, and never pulls the mean toward 0.
- `projects/behemoth_eye/eye/tests/test_a_held_move_is_written_down.py` - Every pair-file move that a hold refused at least once is written down in state/diagnostics/held_moves.jsonl: which file, how many refusals, how many seconds it waited, and whether it went through or gave up.
- `projects/behemoth_eye/eye/tests/test_a_held_pair_file_is_moved_in_when_the_hold_passes.py` - A finished pair file is moved into place even when another process holds the target for a moment.
- `projects/behemoth_eye/eye/tests/test_a_held_piece_past_the_cap_is_kept.py` - A concept's held set measures on its newest HELD_PIECES pieces. On the old code the piece pushed out by the 33rd was dropped - never trained on, never measured, never stored.
- `projects/behemoth_eye/eye/tests/test_a_held_pieces_first_read_is_kept_small.py` - Growth trials score every held piece before and after each change.
- `projects/behemoth_eye/eye/tests/test_a_held_read_only_measures.py` - A part read with `measure` changes nothing in the Eye: no concept pair sets its reading aside for self-training and the task's use count does not move - so a held-apart example read to score a part never teaches it.
- `projects/behemoth_eye/eye/tests/test_a_kept_training_says_why_it_was_kept.py` - BUILD_LOG 2658. Codex 792 (carried by Muse 3137): a gate_accepts class went from .8125 to .78125 on 32 held-back pieces and was KEPT; the receipt said "kept" and the noise, but not the reason.
- `projects/behemoth_eye/eye/tests/test_a_kg_example_trained_on_is_never_held.py` - The sync knew a KG example only while it sat in the part's pending set. One trained and let go, then pulled from the KG again, was counted again and could be held - a piece already trained on, measured as if never seen.
- `projects/behemoth_eye/eye/tests/test_a_label_a_lesson_gave_is_not_the_bottom_of_a_tree.py` - A label a lesson put on a piece is above the tokens (BUILD_LOG 2938).
- `projects/behemoth_eye/eye/tests/test_a_label_is_fitted_until_it_stops_rising.py` - After a look, the lesson's kept rows become the Eye's own weighted block for the label's concept: every kept piece once, its own label's pieces as "is" and the others as "is not", each with its rows and how many looks they are (the stepping itself is concept_blocks.fitted_block's, tested in its own tests).
- `projects/behemoth_eye/eye/tests/test_a_labeled_pairs_subnetwork_is_held.py` - While a labeled concept pair trains, its subnetwork (its sub-concepts by name, and what it fired on top of) is frozen, and let go afterwards; what was frozen before stays frozen; a block lesson for a pair with a subnetwork does not move the shared scale its subnetwork reads through.
- `projects/behemoth_eye/eye/tests/test_a_labels_node_is_fitted_with_its_pair.py` - A label's activation node is fitted on the lesson's kept pieces as its pair is (BUILD_LOG 2945).
- `projects/behemoth_eye/eye/tests/test_a_learned_answer_is_watched.py` - An answer the Eye can say leaves the set it still has to learn and is watched: read again after each lesson, put back in the set when it gets it wrong, and let go once it has stayed right as many lessons as it took to learn.
- `projects/behemoth_eye/eye/tests/test_a_lesson_fits_its_rows_while_it_gets_better.py` - One lesson of learn_to_say works out its rows once (the costly part). Inside a turn it then teaches the say pair those rows step after step until every word is picked right or the turn ends.
- `projects/behemoth_eye/eye/tests/test_a_lesson_fits_its_turn.py` - A part's lesson fits the turn it is given.
- `projects/behemoth_eye/eye/tests/test_a_lesson_is_a_look_that_makes_concepts.py` - A lesson is a whole look by the Eye with its label on it: the label becomes the Eye's own concept the first time, no flat part with a class list is made, the master keeps the look, a check row is looked at with no label and makes no concept, an answer is a quiet look that makes nothing, and the Eye's growth round (its merging and dropping) runs after the looks inside the turn.
- `projects/behemoth_eye/eye/tests/test_a_lesson_is_taught_on_what_it_read_when_its_rows_were_marked.py` - When a lesson's measure moved an adapter, every kept example's rows are marked to be read again - the lesson's own too.
- `projects/behemoth_eye/eye/tests/test_a_lesson_says_what_its_fits_did.py` - holds the law that a lesson hands back what its looks' fits did - how many looks fitted the label's concept, how many steps that took, and how many more of the kept rows it had right afterwards.
- `projects/behemoth_eye/eye/tests/test_a_link_made_in_one_child_survives_another_childs_save.py` - Several children have the Eye open at once (a lesson, a true-image try, the parts search).
- `projects/behemoth_eye/eye/tests/test_a_living_pair_takes_the_labs_best_only_if_its_training_holds.py` - With nothing proven nothing happens; proven settings a pair lacks are set on both its networks and the learning rate on the optimizer too; settings that shape how a network is built are not set live; a copy taken before goes back with the old settings when the training is rolled back; a pair tries a best once, also across a fresh process (the ledger); a new best is tried again.
- `projects/behemoth_eye/eye/tests/test_a_living_writer_keeps_its_turn_past_an_hour.py` - A living writer keeps its file's turn however long it holds it: age is no proof that its pid was reused; the process's birth time is.
- `projects/behemoth_eye/eye/tests/test_a_look_carries_the_exact_size_of_what_it_sees.py` - Every look's row ends with its scale part: its channel's frame, the ladder's own whole number - so a quiet and a loud sound of one shape differ. The piece's size, number kind and rate reach the Eye exactly in the metadata side.
- `projects/behemoth_eye/eye/tests/test_a_looks_held_pieces_are_built_once.py` - A look's growth trials score the held pieces before and after every change, and each score built every held piece's sides again: a 37-minute picture turn (2026-12-06 00:13-00:50 UTC) sat 13 of 16 stack samples in growth trial -> score -> sides_of -> Levels, teaching one window.
- `projects/behemoth_eye/eye/tests/test_a_looks_size_does_not_drown_what_it_saw.py` - The fixed keeping map reads only what a look saw; the scale part at the end of the row goes in through the adapter's learned leaning alone.
- `projects/behemoth_eye/eye/tests/test_a_loop_stops_when_it_settles_not_at_a_count.py` - The Eye's loops stop when the change settles (the soft cut, the fading, no level finer, no try nearer) or when the turn ends - never at a count.
- `projects/behemoth_eye/eye/tests/test_a_lost_pair_is_reloaded_not_a_crash.py` - A pair the activation layer names but the concept book lost is reloaded from its saved file (or its newest retired copy, which is kept), counted "healed", with a finding; with no saved file it is skipped, counted and written down; a second miss in the same run is not tried again; and the cascade asks before it reads a pair, so the KeyError seen on 2026-11-15 and 2026-11-16 (train_chat, 'skill: update_test: update_test') cannot end it.
- `projects/behemoth_eye/eye/tests/test_a_mix_solves_each_candidate_once.py` - A held-back mix retains an accepted solve for the next residual.
- `projects/behemoth_eye/eye/tests/test_a_moved_web_key_waits_its_earned_gap.py` - BUILD_LOG 2444. Measured 2026-11-29/30 (state/models/eye/save_phases.jsonl): every train_eye save whose web key moved made the 720 MB concept_web.json again in ~150 s, even 8-17 min after the last make; no code reads it back.
- `projects/behemoth_eye/eye/tests/test_a_named_concept_is_never_merged_away.py` - A concept with a name — "cat", learned from one confirmed picture — is never merged or retired away by growth on a guess; only into a pair it has always fired together with (a synonym).
- `projects/behemoth_eye/eye/tests/test_a_named_concept_keeps_its_tree.py` - BUILD_LOG 2952: a concept the Eye found, once a person named it, kept its relations and its place in the hierarchy but lost every link of its tree (what feeds it, what it feeds), the least of its tree it had fired with, and its place in the learned order - all still under the old name, which no pair has.
- `projects/behemoth_eye/eye/tests/test_a_pair_is_sized_when_it_is_saved.py` - BUILD_LOG 2452.
- `projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_a_copy.py` - BUILD_LOG 2969. make_room sized every pair it let go through kept(), which clones every weight; 12 of 92 thread dumps of the slow teach child of 2026-12-15 sat inside that clone.
- `projects/behemoth_eye/eye/tests/test_a_pair_is_sized_without_being_read_back.py` - BUILD_LOG 2240. Sizing the Eye (Grown.nodes) read back every one of its 4,469 pairs, and ComponentBook.saw sized it twice; search_components_for_grown_concepts sat 20+ minutes on it while the runner waited.
- `projects/behemoth_eye/eye/tests/test_a_pair_read_back_is_not_written_again.py` - A pair read back and not changed is not written again by the next save; a pair that learned after it was read is.
- `projects/behemoth_eye/eye/tests/test_a_pair_reads_its_own_tree_in_a_look.py` - In a look a pair above the tokens reads the piece's tokens and its own tree, and an answer is read where a lesson's label is given (BUILD_LOG 2947).
- `projects/behemoth_eye/eye/tests/test_a_part_is_taught_until_it_reads_its_examples_right.py` - Inside a turn, a part's lesson teaches its kept examples step after step until every one is read right or the turn ends (as the say pair does since BUILD_LOG 1102); with no turn open it is one step, as before.
- `projects/behemoth_eye/eye/tests/test_a_part_met_set_is_filed_beside_its_gap.py` - A set where some names are kept and some were never kept is "part met": its gap is read over the kept names only, so beside it the book files the kept count, the left-out count and the left-out names' share of the looks tried in THIS set (BUILD_LOG 2944).
- `projects/behemoth_eye/eye/tests/test_a_part_reads_every_one_of_its_classes.py` - A part asked about its own classes reads every one of them, however many it has.
- `projects/behemoth_eye/eye/tests/test_a_part_set_aside_is_not_taught_or_trained_and_is_kept.py` - A part set aside is named beside the Eye with why and when, and keeps its first record. A lesson for it is refused with the reason. The Eye's training turn passes it over.
- `projects/behemoth_eye/eye/tests/test_a_part_with_more_classes_than_wake_can_read.py` - A part with more classes than the Eye wakes for one read (8) still reads: a class that did not wake has no strength, so its share is nought, and the shares still sum to one.
- `projects/behemoth_eye/eye/tests/test_a_parts_concepts_end_epochs_by_their_probe.py` - A part's class concepts are taught their whole kept set in every step (EyePart._fit), as the say pair is (BUILD_LOG 1094), so they are marked whole_set: an epoch ends when the ability probe has been filled, not after 500 batches of a stream they never see.
- `projects/behemoth_eye/eye/tests/test_a_pass_is_measured_from_the_end_of_the_pass_before.py` - BUILD_LOG 2956: a look goes round again while the pass changed what the cascade reads.
- `projects/behemoth_eye/eye/tests/test_a_picture_is_asked_for_by_a_tag_not_a_line_of_text.py` - The words a picture is asked by reach the Eye as a tag: the subject's tag holding its parts as tags, and what is said of it as a tag tree - no token of kind "word" in what the Eye is given.
- `projects/behemoth_eye/eye/tests/test_a_picture_lesson_uses_both_reads.py` - Intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1374): a picture lesson is taught so both reads are used - the picture shown turned, resized and shifted; each read's adapter taught on its own; the copies taught to land where the picture does - and each measure stays on only while the held-back examples say it helps.
- `projects/behemoth_eye/eye/tests/test_a_picture_part_reads_through_the_scale.py` - A picture part's class concepts read through the Eye's running picture scale (build log 243), and each new example moves the scale once.
- `projects/behemoth_eye/eye/tests/test_a_put_back_controller_edits_the_live_network.py` - BUILD_LOG 927. Live 2026-10-29 seq 11770, train_eye failed after 767 s: "the network this edit was for is gone".
- `projects/behemoth_eye/eye/tests/test_a_put_back_pass_is_read_on_the_same_rows.py` - That the master's pass is read before and after on the rows kept before it; that a put-back pass leaves the master and its kept rows exactly as they were; and that each class of a part is given its share of the part's time, the block inside the class's end.
- `projects/behemoth_eye/eye/tests/test_a_refined_pair_is_taken_in_only_if_it_holds.py` - No proposal: nothing happens. A proposal as good as the pair is taken: the pair's network object stays the same one, its name and held rows are kept, the old network is written beside, the ledger says so and the inbox is empty.
- `projects/behemoth_eye/eye/tests/test_a_release_runs_the_collector_before_giving_up.py` - When letting a pair go gives nothing back, make_room runs the garbage collector once and measures again before it gives up; the run, its time and what it gave back are counted in ROOM. A stand-in measure plays the machine.
- `projects/behemoth_eye/eye/tests/test_a_release_says_what_it_gave_back.py` - When make_room lets a pair go, ROOM says whether that gave memory back: no_drop counts releases after which what is held did not fall, freed_kb adds up what the others gave back. A stand-in measure plays the machine.
- `projects/behemoth_eye/eye/tests/test_a_repeated_held_piece_is_measured_once.py` - BUILD_LOG 2696 (Codex 807 via Muse 3189): a piece held three times was scored three times, against the repeat rule in held_tally.py ("kept and counted once when measuring").
- `projects/behemoth_eye/eye/tests/test_a_resting_part_comes_back_within_a_share.py` - 
- `projects/behemoth_eye/eye/tests/test_a_retired_adapter_leaves_a_line.py` - When an adapter is retired because its side's width changed, one line is written: its key, old width, new width and when. The old adapter is still kept in `retired`.
- `projects/behemoth_eye/eye/tests/test_a_retrain_receipt_shows_debt_and_inputs.py` - Each retrain payment line says the debt before and after it, the one paid, and the examples the retrain used and how many of them were kept before - so a retrain on nothing new (BUILD_LOG 2662) is proved by its own receipt, apart from any test fixture.
- `projects/behemoth_eye/eye/tests/test_a_save_keeps_what_the_activation_layer_names.py` - A save whose concept book lacks a pair the live concept activation layer still names keeps that pair's file in pairs/ (it is not put away into pairs_retired) and writes one finding line naming the process that saved; a file nothing names is still put away; a retired name is not kept.
- `projects/behemoth_eye/eye/tests/test_a_save_records_its_mix_work.py` - A written save keeps, per side, how many names' mixes came due and how long the mixes took (save_mixes), apart from the "hierarchy" part's total; a save that was not due keeps none; the chat receipt carries it.
- `projects/behemoth_eye/eye/tests/test_a_save_times_each_part.py` - A written save records the seconds of each of its parts (the Eye's file, the books, hierarchy.json, concept_web.json); a save that was not due records none. Fails on the old code: no part was timed.
- `projects/behemoth_eye/eye/tests/test_a_skipped_file_says_which_way_it_went.py` - Each file noted on a save line says which way it went - "temporary" (made beside its place in one pass; a skip still wrote its bytes once), "pieces" or "bytes" - and whether the file on disk was read to fingerprint it.
- `projects/behemoth_eye/eye/tests/test_a_split_survives_a_failed_solver.py` - On 2026-11-18 16:22 UTC train_chat ended in error because torch.linalg.eigh "failed to converge" inside one hierarchy split.
- `projects/behemoth_eye/eye/tests/test_a_temporary_write_splits_its_stages.py` - A file made as it goes (written through its own temporary file) gives on the save line the seconds of each stage of its one pass: making the pieces, writing them, fingerprinting, comparing and placing.
- `projects/behemoth_eye/eye/tests/test_a_test_cascade_is_not_filed_in_the_live_archive.py` - Under pytest, the Eye's in-flight capture folder is the test's own, never the tree's state/archive/raw_capture.
- `projects/behemoth_eye/eye/tests/test_a_test_without_the_conftest_still_files_nothing_live.py` - Even with WARP3_RAW_CAPTURE_DIR unset (the tree's conftest.py not loaded), a cascade run under pytest files its capture outside the tree's state/archive/raw_capture.
- `projects/behemoth_eye/eye/tests/test_a_token_that_already_has_a_pair_is_taught_not_made_again.py` - A token a holder still holds, whose own name is ALREADY a pair (made earlier, by the same spelling), is taught to that pair and let go by its holder. It is not made a second time.
- `projects/behemoth_eye/eye/tests/test_a_turn_ends_on_the_fine_clock.py` - A turn that has ended says so even when the coarse clock has not ticked.
- `projects/behemoth_eye/eye/tests/test_a_turn_says_in_which_phase_its_memory_peaked.py` - A media lesson turn's receipt says how much each of its phases raised the process's memory high, and which phase raised it most - so the 34 GB / 38.5 GB peaks of learn_sounds / learn_pictures (journal 26497, 26501) can be put on one piece.
- `projects/behemoth_eye/eye/tests/test_a_whole_reply_is_made_in_one_pass.py` - The Eye's reply is made whole, in one pass, from one look at the prompt.
- `projects/behemoth_eye/eye/tests/test_actions_are_counted_by_kind.py` - The Eye's action answers are counted by the kind of piece as well as whole: on pieces the WARP did not do an action on, how many there were of each kind and on how many the Eye still picked the action; answers.json's own counts stay exactly as they were.
- `projects/behemoth_eye/eye/tests/test_actions_are_saved_alone.py` - The Eye's actions, taught by a photo the WARP made a depth map of, are written alone (save_actions) without the whole Eye's save, and an Eye opened afterwards has the taught depth action pair as it was and answers.json shows "did" for depth.
- `projects/behemoth_eye/eye/tests/test_actions_are_taught_their_choice.py` - The Eye's action side, checked with a stand-in Eye: a done action is taught its own choice ("pixels", "depth map"), an action not done is taught rest, a match is counted when the Eye chose what it was taught, a photo the WARP made a depth map of teaches the depth action, and act() reports an action that chose anything but rest.
- `projects/behemoth_eye/eye/tests/test_adapted_batch_assembly.py` - preserve look order, coverage and gradients without row tensor wrappers.
- `projects/behemoth_eye/eye/tests/test_an_empty_collector_run_waits_longer.py` - A full collection that gave nothing back is followed by skipped chances that double with each empty run in a row (1, 3, 7 ...); a run that gives back brings it back to every time. The pair is still let go each time.
- `projects/behemoth_eye/eye/tests/test_an_error_is_said_not_used_as_an_answer.py` - An error is said where it happens, never swallowed and a default used as if it were the answer: the words the painter is conditioned on are seen with the subject or the lesson stops (no retry without it, no flat grey fallback); "0 blocks synced" is only said when 0 were pulled; a loss function is the one asked for or the step stops; a torn notes line is said, not read as "nothing was ever tried"; an Eye that cannot be read stops the dataset feeding; a process check that fails does not say "alive".
- `projects/behemoth_eye/eye/tests/test_an_eye_started_again_takes_only_tags.py` - An Eye whose folder carries the mark refuses a picture at the warp's door even when it is called a kept example, refuses a lesson of pictures, and refuses a picture, a sound and plain text at its own heads - while tags go through and are learned, and its own actions are still read.
- `projects/behemoth_eye/eye/tests/test_an_owed_part_is_retrained_with_nothing_new.py` - A part whose waiting set is no bigger than its last kept set waits for new examples - unless the master used one of its networks: then the retrain it owes is claimed and given, on the set it already has.
- `projects/behemoth_eye/eye/tests/test_an_owed_retrain_follows_its_pair_when_named.py` - BUILD_LOG 2806 (asked by Muse 3361: does a name in the receipt match the master's by name?): when a hidden pair is named, its birth rows moved to the new name (2799) but its owed retrain stayed on the old name, which no pair has any more - a debt nothing could pay.
- `projects/behemoth_eye/eye/tests/test_apart_is_one_step.py` - How apart the master keeps things is worked out in one step, with the same answer the pair-by-pair loop gave.
- `projects/behemoth_eye/eye/tests/test_augment.py` - A made copy keeps its picture's size, says what was done, differs from the picture, and the concept blocks teach a made copy of every picture.
- `projects/behemoth_eye/eye/tests/test_bigger_concepts_grow_from_what_fires_together.py` - Bigger concepts grow from concepts that fired together (BUILD_LOG 2926).
- `projects/behemoth_eye/eye/tests/test_books_bytes_unknown_kept_apart.py` - A book write that reported no byte number is counted as "bytes_unknown", apart from a write that measured zero bytes. On the old code a missing number was silently added as 0, so these tests fail there and pass now.
- `projects/behemoth_eye/eye/tests/test_carry_keeps_each_names_looks.py` - After a save, only the names whose own looks moved come due - the carry keeps each name's looks.
- `projects/behemoth_eye/eye/tests/test_carry_trusts_its_own_file_by_stat.py` - The carry is trusted without hashing hierarchy.json while its stat is unchanged, cross-checked by an earned gap, and never trusted once the file is rewritten (BUILD_LOG 2216).
- `projects/behemoth_eye/eye/tests/test_cascade_timing.py` - Phase receipts distinguish returned work from a still-running call.
- `projects/behemoth_eye/eye/tests/test_checkpoint_save_and_graduation_and_depth_changes.py` - Checks that a checkpoint save skips the derived web/hierarchy, that graduation is evidence-gated, and that depth lessons read photos through the lossless picture-changes door.
- `projects/behemoth_eye/eye/tests/test_compact_tags.py` - compact tag storage preserves individual observations and their exports.
- `projects/behemoth_eye/eye/tests/test_company_is_read_once_for_all.py` - A part's company is ordered by how strongly each name is tied to the part's names, read once for all from the relation table: the same order and the same strengths as asking `relation` for every two; a name that shares no look counts 0; and `relation` reads one entry of the load order, the same as the whole table gave.
- `projects/behemoth_eye/eye/tests/test_concept_pairs_made.py` - A concept pair is made only for a concept that is taught: a picture's plain tags and its weak concept scores (0.25 or under) make none.
- `projects/behemoth_eye/eye/tests/test_concept_scale.py` - The running scale is the exact mean and spread of everything taught; the balance makes both sides weigh the same; a picture concept reads through the shared scale and keeps it across a save; a whole lesson teaches the subject, three random pictures and "not" to each other subject that claims the picture; a fitted block lowers its mistake and weighs both sides the same; a round's pictures are taught as blocks, and a piece already answered right teaches nothing more.
- `projects/behemoth_eye/eye/tests/test_concept_web.py` - Tests for the Eye's concept web: nodes, edges, hierarchy groups, tasks, standing relations, load order, and export to concept_web.json.
- `projects/behemoth_eye/eye/tests/test_concept_web_edges_are_kept_beside.py` - BUILD_LOG 2863.
- `projects/behemoth_eye/eye/tests/test_connection_layer.py` - The connection layer: node tags go on the place but are read only by the master (not the small pairs, not the pooled concept reading); freezing holds the small networks still and comes back after a save.
- `projects/behemoth_eye/eye/tests/test_cycle_reading_lifetime.py` - release cycle snapshots after all readers consume them.
- `projects/behemoth_eye/eye/tests/test_dense_tag_batches_fit_memory.py` - dense same-name tags must fit the pair workspace and changing free memory must not skip looks.
- `projects/behemoth_eye/eye/tests/test_depth_action.py` - The depth map is an action pair of the Eye that learns by matching values: on pictures whose colour tells their depth, after a few lessons it draws an unseen picture's depth closer than a flat guess; depth is kept on its log scale exactly; the warp's Eye has the "depth" action and keeps the pair through a save.
- `projects/behemoth_eye/eye/tests/test_each_label_is_read_from_its_own_concept_pair.py` - PairsSay reads each label straight from its own concept pair: the piece is taken through the WARP's door (with the plain-picture flag passed on), read by the Eye's lesson, and each label's pair gives the mean of its strength over the piece's looks, read only (aside=False).
- `projects/behemoth_eye/eye/tests/test_each_look_counts_parent_unserved.py` - The muse-617 live count: every look's moment now names the sub-concepts no parent could read (parent_unserved), and each look with a fired sub-concept adds one line of counts beside the Eye, so the share of parent-unserved sub-concepts can be read from real looks.
- `projects/behemoth_eye/eye/tests/test_each_pair_has_its_own_activation_node.py` - BUILD_LOG 2253. Activation is no longer one layer over all pairs: each pair has its own detached node, held in one store that both sides of the master read.
- `projects/behemoth_eye/eye/tests/test_each_part_is_given_its_smallest_batch.py` - That a part is given at least what its smallest batch measurably costs when the turn has it, and otherwise waits with its place kept and goes first the next turn; and that the last training's cost is what is read.
- `projects/behemoth_eye/eye/tests/test_each_retrain_payment_is_kept.py` - Every retrain the master's use is paid with is written as its own line: the concept, the path that paid it (part, held, raw), the seconds it took, and how many are still owed after it. A use that was not owed writes nothing.
- `projects/behemoth_eye/eye/tests/test_each_subconcept_connection_carries_its_signal.py` - The muse-464 check: when a pair fires where a sub-concept's tag sits, the same look is read again with only that tag left out, and how far the answer moved is what the connection carried.
- `projects/behemoth_eye/eye/tests/test_every_mix_reads_the_sums_once.py` - Every mix the window's hierarchy summary asks of the book comes from ONE read of the relation sums (until something new is written), and gives the same mixes as reading them afresh for each name.
- `projects/behemoth_eye/eye/tests/test_every_piece_through_the_door_is_counted.py` - Every piece that comes through the warp's door to the Eye is counted, by its kind of input, as dehydrated or not; the count is added to what is kept beside the Eye and starts again from nothing; the share that came dehydrated is said; and - with the Eye itself - a formed tag counts as dehydrated, a picture let through with `not_dehydrated=True` counts as not, and a picture refused at the door is not counted at all.
- `projects/behemoth_eye/eye/tests/test_every_written_save_logs_its_parts.py` - Every written Eye save adds one line to save_phases.jsonl beside the Eye: each part's seconds (the 2201 marks included) and their total. A save that was not due adds none.
- `projects/behemoth_eye/eye/tests/test_eye.py` - The main unit, checked by running it: every network is a pair of pop networks; a taught concept fires on what it is and not on what it is not, tags the place, and the next cycle looks at the smaller parts; a pair fires once per cascade and the loop ends when the activation layer no longer activates; people tag hidden places; the prime space competes proportionally and settles across continual input; hidden concepts arise from what nothing explained; a token given with no concept becomes a synthetic pair until defined; the master leads into the action system, which acts by need; dependencies form units.
- `projects/behemoth_eye/eye/tests/test_eye_files_keep_notes_and_headers.py` - The five Eye files that check_changed_source flagged on 2026-12-10 (BUILD_LOG 2849) keep their header and an intention note on every part.
- `projects/behemoth_eye/eye/tests/test_eye_saves_are_paced.py` - A save that is not yet due is held back and marked; letting the Eye go writes it; an unchanged map is not rewritten.
- `projects/behemoth_eye/eye/tests/test_far_tags_are_skipped_exactly.py` - a batch tag read leaves out the tags whose weight is exactly 0.0 (too far away to count) and still gives the very same numbers, bit for bit, as reading every tag one look at a time.
- `projects/behemoth_eye/eye/tests/test_found_tags_are_marked_not_sorted.py` - when a look reaches many of a side's tags, the found tags are put back in their original order by marking them, not by sorting them — and the reading is the very same, bit for bit, as reading one look at a time.
- `projects/behemoth_eye/eye/tests/test_four_way_rehearsal_delta_and_anytime_graduation.py` - Checks joint-support correlation in four_way, watched rehearsal in learn_to_say, paced hierarchy delta save, and anytime-valid graduation.
- `projects/behemoth_eye/eye/tests/test_frozen_eval_is_the_state_folders_own.py` - 
- `projects/behemoth_eye/eye/tests/test_growth_and_training.py` - Everything built from the notes, checked by running it: the creation cycle keeps or undoes by held-back measurement and writes receipts; retirement and merging follow the family rules; meta pairs move settings and learn from the result; self-training uses the negative side; count patterns become hidden concepts; needs are noticed and approved; prime positions are learned and cluster; the training stages run; action pairs produce output; and all of it saves and loads.
- `projects/behemoth_eye/eye/tests/test_hidden_birth_rows_are_kept.py` - BUILD_LOG 2799 (Muse 3351): a new hidden pair's birth rows - what it is and what it is not - are kept on the Eye, go with it when it is named, are saved with the Eye and come back on load, and can teach it again.
- `projects/behemoth_eye/eye/tests/test_hidden_finder_no_square.py` - The hidden finder gives the same usual likeness, the same spread and the same groups as the plain square-table way, without ever building a table of every place against every place, and without restacking every group for every place.
- `projects/behemoth_eye/eye/tests/test_hierarchy.py` - The hierarchy, checked where the answer is known: two kinds (heat, colour), each with its opposites, are cut by kind first and then by side, with the opposites apart; groups keep who they are across a rebuild; a token that fires with everything stays at the top and a token of one thing goes down to it, with no list of words; influence traces back to the tokens; the tree is built again by need; and a part is given its group in the master.
- `projects/behemoth_eye/eye/tests/test_hierarchy_relations_are_kept_when_nothing_moved.py` - hierarchy.json's relations are copied from the last write when their key is the same, made again when anything they are made from moved or the file is not the one written, and cross-checked after an earned gap (2215).
- `projects/behemoth_eye/eye/tests/test_in_flight_capture.py` - verify raw cascade publication, omission declarations, pacing and integrity.
- `projects/behemoth_eye/eye/tests/test_kept_rows_are_saved_and_reused.py` - The kept set's rows were never saved, so after every restart the first train_pairs turn read the whole kept set again (2026-11-07: 12,236 s, 2.9x usual).
- `projects/behemoth_eye/eye/tests/test_kept_rows_never_turn_big_numbers_to_infinity.py` - The kept rows were saved in half precision, which holds numbers up to 65,504 only.
- `projects/behemoth_eye/eye/tests/test_kept_rows_survive_a_save_that_never_read_them.py` - 2026-11-08: pending_rows.pt stayed at its empty size (1,309 bytes) while train_pairs turns kept re-reading the whole kept set (12,236 s, then 6,200 s and still going).
- `projects/behemoth_eye/eye/tests/test_kept_sides_stay_within_the_room.py` - A SidesOnce keeps built sides only while they fit its room (a share of free memory). Sides that do not fit are built and handed out, not kept - so a video's big frames cannot fill the machine.
- `projects/behemoth_eye/eye/tests/test_kg_block_examples_are_held_back_too.py` - The blocks a training turn pulls from the KG (WarpEye.sync_from_kg_blocks) were kept straight into the part's set, never counted and never held back, so 16 of 20 block parts had nothing to be measured on (train_eye 2026-12-04 17:34 UTC: watched 0, gate "unmeasured").
- `projects/behemoth_eye/eye/tests/test_learning_to_say_keeps_to_its_turn.py` - Teaching the Eye to say an answer works out a quiet look per word of every answer it still cannot say.
- `projects/behemoth_eye/eye/tests/test_looks_are_read_together.py` - many looks of one side read together give the one-look read's numbers exactly — vector and present — over many tags of several sizes and several look spans, and in far less time (BUILD_LOG 944).
- `projects/behemoth_eye/eye/tests/test_looks_kept_at_master_use.py` - BUILD_LOG 2813 (Muse 3373/3375): a pair with no birth rows that the master used keeps its OWN looks - the rows it fired on (is) and the cascade's rows it did not fire on (is not), as many, every use kept - only when the master is taught on that look; they go with a rename, are saved and come back, and the owed retrain is paid from them (path "looked").
- `projects/behemoth_eye/eye/tests/test_loops.py` - Re-runs and order (BUILD_LOG 891): a settled cascade is looked at again while a pass changed enough — a change under the soft cut hardly counts, the cut cools, a fading re-run is the last, and there are at most so many passes; the order learned puts first what settled soonest; the action cycle and the error cascade re-run (each pair still once per pass); the orders are kept.
- `projects/behemoth_eye/eye/tests/test_master_carry_learns_what_to_carry.py` - Verifies the learned master-carry gate (`MasterCarry`): 1. Starts at one node (PopPair) with neutral ~0.5 carry weights so nothing is dropped prematurely. 2.
- `projects/behemoth_eye/eye/tests/test_master_practice_fit.py` - With one thing kept the master's practice is measured by its fit (how close its answers are to what it was taught) and keeps going while the fit improves; with two different things it is measured by how apart it keeps them, as before.
- `projects/behemoth_eye/eye/tests/test_merge_lock_owner.py` - A file's turn is never shared while the writer holding it lives: not after a long wait, not when the hold file is old. A hold is cleared when its writer is gone. A writer lets go only of its own hold, never of a newer writer's.
- `projects/behemoth_eye/eye/tests/test_merging.py` - The conceptual space and its scale: the real concepts set how close two different things can be; a found model closer than that to another is one concept held twice and merges into it, in what it does, weighted by competence; a group is far enough to be a concept of its own only at the real concepts' spacing; the firing order, counted by strength, says which names sit at the same stage; the outside stack's share is moved within 0..1.
- `projects/behemoth_eye/eye/tests/test_mix_receipt_names_its_population_and_save_start.py` - Build2737 - mix due and its relation-name population must share one save identity.
- `projects/behemoth_eye/eye/tests/test_mixes_are_worked_out_a_few_at_a_time.py` - The hierarchy summary works out mixes a few at a time: no longer than the time since the last write's mixes ended, at least one name, oldest first, every name coming round, and carried over while the relations have not moved.
- `projects/behemoth_eye/eye/tests/test_mixes_only_for_names_that_moved.py` - When the relation sets move, only the names whose own count of looks moved since their mix was worked out come due; the rest are carried over. A name never worked out under a count is due.
- `projects/behemoth_eye/eye/tests/test_name_projection.py` - exact output and fallback behavior of the CPU projection.
- `projects/behemoth_eye/eye/tests/test_nested_saves_release_each_relation.py` - Nested hierarchy relations are serialized individually without changing their bytes.
- `projects/behemoth_eye/eye/tests/test_no_set_number_drops_what_the_eye_was_shown.py` - Nothing the Eye was shown is dropped by a set number: a part keeps every example it is given (what leaves is what training measured as not worth, or what memory cannot hold); the suspects book keeps every group and every size; the parts reader names every part the readers agreed on; the activation layer has no concept cap left in it; and the components book takes a pair's two sides only - a flat count is an old module, said plainly, not papered over.
- `projects/behemoth_eye/eye/tests/test_node_counts.py` - Counts retain unknowns and never invoke ConceptPair's deferred-load property.
- `projects/behemoth_eye/eye/tests/test_node_counts_carry_birth.py` - The capture's per-pair node counts carry each side's BIRTH count (from the network's own birth receipt) next to its current mask count, and a side with no receipt says unknown (None), never a guess.
- `projects/behemoth_eye/eye/tests/test_nothing_measured_is_never_a_number.py` - What was not measured is never written down as a number: a probe that could not be read refuses the edit (it does not pass as harm 0.0); a visual reading with no score records no ability (not 0.5); a learn result without a loss is a wrong shape and says so (not loss 0.0 or 1.0); a score above 1 is refused, not guessed to be a percent; a probe batch of another shape is left out and counted, never put in place of the sum.
- `projects/behemoth_eye/eye/tests/test_old_examples_are_replayed.py` - An example that leaves a part's kept set — let go, or pushed out by newer ones — is kept in the part's replay store, and each training turn teaches some of those old examples beside the new ones, so new learning does not wipe out old.
- `projects/behemoth_eye/eye/tests/test_one_token_written_two_ways_is_one_concept.py` - "Data" and "data" are two tokens for one concept: the fold key is the same, a token with no pair of its own leads to the pair it folds to, two pairs made before folding are a fold gap (the one that goes merges into the one kept), a person's concept never goes, punctuation stays its own token, and a retired pair's file is put away, not deleted.
- `projects/behemoth_eye/eye/tests/test_organic_scale.py` - Unit tests for OrganicScaleScheduler and its integration into EyePictures._next_training_size.
- `projects/behemoth_eye/eye/tests/test_owed_birth_rows_and_practice_carry.py` - Verifies: 1. `Eye.retrain_owed_birth` settles owed hidden and synthetic pairs from their kept `hidden_birth` / `synthetic_birth` rows and records payment in `used_by_master` (closes 2799 & 2801). 2.
- `projects/behemoth_eye/eye/tests/test_pacing.py` - #121 — the Eye's training turn takes only the time it has, and gives it where the learning is: an unmeasured part is always tried, a part measured to be learning nothing is passed over, a big set is taken a portion at a turn and picks up where it left off, and a turn always teaches at least one part.
- `projects/behemoth_eye/eye/tests/test_painter_training.py` - Painter objectives, round validation, source balance, and live round wiring.
- `projects/behemoth_eye/eye/tests/test_pairs_are_read_from_the_tensor_book.py` - Proves the Eye's own saving and loading go through the tensor book: saving an Eye keeps every written pair only small (no pair file, 2026-11-21); a pair read back comes from the small form and is the same pair that was saved; a pair file written again by something else is read from the file, not from the older small form.
- `projects/behemoth_eye/eye/tests/test_pairs_leave_a_full_card.py` - When the card holds more than its own size, the concept pair used longest ago leaves it — written first when it learned since, so nothing is lost — and is read back from its file when next used.
- `projects/behemoth_eye/eye/tests/test_pairs_leave_a_full_machine.py` - Off the card, the concept pair used longest ago leaves memory while this process holds more than the machine's own memory — the same rule the card has (build log 319).
- `projects/behemoth_eye/eye/tests/test_parts_are_used_one_look_at_a_time.py` - The Eye uses its parts one look at a time (BUILD_LOG 1154): when a part is read, the parts used before the current look began, that nothing holds, are put away; a part running code still holds stays; the parts of the look going on stay; what a put-away part learned is on its file and comes back with it; before any look nothing is put away this way; and a look marks when it began.
- `projects/behemoth_eye/eye/tests/test_picture_codes.py` - A picture's code is the same every time and differs between pictures; it is mixed in at the answer's own length; the painter is taught each picture with its code and draws by the code of the picture its seed picks.
- `projects/behemoth_eye/eye/tests/test_pictures_are_learned_at_full_size_in_colour.py` - A picture's concept lesson reads every colour and every level down to single pixels at its own full size (an even spread of each level), the same looks halving gives; text keeps its one first look per channel; a painter lesson's picture is never shrunk.
- `projects/behemoth_eye/eye/tests/test_practice_receipt_names_the_frozen_read.py` - 
- `projects/behemoth_eye/eye/tests/test_prerequisites_every_part_noted.py` - BUILD_LOG 2939. check_changed_source named PrerequisiteBook.tree.walk as a part with no intention note (2026-12-14 09:18Z). Every part of prerequisites.py carries its note.
- `projects/behemoth_eye/eye/tests/test_prerequisites_loads_on_its_own_by_its_path.py` - BUILD_LOG 2963: 2962 gave prerequisites.py a package-only import of chain_turns. Andrew's design test loads the file on its own by its path, so the start-up tests failed and the warp could not start (07:24-07:50Z, 2026-12-15).
- `projects/behemoth_eye/eye/tests/test_prime_home_is_kept.py` - A writer's home spread in the prime space is fixed by its name and the slot count. It is worked out once and kept (BUILD_LOG 919): train_eye spent its hours re-working every writer's home, hop by hop, on every cycle of a long cascade.
- `projects/behemoth_eye/eye/tests/test_quality_reference_identity.py` - actual assessment retains explicit seeds and byte-bound matches.
- `projects/behemoth_eye/eye/tests/test_raw_training_keeps_to_its_time.py` - A raw concept is trained within the time its turn gives it; out of time, it is taught as one weighted block, so the turn still teaches and ends.
- `projects/behemoth_eye/eye/tests/test_reads_are_counted_by_kind.py` - BUILD_LOG 2970 (Muse 3807): pairs read back are counted by why they were read - a tree part, the hierarchy's company, or any other read - and the save line carries the split.
- `projects/behemoth_eye/eye/tests/test_real_sides_are_counted_in_the_room.py` - bytes_of looked only 4 steps deep.
- `projects/behemoth_eye/eye/tests/test_refeed_child_fires_are_counted.py` - a cascade counts the fires on the smaller parts of a look that was re-fed in the same cycle (ConceptRun.refeed_child_fires), beside the fires on the re-fed look itself (refeed_fires). Observation only; what fires is unchanged.
- `projects/behemoth_eye/eye/tests/test_refeed_fires_are_counted.py` - a cascade counts how many times a pair fired on a re-fed look (ConceptRun.refeed_fires) and only those: a fire on a first look or a smaller part is not counted. Observation only; what fires is unchanged.
- `projects/behemoth_eye/eye/tests/test_refined_intake_records_refusal_errors.py` - refusal bookkeeping failures name their own error, not only the unreadable proposal.
- `projects/behemoth_eye/eye/tests/test_relation_rows_are_made_in_runs.py` - when hierarchy.json's relations are made again, they come out in runs of rows (one piece a run, not one piece a row: 21.4M pieces took 120.8 s, save_phases.jsonl 2026-12-08 20:38Z), with exactly the bytes json.dumps gives - names with any letters, NaN and infinities included (BUILD_LOG 2810).
- `projects/behemoth_eye/eye/tests/test_relations.py` - The relations, checked on made strengths where the answer is known (warm is a synonym of hot, cold its opposite, blue unrelated, lukewarm a mix), the load order, the gap between what is there and what the Eye has, the proven weighted mix and its opposite, the need rule, and the whole Eye: taught bright and dark, its cascades write them as opposites, and the relations come back from a save.
- `projects/behemoth_eye/eye/tests/test_relations_are_kept_beside_hierarchy.py` - BUILD_LOG 2862 - each side's relations are kept beside hierarchy.json as names and four number arrays, every relation, in the same order; hierarchy.json holds only where they are; the window's digest reads them back to the same table the rows gave; the arrays are not written again when nothing moved.
- `projects/behemoth_eye/eye/tests/test_relations_are_read_a_band_of_rows_at_a_time.py` - BUILD_LOG 2930. The relations are read a band of rows at a time: no pairwise sum is ever built as a full table, and every number is the same as the old whole-table reading, for one band and for many.
- `projects/behemoth_eye/eye/tests/test_relations_are_read_only_for_pairs_with_sums.py` - The Eye's save read every relation as tables as wide as every name squared: 14,721 names took 14.5 GB and ended the save (learn_depth, 2026-12-14 01:50Z), when 186,006 of those 216,707,841 twos had ever been written together.
- `projects/behemoth_eye/eye/tests/test_relations_grow_only_with_what_fires_together.py` - The relation sums are kept only for two names written together (BUILD_LOG 2922).
- `projects/behemoth_eye/eye/tests/test_reset_checkpoint_dirty.py` - a real reset changes a saved pair even without another training batch.
- `projects/behemoth_eye/eye/tests/test_room_making_is_counted.py` - Every pair the room-making lets go, every pair written on the way out because it learned, and every pair read back from its file is counted in keeping.ROOM, so a picture child's size line can carry the counts.
- `projects/behemoth_eye/eye/tests/test_room_making_rests_after_a_pass_gave_nothing.py` - After a make_room pass that gave nothing back, the next pass lets no pair go and runs no collector until this process's own holding has grown by the size of the pair that pass let go; then it tries again.
- `projects/behemoth_eye/eye/tests/test_save_keys_are_receipted_and_checked_by_trust.py` - BUILD_LOG 2215 (Codex 580 / Muse 2262).
- `projects/behemoth_eye/eye/tests/test_save_pace.py` - The save pace follows what saving costs, and a file is written only when its bytes changed.
- `projects/behemoth_eye/eye/tests/test_seen_pictures_from_another_warp_are_named_here.py` - 
- `projects/behemoth_eye/eye/tests/test_self_training_leaves_pairs_on_disk.py` - Growth's self-training reads only the pairs already in memory; a pair still on disk is not loaded just to find it has nothing set aside.
- `projects/behemoth_eye/eye/tests/test_settling_ends_at_its_turn.py` - Teaching a new hidden pair (Eye._settle) and teaching the activation layer to activate it (ActivationLayer.settle) stop at the turn's end, keeping what they taught: each takes its first step, and with the turn over takes no more however its loss or share still moves (the layer is tested here; Eye._settle reads the same clock).
- `projects/behemoth_eye/eye/tests/test_shared_space_reads_the_scale_frame.py` - The shared-space adapter puts the look's scale frame on three dedicated bounded places (scale:frame:mag/sin/cos) without touching the other 253 shape places. So: 1.
- `projects/behemoth_eye/eye/tests/test_signal_carried_reads_in_chunks.py` - BUILD_LOG 924. The muse-464 check reads each look again with one sub-concept tag left out. Live on 2026-10-29 one picture made 3.9 million such rows at once (7.8 GB) and the runner grew past 28 GB.
- `projects/behemoth_eye/eye/tests/test_signal_check_reads_a_spread_of_places.py` - BUILD_LOG 937. The muse-464 check read every place a sub-concept's tag sat on, again, for every pair that fired there: about 3.9 million extra reads on one full-size picture, and the picture step went from about 660 s to 1,440-1,570 s.
- `projects/behemoth_eye/eye/tests/test_signal_verdict_says_when_sampled.py` - BUILD_LOG 943. Since 937/938 a connection is read on a share of its places. The record now says so: `sampled` is True when reads < places, False when every place was read. Fails on the old code (no `sampled`).
- `projects/behemoth_eye/eye/tests/test_sound_first_look_sees_pitch.py` - A long sound clip (4096 samples at 16 kHz) previously got only a single 64-point whole-clip look (Nyquist ~125 Hz), aliasing away audible pitch (2832.4).
- `projects/behemoth_eye/eye/tests/test_standing_rows_are_read_a_row_at_a_time.py` - hierarchy.json's relations are made by each_standing. Measured 2026-12-06 20:40Z (state/models/eye/save_phases.jsonl): 13.2M standing twos took 143 s of a 363 s save, read one tensor element at a time.
- `projects/behemoth_eye/eye/tests/test_step_room.py` - A step's room follows the free memory and the measured cost of a row; the painter, short of room, cuts its pictures into groups and its steps into smaller steps and still teaches every row.
- `projects/behemoth_eye/eye/tests/test_subconcepts_fire_before_parents_and_carry_signal.py` - When a parent concept ("cat") and its sub-concept ("cat paw") are both active in the same cycle, the cascade defers the parent once so the sub-concept fires first and attaches its tag onto the look.
- `projects/behemoth_eye/eye/tests/test_summary_keeps_pairs_deferred.py` - a display snapshot cannot wake the whole model bank during a checkpoint.
- `projects/behemoth_eye/eye/tests/test_synthetic_birth_rows_are_kept.py` - BUILD_LOG 2801 (Muse 3355): a token given with no concept becomes a synthetic pair taught here and away; the rows it was taught on are now kept on the Eye with who gave the token and on which piece, saved with the Eye and given back on load, so it can be taught again.
- `projects/behemoth_eye/eye/tests/test_synthetic_merge_and_same_concept.py` - Tests synthetic-to-concept merging and the other concept-identity cases: 1. A named synthetic pair merges into a real concept pair once measured as the same concept (fails on the old code, which dropped `close` gaps for named pairs). 2.
- `projects/behemoth_eye/eye/tests/test_taxonomy.py` - Tests for ConceptTaxonomy, AbilityBalancer, competence gating, and dedicated network verification.
- `projects/behemoth_eye/eye/tests/test_tensegrity_and_warp_eye.py` - Tensegrity training and the WARP's one Eye, checked by running them: the 1-2-3-5 pattern; a round measures what pulls what, tries every plan from the checkpoint and keeps the best or stays; a weight stands for trains; synthetic data keeps shape and type; one raw example plus made data teaches a concept that tells new examples from void, even when its networks were pruned to no node (2026-10-04); the painter draws coarse to fine; every WARP part is a part of one Eye, taught, read, trained by tensegrity from its kept examples, and saved whole; pictures go through the Eye.
- `projects/behemoth_eye/eye/tests/test_the_action_sides_relations_hold_only_its_own.py` - BUILD_LOG 2292. Between BUILD_LOG 2253 and 2279 the action side's relations grew a row and a column for every concept (about 4,700) - 8 tables of 86 MB in every open Eye, measured in the runner.
- `projects/behemoth_eye/eye/tests/test_the_books_save_splits_its_jobs.py` - The "books" part of the Eye's save is split into its jobs - each with its seconds, its tensor-book writes and the bytes those writes reported - and the save line carries them as "books_inside".
- `projects/behemoth_eye/eye/tests/test_the_company_is_read_again_only_after_a_fire.py` - Eye._company_in reads every concept the hierarchy brings as company.
- `projects/behemoth_eye/eye/tests/test_the_concept_cycle_keeps_the_tree_rules.py` - The changed-source check at the 2026-12-04 22:32 start named eye/concept_cycle.py as breaking: ConceptCycle.run._tag_read_pace had no intention note, and the catch around the capture's noting dropped an error without a word.
- `projects/behemoth_eye/eye/tests/test_the_concept_web_file_is_compact.py` - concept_web.json beside the Eye is written compact - each edge a row, each name once - and read back it is the whole web, edge for edge; it is smaller than the key-per-edge web; and the Eye's save writes it that way (its save line, pinned by the design test, unchanged).
- `projects/behemoth_eye/eye/tests/test_the_concept_web_is_not_made_when_nothing_moved.py` - BUILD_LOG 2212.
- `projects/behemoth_eye/eye/tests/test_the_concept_web_reads_each_reading_once.py` - Eye.concept_web runs in the runner after every Eye child saves.
- `projects/behemoth_eye/eye/tests/test_the_ending_write_works_out_no_mix.py` - When the process is ending, the Eye's last write works out no new mix: every due name keeps its place for the next process, and the mixes already found are kept. The end-of-process flush marks each Eye as ending before it writes.
- `projects/behemoth_eye/eye/tests/test_the_eye_explores_to_grow_its_trees.py` - The Eye explores outside its trees to grow them (BUILD_LOG 2925).
- `projects/behemoth_eye/eye/tests/test_the_eye_files_keep_their_notes.py` - The Eye files the runner's changed-source check named on 2026-11-29 (BUILD_LOG 2419) keep the tree's rules: the pathway on the first line, the five header fields, a note on every part, no error dropped without a word.
- `projects/behemoth_eye/eye/tests/test_the_eye_reads_its_looks_together.py` - The Eye read what its looks see one look at a time (TagLayer.seen_by, a Python loop over every tag per look).
- `projects/behemoth_eye/eye/tests/test_the_eye_save_is_timed_in_its_parts.py` - The part of a save once logged as one "eye_pt" (57-90 s live) is timed as resting, the Eye's save, building the actions' kept form and writing it, in that order. Fails on the old code: only "eye_pt" was logged.
- `projects/behemoth_eye/eye/tests/test_the_eye_save_times_its_inside.py` - The Eye's own save (eye_pt on the save line) times its stages - pairs, apart, tidy, kept, home - and counts the pairs and apart parts it saw, left lazy and wrote; the save line carries them as "eye_pt_inside".
- `projects/behemoth_eye/eye/tests/test_the_eyes_own_files_are_read_from_the_tensor_book.py` - Proves that the Eye's own files - eye.pt, the master and activation layers held apart, and the torch files the warp's Eye writes beside them - are kept ONLY small, in the same book as the pairs, and read from there (2026-11-21: the Eye runs from its book alone): - saving writes a small form for eye.pt and for each layer held apart and no .pt file at all; loading reads the Eye from the book, and it is the Eye that was saved; - a save asked for under a temporary name is kept under the final name, with nothing left at the temporary one; - a file written by something that did not come through the door is read from the file, never from an older small form; - one of the warp Eye's own torch files kept with `_atomic_torch` reads back from the book exactly as it was given.
- `projects/behemoth_eye/eye/tests/test_the_gap_finder_reads_the_relations_once.py` - The gap finder scores every found pair against every other pair, and part of the score is how the two go together in the relation sums.
- `projects/behemoth_eye/eye/tests/test_the_held_pieces_are_kept_apart.py` - BUILD_LOG 2743: the Eye's held-back pieces (70 of its own file's 93 MB on 2026-12-06) are kept in their own small form beside the Eye's own file and written only when they changed.
- `projects/behemoth_eye/eye/tests/test_the_held_tally_lists_every_part.py` - The held tally lists every part of the Eye, a part that counts no KG example with zeros (Claude 909, Muse 3145), and at the held cap of 32 still judges check 2b from what survived of the list before (the cap-32 question).
- `projects/behemoth_eye/eye/tests/test_the_held_tally_shows_both_writes.py` - The tally written at each Eye save shows the two hold writes: parts.json's counters agree with its keys (check 1), a piece held twice is seen as a repeat (2a), and a rise in kg_held with no new piece is caught (2b).
- `projects/behemoth_eye/eye/tests/test_the_learned_order_is_kept_across_a_load.py` - Which pair goes first, learned (eye/loops.py OrderBook), is still known after the Eye is saved and loaded (BUILD_LOG 2951). Checked for both loops: the order recorded before the save is the order after the load.
- `projects/behemoth_eye/eye/tests/test_the_made_line_says_whether_the_edge_set_moved.py` - BUILD_LOG 2228 (Grok 747 via Muse 2299: input-move is not output-move).
- `projects/behemoth_eye/eye/tests/test_the_map_is_worked_out_not_trained_out.py` - 
- `projects/behemoth_eye/eye/tests/test_the_master_orders_the_action_side.py` - BUILD_LOG 2279. The master builds the order of the action side.
- `projects/behemoth_eye/eye/tests/test_the_master_pass_says_where_its_seconds_went.py` - BUILD_LOG 2681 (Codex 2680): a master pass given 35 s used 1,404 s and taught 1 of 21 pieces, and its receipt could not say where the time went.
- `projects/behemoth_eye/eye/tests/test_the_master_retrains_what_it_used.py` - Every pair that fired in a cascade the master was taught on is owed a retrain; the debt is paid by a retrain and comes back with the next use; the record survives a save; and the warp's training turn trains a part that holds an owed network even when its pace says it is not due.
- `projects/behemoth_eye/eye/tests/test_the_masters_check_rows_are_held_back.py` - Every fifth row kept for the master's practice is a check row: practice never teaches it, and how apart the master keeps things is measured on those rows — a held-back test, not a score on what it was drilled on.
- `projects/behemoth_eye/eye/tests/test_the_named_parts_tree_is_walked_however_deep_it_is.py` - BUILD_LOG 2962: the named-parts tree was walked by a function calling itself once a layer, the same shape that ended a lesson in RecursionError in chain_below (2961). It is walked by that one walk now.
- `projects/behemoth_eye/eye/tests/test_the_nan_counting_start_is_filed.py` - BUILD_LOG 2948. Build 2946 began counting names dropped for answering not-a-number. A book kept before that had no count, and a missing key could be read as 0.
- `projects/behemoth_eye/eye/tests/test_the_picture_eye_is_its_own_folder_s.py` - The picture Eye loaded from a note is the Eye of the state folder the note is in, not of the folder the note was saved from (after the move to WARP3 the note still named WARP2\state, and the picture steps taught an Eye made there).
- `projects/behemoth_eye/eye/tests/test_the_read_once_builds_are_counted.py` - BUILD_LOG 2725 - every SidesOnce adds to one process tally (built, handed, not kept, let go, for whole sides, made rows and first reads), and a dehydrated-lessons turn says its own share as `read_once`, so a lesson's seconds can be read beside how often its pieces were built (Muse 3228).
- `projects/behemoth_eye/eye/tests/test_the_reader_labels_made_lines_apart_from_the_writer.py` - BUILD_LOG 2233 (Grok 757/758 via Muse 2341/2344).
- `projects/behemoth_eye/eye/tests/test_the_room_cycle_is_measured.py` - BUILD_LOG 2968 (Muse 3803): the pairs' coming and going is measured - a pair let go and read back counts as a read again, distinct pairs read back are counted, the pairs in memory when room was made are kept, and all three ride the save line.
- `projects/behemoth_eye/eye/tests/test_the_save_is_written_in_pieces.py` - The Eye's save writes each JSON file a piece at a time and the bytes are the ones json.dumps gives; a file that did not change is not written; the concept web a section at a time is the same web.
- `projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_peak_memory.py` - Each save's line in save_phases.jsonl carries the saving process's peak memory so far and the peak on the log's last line that had one, so a save change's before/after is one line.
- `projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_reads.py` - Each save's line in save_phases.jsonl carries how many pairs the save wrote and how many pairs were read back (and from the tensor book) since the last save.
- `projects/behemoth_eye/eye/tests/test_the_save_line_names_files_written_or_skipped.py` - Each save's line in save_phases.jsonl names every file the save was asked to write: written whole, or skipped because the bytes were the same, with its bytes and seconds; and the web key's decision.
- `projects/behemoth_eye/eye/tests/test_the_save_line_names_its_step.py` - Each save line names the step that saved (the supervisor's child verb, or "runner"), and says which read numbers count since the last save and which are levels.
- `projects/behemoth_eye/eye/tests/test_the_say_pair_climbs_from_the_shortest_answer.py` - HOW THE EYE LEARNS TO SPEAK. The shortest answer it still cannot say is taught first, so it climbs; and the longest it may SAY is the longest it has LEARNED to say, not the longest ever taught.
- `projects/behemoth_eye/eye/tests/test_the_say_pair_learns_an_answer.py` - The Eye's say pair, taught the rows for "hello , friend !" after "hi there" as learn_to_say teaches them, says every word right within 200 lessons and has grown past its one birth node to do it.
- `projects/behemoth_eye/eye/tests/test_the_survey_says_how_its_pairs_were_sized.py` - BUILD_LOG 2453. try_eye_on_tasks' growth survey ("grown", 137-705 s a turn) said only its seconds, so whether the time went on reading pairs back from disk had to be guessed.
- `projects/behemoth_eye/eye/tests/test_the_tag_read_has_a_temperature.py` - the tag read has a temperature, CUT_WEIGHT: a tag counts for a look only where its overlap weight is at least the cut.
- `projects/behemoth_eye/eye/tests/test_the_tag_read_is_exact_and_split_over_cores.py` - a batch tag read gives the very same numbers as one look at a time, while a big side is read through the faster, core-split overlap.
- `projects/behemoth_eye/eye/tests/test_the_turn_holds_every_claimant_to_its_time.py` - That no claimant asks for more than the turn; that a master is held to what is left after the masters still to come, never below nothing; that a master's look is clocked piece by piece, so one piece cannot take the master's whole time; that a master whose passes lowered its held-back score is taught its pass as one batch; that the longest-waiting part that does not fit is given the room there is; and that an overrunning part's unclocked block is skipped when the masters' time is all that is left.
- `projects/behemoth_eye/eye/tests/test_the_turn_is_split_by_pace.py` - A training turn's seconds are split by what each claimant's due work costs at its measured pace; the master claims by its backlog; the held- back pieces are read as a share right.
- `projects/behemoth_eye/eye/tests/test_the_two_reads_tests_carry_the_header.py` - The warp's changed-source check (check_changed_source, 2026-12-09 18:21 UTC) named two Eye tests as "breaking" because their header lacked Pathway / Used by / Uses / Description / User intention. Each now carries the full header.
- `projects/behemoth_eye/eye/tests/test_the_warps_door_to_the_eye_takes_dehydrated_tags_only.py` - BUILD_LOG 2512.
- `projects/behemoth_eye/eye/tests/test_the_web_key_names_the_inputs_that_moved.py` - BUILD_LOG 2222 (Grok 743 via Muse 2286).
- `projects/behemoth_eye/eye/tests/test_token_trials_stay_inside_the_turn.py` - The tokens of a look are gone through inside the turn: when the turn's clock has ended, no token is made a concept and no collision is tried, and everything is as it was for the next look.
- `projects/behemoth_eye/eye/tests/test_tokens_and_tasks.py` - A token the Eye keeps seeing becomes a concept of its own, and a hub does not; each part is a task with its own concept and its own action thing, both sides counted when it is taught, the action thing answering only once proven; everything a task uses is kept under it; and it all comes back from a save.
- `projects/behemoth_eye/eye/tests/test_train_pendings_held_pieces_are_built_once.py` - train_eye's turn (2026-12-06 01:00-01:40 UTC, 2,434 s) sat 9 of 16 stack samples in see -> growth trial -> score -> readings -> sides_of, building every held piece's sides again for each trial's score: train_pending looked at its pieces with no SidesOnce open (BUILD_LOG 2706 opened one only in the lesson look).
- `projects/behemoth_eye/eye/tests/test_training_is_kept_only_if_held_out_holds.py` - The noise of a held-back share is its own standard error (wider on fewer rows, never zero); a fall inside it is not worse, past it is; a pair's networks copied before training and put back read exactly as before, and stay the same objects.
- `projects/behemoth_eye/eye/tests/test_training_is_spent_where_it_is_fastest.py` - 
- `projects/behemoth_eye/eye/tests/test_training_leans_on_what_helps.py` - 
- `projects/behemoth_eye/eye/tests/test_two_pairs_claiming_one_token.py` - A numbered holder made before BUILD_LOG 1508 holds a token another pair is already named for (the state train_eye died in, 2026-11-11 11:16).
- `projects/behemoth_eye/eye/tests/test_two_saves_never_share_a_temporary_file.py` - Two saves of the same file at the same moment each write a temporary file of their own, so the file left in place is one whole version, never a mix of both (BUILD_LOG 1638: hierarchy.json was left with a stray "}" and train_pairs failed reading it, 2026-11-14 09:38 UTC).
- `projects/behemoth_eye/eye/tests/test_two_writers_keep_both_learnings.py` - Two writers that save the parts book at the same moment both keep what they learned: the second one merges onto the first one's file, not onto the older file it would otherwise have read before the first one wrote.
- `projects/behemoth_eye/eye/tests/test_unexplained_read_is_batched.py` - The unexplained read at the end of a cascade reads its looks in batches (seen_by_many), not one seen_by per look — and what it keeps is exactly what the one-look read gave, for every look nothing fired on.
- `projects/behemoth_eye/eye/tests/test_unexplained_read_is_paced.py` - The unexplained read is paced, and the birth setting is read.
- `projects/behemoth_eye/eye/tests/test_warp_eye_feeds_the_carry_gate.py` - The picture round hands each kept practice row its carry context, and master practice is given the Eye's carry gate (BUILD_LOG 2841). The 2846 remake of warp_eye.py lost both; 2850 put them back. This test keeps them from being lost again.
- `projects/behemoth_eye/eye/tests/test_web_and_stages.py` - The fixes of #110-#112, checked by running them: tags, text and code are one web of tag-tokens seen as a link grid, back exactly; tag-tokens nobody owns are held by synthetic pairs, given-together tokens held together; a token that agrees with a concept converges into it; graduation by majority agreement; hidden concepts from overlapping firing; continual input in stages grouped by thing; tensegrity groups of groups until it stops; all of it saved and loaded; the WARP's parts read named numbers as tag-tokens.
- `projects/behemoth_eye/eye/tests/test_web_edges_are_read_a_row_at_a_time.py` - concept_web.json's edges are made by each_edge_of. Measured 2026-12-06 (state/models/eye/save_phases.jsonl): 13.2M edges took 168-206 s of every save, each number read from its table on its own.
- `projects/behemoth_eye/eye/tests/test_web_edges_are_written_in_runs.py` - concept_web.json's compact edge rows come out in runs, one piece a run, not one piece a row (13M+ pieces made concept_web.json 401 s of the 2026-12-08 20:38Z save), with exactly the bytes one json.dumps a row joined by ", " gives - NaN, infinities, nulls and floats included.
- `projects/behemoth_eye/eye/tests/test_what_the_trees_did_is_counted_and_written.py` - What the trees did is counted, and exploring is held to its measure of time (BUILD_LOG 2929).
- `projects/behemoth_eye/eye/tests/test_whole_subject_tags_use_data_units.py` - whole-piece labels cover all pixel/byte positions, without confusing normalized fractions with the Eye's native point coordinates.
- `projects/behemoth_eye/eye/tests/test_words_reach_the_eye_as_tag_trees.py` - What a formed tag says and why reach the Eye as tag trees: no plain words are left on any tag, each text reads back exactly from its records, what the tag held is still held, and through the warp's door (WarpEye.piece) the Eye's web has no token of kind "word".
- `projects/behemoth_eye/eye/true_input/tests/__init__.py` - 
- `projects/behemoth_eye/eye/true_input/tests/test_the_frame_is_one_maker_for_every_modality.py` - the picture makers and the sound makers are the one frame Maker; a Travel knows its order; a head's book is the Eye's concept book reading that head's numbers, open to any name, with hidden concepts named later, kept and restored whole (BUILD_LOG 941).
- `projects/behemoth_eye/pairs/tests/test_a_network_keeps_its_birth_receipt.py` - A new pop network records how many active nodes it had at birth; the receipt survives growth and a save/restore; a network saved before receipts existed comes back with an honest unknown.
- `projects/behemoth_eye/pairs/tests/test_a_new_concept_pair_is_born_from_the_labs_best.py` - With no file, or none proven, nothing is given and a pair is born as before; with a file its settings are set on both networks of a new pair; a name the config lacks and a file that cannot be read are passed over; a concept pair made by the Eye's concept book reads the file when it is born.
- `projects/behemoth_eye/pairs/tests/test_a_new_pair_is_born_at_one_node.py` - Every new pop network is born with ONE active node and grows only to what it needs. The old setting (77) made every network start huge.
- `projects/behemoth_eye/pairs/tests/test_a_one_node_network_restores_under_a_low_ceiling.py` - A network born at one node has a bank of 2. When its learned grow_threshold falls below 1/2 (it fell to 0.451 live), even that one node is over the birth check's ceiling. Restore must still bring it back, with the learned ceiling unchanged.
- `projects/behemoth_eye/pairs/tests/test_a_pair_let_go_is_freed_at_once.py` - A pop network (and so a concept pair) is freed the moment the last hold on it goes, with the garbage collector off — no reference cycle through its guard or its compensated apply_edit.
- `projects/behemoth_eye/pairs/tests/test_a_probe_holds_little.py` - One pop network's ability probe holds at most 32 MB of 512-wide rows, and a class-taught batch of 1,500 rows is kept as a sample of PROBE_ROWS rows.
- `projects/behemoth_eye/pairs/tests/test_a_saved_network_comes_back_without_being_built_from_nothing.py` - A saved network brought back from a copy of the last one built is the same network, number for number, as one built from nothing and written over: every tensor, what it answers, and everything it keeps of itself (growth record, optimizer, controller, held-back rows) - for a vector network and a picture network that have learned.
- `projects/behemoth_eye/pairs/tests/test_a_whole_set_network_ends_its_epoch_by_its_probe.py` - A network taught its whole set in every step ends an epoch when its ability probe has been filled with its own batches (the probe's own size); a network learning from a stream still ends one every BATCHES_PER_EPOCH batches; a pair marks both its networks; the mark is kept and comes back on restore.
- `projects/behemoth_eye/pairs/tests/test_an_edit_always_has_its_network.py` - A pop network whose compensated apply_edit was left made for a network that is gone (a let-go copy) wraps its edits again before its own turns, so an edit never raises "the network this edit was for is gone"; a wrap that already serves it is kept as it is.
- `projects/behemoth_eye/pairs/tests/test_an_edit_is_judged_on_rows_it_never_learned.py` - An edit to a network is judged on the rows it was never taught (the held-back ones) whenever it has any, and "no worse" means within the measured spread of that held loss, not 1e-6; a class pair taught rows holds some back, and the two sides each carry half of the weight.
- `projects/behemoth_eye/pairs/tests/test_class_probe_rows_are_capped.py` - A class-taught batch bigger than PROBE_ROWS is kept in the ability probe as an even sample of PROBE_ROWS rows with their own targets and weights; a smaller batch is still kept whole.
- `projects/behemoth_eye/pairs/tests/test_compensation_reads_a_level_at_once.py` - The stand-in for a removed node is found for the whole level at once and gives the same answer as asking node by node did.
- `projects/behemoth_eye/pairs/tests/test_dormant_nodes_are_refreshed.py` - A node that has gone dormant — its effect on the loss under one node's share of the average — is started again while the network trains: fresh weights in, silent out, so the answer does not jump.
- `projects/behemoth_eye/pairs/tests/test_each_removal_files_its_cost.py` - the removal pass files, beside each removed node, the probe-loss change the guard measured ("harm"), the node it stopped at with that node's cost, and how many nodes are left (BUILD_LOG 1096).
- `projects/behemoth_eye/pairs/tests/test_edits_keep_ability.py` - The pop network's edits are judged by ability: an edit that makes the task worse is refused, one that costs nothing goes through (so the network can get smaller), and ability is measured on old batches too.
- `projects/behemoth_eye/pairs/tests/test_examples_are_held_once_in_memory.py` - Proves: - `same` hands back the one tensor already held with the same kind, shape and values, counts it and the bytes not held twice; tensors that differ in kind, shape or one value stay apart; a tensor that learns, and anything that is not a tensor, is handed back as it is; - it holds a tensor only while something uses it; - a pair brought back twice from what was kept (as two pairs that set the same pieces aside are) holds each set-aside input and each held-back example as ONE tensor, its two networks share the inputs they both hold back, and the pair answers exactly as before.
- `projects/behemoth_eye/pairs/tests/test_growth_keeps_what_it_does.py` - A network grown wider (a bigger node bank with a new node) or deeper (a new level with a pushed node) answers exactly as it did the moment before: growth adds room, it does not change what was learned.
- `projects/behemoth_eye/pairs/tests/test_held_rows_are_finite.py` - Proves: - a row with an infinite value is not held back for checking; - a pair saved with such rows comes back without them, says how many it let go, and its check is no longer fixed by them.
- `projects/behemoth_eye/pairs/tests/test_held_rows_can_rest_and_come_back.py` - A network's held-back examples act as the deque they replaced, rest in a file only when not touched since the last look, and come back the very same numbers in the same order; a real network checks itself the same after its rows have rested.
- `projects/behemoth_eye/pairs/tests/test_held_rows_keep_both_answers.py` - When a two-answer network's hold is full, the oldest row of the commoner answer goes, so the rarer answer's rows stay; with the answers level it is the oldest row, as before; no more rows are held than the limit; a pair's two networks still hold the same rows; a network of more than two answers lets go its oldest, as before.
- `projects/behemoth_eye/pairs/tests/test_networks_are_tiny_and_grow_by_their_own_growth.py` - A vector network has no fixed front (its nodes read the input). It is born with one node and grows by the PopUp network's own growth — there is no second growth system beside it.
- `projects/behemoth_eye/pairs/tests/test_node_identity_owner.py` - commit/read/checkpoint boundaries protect learned connection identities.
- `projects/behemoth_eye/pairs/tests/test_node_lifetimes.py` - identity and checkpoint safety before learned links are attached.
- `projects/behemoth_eye/pairs/tests/test_nodes_stay_alive.py` - A node the growth controller adds or pushes must be able to learn, and a network saved with dead-born nodes must come back alive when loaded.
- `projects/behemoth_eye/pairs/tests/test_only_the_kept_readings_are_copied.py` - A pair's read over many rows copies only the rows its set-aside keeps (the newest SET_ASIDE), and keeps exactly what the old read kept.
- `projects/behemoth_eye/pairs/tests/test_pairs.py` - The pairs that stand in the Eye's place: two separate pop networks per task — one trained normally, one on the inverse — and one pair trained on everything. Each claim here is checked by running them.
- `projects/behemoth_eye/pairs/tests/test_probe_rows.py` - The ability probe keeps only the rows it is told to (an even sample with its own loss); rows carry their own weights; each row's loss comes back; a measuring read sets nothing aside, and what is set aside is a copy of the row, not a view of the whole batch.
- `projects/behemoth_eye/pairs/tests/test_removal_event_identity.py` - a native prune's node_id must survive in removal diagnostics.
- `projects/behemoth_eye/pairs/tests/test_rest.py` - A network keeps its optimizer state while it learns and lets it go after a whole turn without learning; its weights are untouched, and it learns again from a fresh optimizer. The rest is written into what is kept.
- `projects/behemoth_eye/pairs/tests/test_rest_never_grows_memory.py` - Resting a network never makes its optimizer hold more, and never counts a negative "freed". A small optimizer whose packed form would be bigger keeps its dense state; a big one is packed and frees memory. Both keep their whole history.
- `projects/behemoth_eye/pairs/tests/test_rest_remembers_optimizer_history.py` - Resting dehydrates optimizer history instead of forgetting it.
- `projects/behemoth_eye/pairs/tests/test_the_coverage_map_shows_what_is_known.py` - The coverage map reads binary nodes right: a row every node is sure about counts as known, a row they are all undecided on comes first in least_known, regions and their shares come from the sides, and a real concept pair can be mapped on both its sides.
- `projects/behemoth_eye/pairs/tests/test_the_eye_owns_its_network_settings.py` - The settings every Eye network is built from live inside the Eye, so cleaning up an old run folder of the adaptive layers project cannot stop every network from building.
- `projects/behemoth_eye/pairs/tests/test_the_growth_controller_is_saved.py` - A network brought back from its save has its growth controller's memory too — the averaged pressures it decides growth and pruning by, and when it last edited — so a restart does not edit on one batch's raw pressure.
- `projects/behemoth_eye/pairs/tests/test_the_guard_checks_its_own_network.py` - A pop network whose edit guard was left pointing at a network that is gone (a let-go checkpoint copy) points it back at itself before its own turns, so its edits are checked and the step does not crash.
- `projects/behemoth_eye/pairs/tests/test_the_negative_share_stays_bounded.py` - The negative network's share stays below the normal network's own weight however long it is pushed up, and a batch whose loss is not a number changes nothing and leaves nothing behind.
- `projects/behemoth_eye/pairs/tests/test_the_stop_files_its_probe_loss.py` - the guard files, beside the harm it measured, the probe's own loss before the edit; the removal pass carries that loss on the node it stopped at, so harm and loss read off one row (BUILD_LOG 1098, Muse-1073's question).
- `projects/behemoth_eye/pairs/tests/test_value_loss_pixel_weights.py` - Each value can count by its own weight: a value with weight nought adds nothing to the loss, equal weights give the old loss exactly, and from the same start a value ends closer when it is weighted heavily.
