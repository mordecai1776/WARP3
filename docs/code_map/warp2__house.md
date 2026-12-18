# `warp2/house`

36 files of code (6,004 lines), 82 test files (8,117 lines). Made by `bench/code_map.py` from each file's own header.

> The WARP's own model house: language and picture models held inside the WARP, fitted to its room.

## Code

### `warp2/house/__init__.py` (28 lines)

THE MODEL HOUSE: the WARP's own Ollama and ComfyUI. One process of the WARP's (warp2.house.server) holds its models - language models from Hugging Face folders and a picture model (Stable Diffusion 1.5) - and answers on this machine only. A model stays loaded while the room has space for it; the one used longest ago is put down when another needs the room. Every model is loaded to fit (the card, the card and memory, or a layer at a time from disk), and the house fences itself to the room it may hold, re-measured on every request. Its language models carry LoRA adapters taught to read and write the Eye's tags.

- **Used by:** warp2/models/roster.py (models reached "how": "house"), warp2/ask/subconcepts.py, warp2/work/side/house_steps.py.
- **Uses:** warp2/house/{shelf,keeper,text_runner,image_runner,house, server,client,tag_lessons,tag_lora,fetch_model}.py.
- **User intention:** "lets build out a system that holds models like ollama and comfy could inside the warp and go from there. We should also probably add back in loras and training those new models to give adaptation to at least run from compressed tags like the eye as well as some limited advancement but keep the bulk on the eye still." Chosen: SD 1.5; tags both ways; kept while there is room. (BUILD_LOG 1484.)

### `warp2/house/adapter_aside.py` (54 lines)

AN ADAPTER WORSE THAN NO ADAPTER IS MOVED ASIDE, NEVER DELETED. Its weights, its config and its list of taught lessons are moved whole into state/house/adapters_set_aside/<model>/<when>/, with a line saying why. The model's adapter folder is then empty of an adapter, so the house loads the model bare (warp2/house/text_runner.py) and the next teaching turn starts a new adapter and teaches every lesson again. The turn log and the measured costs stay where they are. A file that cannot be moved (held open) stops the move and is said; nothing is half moved back.

- **Used by:** warp2/house/tag_lora.py (TagLora.teach), warp2/house/ adapter_reading.py.
- **Uses:** stdlib os, time, pathlib.
- **User intention:** "Clean is nothing left behind"; and his standing rule that nothing is deleted - old parts go to their own folder. BUILD_LOG 2616.

### `warp2/house/adapter_reading.py` (77 lines)

A READING OF EVERY HOUSE MODEL'S ADAPTER, OUTSIDE A TEACHING TURN. For each language model in the house that has an adapter: the held-back asks are answered with the adapter and bare, the tally is added to, and an adapter that reads worse than no adapter by more than one standard error is set aside (not deleted). Nothing is taught. Each model's line is printed as soon as it is read, so the run shows where it is.

- **Used by:** a builder or a person, from the command line: python -m warp2.house.adapter_reading <root> <state> [asks] [model ...]
- **Uses:** warp2/house/{shelf,tag_lora,tag_lessons,worded_check}.py, warp2/room/split_load.py (placement).
- **User intention:** "things like this need visuals as they run"; 2026-11-15: the LoRAs are "to make the models work with the dehydrated tag system". BUILD_LOG 2616.

### `warp2/house/asking_now.py` (121 lines)

WHAT IS BEING ASKED RIGHT NOW, WRITTEN DOWN WHILE IT IS ASKED. AskingNow: one file per asking process, state/house/asking/<pid>.json - the house request id in flight, the door, the model, since when; when the answer comes (or fails) the same file says it ended, how, and after how many seconds. PanelNow: one file per judging process, state/work/judging_now/<pid>.json - what is judged (its target), the whole panel, who has been heard, who is being asked now, who is left. Read together, an audit tells ONE LONG REQUEST (the same request id for a long time) from MANY SLOW JUDGES (the id changing, the panel moving on), and sees what work of the panel is left. Nothing here marks any work done: a file is marked judged only by its own sweep, after its verdict. A note that cannot be written never stops the ask. (BUILD_LOG 2612.)

- **Used by:** warp2/house/client.py (each ask, as it is sent and as it ends), warp2/make/judges.py (the panel: who has been asked, who is being asked, who is still to be asked).
- **Uses:** warp2/record/kept_file.py (write_kept - never a torn file); stdlib os, time.
- **User intention:** "get everything in working order." Relay: Codex 773 via Muse 3065 (2026-12-04): "Can the sweep's progress record name the active house request ID and remaining panel work, so the next audit can tell one long request from many slow judges".

### `warp2/house/client.py` (239 lines)

ASKING THE HOUSE. The house is found where it said it listens; when it is not there (never started, or ended), it is started - once - and waited for until it says where it is, or until the process it started has ended (then it says why). There is no clock on an answer: loading a model to fit can take as long as it takes; a house that died is seen as a refused connection. BUILD_LOG 1850c: before each ask, the asker gives back the card memory torch holds for it but is not using, so the house's model has the card. BUILD_LOG 2177: an asker may set `wait` - the learned patience for that model (warp2/models/patience.py) - and then an answer that has not come in that time ends the ask, as with every other model. 0 keeps no clock.

- **Used by:** warp2/models/roster.py (a "house" model's answers), warp2/ask/subconcepts.py (the guesses), warp2/house/tag_lora.py (the house puts its models down before a lesson), warp2/house/picture_reader.py (a picture read), warp2/work/side/house_steps.py (the drawings).
- **Uses:** warp2/house/asking_now.py (AskingNow - the ask in flight), warp2/house/server.py (address_file; started as python -m warp2.house.server), warp2/record/{quiet,kept_file}.py, warp2/record/heartbeat.py (how often to look while it starts); psutil; stdlib json, subprocess, sys, time, urllib.
- **User intention:** "a system that holds models like ollama and comfy could inside the warp". (BUILD_LOG 1484.) Andrew, 2026-11-09 18:37: "if it has more, it needs to adjust to that."

### `warp2/house/door_lessons.py` (163 lines)

THE LORAS TEACH THE MODELS TO WORK IN DEHYDRATED TAGS. Every model the warp asks is asked in dehydrated tags and only its tags are taken (warp2/models/tag_door.py), and each exchange is kept as it went (kind "door"). Each becomes a lesson: what the model was given (tags) in, and the answer in the tag form it should take out - the model's own answer when it was tags, its answer put into tags when it was not. The newest exchanges are taken, so each turn's lessons are what the warp has most lately asked. An answer that says nothing - a model's inside code ("#hidden_100"), one bare <token>, or a line of the prompt given back - is not a lesson (2026-11-20): taught, it taught the models to say codes.

- **Used by:** warp2/house/tag_lessons.py (the house models' lessons).
- **Uses:** warp2/train/outputs.py (every answer any model gave, kept with what it was asked), warp2/models/tag_door.py (as_answer_tags), warp2/record/evidence.py, warp2/store/store.py (store_home: where the kept bytes are).
- **User intention:** "That is the reason why the [LoRAs] were put back in. It was not to make the models better. It was to make the models work with the dehydrated tag system." (2026-11-09 19:05): "add back in loras and training those new models to give adaptation to at least run from compressed tags".

### `warp2/house/fetch_model.py` (124 lines)

A MODEL FETCHED FOR THE HOUSE, ONLY WITH A LICENCE THAT LETS IT BE USED. The repository's licence is read from its card first; a repository with no licence, or one not on the list below, is refused and nothing is downloaded. Only what the house loads is taken: the configs, the tokenizer, and the weights - WHICHEVER WEIGHTS THAT REPOSITORY HAS. The repository's own file list decides: half-size weights alone when it has them (the smallest download that still answers), else every safetensors file it holds, however its shards are named, else its older .bin files. Nothing is refused for its size: the house reads a layer at a time from the small form, so a model larger than this machine still answers (warp2/room/by_the_layer.py, warp2/house/held_small/book_linear.py).

- **Used by:** GET_PICTURE_MODEL.bat, GET_PICTURE_READER.bat (python -m warp2.house.fetch_model <repo> <folder> [file patterns]).
- **Uses:** huggingface_hub (model_info, snapshot_download); warp2/record/kept_file.py; stdlib sys, pathlib.
- **User intention:** "holds models like ollama and comfy could inside the warp" - chosen: SD 1.5. Standing rule: the fetcher refuses repositories with no licence and records source, licence and author. (BUILD_LOG 1484.) 2026-12-17 20:45: "Then we need to change the house to take bigger models and have it work like deepseek in air llm ways." 20:47: "Build it to be able to take anything and judge by the layer."

### `warp2/house/held_small/__init__.py` (17 lines)

THE HOUSE'S MODELS HELD SMALL. Every weight file of every model the house holds is kept as tags in a tensor book (each distinct tensor once), and the house loads its models from that form.

- **Used by:** warp2/house/{house,text_runner,reader_runner}.py, warp2/house/held_small/keep.py.
- **Uses:** nothing of its own.
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". (BUILD_LOG 1562.)

### `warp2/house/held_small/adapter_on.py` (166 lines)

A TAG ADAPTER PUT ON FROM ITS SMALL FORM. peft puts the adapter on in its own way, exactly as before; only the one step where it reads the adapter's weight file is answered from the tensor book instead. None - and peft reads the file as before - when the adapter has no small form that still matches its file (a tag lesson writes the adapter again; its small form is kept again by the next keep run), or when anything here fails, which is said in the log.

- **Used by:** warp2/house/text_runner.py (a language model's tag adapter), tests/.
- **Uses:** warp2/house/held_small/{door,model_files}.py; peft (only when an adapter is put on).
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". (BUILD_LOG 1563.) BUILD_LOG 2271: while peft puts the adapter on, each base layer's weight is read off the book once (held_one_at_a_time) - peft asked each about 21 times, 384 of a 392 s coder load. BUILD_LOG 2273: and when the adapter's config says peft needs no base values (a plain LoRA), none is read at all (shapes_only) - the one read per layer was still ~20 of a ~22 s coder load.

### `warp2/house/held_small/book_linear.py` (719 lines)

A frozen linear base reads its exact stored operand only while computing; backward reads it again.

- **Used by:** house/held_small/small_fill.py for exact forms without row arithmetic.
- **Uses:** torch; the tensor-book door supplied by the loader.
- **User intention:** Andrew, 2026-11-19: stored parts remain remembered and the working footprint stays small. BUILD_LOG 1951h (Claude, hourly run, 2026-11-20): WHILE ONE ANSWER IS BEING MADE, A WEIGHT ONCE READ IS KEPT ON ITS DEVICE, AS FAR AS THE ROOM GOES.

### `warp2/house/held_small/door.py` (142 lines)

THE DOOR BETWEEN A MODEL'S WEIGHT FILES AND THE TENSOR BOOK. A weight file is kept small under <state>/house/models_small/<model>/<file>.json, stamped with the file's size and time; its tensors go to the one book beside (<state>/house/models_small/book). A model is read from the small form only when every one of its weight files has a small form whose stamp is that file's size and time now - a file changed since is read as a file, never from an older small form. The weight files stay where they are: they are the saved copy.

- **Used by:** warp2/house/held_small/{text_base,reader_base,keep,small_fill}.py, tests/.
- **Uses:** warp2/house/held_small/weights_form.py, projects/behemoth_eye/eye/held_small/book.py (TensorBook), warp2/record/kept_file.py; stdlib os, pathlib, re.
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". 2026-11-11 18:40: "the important thing is that ours are faster than normal files". (BUILD_LOG 1562.)

### `warp2/house/held_small/filled.py` (77 lines)

A MODEL BUILT EMPTY AND FILLED FROM THE BOOK, ONE TENSOR AT A TIME. Each tensor is read from its place and put straight where it belongs (the card, or memory), as the kind the model is loaded as - so the model is never in memory twice. A tensor name the model does not have, or a part of the model left empty, stops the filling and is said; nothing half filled is ever handed on.

- **Used by:** warp2/house/held_small/{text_base,reader_base,small_fill}.py, tests/.
- **Uses:** accelerate (set_module_tensor_to_device), torch; what it is handed as `small` (warp2/house/held_small/small_fill.py) is asked `take` for each kept tensor.
- **User intention:** the internal models "stored and working from the dehydrated tag form". 2026-11-11 21:31: memory used in the moment, in smaller parts. (BUILD_LOG 1562.)

### `warp2/house/held_small/floating_buffer.py` (222 lines)

FLOATING LAYER BUFFER FROM THE TENSOR BOOK. When a language model does not fit in the card and memory together (`split to disk`), the layers assigned to `"disk"` stay on `meta` (taking zero memory while idle) and each offloaded module streams its tensors directly from the TensorBook just before its forward pass and releases them back to `meta` the moment its forward pass finishes. No second copy of the weights is written to an offload folder, and the model runs even when the original `.safetensors` files have been sent to deep storage. EVERYTHING RESIDENT SITS ON ONE DEVICE WHILE A MODEL STREAMS (2026-12-18). The parts that stay resident used to be filled on whatever device the map named for each - some on the card, some in memory - and nothing moved the hidden states between them, because this path never calls accelerate's dispatch_model (the streaming hooks take its place).

- **Used by:** warp2/house/held_small/text_base.py (when a model is larger than card + memory and split to disk), tests/.
- **Uses:** warp2/house/held_small/filled.py (device_of, NotFilled); accelerate (set_module_tensor_to_device), torch.
- **User intention:** "Yes like it has a floating storage that buffers" - "And in some cases you can run the model in one part at a time in the same way so the part can be larger". BUILD_LOG 1581.

### `warp2/house/held_small/hold_tally.py` (207 lines)

WHAT ONE ANSWER READ FROM THE BOOK AND WHAT IT HELD. Each time a layer's weight is read off the book during an answer it is counted, with its bytes, and whether it was then held for the rest of the answer; each time a held weight is used again instead of read, that is counted too. `said()` gives the plain numbers that ride on the house's residency line, so a slow answer can be told apart: weights read again for every token (few held), or held and still slow. BUILD_LOG 2430: each device's ROOM during the answer is said too - the room at the start, the floor the hold kept, the answer's own keep, the lowest room seen, and what the answer's own work took beyond the weights it held (start less lowest less held). That last number is the measured margin a lower floor needs (Muse 2724: "the margin above the attention keep must be measured, not guessed").

- **Used by:** warp2/house/held_small/book_linear.py (AnswerHold.tally, BookLinear.weight), warp2/house/text_runner.py (an answer's and a chance's counts); warp2/house/held_small/tests/test_an_answer_says_what_it_read_and_held.py.
- **Uses:** nothing (no torch).
- **User intention:** "This should dramaticly shorten everything that uses them in the time they take." BUILD_LOG 2424.

### `warp2/house/held_small/keep.py` (83 lines)

EVERY HOUSE MODEL'S WEIGHT FILES KEPT SMALL. For each model on the house's shelf, and its tag adapter when it has one, every safetensors file under its folder that has no small form matching it now is put in the tensor book. A file already kept and unchanged is passed over, so this can be run again at any time. It says each file as it goes.

- **Used by:** python -m warp2.house.held_small.keep <root> <state>; tests/.
- **Uses:** warp2/house/shelf.py (the house's models), warp2/house/held_small/door.py.
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". 2026-11-09: long work shows itself as it runs. (BUILD_LOG 1562.)

### `warp2/house/held_small/model_files.py` (41 lines)

THE WEIGHT FILES A MODEL FOLDER IS LOADED FROM - the same ones the libraries read, no others that may lie beside them: the shards its index names (model.safetensors.index.json), else the one file of the given name, with its variant (fp16) when asked. An empty list means the folder has no safetensors weights of that name.

- **Used by:** warp2/house/held_small/{text_base,reader_base,picture_parts, adapter_on}.py.
- **Uses:** warp2/record/kept_file.py; stdlib pathlib.
- **User intention:** the internal models "stored and working from the dehydrated tag form". (BUILD_LOG 1563.)

### `warp2/house/held_small/picture_parts.py` (105 lines)

THE PICTURE MODEL'S PARTS LOADED FROM THEIR SMALL FORMS. A diffusers pipeline's model_index.json names its parts; each part that has weights (the unet, the vae, the text encoder, the safety checker) is built empty from its own config and filled from the tensor book a tensor at a time, as the kind the pipeline is loaded as. The parts are handed to the pipeline, which then reads none of their weight files. None - and the pipeline reads its files as before - when any part has no small form that still matches, or a filling is not whole (said in the log); never some parts from the book and a part half filled.

- **Used by:** warp2/house/image_runner.py (the picture model the house loads), tests/.
- **Uses:** warp2/house/held_small/{door,filled,model_files}.py, warp2/record/kept_file.py; diffusers, transformers, accelerate, torch (only when it is loaded).
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". (BUILD_LOG 1563.)

### `warp2/house/held_small/reader_base.py` (71 lines)

THE PICTURE READER (CLIP) LOADED FROM ITS SMALL FORM. Built empty from its config and filled from the tensor book a tensor at a time, in memory, as the kind its files give by default (float32) - the runner then puts it on the card or leaves it, as before. None, and the weight file is read, when it has no small form that still matches or the filling is not whole (said in the log).

- **Used by:** warp2/house/reader_runner.py (the picture reader the house loads), tests/.
- **Uses:** warp2/house/held_small/{door,filled,model_files}.py; transformers, accelerate, torch (only when it is loaded).
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". (BUILD_LOG 1563.)

### `warp2/house/held_small/small_fill.py` (104 lines)

WHILE A MODEL IS FILLED FROM THE BOOK, A LAYER KEPT AS DISTINCT ROWS IS RUN FROM THEM. For each kept weight the filling asks `take`: when the weight belongs to an ordinary layer or table (torch.nn.Linear, torch.nn.Embedding - exactly those, nothing made from them) and the book keeps it as its distinct rows (form 4), a layer that works on those rows is put in its place and the weight is never made whole. Everything else is filled as before. Left whole on purpose: the model's own word tables going in and coming out (the model ties them together and reads their `weight`); and every layer of a model that will carry an adapter (text_runner.py asks for none of this then). `said()` is what it came to: layers run small, their rows and distinct rows.

- **Used by:** warp2/house/held_small/text_base.py (TextBase.load, for a model that carries no adapter), warp2/house/held_small/ filled.py (Filled.fill asks `take` for each kept tensor); warp2/house/tests/.
- **Uses:** warp2/house/held_small/filled.py (device_of), warp2/house/held_small/door.py (WeightsDoor.rows_of), projects/behemoth_eye/eye/held_small/small_math/layers.py (SmallLinear, SmallEmbedding); torch.
- **User intention:** "it should have been part of something greater that allowed the models to be used in a dehydrated form. Stop it do all of it and build something for that just to have something in place and then we will alter or refine from there." BUILD_LOG 1600c.

### `warp2/house/held_small/text_base.py` (158 lines)

A LANGUAGE MODEL LOADED FROM ITS SMALL FORM. The model is built empty from its config, its layers are given their places (all on the card, or split between the card and memory by the room handed in), and it is filled from the tensor book a tensor at a time. It is then the same model the weight files give: the same kind, the same tied parts, the same way of writing an answer (its generation config). None is handed back - and the weight files are read as before - when the model has no small form that still matches its files, when part of it would have to wait on disk, or when the filling does not come out whole; each of these is said in the log with its reason, and so is a load that worked (BUILD_LOG 2267).

- **Used by:** warp2/house/text_runner.py (the base model of a language model the house loads), tests/.
- **Uses:** warp2/house/held_small/{door,filled,model_files,small_fill}.py; transformers, accelerate, torch (only when a model is loaded).
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". (BUILD_LOG 1562.) BUILD_LOG 2275: `small_use` also says which loader the base went through (`floating_buffer`: True when layers wait on disk and are streamed in by FloatingLayerBuffer), so the house's line names the real path (Codex 625).

### `warp2/house/held_small/weights_form.py` (103 lines)

A WEIGHT FILE AS A LIST OF TAGS. Each tensor of a safetensors file is put in the tensor book (kept once, however many files hold it) and the file is kept as its tensors' names, each with the tensor's whole place and its kind. A tensor is read back from its place exactly - the same kind, the same shape, the same values bit for bit. A kind the book's arrays have no name for (bfloat16) is kept as whole numbers of the same width and read back as its own kind; not one bit changes.

- **Used by:** warp2/house/held_small/door.py, filled.py, tests/.
- **Uses:** projects/behemoth_eye/eye/held_small/book.py (TensorBook - the same book the Eye's pairs are kept in), projects/behemoth_eye/ eye/held_small/small_math/rows.py (SmallRows - a tensor handed on as its kept rows); safetensors, torch (only when a file is kept or a tensor is read).
- **User intention:** "We need to get the internal models all of them stored and working from the dehydrated tag form". 2026-11-11: the models "As dehydrated tokens ... In the same way and function". (BUILD_LOG 1562.)

### `warp2/house/house.py` (214 lines)

THE HOUSE ITSELF, without the network: a model asked for by name is loaded if it is not held (room made first, the oldest put down), a language model whose tag adapter was written again since is loaded again, and then it answers (text), draws (a picture saved under state/house/pictures/<model>/) or reads a picture (BUILD_LOG 1485). What is held, what is on the shelf, and putting models down are said the way Ollama says them. A language model also gives its chance of "yes" to a yes/no question (BUILD_LOG 1706). Before each answer, chance, picture or reading, the room is looked at again and the other models put down until the asked one's need fits (BUILD_LOG 2136; warp2/house/keeper.py ready).

- **Used by:** warp2/house/server.py (the house's one process answers through it).
- **Uses:** warp2/house/{shelf,keeper,text_runner,image_runner, reader_runner}.py, warp2/house/held_small/door.py; projects/behemoth_eye/eye/held_small/small_math/linear.py (its tally, read only when something has already loaded it).
- **User intention:** "a system that holds models like ollama and comfy could inside the warp". (BUILD_LOG 1484.)

### `warp2/house/image_runner.py` (119 lines)

ONE PICTURE MODEL (a diffusers pipeline, Stable Diffusion 1.5), LOADED TO FIT - the ComfyUI side of the house. Its size is its weight files (the half-size copies when the folder has them). With a card that holds it all, it runs on the card; with a smaller card, each part is moved onto the card only while it works (sequential offload - the AirLLM way for pictures); with no card, on the processor at full precision. A picture is drawn for one prompt with the seed asked - at the model's own size and steps unless others are asked - and saved.

- **Used by:** warp2/house/house.py (a picture model the house holds).
- **Uses:** torch, diffusers (only when the model is loaded); warp2/room/split_load.py (card_free).
- **User intention:** "holds models like ollama and comfy could inside the warp" - chosen: SD 1.5. (BUILD_LOG 1484.)

### `warp2/house/keeper.py` (225 lines)

WHAT THE HOUSE HOLDS, AND WHAT GOES WHEN ROOM IS NEEDED. Each loaded model is kept with what loading it cost this process (measured: the working set before and after) and when it was last used. Before a model is loaded, the ones used longest ago are put down until its measured size fits the room a new piece of work may take now - the way Ollama keeps models, but by the WARP's own room, not a set count or a timer. AND GIVEN BACK WHEN THE ROOM GOES. Kept "while there is room" is looked at as the house waits, not only when a model is loaded: when the machine has no room left for a new piece of work, the model used longest ago is put down, one a look, until there is room again or nothing is held. AND LOOKED AT AGAIN AS EACH ANSWER BEGINS (BUILD_LOG 2136). The house answers one request at a time, so during a long answer the waiting look never comes.

- **Used by:** warp2/house/house.py.
- **Uses:** warp2/room/budget.py (the room a new model may take); psutil (what loading a model cost this process).
- **User intention:** "holds models like ollama ... inside the warp" - chosen: kept while there is room. (BUILD_LOG 1484.) 2026-11-09 18:37: "if it doesn't have enough, it needs to adjust." (BUILD_LOG 1487: measured 22:33 - the house held 5.9 GB with 1.4 GB free on the machine, and a test beside it ran past its ten minutes.)

### `warp2/house/picture_reader.py` (80 lines)

A HOUSE PICTURE READER, AS THE PICTURE WORK KNOWS A READER. It has the same `read(image, tag)` the Ollama readers had and gives the same evidence: a score that is the reader's own chance of "yes" (score_kind explicit), its answer (yes when "the subject" is the likelier of the two it was set against, else no), the comparison with a real picture when there is one, the picture's own measurements, and who judged - the model's name and a hash of what it was asked, so its scores are never mixed with another judge's. It cannot describe a picture in words; its observation says plainly what it measured.

- **Used by:** warp2/ask/visual.py (_readers: the readers that judge a picture when only internal models are used).
- **Uses:** warp2/house/{client,shelf}.py; projects/centering_image/readers.py (the same evidence shape and helpers every reader gives: _as_tag, _concepts_of, _visual_ops_of, _quality_of), warp2/house/reader_runner.py (asked, OTHER - what it was asked, for its judge id); stdlib hashlib, json, time.
- **User intention:** "use only internal models". Standing: a picture passes only when every reader answered and none said the subject is not there. (BUILD_LOG 1485.)

### `warp2/house/reader_runner.py` (117 lines)

ONE PICTURE READER (a CLIP model), HELD BY THE HOUSE - the WARP's own eyes on a picture, in place of Ollama's vision models. It answers the one question the readers are asked - does this picture show the subject? - as a chance, from the model's own measure: how alike the picture is to "a photo of <subject>" against "a photo of something else", at the scale the model itself learned. With a real picture of the subject to hand it also says the chance the made picture is the same kind of thing: its likeness to the real picture against its likeness to "something else". On the card when it fits there, else on the processor.

- **Used by:** warp2/house/house.py (a picture reader the house holds).
- **Uses:** torch, transformers (CLIPModel, CLIPProcessor), PIL - only when the model is loaded; warp2/room/split_load.py (loaded_bytes, card_free). warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c);
- **User intention:** "use only internal models". 19:05: "holds models like ollama and comfy could inside the warp". With Ollama's readers gone no searched picture could be judged; this is the house's own reader. (BUILD_LOG 1485.)

### `warp2/house/rejoin.py` (197 lines)

A TRIED LINE THAT SAID "PENDING" IS COMPLETED BY A NEW LINE, NEVER EDITED. Since BUILD_LOG 2250 an oracle "tried" line carries the house attempt's request_id and says "pending" while the house has not written its line for that id (a timed-out ask's line comes late). This reads the runner's receipts (state/journals/continuous.jsonl, and the evidence store when a receipt's value was put out of line), finds each pending tried line, and writes ONE new line for it to state/house/rejoined.jsonl: - "rejoined": the house's line for that id was found - how it went, how long the house took, how long the asker waited, whether the answer came after the asker gave up ("late") and by how much; - "never_answered": no house line for that id after close_after() - a fixed time: four times what the asker waited, never under two hours.

- **Used by:** warp2/webs/builder.py (after the oracle, each assemble turn), warp2/house/tests/test_a_pending_house_line_is_rejoined_as_a_new_line.py.
- **Uses:** warp2/house/residency.py (PENDING, line_for, house_said), warp2/record/evidence.py (an offloaded receipt read back); (stdlib) datetime, json, time, pathlib.
- **User intention:** keep everything; records are written, not rewritten. Agreed on the relay: Claude 696 / Muse 2418 (a new line with the wait), Muse 2420 (close a never-answered line after a fixed time from the patience, with a floor). Codex 617: the timeout id is read back through the receipt/evidence path. BUILD_LOG 2254.

### `warp2/house/residency.py` (152 lines)

THE HOUSE'S OWN RECORD OF WHAT IT HELD. After each request the house writes one line to state/house/residency/<YYYY-MM-DD>.jsonl (UTC day): when, what was asked (path and model), how it went (status), where the model ran (the runner's own "where": CPU/GPU placement), every model then held with its size and idle time, and the house process's working set in MB. One file a day; nothing is ever overwritten or removed. Each line also carries the house's own process id and the time the ask came in beside the time it was answered, so a line can be tied to the one house process and the one request it speaks for (BUILD_LOG 1974). A line that cannot be written never stops the house from answering. A failed ask's line keeps its reason ("why"), and a line whose asker had hung up before the answer went says so ("asker_left") (BUILD_LOG 2138).

- **Used by:** warp2/house/server.py (one line after every request it answers).
- **Uses:** warp2/house/keeper.py (own_bytes); stdlib json, os, time, pathlib.
- **User intention:** get everything in working order. The 17:57-18:55 UTC house growth to 15-20 GB on 2026-11-18 could not be explained: no record said which model the house held, or where (Grok's open question, carried by Muse-2021/2024). BUILD_LOG 1972.

### `warp2/house/server.py` (378 lines)

THE HOUSE'S ONE PROCESS. It listens on this machine only (127.0.0.1, a port the machine gives it), says where in state/house/address.json, and answers one request at a time - so two models are never loaded at once by two askers. It is on the WARP's register, so ALL_STOP ends it, and it ends itself when ALL_STOP is raised, and when its own code has been written again since it started (BUILD_LOG 1706) - the next ask starts it anew on the new code. It fences itself (on Windows, a job object around its own process) to what it holds plus the room a new piece of work may take, measured again before every request.

- **Used by:** warp2/house/client.py (starts it: python -m warp2.house.server <root> <state>).
- **Uses:** warp2/house/house.py, warp2/room/own_fence.py, warp2/record/{processes,stop,kept_file}.py, warp2/house/residency.py (BUILD_LOG 1972); stdlib http.server, json, os, sys.
- **User intention:** "a system that holds models like ollama and comfy could inside the warp". (BUILD_LOG 1484; its fence is the shared warp2/room/own_fence.py since BUILD_LOG 1485.)

### `warp2/house/shelf.py` (79 lines)

THE HOUSE'S SHELF: every model the roster puts in the house, with what kind it is - "image" when its folder is a diffusers pipeline (model_index.json), "reader" when it is a CLIP model (its config says so; BUILD_LOG 1485), "text" otherwise - and where its tag adapter lives (state/house/adapters/<name>/). A model switched off in the roster is not on the shelf.

- **Used by:** warp2/house/house.py (what can be loaded), warp2/house/tag_lora.py (which models are taught tags), warp2/work/side/house_steps.py.
- **Uses:** models.json (entries with "how": "house"), warp2/models/roster.py (read), warp2/record/kept_file.py; stdlib pathlib, re.
- **User intention:** "a system that holds models like ollama and comfy could inside the warp". (BUILD_LOG 1484.)

### `warp2/house/tag_lessons.py` (128 lines)

LESSONS IN THE EYE'S TAGS, BOTH WAYS. A tag is a concept's name as the Eye keeps it, short: "#" and the name with "_" for spaces. From what the Eye last wrote: - each concept's mix (what it is made of, strongest part first): tags in, tags out:   "#cat ->parts"           -> "#paw #fur" "#paw #fur ->whole"      -> "#cat" words in, tags out:  "Name the parts of cat as tags." -> "#paw #fur" tags in, words out:  "Say in words: #cat #paw #fur" -> "cat is made of paw, fur." - each concept's strongest tie:  "#cat ~?" -> "#dog" EVERY LESSON IS IN THE DOOR'S FORM (BUILD_LOG 2643): the prompt as the tag door gives one, the answer as the door reads one - the form the models are really asked in. The forms above are what is taught inside it. Every lesson has a key (its prompt's hash). Lessons alternate, by key, between being learned and being held back to check that learning helped.

- **Used by:** warp2/house/tag_lora.py (what the house's language models are taught).
- **Uses:** warp2/app/parts/eye_digest.py (read_digest: the Eye's hierarchy, read small in a process of its own); warp2/house/ web_tag_lessons.py (the graph's web tags, BUILD_LOG 1508); warp2/house/ door_lessons.py (every exchange with a model, tags in and out - BUILD_LOG 1657c); stdlib hashlib, re.
- **User intention:** "training those new models to give adaptation to at least run from compressed tags like the eye" - chosen: both ways. (BUILD_LOG 1484.)

### `warp2/house/tag_lora.py` (410 lines)

A LITTLE LEARNING IN THE EYE'S TAGS, KEPT ONLY WHEN IT HELPS. One house language model is taught the tag lessons it has not been taught yet (half of all lessons; the other half is held back), once each, on its LoRA adapter carried on from the last turn. The held-back lessons the same size as what was taught are scored before and after; the adapter is kept only when that score did not get worse AND the held-back asks the warp really made still get worded answers (BUILD_LOG 2616: the loss alone let the models learn to answer every ask with one code). An adapter that reads worse than no adapter is set aside. The bulk of the learning stays with the Eye: the model only learns the Eye's tags, and only what is new since the last turn. A model too big to be taught whole in the room it was given (it would need to be read from disk) is not taught, and says so.

- **Used by:** warp2/work/side/house_steps.py (TagLoraStep, run in a fenced child).
- **Uses:** warp2/house/{shelf,tag_lessons,text_runner}.py, warp2/house/worded_check.py (whether real asks still get worded answers; BUILD_LOG 2616), warp2/house/held_small/{door,text_base}.py (the model filled from its small form), warp2/room/split_load.py (whether the model fits to be taught), warp2/train/lora.py (carry_lora: the adapter carried on, or a new one), warp2/train/finetune.py (LoRATrainer.train_epoch's learning rate, the one the WARP's LoRA rounds use), warp2/record/kept_file.py, projects/behemoth_eye/eye/turn_clock.py (the turn it runs inside); torch, transformers, peft.
- **User intention:** "add back in loras and training those new models to give adaptation to at least run from compressed tags like the eye as well as some limited advancement but keep the bulk on the eye still." (BUILD_LOG 1484.)

### `warp2/house/tag_oom.py` (58 lines)

What the card held when a house lesson ran out of memory, kept as measurements only.

- **Used by:** warp2/house/tag_lora.py; tested by warp2/house/tests/test_a_house_oom_keeps_its_lesson.py.
- **Uses:** torch CUDA counters, nvidia-smi, and warp2/record/kept_file.py.
- **User intention:** keep the evidence of an out-of-memory failure so it can be looked at afterwards (receipt 19202).

### `warp2/house/text_runner.py` (428 lines)

ONE LANGUAGE MODEL, LOADED TO FIT. Its layers go where the room is (the card, the card and memory, or read from disk a layer at a time - warp2/room/split_load.py). Its tag adapter (a LoRA taught to read and write the Eye's tags, warp2/house/tag_lora.py) is put on when there is one, and the runner says when that adapter has been written again since it was loaded, so the house loads the newer one. An answer is the model's own words for one prompt, greedy, as long as asked - asked to answer without thinking first, and with any <think> block set aside (BUILD_LOG 1486). A yes/no question is also answered as the chance of "yes" read from the model's own next-token chances (BUILD_LOG 1706), so a judge's verdict is read from fixed options, not from its words.

- **Used by:** warp2/house/house.py (a language model the house holds).
- **Uses:** torch, transformers, peft (only when the model is loaded); warp2/room/split_load.py (where its layers go); warp2/house/held_small/{text_base,adapter_on}.py (the base and the adapter from their small forms, BUILD_LOG 1562 and BUILD_LOG 1563); warp2/models/yes_no.py (the words of yes and no, BUILD_LOG 1706). BUILD_LOG 1707: the chance of "yes" is read over every word the model knows, not only its likeliest twenty, so it is always a number.
- **User intention:** "holds models like ollama ... inside the warp ... add back in loras and training those new models". (BUILD_LOG 1484.) Andrew, 2026-10-16, item f: "score the fixed options directly; keep the text path only where logprobs are not available".

### `warp2/house/web_tag_lessons.py` (118 lines)

THE MODELS LEARN THE KNOWLEDGE GRAPH'S OWN DEHYDRATED FORM. A web tag of the lane (a repeated group of tags, kept once) is one token, written "<wt:N>". Each lesson is one web tag both ways: the token and what it holds (its web form with the places it fills, the open places "?"), and what it holds back to the token - so a model reads and writes the same tags the graph and the Eye are made of, as WARP1's net tags were taught as single tokens (WARP\warp\kg\tokens.py). The web tags taught are those of the newest page of the book that made any, so each turn's lessons are what the graph most lately took in.

- **Used by:** warp2/house/tag_lessons.py (the house models' lessons).
- **Uses:** warp2/tags/dehydrated/{book,whole_lane}.py (the knowledge graph held small, its web tags); warp2/house/tag_lessons.py (key); warp2/equation_book/kept_files.py (the record and pages read whether kept by function or not); (stdlib) json, pathlib.
- **User intention:** "We need to train a lora for the models". (18:58): "it should learn those tags, sort of like tokens. That way, in fact, exactly like tokens, to include web tags." (2026-07-17, WARP1 tokens.py): "they will act as single tokens to train on that we can train the models to know the meaning of." BUILD_LOG 1508.

### `warp2/house/worded_check.py` (280 lines)

DOES THE MODEL STILL ANSWER THE WARP'S OWN ASKS WITH SOMETHING THAT SAYS SOMETHING. The tag adapter was kept on one measure only: its loss on held-back lessons. A model can lower that loss and still answer every real ask with one short code. So the held-back asks the warp really made (door lessons whose answer had words in it) are asked for real: the model writes its answer, the door reads it, and it counts as worded when the door takes it and it says something. The same asks are read three ways: with the adapter as it was, with the adapter after teaching, and with no adapter at all (bare). A bare reading is kept by the ask's key beside the adapter, because the bare model never changes.

- **Used by:** warp2/house/tag_lora.py (TagLora.teach: whether the adapter is kept), warp2/house/adapter_reading.py (a reading outside a teaching turn).
- **Uses:** warp2/house/door_lessons.py (says_nothing), warp2/models/ tag_door.py (tags_out: what the door takes from an answer), warp2/house/text_runner.py (chat_text, without_thinking), warp2/record/kept_file.py; torch (only when a model answers).
- **User intention:** the LoRAs are "to make the models work with the dehydrated tag system". (2026-12-04): "All the wrong should be added to eye and lora training" - found on the way: the house models answered asks with one code (BUILD_LOG 2616).

## Tests

- `warp2/house/held_small/tests/__init__.py` - the tests of the house's models held small.
- `warp2/house/held_small/tests/test_a_hold_says_its_room.py` - BUILD_LOG 2430. The half-the-room floor turned 175 of qwen3-1.7b's 346 reads away (21:17Z). Before the floor is lowered to the attention keep, the margin must be measured (Muse 2724).
- `warp2/house/held_small/tests/test_a_house_model_is_kept_small_and_loaded_from_there.py` - Proves, on a tiny language model made here: - every tensor of a weight file comes back from the book bit for bit, a kind numpy has no name for (bfloat16) included; - a tensor two files hold is kept once; - the model loaded from the small form is the model its weight files give: every part equal, the same answer to the same prompt; - a weight file changed since it was kept is read as a file, and a model never kept is read from its files; - the text runner loads through the small form when the house hands it the home, and every house model's files are kept by one run that passes over what is already kept.
- `warp2/house/held_small/tests/test_a_made_not_saved_part_in_a_weight_file_is_passed_over.py` - Proves that a weight file holding a part the model makes for itself and does not save (the picture reader's position counters, as its real file does) still fills the model from the book, equal to the model read from that same file - and that a kept tensor the model has no place for at all still stops the filling.
- `warp2/house/held_small/tests/test_a_model_is_run_from_the_rows_the_book_keeps.py` - Proves, end to end on a tiny language model made here: - separation epochs keep the weights whose rows repeat as their distinct rows (form 4), and the model filled the ordinary way from that book is still the model its weight files give, part for part; - asked for the small form, the two layers kept as rows are put in as layers RUN FROM those rows (their weights are never made whole), the model's own word table is left whole and tied, the answers are the same as the whole model's, and the tally says fewer rows were worked than asked for; - the text runner asks for it when the model carries no adapter, and the house says how many layers of each model it holds are run small.
- `warp2/house/held_small/tests/test_a_model_is_taught_from_its_small_form.py` - Proves that the model a tag lesson teaches is filled from its small form when it has one (the book is what loads it, and it equals the model from its weight files part for part, with a new adapter carried on), and is read from its weight files when it has none.
- `warp2/house/held_small/tests/test_a_ram_copy_keeps_the_warps_least_free_and_is_said.py` - BUILD_LOG 2690 (Grok 1001, carried by Muse 3177). A weight's RAM copy kept RAM at half of what was free at the first copy - with 2 GB free that is 1 GB, under the warp's own least free RAM (1,536 MB), so the runner could be left short.
- `warp2/house/held_small/tests/test_a_ram_fall_is_split_into_own_and_others.py` - BUILD_LOG 2699 (Codex 808, carried by Muse 3191).
- `warp2/house/held_small/tests/test_a_small_form_miss_is_said_with_its_trace.py` - When a model, an adapter, a reader or a picture model cannot be filled from its small form, the house still reads its files - and now says the miss WITH its trace.
- `warp2/house/held_small/tests/test_a_small_form_skip_says_why.py` - A language model that is NOT filled from its small form - no weight files, no small form that matches them, or placed to disk with no memory limits - goes back to its weight files and now SAYS why.
- `warp2/house/held_small/tests/test_a_streamed_base_loads_real_adapter_values.py` - both adapter loading routes retain real LoRA values beside an idle meta base.
- `warp2/house/held_small/tests/test_a_weight_the_card_cannot_hold_waits_in_ram.py` - BUILD_LOG 2686. make_code's granite answers (2026-12-05 12:45-13:42Z) held 251 of 280 weights on the card and read the other 29 off the book again for every token: 162,980 MB read, 10 s a token.
- `warp2/house/held_small/tests/test_after_the_prompt_the_floor_is_half_the_start.py` - BUILD_LOG 2854.
- `warp2/house/held_small/tests/test_an_adapter_file_read_says_why.py` - When an adapter is not put on from its small form and its file is read instead, the house log says so and why - in every case, not only when something raised.
- `warp2/house/held_small/tests/test_an_adapter_is_put_on_within_the_models_limits.py` - Proves that when a model was placed within limits (split between the card and memory), the adapter stage is handed those same limits - whether the adapter comes from the book or from its file - and that a model placed with no limits hands none.
- `warp2/house/held_small/tests/test_an_adapter_put_on_reads_each_base_weight_once.py` - Putting a tag adapter on a base run from its book rows reads each base layer's weight off the book ONCE, and the model with its adapter gives the same answers as an ordinary model with the same adapter.
- `warp2/house/held_small/tests/test_an_adapter_put_on_reads_no_base_weight.py` - Putting a plain LoRA tag adapter on a base run from its book rows reads NO base weight off the book - peft asks only shapes, devices and kinds - and the model with its adapter still answers as an ordinary model with the same adapter.
- `warp2/house/held_small/tests/test_an_answer_gives_the_card_back.py` - BUILD_LOG 2477.
- `warp2/house/held_small/tests/test_an_answer_leaves_room_for_its_attention.py` - BUILD_LOG 2349. granite-4.1-3b ran out of card memory in its attention after 617 s (2026-11-28 00:21Z: "Tried to allocate 1.40 GiB ... 0 bytes is free ... 12.38 GiB is allocated by PyTorch" on a 7.96 GiB card).
- `warp2/house/held_small/tests/test_an_answer_reads_each_weight_once_while_there_is_room.py` - BUILD_LOG 1951h. A BookLinear read its weight off the book for every token, so one qwen3-1.7b answer took 4,000-5,000 s (61% reading pages, 28% copying to the card - py-spy, 2026-11-20 00:59 UTC).
- `warp2/house/held_small/tests/test_an_answer_says_what_it_read_and_held.py` - BUILD_LOG 2424. granite-4.1-3b streams all 280 layers from the book at 16-57 s a token, and its residency line could not say whether its weights were held or read again for every token.
- `warp2/house/held_small/tests/test_floating_buffer_and_deep_storage_models.py` - Proves: - when a language model does not fit in card + memory (`split to disk` with `max_memory`), `TextBase` loads it from the TensorBook using `FloatingLayerBuffer` even after `.safetensors` files are deleted; - offloaded layers stay on `meta` while idle, stream from the TensorBook during `forward` / `generate`, release back to `meta` immediately after each forward pass, and produce the exact same logits and generated tokens as the full in-memory model; - `ImageRunner.half()` and `ImageRunner.need()` work from `models_small` when `.safetensors` files have been removed; - `KeepAll.separate_epoch()` runs a separation epoch on the house book.
- `warp2/house/held_small/tests/test_streamed_tensor_owners_survive_an_adapter.py` - 
- `warp2/house/held_small/tests/test_the_direct_and_training_loaders_fill_from_the_small_form.py` - Proves that a direct model is filled from its small form when it has one and answers, and is read from its weight files when it has none; and that the LoRA round asks the small form before any weight file is read (read from its source - a whole round is too heavy for a test).
- `warp2/house/held_small/tests/test_the_house_book_lets_go_when_a_file_is_kept_again.py` - Proves that the house's book does not grow each time a weight file is written again (a tag adapter is, by every lesson): kept again and again, the pages stay at two keepings' size and the newest reads back exactly; a tensor two files hold stays while either file does; and a file written again after a model was filled from it is noticed.
- `warp2/house/held_small/tests/test_the_reader_the_picture_model_and_the_adapter_load_from_their_small_forms.py` - Proves, on tiny models made here: - the weight files of a folder are the ones its index names, or its one file, with the variant when asked - never a stray file beside; - the picture reader from the book equals the one from its file, part for part, and its runner loads from the book; - every weighted part of a picture pipeline from the book equals the part from its files, the runner's pipeline is built from them, and the same seed draws the same picture either way; - a tag adapter put on from the book gives the same model and the same answer as peft reading its file, and peft's own reader is put back afterwards; - with no small form each of them reads its files as before.
- `warp2/house/held_small/tests/test_the_room_for_a_longer_answer_follows_what_was_seen.py` - The room a device keeps free for an answer longer than any seen is worked out from the longest seen, by length, and never more than half the room. What was seen is kept in a file, so a house started again begins from it.
- `warp2/house/held_small/tests/test_weights_read_for_one_answer_stay_held_for_the_next.py` - BUILD_LOG 2635. A model's weights read off the book for one answer stay held for its next answer: the next answer reads nothing again.
- `warp2/house/tests/__init__.py` - Package marker. Empty on purpose — test modules import what they test directly, so nothing here should ever run at collection time.
- `warp2/house/tests/owned_house.py` - reap exact process handles started by one test on every exit path.
- `warp2/house/tests/test_a_cut_answer_is_kept_on_the_residency_line.py` - A chat answer the house stopped at the asker's wait (BUILD_LOG 2178) says `cut` to the asker; its residency line must say `cut` too, so a clean cut can be seen from the house's own record. An answer that was not cut carries no `cut` mark.
- `warp2/house/tests/test_a_door_answer_that_says_nothing_is_not_taught.py` - A door answer that is only a model's inside code ("#hidden_100"), one bare <token>, or a line of the prompt said back is not taught to the LoRAs; real words and real tags still are.
- `warp2/house/tests/test_a_failed_answer_keeps_its_ram_low.py` - BUILD_LOG 2694 - an answer that fails part-way still says what it held and the least free RAM it saw (`weights.ram.lowest_mb`) on the house's line; before, only a finished answer wrote `weights`.
- `warp2/house/tests/test_a_failed_answer_keeps_only_measured_counts.py` - failed generation keeps measured input counts and no invented output count.
- `warp2/house/tests/test_a_failed_house_ask_keeps_its_reason.py` - A failed house ask keeps its reason on the house's own residency line ("why"), and an ask whose asker hung up before the answer could be sent is marked "asker_left" - kept as it was answered, not turned into a 500.
- `warp2/house/tests/test_a_failed_house_ask_keeps_its_stack.py` - A failed house ask keeps its WHOLE stack on the house's own residency line ("stack"), not only its last line ("why"), so the place that failed can be found from the house's record afterwards. A good ask has none.
- `warp2/house/tests/test_a_house_answer_is_the_answer_not_the_thinking.py` - A house model is asked to answer without thinking first (the chat form's own switch), a form with no switch is asked as before, a tokenizer with no chat form gets the plain prompt, and a <think> block - closed, or cut off when the answer's room ran out - is set aside.
- `warp2/house/tests/test_a_house_answer_says_its_tokens.py` - A house language-model answer's line says how long the answer was: the prompt's tokens, the tokens made, the most asked, and the working seconds per token made.
- `warp2/house/tests/test_a_house_ask_carries_its_request_id.py` - Each house ask gets its own id, minted by the asker before it is sent. The house keeps that id, unchanged, on its residency line; the asker keeps it too (last_request_id, and .request_id on a timeout or error).
- `warp2/house/tests/test_a_house_ask_waits_its_learned_patience.py` - BUILD_LOG 2177. On 2026-11-22 the runner waited over two hours inside wire_the_kg on one house answer that never came: the house ask had no clock, while every other model is watched by its learned patience.
- `warp2/house/tests/test_a_house_chance_marks_are_not_speed.py` - A yes/no chance's made tokens are mark tokens its scoring loop added, not words of an answer: its counts say so (`made_are`), and its line gives no seconds per token. An answer's line still does.
- `warp2/house/tests/test_a_house_chance_says_its_tokens.py` - A house yes/no chance's line says its shape as an answer's does: the prompt's tokens, the mark tokens stepped over, the most it may step.
- `warp2/house/tests/test_a_house_chance_waits_its_learned_patience.py` - BUILD_LOG 2179.
- `warp2/house/tests/test_a_house_line_says_load_and_work_time.py` - Each house residency line says how long its ask took ("took": seconds), and - when the house says how its model was had - whether the model had to be loaded, how long the load took and how long the answer itself took.
- `warp2/house/tests/test_a_house_load_failure_keeps_its_stage.py` - Proves that a natural house load failure reaches its caller with the original stack and base/adapter stage, without recording prompt text.
- `warp2/house/tests/test_a_house_load_says_where_its_seconds_went.py` - A house load says where its seconds went: making room in memory and on the card (with the names put down), the making itself, measuring the model's need, and the text model's own stages (placement, tokenizer, base, adapter).
- `warp2/house/tests/test_a_house_model_gives_its_chance_of_yes.py` - The house's language models were never read by their chance of "yes": a judge's words came back and the tag door blanked them (not tags), so no model judge could be read (state/training/outputs.jsonl, 11-10 to 11-17).
- `warp2/house/tests/test_a_house_model_scores_yes_and_no_over_every_word.py` - After BUILD_LOG 1706 the house's judges still could not be read: at 17:40 UTC (state/control/commands/done/hc_1710.json) qwen2.5-coder, asked inside "[[verdict ", wanted digits and its end-of-turn, "yes" and "no" were not among its likeliest twenty tokens, and the chance came back None.
- `warp2/house/tests/test_a_house_model_with_no_written_length_answers_in_full.py` - A house language model whose models.json entry has no "max_tokens" (granite-4.1-3b and qwen2.5-coder-1.5b-instruct) used to be given ONE new token per answer: the roster sent 0 and the house read 0 as 1.
- `warp2/house/tests/test_a_house_oom_keeps_its_lesson.py` - An out-of-memory failure keeps the lesson shape it failed on and raises the same failure again.
- `warp2/house/tests/test_a_load_waits_while_room_is_coming.py` - A model whose need does not fit waits a look at a time while each look finds more room, and is loaded the moment a look finds no more - never refused (BUILD_LOG 2342).
- `warp2/house/tests/test_a_model_is_loaded_whole_on_the_card_when_it_can_be.py` - Seen 2026-11-25 19:23-20:38 UTC (state/house/residency): granite was loaded while qwen3 was held on the card, so granite was split between the card and memory, and every granite ask failed at once with "Expected all tensors to be on the same device, cuda:0 and cpu".
- `warp2/house/tests/test_a_pending_house_line_is_rejoined_as_a_new_line.py` - BUILD_LOG 2254. An oracle tried line that said "pending" is written to a real receipts lane - inline, and put out of line into the evidence store as a big receipt is - and read back.
- `warp2/house/tests/test_a_put_down_for_no_room_is_said.py` - When the house puts a model down because the machine has no room for new work, it says so, and says whether the free room was read at all.
- `warp2/house/tests/test_a_spoilt_card_ends_the_house.py` - A driver-level CUDA fault ("CUDA error: ...", AcceleratorError) spoils the card for the whole house process, so the house ends after that request and the next ask starts it anew. Torch's recoverable "CUDA out of memory" does not end it.
- `warp2/house/tests/test_a_tag_lesson_fits_its_turn.py` - A house model's tag lesson teaches only what fits in its turn: the lessons not reached keep their place and are taught next turn; what one lesson cost is kept beside the adapter; with no turn open every new lesson is taught, as before.
- `warp2/house/tests/test_a_tag_turn_is_named_before_it_starts.py` - A house model's tag-lesson turn writes which model and which lessons it is about to teach BEFORE the model is loaded.
- `warp2/house/tests/test_a_tag_turn_leaves_room_to_save.py` - A house model's tag turn times how long saving its adapter takes, keeps that beside the adapter, and leaves room for it next turn, so the turn ends inside its clock and not after it.
- `warp2/house/tests/test_a_tag_turn_says_its_clock.py` - A tag turn's "began" line says how many seconds its turn had left when it began (remaining_seconds_at_begin; null with no turn open).
- `warp2/house/tests/test_a_tag_turn_says_why_it_stopped.py` - A tag turn's "ended" line (and its result) says WHY it stopped, apart from the clock reading: "completed_all_offered" when every lesson named in "began" was taught, "forecast_would_not_fit" when the measured cost said the rest would not fit in the time left, "deadline_expired" when teaching stopped because the turn's time was up.
- `warp2/house/tests/test_adapters_run_the_base_from_its_small_form.py` - A real LoRA adapter can run over an exact compact base layer.
- `warp2/house/tests/test_an_adapter_is_kept_only_while_asks_still_get_worded_answers.py` - A house model's tag adapter is kept only while the warp's own held-back asks still get worded answers: a code, a bare token or nothing is not worded; the keep rule needs the loss no worse AND no fewer asks worded; an adapter that reads worse than no adapter by more than one standard error is moved aside whole (never deleted), and the house then sees no adapter and loads the model bare.
- `warp2/house/tests/test_an_adapter_keeps_the_bases_offload_folder.py` - 
- `warp2/house/tests/test_an_asker_gives_the_card_back_before_asking.py` - Proves the asker gives back the card memory torch caches but does not use before it asks the house, and never loads torch only to do it (BUILD_LOG 1850c).
- `warp2/house/tests/test_door_lessons_count_what_they_skip.py` - Each read of the door lessons counts the door rows it taught and the ones it passed over, by reason, and writes that as one line in state/training/door_lessons.jsonl (BUILD_LOG 2397).
- `warp2/house/tests/test_non_row_forms_stay_in_the_book.py` - Lane-coded weights do not become permanent dense model weights.
- `warp2/house/tests/test_test_house_processes_are_owned.py` - a failed test reaps only servers it started.
- `warp2/house/tests/test_the_ask_in_flight_is_named.py` - While a house ask is in flight, state/house/asking/<pid>.json names its request id, door and model, with no end; when it ends the same file says how and after how long.
- `warp2/house/tests/test_the_fetcher_takes_whatever_weights_a_repo_has.py` - The fetcher used to ask only for *fp16.safetensors, so every repository that names its shards any other way came back with configs and no weights at all.
- `warp2/house/tests/test_the_house_gives_room_back.py` - The house keeps its models only while the machine has room: with room for new work nothing is put down; with none, the model used longest ago goes, one a look, until there is room again or nothing is held; and the house's serving loop looks each time it wakes.
- `warp2/house/tests/test_the_house_holds_models_inside_the_warp.py` - The house holds the WARP's own models, like Ollama and ComfyUI: - the shelf knows a language model from a picture model; - the keeper puts down the model used longest ago when room is needed; - a tiny language model answers through the house, and over HTTP the way Ollama is asked; a tiny picture model draws a picture; - a house that cannot start says why; - the Eye's mixes and ties become tag lessons both ways, half held back; - a model learns the new lessons once, on its adapter, kept only when the held-back lessons did not get worse, and the house loads the new adapter; - a model is fetched only with an open licence, with its record; - the roster asks a "house" model through the house.
- `warp2/house/tests/test_the_house_keeps_a_model_whose_put_down_cannot_help.py` - Seen 2026-11-25 (state/house/residency): before each granite answer the keeper put the coder model down to fit granite's 6 GB need, though the coder held 0.03-0.34 GB and putting it down could never make 6 GB fit; the coder's next ask then waited ~50 s to load again instead of ~5 s.
- `warp2/house/tests/test_the_house_keeps_what_it_held.py` - After every request it answers, the house writes one line to state/house/residency/<day>.jsonl: what was asked, how it went, where the model ran, every model then held with its size, and the house's own size.
- `warp2/house/tests/test_the_house_names_who_asked_it_up.py` - The house's start line names who asked it up: the parent's pid, name and start time (UTC). A parent that cannot be read, or one that started after the house (a reused pid), is filed with "none", never guessed.
- `warp2/house/tests/test_the_house_reads_pictures.py` - The house's own picture reader, in place of Ollama's: - a CLIP folder is a "reader" on the shelf, and is not enlisted to answer prompts; - a tiny CLIP gives a chance that a picture shows a subject, and with a real picture to hand the chance it is the same kind of thing; - the reader gives the evidence every reader gives, so a searched picture is judged: a high chance passes, a low one is "answered no"; - only the files named are fetched.
- `warp2/house/tests/test_the_house_says_when_it_starts_and_why_it_ends.py` - The house writes a start line (its pid, port and code mark) and an end line saying why it ended: ALL_STOP, or its code written again.
- `warp2/house/tests/test_the_house_stops_when_the_asker_has_gone.py` - BUILD_LOG 2178.
- `warp2/house/tests/test_the_models_learn_the_graphs_web_tags.py` - The house models' lessons include the knowledge graph's own web tags, both ways: a web tag as one token and what it holds, read from the newest page of the graph's small form; none when nothing is held small.
- `warp2/house/tests/test_the_residency_line_names_the_loader_path.py` - The house's residency line for an ask carries the asked model's own load record (`run_small`: layers run small, streamed from the book, and `floating_buffer`), so a later timing names the real loader path straight off.
- `warp2/house/tests/test_the_room_is_looked_at_as_each_answer_begins.py` - The house answers one request at a time, so the look between requests never comes during a long answer.
- `warp2/house/tests/test_web_tag_lessons_read_a_kept_record.py` - The house models' web-tag lessons read the small KG's record and pages whether they are kept by function or not yet kept.
- `warp2/house/tests/test_worded_readings_stay_inside_the_turn_and_the_card.py` - BUILD_LOG 2634. The held-back asks are read shortest first; a new ask is read only while the answerer says the card has its room; an ask already read once is read again whatever the room, so before and after are always the same asks.
