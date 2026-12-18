# `projects/pop_growth_lab`

69 files of code (7,973 lines), 23 test files (1,902 lines). Made by `bench/code_map.py` from each file's own header.

> The lab's processes run on the processor, so the warp keeps the graphics card.

## Code

### `projects/pop_growth_lab/__init__.py` (1 lines)

_(no description in its header)_


### `projects/pop_growth_lab/lab/__init__.py` (21 lines)

THE LAB KEEPS OFF THE GRAPHICS CARD. The warp's models fill the card (7.6 of 8.2 GB seen 2026-11-27 17:15 with a lab run among them) and the warp's steps ran late while the lab ran. The lab's networks are a few nodes; the processor is enough for them. So a lab process does not see the card at all, unless it is asked to (POP_GROWTH_LAB_ON_CARD=1) - this is set before torch is first read, which is the only time it can be.

- **Used by:** every part of the lab (it is read first, before torch is).
- **Uses:** stdlib os.
- **User intention:** "keep a eye on that lab but look at the warp something might be wrong".

### `projects/pop_growth_lab/lab/best.py` (78 lines)

THE LAB'S CURRENT BEST, IN ONE PLACE. results/BEST.json holds the settings of a concept pair's network that the lab has shown to be more right with less, each with what showed it. It starts empty: empty means "the Eye's own settings are the best known". A run that proves a setting writes it here with `put`; a later run that proves a better value writes over it and the one before is kept in the file's own history. `config` gives a new network's config with the best settings set, or None when there are none. Only settings go here that were better on every seed and every task tried, by the lab's measure (more right, no more weights, no more work). What showed it is written beside each, so a reader can see how sure it is.

- **Used by:** lab/refine_run.py; meant for the Eye's pair-making to read (results/BEST.json), tests.
- **Uses:** lab/settings.py (born_config, _changed) when a network is to be born from it; stdlib json, time, pathlib.
- **User intention:** "have the internals of the eyes concept pairs update with the current best from the lab".

### `projects/pop_growth_lab/lab/carry.py` (67 lines)

ONE NETWORK CARRIED ON THROUGH SEVERAL STRETCHES OF TEACHING. The task may change between stretches (new forms of the concept arrive); the network, its batch count and its work carry on. A stretch ends when the network rests on the task as it stands (lab/rest.py); the time given is only a cap (2026-11-28: a set time measured how busy the machine was). Born from one node and left to its own growth, removals and turns, as every concept in the lab is.

- **Used by:** lab/forms_run.py, tests.
- **Uses:** lab/shapes.py (build), lab/measure.py (unseen), lab/cost.py (weights_in_use, work), lab/stuck.py (ROWS, batch_seed), lab/rest.py (at_rest); stdlib math, time.
- **User intention:** "We also need to test if the pairs can recover from one form to another."

### `projects/pop_growth_lab/lab/chooser.py` (104 lines)

A CHOOSER THAT LEARNS WHICH MOVE TO MAKE. The search tries every move from every state and writes down what the state looked like and what each move gained (results/choices.jsonl). From those lines a small chooser is fitted: for each move, a straight-line reading from the state's features to the gain in right answers that move gave (an exact least-squares fit, the features set against their own mean and spread), less a charge for each node the move added. To choose, it reads the state and takes the move it expects most from. A path walked by the chooser makes one move a step - no trying of every move - so it costs a small part of a search. This is the lab's stand-in for what the master would do in the Eye: choose the move from the state. User intention (Andrew, 2026-11-27 15:13: "do them all" - learn the choice).

- **Used by:** lab/path_run.py (taught after a search; its path walked beside the search's), tests.
- **Uses:** lab/paths.py (CHOICES, State, step_from, best_of); torch; stdlib json.

### `projects/pop_growth_lab/lab/concept_world.py` (174 lines)

A SMALL WORLD OF CONCEPTS MADE OF CONCEPTS, AND ONE CONCEPT GOING INTO ANOTHER THE EYE'S WAY. THE WORLD: every concept is a rule on the same two hidden numbers, and each says which lower concepts it is truly made of - so what the lab divides out or plugs in can be checked against the truth: lower  - a_high, b_high, a_mid (one line or one band each); middle - corner (a_high and b_high), crossed (a_high the same as b_high), band_and_b (a_mid and b_high); upper  - corner_or_band (corner, or band_and_b). Every concept is a concept pair, taught from all four modalities together (lab/modalities.py).

- **Used by:** lab/plug_run.py, lab/divide.py, lab/divide_run.py, lab/merge.py, lab/merge_run.py, lab/forms.py, lab/forms_run.py, tests.
- **Uses:** lab/modalities.py (ConceptRung: a rule as a concept the Eye's concept pair learns from text, pictures, sound and 3-D down the Eye's own road), lab/tasks.py (Task); behemoth_eye/eye/space.py (names_vector, SPACE_WIDTH), eye/node_tags.py (loud_rows), pairs/node_reading.py (node_outputs); torch.
- **User intention:** "the eye should have ALL concepts as concept pairs and have concepts that feed into it ... The point is to have concepts use other concepts in order to work to take load off of their concept pair." 20:23: "They should go in the same way the eye puts in the networks into each other."

### `projects/pop_growth_lab/lab/cost.py` (65 lines)

WHAT A NETWORK COSTS, AND WHAT "BETTER" MEANS. The lab is not looking for a score close to some other score. It is looking for what keeps getting MORE RIGHT with LESS: fewer weights in use, and less teaching work. weights_in_use(net) - the weights its active nodes read with and answer with (what it costs to run); work(weights, batches) - weights x batches: what it cost to teach that far (what it costs to make); beats(a, b) - a is at least as right as b, uses no more weights and took no more work, and is strictly ahead in one of the three. Nothing counts as "the same": there is no allowance; frontier(things) - those nothing beats: for what they cost, nothing is more right.

- **Used by:** lab/paths.py (State, step_from, better, frontier), lab/shapes.py (made), lab/path_run.py, tests.
- **Uses:** behemoth_eye/pairs/node_reading.py (active); torch.
- **User intention:** "We are not looking for some close score we are looking for a continuing better and more accurate score with less resources."

### `projects/pop_growth_lab/lab/description.py` (52 lines)

THE ONE MEASURE EVERYTHING FALLS BACK TO: DESCRIPTION LENGTH. The bits it takes to say what was learned: the data given the model - the bits each answer still costs (the loss, in bits) times the pieces taught; the model               - each weight in use costs half the bits it takes to count the pieces ((1/2) log2 of how many), the usual two-part form. A change (a part divided out, two parts merged, a subgroup split) is kept when the total falls. A part that several concepts use is counted ONCE - which is how a shared lower concept pays for itself. With few pieces a weight is dear against what it saves, so little is divided; as pieces come in more pays - the settling Andrew described, with no number set. (Research: project doc claude/concepts_use_concepts_plan_2026_11_27.md.

- **Used by:** lab/divide.py, lab/divide_run.py, tests.
- **Uses:** stdlib math.
- **User intention:** "there should be some math we can fall all of this back to and get a defined way to do all of this best."

### `projects/pop_growth_lab/lab/dial_run.py` (87 lines)

WHERE ONE NODE STOPS BEING ENOUGH, AND THE LEAST THAT IS. For each dial, at each turn from a single line to the harder thing, every shape is made and taught whole, each seed. Then, for each turn: what one node gets right, what the best shape gets, and the least shape that does as well as the best (within the spread the seeds show). The first turn at which one node is no longer among those is where more than one node is first needed, and the least shape there is the target every path from one node is judged against. Written to results/dials.jsonl; said as it goes; a table for each dial. User intention (Andrew, 2026-11-27 14:21 and 14:42).

- **Used by:** by hand: python -m pop_growth_lab.lab.dial_run <seconds> <seeds>; tests.
- **Uses:** lab/dials.py (DIALS, at), lab/shapes.py (SHAPES, made); stdlib json, sys, time, pathlib.

### `projects/pop_growth_lab/lab/dials.py` (62 lines)

A RUNG THAT CAN BE TURNED. Between a task one node can do and one it cannot there is a point where it stops being enough. A dial is a task with one number, its turn, from 0 to 1: at 0 it is a single line (one node's work), at 1 it is the harder thing, and in between it is partly each - so the lab can find the turn at which more than one node is first needed. corner_opens  - a second line comes in from far away: at 0 it cuts nothing off, at 1 it makes a full corner. lines_cross   - a growing share of the rows follow the crossed rule (XOR) and the rest the single line.

- **Used by:** lab/dial_run.py, tests.
- **Uses:** lab/tasks.py (Task); torch.
- **User intention:** "look how complex a thing needs to be to require more than a single node and start from there"; 14:42: "then lets get it done".

### `projects/pop_growth_lab/lab/divide.py` (187 lines)

A HIDDEN CONCEPT DIVIDED OUT OF A CONCEPT. When a concept learns something new inside, a node takes up a job (lab/study.py: a big step in bits with the load moving onto a node). That job may be a lower concept other concepts could use. Here it is divided out: taught_watched - a concept taught from one node with its own growth, read all the way; taker          - the node that took up the load at the biggest step (its share of the answer rose most); NodeSays       - what that node says, as a concept of its own: "is" where the node's output is above nought, on the same pieces by the same road.

- **Used by:** lab/divide_run.py, tests.
- **Uses:** lab/modalities.py (ConceptRung), lab/concept_world.py (WORLD, Learned, Plugged), lab/eye_path.py (concept_network), lab/study.py (watched, steps_of), lab/shapes.py (build), lab/measure.py (unseen), lab/cost.py (weights_in_use, work); behemoth_eye/pairs/node_reading.py (node_outputs, active); torch, math.
- **User intention:** "The eye will treat that as a reason to remake the concept and devide it out into a hidden concept pair"; 20:23: "It becomes something that can be tried everywhere, and is treated like the ones in the eye."

### `projects/pop_growth_lab/lab/divide_run.py` (153 lines)

DIVIDE A HIDDEN CONCEPT OUT, PUT IT BACK IN THE EYE'S WAY, AND TRY IT EVERYWHERE. For each seed: 1. every concept of the world is taught alone, watched; 2. for each concept that truly has parts: the node that took up the load at its biggest step is found; what that node says is taught to an Eye hidden concept pair (reading the piece alone); it is said which known concept the hidden one matches on pieces never shown (was a real part found?); 3. the parent is taught again with the hidden concept plugged in as the Eye's tags do, and the two are set side by side by description length (the parent alone; the parent with the part, the part's weights counted once) and by right, weights and work; 4. the hidden concept is offered to every other concept of the world the same way; where it lowers that concept's description length it is counted as used there.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.divide_run <seconds> <seeds>).
- **Uses:** lab/divide.py (taught_watched, taker, NodeSays, which_of), lab/concept_world.py (WORLD, levels, concept, Learned, Plugged), lab/plug_run.py (taught), lab/description.py, lab/cost.py (Cost, beats), lab/tasks.py (Task); stdlib json, math, sys, time, pathlib.
- **User intention:** "it can separated out lower concepts that can be used in other places ... define out what substructures make said texture. Then we can try those substructures in other places."; 20:23: "tried everywhere, and is treated like the ones in the eye."

### `projects/pop_growth_lab/lab/eye_census.py` (269 lines)

IS THE EYE READY FOR WHAT THE LAB BUILT? A read-only count of the live Eye's kept pairs, and a dry run of the lab's merge rule on them. Nothing in the Eye is changed or written. THE COUNT: every kept pair by kind (concept, hidden, synthetic, action, ...): how many, how many have grown past one node, how many hold rows to be measured on, their nodes and weights. THE DRY RUN: every two concept-kind pairs that hold rows of the same shape are weighed for merging by description length (lab/merge.py's rule, here with each pair's own count of rows): apart, each pays for its weights and its answers; merged, one pair's weights are paid once and it answers the other's rows too, straight or turned over.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.eye_census [state folder] [most]); tests.
- **Uses:** lab/description.py (model_bits, data_bits), lab/merge.py (said), lab/cost.py (weights_in_use); behemoth_eye (held_small/door.py read_beside, pairs/pop_pair.py PopPair, pairs/targets.py soft_loss) - the Eye's kept pairs are READ ONLY; torch; stdlib collections, copy, json, math, sys, time, pathlib.
- **User intention:** "Let's do something about all this and get the eye ready"; 20:11: "Once we get it all in place and working right in the lab we can port everything from there into the warp and convert the rest of the eye."

### `projects/pop_growth_lab/lab/eye_path.py` (73 lines)

THE LAB'S NETWORKS ARE THE EYE'S. In the Eye a network belongs to a CONCEPT, never to a modality: a piece of any modality is taken by its head, looked at, and read by its side's adapter into the one shared space; a concept's pair - two pop networks, "is" and "is not" - reads that place with the tags on it. This file is that same road, by the Eye's own code, for the lab: place(modality, data)  - the piece taken by the Eye's own head, its first looks read through the Eye's own adapters (ConceptCycle.read_looks), the looks' places averaged, and room for the tags (none on a fresh piece) - the row a concept pair reads; concept_network(name)  - the pair made exactly as eye/concepts.py makes one; the lab works on its "is" network, as it does on the Eye's kept pairs.

- **Used by:** lab/modalities.py (ConceptRung), tests.
- **Uses:** behemoth_eye/eye - heads/registry.py (Heads), heads/readers.py (ArrayReader), heads/shapes.py (Shape), heads/metadata.py (Metadata), adapters.py (Adapters), concept_cycle.py (sides_of, first_looks, ConceptCycle.read_looks), concepts.py (IS, IS_NOT, CONCEPT_INPUT), space.py (SPACE_WIDTH); behemoth_eye/pairs/pop_pair.py (PopPair), fronts.py (VECTOR); torch, numpy.
- **User intention:** "The test and the eye should be using the same networks. They should not be separated by modality only concept."

### `projects/pop_growth_lab/lab/eye_rungs.py` (63 lines)

RUNGS MADE OF THE EYE'S OWN ROWS. The ladder's rungs are made up from two numbers; what is found on them has to hold on what the Eye really learns. Here one of the Eye's kept pairs gives its own held-back rows as a task, and a dial cuts it down: at turn t only the rows of the first share t of its answers are kept (the answers with the most rows first; never fewer than two answers). At a low turn one node may do; turned up, it stops being enough - the same question as the made-up dials, on real rows. Half the rows are taught, the other half never shown and used as the measure. The pair's file is only read.

- **Used by:** lab/dials.py (at: a dial named "eye:<rank>"), tests.
- **Uses:** lab/real.py (biggest_pairs); behemoth_eye (the pair's saved form, READ ONLY); torch; stdlib.
- **User intention:** "make a plan to get it all in then start to do so" - number 5.

### `projects/pop_growth_lab/lab/forms.py` (98 lines)

A CONCEPT THAT COMES IN SEVERAL FORMS, MET IN A MISLEADING ORDER. The concept is "any of its forms"; each form is a region of the same two hidden numbers, with a name a person would use for it: corner     - both numbers high (a quarter of all pieces); low_band   - the first number near the middle, the second low (a quarter); far_corner - both numbers well low (one piece in sixteen: the rare form). `meet` says which forms have been met so far. Pieces of a form not yet met are WITHHELD from the teaching - not shown at all, as data not yet seen is (they are not called "is not"). The pieces never shown always hold every form: the measure is the whole true concept, so it shows what a small early sample misses.

- **Used by:** lab/subgroups.py, lab/forms_run.py, tests.
- **Uses:** lab/modalities.py (ConceptRung), lab/tasks.py (Task), lab/concept_world.py (WIDTH), lab/merge.py (said, UPPER_QUARTER); torch.
- **User intention:** "There are a lot of real world things that look different in small groups but change and it becomes clear that the usual form is different and there are times when there will be several subgroups and we just see one."

### `projects/pop_growth_lab/lab/forms_run.py` (257 lines)

RECOVERY FROM ONE FORM TO ANOTHER, AND SUBGROUPS AS THE DATA COMES IN. A concept of three named forms (lab/forms.py) is met in a misleading order, one pair carried all the way: "one then the rest" - the usual form first, then the second, then the rare one; "rare first"        - the rare form first, then the usual ones. All the way it is read on the WHOLE true concept (pieces never shown, every form): how right in all and on each form apart, its nodes and weights. Every stretch ends when the pair rests on what it has met (lab/rest.py); its share of the time is only a cap. Beside it two fresh pairs given every form from the start: one with the cap of one stretch ("fresh, same time on all"), one with the cap of them all.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.forms_run <seconds> <seeds>).
- **Uses:** lab/forms.py (FORMS, Forms, right_by_form), lab/carry.py (Carried), lab/subgroups.py (reads, ladder, own, eye_wide, at_least_human, Subgroups, GroupSays, PRICES), lab/concept_world.py (Learned, Plugged), lab/plug_run.py (taught), lab/description.py, lab/modalities.py (MODALITIES); torch; stdlib json, math, sys, time, pathlib.
- **User intention:** "test if the pairs can recover from one form to another ... use hidden networks to define out subgroups that we adapt to data we can find. This will cause the space to be in a constant state of flux as data comes in. In time it will lessen".

### `projects/pop_growth_lab/lab/grow.py` (75 lines)

ONE NODE GROWN A WAY'S WAY, THROUGH THE NETWORK'S OWN DOOR. The steps are pop_net's own (_grow_where_it_helps): the edit is asked of the network's guard, applied (or the network rebuilt bigger when the edit needs it), the new node's optimizer memory cleared - and then, where pop_net would start the node its one way, the way under test starts it.

- **Used by:** lab/run.py, tests.
- **Uses:** behemoth_eye/pairs/pop_net.py (the network's own guard, edit and rebuild), pairs/pop_source.py (reset_for_edits); adaptive_layers.automation (ControllerContext), adaptive_layers.model (_parse_node_id).
- **User intention:** every idea tried on the real network, the real way.

### `projects/pop_growth_lab/lab/judge.py` (36 lines)

THE FAIR MEASURE FOR CHANGES OF STRUCTURE: AS RIGHT, FOR FEWER WEIGHTS. A change of structure (two concepts merged into one pair; a part divided out and plugged back; subgroups plugged in) is kept when 1. on pieces never shown it is AS RIGHT as what it replaces - not lower by more than that reading's own noise, sqrt(p(1-p)/n) (the Eye's keep-if-better rule); and 2. it uses FEWER WEIGHTS in all, a shared part counted once. WHY NOT BITS (seen 2026-11-28 in the census, the divide run and the merge run): description length charged half the bits it takes to count the pieces for every weight - 5 bits at 1,024 pieces - while a pair has thousands of weights (its input is 512 wide) and all its answers cost about a thousand bits at most. So fewer weights won whatever the answers said: two different concepts were merged, and nearly every pair of the live Eye "should" have been.

- **Used by:** lab/merge.py, lab/divide_run.py, lab/forms_run.py, lab/eye_census.py; tests.
- **Uses:** behemoth_eye/eye/keep_if_better.py (share_noise).
- **User intention:** "a continuing better and more accurate score with less resources"; 2026-11-28 11:35: nothing is to wait on him - the measure is the builder's to set right.

### `projects/pop_growth_lab/lab/ladder_run.py` (148 lines)

WHERE ONE NODE STOPS BEING ENOUGH, AND THE SHORTEST WAY ON FROM THERE. The tasks are a ladder, each asking a little more than the one before. On every rung: 1. a real pop network held at its one node is taught until it stops getting better - what a single node can do there (its share right on rows never shown); 2. from that very network every rule is run for the same teaching - what it reaches and with how many nodes. The first rung where one node falls short of what a grown network reaches is where more than one node is needed. On each rung past it, the best rule is the one that gets the most right with the fewest nodes; the fewest nodes any rule needed to do as well as the best is the least found so far for that rung. Written to results/ladder.jsonl; said as it goes; two tables at the end.

- **Used by:** by hand: python -m pop_growth_lab.lab.ladder_run <seconds> <seeds>; tests.
- **Uses:** lab/tasks.py (LADDER), lab/stuck.py (Stuck - a network held at one node), lab/measure.py (unseen), lab/long_run.py (long), lab/rules (every_rule); stdlib json, sys, time, pathlib.
- **User intention:** "bigger models can do better than a single node and the better they are designed for the task the better they do. What we need to do is find the best path that we can get go from one node to the least amount needed ... look how complex a thing needs to be to require more than a single node and start from there."

### `projects/pop_growth_lab/lab/long_run.py` (115 lines)

EVERY RULE OVER A LONG STRETCH, FROM THE SAME KEPT PAIR. Each rule gets a copy of the same pair of the Eye, is taught the same batches of the pair's own rows, and has its turn after every stretch. Written down for each (results/rules.jsonl) and said as it goes: the loss and share right on the rows held out, before and at the end; how many nodes it ended with, how many it grew and removed; and the loss times the nodes (a smaller network that does as well is the better one). A table at the end, best loss on unseen rows first.

- **Used by:** by hand: python -m pop_growth_lab.lab.long_run <seconds> <how many pairs> <state>; tests.
- **Uses:** lab/real.py (RealStuck, biggest_pairs), lab/measure.py (unseen), lab/stuck.py (ROWS, batch_seed), lab/rules (every_rule); stdlib json, sys, time, pathlib.
- **User intention:** "all of it"; 2026-10-01: "it should prefer when smaller models do better".

### `projects/pop_growth_lab/lab/master_over_pairs.py` (138 lines)

EVERY ACTIVATED PAIR FEEDS THE MASTER. Each concept has a pair in each modality and a raw pair above them (stacked.py). Here one set of instances is met by every concept at once - the same two numbers shown in every modality, each concept's rule saying whether it is there. For each instance and each set of modalities there, the master reads what EVERY pair said: each concept's modality pairs (nought for a modality not there) and its raw pair, and which modalities were there. It answers every concept at once, "is" or "is not" for each - so a concept can be read with the help of every other concept's pairs (corner from a_high's and b_high's). It is taught on the taught instances until its loss stops falling, and read on instances never shown, beside each concept's own raw pair.

- **Used by:** lab/stacked_run.py (main - after every concept of a seed is taught); tests/test_the_master_reads_every_activated_pair.py.
- **Uses:** lab/stacked.py (NAMES, own_row, strength, raw_inputs, every_set, RawPair), lab/concept_world.py (WORLD, WIDTH - every concept's rule on the same numbers), lab/modalities.py (MODALITIES); torch, numpy.
- **User intention:** "We also need all activated network pairs feed into the master as well as what ever else it feeds into". (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.2).

### `projects/pop_growth_lab/lab/measure.py` (69 lines)

WHAT A WAY IS MEASURED BY. On batches the network never saw (the same for every way): the loss and how many it gets right. Taken just before the node, just after it is born (did the answer change), and after each stretch of teaching on the same batches for every way. And how much of the answer the new node carries at the end: its part of what the answer's last layer hears, among all nodes.

- **Used by:** lab/run.py, tests.
- **Uses:** lab/stuck.py (ROWS, batch_seed), behemoth_eye/pairs/node_reading.py (node_outputs, active), pairs/targets.py (soft_loss); torch.
- **User intention:** "test as many ideas as we can" - by one measure, the same for all.

### `projects/pop_growth_lab/lab/merge.py` (164 lines)

TWO CONCEPTS BECOME ONE PAIR WHEN ONE PAIR SAYS BOTH FOR FEWER BITS - AND BOTH NAMES STAY. THE WORLD FOR IT: the lowest concepts of the lab's world, and beside them concepts known to be the same thing under another name (a_up is a_high), the opposite of one (a_low is not a_high), and one that is only near one (a_well_up: a above its upper quarter) - so what is merged can be checked against the truth. Two concepts that use them (up_corner, low_corner) show whether a merged name still works plugged in. THE RULE (lab/judge.py - as right, for fewer weights): one pair may carry another concept when, on that concept's own labels for pieces never shown, it is as right as the concept's own pair - straight, or turned over where the other is its opposite (the pair already has an "is" and an "is not" side) - not lower by more than that reading's noise. Then the other pair's weights are saved.

- **Used by:** lab/merge_run.py, tests.
- **Uses:** lab/concept_world.py (WORLD, WIDTH, Learned), lab/modalities.py (ConceptRung), lab/tasks.py (Task), lab/description.py (model_bits, data_bits); behemoth_eye/pairs/targets.py (soft_loss); torch, math.
- **User intention:** "should try to merge concepts when possible, but keep a level of separation down to the concept level."

### `projects/pop_growth_lab/lab/merge_run.py` (108 lines)

ARE CONCEPTS THAT ARE THE SAME THING MERGED, THE OTHERS LEFT APART, AND DO THE NAMES STILL WORK? Each seed: 1. every lowest concept is taught alone (some are truly the same, the opposite, or only near - merge.py); 2. every two are weighed for merging by description length; the ones that save bits are merged; 3. each concept that uses a lower one is taught twice: with every part's OWN pair plugged in, and with the parts as they stand after merging (a merged-away name answered by its carrying pair). Said and written (results/merge.jsonl); a table at the end (results/MERGE.md): every two with the truth beside the decision; the weights of the lowest concepts before and after; the users both ways.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.merge_run <seconds> <seeds>).
- **Uses:** lab/merge.py (LOWEST, USERS, concept, rung_of, proposal, merged, under), lab/concept_world.py (Learned, Plugged), lab/plug_run.py (taught), lab/description.py (model_bits); stdlib itertools, json, math, sys, time, pathlib.
- **User intention:** "should try to merge concepts when possible, but keep a level of separation down to the concept level."

### `projects/pop_growth_lab/lab/mine.py` (413 lines)

THE LAB AS A MINE: ADAPTIVE, WITH MATHEMATICAL LIMITS. One changed configuration of a concept pair's network at a time is read against the current best; the best moves when one is shown better; the mine stops where its measure can show nothing more, and takes up again when there is more data. Nothing in it is a set size: THE PANEL IS WHATEVER DATA THERE IS. Every pair the Eye keeps that holds rows of both answers sits on the panel (read only; half its rows taught, half never shown), beside made-up rungs whose truth is known. The seats with the most rows are read first - they have the least noise, so they say the most. A new dataset brings new seats by itself; a pair that gains rows becomes a new seat (its name with its row count).

- **Used by:** the lab chain (python -m pop_growth_lab.lab.mine <seconds> [cap seconds]); lab/mine_watch.py; tests.
- **Uses:** lab/best.py (read, put: the lab's current best), lab/settings.py (all_settings, born_config, _changed, _scaled, NOT_THE_NETWORKS, OTHER_WORDS), lab/shapes.py (build), lab/measure.py (unseen), lab/cost.py (weights_in_use), lab/rest.py (teach_to_rest), lab/stuck.py (ROWS), lab/path_run.py (task_named), lab/real.py (RealStuck); behemoth_eye/eye/keep_if_better.py (share_noise); stdlib json, sys, time, pathlib.
- **User intention:** "make this lab a continued space to mine for better configurations the future continuous improvement." 23:25: "build in mathematical limits to the mine and have that as a stopping point." 23:41: "the math limit to reevaluate when datasets or more data is found". 23:46: "It needs to be adaptive".

### `projects/pop_growth_lab/lab/mine_watch.py` (75 lines)

THE MINE'S LIMIT IS WORKED OUT AGAIN WHEN NEW DATA IS FOUND. When the mine reaches its limit it stops mining and leaves this watch in the chain's list. The watch works the limit out again from the mine's lines and the panel as it now stands (every Eye pair that holds rows of both answers; a pair with more rows is a new seat). When there is something not yet read, the limit no longer stands: it writes the mine's line back and ends. IT GIVES WAY: if another line is waiting in the list, the watch writes itself in again after it and ends, so nothing waits behind it. IT COSTS A THOUSANDTH: between looks it rests a thousand times as long as the look took, so however slow or fast a look is, the watch uses a thousandth of what the mine would. No set wait.

- **Used by:** the lab chain (a line the mine leaves when it is at its limit: python -m pop_growth_lab.lab.mine_watch <seconds> <share seconds>); tests.
- **Uses:** lab/mine.py (panel, Standing, lines, goes_on, RESULTS, STEPS, STATE), lab/best.py (read); stdlib sys, time, pathlib.
- **User intention:** "We need the math limit to reevaluate when datasets or more data is found".

### `projects/pop_growth_lab/lab/mix_run.py` (97 lines)

A CONCEPT MET IN DIFFERENT AMOUNTS AND COMBINATIONS OF MODALITIES. The same concept is taught - one node, the network's own growth, the same time - under every mix of this kind: even            - all four alike; only <one>      - one modality alone (four mixes); <one> + <other> - two alike, the other two never (six); mostly <one>    - one far more than the others, which are still met a little (four). Each is then measured on pieces never shown, spread evenly over ALL four modalities: how right over all, and for each modality apart - so it shows what a concept taught in some modalities does in the ones it met little or never, and what each mix costs in weights and work. Said and written (results/mix.jsonl); a table at the end (results/MIX.md).

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.mix_run <seconds> <seeds> [concepts]).
- **Uses:** lab/concept_world.py (concept), lab/modalities.py (MODALITIES, right_by_modality), lab/plug_run.py (taught); stdlib itertools, json, sys, time, pathlib.
- **User intention:** "we need to account for concepts being in different amounts and combinations of modalities."

### `projects/pop_growth_lab/lab/modalities.py` (186 lines)

EVERY RUNG AS A CONCEPT, SEEN IN EVERY MODALITY BY ONE NETWORK. A rung's rule on two numbers is the concept. Each row's two numbers are made into a real piece - of text, a picture, a sound or a 3-D volume, turn and turn about within the same batch - and that piece goes down the Eye's own road (its head, its looks, its adapter) into the shared space. ONE network, the Eye's concept pair, is taught "is" / "is not" from all of them together; there is no network for a modality. text    - "<word for the first> <word for the second>" as UTF-8 bytes (the text head's form); picture - 3 x side x side, a soft spot whose place is the two numbers (the picture head's form); sound   - a wave's samples; pitch and loudness are the two numbers, its start drawn for each row; volume  - one channel, three axes, a soft ball; across and up are the two numbers, its depth drawn.

- **Used by:** lab/dials.py (at), lab/path_run.py (task_named), lab/ladder_run.py (the ladder as concepts), lab/stuck.py and lab/shapes.py (a task's own network), tests.
- **Uses:** lab/tasks.py (the rungs), lab/eye_path.py (the Eye's road and its concept pair); torch, numpy.
- **User intention:** "we need at least text images and audio and 3d"; 17:02: "The test and the eye should be using the same networks. They should not be separated by modality only concept."

### `projects/pop_growth_lab/lab/moves.py` (355 lines)

THE MOVES A PATH IS MADE OF. A path from one node to the least a task needs is a row of moves, each one change to a taught network, with teaching between.

- **Used by:** lab/paths.py, lab/path_on_eye.py, tests.
- **Uses:** lab/grow.py (grow), lab/ways (every_way), lab/rules/base.py (shares, silence_cost, take_out), behemoth_eye/pairs/node_reading.py (active); torch.
- **User intention:** "find the best path ... This could take a lot of paths"; 15:01: "build it all now".

### `projects/pop_growth_lab/lab/path_on_eye.py` (76 lines)

A PATH WALKED ON THE EYE'S OWN PAIRS. The lab's tasks are made up; before a path is put into the Eye it has to help on the Eye's own rows. Each kept pair (read only) is taught its own held-back rows twice from the same saved network: once walking the path's moves with a stretch of teaching after each, once with the same teaching and no moves. Written to results/path_on_eye.jsonl and said: what each gets right on the rows held out, and how many pairs the path did better, the same and worse on.

- **Used by:** lab/path_run.py (after the search), by hand, tests.
- **Uses:** lab/real.py (RealStuck, biggest_pairs), lab/moves.py (every_move), lab/paths.py (hold, teach), lab/measure.py (unseen); stdlib json, time, pathlib.
- **User intention:** "once it is done we can have it change all of the eye networks to that form" - only after it is shown here.

### `projects/pop_growth_lab/lab/path_run.py` (213 lines)

THE BEST PATH FROM ONE NODE TO THE LEAST THE TASK NEEDS. For a task one node cannot do, each seed: 1. THE TARGET: every shape is made and taught whole; the least shape that does as well as the best is the least the task needs, and what it gets right is the mark to reach. 2. THE START: a real pop network held at one node, taught until it stops getting better. 3. THE SEARCH: paths of moves from that network (lab/paths.py), the best few kept at each step. Said and written (results/paths.jsonl): the target, the start, the best paths - each move with the right answers and nodes after it - and how the best path stands to the target: as right? as few nodes? Then, when a state folder is given, the best path of each seed is walked on the Eye's own kept pairs beside the same teaching with no moves (lab/path_on_eye.py).

- **Used by:** by hand: python -m pop_growth_lab.lab.path_run <seconds> <seeds> [task] [state for the Eye's pairs]; tests.
- **Uses:** lab/tasks.py (LADDER), lab/dials.py (at), lab/shapes.py (SHAPES, made), lab/stuck.py (Stuck), lab/measure.py (unseen), lab/paths.py (State, search, hold), lab/path_on_eye.py; stdlib json, sys, time, pathlib.

### `projects/pop_growth_lab/lab/paths.py` (225 lines)

PATHS FROM ONE NODE, SEARCHED AS ROWS OF MOVES. A state is a taught network kept whole (with its probe's batches), the moves that led to it, and what it gets right on rows never shown with how many nodes. From a state every move is tried on a copy - the move, then a stretch of teaching, then the measure. The best few states are kept at each step (the others are the back-ups: a good first move that leads nowhere is dropped when a rival's second move does better), and the search goes on from them, step after step. Better is more right; when two are as good as each other (within `same`), the one with fewer nodes. Every state reached is written down as its path: each move, and the right answers and nodes after it.

- **Used by:** lab/path_run.py, lab/path_on_eye.py, tests.
- **Uses:** lab/moves.py (every_move), lab/measure.py (unseen), lab/stuck.py (ROWS, batch_seed), behemoth_eye/pairs/pop_net.py (PopNet.restore); stdlib copy.
- **User intention:** "find the best path that we can get go from one node to the least amount needed. This could take a lot of paths."

### `projects/pop_growth_lab/lab/plug_run.py` (113 lines)

DOES A CONCEPT DO BETTER FOR LESS WHEN IT USES LOWER CONCEPTS? For each seed the world is taught from the bottom up, every concept from one node with the network's own growth, for the same time: alone   - the concept reads only the piece; plugged - the concept also reads, as tags, the lower concepts it is truly made of (taught first, plugged themselves where they have parts). Each is measured on pieces never shown: how right, the weights it uses, the work it took. Said and written (results/plug.jsonl). The table sets alone beside plugged for every concept that has parts, says which is ahead (more right, no more weights, no more work - lab/cost.py), and gives the whole world's weights both ways: every concept alone, against the plugged ones with each lower concept counted once.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.plug_run <seconds> <seeds>).
- **Uses:** lab/concept_world.py (WORLD, levels, concept, plugged, Learned), lab/shapes.py (build), lab/measure.py (unseen), lab/cost.py (weights_in_use, work, Cost, beats), lab/stuck.py (ROWS, batch_seed); stdlib json, sys, time, pathlib.
- **User intention:** "The point is to have concepts use other concepts in order to work to take load off of their concept pair."

### `projects/pop_growth_lab/lab/real.py` (91 lines)

THE EYE'S OWN KEPT PAIRS AS THE NETWORKS THE IDEAS START FROM. The made-up tasks gave networks of one or two nodes, where a node on the next level has nothing to combine and every idea came out the same. Here a kept concept pair is read from the Eye's book (never written), and its own network - with the nodes it grew in the Eye - is the start. Its lessons are its own held-back examples: every other one is taught, the rest are never shown and are the measure. Which pairs: the ones with the most nodes (read from the Eye's own notes of each pair's size), so there is a level worth building on.

- **Used by:** lab/run.py (the run on the Eye's own pairs), tests.
- **Uses:** behemoth_eye/eye/held_small/door.py (read_beside - a kept pair read from the Eye's book, read only), behemoth_eye/pairs/pop_pair.py (PopPair.restore), pairs/targets.py (soft_loss); torch; stdlib copy, json, pathlib.
- **User intention:** "all of it" - the lab on the Eye's real networks first.

### `projects/pop_growth_lab/lab/refine.py` (119 lines)

THE LAB AS A WAY TO REFINE ONE OF THE EYE'S CONCEPT PAIRS. A kept pair is read (never written) and its own held rows are split: half to teach on, half never shown and used as the measure. Then, on copies: as it is              - the pair's own network, measured; taught on             - a copy taught on for the time given, left to its own growth and removals; fresh from one node   - a new network of the Eye's kind taught from one node for the same time; fresh, the lab's best - the same, born with the lab's current best settings (lab/best.py), when there are any.

- **Used by:** lab/refine_run.py, tests.
- **Uses:** lab/real.py (RealStuck: one of the Eye's kept pairs, READ ONLY, as a lab task), lab/shapes.py (build), lab/measure.py (unseen), lab/cost.py (weights_in_use), lab/stuck.py (ROWS, batch_seed), lab/best.py (the lab's current best settings), lab/relate.py (one_answer); behemoth_eye/eye/keep_if_better.py (share_noise); stdlib time.
- **User intention:** "We need to have the internals of the eyes concept pairs update with the current best from the lab and have the lab as a way to refine concept pairs."

### `projects/pop_growth_lab/lab/refine_run.py` (105 lines)

THE EYE'S BIGGEST KEPT PAIRS, EACH REFINED IN THE LAB. The pairs with the most nodes that hold rows of both answers are taken, most nodes first, up to `most`; the time is shared evenly over them and over the ways each is tried (lab/refine.py). For every pair it is said what each way came to against the pair as it is. Where a way is better, the refined network's kept form is written to results/refined/<stem>.pt - a PROPOSAL in the lab's own folder. The Eye's book is only read. Lines go to results/refine.jsonl, the table to results/REFINE.md.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.refine_run <seconds> <most> [state folder|-] [deliver]).
- **Uses:** lab/refine.py (Refined), lab/real.py (biggest_pairs, RealStuck), lab/best.py (config, read); torch; stdlib json, sys, time, pathlib.
- **User intention:** "have the lab as a way to refine concept pairs."

### `projects/pop_growth_lab/lab/relate.py` (97 lines)

WHAT IS BETTER TO RELATE A REFINED PAIR TO. "Better" needs something to be better than. For every pair the lab refined, three things it could be related to are set side by side, all on the same rows never shown: one answer  - the share right from always saying the commoner answer (knowing nothing); as it is    - the pair's own kept network; fresh       - a new network taught from one node for the same time. For each it is said how often it is the strongest (the hardest to beat), how often it is not even above "one answer" by more than its noise (then it is no yardstick: beating it shows nothing), and how big the refined pair's gain looks against it. The better thing to relate to is the one that is strongest most often and sound most often; and for any one pair, the strongest of the three - a gain that only beats a weak one is not a gain. Written to results/RELATE.md.

- **Used by:** the lab chain (python -m pop_growth_lab.lab.relate [state folder]); tests.
- **Uses:** lab/refine_run.py (RESULTS: the refined pairs' lines), lab/real.py (RealStuck, read only); behemoth_eye/eye/keep_if_better.py (share_noise); stdlib json, sys, pathlib.
- **User intention:** "Do a measure of what is better to relate to".

### `projects/pop_growth_lab/lab/rest.py` (58 lines)

A TEACHING ENDS WHEN THE NETWORK RESTS, NOT WHEN A CLOCK SAYS. The lab's runs taught each network for a set number of seconds. Seen in the every-setting sweep (2026-11-28): settings that cannot touch these networks at all (how big a picture is, how many loaders read pictures) "moved" the share right by 0.12 to 0.25 - because the machine was busier at some hours than others, so the same seconds gave fewer batches. A set time measures the machine's load. Here a network is taught until it rests: no node came or went for two of its own stretches, and its loss over the last stretch is no better than the stretch before (the lab's own rule, lab/stuck.py). The seconds a caller gives are only a cap - the user's limit on one teaching - and what ended the teaching is said. It can also end as soon as it has spent more work than a bound (the mine: more work than the best has already lost).

- **Used by:** lab/mine.py (read), lab/plug_run.py (taught - and through it the divide, merge, forms and refine runs), lab/carry.py (at_rest: a carried network's stretch ends at rest); tests.
- **Uses:** lab/cost.py (weights_in_use, work), lab/stuck.py (ROWS, batch_seed); stdlib time.
- **User intention:** adaptive - "instead of hard limits ... the design of the program itself is the limitation needed"; 2026-11-28 12:26: "keep building".

### `projects/pop_growth_lab/lab/rules/__init__.py` (30 lines)

EVERY RULE, FOUND BY ITSELF: each class of Rule with a name in this folder; a new file is all it takes.

- **Used by:** lab/long_run.py, tests.
- **Uses:** lab/rules/base.py (Rule); stdlib importlib, pkgutil.
- **User intention:** "all of it".

### `projects/pop_growth_lab/lab/rules/base.py` (147 lines)

WHAT A RULE IS: a way of running a network over a long stretch of teaching - when it grows a node, how, and when it takes one out. The first bench tries one node; this one tries a rule. After every stretch of batches the rule has its turn (`turn`) and may grow or remove, always through the network's own guard and edits. Helpers here: the loss on the probe, each node's share of the answer, what silencing a node costs, how hard the loss pulls on the nodes it has against a new one, and one node taken out.

- **Used by:** every rule in lab/rules/, lab/long_run.py, tests.
- **Uses:** lab/grow.py (grow), lab/ways/born_reading_and_heard.py (probe_loss), behemoth_eye/pairs/importance.py (removal), pairs/pop_source.py (reset_for_edits), pairs/node_reading.py (active, node_outputs), pairs/revive.py (active_count); adaptive_layers.automation (ControllerContext); torch.
- **User intention:** "all of it"; 13:45: "then keep building".

### `projects/pop_growth_lab/lab/rules/the_rules.py` (148 lines)

THE RULES TRIED OVER TIME. nothing_changed            - taught; no node grown (the network's own pruning still runs). taught_only                - taught, and the network's own pruning held too: truly nothing changed. the_eyes_own               - the network left to its own controller: what the Eye does today. grow_when_stalled_as_now   - a node the Eye's way when the probe's loss stops falling. grow_when_stalled_heard    - the same moment, the node born reading and heard. grow_when_pull_is_stronger - a node (heard) when the loss pulls harder on a new node than on any it has. grow_and_drop_least_share  - grow when stalled (heard), and each turn take out the node with the least share of the answer, if the network's guard lets it go. grow_and_drop_by_silence   - grow when stalled (heard), and each turn take out the node whose silencing costs the probe least.

- **Used by:** lab/rules/__init__ (found by itself), lab/long_run.py.
- **Uses:** lab/rules/base.py, lab/ways (as_now, born_reading_and_heard).
- **User intention:** "all of it" (when to grow, when to take one out, grow and prune as a pair).

### `projects/pop_growth_lab/lab/run.py` (162 lines)

EVERY WAY ON EVERY TASK, FROM THE SAME STUCK NETWORK. For each task and seed a real network is taught until stuck; each way grows one node on a copy of it and the copy is taught on; one line is written for each (results/results.jsonl) and said as it goes. At the end a table: for each way, over every task and seed, how much the loss on unseen batches changed at birth, how much lower it was after the same teaching, and what share of the answer the node carries. The time given is shared out evenly: a part for each stuck network, the rest for the ways.

- **Used by:** by hand: python -m pop_growth_lab.lab.run [seconds] [seeds]; tests.
- **Uses:** lab/tasks.py, lab/stuck.py, lab/grow.py, lab/measure.py, lab/ways (every_way); stdlib json, sys, time, pathlib.
- **User intention:** "a project where we can test as many ideas as we can and then once it is done we can have it change all of the eye networks to that form."

### `projects/pop_growth_lab/lab/settings.py` (123 lines)

EVERY SETTING THE NETWORK HAS, FOUND BY ITSELF. A pop network is born from one config (pairs/pop_config.toml, read into nested parts: data, model, train, adaptive, graph, grouping, signals, growth_penalty, automation, factor_adaptation). Nothing here lists those by hand: the parts and their fields are walked, so a setting added to the network tomorrow is in the study tomorrow. all_settings(config) - every field as {"part.field": value}, whatever it holds; variants(config)     - for every field, the config again with only that field changed: a number halved and doubled (a whole number never below one; a number that is nought, which has no size to halve, is turned on at a first value); a yes/no flipped; a list or table of numbers halved and doubled as a whole; a word swapped for each other word it is known to take. A word with no known other is said as not varied, with the word.

- **Used by:** lab/settings_run.py, lab/shapes.py (build with a config), tests.
- **Uses:** behemoth_eye/pairs/pop_net.py (PopNet and the config every pop network is born with), pairs/fronts.py (VECTOR); stdlib copy, dataclasses.
- **User intention:** "lets get them all in there then. I will leave it to you how it is done as long as we cover all the variables".

### `projects/pop_growth_lab/lab/settings_run.py` (130 lines)

EVERY SETTING, ONE AT A TIME. One task is taught from one node with the network left to its own growth, removals and turns - the kind in which every setting can act - and watched all the way (lab/study.py): first as it is born (the usual run, once a seed, so how far two usual runs differ is known), then again for every variant of lab/settings.py - each setting changed alone, each way it can be. Every run keeps every setting as it stood at the start and at the end, so a setting the network changed by itself shows. Written to results/settings.jsonl and said as it goes.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.settings_run <seconds> <seeds> [task]).
- **Uses:** lab/settings.py (all_settings, variants, born_config), lab/shapes.py (build), lab/study.py (watched, jumpiness, steps_of, biggest_steps), lab/path_run.py (task_named); stdlib json, sys, time, pathlib.
- **User intention:** "lets get them all in there then ... as long as we cover all the variables".

### `projects/pop_growth_lab/lab/shaped_reading.py` (56 lines)

THE READINGS FOLLOW THE SHAPE. The Eye reads what each node gives out with node_outputs, which is tanh in its code. A lab copy given another squashing shape was therefore read wrongly by everything that aims growth and removal (the pulls, the shares, the stand-in for a removed node). Here a reader is put in node_outputs' place, in this process only: for a network carrying a lab shape it reads the nodes with that shape; for every other network it calls the Eye's own reader, unchanged. No file of the Eye is touched.

- **Used by:** lab/moves.py (attach_squash), tests.
- **Uses:** behemoth_eye/pairs/node_reading.py (node_outputs - read, and stood in for inside the lab's own process only); torch; stdlib sys.
- **User intention:** "make a plan to get it all in then start to do so" - number 7.

### `projects/pop_growth_lab/lab/shapes.py` (132 lines)

A NETWORK MADE TO A SHAPE AND TAUGHT WHOLE. To know the least a task needs, networks are made with so many nodes on each level - (1,), (2,), (3,), (2, 1) ... - before any real teaching, every new node started with small random weights like a first node, a node above level 0 reading every node below. Then the whole network is taught together, held from growing or pruning, for the time given. What each shape reaches on rows never shown says how many nodes, set out how, the task truly needs: the smallest shape that does as well as the best is the least.

- **Used by:** lab/dial_run.py, tests.
- **Uses:** behemoth_eye/pairs/pop_net.py (PopNet), pairs/fronts.py (VECTOR), pairs/node_reading.py (active); lab/grow.py (grow), lab/ways/base.py (Way, incoming_row, column_of, usual_size), lab/measure.py (unseen), lab/stuck.py (ROWS, batch_seed); torch; stdlib time.
- **User intention:** "find the best path that we can get go from one node to the least amount needed"; 14:42: "then lets get it done" (the true least, by a search over made shapes).

### `projects/pop_growth_lab/lab/stacked.py` (321 lines)

A CONCEPT AS A CONCEPT IN EACH MODALITY, AND ONE RAW CONCEPT ABOVE THEM. The same thing is met in several modalities at once: an instance is one pair of numbers shown as text, a picture, a sound and a 3-D volume, and any of those may be there or not. Two ways of answering whether an instance is the concept: stacked - each modality's own concept pair says how sure it is. IT READS ONLY ITS OWN MODALITY: what that modality's head sees of the piece (its looks, rung by rung down to where every point is seen - the rows the head gives its own adapter), before anything is put into the space all modalities share - so it is as wide as that modality is, not as wide as the shared space (Andrew 2026-12-07 22:53).

- **Used by:** lab/stacked_run.py; tests/test_a_raw_concept_reads_its_modality_concepts.py.
- **Uses:** lab/modalities.py (MODALITIES, POOL, in_turn, road), lab/cost.py (weights_in_use); the Eye's own heads and looks (behemoth_eye/eye/concept_cycle.py sides_of, first_looks, line_of; ladder/looks.py children - rung by rung, BUILD_LOG 2843), its pair (behemoth_eye/pairs/pop_pair.py); torch, numpy.
- **User intention:** "We need all modalities to feed into concepts in that modality and then into a higher pair for the raw concept because I don't think their size will allow for us to have them all go into one and keep the system small." (2026-11-27 17:02 he had said the lab and the Eye should use one network a concept, not one a modality; this measures the two side by side.)

### `projects/pop_growth_lab/lab/stacked_run.py` (137 lines)

STACKED AGAINST ONE. For each concept and seed: a concept pair for each modality, taught and read ONLY on its own modality's rows - as wide as that modality, not the shared space (each from one node, to rest, the time given the cap); one network taught on every modality evenly (four times the cap - the same time in all); the raw concept's pair taught on the modality pairs' answers for instances never in the held set. Both ways read on held instances (stacked.compared). Each written as it comes (results/stacked.jsonl), a table at the end (results/STACKED.md).

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.stacked_run <seconds> <seeds> [concepts]).
- **Uses:** lab/stacked.py, lab/master_over_pairs.py (Master, Shared - BUILD_LOG 2843), lab/concept_world.py (concept), lab/plug_run.py (taught), lab/modalities.py (POOL); stdlib json, sys, time, pathlib.
- **User intention:** modality concepts feeding a higher pair for the raw concept, to keep the system small; 16:16: "We also need all activated network pairs feed into the master as well" - after each seed's concepts, a master reads every one of their pairs (master_over_pairs.py), results/MASTER.md.

### `projects/pop_growth_lab/lab/stuck.py` (77 lines)

A REAL POP NETWORK TAUGHT UNTIL IT STOPS GETTING BETTER. The network is the Eye's own (PopNet, a vector front), taught the task batch after batch, growing by itself as the Eye's networks do. It is stuck when the loss over the latest stretch of batches is no lower than over the stretch before (the stretch is as long as the probe holds batches) and no node has come or gone for two stretches. What it is then is kept once (`kept`), and `again` gives a new copy of that very network to each way.

- **Used by:** lab/run.py, tests.
- **Uses:** behemoth_eye/pairs/pop_net.py (PopNet - the Eye's own network), lab/tasks.py; stdlib copy, time.
- **User intention:** the ideas are tested on the Eye's real networks.

### `projects/pop_growth_lab/lab/study.py` (287 lines)

WHAT LEARNING LOOKS LIKE FROM INSIDE. A network is watched while it is taught: every few batches a reading is taken on rows never shown, of how well it has the task COMPRESSED and of what it is made of.

- **Used by:** lab/study_run.py, tests.
- **Uses:** behemoth_eye/pairs/node_reading.py (node_outputs, active), pairs/targets.py (soft_loss); lab/cost.py (weights_in_use), lab/shapes.py (shape_of), lab/stuck.py (ROWS, batch_seed); torch.
- **User intention:** "We also need to take into account internal things that can be changed like learning rate." "start looking for learning patterns and jumps in compression and both of their associations with formations connections and node count ... what it looks like when it is continously learning and what it looks like when a new internal concept is learned.

### `projects/pop_growth_lab/lab/study_run.py` (190 lines)

THE STUDY RUN. Each task and seed is taught in several KINDS and watched all the way (lab/study.py): one_node        - one node, held: learning with nothing to grow into; four_made       - four nodes side by side from the start, held: a fixed formation in which the inner things have to form; two_and_one     - two below and one above from the start, held: the same with a level above; the_eyes_own    - one node, left to the Eye's own growth and removals: the formation changes by itself; grow_then_tidy  - one node, the lab's rule that grows where the loss pulls and then tidies. AND EACH KIND UNDER A SETTING (Andrew 2026-11-27 18:41: "internal things that can be changed like learning rate"): usual; the teaching step halved or doubled from the start, or part way; the pull toward nought taken off; a quarter or four times the rows in a batch.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.study_run <seconds> <seeds> [tasks]).
- **Uses:** lab/study.py, lab/shapes.py (build), lab/paths.py (hold), lab/rules (every_rule), lab/path_run.py (task_named); stdlib json, sys, time, pathlib.
- **User intention:** "start looking for learning patterns and jumps in compression and both of their associations with formations connections and node count".

### `projects/pop_growth_lab/lab/subgroups.py` (225 lines)

HOW MANY SUBGROUPS A CONCEPT IS HELD IN - THE MATH IT FALLS BACK TO. WHERE: a subgroup is looked for among the concept's "is" pieces, as the concept's OWN pair reads them - the outputs of its nodes for each piece (`reads`). Pieces the pair treats alike lie close there. HOW (DP-means, Kulis & Jordan): a piece joins the nearest subgroup, unless it is further from every one than the PRICE of a subgroup - then it starts a new one. The price is the one dial; it is said as a multiple of how spread the concept's pieces are in all, so the same price means the same thing for every concept. WHICH PRICE (description length, ON PIECES THE GROUPING WAS NOT MADE FROM - held_out_bits): every other piece makes the groups and the pieces between are said by them, so a grouping that only follows its own pieces cannot win.

- **Used by:** lab/forms_run.py, tests.
- **Uses:** lab/divide.py (NodeSays); behemoth_eye/pairs/node_reading.py (active, node_outputs); torch, math.
- **User intention:** "use hidden networks to define out subgroups that we adapt to data we can find ... it will become a matter of preference how many subgroups we define each thing into. That should be defined by general static of the sample to how close each group is there should be some math we can fall all of this back to"; 20:23 (the price): "Both and split always down to at least human use."

### `projects/pop_growth_lab/lab/summary.py` (136 lines)

ONE TABLE AT THE END. Every run writes its own lines; this reads them all and says, for each task: what one node gets right, then every way (a rule, a made shape, a path) that is AHEAD - nothing is more right for the weights it uses and the work it took, with no allowance for "close" (lab/cost.py) - cheapest first, with what it gains on one node, how many runs and how far they differ, whether it was still getting more right when it stopped, and whether a fresh network of a path's size did as well. Written to results/SUMMARY.md and said. A ladder run that taught one batch a turn is a test's run and is left out.

- **Used by:** run by hand or by the lane (python -m pop_growth_lab.lab.summary); tests.
- **Uses:** the lab's results files (results/ladder.jsonl, dials.jsonl, paths.jsonl) - read only; lab/long_run.py (TURNS); stdlib.
- **User intention:** "find the best path that we can get go from one node to the least amount needed"; 15:57: the plan, number 10.

### `projects/pop_growth_lab/lab/tasks.py` (110 lines)

THE TASKS THE WAYS ARE TRIED ON. Each task makes batches (inputs, a spread over the classes) from a seed, so every way sees the very same batches. Each is a thing one node cannot do and a node on the next level can: two halves of the input that must be combined (both_halves), a class that is the middle of a line (middle), and a class set by how far from the centre a point is (rings).

- **Used by:** lab/stuck.py, lab/measure.py, lab/run.py, tests.
- **Uses:** torch.
- **User intention:** "a project where we can test as many ideas as we can".

### `projects/pop_growth_lab/lab/ways/__init__.py` (30 lines)

EVERY WAY, FOUND BY ITSELF. Each file in this folder that holds a class of Way with a name is an idea to try; putting a new file here is all it takes to add one.

- **Used by:** lab/run.py, tests.
- **Uses:** lab/ways/base.py (Way); stdlib importlib, pkgutil.
- **User intention:** "test as many ideas as we can".

### `projects/pop_growth_lab/lab/ways/as_now.py` (28 lines)

THE WAY THE EYE GROWS A NODE TODAY, the measure every idea is set against: nothing coming in, the gate open, outgoing weights along the loss's strongest pull.

- **Used by:** lab/ways/__init__ (found by itself), lab/run.py.
- **Uses:** lab/ways/base.py, behemoth_eye/pairs/useful_growth.py (start_useful, gradient_map).
- **User intention:** "could we find a better way to add a new node to the next level?"

### `projects/pop_growth_lab/lab/ways/as_now_where_it_picks.py` (29 lines)

TODAY'S WAY WITH TODAY'S OWN CHOICE OF LEVEL. Every other way in the lab adds its node on the next level; this one lets the Eye pick the level as it does now (where the loss pulls hardest), so the table also shows what the Eye would have done by itself from the same network.

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/as_now.py, behemoth_eye/pairs/useful_growth.py (best_level).
- **User intention:** "test as many ideas as we can".

### `projects/pop_growth_lab/lab/ways/base.py` (76 lines)

WHAT A WAY IS: one idea for adding a node. It says which level (level), what edit is asked of the network (proposal), and how the new node starts (start). Left as they are here, level and proposal are what the Eye does today, so an idea changes only the part it is about. `pulls` gives a way both halves of the reading the Eye already makes: how hard the loss pulls, along what on the answer's side, and along what on the side of the nodes below.

- **Used by:** every way in lab/ways/, lab/grow.py, tests.
- **Uses:** behemoth_eye/pairs/useful_growth.py (best_level, growth_at, gradient_map), node_reading.py (active); torch.
- **User intention:** "test as many ideas as we can".

### `projects/pop_growth_lab/lab/ways/best_of_a_few.py` (50 lines)

A FEW TRIED, THE BEST KEPT. The loss pulls along more than one direction. Every direction that pulls harder than the directions do on the whole is tried as the new node's wiring, each heard by its best step, and the one that leaves the probe's loss lowest is kept. If none lowers the loss the node is left silent. User intention (Andrew, 2026-11-27 00:39/00:50); Claude's idea to be tested (the candidate pool of cascade-correlation).

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/born_reading.py (wire), lab/ways/born_reading_and_heard.py (hear, probe_loss), lab/ways/base.py; torch.

### `projects/pop_growth_lab/lab/ways/born_reading.py` (64 lines)

BORN READING WHAT IS STILL WRONG. The same reading the Eye makes of the loss has two halves; today the half that says WHAT the node should read is thrown away. Here the new node's incoming weights are that half: it is wired to the nodes below that the error points at (the ones with more than the usual share - so how many it reads comes from the data), with those weights, as big as its neighbours'. Its outgoing weights start at nought, so the answer does not change at birth; the answer's last layer then learns to hear it. `which` picks the direction (0 is the strongest), so other ways can try the next ones. User intention (Andrew, 2026-11-27 00:39/00:50); the idea is Claude's, to be tested: cascade-correlation (Fahlman & Lebiere 1990) joined with the reading the Eye already makes (GradMax).

- **Used by:** lab/ways/__init__ (found by itself), lab/ways/born_reading_and_heard.py, lab/ways/best_of_a_few.py.
- **Uses:** lab/ways/base.py; behemoth_eye/pairs/node_reading.py (active); torch.

### `projects/pop_growth_lab/lab/ways/born_reading_and_heard.py` (86 lines)

BORN READING, AND HEARD AT ONCE. As born_reading, and then the answer's weights for the new node are set, not left at nought: along the loss's own pull on that one column (worked out with the node now reading), by the step that lowers the probe's loss most - found by trying the step doubled and halved until neither is better. No step is used if none lowers the loss. So the node is useful from its first step, by measure. User intention (Andrew, 2026-11-27 00:39/00:50); Claude's idea to be tested.

- **Used by:** lab/ways/__init__ (found by itself), lab/ways/best_of_a_few.py.
- **Uses:** lab/ways/born_reading.py, lab/ways/base.py; behemoth_eye/pairs/task_guard.py (_losses); torch.

### `projects/pop_growth_lab/lab/ways/gate_opens_slowly.py` (45 lines)

BROUGHT IN THROUGH THE GATE, NOT ALL AT ONCE. The node is born reading what is wrong and heard by the best step (born_reading_and_heard), but its gate starts where the network keeps a closed gate, and is opened a little each batch until it is where an open gate starts - over a stretch as long as the square root of the batches it will be taught (short, and longer when there is more teaching). So its effect comes in as a gradient and not as a jump.

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/born_reading_and_heard.py; torch.
- **User intention:** "all of it" (how it comes in); the project's own rule: smooth.

### `projects/pop_growth_lab/lab/ways/heard_again_each_batch.py` (34 lines)

THE NEW NODE GIVEN ITS OWN, LARGER STEP WHILE IT IS NEW. Born reading and heard; then, for a first stretch of the teaching (as long as the square root of the batches it will be taught), after each batch its outgoing weights are set again by the step that lowers the probe's loss most. The old nodes learn at the network's usual step; the new one is moved as far as helps, each batch, until it has caught up.

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/born_reading_and_heard.py (hear); torch.
- **User intention:** "then keep building" (a new node's own step size).

### `projects/pop_growth_lab/lab/ways/heard_where_it_pulls.py` (32 lines)

BORN READING AND HEARD, ON THE LEVEL THE LOSS PULLS HARDEST. The ladder showed why this is needed: on the band a node added on the next level, above the one node there is, changed nothing (0.734 right with one node and with three), while the Eye's own choice of level reached 0.979. A node above one node can only read that one node; what the band lacks is a second line beside it. So this way keeps the lab's best start and lets the level be measured, not fixed: beside the others when that is where the pull is, above when it is there.

- **Used by:** lab/ways/__init__ (found by itself), lab/rules/the_rules.py (GrowWhenStalledHeardWhereItPulls).
- **Uses:** lab/ways/born_reading_and_heard.py; behemoth_eye/pairs/useful_growth.py (best_level).
- **User intention:** "find the best path that we can get go from one node to the least amount needed".

### `projects/pop_growth_lab/lab/ways/level_by_what_it_reads.py` (51 lines)

THE LEVEL CHOSEN BY WHAT THE NODE COULD REALLY READ. Today a level is scored as if a new node there could read every place in the level below, in use or not. Here each level in use, and the one above the top, is scored by the loss's strongest pull over only the nodes below that are in use - what a node there could truly be wired to - and the node is grown on the best one, born reading and heard.

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/born_reading_and_heard.py; behemoth_eye/pairs/useful_growth.py (gradient_map), pairs/node_reading.py (active); torch.
- **User intention:** "then keep building" (where to grow).

### `projects/pop_growth_lab/lab/ways/nothing_added.py` (27 lines)

NO NODE AT ALL. The same network taught the same batches with nothing added. Seen in the first run on the Eye's own pairs: the loss on held-out rows fell from 3.0 to 0.28 for almost every way, and the new node carried none of the answer - the teaching did it, not the node. Every way's loss cut is read against this.

- **Used by:** lab/ways/__init__ (found by itself), lab/run.py (a way with adds = False grows nothing).
- **Uses:** lab/ways/base.py.
- **User intention:** "all of it" (better measures).

### `projects/pop_growth_lab/lab/ways/split_the_busiest.py` (60 lines)

SPLIT A NODE IN TWO, NOT ADD A BLANK ONE. The node of the top level that carries most of the answer is doing the most work. A new node is added beside it as its twin: the same incoming weights, and the outgoing weights shared half and half - so the answer does not change at all. Then the two are pushed apart a little along what the error wants read (one a step along it, the other a step against), so each can take its own job. The step is the twin's own size times the share of the pull that the strongest direction has.

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/base.py; behemoth_eye/pairs/node_reading.py (active, node_outputs); torch.
- **User intention:** "all of it" (split, not add).

### `projects/pop_growth_lab/lab/ways/wired_by_the_error.py` (63 lines)

TODAY'S START, ONLY THE WIRING CHANGED. The node starts as it does today (nothing coming in, outgoing along the strongest pull), but it is connected to the nodes below that the error points at - the ones with more than the usual share of the reading - not to the one busiest group. This shows what the wiring alone is worth.

- **Used by:** lab/ways/__init__ (found by itself).
- **Uses:** lab/ways/base.py, lab/ways/as_now.py; behemoth_eye/pairs/node_reading.py (active); torch.
- **User intention:** "all of it" (what it connects to).

## Tests

- `projects/pop_growth_lab/tests/__init__.py` - 
- `projects/pop_growth_lab/tests/conftest.py` - TESTS WRITE NOTHING INTO THE LAB'S RESULTS. Each run file writes its lines to results/; a test that runs one for a moment was leaving its few lines among the real ones.
- `projects/pop_growth_lab/tests/test_a_change_of_structure_is_kept_when_as_right_for_fewer_weights.py` - As right means not below by more than the reading's own noise - wider on fewer rows; a change pays only when it is as right AND uses fewer weights; fewer weights never make up for answers that are not as right.
- `projects/pop_growth_lab/tests/test_a_concept_is_met_in_different_mixes_of_modalities.py` - A concept's taught pieces follow the mix of modalities asked for - smoothly, not in blocks, a modality at nought never taught - while the pieces never shown are spread over every modality, so the concept is read in each one apart, also in one it never met.
- `projects/pop_growth_lab/tests/test_a_hidden_concept_is_divided_out_and_tried_elsewhere.py` - Description length counts a shared part once; the node that took up the load is found from the readings; what a node says becomes a concept of its own on the same pieces, taught to an Eye hidden concept pair that reads the piece alone; it is matched against the known concepts; and the run divides a part out, plugs it back and offers it to another concept.
- `projects/pop_growth_lab/tests/test_a_raw_concept_reads_its_modality_concepts.py` - The raw concept's pair reads only the modality concepts' answers and which modalities are there.
- `projects/pop_growth_lab/tests/test_concepts_are_merged_and_each_keeps_its_name.py` - Two concepts are merged only when one pair says both for fewer bits (straight or turned over); merges are taken biggest saving first with no chain of carriers; a merged-away name is still a concept of its own name, answered by the carrying pair, and fires where that pair says "is not" when it is the opposite; the run teaches, weighs, merges and tries the merged names plugged in.
- `projects/pop_growth_lab/tests/test_concepts_go_into_concepts_the_eyes_way.py` - The world's concepts say truly what they are made of and can be taught bottom up; a taught lower concept goes into a higher one as the Eye's tags do - its name at its strength and its loud nodes, only where it fires, in the tag half, with nothing's width changed; and the run sets alone beside plugged.
- `projects/pop_growth_lab/tests/test_every_activated_pair_feeds_the_master.py` - Verifies that every activated pair feeds the master (closes 2832.2): 1.
- `projects/pop_growth_lab/tests/test_every_rule_runs_on_a_real_network.py` - Every rule runs its turns on the Eye's own network from the same start; the rule that changes nothing ends with the nodes it began with; the line to beat and today's rule come first in the table.
- `projects/pop_growth_lab/tests/test_every_rung_in_every_modality.py` - A rung is a concept; ONE network - the Eye's concept pair, made as the Eye makes it - is taught it from text, pictures, sound and 3-D together, each piece brought down the Eye's own road (head, looks, adapter) into the shared space.
- `projects/pop_growth_lab/tests/test_every_setting_is_changed_alone.py` - Every setting the pop network is born with is found by walking its own config - none listed by hand - and each is changed alone: every one is either varied or said as left with its reason, so none is missed.
- `projects/pop_growth_lab/tests/test_every_way_grows_a_node_on_the_real_network.py` - Every way in the lab grows one node on the Eye's own network from the same kept network; the ways that say they change nothing at birth change nothing; the same seed gives the same batches.
- `projects/pop_growth_lab/tests/test_forms_arrive_and_subgroups_follow_the_data.py` - The price of a subgroup decides how many there are; description length picks the price - three clear groups are found as three, and the same groups seen in only a few pieces are not split; one Eye-wide price is the fewest bits over all; human use lowers the price until every named form has a subgroup of its own.
- `projects/pop_growth_lab/tests/test_learning_is_watched_from_inside.py` - A network is watched while it learns: each reading says how compressed the task is in it, what formation it has and what is happening inside; the steps are sized against the usual step, jumpiness tells smooth from one big step, and the biggest steps say what changed alongside them.
- `projects/pop_growth_lab/tests/test_paths_are_searched_from_one_node.py` - The moves are found by name; a state is kept whole and a move is tried on a copy (the state itself does not change); better is more right, then fewer nodes; a search from a one-node network writes each path down as its moves with what followed each; the least shape as good as the best is picked.
- `projects/pop_growth_lab/tests/test_the_dials_and_the_made_shapes.py` - A dial at 0 is the single line and changes as it is turned; a network is made to the shape asked on the Eye's own PopNet and stays that shape while taught; the table says where one node first falls short.
- `projects/pop_growth_lab/tests/test_the_eyes_kept_pairs_are_counted_and_the_merge_is_dry_run.py` - A pair's kind is read from its name; two real pairs are weighed with each one's own count of rows (same answers merge, different answers do not, an opposite merges turned over); an Eye with nothing kept gives an empty count and writes nothing into the Eye.
- `projects/pop_growth_lab/tests/test_the_lab_is_a_mine_that_goes_on.py` - A reading is compared by noise that comes from the data (rows never shown; work's own spread between seeds); a candidate is one setting changed and a smaller step changes less; the mine does one reading at a time - the best first, then candidates, a whole seed before the next; a clear loss ends a candidate; the step shrinks by square roots; the limit is where nothing is told apart, and it is worked out again when a seat has more rows or a new seat comes (only the new is read); a real reading rests by itself; the mine writes its next line, a watch at its limit; the watch puts the mine back on new data and gives way to a waiting run.
- `projects/pop_growth_lab/tests/test_the_lab_refines_a_kept_pair_and_holds_the_current_best.py` - Better means more right with less and nothing is allowed for "close"; a pair is tried every way on copies and the pair itself is left as it was; a proposal is given only when a way is better; the current best is kept in one file, empty meaning the Eye's own, and a replaced value goes into its history.
- `projects/pop_growth_lab/tests/test_the_master_reads_every_activated_pair.py` - The master reads every concept's modality pairs and raw pair (nought for a modality not there) and which modalities were there, and answers every concept at once.
- `projects/pop_growth_lab/tests/test_the_plan_of_ten.py` - The ten things planned 2026-11-27 15:57, each checked on the Eye's own network or on made-up lines: several nodes at once, grow then tidy, a node folded into all its neighbours, a fresh start at the found shape, rungs of real rows, more seeds where it is too close to call, readings that follow the shape, batches as a cost, teaching speed as a move, one table at the end.
- `projects/pop_growth_lab/tests/test_what_a_refined_pair_is_better_related_to.py` - "One answer" is the share of the commoner answer; a yardstick below it (or inside its noise) is not sound; the strongest of the three is the one a gain is counted against; the table says each.
