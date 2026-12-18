# `warp2/ask`

45 files of code (17,364 lines), 67 test files (9,113 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/ask/__init__.py` (22 lines)

The user action centre: where a person asks the warp for something, and where what they asked for is turned into things the warp already knows.

- **Used by:** warp2/work/loop.py, warp2/run.py.
- **Uses:** nothing. A package marker holds no logic.
- **User intention:** "The user action center. Where I can ask for an image to be made or a project to be started or comment on one and have changes made. I should also be able to drop in files or images to it.

### `warp2/ask/all_pictures.py` (370 lines)

Every picture in every dataset, for the error lessons. The errors are made by arithmetic on the picture (simulated), so any picture can be the truth. Sources, each gone through in its own order, one picture from each in turn so all of them are mined: Hypersim (rendered rooms, fetched from the hub one frame at a time), the Blender renders, the reference pictures, the pulled pictures, the curated incoming pictures, the image references and the NYU depth pictures. Left out: the Eye's own drawings (previews, test pictures) and depth maps — they are not pictures of anything. Each local source's list is kept on disk and made again every RELIST_SECONDS, so new pictures join. A file that does not open as a picture, or is too small, is passed by. Where each source stands is kept on disk, so a restart goes on.

- **Used by:** warp2/work/side/true_image_lessons.py (the pictures the error lessons are made from); warp2/ask/tests/test_all_pictures.py.
- **Uses:** warp2/ask/depth_frames.py (HypersimFrames, passed in); warp2/ask/blender_held_apart.py (BUILD_LOG 855); warp2/tags/media/pictures.py (pictures_in, open_picture - a picture is listed by name and opened from its small form first); PIL; (stdlib) json, re, time, pathlib.
- **User intention:** "Lets change that for the errors to use them all because it should all be simulated data"; (2026-10-27, on covering the real world) "Then lets correct it". BUILD_LOG 726, 783. BUILD_LOG 855 (Muse-743/746): a fixed set of five Blender pictures is held out of teaching (warp2/ask/blender_held_apart.py) for the faint reading; held_apart_blender() hands them out.

### `warp2/ask/blank.py` (60 lines)

The cheapest reader there is: an automation that says a made picture is blank when a person could not see anything in it. A blank picture scores 0 without waiting minutes for a vision model, and the model's reading cannot dress it up.

- **Used by:** warp2/ask/visual.py (before the vision readers are asked).
- **Uses:** PIL, numpy. warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c); warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "use the smallest/simplest form it has" — automations first, then action models, then bigger models. (2026-10-01) fix the reader first, so a blank scores near zero.

### `warp2/ask/blender_held_apart.py` (103 lines)

A small FIXED set of Blender pictures that are never taught, the same from check to check, so the faint reading has never-taught pictures of another source than Hypersim to look at. Chosen once, spread over the shapes (one picture per shape: cone, cube, sphere, ...), from the end of the Blender list (farthest from where teaching stands), and kept on disk so the set never moves. The Blender source drops these from its list, so teaching never reaches them. If the Blender source had already gone all the way round when the set was chosen, the file says so. Why (Muse-743/746, settled by Claude by protocol 2026-10-28): a moving set is a moving target (the beside frames are fixed for the same reason); five, not three, because faint cases are noisy and one frame must not decide the average; spread over shapes so one shape does not decide it.

- **Used by:** warp2/ask/all_pictures.py (the Blender source leaves these pictures out of teaching; AllPictures.held_apart_blender); warp2/work/side/true_image_lessons.py (_show: the Blender faint reading); warp2/ask/tests/test_blender_held_apart.py.
- **Uses:** (stdlib) json, re, pathlib. warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "we need to leave some parts unknown so we dont have it feed weird answers at times"; his rulings: temperatures not bars, keep everything. BUILD_LOG 855.

### `warp2/ask/code_learning.py` (566 lines)

CodeLearning: Researches computer science algorithms, software concepts, and proves code skills.

- **Used by:** warp2/ask/tests/test_code_learning.py, warp2/work/side/code.py
- **Uses:** the standard library only
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/ask/concept_worth.py` (200 lines)

Which of the Eye's picture concepts have learned anything. A concept is named on some reference pictures (their tags and what the readers said was in them) and not on others. Each picture is read by the Eye, and a concept that has learned something fires more on the pictures it was named on than on the others — measured as a rank score with its standard error (warp2/train/ranks.py). A concept named on every picture tells nothing apart, so it carries no information either.

- **Used by:** warp2/work/side/picture_concepts.py (measures and writes the report), warp2/ask/picture_round.py (its `concepts` part measures when the pictures changed; its teach and side parts skip concepts the report shows learned nothing).
- **Uses:** warp2/train/ranks.py (rank score, beats chance); the picture model's Eye (readings); warp2/ask/reference.py (usable); (stdlib) hashlib, json, time, pathlib. warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "These questions should be answered by testing what is best" — whether the tag-made concepts are worth their training. Andrew, 2026-09-27: "always keep networks for each concept" — nothing here removes a network; a concept that learned nothing is only not given the side part's time.

### `warp2/ask/dedup.py` (351 lines)

Dual-tier image duplicate detection system: 1. Exact matching via SHA-256 byte digest. 2. Perceptual near-duplicate matching via difference hashing (dHash) with bitwise Hamming distance, detecting resized, recompressed, or format-converted duplicates.

- **Used by:** warp2/ask/window.py, warp2/ask/media.py, projects/centering_image/image_search.py.
- **Uses:** PIL (Image), hashlib, pathlib, typing. warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c); warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c; pictures_in - a folder's sent pictures too; BUILD_LOG 1601c);
- **User intention:** "there needs to be a system to look for ducplicates"

### `warp2/ask/depth_frames.py` (176 lines)

Exact depth maps to learn from: the Hypersim frames (photo-real rendered rooms, so every pixel's depth is exact — no holes, no sensor noise), a full-size 1024 x 768 colour picture and its depth in millimetres per frame. Fetched one frame at a time as the lessons need them, kept in state/visual_learning/real_world/hypersim/, the place in the list kept on disk so a restart goes on where it was. One frame of the dataset's own validation part is kept apart, never taught, for the drawings shown; the first frame of each of the next validation scenes (a fixed set, never the named frame) is kept apart beside it (BUILD_LOG 746). peek() (BUILD_LOG 810): the coming frames read without moving the place.

- **Used by:** warp2/work/side/depth_lessons.py; warp2/ask/tests/test_depth_frames.py.
- **Uses:** warp2/ask/hub_pictures.py (_get, fetch — the Hugging Face hub, as the picture pull uses it); (stdlib) json, pathlib.
- **User intention:** "we need to have a exact depth map dataset that we train on with the eye and learn it at full color and resolution". BUILD_LOG 659.

### `warp2/ask/doing.py` (176 lines)

What the machine is busy with right now, in one line a person can read.

- **Used by:** warp2/ask/window.py (the line in the sidebar that says whether the warp is running and what it is on).
- **Uses:** warp2/record/journal.py (last_lines), warp2/record/processes.py (Processes).
- **User intention:** "make it easy and simple for the user to use." THE QUESTION HE KEPT HAVING TO ASK SOMEBODY ELSE. Over one evening he asked "how is it going", "how is the program doing then", "is the warp working as described yet" — and every answer came from reading journal files, because the window he was sitting in front of could not tell him. Its badge said "Ready" once when it opened and never changed again, so a machine thinking for four minutes and a machine that had died looked exactly the same.

### `warp2/ask/eye_trainer.py` (439 lines)

In-place continuous trainer for the WARP Eye vision model. Generates an image (or video frame sequence), scores it via vision readers, identifies visual defects/missing parts, dynamically gathers verified references via internet/curator/renders, trains the Eye weights in-place, and continuously retrains until the image passes.

- **Used by:** warp2/ask/window.py, warp2/ask/media.py, CLI, autonomous loop.
- **Uses:** projects/behemoth_eye/eye/warp_pictures.py (EyePictures), projects/centering_image/readers.py (OllamaReader, test_searched_image), warp2/train/dataset_curator.py (DatasetCurator), warp2/ask/media.py, warp2/ask/reference.py (Worth), warp2/ask/visual.py (READ_VERB), warp2/record/deadline.py (Deadlines). warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "We also nee the abality to constant train to get a image made and train a the eye right there for said image or video where it just retrains until it passes."

### `warp2/ask/hub_pictures.py` (107 lines)

The Hugging Face hub, read for labelled pictures: * datasets_for(subject) — picture-labelling datasets whose search matches the subject, most downloaded first; * class_of(dataset, subject) — where in a dataset the subject is a label of its own (config, split, label column, label number), or None: a dataset only matches when one of its label names IS the subject (so "cat" never takes "cattle" or "cataract"), with all its label names; * rows(...) — one page of a dataset's rows: (row number, label, picture address). Read through the public dataset viewer; nothing is signed in.

- **Used by:** warp2/ask/picture_datasets.py (finding and reading labelled picture datasets for a subject).
- **Uses:** (stdlib) json, re, urllib.
- **User intention:** "it should have pulled datasets why has it not"; a dataset's label is enough to train on, a reader checks a sample.

### `warp2/ask/image_asks.py` (192 lines)

Where each picture a person asked for stands, read from the records the window and the loop already write. The window keeps no queue of its own.

- **Used by:** warp2/ask/window.py (the image queue in the sidebar).
- **Uses:** warp2/ask/inbox.py (what was asked), warp2/ask/request_folder.py (what the project did with it), state/images/catalog.jsonl (read again only when it changes). warp2/tags/media/pictures.py (is_there, bytes_of, where_file_is - asked of the small form; BUILD_LOG 1597c);
- **User intention:** "detach the immediate change that image user stuff works and place that into something that adds to the work instead of acting like a trigger." The sidebar queue now shows the work, not a thread in the window.

### `warp2/ask/image_triage.py` (376 lines)

Automated triage and hypothesis engine for uncertain ("I don't know") images.

- **Used by:** ask/window.py, run.py, ask/visual.py.
- **Uses:** PIL, training_blocks, util. warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "there needs to be a I dont know button for the images. It should also just add to something and not trigger a training at the moment I click the buttons. There also needs to be something to handel the I dont know images"

### `warp2/ask/inbox.py` (175 lines)

What a person asked for, kept on disk until something has done it. One small file per request, written whole, and a file beside it that says how it was handled.

- **Used by:** warp2/ask/window.py (a person puts things in), warp2/app/parts/library_reads.py (the Library tab's asks), warp2/ask/taking.py (the loop takes them out).
- **Uses:** warp2/util.py (atomic_write_bytes, now_iso, sha256_hex); stdlib json, pathlib, shutil.
- **User intention:** Asked where a request should go, he chose an inbox the loop reads rather than the window writing to the store. So the window can be closed, or crash, or be replaced by a web page, and nothing that was asked for is lost — and the fact lane still has one writer. Principles: Clean — a request is written whole or not at all, and how it was handled is written beside it rather than over it.

### `warp2/ask/knowing.py` (393 lines)

What this machine can say about its own work without asking anybody. What projects there are, what is built, what is open, what a thing is for and what was last said about it.

- **Used by:** warp2/ask/talk.py, which answers out of this before it asks a model anything.
- **Uses:** warp2/store/projects.py, warp2/store/store.py (read only), warp2/work/queue.py.
- **User intention:** Asked who should answer when he talks to it, he chose the store first and a model on top: "facts answer the questions facts can answer, so it is never wrong about your own work and never needs a model to be running." Principles: Clean — reads, never writes. Adaptive — everything here is a question the store already answers; nothing is cached, so nothing goes stale.

### `warp2/ask/logic_learning.py` (625 lines)

LogicLearning: Researches formal logic, automated reasoning, and proves logical skills.

- **Used by:** warp2/ask/tests/test_logic_learning.py, warp2/work/side/logic.py
- **Uses:** warp2/ask/logic_rules.py (RuleProofs — a rule topic's own truth-table proof, BUILD_LOG 1118); the standard library
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/ask/logic_problems.py` (158 lines)

The logic dataset: arguments a truth table has checked, made fresh each turn. Each problem is a pair worded alike — a rule's argument and its fallacy's, with the same statements put in for the letters — so the only difference between right and wrong is the reasoning. Every pair is checked again on its own table after the statements are put in (a put-in that makes the fallacy valid too is dropped), and each side is given in words and in symbols. As a training block the valid side is what is right and the invalid side what is wrong, with nothing else to tell them apart: the block's features are the same on both sides. Measured 2026-11-02 (BUILD_LOG 1118): the Eye's logic part sat at 50% (a coin flip) on held-back blocks; its blocks were the same 8 proofs, each against one fixed sentence of a "fallacious derivation".

- **Used by:** warp2/work/side/logic.py (LogicStep — checked problems as the Eye's logic blocks), warp2/ask/tests/test_logic_problems_are_checked.py.
- **Uses:** warp2/ask/logic_rules.py (the rules, the formulas, the truth-table check), warp2/train/training_blocks.py (TrainingBlock); stdlib hashlib, random.
- **User intention:** "make sure they have proper datasets and that they are given proper leaning methods and test". (2026-10-25: real concepts first, learned from data that can be checked.)

### `warp2/ask/logic_rules.py` (333 lines)

Propositional formulas, the truth-table check of an argument, and the rules of reasoning the logic topics name, each with the fallacy it is most often mistaken for. A rule's proof is exactly its own: the rule holds on every row of its truth table AND its fallacy fails on at least one — so a checker that called everything valid could never prove one. Conjunctive normal form is proven by a converter whose output has the CNF shape and agrees with its input on every row. Measured 2026-11-02 (BUILD_LOG 1118): every logic topic without a hand-written proof waited on the build lane for a module, and the build lane had written none since September (projects/skills/logic/ did not exist): 20 of 28 logic passes said BEING_BUILT.

- **Used by:** warp2/ask/logic_learning.py (LogicProver.prove_logic_for and proof_source — the proof for a rule topic), warp2/work/side/ logic.py (LogicStep._backed — RuleProofs.covers), warp2/ask/ logic_problems.py (the forms and the checker), warp2/ask/tests/test_logic_rules_are_proven_by_truth_table.py.
- **Uses:** stdlib inspect, itertools, random, time.
- **User intention:** "make sure they have proper datasets and that they are given proper leaning methods and test". (2026-09-19: "proven" only by a proof of exactly that topic.)

### `warp2/ask/math_learning.py` (664 lines)

MathLearning: looks up one maths topic a pass, and proves it when a proof written for exactly that topic exists. Every proof checks its claim exactly (whole numbers and fractions, never a float guess) against a second, independent way of getting the same answer. A topic with no proof is handed back as "no_proof", so the side step can have it built.

- **Used by:** warp2/work/side/math.py (MathStep — one pass a turn), warp2/ask/tests/test_math_learning.py.
- **Uses:** the standard library only (fractions, itertools, json, math, time, urllib).
- **User intention:** "we need to add in math in the same way as logic is in there." So this file is the twin of warp2/ask/logic_learning.py: same pass, same three honest answers, same one-proof-per-topic table.

### `warp2/ask/media.py` (910 lines)

Project-backed media generation for still images and animated videos. Generates visual representations using the WARP's one Eye and real-world visual search, with cataloging and interactive model training.

- **Used by:** warp2/ask/window.py (Action Centre — keep_image when a picture is confirmed), warp2/ask/talk.py.
- **Uses:** projects/centering_image/{generator,image_search}.py, projects/behemoth_eye/eye/warp_pictures.py (EyePictures — the WARP's one Eye), warp2/ask/picture_size.py (the size asked for), PIL (Pillow), numpy, hashlib, json, time, re. warp2/tags/media/pictures.py (is_there, bytes_of, where_file_is - asked of the small form; BUILD_LOG 1597c; pictures_in - a folder's pictures, sent ones too; BUILD_LOG 1601c; moved - a confirmed picture's small form goes with it; BUILD_LOG 1606c);
- **User intention:** "we can add some functions for image and video generation to the user interface" "make some more things to support created images" "it should do it automaticaly it should always be proactive like that" "The image should say what it is trying to make and look for more suporting images each time it retrains" "It should also always say what it is trying to make" "It should also show refrence images that it finds to varifay what the image is"

### `warp2/ask/media_clips.py` (167 lines)

Real sound and real video to learn from, one clip at a time, fetched when a lesson needs it and kept on disk (nothing thrown away), the place in the list kept so a restart goes on where it was. ClipList: the shared part - the list of (where it comes from, its name, its label) made once and kept, the place, the next clip fetched and kept, and the clips held apart (never taught) for measuring. With a need given for each label (`next_by_need`), the labels take turns in the measure of their need. SoundClips: ESC-50 - 2,000 five-second WAV recordings of 50 kinds of everyday sound (dog, rain, siren ...), from its own GitHub home; its fifth fold is held apart, as its makers intend. VideoClips: Kinetics-mini on the Hugging Face hub - short clips of people doing things (archery, bowling ...), one folder a label; its "val" part is held apart.

- **Used by:** warp2/work/side/sound_lessons.py (SoundClips), warp2/work/side/video_lessons.py (VideoClips), warp2/ask/tests/test_media_clips.py.
- **Uses:** warp2/ask/hub_pictures.py (_get, fetch - the same web calls the picture and depth pulls use), warp2/ask/need_turns.py (NeedTurns - the labels' turns by need, BUILD_LOG 2935), warp2/record/kept_file.py (read_kept, write_kept); (stdlib) csv, io, pathlib.

### `warp2/ask/model_learning.py` (534 lines)

ModelLearning: Tests fleet models, analyzes competence, tracks flaws, and writes evaluation receipts.

- **Used by:** warp2/ask/tests/test_model_learning.py, warp2/run.py, warp2/work/side/fleet.py
- **Uses:** warp2/models/analysis.py, warp2/store/problem_web.py, warp2/store/store.py, warp2/store/tagnet.py, warp2/util.py
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/ask/need_turns.py` (57 lines)

Whose turn it is when each has a need. Every turn, each name's credit grows by its share of all the need there is; the name with the most credit takes the turn and pays one turn for it. So over time each name is taken in the measure of its need - twice the need, twice the turns - with no name ever left out and no chance in it: the same needs give the same turns. With every need the same, the names simply go round. The credits are plain data, kept by whoever uses this between turns. User intention (Andrew, 2026-12-13 17:33, to the list of what was not done - "the lesson chooser by thinness"): "then continue". Project rule (smooth): "nothing is done in chunks. Everything is done at a gradient that can be weighted".

- **Used by:** warp2/ask/media_clips.py (ClipList.next_by_need - which label's clip is taught next); warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py.
- **Uses:** nothing outside the standard library.

### `warp2/ask/online_concepts.py` (189 lines)

Online concept and image discovery: searches online encyclopedias for real concepts and images.

- **Used by:** warp2/ask/tests/test_online_concepts.py, warp2/ask/visual.py
- **Uses:** warp2/ask/visual.py warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c);
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/ask/parts.py` (153 lines)

What the readers said was missing or wrong, broken into parts that can be searched for and trained one at a time.

- **Used by:** warp2/ask/until.py (what to go and look for next round), warp2/ask/visual.py (what to search for), warp2/ask/reference.py (which references are worth more because they cover it).
- **Uses:** projects/centering_image/concept_terms.py when it is there; stdlib re.
- **User intention:** "it should also be able to break that down when parts need to be trained." THE READER ALREADY SAYS WHAT IS WRONG AND NOBODY READ IT. Every reader answer carries a `difference` field — the prompt asks for "what is missing or wrong" — and the whole of what the machine did with it was store it. The next round then searched for the same subject again with a different adjective bolted on ("photograph closeup", "photograph object"), which is a guess where an answer was already sitting in the record.

### `warp2/ask/personality.py` (134 lines)

Evolving personality and behavioral adaptation engine that learns from interaction history, user feedback, and explicit directives.

- **Used by:** warp2/ask/talk.py, warp2/ask/window.py.
- **Uses:** warp2/util.py (atomic_write_bytes, ensure_dir); stdlib json, pathlib, re.
- **User intention:** "We also need a way it should act and a evolving personality system that adapts to the user." Principles: Clean — grounded and strictly truthful. Adaptive — evolves its brevity, tone, and proposal calibration based on how Andrew interacts.

### `warp2/ask/picture_clips.py` (80 lines)

THE WARP'S OWN LABELLED PICTURES AS A LIST OF LESSONS. The curated datasets (state/datasets/curated_<topic>/ train.jsonl and test.jsonl) name pictures the warp gathered and checked, each with the topic it shows. Every such picture that is here - its file, or its small form - is a lesson with its topic as the label. A topic with more than one picture holds its last one apart (never taught), so there is something to measure with; a topic with one picture is taught only. Nothing is fetched: the pictures are the machine's own.

- **Used by:** warp2/work/side/media_lessons.py (lessons_of("picture")); tests.
- **Uses:** warp2/ask/media_clips.py (ClipList - the kept list, the place in it, the labels); warp2/tags/media/clips.py (is_small - a picture whose file was sent on is still here in its small form); (stdlib) json, pathlib.
- **User intention:** picture, sound, video and 3D are to be experimented with until solutions are found; (23:01): "do not leave things like that form not on" - the picture lessons were paused because they gave the Eye arrays. These are the pictures in the dehydrated form. BUILD_LOG 2605.

### `warp2/ask/picture_datasets.py` (420 lines)

Labelled pictures of a subject, pulled from datasets on the hub and added as references a round can teach: * the datasets for a subject are those where the subject is a label of its own (hub_pictures.class_of); each is read a page a pull, the pages spread across the whole dataset (next_page) and each read once — a dataset that lists all its cats first still gives cats and dogs together; * a picture the dataset labels as the subject is admitted at once (status confirmed, confirmed by "dataset:<name>") — Andrew, 2026-10-03: the label is enough; a picture with another of the dataset's labels is kept too, as a reference of that label (a dog from a cats-and-dogs set is a dog), so every picture pulled is used; * the first new picture of each pull is shown to the vision readers (what else they see in it is kept on it as its other concepts); a dataset whose readers' record, at its high bound (passes over reads plus one standard error), is below one half is not pulled from again — a bad dataset is caught without reading every picture.

- **Used by:** warp2/ask/picture_round.py (the search part pulls a page of a labelled dataset for the subject each round it is not yet approved).
- **Uses:** warp2/ask/hub_pictures.py (the hub), warp2/ask/visual.py (_digest, NORMAL_WEIGHT; the learning's readers), centering_image readers (test_searched_image, for the sample check), warp2/util (atomic_write_bytes); (stdlib) hashlib, json, math, time, pathlib.
- **User intention:** "it should have pulled datasets why has it not"; "Label is enough (Recommended)" — the dataset's label admits a picture, the reader checks a sample to catch a bad dataset; "It should also see if images fit any other labels"; "then lets get them done".

### `warp2/ask/picture_round.py` (1,073 lines)

One picture round, split into small directed parts that each finish in minutes and say how long they took: concepts — which picture concepts have learned anything, measured again when the pictures have doubled since the last report (warp2/ask/concept_worth.py) weigh    — which references, at what weight (the weigher learns here): every one not yet taught, and the taught ones weighed at least the mean, and as many pictures a dataset labelled as something else teach    — ONE reference taught to its subject (repeated until the batch is done) side     — that reference's strongest other concept taught (one is enough — Andrew, 2026-10-02) blocks   — each label's concept taught the round's pictures as one weighted block (its own "is", the rest and random "not") parts    — the subject's sub-concepts (types and parts) guessed by a small local model, made Eye networks, and given pictures (warp2/ask/subconcept_tries.py; Andrew muse-476) practice — the master practises; the draw action goes over the subject judge    — the subject drawn from nothing and measured against its pictures; with one painter, when the round made the drawing worse it is put back; with the Eye's painters, the best drawing so far is kept apart and replaced only by a painter that now draws closer (build log 242) draw     — one picture drawn; a blank one fails at once (no reader) read     — the vision readers judge it (only a picture with something in it) search   — references found for what the readers said was missing, and a page of a labelled picture dataset for the subject record   — the ledger written, the round's answer made Where a round got to is a small JSON-able dict, so a turn can end after any part and the next turn carries on from there.

- **Used by:** warp2/ask/visual.py (`generate` runs a whole round; `step` runs one part), warp2/ask/until.py (one part per turn).
- **Uses:** warp2/ask/visual.py (VisualLearning: its ledger, lock, model, readers, weigher and search), warp2/ask/blank.py, warp2/ask/ reference.py (usable), warp2/ask/parts.py (what is missing), warp2/ask/waiting.py, warp2/work/gpu_cache.py, warp2/ask/picture_datasets.py (labelled dataset pictures), warp2/ask/concept_worth.py (the concepts measured; those that learned nothing); centering_image generator/readers (form_tag, combine, fully_recognised); warp2/work/memory_floor.py (the memory floor before every part); warp2/control/inside.py (this process's private memory around every part); stdlib time, uuid, pathlib.
- **User intention:** "that is too long to wait for a possible failure. We need to split it out into more small directed parts." (2026-10-02) "we need to make sure that everything does steady improvements" — the judge part. (2026-10-03) "it should be able to make images of any size requested". (2026-10-05) "it should just be the pair and the master" — skip unrelated parts training and keep focus on the pair and master.

### `warp2/ask/picture_size.py` (54 lines)

The size a picture was asked for, read from the words of the ask: "512x512", "1920 by 1080", "800 px", "300 pixels wide", "size 256". Width first, then height; one number means a square. Nothing asked means no size (the picture model's own).

- **Used by:** warp2/ask/media.py (extract_visual_subject drops the size words; make_project_image takes the size), warp2/work/side/asked.py (reads the size from what was asked).
- **Uses:** (stdlib) re.
- **User intention:** "it should be able to make images of any size requested".

### `warp2/ask/practice_choice.py` (133 lines)

Chooses the subject the Eye practises: one it has real pictures of, kept while it is still getting better, and rested when it has stopped — so a subject with nothing to learn from cannot hold practice for ever. A rested subject keeps its progress and comes back, resting longer each time it is still flat (2026-10-09).

- **Used by:** warp2/ask/visual.py (VisualLearning.practice — which subject the Eye practises next).
- **Uses:** stdlib only.
- **User intention:** 2026-09-24, after the Eye practised "wrestling_at" (a scrap of a title, three unconfirmed pictures) for seven rounds at a reader score of 0 to 0.3: "lets get this fixed" — practise real things, and move on from one that is going nowhere.

### `warp2/ask/quiet.py` (57 lines)

A store that answers questions and refuses to remember anything. Reads go through; writes are dropped and counted.

- **Used by:** warp2/ask/window.py, which needs to READ the store to pick a model and must never WRITE to it.
- **Uses:** nothing. It wraps whatever store it is handed.
- **User intention:** "the store first, a model on top" — and the window writes a turn and a request and touches the store never. This is that rule, in code, instead of in a comment.

### `warp2/ask/reference.py` (255 lines)

What one searched reference image is worth for one subject, and why. Four readings — how well the reader says it matches, whether a person confirmed it, how fresh it is, and whether it is the new data fetched because the last attempt failed — each bounded, multiplied, and normalised so the average reference still counts one.

- **Used by:** warp2/ask/visual.py (what each reference is worth before it is trained on), warp2/ask/until.py, warp2/ask/media.py (taught_score).
- **Uses:** warp2/settings.py; stdlib datetime.
- **User intention:** "it should just keep retraining with new internet data and retraining until it gives one that the reader says is what was asked for", and "The reader should check the internet data as well and only give what matches." WHAT WAS THERE. Two constants: `NORMAL_WEIGHT = 1.0` passed to every single `train_example` call, and `CONFIRMED_WEIGHT = 3.0` applied by RUNNING THE SAME EXAMPLE THROUGH THREE TIMES rather than by weighting it.

### `warp2/ask/request_folder.py` (75 lines)

A project's request folder: one JSON file per request, and a `.ack` file beside it once the request is handled. The same file shape projects/centering_image/spaces.py uses (`send`, `pending`, `acknowledge`), so either side can read what the other wrote.

- **Used by:** warp2/ask/taking.py (writes requests and feedback in), warp2/work/side/asked.py (the loop takes them out), warp2/ask/image_asks.py (the window reads where each ask stands).
- **Uses:** warp2/util.py; stdlib json.
- **User intention:** "detach the immediate change that image user stuff works and place that into something that adds to the work instead of acting like a trigger." This is the "something": a click writes here, and the loop does the work.

### `warp2/ask/research_said.py` (65 lines)

What the thread says about one search & research: the sources asked, what was found, the concepts and tags, and each found picture as a reference to review — its id in the picture ledger, its reader score and verdict.

- **Used by:** warp2/work/side/asked.py (the loop's turn on a search & research someone asked for).
- **Uses:** stdlib pathlib.
- **User intention:** "we need more options for image search and research"; 2026-09-18: window actions add to the work instead of acting like a trigger. Moved here from warp2/ask/window.py (search_research_action) on 2026-10-09, fix 3.7 of claude/warp2_fix_plan_2026_10_09.md (check B10), so the loop says it.

### `warp2/ask/subconcept_tries.py` (286 lines)

A guessed sub-concept is TRIED: it is made a network of its own in the Eye (born at one node, like every network), and it is given data — a dataset page where a dataset names it, pictures searched for by its name where none does. The pictures are added as references with the sub-concept as their subject, so the round's teach part trains that network on them from the next round on. What happened to each try is kept in the guess book: registered or not, how many pictures it got, and from where. A try that finds nothing is kept as tried, not hidden.

- **Used by:** warp2/ask/picture_round.py (the `parts` part).
- **Uses:** warp2/ask/subconcepts.py (SubconceptGuesser, GuessBook); projects/behemoth_eye/eye/taxonomy.py (ConceptTaxonomy — the guesses become the Eye's own networks); warp2/ask/visual.py (VisualLearning._search — pictures found on the web for a name); warp2/ask/picture_datasets.py (PictureDatasets.pull — a labelled dataset page for a name); warp2/record/swallowed.py (noted). warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "we tried adding that in and we tried training on that and it should be able to train on that because it should be able to pull up data sets and if it can't it should be able to make data sets from search". BUILD_LOG 585.

### `warp2/ask/subconcepts.py` (285 lines)

The models GUESS at the sub-concepts inside a concept: its types (kinds of cat) and its parts (feet, paw, paw pads, claws), and the parts of those parts. A small local LLM is asked plain "what is it" questions; its answer is read into short names. Every guess is kept, with which model said it and when. A guess is then TRIED by the picture round: added as a trainable concept, given data, trained. A guess that does not work is a normal outcome — it stays on the record as tried.

- **Used by:** warp2/ask/picture_round.py (the `parts` part of a picture round).
- **Uses:** models.json (the roster: which local Ollama models are on); warp2/ask/parts.py (NOT_A_PART, FUNCTION_WORDS); warp2/util.py (atomic_write_bytes); warp2/room/ollama_room.py (room made for the model first - BUILD_LOG 1481); (stdlib) json, re, time, urllib, pathlib.
- **User intention:** "number one is the ability for the models to sit there and guess at sub-concepts that might be in the original concept, like oh types of cats ... and the parts of said concept ... the feet the paw the paw pads the claws all these things should be able to be refined from a simple LLM giving just random statements just what is it questions and even if they don't work the system itself should be in a state to where oh well we tried adding that in and we tried training on that". BUILD_LOG 584.

### `warp2/ask/taking.py` (478 lines)

Turns what a person asked for into things the warp already understands: a project, a request to a project that makes pictures, a stated comment with work raised to act on it, or a file kept with the thing it belongs to.

- **Used by:** warp2/work/loop.py, once a pass, through the one door.
- **Uses:** warp2/ask/inbox.py, warp2/store/projects.py, warp2/tags/grounding.py (its writes graded by who is speaking), warp2/research/carried.py (outside research carried into the KG), warp2/store/questions.py, warp2/ask/request_folder.py, warp2/work/queue.py (offered to, and it may refuse), warp2/util.py.
- **User intention:** "Where I can ask for an image to be made or a project to be started or comment on one and have changes made. I should also be able to drop in files or images to it." Nothing new is invented to hold these. A project is a project, a comment is his words about a thing, and a dropped file is evidence. The whole job of this file is translation, so the window never has to know what the warp is made of and the warp never has to know there is a window.

### `warp2/ask/talk.py` (567 lines)

One turn of a conversation. Answers out of the store, lets a model talk around that when there is one, and turns anything he settles on into a proposal he has to approve before it is written.

- **Used by:** warp2/ask/window.py, one call a turn.
- **Uses:** warp2/ask/{knowing,thread,personality}.py, warp2/projects/capabilities.py, warp2/chat_learning/turns.py (every turn kept for the Eye), warp2/chat_learning/speaker.py (who speaks, when `ask` is one). A model is optional and is passed in as `ask`. warp2/decide/{ladder,turn_kind}.py when it is handed the machine's decisions.
- **User intention:** "We need to be able to talk and get feedback about projects and talk about what and how I want things... and if it cant do something that needs to become a project. We need to have a evolveing system of what it can and cant do. Through that project system. We also need a way it should act and a evolving personality system that adapts to the user." Principles: Clean — a model may phrase, suggest and argue, and may never write. What is stored is what Andrew approved, word for word.

### `warp2/ask/thread.py` (418 lines)

The conversation, kept on disk. Append only, one line a turn.

- **Used by:** warp2/ask/window.py, warp2/ask/talk.py, warp2/ask/visual.py (practice reports go to the image feed).
- **Uses:** warp2/util.py (ensure_dir, now_iso, atomic_write_bytes), warp2/record/journal.py (last_lines — the tail without the whole file), warp2/record/locks.py (one writer at a time); stdlib json, functools.
- **User intention:** "We need to be able to talk and get feedback about projects and talk about what and how I want things." A conversation he can close and come back to. The window is not the conversation, the same way the window was never the inbox.

### `warp2/ask/until.py` (418 lines)

Go again. Generate, let the readers look, and if it is not what was asked for, go and get new reference data, train on it, and generate again — until a reader says yes or the budget is spent.

- **Used by:** warp2/ask/media.py (making an image for a person), warp2/work/loop.py (centering practice).
- **Uses:** warp2/ask/visual.py (one generate/read/search cycle), warp2/train/mistakes.py (a failed image is a mistake, counted in the same tally as everything else), warp2/settings.py, projects/behemoth_eye/eye/turn_clock.py (the turn its own practice keeps to, BUILD_LOG 2451), warp2/work/memory_floor.py (LowMemory — a part stopped for memory is kept to be taken again).
- **User intention:** "it should just keep retraining with new internet data and retraining until it gives one that the reader says is what was asked for." WHAT WAS THERE WAS ONE CYCLE AND A STOP. `generate` made one image, read it, and if it failed it searched for references and then set them `pending` — waiting for a person to confirm them before any of it could be used. Nothing ever came back to the subject except `practice`, which every thirty minutes picked whichever subject had been left longest.

### `warp2/ask/visual.py` (769 lines)

Shared reader-gated image learning. Every searched reference is judged by the readers before it may be trained on, each is trained at what it is worth, and a failed image sets the weight and the next search rather than being taught as a negative.

- **Used by:** ask/media.py, ask/window.py, work/loop.py, centering_image/experiment.py.
- **Uses:** centering_image generator/readers, record locks/stop, util, ask/practice_choice.py (which subject to practise), ask/blank.py (a blank picture scores 0 before any reader is asked), ask/picture_round.py (a round in small parts), work/memory_floor.py (the memory floor before each weigher reading). warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
- **User intention:** "it should just keep retraining with new internet data and retraining until it gives one that the reader says is what was asked for"; "The reader should check the internet data as well and only give what matches"; "it should also be able to break that down when parts need to be trained." The earlier shape of this file -- failed images trained as negatives, and only human-confirmed references ever used -- is recorded in `generate`, with why each half of it had to go.

### `warp2/ask/volume_clips.py` (112 lines)

3-D VOLUMES TO LEARN FROM. The warp had a 3-D door ("volume changes", BUILD_LOG 2826) and no 3-D data. These are the single point of truth study's own 3-D figures - tetrahedron, octahedron, cube, icosahedron, dodecahedron, sphere - each drawn as a solid wire frame in a cube of points at a turn of its own (the study's own random turns), one channel of bytes: (1, side, side, side). A figure a label; each clip is drawn the first time it is asked for and kept as a .npy file, then read from there. The last turns of each figure are held apart.

- **Used by:** warp2/work/side/media_lessons.py (lessons_of("volume") - the 3-D lessons, as change forms); warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py.
- **Uses:** warp2/ask/media_clips.py (ClipList - the list, the place, held apart); projects/single_point_of_truth/ spot/solids.py (geometry, dimension, random_rotation, ALL_FIGURES - read from its file, it needs only numpy); numpy; (stdlib) importlib, io, pathlib.
- **User intention:** "We need to set dehydration as a universal input" - a sound, a video and a 3-D volume as their change forms. (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.9).

### `warp2/ask/waiting.py` (131 lines)

Whether a person is waiting on this machine right now. One small file, one question, and a mark that cannot outlive the process that raised it.

- **Used by:** warp2/ask/window.py (raises the mark while a person's job runs), warp2/work/loop.py (stands down from its own training while it is up).
- **Uses:** warp2/record/processes.py (to tell a live window from a dead one), warp2/util.py.
- **User intention:** "it is fine if it spends the entire process if it is a user need just not if it is on its own work that should be split up." THE HALF THAT WAS MISSING. The machine's own work was split into rounds that hand the loop back, which is the second half of that sentence. The first half was never built: a user need may take the whole process — but it cannot take what the machine has already given to itself. MEASURED, 2026-09-12.

### `warp2/ask/window.py` (4,058 lines)

The user action centre: modern AI chat interface with past conversation browsing, project folders, inline image and video generation, and conversational reset.

- **Used by:** WARP3.bat, warp2/run.py (`ask`), warp2/ui/observer.py's ASK button, and a person double-clicking it.
- **Uses:** warp2/ask/{thread,talk,knowing,inbox,media,image_asks}.py, warp2/ui/theme.py (the cockpit's colours, read and not edited), warp2/store/store.py (`store_home` — the one definition of where the store lives), warp2/decide (the turn_kind action model, handed to Talk), warp2/chat_learning/speaker.py (who speaks each chat turn), warp2/record/all_stop.py (Stop: flag, then kill); stdlib tkinter.
- **User intention:** "We also need stuff for past conversations and folders for projects.

## Tests

- `warp2/ask/tests/__init__.py` - Package marker for the action centre's tests.
- `warp2/ask/tests/conftest.py` - Shared Tk fixture and project import paths for GUI tests.
- `warp2/ask/tests/test_a_busy_reader_is_not_a_failed_picture.py` - A round no reader could judge — busy or not there — is not counted as a failed picture, so it does not raise training's share of the machine.
- `warp2/ask/tests/test_a_part_turn_says_where_the_round_stands.py` - A picture turn that ends between parts judged nothing. It must say where the round stands, not "the readers scored it None" (BUILD_LOG 2497).
- `warp2/ask/tests/test_a_round_part_waits_on_the_memory_floor.py` - That a picture round reads the machine's memory floor before every part: under the floor no part starts, LowMemory is raised (until.py turns it into "more to do"), and the round's state still names the part that comes next.
- `warp2/ask/tests/test_a_torn_ledger_is_never_replaced.py` - The four learning ledgers, the taxonomy's two stores and the reactive policy file: a torn one stops the reader with the reason and stays as it is; it is never read as empty and then written over.
- `warp2/ask/tests/test_all_pictures.py` - The error lessons draw from every source in turn, each in its own order; the Eye's own drawings and files that are not pictures are left out; a restart goes on where it was; an empty source is passed by; new pictures join when the list is made again.
- `warp2/ask/tests/test_answer_codes_are_not_names.py` - A model that answers with an inside code ("#decide:_gate_accepts:_accept", "#types_of_dam", "#") gives no sub-concept names; words around it still do.
- `warp2/ask/tests/test_asking_for_things.py` - The four things a person can ask for, what each one becomes, and that asking survives the window being closed.
- `warp2/ask/tests/test_blank_picture.py` - A picture with nothing a person could see is read as blank (score 0); a picture with something in it is left to the vision readers.
- `warp2/ask/tests/test_blender_held_apart.py` - The fixed Blender faint set: five pictures, one per shape, from the end of the list; kept on disk so it never moves; never handed out for teaching; handed out for the faint reading; nothing held out while the source is small; and the faint flags filed per frame by source.
- `warp2/ask/tests/test_capabilities_and_personality.py` - Tests for project capability tracking, gap detection, image generation proposals, and the evolving personality system.
- `warp2/ask/tests/test_code_learning.py` - Tests for warp2/ask/code_learning.py.
- `warp2/ask/tests/test_concept_worth.py` - A concept that fires on the pictures it was named on has learned something; one that fires the same everywhere has not; one named on every picture tells nothing apart.
- `warp2/ask/tests/test_confirm_does_not_freeze.py` - The visual-learning ledger keeps claims, not samples: each attempt's generated sample is written to its own file and named by path, so the ledger stays small enough to read and write on every click.
- `warp2/ask/tests/test_conversations_as_intentions.py` - Tests that conversations are placed under user intentions at the loop pass known point, tagging things related to them via Overgraph, and triggering GUI/project revisions.
- `warp2/ask/tests/test_dataset_pictures_judged_honestly.py` - A dataset picture the readers refused is not taught as the subject; a read nobody could make (no reader running) is not a failed sample, so one outage never blocks a dataset; and only a person's yes gets the person's lift — not a dataset's label or the machine's own confirm.
- `warp2/ask/tests/test_dedup.py` - Verifies exact and perceptual difference hashing duplicate detection.
- `warp2/ask/tests/test_each_round_part_says_its_memory.py` - That every picture round part reports this process's private memory at its start and end, the growth, and how many pictures it took off the teach queue, under the same part name every round; and that the part's line in the thread says it.
- `warp2/ask/tests/test_every_reader_is_asked.py` - Every vision reader on the machine is asked — not the first two — and the wait on a silent reader is the read cost learned on this machine, never a flat 45 seconds.
- `warp2/ask/tests/test_eye_trainer_and_detached_chat.py` - Tests for the continuous Eye trainer ("train until it passes") and the detached, clean Action Centre chat interface.
- `warp2/ask/tests/test_image_queue_and_game_arena.py` - Tests for projects/game_builder/reference_game.py, warp2/ask/inbox.py, warp2/ask/media.py, warp2/ask/window.py.
- `warp2/ask/tests/test_image_removal_and_clean_chat.py` - Verifies that confirming or removing an image strips the large visual canvas from the chat paper while keeping the file stored safely in the gallery sidebar, with a clean "✓ Stored to Gallery" badge.
- `warp2/ask/tests/test_image_search_and_research.py` - Verifies multi-source image search, orientation and resolution filters, perceptual deduplication across search results, and subject research.
- `warp2/ask/tests/test_image_triage_and_chat_clean.py` - Unit test suite verifying: 1. Images are not rendered inline in the chat paper (transcript stays text-clean). 2. "I Don't Know" button exists on image review and enqueues to ImageTriageHandler. 3.
- `warp2/ask/tests/test_images_stay_out_of_the_chat.py` - The machine's own image practice is reported to the image feed, not the conversation, and the window takes it from there into the Confirmations panel only.
- `warp2/ask/tests/test_inbox_same_tick.py` - The same ask made twice in one clock tick is kept as two asks.
- `warp2/ask/tests/test_interactive_playable_games.py` - Comprehensive unit test suite for interactive playable retro games with dynamic control legend.
- `warp2/ask/tests/test_logic_learning.py` - Tests for warp2/ask/logic_learning.py.
- `warp2/ask/tests/test_logic_problems_are_checked.py` - The logic dataset (BUILD_LOG 1118): the same seed gives the same problems and another seed new ones; every valid side has no counter row and every invalid side has one; the two sides are worded alike; as a block the Eye is taught the valid side right and the invalid side wrong, with nothing but the words to tell them apart; and the logic step writes them each turn.
- `warp2/ask/tests/test_logic_rules_are_proven_by_truth_table.py` - A rule topic is proven by its own truth table (BUILD_LOG 1118): every rule holds on every row and its fallacy fails on one; a checker that called everything valid proves nothing; every rule is a real logic topic; CNF is proven by a converter that keeps truth and shape; the proof's text is the rule, its fallacy and the check; and the KG claim is backed for its own topic only.
- `warp2/ask/tests/test_math_learning.py` - Every hand-written maths proof holds and carries its own code; every proof name has its method; a pass proves a topic with a proof, says "no_proof" for one without, and keeps its own ledger apart from logic's.
- `warp2/ask/tests/test_model_learning.py` - Tests for warp2/ask/model_learning.py.
- `warp2/ask/tests/test_new_chat_and_features.py` - Verifies that starting a new conversation clears out the old transcript, archives past turns, and renders empty starter cards without being blocked.
- `warp2/ask/tests/test_normal_resolution_and_display.py` - Tests for normal resolution progression, 1:1 native canvas output, resolution-aware candidate drawing in picture_round, and window display.
- `warp2/ask/tests/test_online_concepts.py` - Tests for warp2/ask/online_concepts.py, warp2/ask/visual.py.
- `warp2/ask/tests/test_only_passed_pictures_are_taught.py` - Only pictures the readers judged and passed are taught as the subject, and at the score they were given — never a made-up 1.0 or a 3x boost a person did not give.
- `warp2/ask/tests/test_own_practice_keeps_to_its_turn.py` - The machine's own picture practice keeps to its turn: inside a turn it runs a round part by part, stops between parts when the turn is over, keeps where it stopped, and the next turn picks it up there.
- `warp2/ask/tests/test_painter_quality_is_retained.py` - existing measured painter errors survive the real save boundary.
- `warp2/ask/tests/test_parts.py` - That what the readers said was missing turns into parts that can be searched for, and that the words describing the complaint do not.
- `warp2/ask/tests/test_picture_datasets.py` - A dataset is used only where the subject is a label of its own; its pictures of the subject are added, confirmed by the dataset, and its other pictures under their own labels, taught beside the subject; each pull reads on from the last; a dataset its sample check keeps failing is not pulled from again; nothing is pulled twice; a round teaches every new picture and the taught ones weighed at least the mean.
- `warp2/ask/tests/test_picture_judge.py` - The judge part: a round that left the drawing worse than at its start puts the painter back when the held one draws better now; a round that left it better (or equal) keeps it; a round resumed with nothing held is only measured; a model that cannot be measured is passed through.
- `warp2/ask/tests/test_picture_side.py` - After its teach, a reference's one strongest other concept is taught in its own short part (among equal ones, one the readers said was missing); a model that cannot hand them back still teaches them all in its teach.
- `warp2/ask/tests/test_picture_size.py` - A size asked for in the words is read (width first; one number is a square), left out of the subject, and carried by the round: it teaches at it, draws at exactly it and is measured at it. No size asked for leaves everything as it was.
- `warp2/ask/tests/test_practice_choice.py` - The Eye practises real things it has pictures of, keeps one while it is getting better, and rests one that has stopped.
- `warp2/ask/tests/test_practice_names_its_subject.py` - The practice answer names the subject it practised, so the practice step (warp2/work/side/images.py) writes its training block and can confirm it.
- `warp2/ask/tests/test_practice_rests_but_never_drops_a_subject.py` - A subject that has stopped getting better is rested — others go — but its progress is kept and it comes back, resting longer each time it is still flat. It is never dropped before it passes.
- `warp2/ask/tests/test_practice_says_when_memory_stopped_it.py` - A practice turn stopped by the memory floor says so in its answer: centering practice stood at round 5 for days with no picture and no reason in its receipt (found 2026-11-01).
- `warp2/ask/tests/test_readers_see_a_real_picture.py` - When a confirmed real picture of the subject is in the ledger, the readers are handed it with the made picture so they can compare; with none, they are asked as before.
- `warp2/ask/tests/test_reference_worth.py` - That a searched reference is worth what the four readings say, that only what the reader passed may be trained on, and that the average reference still counts one.
- `warp2/ask/tests/test_self_confirmation.py` - Tests autonomous and user-directed self-confirmation for images & references.
- `warp2/ask/tests/test_subconcept_guessing.py` - The models guess a concept's types and parts; every guess is kept with who said it; guesses are registered as Eye networks, given pictures, and tried; a part is asked for its own parts; and the picture round's `parts` part does all this instead of skipping it.
- `warp2/ask/tests/test_subconcepts_are_trained_and_kept.py` - The subject's tried sub-concepts are trained in the round's block part on their own usable pictures (and saved with the round's checkpoint), least-trained first; a subject and its sub-concepts are never taught as "is not" each other.
- `warp2/ask/tests/test_taking.py` - What the runner does with a request taken from the inbox — here, a person's "not done, redo" reopening the task through the queue.
- `warp2/ask/tests/test_talking_to_the_warp.py` - The conversation held to what it promises: the facts answer first, a model only talks, and nothing reaches the store without a yes.
- `warp2/ask/tests/test_the_catalog_is_read_once_per_change.py` - The newest catalog picture for a subject is found as before; asked again with the catalog unchanged it is not read again; once the catalog changes, the new picture is found.
- `warp2/ask/tests/test_the_eye_trainer_needs_a_reader.py` - With no vision reader running, the eye trainer says "not judged" and neither draws nor trains; a score at the target with a reader saying the subject is not there is not a pass.
- `warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py` - Inside a lesson step the next clip was simply the next in the list, whatever the Eye's trees looked like. BUILD_LOG 2935: the labels take turns in the measure of how thin each label's concept's tree is.
- `warp2/ask/tests/test_the_next_reference_hashes_only_what_it_uses.py` - That the first usable confirmed reference is found by checking the rows that could be used, one at a time, not by hashing every picture; and that a picture whose bytes changed is still passed over.
- `warp2/ask/tests/test_the_round_verdict_stands.py` - The picture round's verdict is the verdict: make_project_image and the asked step pass it on unchanged, the status agrees with it, and nothing trained is reported as zero updates, not a made-up count.
- `warp2/ask/tests/test_the_window.py` - The window comes up, and stays up whatever it cannot reach.
- `warp2/ask/tests/test_the_window_says_where_it_stands.py` - That a person can see whether the warp is running and what it is on, that the halt they press is the halt every part of the tree honours, and that lifting it lifts it everywhere.
- `warp2/ask/tests/test_thread_writes_safely.py` - The conversation file is never emptied before a rewrite, and a turn added while another process holds the file waits for it instead of being lost.
- `warp2/ask/tests/test_until.py` - That it keeps going until a reader says yes, that each round goes after what the last one was told was missing, and that it never pretends.
- `warp2/ask/tests/test_video_and_search_go_through_the_loop.py` - Asking for a video or a search & research in the window only adds it to the work; the loop makes it on its own turn and shows it in the thread.
- `warp2/ask/tests/test_waiting.py` - That a person waiting is visible to the loop, that the mark cannot outlive the process that raised it, and that one window cannot lower another's.
- `warp2/ask/tests/test_what_still_asked_the_disk_asks_the_small_form.py` - The last places that asked the disk about a picture, each shown on a picture whose original has gone to deep storage: - a confirmed picture is put into the kept set from its own bytes when it has no file to move, and moved as before when it has; a name already in the kept set is never written over; - the duplicate finder still looks at a folder's sent pictures; - the kept set is walked by the keeping turn, so its pictures are kept small; - a picture kept small where it lay takes its small form with it into the kept set (BUILD_LOG 1606c); - pictures opened from FILES are counted by their folder, said from the state folder, so what does not read the small form yet is found by its number; a new picture in a folder the walk keeps is kept as it is opened (BUILD_LOG 1610c), so what is counted so is a folder the walk does not keep.
