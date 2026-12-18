# What the knowledge graph says it was asked to do

Read out of the store by `bench/graph_page.py`. Each project and area is a set of facts in the graph; "what was asked" is the owner's stated intention, which the gate checks every artifact against. "On disk" is whether the artifact exists; "met" is whether the record shows who built it or what proves it.

**64 projects.**

## Adaptive layers by attention

**Asked for:** A prototype exploring adaptive layers driven by attention. Registered in the KG now; its information will be dehydrated into the ledger on Windows.

0 areas, 0 with their artifact on disk, 0 with their intention met.


## BEHEMOTH_EYE

**Asked for:** Data goes to a population of concept models — a model for every concept. Their outputs are attached to the data, and the enriched data is fed back through the SAME population until it stops firing. Only then does the result go to the master, and from there to an action population of the same shape with its own feedback loop, and then out.

12 areas, 12 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| action population | Give the action side the same structure as the concept side: a population of action models the master's result passes through, with its own attach-and-refeed loop, and only then the output. The action boundary still defaults to no action families, so the cycle is PLANNED on both counts. | `projects/behemoth_eye/eye/action_cycle.py` | yes |  |
| architecture audit | Run the eye's own canonical architecture audit and report, for every pair family, training method, cycle, shared mechanism and lifecycle contract, whether its runtime is planned, structure-only, partial or proven — so that the eye's build work comes from the eye's own executable source of truth rather than from anybody's guess about what it needs. | `projects/behemoth_eye/eye/tests/test_tensegrity_and_warp_eye.py` | yes |  |
| concept population | Hold a persistent model for every concept, so that what the data passes through is a population of concepts rather than one network per output role. Built on pair_registry, which already keeps models per tag identity. | `projects/behemoth_eye/pairs/pop_net.py` | yes |  |
| concept recurrence | Attach the population's outputs onto the data and pass the enriched data back through the SAME population, carrying each attachment forward, until the population stops firing. The rotation is the mechanism and not an optimisation: nothing reaches the master until it has settled. The manifest names it `attachment_and_refeed` and declares it PLANNED, because nothing in this tree does it. | `projects/behemoth_eye/eye/tags.py` | yes |  |
| firing rule | Decide, per situation, what counts as firing and what makes a concept stop firing once its output has been attached — measured from what is in front of it rather than read off a constant. Andrew, 2026-09-07: "It should depend on the situation." A fixed pass count, a convergence threshold or an energy budget would each be a hard limit standing in for the judgement, which is the thing this exists to remove. Absence of new contributions is not absence of activation: a stable nonzero output is not silence. The manifest names it `situational_firing_rule`; ENERGY_FLOOR is no longer what ends a cycle and now only decides what an action can afford. | `projects/behemoth_eye/pairs/task_guard.py` | yes |  |
| held out delta | Measure what a proposed pair actually changed against data it was not trained on, and let that measurement — not the training loss and not the model's own report — decide whether the creation cycle promotes the pair or rolls it back, publishing the receipt either way. | `projects/behemoth_eye/eye/growing.py` | yes |  |
| master gate | Give the single active master pair the everything-model duty: it is trained whenever anything else on this machine is used or changed, and it gates the stabilised prime space for every activation that follows, so that one thing carries what the whole machine has learned and every other part passes through it. | `projects/behemoth_eye/eye/prime_space.py` | yes |  |
| master handoff | Send the settled result to the master ONCE, after the population has stopped firing. The activation cycle now reads that way: the master comes after the refeed and the firing judgement, not at phase five of a loop that recirculates. | `projects/behemoth_eye/eye/eye.py` | yes |  |
| streaming cycle | Take formed nested tags into the training cycle as a continuous stream rather than in chunks, translating the chunk into an exact weighting by holding the gradient average's half-life constant in tags seen instead of in steps, with no gradient accumulation and no batch-dependent normalisation anywhere. | `projects/behemoth_eye/eye/tensegrity/trainer.py` | yes |  |
| tag bridge | Give the eye the four things it still reaches into the OLD warp package for — exact canonical encoding, whether a relation is one-way, whether a relation is known at all, and the sheaf's glued and locally-true sections — reading them from WARP2's own store instead, so that apex/core imports and runs in this tree at all. Until this exists the eye cannot be imported, cannot be tested, and cannot be asked what it is missing. | `projects/behemoth_eye/eye/heads/tag_tokens.py` | yes |  |
| teacher routing | Learn to write code by routing each task to exactly one chosen coder already on this machine and being graded by it while generating, never by averaging several of them into one signal, because averaging teachers that disagree was measured to make a small student monotonically worse; the choice of teacher and the outcome are both recorded. | `projects/behemoth_eye/eye/training/stages.py` | yes |  |
| warp_internal_model_bridge | make BEHEMOTH_EYE the primary internal model interface for WARP: accept multimodal inputs and context, run concept recurrence, master gating, activation, governed action, and return a receipt-bearing report | `projects/behemoth_eye/eye/warp_eye.py` | yes |  |

## CENTERING_IMAGE

**Asked for:** Test centering training through image generation using the Eye structure; combine partial reader evidence and derived differences, measure learning, and return reusable components to the Eye. Provide a live GUI showing actual activity.

10 areas, 10 with their artifact on disk, 1 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| Centering training | Train model parameters on its generated attempts and reader evidence toward a declared passing accuracy. | `projects/centering_image/trainer.py` | yes |  |
| Experiment interface | Give the user a responsive GUI showing real current activity, generated images, reader evidence, measurements, and run history. | `projects/centering_image/gui.py` | yes | yes |
| Image model | Build image generation using the Eye model structure so centering training can be tested. | `projects/centering_image/generator.py` | yes |  |
| Measured experiments | Run reproducible image centering experiments and compare learning against controls and independent evaluation. | `projects/centering_image/experiment.py` | yes |  |
| Reader evidence | Collect partial reader observations and derive and combine differences for centering training. | `projects/centering_image/readers.py` | yes |  |
| action population | Give the action side the same structure as the concept side: a population of action models the master's result passes through, with its own attach-and-refeed loop, and only then the output. Built here against images, where the output is a thing that can be looked at. | `projects/centering_image/action_population.py` | yes |  |
| concept population | Hold a persistent model for every concept, so that what the data passes through is a population of concepts rather than one network per output role. generator.py today projects a formed subject tag straight into one NetworkPair per RGB pixel channel and uses no population at all. | `projects/centering_image/concept_population.py` | yes |  |
| concept recurrence | Attach the population's outputs onto the data and pass the enriched data back through the SAME population, carrying each attachment forward, until the population stops firing. The rotation is the mechanism and not an optimisation: nothing reaches the master until it has settled. It exists nowhere yet — not here and not in the Eye — so this is where it gets built first. | `projects/centering_image/concept_recurrence.py` | yes |  |
| firing rule | Decide, per situation, what counts as firing and what makes a concept stop firing once its output has been attached — measured from what is in front of it rather than read off a constant. Andrew, 2026-09-07: "It should depend on the situation." A fixed pass count, a convergence threshold or an energy budget would each be a hard limit standing in for the judgement, which is the thing this exists to remove. Absence of new contributions is not absence of activation: a stable nonzero output is not silence. Measured against real reader evidence, where a stable output and a silent one can actually be told apart. | `projects/centering_image/firing_rule.py` | yes |  |
| master handoff | Send the settled result to the master ONCE, after the population has stopped firing. This is where the single handoff gets built and measured before the Eye relies on it. | `projects/centering_image/master_handoff.py` | yes |  |

## Holographic Input

**Asked for:** A prototype exploring holographic input representations. Registered in the KG now; information dehydrated into the ledger on Windows.

0 areas, 0 with their artifact on disk, 0 with their intention met.


## Master

**Asked for:** The everything-model: a very small controller over every model on this machine, trained whenever anything else is used, grown only when proven necessary, fed by a stream. See docs/MASTER_BUILD_PLAN.md and docs/research/14_THE_MASTER.md.

14 areas, 14 with their artifact on disk, 2 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| batches | Hold the named permanent training sets — one master and one for each specialty — that accumulate and are never replaced, because accumulating rather than replacing is what bounds the error of a system that trains on its own output forever; build the master set by taking turns across the specialty sets under stated quotas rather than by pooling their scores. | `projects/master/batches.py` | yes |  |
| confidence | Produce the confidence number attached to everything the master learns, taking it from the verifier's own outcome first and from agreement across samples second, never from the model's own report of how sure it is; keep it in monotone bins and refit those bins against a held-out calibration set that is never trained on. | `projects/master/confidence.py` | yes | yes |
| curriculum | Hold the stages the master learns in order and decide when each is passed, ordered by how well a stage can be checked rather than by how hard it is: the machine, the tree and the record can be checked exactly and are learned until right; the gate and routing are checked by running something; the open web has no trusted check and is learned once. | `projects/master/curriculum.py` | yes |  |
| negatives | Keep every failed attempt in a store of its own, never as training text, admitting only the near misses that compiled and ran and failed an assertion; and serve them for exactly three things — training the verifier, a binary pass-or-fail preference signal, and mistake-correction examples that train as positives. | `projects/master/negatives.py` | yes |  |
| nest | One small set of weights that serves several capacity sizes nested inside each other, smallest first, so that all sizes together cost the memory of the largest alone and choosing a larger one is free and reversible; batch-independent normalisation only, because the master is fed by a stream one sample at a time. | `projects/master/nest.py` | yes |  |
| repetition | Say how many times a fixed set may be trained on before the returns vanish and the damage starts, hold the default at four passes, detect saturation from the training accuracy rather than assuming it, and keep an out-of-distribution evaluation that is never in any set so the cost of repeating is visible. | `projects/master/repetition.py` | yes |  |
| replay | Keep what the master has already learned from being lost when it learns something new: a replay buffer sampled back into training, a consolidation phase that buys back most of replay's cost, and a calibration set held entirely apart and never trained on. | `projects/master/replay.py` | yes | yes |
| selection | Decide what is admitted to a set from the three things this machine already produces free and that cannot go stale: whether it passed execution, whether the set still covers every difficulty band and every specialty, and how often the model has forgotten it — never by estimating how much an example moves the model, which was measured worse than embedding similarity at this exact scale and stale within one training cycle. | `projects/master/selection.py` | yes |  |
| selector | Watch each concept's uncertainty as a running average, and when it stays high for long enough, reserve a larger capacity slice for that concept and let a governed stage commit it; record beside every choice what a fixed schedule would have chosen instead, so the trigger can be judged against the alternative it claims to beat. | `projects/master/selector.py` | yes |  |
| stream | Train the master from a continuous stream rather than in chunks, translating the chunk into an exact weighting by holding the gradient average's half-life constant in tokens instead of in steps, so that the same tokens produce the same learning at any micro-batch size, with no gradient accumulation anywhere. | `projects/master/stream.py` | yes |  |
| teachers | Learn what the models already on this machine know by routing each task to exactly one chosen teacher and being graded by it while generating, never by averaging several teachers into one signal, because averaging teachers that disagree was measured to make a small student monotonically worse. | `projects/master/teachers.py` | yes |  |
| trust | Measure how much each evaluator's verdict counts, from its own record of false passes and false fails, so that a verifier which passed work later shown to be wrong loses weight; execution gates every judgement and a model judge may only speak after execution has already passed. | `projects/master/trust.py` | yes |  |
| until | Keep training the master on one thing until the evaluator passes it or the attempts are spent, then escalate and say why; carry every failed attempt back in with its confidence and its tags; and when no evaluator can be trusted, degrade to training once instead of looping. | `projects/master/until.py` | yes |  |
| veracity | Score a claim learned from online research on a signed scale from -1 to +1: cluster the evidence into independent groups, take the strongest of each cluster and never sum within one, saturate the mass so the tenth corroboration adds nothing, clamp a contested claim toward zero, decay a stale claim toward zero and never toward -1, and cap the result at +0.70 and -0.85 so that certainty is unreachable from the open web by construction. | `projects/master/veracity.py` | yes |  |

## MiniAPEX

**Asked for:** A compact APEX prototype. Its information is stored dehydrated in the KG; this card is the readable face.

0 areas, 0 with their artifact on disk, 0 with their intention met.


## UHE

**Asked for:** A prototype system (UHE). Registered in the KG now; its information will be dehydrated into the ledger on Windows.

0 areas, 0 with their artifact on disk, 0 with their intention met.


## eye_

**Asked for:** Make the WARP's Eye able to do — what models trained for do: . Why: the Eye cannot take this task's data yet: the hub was not reached: TimeoutError: The read operation timed out; passed over: .

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye/check.py` |  |  |
| input | read the input of examples from the task's datasets into pieces the Eye's heads can take | `projects/eye/input.py` |  |  |
| part | the Eye's part for : learn from the task's datasets and answer the way models trained for answer | `projects/eye/part.py` |  |  |

## eye_any_to_any

**Asked for:** Make the WARP's Eye able to do Any-to-Any — what models trained for Any-to-Any do: Any-to-any models can understand two or more modalities and output two or more modalities.. Why: the Eye cannot take this task's data yet: OpenMOSS-Team/OmniAction: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Any-to-Any part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_any_to_any/check.py` |  |  |
| input | read the input of Any-to-Any examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_any_to_any/input.py` |  |  |
| part | the Eye's part for Any-to-Any: learn from the task's datasets and answer the way models trained for Any-to-Any answer | `projects/eye_any_to_any/part.py` |  |  |

## eye_audio_classification

**Asked for:** Make the WARP's Eye able to do Audio Classification — what models trained for Audio Classification do: Audio classification is the task of assigning a label or class to a given audio. It can be used for recognizing which command a user is giving or the emotion of a statement, as well as identifying a speaker.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Audio, List, Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Audio Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_audio_classification/check.py` |  |  |
| input | read the input of Audio Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_audio_classification/input.py` |  |  |
| part | the Eye's part for Audio Classification: learn from the task's datasets and answer the way models trained for Audio Classification answer | `projects/eye_audio_classification/part.py` |  |  |

## eye_audio_text_to_text

**Asked for:** Make the WARP's Eye able to do Audio-Text-to-Text — what models trained for Audio-Text-to-Text do: Audio-text-to-text models take both an audio clip and a text prompt as input, and generate natural language text as output. These models can answer questions about spoken content, summarize meetings, analyze music, or interpret speech beyond simple transcription. They are useful for applications that combine speech understanding with reasoning or conversation.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Audio-Text-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_audio_text_to_text/check.py` |  |  |
| input | read the input of Audio-Text-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_audio_text_to_text/input.py` |  |  |
| part | the Eye's part for Audio-Text-to-Text: learn from the task's datasets and answer the way models trained for Audio-Text-to-Text answer | `projects/eye_audio_text_to_text/part.py` |  |  |

## eye_audio_to_audio

**Asked for:** Make the WARP's Eye able to do Audio-to-Audio — what models trained for Audio-to-Audio do: Audio-to-Audio is a family of tasks in which the input is an audio and the output is one or multiple generated audios. Some example tasks are speech enhancement and source separation.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Audio, Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Audio-to-Audio part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_audio_to_audio/check.py` |  |  |
| input | read the input of Audio-to-Audio examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_audio_to_audio/input.py` |  |  |
| part | the Eye's part for Audio-to-Audio: learn from the task's datasets and answer the way models trained for Audio-to-Audio answer | `projects/eye_audio_to_audio/part.py` |  |  |

## eye_automatic_speech_recognition

**Asked for:** Make the WARP's Eye able to do Automatic Speech Recognition — what models trained for Automatic Speech Recognition do: Automatic Speech Recognition (ASR), also known as Speech to Text (STT), is the task of transcribing a given audio to text. It has many applications, such as voice user interfaces.. Why: the Eye cannot take this task's data yet: amphion/Emilia-Dataset: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Automatic Speech Recognition part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_automatic_speech_recognition/check.py` |  |  |
| input | read the input of Automatic Speech Recognition examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_automatic_speech_recognition/input.py` |  |  |
| part | the Eye's part for Automatic Speech Recognition: learn from the task's datasets and answer the way models trained for Automatic Speech Recognition answer | `projects/eye_automatic_speech_recognition/part.py` |  |  |

## eye_depth_estimation

**Asked for:** Make the WARP's Eye able to do Depth Estimation — what models trained for Depth Estimation do: Depth estimation is the task of predicting depth of the objects present in an image.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Image) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Depth Estimation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_depth_estimation/check.py` |  |  |
| input | read the input of Depth Estimation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_depth_estimation/input.py` |  |  |
| part | the Eye's part for Depth Estimation: learn from the task's datasets and answer the way models trained for Depth Estimation answer | `projects/eye_depth_estimation/part.py` |  |  |

## eye_document_question_answering

**Asked for:** Make the WARP's Eye able to do Document Question Answering — what models trained for Document Question Answering do: Document Question Answering (also known as Document Visual Question Answering) is the task of answering questions on document images. Document question answering models take a (document, question) pair as input and return an answer in natural language. Models usually rely on multi-modal features, combining text, position of words (bounding-boxes) and image.. Why: the Eye cannot take this task's data yet: eliolio/docvqa: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Document Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_document_question_answering/check.py` |  |  |
| input | read the input of Document Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_document_question_answering/input.py` |  |  |
| part | the Eye's part for Document Question Answering: learn from the task's datasets and answer the way models trained for Document Question Answering answer | `projects/eye_document_question_answering/part.py` |  |  |

## eye_feature_extraction

**Asked for:** Make the WARP's Eye able to do Feature Extraction — what models trained for Feature Extraction do: Feature extraction is the task of extracting features learnt in a model.. Why: the Eye cannot take this task's data yet: open-index/hacker-news: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Feature Extraction part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_feature_extraction/check.py` |  |  |
| input | read the input of Feature Extraction examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_feature_extraction/input.py` |  |  |
| part | the Eye's part for Feature Extraction: learn from the task's datasets and answer the way models trained for Feature Extraction answer | `projects/eye_feature_extraction/part.py` |  |  |

## eye_fill_mask

**Asked for:** Make the WARP's Eye able to do Fill-Mask — what models trained for Fill-Mask do: Masked language modeling is the task of masking some of the words in a sentence and predicting which words should replace those masks. These models are useful when we want to get a statistical understanding of the language in which the model is trained in.. Why: the Eye cannot take this task's data yet: c4: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Fill-Mask part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_fill_mask/check.py` |  |  |
| input | read the input of Fill-Mask examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_fill_mask/input.py` |  |  |
| part | the Eye's part for Fill-Mask: learn from the task's datasets and answer the way models trained for Fill-Mask answer | `projects/eye_fill_mask/part.py` |  |  |

## eye_image_classification

**Asked for:** Make the WARP's Eye able to do Image Classification — what models trained for Image Classification do: Image classification is the task of assigning a label or class to an entire image. Images are expected to have only one class for each image. Image classification models take an image as input and return a prediction about which class the image belongs to.. Why: the Eye cannot take this task's data yet: fashion_mnist: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_classification/check.py` |  |  |
| input | read the input of Image Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_classification/input.py` |  |  |
| part | the Eye's part for Image Classification: learn from the task's datasets and answer the way models trained for Image Classification answer | `projects/eye_image_classification/part.py` |  |  |

## eye_image_feature_extraction

**Asked for:** Make the WARP's Eye able to do Image Feature Extraction — what models trained for Image Feature Extraction do: Image feature extraction is the task of extracting features learnt in a computer vision model.. Why: the Eye cannot take this task's data yet: MIC-DKFZ/OpenMind: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image Feature Extraction part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_feature_extraction/check.py` |  |  |
| input | read the input of Image Feature Extraction examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_feature_extraction/input.py` |  |  |
| part | the Eye's part for Image Feature Extraction: learn from the task's datasets and answer the way models trained for Image Feature Extraction answer | `projects/eye_image_feature_extraction/part.py` |  |  |

## eye_image_segmentation

**Asked for:** Make the WARP's Eye able to do Image Segmentation — what models trained for Image Segmentation do: Image Segmentation divides an image into segments where each pixel in the image is mapped to an object. This task has multiple variants such as instance segmentation, panoptic segmentation and semantic segmentation.. Why: the Eye cannot take this task's data yet: BodyMaps/CancerVerse: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image Segmentation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_segmentation/check.py` |  |  |
| input | read the input of Image Segmentation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_segmentation/input.py` |  |  |
| part | the Eye's part for Image Segmentation: learn from the task's datasets and answer the way models trained for Image Segmentation answer | `projects/eye_image_segmentation/part.py` |  |  |

## eye_image_text_to_image

**Asked for:** Make the WARP's Eye able to do Image-Text-to-Image — what models trained for Image-Text-to-Image do: Image-text-to-image models take an image and a text prompt as input and generate a new image based on the reference image and text instructions. These models are useful for image editing, style transfer, image variations, and guided image generation tasks.. Why: the Eye cannot take this task's data yet: GilgameshYX/WeatherSynthetic: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-Text-to-Image part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_text_to_image/check.py` |  |  |
| input | read the input of Image-Text-to-Image examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_text_to_image/input.py` |  |  |
| part | the Eye's part for Image-Text-to-Image: learn from the task's datasets and answer the way models trained for Image-Text-to-Image answer | `projects/eye_image_text_to_image/part.py` |  |  |

## eye_image_text_to_text

**Asked for:** Make the WARP's Eye able to do Image-Text-to-Text — what models trained for Image-Text-to-Text do: Image-text-to-text models take in an image and text prompt and output text. These models are also called vision-language models, or VLMs. The difference from image-to-text models is that these models take an additional text input, not restricting the model to certain use cases like image captioning, and may also be trained to accept a conversation as input.. Why: the Eye cannot take this task's data yet: DAMO-NLP-SG/multimodal_textbook: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-Text-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_text_to_text/check.py` |  |  |
| input | read the input of Image-Text-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_text_to_text/input.py` |  |  |
| part | the Eye's part for Image-Text-to-Text: learn from the task's datasets and answer the way models trained for Image-Text-to-Text answer | `projects/eye_image_text_to_text/part.py` |  |  |

## eye_image_text_to_video

**Asked for:** Make the WARP's Eye able to do Image-Text-to-Video — what models trained for Image-Text-to-Video do: Image-text-to-video models take an reference image and a text instructions as and generate a video based on them. These models are useful for animating still images, creating dynamic content from static references, and generating videos with specific motion or transformation guidance.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value, Video) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-Text-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_text_to_video/check.py` |  |  |
| input | read the input of Image-Text-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_text_to_video/input.py` |  |  |
| part | the Eye's part for Image-Text-to-Video: learn from the task's datasets and answer the way models trained for Image-Text-to-Video answer | `projects/eye_image_text_to_video/part.py` |  |  |

## eye_image_to_3d

**Asked for:** Make the WARP's Eye able to do Image-to-3D — what models trained for Image-to-3D do: Image-to-3D models take in image input and produce 3D output.. Why: after 1 tries the Eye is no better than guessing.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-to-3D part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_3d/check.py` |  |  |
| input | read the input of Image-to-3D examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_3d/input.py` |  |  |
| part | the Eye's part for Image-to-3D: learn from the task's datasets and answer the way models trained for Image-to-3D answer | `projects/eye_image_to_3d/part.py` |  |  |

## eye_image_to_image

**Asked for:** Make the WARP's Eye able to do Image-to-Image — what models trained for Image-to-Image do: Image-to-image is the task of transforming an input image through a variety of possible manipulations and enhancements, such as super-resolution, image inpainting, colorization, and more.. Why: the Eye cannot take this task's data yet: huggan/CelebA-faces: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-to-Image part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_image/check.py` |  |  |
| input | read the input of Image-to-Image examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_image/input.py` |  |  |
| part | the Eye's part for Image-to-Image: learn from the task's datasets and answer the way models trained for Image-to-Image answer | `projects/eye_image_to_image/part.py` |  |  |

## eye_image_to_text

**Asked for:** Make the WARP's Eye able to do Image-to-Text — what models trained for Image-to-Text do: Image to text models output a text from a given image. Image captioning or optical character recognition can be considered as the most common applications of image to text.. Why: the Eye cannot take this task's data yet: datasets/conceptual_captions: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_text/check.py` |  |  |
| input | read the input of Image-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_text/input.py` |  |  |
| part | the Eye's part for Image-to-Text: learn from the task's datasets and answer the way models trained for Image-to-Text answer | `projects/eye_image_to_text/part.py` |  |  |

## eye_image_to_video

**Asked for:** Make the WARP's Eye able to do Image-to-Video — what models trained for Image-to-Video do: Image-to-video models take a still image as input and generate a video. These models can be guided by text prompts to influence the content and style of the output video.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are List, Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Image-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_video/check.py` |  |  |
| input | read the input of Image-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_video/input.py` |  |  |
| part | the Eye's part for Image-to-Video: learn from the task's datasets and answer the way models trained for Image-to-Video answer | `projects/eye_image_to_video/part.py` |  |  |

## eye_keypoint_detection

**Asked for:** Make the WARP's Eye able to do Keypoint Detection — what models trained for Keypoint Detection do: Keypoint detection is the task of identifying meaningful distinctive points or features in an image.. Why: the Eye cannot take this task's data yet: ACERobotics/ACE-Data-0: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Keypoint Detection part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_keypoint_detection/check.py` |  |  |
| input | read the input of Keypoint Detection examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_keypoint_detection/input.py` |  |  |
| part | the Eye's part for Keypoint Detection: learn from the task's datasets and answer the way models trained for Keypoint Detection answer | `projects/eye_keypoint_detection/part.py` |  |  |

## eye_mask_generation

**Asked for:** Make the WARP's Eye able to do Mask Generation — what models trained for Mask Generation do: Mask generation is the task of generating masks that identify a specific object or region of interest in a given image. Masks are often used in segmentation tasks, where they provide a precise way to isolate the object of interest for further processing or analysis.. Why: the Eye cannot take this task's data yet: rocky93/BraTS_segmentation: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Mask Generation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_mask_generation/check.py` |  |  |
| input | read the input of Mask Generation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_mask_generation/input.py` |  |  |
| part | the Eye's part for Mask Generation: learn from the task's datasets and answer the way models trained for Mask Generation answer | `projects/eye_mask_generation/part.py` |  |  |

## eye_object_detection

**Asked for:** Make the WARP's Eye able to do Object Detection — what models trained for Object Detection do: Object Detection models allow users to identify objects of certain defined classes. Object detection models receive an image as input and output the images with bounding boxes and labels on detected objects.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Object Detection part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_object_detection/check.py` |  |  |
| input | read the input of Object Detection examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_object_detection/input.py` |  |  |
| part | the Eye's part for Object Detection: learn from the task's datasets and answer the way models trained for Object Detection answer | `projects/eye_object_detection/part.py` |  |  |

## eye_question_answering

**Asked for:** Make the WARP's Eye able to do Question Answering — what models trained for Question Answering do: Question Answering models can retrieve the answer to a question from a given text, which is useful for searching for an answer in a document. Some question answering models can generate answers without context!. Why: the Eye cannot take this task's data yet: natural_questions: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_question_answering/check.py` |  |  |
| input | read the input of Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_question_answering/input.py` |  |  |
| part | the Eye's part for Question Answering: learn from the task's datasets and answer the way models trained for Question Answering answer | `projects/eye_question_answering/part.py` |  |  |

## eye_reinforcement_learning

**Asked for:** Make the WARP's Eye able to do Reinforcement Learning — what models trained for Reinforcement Learning do: Reinforcement learning is the computational approach of learning from action by interacting with an environment through trial and error and receiving rewards (negative or positive) as feedback. Why: the Eye cannot take this task's data yet: no column is a named class (columns are List) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Reinforcement Learning part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_reinforcement_learning/check.py` |  |  |
| input | read the input of Reinforcement Learning examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_reinforcement_learning/input.py` |  |  |
| part | the Eye's part for Reinforcement Learning: learn from the task's datasets and answer the way models trained for Reinforcement Learning answer | `projects/eye_reinforcement_learning/part.py` |  |  |

## eye_sentence_similarity

**Asked for:** Make the WARP's Eye able to do Sentence Similarity — what models trained for Sentence Similarity do: Sentence Similarity is the task of determining how similar two texts are. Sentence similarity models convert input texts into vectors (embeddings) that capture semantic information and calculate how close (similar) they are between them. This task is particularly useful for information retrieval and clustering/grouping.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Sentence Similarity part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_sentence_similarity/check.py` |  |  |
| input | read the input of Sentence Similarity examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_sentence_similarity/input.py` |  |  |
| part | the Eye's part for Sentence Similarity: learn from the task's datasets and answer the way models trained for Sentence Similarity answer | `projects/eye_sentence_similarity/part.py` |  |  |

## eye_summarization

**Asked for:** Make the WARP's Eye able to do Summarization — what models trained for Summarization do: Summarization is the task of producing a shorter version of a document while preserving its important information. Some models can extract text from the original input, while other models can generate entirely new text.. Why: the Eye cannot take this task's data yet: samsum: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Summarization part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_summarization/check.py` |  |  |
| input | read the input of Summarization examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_summarization/input.py` |  |  |
| part | the Eye's part for Summarization: learn from the task's datasets and answer the way models trained for Summarization answer | `projects/eye_summarization/part.py` |  |  |

## eye_table_question_answering

**Asked for:** Make the WARP's Eye able to do Table Question Answering — what models trained for Table Question Answering do: Table Question Answering (Table QA) is the answering a question about an information on a given table.. Why: the Eye cannot take this task's data yet: wikisql: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Table Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_table_question_answering/check.py` |  |  |
| input | read the input of Table Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_table_question_answering/input.py` |  |  |
| part | the Eye's part for Table Question Answering: learn from the task's datasets and answer the way models trained for Table Question Answering answer | `projects/eye_table_question_answering/part.py` |  |  |

## eye_tabular_classification

**Asked for:** Make the WARP's Eye able to do Tabular Classification — what models trained for Tabular Classification do: Tabular classification is the task of classifying a target category (a group) based on set of attributes.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Tabular Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_tabular_classification/check.py` |  |  |
| input | read the input of Tabular Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_tabular_classification/input.py` |  |  |
| part | the Eye's part for Tabular Classification: learn from the task's datasets and answer the way models trained for Tabular Classification answer | `projects/eye_tabular_classification/part.py` |  |  |

## eye_tabular_regression

**Asked for:** Make the WARP's Eye able to do Tabular Regression — what models trained for Tabular Regression do: Tabular regression is the task of predicting a numerical value given a set of attributes.. Why: after 1 tries the Eye is no better than guessing.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Tabular Regression part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_tabular_regression/check.py` |  |  |
| input | read the input of Tabular Regression examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_tabular_regression/input.py` |  |  |
| part | the Eye's part for Tabular Regression: learn from the task's datasets and answer the way models trained for Tabular Regression answer | `projects/eye_tabular_regression/part.py` |  |  |

## eye_text_classification

**Asked for:** Make the WARP's Eye able to do Text Classification — what models trained for Text Classification do: Text Classification is the task of assigning a label or class to a given text. Some use cases are sentiment analysis, natural language inference, and assessing grammatical correctness.. Why: after 2 tries the Eye is no better than guessing.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_classification/check.py` |  |  |
| input | read the input of Text Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_classification/input.py` |  |  |
| part | the Eye's part for Text Classification: learn from the task's datasets and answer the way models trained for Text Classification answer | `projects/eye_text_classification/part.py` |  |  |

## eye_text_generation

**Asked for:** Make the WARP's Eye able to do Text Generation — what models trained for Text Generation do: Generating text is the task of generating new text given another text. These models can, for example, fill in incomplete text or paraphrase.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text Generation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_generation/check.py` |  |  |
| input | read the input of Text Generation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_generation/input.py` |  |  |
| part | the Eye's part for Text Generation: learn from the task's datasets and answer the way models trained for Text Generation answer | `projects/eye_text_generation/part.py` |  |  |

## eye_text_ranking

**Asked for:** Make the WARP's Eye able to do Text Ranking — what models trained for Text Ranking do: Text Ranking is the task of ranking a set of texts based on their relevance to a query. Text ranking models are trained on large datasets of queries and relevant documents to learn how to rank documents based on their relevance to the query. This task is particularly useful for search engines and information retrieval systems.. Why: the Eye cannot take this task's data yet: mixed-modality-search/MixBench25: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text Ranking part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_ranking/check.py` |  |  |
| input | read the input of Text Ranking examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_ranking/input.py` |  |  |
| part | the Eye's part for Text Ranking: learn from the task's datasets and answer the way models trained for Text Ranking answer | `projects/eye_text_ranking/part.py` |  |  |

## eye_text_to_3d

**Asked for:** Make the WARP's Eye able to do Text-to-3D — what models trained for Text-to-3D do: Text-to-3D models take in text input and produce 3D output.. Why: the Eye cannot take this task's data yet: tiange/Cap3D: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text-to-3D part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_3d/check.py` |  |  |
| input | read the input of Text-to-3D examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_3d/input.py` |  |  |
| part | the Eye's part for Text-to-3D: learn from the task's datasets and answer the way models trained for Text-to-3D answer | `projects/eye_text_to_3d/part.py` |  |  |

## eye_text_to_image

**Asked for:** Make the WARP's Eye able to do Text-to-Image — what models trained for Text-to-Image do: Text-to-image is the task of generating images from input text. These pipelines can also be used to modify and edit images based on text prompts.. Why: the Eye cannot take this task's data yet: conceptual_captions: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text-to-Image part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_image/check.py` |  |  |
| input | read the input of Text-to-Image examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_image/input.py` |  |  |
| part | the Eye's part for Text-to-Image: learn from the task's datasets and answer the way models trained for Text-to-Image answer | `projects/eye_text_to_image/part.py` |  |  |

## eye_text_to_speech

**Asked for:** Make the WARP's Eye able to do Text-to-Speech — what models trained for Text-to-Speech do: Text-to-Speech (TTS) is the task of generating natural sounding speech given text input. TTS models can be extended to have a single model that generates speech for multiple speakers and multiple languages.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Audio, Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text-to-Speech part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_speech/check.py` |  |  |
| input | read the input of Text-to-Speech examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_speech/input.py` |  |  |
| part | the Eye's part for Text-to-Speech: learn from the task's datasets and answer the way models trained for Text-to-Speech answer | `projects/eye_text_to_speech/part.py` |  |  |

## eye_text_to_video

**Asked for:** Make the WARP's Eye able to do Text-to-Video — what models trained for Text-to-Video do: Text-to-video models can be used in any application that requires generating consistent sequence of images from text. . Why: the Eye cannot take this task's data yet: quchenyuan/UCF101-ZIP: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Text-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_video/check.py` |  |  |
| input | read the input of Text-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_video/input.py` |  |  |
| part | the Eye's part for Text-to-Video: learn from the task's datasets and answer the way models trained for Text-to-Video answer | `projects/eye_text_to_video/part.py` |  |  |

## eye_token_classification

**Asked for:** Make the WARP's Eye able to do Token Classification — what models trained for Token Classification do: Token classification is a natural language understanding task in which a label is assigned to some tokens in a text. Some popular token classification subtasks are Named Entity Recognition (NER) and Part-of-Speech (PoS) tagging. NER models could be trained to identify specific entities in a text, such as dates, individuals and places; and PoS tagging would identify, for example, which words in a text are verbs, nouns, and punctuation marks.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are List) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Token Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_token_classification/check.py` |  |  |
| input | read the input of Token Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_token_classification/input.py` |  |  |
| part | the Eye's part for Token Classification: learn from the task's datasets and answer the way models trained for Token Classification answer | `projects/eye_token_classification/part.py` |  |  |

## eye_translation

**Asked for:** Make the WARP's Eye able to do Translation — what models trained for Translation do: Translation is the task of converting text from one language to another.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Translation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_translation/check.py` |  |  |
| input | read the input of Translation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_translation/input.py` |  |  |
| part | the Eye's part for Translation: learn from the task's datasets and answer the way models trained for Translation answer | `projects/eye_translation/part.py` |  |  |

## eye_unconditional_image_generation

**Asked for:** Make the WARP's Eye able to do Unconditional Image Generation — what models trained for Unconditional Image Generation do: Unconditional image generation is the task of generating images with no condition in any context (like a prompt text or another image). Once trained, the model will create images that resemble its training data distribution.. Why: the Eye cannot take this task's data yet: CelebA: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Unconditional Image Generation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_unconditional_image_generation/check.py` |  |  |
| input | read the input of Unconditional Image Generation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_unconditional_image_generation/input.py` |  |  |
| part | the Eye's part for Unconditional Image Generation: learn from the task's datasets and answer the way models trained for Unconditional Image Generation answer | `projects/eye_unconditional_image_generation/part.py` |  |  |

## eye_video_classification

**Asked for:** Make the WARP's Eye able to do Video Classification — what models trained for Video Classification do: Video classification is the task of assigning a label or class to an entire video. Videos are expected to have only one class for each video. Video classification models take a video as input and return a prediction about which class the video belongs to.. Why: the Eye cannot take this task's data yet: zdbfv/M3_VOS: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Video Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_video_classification/check.py` |  |  |
| input | read the input of Video Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_video_classification/input.py` |  |  |
| part | the Eye's part for Video Classification: learn from the task's datasets and answer the way models trained for Video Classification answer | `projects/eye_video_classification/part.py` |  |  |

## eye_video_text_to_text

**Asked for:** Make the WARP's Eye able to do Video-Text-to-Text — what models trained for Video-Text-to-Text do: Video-text-to-text models take in a video and a text prompt and output text. These models are also called video-language models.. Why: the Eye cannot take this task's data yet: lmms-lab/VideoChatGPT: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Video-Text-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_video_text_to_text/check.py` |  |  |
| input | read the input of Video-Text-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_video_text_to_text/input.py` |  |  |
| part | the Eye's part for Video-Text-to-Text: learn from the task's datasets and answer the way models trained for Video-Text-to-Text answer | `projects/eye_video_text_to_text/part.py` |  |  |

## eye_video_to_video

**Asked for:** Make the WARP's Eye able to do Video-to-Video — what models trained for Video-to-Video do: Video-to-video models take one or more videos as input and generate new videos as output. They can enhance quality, interpolate frames, modify styles, or create new motion dynamics, enabling creative applications, video production, and research.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Video-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_video_to_video/check.py` |  |  |
| input | read the input of Video-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_video_to_video/input.py` |  |  |
| part | the Eye's part for Video-to-Video: learn from the task's datasets and answer the way models trained for Video-to-Video answer | `projects/eye_video_to_video/part.py` |  |  |

## eye_visual_document_retrieval

**Asked for:** Make the WARP's Eye able to do Visual Document Retrieval — what models trained for Visual Document Retrieval do: Visual document retrieval is the task of searching for relevant image-based documents, such as PDFs. These models take a text query and multiple documents as input and return the top-most relevant documents and relevancy scores as output.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Image, Value) — the answer is not a label the Eye's parts can learn yet.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Visual Document Retrieval part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_visual_document_retrieval/check.py` |  |  |
| input | read the input of Visual Document Retrieval examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_visual_document_retrieval/input.py` |  |  |
| part | the Eye's part for Visual Document Retrieval: learn from the task's datasets and answer the way models trained for Visual Document Retrieval answer | `projects/eye_visual_document_retrieval/part.py` |  |  |

## eye_visual_question_answering

**Asked for:** Make the WARP's Eye able to do Visual Question Answering — what models trained for Visual Question Answering do: Visual Question Answering is the task of answering open-ended questions based on an image. They output natural language responses to natural language questions.. Why: the Eye cannot take this task's data yet: facebook/textvqa: the hub's viewer could not read any split (gated, private or too big).

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Visual Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_visual_question_answering/check.py` |  |  |
| input | read the input of Visual Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_visual_question_answering/input.py` |  |  |
| part | the Eye's part for Visual Question Answering: learn from the task's datasets and answer the way models trained for Visual Question Answering answer | `projects/eye_visual_question_answering/part.py` |  |  |

## eye_zero_shot_classification

**Asked for:** Make the WARP's Eye able to do Zero-Shot Classification — what models trained for Zero-Shot Classification do: Zero-shot text classification is a task in natural language processing where a model is trained on a set of labeled examples but is then able to classify new examples from previously unseen classes.. Why: after 1 tries the Eye is no better than guessing.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Zero-Shot Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_zero_shot_classification/check.py` |  |  |
| input | read the input of Zero-Shot Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_zero_shot_classification/input.py` |  |  |
| part | the Eye's part for Zero-Shot Classification: learn from the task's datasets and answer the way models trained for Zero-Shot Classification answer | `projects/eye_zero_shot_classification/part.py` |  |  |

## eye_zero_shot_image_classification

**Asked for:** Make the WARP's Eye able to do Zero-Shot Image Classification — what models trained for Zero-Shot Image Classification do: Zero-shot image classification is the task of classifying previously unseen classes during training of a model.. Why: the Eye cannot take this task's data yet: Benjy/typed_digital_signatures: the hub's viewer could not read any split (gated, private or too big); not made from search: its card names no classes to search for.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Zero-Shot Image Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_zero_shot_image_classification/check.py` |  |  |
| input | read the input of Zero-Shot Image Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_zero_shot_image_classification/input.py` |  |  |
| part | the Eye's part for Zero-Shot Image Classification: learn from the task's datasets and answer the way models trained for Zero-Shot Image Classification answer | `projects/eye_zero_shot_image_classification/part.py` |  |  |

## eye_zero_shot_object_detection

**Asked for:** Make the WARP's Eye able to do Zero-Shot Object Detection — what models trained for Zero-Shot Object Detection do: Zero-shot object detection is a computer vision task to detect objects and their classes in images, without any prior training or knowledge of the classes. Zero-shot object detection models receive an image as input, as well as a list of candidate classes, and output the bounding boxes and labels where the objects have been detected.. Why: the Eye cannot take this task's data yet: Amar-S/MOVi-MC-AC: the hub's viewer could not read any split (Not supported: dataset viewer is disabled in Amar-S/MOVi-MC-AC configuration.); not made from search: its card names no classes to search for.

3 areas, 0 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| check | measure the Eye's Zero-Shot Object Detection part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_zero_shot_object_detection/check.py` |  |  |
| input | read the input of Zero-Shot Object Detection examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_zero_shot_object_detection/input.py` |  |  |
| part | the Eye's part for Zero-Shot Object Detection: learn from the task's datasets and answer the way models trained for Zero-Shot Object Detection answer | `projects/eye_zero_shot_object_detection/part.py` |  |  |

## game_builder

**Asked for:** A system to create game rules, maps, and objects from learned patterns and user prompts.

23 areas, 5 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| assets | Sprites, tiles, visual descriptions, and entity attributes. | `projects/game_builder/assets.py` | yes |  |
| game #decide:_gate_accepts:_accept | Code the game #decide:_gate_accepts:_accept so a player can play it and learn it. What it is: #decide:_gate_accepts:_accept: a game the game maker asked to make. Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/decide_gate_accepts_accept.py` |  |  |
| game Centipede | Code the game Centipede so a player can play it and learn it. What it is: A 1981 vertically-scrolling shoot-em-up arcade game where the player defends against winding centipedes, spiders, and scorpions. Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/centipede.py` |  |  |
| game Gauntlet | Code the game Gauntlet so a player can play it and learn it. What it is: A 1985 fantasy hack and slash dungeon crawl where players explore labyrinths, find keys to open locked doors, and reach dungeon exits. Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/gauntlet.py` |  |  |
| game Snake variant 1 | Code the game Snake variant 1 so a player can play it and learn it. What it is: A classic arcade genre where a growing snake navigates a bordered area, eating food dots while avoiding collisions with walls. Changed rule: The Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/snake_variant_1.py` |  |  |
| game [[kind_finding] right] | Code the game [[kind_finding] right] so a player can play it and learn it. What it is: [[kind_finding] right]: a game the game maker asked to make. Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/kind_finding_right.py` |  |  |
| game asteroids | Code the game asteroids so a player can play it and learn it. What it is: A 1979 space combat arcade game where a spaceship navigates hazardous asteroid fields to reach safe space warp sectors. What the found copy of asteroids does (keep all of it): A copy | `projects/game_builder/games/asteroids.py` |  |  |
| game boulder dash | Code the game boulder dash so a player can play it and learn it. What it is: A 1984 puzzle video game where Rockford must dig caves, collect gleaming gems, and manipulate heavy boulders while avoiding enemies. What the found copy of boulder dash does (keep | `projects/game_builder/games/boulder_dash.py` |  |  |
| game castle adventure | Code the game castle adventure so a player can play it and learn it. What it is: A 1984 MS-DOS adventure crawl where the player explores rooms, finds keys to unlock doors, and escapes the castle. What the found copy of castle adventure does (keep all of it | `projects/game_builder/games/castle_adventure.py` |  |  |
| game dig dug | Code the game dig dug so a player can play it and learn it. What it is: A 1982 maze arcade game where the player digs underground dirt tunnels, pops underground enemies, and drops rocks on monsters. What the found copy of dig dug does (keep all of it): - t | `projects/game_builder/games/dig_dug.py` |  |  |
| game frogger | Code the game frogger so a player can play it and learn it. What it is: A 1981 arcade action game where the player directs frogs to safely cross a busy road and hazardous river to reach safe homes. What the found copy of frogger does (keep all of it): - ru | `projects/game_builder/games/frogger.py` |  |  |
| game galaga | Code the game galaga so a player can play it and learn it. What it is: A 1981 fixed shooter arcade game where the player controls a starfighter dodging incoming alien tractor beams and formations. What the found copy of galaga does (keep all of it): A copy of the game was found (C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\game_builder\found\galaga.py). Keep its rules; rewrite it to the shape below: #!/usr/bin/env python3 import sys import pygame from source import main if __name__ == '__main__': main.main() pygame.quit() sys.exit() Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/galaga.py` |  |  |
| game lode runner | Code the game lode runner so a player can play it and learn it. What it is: A 1983 puzzle-platformer video game where the player collects gold chests while avoiding enemy guards and climbing ladders. What the found copy of lode runner does (keep all of it) | `projects/game_builder/games/lode_runner.py` |  |  |
| game minesweeper | Code the game minesweeper so a player can play it and learn it. What it is: A classic logic puzzle video game where the player clears a grid containing hidden mines or bombs without detonating any. What the found copy of minesweeper does (keep all of it): | `projects/game_builder/games/minesweeper.py` |  |  |
| game pac man | Code the game pac man so a player can play it and learn it. What it is: A classic 1980 arcade maze game where the player maneuvers through a maze, eating pellets while avoiding colored ghosts. What the found copy of pac man does (keep all of it): - rules: | `projects/game_builder/games/pac_man.py` |  |  |
| game q bert | Code the game q bert so a player can play it and learn it. What it is: A 1982 arcade action game where Q*bert hops around isometric pyramids changing cube colors while dodging coiled snakes and hazards. What the found copy of q bert does (keep all of it): - things: field - rules: deathly = False A copy of the game was found (C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\game_builder\found\q_bert.py). Keep its rules; rewrite it to the shape below: import pygame import math from settings import * pygame.init() running = True clock = pygame.time.Clock() segments = [] def mapSegment(edge_size, segment_object): x = segment_object.pos_x y = segment_object.pos_y a = edge_size pygame.draw.polygon( surface, segment_object.color1, [ (x, y), (x + math.sqrt(3) / 2 * a, y + a / 2), (x, y + a), (x - math.sqrt(3) / 2 * a, y + a / 2), ], ) pygame.draw.polygon( surface, segment_object.color2, [ (x, y + a), (x + math.sqrt(3) / 2 * a, y + a / 2), (x + math.sqrt(3) / 2 * a, y + a * 1.5), (x, y + 2 * a), ], ) pygame.draw.polygon( surface, segment_object.color3, [ (x, y + a), (x - math.sqrt(3) / 2 * a, y + a / 2), (x - math.sqrt(3) / 2 * a, y + a * 1.5), (x, y + 2 * a), ], ) class Field: visited = False deathly = False pos_x = 0 pos_y = 0 color1 = "red" color2 = "blue" color3 = "green" temp = 0 for y in range(map_size): for x in range(y): segments.append(Field()) segments[temp].pos_x = ( surface_x / 2 - (y - 1) * edge_size * math.sqrt(3) / 2 + x * edge_size * math.sqrt(3) ) segments[temp].pos_y = (y - 1) * 3 / 2 * edge_size + 2 * edge_size temp = temp + 1 while running: for event in pygame.event.get(): if event.type == pygame.QUIT: running = False # Map Generation for x in range(len(segments)): mapSegment(edge_size, segments[x]) screen.blit(pygame.transform.scale(surface, (resolution_x, resolution_y)), (0, 0)) pygame.display.flip() clock.tick(60) pygame.quit() Write the game as one Python file that defines `class Game`: - Game(seed: int = 0) starts a new game; the same seed always plays out the same way. - actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over. - step(action: str) -> None makes one move; the game moves on one tick. - observe() -> str is what the player sees now, as text (a grid of characters is best). - done() -> bool says whether the game is over. - won() -> bool says whether the player won; it is only ever True once done() is True. - score() -> float is the score so far. Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/q_bert.py` |  |  |
| game rogue | Code the game rogue so a player can play it and learn it. What it is: A 1980 dungeon crawling video game where the player navigates multi-room dungeons, unlocks doors, and seeks the Amulet of Yendor. What the found copy of rogue does (keep all of it): - th | `projects/game_builder/games/rogue.py` |  |  |
| game snake | Code the game snake so a player can play it and learn it. What it is: A classic arcade genre where a growing snake navigates a bordered area, eating food dots while avoiding collisions with walls. What the found copy of snake does (keep all of it): - thing | `projects/game_builder/games/snake.py` | yes |  |
| game sokoban | Code the game sokoban so a player can play it and learn it. What it is: A 1982 transport puzzle game in which the player pushes boxes or crates around in a warehouse, trying to get them to storage locations. What the found copy of sokoban does (keep all of | `projects/game_builder/games/sokoban.py` |  |  |
| game t | Code the game t so a player can play it and learn it. What it is: T: a game the game maker asked to make. What the found copy of t does (keep all of it): - things: sift map tracker app - rules: self.clahe = cv2.createCLAHE(clipLimit=config.SIFT_CLAHE_LIMIT | `projects/game_builder/games/t.py` |  |  |
| generator | Procedural and learned generator that composes game levels and rules into playable specifications. | `projects/game_builder/generator.py` | yes |  |
| grid | Spatial 2D/grid representations of boards, maps, and actor positions. | `projects/game_builder/grid.py` | yes |  |
| rules | Define valid game states, actions, transitions, and win/loss conditions. | `projects/game_builder/rules.py` | yes |  |

## game_player

**Asked for:** An agent that observes game states, picks actions, evaluates outcomes, and learns how to play games.

4 areas, 4 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| evaluator | Measure reward, progress, survivability, and score across game steps. | `projects/game_player/evaluator.py` | yes |  |
| observer | Read screen or grid states into structured feature representations. | `projects/game_player/observer.py` | yes |  |
| policy | Situational firing and action-value selection to choose the next move. | `projects/game_player/policy.py` | yes |  |
| replay | Store game runs, learn from winning and losing sequences, and update play strategies. | `projects/game_player/replay.py` | yes |  |

## image_video_to_blender

**Asked for:** turn images or video into finished Blender 3D objects with geometry, textures, materials, and render-ready output

22 areas, 14 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| approval_and_human_review | pause for review when quality or confidence is below threshold and record approval, rejection, and requested corrections | `projects/image_video_to_blender/approval_and_human_review.py` | yes |  |
| artifact_contracts | define the files, metadata, schemas, and handoff rules produced between every pipeline stage | `projects/image_video_to_blender/artifact_contracts.py` |  |  |
| blender_asset_build | automate Blender import, cleanup, normals, origin, scale, UV setup, scene organization, and saved blend creation | `projects/image_video_to_blender/blender_asset_build.py` |  |  |
| blender_material_pipeline | bring the reconstruction into Blender, build materials and textures, clean the asset, and produce a usable blend and render | `projects/image_video_to_blender/blender_material_pipeline.py` | yes |  |
| environment_and_compute_probe | detect Blender, FFmpeg, reconstruction tools, GPU, VRAM, storage, and available degraded execution paths | `projects/image_video_to_blender/environment_and_compute_probe.py` | yes |  |
| evaluation_corpus | maintain representative image and video samples with expected quality checks for regression testing | `projects/image_video_to_blender/evaluation_corpus.py` | yes |  |
| export_and_delivery | produce blend, GLB/GLTF, FBX, OBJ, textures, preview renders, and a human-readable delivery report | `projects/image_video_to_blender/export_and_delivery.py` | yes |  |
| formula_and_rule_extraction | derive interpretable formulas or governing rules from validated simulations and observations, with dimensional and held-out checks | `projects/image_video_to_blender/formula_and_rule_extraction.py` |  |  |
| frame_quality_and_coverage | score blur, duplicates, obstruction, lighting, viewpoint coverage, and object visibility before reconstruction | `projects/image_video_to_blender/frame_quality_and_coverage.py` |  |  |
| geometry_texture_validation | measure mesh completeness, normals, scale, UVs, texture coverage, resolution, and missing regions | `projects/image_video_to_blender/geometry_texture_validation.py` | yes |  |
| input_ingestion | accept image sets or video, extract usable frames, and validate coverage and quality | `projects/image_video_to_blender/input_ingestion.py` | yes |  |
| interstellar_observation_research | research and implement sparse-observation interstellar and deep-space reconstruction using stereo, stereophotoclinometry, silhouettes, rotation, radar or lidar constraints, uncertainty, and provenance | `projects/image_video_to_blender/interstellar_observation_research.py` | yes |  |
| material_generation | create and connect physically based material nodes, image textures, masks, roughness, normal, and displacement data | `projects/image_video_to_blender/material_generation.py` | yes |  |
| multiscale_physics_simulation | connect optical and microscopic observations to simulated material structure across scales and preserve uncertainty between levels | `projects/image_video_to_blender/multiscale_physics_simulation.py` | yes |  |
| photogrammetry_reconstruction | reconstruct a textured 3D object from images or video and export geometry, cameras, and texture data | `projects/image_video_to_blender/photogrammetry_reconstruction.py` | yes |  |
| probabilistic_atomic_structure_model | infer atomic or near-atomic structure as probability distributions over geometry, bonds, defects, and states rather than claiming one certain reconstruction | `projects/image_video_to_blender/probabilistic_atomic_structure_model.py` |  |  |
| probability_provenance_and_tests | track priors, likelihoods, posterior uncertainty, assumptions, reproducibility, and falsification tests for every inferred structure | `projects/image_video_to_blender/probability_provenance_and_tests.py` |  |  |
| provenance_and_reproducibility | record input hashes, selected frames, tool versions, settings, seeds, artifacts, warnings, and rerun information | `projects/image_video_to_blender/provenance_and_reproducibility.py` | yes |  |
| reconstruction_modes | support multi-image/video photogrammetry plus a lower-confidence single-image fallback, with the method and confidence recorded | `projects/image_video_to_blender/reconstruction_modes.py` | yes |  |
| rerun_and_recovery | resume from the last valid artifact, cache completed stages, isolate failures, and rerun deterministically | `projects/image_video_to_blender/rerun_and_recovery.py` |  |  |
| structure_formation_prediction | learn when observed conditions will form or transform a structure during use, with time, environment, and confidence recorded | `projects/image_video_to_blender/structure_formation_prediction.py` | yes |  |
| synthetic_atomic_training_data | generate controlled synthetic structures, observations, noise, occlusion, and sensor models for training and held-out evaluation | `projects/image_video_to_blender/synthetic_atomic_training_data.py` |  |  |

## photogrammetry_to_blender_adoption

**Asked for:** adopt validated photogrammetry, probabilistic reconstruction, uncertainty, materials, and provenance methods into Blender asset workflows

7 areas, 4 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| material_and_texture_adoption | transfer calibrated textures, masks, normals, roughness, and material hypotheses into Blender node graphs | `projects/photogrammetry_to_blender_adoption/material_and_texture_adoption.py` |  |  |
| method_transfer | identify which photogrammetry methods are proven and define their reusable Blender interfaces | `projects/photogrammetry_to_blender_adoption/method_transfer.py` | yes |  |
| multiscale_asset_representation | preserve coarse, detailed, microscopic, and probabilistic representations as linked Blender asset levels | `projects/photogrammetry_to_blender_adoption/multiscale_asset_representation.py` |  |  |
| reconstruction_import | bring meshes, cameras, textures, confidence maps, and reconstruction metadata into Blender | `projects/photogrammetry_to_blender_adoption/reconstruction_import.py` | yes |  |
| reusable_blender_tools | package the adopted process as repeatable Blender scripts, operators, scene templates, and export rules | `projects/photogrammetry_to_blender_adoption/reusable_blender_tools.py` | yes |  |
| uncertainty_visualization | show coverage, confidence, missing regions, and inferred versus measured geometry inside Blender | `projects/photogrammetry_to_blender_adoption/uncertainty_visualization.py` |  |  |
| validation_and_roundtrip | render, compare, and round-trip Blender outputs against reconstruction evidence and source observations | `projects/photogrammetry_to_blender_adoption/validation_and_roundtrip.py` | yes |  |

## pop_growth_lab

**Asked for:** (nothing stated)

0 areas, 0 with their artifact on disk, 0 with their intention met.


## recursive_self_improvement_lab

**Asked for:** research, simulate, test, and govern candidate recursive self-improvement methods before promoting proven methods into WARP2

11 areas, 6 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| baseline_and_ablation | compare each candidate against the current Warp and ablated variants to identify what caused any gain | `projects/recursive_self_improvement_lab/baseline_and_ablation.py` |  |  |
| candidate_catalog | define candidate self-improvement strategies, assumptions, prerequisites, expected benefits, and failure modes | `projects/recursive_self_improvement_lab/candidate_catalog.py` | yes |  |
| held_out_benchmarks | evaluate candidates on tasks and data withheld from their improvement loop | `projects/recursive_self_improvement_lab/held_out_benchmarks.py` |  |  |
| improvement_measurement | measure capability, reliability, speed, cost, regression, calibration, and generalization rather than self-reported progress | `projects/recursive_self_improvement_lab/improvement_measurement.py` | yes |  |
| isolated_experiment_sandbox | run candidate improvements against a disposable or versioned Warp copy without mutating the live system | `projects/recursive_self_improvement_lab/isolated_experiment_sandbox.py` | yes |  |
| live_canary_integration | introduce proven candidates through a narrow canary path with monitoring and automatic fallback | `projects/recursive_self_improvement_lab/live_canary_integration.py` | yes |  |
| promotion_protocol | define the evidence threshold and review process required before a candidate enters WARP2 | `projects/recursive_self_improvement_lab/promotion_protocol.py` | yes |  |
| recursive_loop_controls | bound recursion with budgets, stopping rules, depth limits, cycle detection, and human-visible checkpoints | `projects/recursive_self_improvement_lab/recursive_loop_controls.py` |  |  |
| research_ledger | record hypotheses, experiment configurations, results, failed attempts, evidence, and decisions in the KG | `projects/recursive_self_improvement_lab/research_ledger.py` |  |  |
| rollback_and_recovery | snapshot candidates, preserve receipts, restore the last known good state, and recover failed experiments | `projects/recursive_self_improvement_lab/rollback_and_recovery.py` | yes |  |
| safety_and_integrity_gates | prevent self-modification from weakening records, gates, stop controls, provenance, or test integrity | `projects/recursive_self_improvement_lab/safety_and_integrity_gates.py` |  |  |

## single_point_of_truth

**Asked for:** Can one network, trained per-pixel on a single generated figure against generated negatives, become a *measure of difference* from that figure rather than a detector for it — and does that ordering strengthen with training depth?

5 areas, 5 with their artifact on disk, 2 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| balance | Fluid loss weighting across positive footprint and negative void | `projects/single_point_of_truth/spot/balance.py` | yes |  |
| complexity | Figure and scene complexity bounds and scale metrics | `projects/single_point_of_truth/spot/complexity.py` | yes |  |
| device | Hardware accelerator and device allocation abstraction for training | `projects/single_point_of_truth/spot/device.py` | yes | yes |
| figures | Floating wireframe figures at random scale, position, and orientation on void background | `projects/single_point_of_truth/spot/figures.py` | yes |  |
| reform | Picture re-forming in the mask assertion and measurement across training depth | `projects/single_point_of_truth/spot/reform.py` | yes | yes |

## skills

**Asked for:** Code and logic skills the machine can prove: each area is one topic, written as a small module and proven by its own test.

49 areas, 5 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| code skill Bellman-Ford algorithm | Implement the algorithm or pattern 'Bellman-Ford algorithm' as a small Python module. What it is: The Bellman–Ford algorithm is an algorithm that computes shortest paths from a single source vertex to all of the other vertices in a weighted digraph. It is slower than Dijkstra's algorithm for the same problem, but more versatile, as it is capable ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/bellman_ford_algorithm.py` | yes |  |
| code skill Binary search tree | Implement the algorithm or pattern 'Binary search tree' as a small Python module. What it is: In computer science, a binary search tree (BST), also called an ordered or sorted binary tree, is a rooted binary tree data structure with the key of each internal node being greater than all the keys in the respective node's left subtree and less th... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/binary_search_tree.py` |  |  |
| code skill Bloom filter | Implement the algorithm or pattern 'Bloom filter' as a small Python module. What it is: In computing, a Bloom filter is a space-efficient probabilistic data structure, conceived by Burton Howard Bloom in 1970, that is used to test whether an element is a member of a set. False positive matches are possible, but false negatives are not –... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/bloom_filter.py` |  |  |
| code skill Bounding volume hierarchy | Implement the algorithm or pattern 'Bounding volume hierarchy' as a small Python module. What it is: A bounding volume hierarchy (BVH) is a tree structure on a set of geometric objects. All geometric objects, which form the leaf nodes of the tree, are wrapped in bounding volumes. These nodes are then grouped as small sets and enclosed within larger ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/bounding_volume_hierarchy.py` |  |  |
| code skill Breadth-first search | Implement the algorithm or pattern 'Breadth-first search' as a small Python module. What it is: In computer science, breadth-first search (BFS) is an algorithm for searching a tree data structure for a node that satisfies a given property. It starts at the tree root and explores all nodes at the present depth prior to moving on to the nodes at ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/breadth_first_search.py` | yes |  |
| code skill Command pattern | Implement the algorithm or pattern 'Command pattern' as a small Python module. What it is: In object-oriented programming, the command pattern is a behavioral design pattern in which an object is used to encapsulate all information needed to perform an action or trigger an event at a later time. This information includes the method name, t... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/command_pattern.py` |  |  |
| code skill Depth-first search | Implement the algorithm or pattern 'Depth-first search' as a small Python module. What it is: In computer science, depth-first search (DFS) is an algorithm for traversing or searching tree or graph data structures. The algorithm starts at the root node and explores as far as possible along each branch before backtracking. Extra memory, usuall... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/depth_first_search.py` | yes |  |
| code skill Dijkstra's algorithm | Implement the algorithm or pattern 'Dijkstra's algorithm' as a small Python module. What it is: Dijkstra's algorithm is an algorithm for finding the shortest paths between nodes in a weighted graph, which may represent, for example, a road network. It was conceived by computer scientist Edsger W. Dijkstra in 1956 and published three years later... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/dijkstra_s_algorithm.py` |  |  |
| code skill Disjoint-set data structure | Implement the algorithm or pattern 'Disjoint-set data structure' as a small Python module. What it is: In computer science, a disjoint-set data structure, also called a union–find data structure or merge–find set, is a data structure that stores a collection of disjoint (non-overlapping) sets. Equivalently, it stores a partition of a set into disjoint... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/disjoint_set_data_structure.py` |  |  |
| code skill Entity component system | Implement the algorithm or pattern 'Entity component system' as a small Python module. What it is: Entity component system (ECS) is a software architectural pattern. An ECS consists of entities composed of data components, along with systems that operate on those components. It is most associated with video game development for the representation ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/entity_component_system.py` |  |  |
| code skill Event-driven architecture | Implement the algorithm or pattern 'Event-driven architecture' as a small Python module. What it is: Event-driven architecture (EDA) is a software architecture paradigm concerning the production and detection of events. Event-driven architectures are evolutionary in nature and provide a high degree of fault tolerance, performance, and scalability. H... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/event_driven_architecture.py` |  |  |
| code skill Floyd-Warshall algorithm | Implement the algorithm or pattern 'Floyd-Warshall algorithm' as a small Python module. What it is: In computer science, the Floyd–Warshall algorithm is an algorithm for finding shortest paths in a directed weighted graph with positive or negative edge weights. A single execution of the algorithm will find the lengths of shortest paths between all ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/floyd_warshall_algorithm.py` |  |  |
| code skill Model-view-controller | Implement the algorithm or pattern 'Model-view-controller' as a small Python module. What it is: Model–view–controller (MVC) is a software architectural pattern commonly used for developing user interfaces that divides the related program logic into three interconnected elements. These elements are:the model, the internal representations of info... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/model_view_controller.py` |  |  |
| code skill Observer pattern | Implement the algorithm or pattern 'Observer pattern' as a small Python module. What it is: In software design and software engineering, the observer pattern is a software design pattern in which an object, called the subject, maintains a list of its dependents, called observers, and automatically notifies them of any state changes, typical... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/observer_pattern.py` | yes |  |
| code skill Perlin noise | Implement the algorithm or pattern 'Perlin noise' as a small Python module. What it is: Perlin noise is a type of gradient noise developed by Ken Perlin in 1982. It has many uses, including but not limited to: procedurally generating terrain, applying pseudo-random changes to a variable, and assisting in the creation of image textures. ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/perlin_noise.py` |  |  |
| code skill Ray casting | Implement the algorithm or pattern 'Ray casting' as a small Python module. What it is: Ray casting is the methodological basis for 3D CAD/CAM solid modeling and image rendering. It is essentially the same as ray tracing for computer graphics where virtual light rays are "cast" or "traced" on their path from the focal point of a camera ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/ray_casting.py` |  |  |
| code skill Ring buffer | Implement the algorithm or pattern 'Ring buffer' as a small Python module. What it is: In computer science, a circular buffer, circular queue, cyclic buffer or ring buffer is a data structure that uses a single, fixed-size buffer as if it were connected end-to-end. This structure lends itself easily to buffering data streams. There wer... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/ring_buffer.py` |  |  |
| code skill Skip list | Implement the algorithm or pattern 'Skip list' as a small Python module. What it is: In computer science, a skip list is a probabilistic data structure that allows average complexity for search as well as average complexity for insertion within an ordered sequence of elements. Thus it can get the best features of a sorted array wh... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/skip_list.py` |  |  |
| code skill Spatial hashing | Implement the algorithm or pattern 'Spatial hashing' as a small Python module. What it is: This is a glossary of terms relating to computer graphics.... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/spatial_hashing.py` |  |  |
| code skill Topological sorting | Implement the algorithm or pattern 'Topological sorting' as a small Python module. What it is: In computer science, a topological sort or topological ordering of a directed graph is a linear ordering of its vertices such that for every directed edge (u,v) from vertex u to vertex v, u comes before v in the ordering. For instance, the vertices o... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/topological_sorting.py` | yes |  |
| code skill Trie | Implement the algorithm or pattern 'Trie' as a small Python module. What it is: In computer science, a trie, also known as a digital tree or prefix tree, is a specialized search tree data structure used to store and retrieve strings from a dictionary or set. Unlike a binary search tree, nodes in a trie do not store their associa... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/code/trie.py` |  |  |
| logic skill Arc consistency | Implement the rule of reasoning 'Arc consistency' as a small Python module. What it is: In constraint satisfaction, local consistency conditions are properties of constraint satisfaction problems related to the consistency of subsets of variables or constraints. They can be used to reduce the search space and make the problem easier to ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/arc_consistency.py` |  |  |
| logic skill Automated theorem proving | Implement the rule of reasoning 'Automated theorem proving' as a small Python module. What it is: Automated theorem proving is a subfield of automated reasoning and mathematical logic dealing with proving mathematical theorems by computer programs. Automated reasoning over mathematical proof was a major motivating factor for the development of co... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/automated_theorem_proving.py` |  |  |
| logic skill Boolean algebra | Implement the rule of reasoning 'Boolean algebra' as a small Python module. What it is: In mathematics and mathematical logic, Boolean algebra is a branch of algebra. It differs from elementary algebra in two ways. First, the values of the variables are the truth values true and false, usually denoted by 1 and 0, whereas in elementary a... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/boolean_algebra.py` |  |  |
| logic skill Conjunctive normal form | Implement the rule of reasoning 'Conjunctive normal form' as a small Python module. What it is: In Boolean algebra, a formula is in conjunctive normal form (CNF) or clausal normal form if it is a conjunction of one or more clauses, where a clause is a disjunction of literals; otherwise put, it is a product of sums or an AND of ORs.... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/conjunctive_normal_form.py` |  |  |
| logic skill Contraposition | Implement the rule of reasoning 'Contraposition' as a small Python module. What it is: In logic and mathematics, contraposition, or transposition, refers to the inference of going from a conditional statement into its logically equivalent contrapositive, and an associated proof method known as § Proof by contrapositive. The contraposit... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/contraposition.py` |  |  |
| logic skill Dual (category theory) | Implement the rule of reasoning 'Dual (category theory)' as a small Python module. What it is: In category theory, a branch of mathematics, duality is a correspondence between the properties of a category C and the dual properties of the opposite category Cop. Given a statement regarding the category C, by interchanging the source and target o... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/dual_category_theory.py` |  |  |
| logic skill First-order logic | Implement the rule of reasoning 'First-order logic' as a small Python module. What it is: In mathematics, philosophy, linguistics, and computer science, first-order logic (FOL), also called predicate logic, predicate calculus, or quantificational logic, is a type of formal system. First-order logic uses quantified variables over non-logic... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/first_order_logic.py` |  |  |
| logic skill Horn clause | Implement the rule of reasoning 'Horn clause' as a small Python module. What it is: In mathematical logic and logic programming, a Horn clause is a logical formula of a particular rule-like form that gives it useful properties for use in logic programming, formal specification, universal algebra and model theory. Horn clauses are na... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/horn_clause.py` |  |  |
| logic skill Hypothetical syllogism | Implement the rule of reasoning 'Hypothetical syllogism' as a small Python module. What it is: In classical logic, a hypothetical syllogism is a valid argument form, a deductive syllogism with a conditional statement for one or both of its premises. Ancient references point to the works of Theophrastus and Eudemus for the first investigation o... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/hypothetical_syllogism.py` |  |  |
| logic skill Inference rule | Implement the rule of reasoning 'Inference rule' as a small Python module. What it is: Rules of inference are ways of deriving conclusions from premises. They are integral parts of formal logic, serving as the logical structure of valid arguments. If an argument with true premises follows a rule of inference then the conclusion cannot ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/inference_rule.py` |  |  |
| logic skill Logical biconditional | Implement the rule of reasoning 'Logical biconditional' as a small Python module. What it is: In logic and mathematics, the logical biconditional, also known as material biconditional or equivalence or bidirectional implication or biimplication or bientailment or exclusive nor, is the logical connective used to conjoin two statements and to... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/logical_biconditional.py` |  |  |
| logic skill Material implication | Implement the rule of reasoning 'Material implication' as a small Python module. What it is: Material implication may refer to:Material conditional, a logical connective Material implication, a rule of replacement for some propositional logics... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/material_implication.py` |  |  |
| logic skill Modus ponens | Implement the rule of reasoning 'Modus ponens' as a small Python module. What it is: In propositional logic, modus ponens, also known as modus ponendo ponens, implication elimination, or affirming the antecedent, is a deductive argument form and rule of inference. It can be summarized as "P implies Q. P is true. Therefore, Q must als... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/modus_ponens.py` |  |  |
| logic skill Modus tollens | Implement the rule of reasoning 'Modus tollens' as a small Python module. What it is: In propositional logic, modus tollens (MT), also known as modus tollendo tollens and denying the consequent, is a deductive argument form and a rule of inference. Modus tollens is a mixed hypothetical syllogism that takes the form of "If P, then Q. N... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/modus_tollens.py` |  |  |
| logic skill Negation | Implement the rule of reasoning 'Negation' as a small Python module. What it is: In logic, negation, also called the logical not or logical complement, is an operation that takes a proposition to another proposition "not ", written , , or . It is interpreted intuitively as being true when is false, and false when is true. For... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/negation.py` |  |  |
| logic skill Principle of explosion | Implement the rule of reasoning 'Principle of explosion' as a small Python module. What it is: In classical logic, intuitionistic logic, and similar logical systems, the principle of explosion is the theorem according to which any statement can be proven from a contradiction. That is, from a contradiction, any proposition can be inferred; this... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/principle_of_explosion.py` |  |  |
| logic skill Reductio ad absurdum | Implement the rule of reasoning 'Reductio ad absurdum' as a small Python module. What it is: In logic, reductio ad absurdum, also known as argumentum ad absurdum, apagogical argument, or proof by contradiction, is the form of argument that attempts to establish a claim by showing that following the logic of a contrary proposition or argument... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/reductio_ad_absurdum.py` |  |  |
| logic skill Resolution (logic) | Implement the rule of reasoning 'Resolution (logic)' as a small Python module. What it is: In mathematical logic and automated theorem proving, resolution is a rule of inference leading to a sound and refutation-complete theorem-proving technique for sentences in propositional logic and first-order logic. For propositional logic, systemati... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/resolution_logic.py` |  |  |
| logic skill Sudoku solving algorithms | Implement the rule of reasoning 'Sudoku solving algorithms' as a small Python module. What it is: A standard Sudoku contains 81 cells, in a 9×9 grid, and has 9 boxes, each box being the intersection of the first, middle, or last 3 rows, and the first, middle, or last 3 columns. Each cell may contain a number from one to nine, and each number can ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/sudoku_solving_algorithms.py` |  |  |
| logic skill Truth table | Implement the rule of reasoning 'Truth table' as a small Python module. What it is: A truth table is a mathematical table used in logic—specifically in connection with Boolean algebra, Boolean functions, and propositional calculus—which sets out the functional values of logical expressions on each of their functional arguments, that... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/logic/truth_table.py` |  |  |
| math skill Derivative | Implement the mathematical method or theorem 'Derivative' as a small Python module. What it is: In mathematics, the derivative is a fundamental tool that quantifies the sensitivity to change of a function's output with respect to its input. The derivative of a function of a single variable at a chosen input value, when it exists, is the slope o... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/derivative.py` |  |  |
| math skill Dot product | Implement the mathematical method or theorem 'Dot product' as a small Python module. What it is: In mathematics, the dot product is an algebraic operation that takes two equal-length sequences of numbers, and returns a single number. In Euclidean geometry, the scalar product of two vectors is the dot product of their Cartesian coordinates, and i... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/dot_product.py` |  |  |
| math skill Eigenvalues and eigenvectors | Implement the mathematical method or theorem 'Eigenvalues and eigenvectors' as a small Python module. What it is: In linear algebra, an eigenvector or characteristic vector is a (nonzero) vector that has its direction unchanged by a given linear transformation. More precisely, an eigenvector of a linear transformation is scaled by a constant factor when the l... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/eigenvalues_and_eigenvectors.py` |  |  |
| math skill Inclusion–exclusion principle | Implement the mathematical method or theorem 'Inclusion–exclusion principle' as a small Python module. What it is: In combinatorics, the inclusion–exclusion principle is a counting technique which generalizes the familiar method of obtaining the number of elements in the union of two finite sets; symbolically expressed as where A and B are two finite sets and /S... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/inclusion_exclusion_principle.py` |  |  |
| math skill Limit of a function | Implement the mathematical method or theorem 'Limit of a function' as a small Python module. What it is: In mathematics, the limit of a function is a fundamental concept in calculus and analysis concerning the behavior of that function near a particular input which may or may not be in the domain of the function.... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/limit_of_a_function.py` |  |  |
| math skill Permutation | Implement the mathematical method or theorem 'Permutation' as a small Python module. What it is: In mathematics, a permutation is a bijective function of a finite set onto itself. When the set is represented as an ordered sequence of its members, a permutation amounts to change the place of the members of the set: if f is a permutation, ⁠⁠ is th... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/permutation.py` |  |  |
| math skill Polynomial long division | Implement the mathematical method or theorem 'Polynomial long division' as a small Python module. What it is: In algebra, polynomial long division is an algorithm for dividing a polynomial by another polynomial of the same or lower degree, a generalized version of the familiar arithmetic technique called long division. It can be done easily by hand, because ... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/polynomial_long_division.py` |  |  |
| math skill Taylor series | Implement the mathematical method or theorem 'Taylor series' as a small Python module. What it is: In mathematical analysis, the Taylor series or Taylor expansion of a function is an infinite sum of terms that are expressed in terms of the function's derivatives at a single point. For most common functions, the function and the sum of its Taylor s... Use the standard library only; no input, files or network. Name the main function or class after the topic, so a test can call it on its own cases. | `projects/skills/math/taylor_series.py` |  |  |

## warp_overview_maps

**Asked for:** maintain two self-updating multi-resolution maps of WARP2: a visual observer map for people and a compact operational overview for models

9 areas, 2 with their artifact on disk, 0 with their intention met.

| area | what was asked | artifact | on disk | met |
|---|---|---|---|---|
| canonical_architecture_graph | derive one canonical graph of modules, symbols, projects, actions, dependencies, gates, receipts, and runtime wiring from source and KG | `projects/warp_overview_maps/canonical_architecture_graph.py` | yes |  |
| change_and_history_view | show additions, removals, replacements, drift, newly proven parts, and broken connections over time | `projects/warp_overview_maps/change_and_history_view.py` |  |  |
| human_observer_map | render a navigable visual map in the observer with whole-system, subsystem, project, file, and symbol resolution | `projects/warp_overview_maps/human_observer_map.py` | yes |  |
| map_validation | test that every displayed node and edge has an owner, source, status, and provenance and that maps do not claim unproven wiring | `projects/warp_overview_maps/map_validation.py` |  |  |
| model_system_overview | produce a bounded model-readable overview showing what each part does, uses, feeds, proves, and currently reports | `projects/warp_overview_maps/model_system_overview.py` |  |  |
| multi_resolution_navigation | support scalable drill-down and roll-up without handing models the entire graph or losing provenance | `projects/warp_overview_maps/multi_resolution_navigation.py` |  |  |
| runtime_wiring_and_proof | show whether each component is described, present, callable, registered, exercised, proven, stale, or disconnected | `projects/warp_overview_maps/runtime_wiring_and_proof.py` |  |  |
| self_update_pipeline | refresh maps automatically after source, KG, project, queue, receipt, or runtime wiring changes | `projects/warp_overview_maps/self_update_pipeline.py` |  |  |
| shared_schema_and_exports | define one versioned map schema with observer, model-context, JSON, and human-readable exports | `projects/warp_overview_maps/shared_schema_and_exports.py` |  |  |

