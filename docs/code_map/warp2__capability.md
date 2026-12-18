# `warp2/capability`

15 files of code (2,000 lines), 20 test files (1,999 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/capability/__init__.py` (17 lines)

The Eye taking on what models are trained to do: the list of tasks (tasks.py), a task's examples (examples.py), one try (trial.py), the notes on every try (notes.py), and a project opened when a task needs one (project_maker.py).

- **Used by:** Python, to make warp2/capability a package.
- **Uses:** nothing.
- **User intention:** 2026-09-24: "it should look for anything a model has been trained to do and try to get the eye to do it and take notes on how it does" — and "if it needs to make a new project it should do so."

### `warp2/capability/by_chance.py` (36 lines)

HOW OFTEN A GUESSER DOES AS WELL. A try scores the Eye on the examples it never saw - a fifth of one page, so about twenty. On twenty examples one answer is five points, and "25% against 40% for guessing" or "50% against 50%" (both read on 2026-12-03) cannot be told from luck by looking. This is the exact answer to the one question that can be asked of a single try: if something always answered at the guessing rate, how often would it get at least this many right out of this many. It is a count of chances, worked out exactly, with no bar set anywhere: the try says the number and the reader, or a later rule, judges it.

- **Used by:** warp2/capability/trial.py (every scored try), warp2/capability/tests/test_a_try_says_how_often_a_guesser_does_as_well.py.
- **Uses:** (stdlib) math.
- **User intention:** "anything we can do to make thing better" - (16:16) "keep going".

### `warp2/capability/components.py` (464 lines)

The component search. A concept is made of prerequisite concepts (a dress: fabric, stitches, buttons, a collar). When a concept's pair is bigger than the Eye's average pair (eye/grown.py), that is the sign those are missing, so: the small models are asked what the concept is made of; a part the Eye already has a concept for (a prior concept) is linked at once; the rest get pictures found by searching their names and the Eye learns them as one part ("parts: dress", one concept per part); while they are being taught the whole's own pair is held from growing; and when they are taught the whole is LINKED to them (eye/prerequisites.py) so its reads use them as company - every part, there is no limit on how many feed a concept. A concept flagged again after its parts are in is asked one level deeper (the parts of its parts).

- **Used by:** warp2/work/side/components.py (ComponentsStep — a grown concept's parts searched and taught), warp2/capability/trial.py (EyeTrial — the known parts of a task's classes taught FIRST), warp2/capability/tests/test_a_grown_concept_gets_its_parts_first.py.
- **Uses:** projects/behemoth_eye/eye/grown.py (Grown — what grew), warp2/ask/subconcepts.py (SubconceptGuesser — the small models name a concept's parts), warp2/capability/searched_set.py (SearchedSet._found — pictures found by searching a name), warp2/capability/trial.py (EyeTrial._picture — a picture file as the Eye takes it), projects/behemoth_eye/eye/grown.py (Grown), projects/behemoth_eye/eye/warp_eye.py (EyeBook); (stdlib) json, time, pathlib.
- **User intention:** "Take, for instance, the point of fashion: hats, dresses, pants, stitches, buttons, fabrics. All those things should have been in place before it started writing on those. We have to build from the bottom up." 18:57: "Let's go with number 2 [a named prerequisite link the read uses as company], but let's make the growth signal a bigger than average signal ... have it look for it then, and have its prior concepts look for it then ...

### `warp2/capability/examples.py` (170 lines)

A task's examples from one hub dataset: rows read from spread-out places in its first readable split (a split is often sorted by answer, so the first page alone can hold one answer only), and what they ask — the column that is the input (a picture or a text) and the column that is the answer (a named class). When a dataset is not shaped as input-and- answer, it says so in words instead. BUILD_LOG (2026-11-04): before reading, the hub is asked about the dataset. A renamed dataset is read under its new name (the hub sends the old name on to it); a gated one is not read, and says it needs a login; when the viewer cannot read one, its own reason is said (most "gated, private or too big" notes were renamed or code-run datasets). The hub's facts (its card) go back with the answer, so a try can make its own pictures for the classes the card names.

- **Used by:** warp2/capability/trial.py, warp2/capability/tests.
- **Uses:** warp2/chat_learning/datasets.py (HUB, VIEWER, get_json — the hub's facts about a dataset and its dataset viewer); stdlib json, random, urllib.
- **User intention:** 2026-09-24: "it should look for anything a model has been trained to do and try to get the eye to do it and take notes on how it does." 2026-11-04: "how to get around that gate or why it is not making its own dataset from search"; "Let's do all 3".

### `warp2/capability/notes.py` (73 lines)

The notes on how the Eye does at each task models are trained for: every try, as a line — which dataset, how many examples, what the Eye got right on examples it had not seen, what guessing would have got, how long it took, and in words what happened. Read back as one summary a task.

- **Used by:** warp2/work/side/capability.py, warp2/capability/trial.py, warp2/capability/project_maker.py, warp2/capability/tests.
- **Uses:** stdlib json, pathlib, time.
- **User intention:** 2026-09-24: "try to get the eye to do it and take notes on how it does."

### `warp2/capability/picture_as_tags.py` (62 lines)

A TRIAL'S PICTURES AS WEB TAGS. The trial reads each picture as a small tensor. An Eye started again on the dehydrated form refuses that. Here each picture is written against the web-tag book and given as its windows of web tags - several rows for one picture. For teaching, every window carries its picture's label. For the unseen test, a picture's answer is its windows' answers added together.

- **Used by:** warp2/capability/trial.py (EyeTrial.run - a picture task tried on an Eye that takes only the dehydrated form).
- **Uses:** warp2/work/side/web_tag_form.py (AsWebTags: the web-tag book the picture lessons use); torch (the pictures come as tensors).
- **User intention:** "try to get the eye to do it and take notes on how it does"; 2026-12-03 23:01: "do not leave things like that form not on". BUILD_LOG 2640.

### `warp2/capability/project_maker.py` (68 lines)

When the Eye cannot do a task models are trained for — the task's data is not a shape it can take yet, or it has tried and is still no better than guessing — a project is opened for it, with the areas that would make it able: a way to read the task's input, the Eye's part for the task, and a check against unseen examples. The build lane then builds them like any other project. One project a task, opened once.

- **Used by:** warp2/work/side/capability.py, warp2/capability/tests.
- **Uses:** warp2/store/projects.py (Projects.open, add_area — through the loop's own Projects), warp2/capability/notes.py (TaskNotes).
- **User intention:** 2026-09-24: "if it needs to make a new project it should do so."

### `warp2/capability/rate_check.py` (244 lines)

Every try of the Eye is set beside standard learners taught the SAME examples and asked the SAME unseen ones, smallest first: a nearest match (keeps every example), a line fit, a small standard network (a small CNN for pictures, a small MLP for words). Two tests, as Andrew set them: 1. THE MINIMUM — the smallest standard (by what it keeps) that does the task (right on unseen clearly above always guessing the commonest: more than two standard errors of the guess on that many unseen examples). Is the Eye at least that good? 2. EFFICIENCY — what each took to get there: weights, seconds, and right above guessing for each; the Eye's cost beside the minimum's.

- **Used by:** warp2/capability/trial.py (EyeTrial — after every Eye try), warp2/capability/tests/test_the_eye_is_set_beside_the_standard.py.
- **Uses:** torch; (stdlib) math, time.
- **User intention:** "we need to make sure that the eye learns at the rate of the current standard with cavoites for the difference of design"; "proportional code it gets the minimum to do a task. One so we test the minimum and second to test efficiency." BUILD_LOG.

### `warp2/capability/readable.py` (129 lines)

The pick for a capability turn: the first task, in the step's own order (never tried first, then the one tried longest ago), that has a dataset the Eye can be shown - not gated, known to the hub, and not one an earlier try already found empty. Measured 2026-11-05/06: 93 of 99 tries since 09-24 found no data, and 4 of the last 6 turns went to datasets the hub cannot serve. Looking costs one hub answer a dataset; a whole task that has nothing readable is passed over this turn, not tried. The looking stops with the turn.

- **Used by:** warp2/work/side/capability.py (CapabilityStep - which task and dataset to try this turn), warp2/capability/tests/test_the_step_tries_only_what_can_be_read.py.
- **Uses:** warp2/capability/examples.py (HubRows.facts - what the hub says about a dataset), warp2/capability/notes.py (TaskNotes - what earlier tries found), projects/behemoth_eye/eye/turn_clock.py.
- **User intention:** "it should look for anything a model has been trained to do and try to get the eye to do it"; 2026-11-06 00:06: Adaptive - "situations adapt to something, not settle for a certain point of view" (the hub's order was a point of view).

### `warp2/capability/sample_digest.py` (58 lines)

THE SAMPLE A SCORE WAS TAKEN ON, AS ONE SHORT NAME. A standing task row is measured again at the same size, but the unseen examples can differ from one measure to the next (Codex 729, 2026-12-02: SNLI 99 examples and 19 unseen now, 97 then and unseen unknown). The digest of the unseen examples, in order, with their answers, tells a changed score from a changed sample without keeping the examples themselves. Older rows are never rewritten; they simply have no digest.

- **Used by:** warp2/capability/trial.py (a try's note keeps the digest of the examples it was scored on); warp2/capability/standing.py (a line says whether two measures were on the same sample); warp2/capability/tests/.
- **Uses:** stdlib hashlib, json.
- **User intention:** he wants what is covered, measured, not projections. 2026-11-30 16:25: "get it all done".

### `warp2/capability/searched_set.py` (125 lines)

When a task's dataset cannot be read (gated, renamed past reach, run by its own code) or is not shaped for the Eye, but its hub card names the classes of a picture dataset, the warp makes its own: for some of those classes, the dataset generation system finds pictures by searching each class's name, and each picture is labelled with the class it was found for. How many classes: enough for the try's examples at the pictures the generation system gathers per topic (its own min_samples), at least two. It stops adding classes when the step's turn is over. Not every task can be made this way: a task whose answer is not a class (a question, a caption, a depth) gets no pictures, and says so.

- **Used by:** warp2/capability/trial.py (EyeTrial — when a dataset cannot be read or is not shaped for the Eye), warp2/capability/tests/test_a_dataset_it_cannot_read_is_made_from_search.py.
- **Uses:** warp2/train/dataset_curator.py (DatasetCurator — the dataset generation system: hub pictures and picture search, curated), projects/behemoth_eye/eye/turn_clock.py (over — the turn's clock); (stdlib) inspect, random, pathlib.
- **User intention:** "how to get around that gate or why it is not making its own dataset from search"; "Let's do all 3". 2026-09-28: "whenever it tryies to learn something new it should always get or make as many datasets with said thing".

### `warp2/capability/standing.py` (108 lines)

THE STANDING MEASURE. A try that gave a readable score (the Eye's share right against what guessing the commonest would give) is kept as a pair - this task on this dataset at this many examples - and RE-MEASURED AT THE SAME SIZE on a cadence, so there is a LINE to read instead of a scattered point. Measured 2026-11-30: 177 tries on file, 51 of them readable, and nearly every one on a different dataset - so nothing could be said about whether the Eye is getting better at anything, only about how it did once on something. THE CADENCE IS NOT A NUMBER. A standing re-measure is due when the last try on file was not one: the turns alternate, one new thing then one thing measured again, so the lines fill in at the rhythm the tries themselves have. The pair taken is the one whose last measure is oldest.

- **Used by:** warp2/work/side/capability.py (the try step: a standing re-measure every other turn); warp2/capability/tests/.
- **Uses:** warp2/capability/notes.py (TaskNotes - every try ever made); warp2/capability/sample_digest.py (same_sample - BUILD_LOG 2522).
- **User intention:** "get it all done" - of the ways to improve things, the first was a standing measure, because without a line nothing else can be judged. 2026-11-17 09:24: he wants what is covered, measured, not projections.

### `warp2/capability/staying.py` (63 lines)

The basics at their limit: a set the Eye has started on is STAYED ON, with more examples each turn, until its held-out score has stopped rising - then it is left, and the note says so. "Stopped rising" is measured, not a count: the last rise is no more than one unseen example's worth (1 / unseen). Before this a set got one turn of 100 examples and the step moved to the next never-tried task; CIFAR-10 scored 5% against 20% guessing on 2026-11-07 08:59 and would have been left for weeks.

- **Used by:** warp2/capability/readable.py (Pick.order, Pick.choose - which task and dataset a capability turn goes to), warp2/capability/tests/test_the_step_stays_on_a_set_until_it_settles.py.
- **Uses:** warp2/capability/notes.py (TaskNotes - every try so far).
- **User intention:** "you have to take the basics at the limit it is at right now and work from there. Once the basics are mastered, we should be able to start seeing improvements ... keep working on making the small parts better until they feed into the larger parts."

### `warp2/capability/tasks.py` (61 lines)

Every task models are trained to do, as the Hugging Face hub lists them (image classification, depth estimation, speech recognition, …), each with the datasets the hub recommends for it. Kept on disk, so a machine that cannot reach the hub still knows the list it last saw.

- **Used by:** warp2/work/side/capability.py (CapabilityStep — which task the Eye tries next), warp2/capability/tests.
- **Uses:** warp2/chat_learning/datasets.py (get_json — one web page as JSON); stdlib json, pathlib.
- **User intention:** 2026-09-24: "it should look for anything a model has been trained to do and try to get the eye to do it and take notes on how it does."

### `warp2/capability/trial.py` (322 lines)

One try of the Eye at one task on one dataset: the examples are split four to one, the Eye's part for the task learns the four and is asked the one it has not seen, and what it got right is set against what always giving the commonest answer would get. The try is written down whatever happens — a dataset that could not be read, or a shape the Eye cannot take, is a note too. BUILD_LOG (2026-11-04): when the dataset cannot be read or is not shaped for the Eye, and the hub's card names the classes of a picture dataset, the warp makes its own from picture search (SearchedSet) and tries on that; the note says it was made so. A renamed dataset is noted under its new name, with the old one beside it. BUILD_LOG 1477 (2026-11-09): each try's note says where its time went (parts first, the lesson, what grew) and the memory free around it.

- **Used by:** warp2/work/side/capability.py, warp2/capability/tests.
- **Uses:** warp2/capability/examples.py (HubRows, shaped), warp2/capability/notes.py (TaskNotes), projects/behemoth_eye/eye/warp_eye.py (EyeBook — the WARP's one Eye, a part per task), warp2/refine/modality.py (_fetch — a picture's bytes), warp2/capability/searched_set.py (SearchedSet — pictures found by search for the classes a card names), warp2/capability/rate_check.py (RateCheck — the Eye beside the smallest standard learners on the same examples); torch, PIL (only when a try runs).
- **User intention:** 2026-09-24: "try to get the eye to do it and take notes on how it does." 2026-11-04: "why it is not making its own dataset from search"; "Let's do all 3".

## Tests

- `warp2/capability/tests/__init__.py` - Makes warp2/capability/tests a package.
- `warp2/capability/tests/test_a_dataset_it_cannot_read_is_made_from_search.py` - A renamed dataset is read under its new name; a gated one is not read and says it needs a login; the viewer's own reason is said; the classes a hub card names are read; and when a dataset cannot be read but its card names the classes of a picture dataset, the try is made on pictures found by searching each class, labelled with it.
- `warp2/capability/tests/test_a_filtered_picture_trial_keeps_its_actual_sample.py` - A held picture rejected by the exact-form door is absent from the score digest and standard learners' test inputs alike.
- `warp2/capability/tests/test_a_grown_concept_gets_its_parts_first.py` - A concept pair bigger than the Eye's average pair (its positive or its negative side) is the sign it lacks its prerequisite parts; the parts are named by the models, a part the Eye already has is linked at once, the rest are found by search and taught as concepts of their own while the whole is held from growing, then linked; a concept flagged again is asked one level deeper; the side step answers a pending flag in a child; and a try teaches the parts already known for its classes before the task itself (bottom up).
- `warp2/capability/tests/test_a_link_is_on_disk_the_moment_it_is_made.py` - A part link is written to prerequisites.json the moment the search makes it, and the child's Eye save at the end of a search is forced - never held back by the save pace.
- `warp2/capability/tests/test_a_readable_try_is_measured_again_so_there_is_a_line.py` - THE STANDING MEASURE. A try that gave a readable score becomes a pair - task, dataset, examples - and is measured again at the same size, so the Eye's own curve can be read. The turns alternate, so new things are still tried.
- `warp2/capability/tests/test_a_standing_row_keeps_its_unseen_sample.py` - BUILD_LOG 2522 (Codex 729): a try's note keeps the digest of the unseen examples it was scored on; the same examples give the same digest, other examples another; and a standing line says whether its first and last measures were on the same unseen sample, with each one's unseen count.
- `warp2/capability/tests/test_a_trials_pictures_go_to_the_eye_as_changes.py` - A picture task on an Eye that takes only the dehydrated form is taught and scored as picture changes (BUILD_LOG 2842): each picture is one (form bytes, door) input from AsChanges.lessons, to the task's own "as changes" part.
- `warp2/capability/tests/test_a_trials_pictures_go_to_the_eye_as_web_tags.py` - BUILD_LOG 2640.
- `warp2/capability/tests/test_a_try_runs_in_a_child_and_ends_in_the_runner.py` - The Eye's try at a model task runs in a child (BUILD_LOG 2882): the step hands back a child body of plain values; the child chooses and tries with no loop, store or thread, saves its Eye before it ends, and hands back plain values; the runner drops its own Eye unsaved and does the ending (KG facts, the thread) itself, with the same answer keys the inline step gives.
- `warp2/capability/tests/test_a_try_says_how_often_a_guesser_does_as_well.py` - The chance that answering at the guessing rate gets at least a score is worked out exactly: a coin gets 2 or more of 2 a quarter of the time, any score at least none always, all of many almost never; the two scores read on 2026-12-03 (5 of 20 against 40%, 10 of 20 against 50%) come out as luck.
- `warp2/capability/tests/test_a_try_says_where_its_time_went.py` - A try's note says how long the parts-first teaching, the lesson and the growth notes each took, and the memory free before and after the lesson.
- `warp2/capability/tests/test_capability.py` - The task list is read and kept; a dataset's rows are read in the shape the Eye takes (a picture or a text in, a named class out) or said to be another shape; a try is noted with what the Eye got right against guessing; and a task the Eye cannot do gets one project, once.
- `warp2/capability/tests/test_only_a_picture_parts_class_is_a_candidate_for_parts.py` - Only a class of a part that reads pictures can be a candidate for the parts search.
- `warp2/capability/tests/test_parts_first_keeps_to_its_turn.py` - Before a task is tried, the known parts of its classes are taught (bottom up).
- `warp2/capability/tests/test_random_parts_takes_a_plain_concept.py` - A concept with no "task: " in front (a picture concept such as "sphere") is its own task and label, the same way ComponentSearch reads it.
- `warp2/capability/tests/test_the_eye_is_set_beside_the_standard.py` - Every Eye try is set beside standard learners on the same examples: the minimum is the smallest (by what it keeps) that does the task; the Eye is judged against it and its cost set beside the minimum's; the caveats for the Eye's design go with it; a standard is taught until it has learned what it was shown; words become counts of the words seen in training; and a try's note carries the check.
- `warp2/capability/tests/test_the_hub_not_reached_is_not_a_fact_about_the_dataset.py` - A hub that was not reached (network down, timeout) is said as that, this turn, and is not written into the notes as a property of the dataset.
- `warp2/capability/tests/test_the_step_stays_on_a_set_until_it_settles.py` - A set the Eye has started on is stayed on, with twice the examples, ahead of every never-tried task, until its held-out score stops rising by more than one unseen example's worth; then it is left and the reason is said.
- `warp2/capability/tests/test_the_step_tries_only_what_can_be_read.py` - A capability turn goes to the first task with a dataset that can be shown: a gated one, one the hub does not know, one an earlier try found empty, one the viewer cannot serve and one with no named class are passed over (and said), a task with nothing readable is passed over whole, and the step's own order (never tried first, then the oldest) is kept.
