# `projects/centering_image`

26 files of code (6,186 lines), 36 test files (3,545 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/centering_image/action_population.py` (567 lines)

The action population: gives the action side dedicated action networks for fundamental visual operations: 1. action:bounding_box  - spatial framing, box positioning, expansion/crop. 2. action:masking       - foreground/background isolation, part masks, feathering. 3. action:image_fill    - background leveling, contrast fill, flood interior. 4. action:contour_trace - perimeter outline drawing, Laplacian sharpening. 5. action:centering     - centroid translation, margin rebalancing. Each action network is an ActionPair with an executable image effect.

- **Used by:** projects/centering_image/generator.py, experiment.py, projects/centering_image/visual_operations.py.
- **Uses:** projects/behemoth_eye/eye/action_cycle.py, projects/behemoth_eye/eye/actions.py, projects/behemoth_eye/eye/activation.py (REST); PIL (Image, ImageFilter, ImageOps), numpy, torch.
- **User intention:** "what about simple operations like masking and bounding boxs image fill things like that. With new action networks"

### `projects/centering_image/concept_index.py` (199 lines)

The shared concept store. Research proposes candidate terms here; a candidate becomes a concept only when a reader, describing a real image, used that term. Concepts are shared across every subject, which is what lets a subject the model has never seen reuse what it already holds.

- **Used by:** projects/centering_image/research_source.py, projects/centering_image/research_curriculum.py, projects/centering_image/concept_seeding.py, projects/centering_image/tests/test_concept_index.py.
- **Uses:** projects/centering_image/concept_terms.py (Term, TermExtractor, word_terms), projects/centering_image/spaces.py (atomic); (stdlib) hashlib, json, time, pathlib, typing.
- **User intention:** "Hold a persistent model for every concept" and produce "new kinds of images from research". Which words are concepts is not written down here as a list — it is measured, by asking whether a vision reader ever used the word while looking at a real image. That is why no filter of unwanted words exists in this project: the design removes the need for one.

### `projects/centering_image/concept_population.py` (31 lines)

The persistent population of concept models for image generation and representation. Bridges to the native Behemoth Eye ConceptBook and PopNet architecture.

- **Used by:** projects/centering_image/concept_recurrence.py, generator.py.
- **Uses:** projects/behemoth_eye/pairs/pop_net.py, projects/behemoth_eye/eye/tags.py, projects/behemoth_eye/eye/eye.py.
- **User intention:** "Hold a persistent model for every concept, so that what the data passes through is a population of concepts rather than one network per output role."

### `projects/centering_image/concept_recurrence.py` (32 lines)

Attach the population's outputs onto the data and pass the enriched data back through the SAME population, carrying each attachment forward, until the population stops firing. Bridges to native Behemoth Eye TagLayer and ActionCycle.

- **Used by:** projects/centering_image/generator.py, experiment.py.
- **Uses:** projects/behemoth_eye/eye/tags.py, projects/behemoth_eye/eye/action_cycle.py.
- **User intention:** "Attach the population's outputs onto the data and pass the enriched data back through the SAME population, carrying each attachment forward, until the population stops firing. The rotation is the mechanism and not an optimisation: nothing reaches the master until it has settled."

### `projects/centering_image/concept_seeding.py` (68 lines)

The join between research and what learns from it. Every concept research has grounded is a member from that moment, and one subject becomes the data it is made of — its concepts, carried as attachments.

- **Used by:** projects/centering_image/experiment.py, projects/centering_image/tests/test_concept_seeding.py.
- **Uses:** projects/centering_image/concept_index.py (ConceptIndex, concept_tag); (stdlib) typing.
- **User intention:** "Shared concepts that compose" — a subject the model has never seen must be able to reuse the concepts it already holds. 2026-09-19: the Eye's concept population was taken out with the other Eye parts. Members are kept here as names until the Eye is rebuilt; the pictures themselves are learned by pairs of pop networks.

### `projects/centering_image/concept_separation.py` (362 lines)

Concept separation analytics, disentanglement scoring, and regular score updating across training datasets and visual references.

- **Used by:** continuous loop, visual learning, dataset curator, readers.
- **Uses:** concept_terms (discover_known_datasets, tag_and_attach_concepts), spaces (atomic).
- **User intention:** "when ever data is got for a dataset or training it should have the models try to see if can be attached to any known dataset. This should be done with tags on the data. This should include things is does not have datasets for to act as a preimptive measure. So if getting images for a cat and the reader or readers see anything else in that image it should be tagged with it with its cofidence score. This will act as data for later concept sepration and these scores should be updated reguarly."

### `projects/centering_image/concept_terms.py` (414 lines)

Turns raw research text — a Commons title, object name, description or category string, or a reader's caption of a real image — into candidate concept terms. It carries no topic knowledge and no list of unwanted subjects: every term the text contains is proposed, and nothing here decides which of them is a concept.

- **Used by:** projects/centering_image/concept_index.py, projects/centering_image/research_source.py, projects/centering_image/tests/test_concept_terms.py.
- **Uses:** (stdlib) html, re, dataclasses, typing.
- **User intention:** "training on being able to produce new kinds of images from research." Research is where new concepts come from, so this is the door research text comes through. A hand-written list of junk words would be a hard limit standing in for a judgement; the judgement belongs to the readers, which is why this part only proposes and concept_index.py decides.

### `projects/centering_image/controller.py` (56 lines)

Explicit runner start/pause/resume/stop commands outside GUI rendering.

- **Used by:** gui.py.
- **Uses:** experiment.py subprocess, monitor.py, local per-run request files.
- **User intention:** Watch and control the continuous training process in the normal interface.

### `projects/centering_image/curriculum.py` (141 lines)

Progressive image standards and spaced fresh-output reviews.

- **Used by:** experiment.py, curriculum tests; state travels with model checkpoints.
- **Uses:** stdlib only.
- **User intention:** Improve image standards over time and retrain earlier things over time.

### `projects/centering_image/dedup.py` (28 lines)

_(no description in its header)_


### `projects/centering_image/experiment.py` (779 lines)

Bounded generate/read/train curriculum with search recovery and durable evidence.

- **Used by:** controller.py, CLI, training tests.
- **Uses:** projects/behemoth_eye/eye/warp_pictures.py (EyePictures — the WARP's one Eye), generator.py, readers.py, reader_call.py, trainer.py, image_search.py, monitor.py, research_source.py, research_curriculum.py, concept_index.py; and, for a run on the live state, WARP3's warp2/projects/{acting,runs}.py, warp2/record/pathway.py and warp2/store/store.py (warp_hand).
- **User intention:** Keep generating and training until a tag passes, then move on; give up after recovery fails. research is what supplies new kinds of images. A new subject is researched before its first attempt, every reader observation grounds concepts, and the next subject is chosen from grounded concepts rather than from the written SUBJECTS list.

### `projects/centering_image/file_io.py` (14 lines)

Atomic replacement resilient to brief Windows reader or sync locks.


### `projects/centering_image/firing_rule.py` (53 lines)

Situational firing rule: decide, per situation, what counts as firing and what makes a concept stop firing once its output has been attached — measured from what is in front of it rather than read off a constant. Bridges to native Behemoth Eye TaskEffectGuard.

- **Used by:** projects/centering_image/concept_recurrence.py, generator.py.
- **Uses:** projects/behemoth_eye/pairs/task_guard.py, projects/behemoth_eye/eye/tags.py.
- **User intention:** "It should depend on the situation." A fixed pass count, a convergence threshold or an energy budget would each be a hard limit standing in for the judgement, which is the thing this exists to remove.

### `projects/centering_image/generator.py` (86 lines)

Build image generation using the Eye model structure so centering training can be tested.

- **Used by:** projects/centering_image/experiment.py projects/centering_image/tests/test_concept_seeding.py projects/centering_image/tests/test_curriculum.py projects/centering_image/tests/test_research_source.py projects/centering_image/tests/test_retry.py projects/centering_image/tests/test_searched_images_reader_and_tags.py projects/centering_image/tests/test_spaces.py projects/centering_image/tests/test_training.py
- **Uses:** hashlib typing
- **User intention:** Build image generation using the Eye model structure so centering training can be tested. (from: stated) used by: the centering image generation pipeline uses: the Eye model structure to project concept activations user intention notes: Build image generation using the Eye model structure so centering training can be tested.

### `projects/centering_image/gui.py` (742 lines)

Native live observer of image attempts, reader evidence, research and training.

- **Used by:** run_gui.pyw, python gui.py, tests/test_monitor.py.
- **Uses:** monitor.py, tkinter; optional Pillow for resized image previews.
- **User intention:** Give the project a normal GUI that tells the user what it is doing. the research side of the generation system belongs in this window too — what research read, which concepts it grounded, and why the next subject was chosen. And an image is shown only when every reader recognised it at 100%; when it is withheld the run's reason appears where the image would have been.

### `projects/centering_image/image_search.py` (412 lines)

Multi-source reference acquisition with duplicate filtering and research options. Found pictures are kept at full size.

- **Used by:** projects/centering_image/experiment.py; warp2/ask/media.py, visual.py, eye_trainer.py, dedup.py; warp2/train/dataset_curator.py; and their tests.
- **Uses:** Wikimedia Commons API, Wikipedia API, Openverse API, Pillow, stdlib.
- **User intention:** "and we need more options for image search and research." "there needs to be a system to look for ducplicates" And references at full resolution (2026-10-09, fix 3.9, check B12).

### `projects/centering_image/master_handoff.py` (47 lines)

Master handoff: send the settled result to the master ONCE, after the population has stopped firing. Bridges to native Behemoth Eye.

- **Used by:** projects/centering_image/generator.py, experiment.py.
- **Uses:** projects/behemoth_eye/eye/eye.py.
- **User intention:** "Send the settled result to the master ONCE, after the population has stopped firing. This is where the single handoff gets built and measured before the Eye relies on it."

### `projects/centering_image/monitor.py` (111 lines)

One snapshot contract between the training runner and its observer.

- **Used by:** gui.py, future experiment runner, tests/test_monitor.py.
- **Uses:** stdlib json, pathlib, datetime, os, tempfile.
- **User intention:** Show what the project is actually doing, using recorded evidence.

### `projects/centering_image/reader_call.py` (58 lines)

One streamed chat call to the local model service. The answer arrives in pieces, and the wait applies between pieces: a model that is still writing is never cut off, and one that has gone silent is. A done marker finishes the reply without waiting for socket closure. Hands back the whole text, the token chances when the service gives them, and why it stopped ("length" means it ran out of room).

- **Used by:** projects/centering_image/readers.py (OllamaReader — every question a vision reader is asked).
- **Uses:** stdlib json, urllib.request.
- **User intention:** "model calls must have no time out, just a check that the model is still running." And 2026-10-09: "ok lets get it done" — fix 3.8 of claude/warp2_fix_plan_2026_10_09.md (check F4: a reader got a flat 45 s for its whole answer).

### `projects/centering_image/readers.py` (736 lines)

The readers that look at a made picture and say whether it shows the subject: OllamaReader (a local vision model; with none running a picture is "not judged"), and the rules that turn their answers into one verdict — combine, is_competent, is_reasonable_degree, fully_recognised, test_searched_image.

- **Used by:** projects/centering_image/experiment.py, curriculum.py, gui.py, research_source.py; projects/behemoth_eye/eye/heads/__init__.py, eye/heads/registry.py; warp2/ask/picture_round.py, visual.py, media.py, eye_trainer.py, picture_datasets.py; warp2/train/dataset_curator.py; warp2/work/side/images.py and warp2/ask/window.py (measured_at); and their tests.
- **Uses:** projects/centering_image/reader_call.py (streamed calls), yes_chance.py (the question and its score), concept_terms.py, visual_operations.py; the local model service.
- **User intention:** a picture passes only when it really shows what was asked (2026-10-08: the "passed" cat was a brown blur). 2026-10-09, "ok lets get it done" — fixes 3.1, 3.2, 3.3, 3.4, 3.8 of claude/warp2_fix_plan_2026_10_09.md: every reader must answer and none may say the subject is not there; the score is the reader's own chance of "yes", and it compares with a real picture when there is one; no reader means not judged; no fixed time or room for a reader's answer.

### `projects/centering_image/research_curriculum.py` (188 lines)

Chooses the next subject from what research has grounded rather than from a written list. A proposal is a combination of concepts the model already holds that has never been a subject before, ranked by how much of it the model already holds.

- **Used by:** projects/centering_image/experiment.py, projects/centering_image/tests/test_research_curriculum.py.
- **Uses:** projects/centering_image/concept_index.py (ConceptIndex); (stdlib) dataclasses, typing.
- **User intention:** "training on being able to produce new kinds of images from research." A new kind of image is a combination that has not been seen, made of parts that have. The fixed SUBJECTS list is the hard limit this removes: what can be learned next stops being something a person typed in.

### `projects/centering_image/research_source.py` (166 lines)

One research pass on one subject: fetch reference images with their original text, strip the transport that Commons wraps that text in, and propose every term the text contains to the shared concept index. It grounds nothing — grounding needs a reader looking at an image.

- **Used by:** projects/centering_image/experiment.py, projects/centering_image/research_curriculum.py, projects/centering_image/tests/test_research_source.py.
- **Uses:** projects/centering_image/image_search.py (CommonsSearch), projects/centering_image/concept_terms.py (TermExtractor), projects/centering_image/concept_index.py (ConceptIndex); (stdlib) re, time, pathlib, typing.
- **User intention:** "training on being able to produce new kinds of images from research." Research runs because a subject is new, not because training has already failed on it, so this part is callable before the first attempt.

### `projects/centering_image/spaces.py` (85 lines)

Durable per-subject image spaces and a user request/feedback inbox.

- **Used by:** experiment.py, gui.py, controller.py.
- **Uses:** stdlib JSON and atomic file replacement; native tag identities.
- **User intention:** Each thing has its own image space, history, feedback and pace.

### `projects/centering_image/trainer.py` (137 lines)

Persistent accumulated training block with exposure-aware weighting.

- **Used by:** experiment.py; reusable with model adapters implementing train_example.
- **Uses:** stdlib json, math, hashlib, pathlib.
- **User intention:** Train on all generated attempts, weighted against previous training.

### `projects/centering_image/visual_operations.py` (582 lines)

Unified visual operations engine extracting what visual models and image-processing pipelines do to images, turning every operation into training signals: 1. Spatial Centering & Bounding: - Centroid (cx, cy), bounding box [ymin, xmin, ymax, xmax], offset from center (dx, dy), and framing coverage. 2. Contours & High-Frequency Edges: - Sobel/Laplacian gradient energy, edge density, contour sharpness, separating blurry noise from crisp geometric forms. 3. Figure-Ground Segmentation: - Silhouette extraction, foreground/background contrast, mask compactness. 4. Multi-Scale Frequency Decomposition: - Low-frequency (color tones & mass), mid-frequency (shape outlines), high-frequency (fine details, fur, whiskers). 5. Anatomical Part Alignment: - Spatial vertical/horizontal distribution matching domain anatomy. 6.

- **Used by:** projects/centering_image/readers.py, trainer.py, curriculum.py, warp2/ask/picture_round.py, warp2/ask/visual.py.
- **Uses:** PIL (Image, ImageFilter, ImageStat), numpy, math, pathlib.
- **User intention:** "Lets get some some system to learn all of the other things that visual models do to images to have all of that act as training through centering training or what ever is best to have the systems improve."

### `projects/centering_image/yes_chance.py` (92 lines)

The question every reader is asked about a picture — does it show the subject, yes or no — and how its answer is read: the reader's own chance of "yes" from the token chances the model service gives, and the word it answered. A reader's chance of "yes" is its score (VQAScore).

- **Used by:** projects/centering_image/readers.py (OllamaReader — the score of every reader, and its comparison with a real picture).
- **Uses:** stdlib math, re.
- **User intention:** "ok lets get it done" — fix 3.2 of claude/warp2_fix_plan_2026_10_09.md. The score was a number the model wrote in free text, or for a caption model whether the subject's word appeared ("Hard to tell if there is a cat" scored 1.0; check B3). Method: Lin et al. 2024, arXiv 2404.01291 (VQAScore).

## Tests

- `projects/centering_image/tests/conftest.py` - 
- `projects/centering_image/tests/small_model.py` - A picture model at 4 pixels a side, with its Eye in a folder of its own, for tests.
- `projects/centering_image/tests/test_a_failed_reader_says_what_it_said.py` - A reader that gives no score and no yes or no fails, as before — but its error now quotes what it did say, how many token chances came back and the first token's options, so a reader failing for weeks shows why in the record.
- `projects/centering_image/tests/test_a_finished_reader_does_not_wait_for_stream_close.py` - a completed model reply returns without waiting for the HTTP stream to close.
- `projects/centering_image/tests/test_a_verdict_names_its_judge.py` - Every reader verdict carries its judge: the model name and a short hash of the questions it was asked. A changed question is a changed judge; the panel's evidence lists the judges that sat.
- `projects/centering_image/tests/test_action_population.py` - Tests for ActionPopulation and visual action networks.
- `projects/centering_image/tests/test_concept_index.py` - What admits a concept, and what it means for concepts to be shared.
- `projects/centering_image/tests/test_concept_seeding.py` - Every grounded concept gets its persistent pair, and one subject is presented to the population as the concepts it is made of.
- `projects/centering_image/tests/test_concept_separation_and_tagging.py` - Verifies: 1. Concepts visible in data are tagged with confidence scores. 2. Concepts matching known datasets are attached. 3. Concepts without datasets are tagged preemptively with confidence scores. 4.
- `projects/centering_image/tests/test_concept_store_written_once_per_update.py` - An observation recorded with save=False is kept in memory and written with the next save, not on its own (update_all rewrote the whole store per sample; the practice turn's late dumps were inside that write).
- `projects/centering_image/tests/test_concept_terms.py` - Term extraction is tested against real research text, not invented text.
- `projects/centering_image/tests/test_curriculum.py` - User intention
- `projects/centering_image/tests/test_display_rule.py` - An image reaches the window only when every reader recognised it at 100%; anything less is still generated, read, kept and trained on.
- `projects/centering_image/tests/test_experiment_pathway.py` - Tests that CENTERING_IMAGE's Run can execute its stages through the ProjectHand pathway door, automatically creating journal actions and durable store facts.
- `projects/centering_image/tests/test_gui.py` - 
- `projects/centering_image/tests/test_monitor.py` - Exercise publication, bad/stale state, image containment and real Tk rendering.
- `projects/centering_image/tests/test_no_reader_is_not_judged.py` - With no vision reader running, a picture is "not judged" — never passed. The stand-in that scored any picture with some variance at 0.75–0.85 ("Depicts 'cat' with clear structure") is gone.
- `projects/centering_image/tests/test_one_honest_verdict.py` - A made picture is approved only when every reader answered, no reader said the subject is not there, and the scores clear the bar; "progress" lowers the bar only when the drawing really got better.
- `projects/centering_image/tests/test_only_passed_drawings_are_taught.py` - A drawing goes into the training block — where any score above nought is taught as "this is the subject" — only when the readers passed it.
- `projects/centering_image/tests/test_reader_compares_with_a_real_picture.py` - Given a real picture of the subject, a reader is also asked whether the made picture shows the same kind of thing — both pictures side by side — and a "no" there counts as the reader saying the subject is not there.
- `projects/centering_image/tests/test_reader_cut_off_reply.py` - A reader's JSON reply that was cut off before the end keeps the score the reader gave. The reply below is the real one from 2026-10-08 that turned a score of 0.0 into a "passed" cat at 1.0.
- `projects/centering_image/tests/test_reader_yes_chance.py` - A reader's score is its own chance of "yes" to "does this picture show the subject" — not a number written in free text, and never whether the subject's word appears in a caption.
- `projects/centering_image/tests/test_readers.py` - bring a test up to a rule it was made before
- `projects/centering_image/tests/test_references_at_full_size.py` - A found reference is kept at the size it was published — not a 384 px Commons thumbnail, not cut down to 768 px, and not dropped for being over 8 MB.
- `projects/centering_image/tests/test_research_curriculum.py` - The next subject is a combination of held concepts that has never been a subject, chosen by measured evidence rather than a written list.
- `projects/centering_image/tests/test_research_pathway.py` - A whole run researches a new subject before attempting it, grounds concepts from what the readers said, chooses the next subject from those concepts, and publishes all of it for the interface window.
- `projects/centering_image/tests/test_research_source.py` - One research pass reads real reference text and proposes from it.
- `projects/centering_image/tests/test_retry.py` - Regression tests for file locks and persistent 100%-reader training queues.
- `projects/centering_image/tests/test_searched_images_reader_and_tags.py` - Verifies that searched images are tested by vision readers, that rich concept and attribute tags are extracted from observations and metadata, and that tags are retained for later training in both the formed tag and TrainingBlock.
- `projects/centering_image/tests/test_spaces.py` - Verify continuous learning, image-specific feedback, requests and separate subject pace.
- `projects/centering_image/tests/test_subject_proposal_waits_on_silence.py` - Asking a model for a new subject to draw streams the answer and waits only while the model is silent — no flat 30 s — and an answer that ran out of room is asked again with more.
- `projects/centering_image/tests/test_the_reader_turns_away_what_does_not_match.py` - The refusing half of the searched-image check. The passing half is covered by test_searched_images_reader_and_tags.py; nothing covered what happens when a reference does NOT match, which is the half that decides what gets trained on.
- `projects/centering_image/tests/test_the_sharpening_pass_finds_the_eye.py` - The sharpening pass after each picture loads and runs with the search path a watcher restart gives the warp (the tree, centering_image and behemoth_eye folders — not projects/), where `behemoth_eye` alone is not a name Python can find.
- `projects/centering_image/tests/test_trainer.py` - 
- `projects/centering_image/tests/test_training.py` - Verify learning, replay weighting, checkpoint continuity and bounded curriculum paths.
- `projects/centering_image/tests/test_visual_operations.py` - Tests for VisualOperationsAnalyzer and operational training feedback.
