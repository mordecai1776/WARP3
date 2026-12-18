# `warp2/refine`

17 files of code (2,164 lines), 6 test files (603 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/refine/__init__.py` (23 lines)

The dataset refinery: find datasets (the warp's own work, Hugging Face, local files), cross them into one pool without repeats, measure which groups of rows help a fresh learner, and keep a weighted training block — the rest compressed, the harmful parts removed — and refine the refining itself from how each run did.

- **Used by:** warp2/work/side/refine.py, warp2/train/runner.py.
- **Uses:** warp2/refine/refinery.py.
- **User intention:** "go on something like hugging face and get a dataset and be able to with some analysis refine that down into a weighted training block that will train a fresh network of any kind to a expected level that we can refine over time and from that figure out a way to refine that process itself"; "cross datasets ... combine them without repeats all into the training web".

### `warp2/refine/block.py` (106 lines)

What a refinement leaves on disk, under state/refine/<name>/: block.jsonl     the rows that help, each with its group and weight cold.jsonl.gz   the rows that make no difference, compressed, with their group scores — kept, not trained on removed.json    the ids of rows in groups that train the wrong way, with the score that removed them; their text is dropped web.json        the training web: every group, its rows' ids, the sources each row came from, and each group's verdict manifest.json   the counts, the level expected, the settings used

- **Used by:** warp2/refine/refinery.py; warp2/train/runner.py (reads a block's weights and what it removed).
- **Uses:** warp2/util.py (atomic_write_bytes); stdlib gzip, json, pathlib.
- **User intention:** "train on weighted groups of those and then compress the rest of the dataset and be able to get rid of the parts of them that just don't make a difference or train in the wrong way".

### `warp2/refine/built.py` (239 lines)

A dataset made from examples when none can be pulled. Examples are gathered from everything the warp has: its research in the KG (each finding's question and summary, each concept's definition, each source's title), its own work, local files, and pictures made for the topic. Each is kept by how much it is about the topic. Research is asked for more examples. Every example goes into the training web in the KG, one training block each, written once, weighted by what the refinery made of it. A built dataset remembers how many examples it was made from, so general work that brings new ones makes it be gathered and refined again.

- **Used by:** warp2/refine/refinery.py (Refinery.from_hub — when the hub has nothing for a topic, the dataset is built here; Refinery. rebuild — a built dataset gathered again when new examples have come in), warp2/work/side/refine.py (RefineStep — which built dataset has grown).
- **Uses:** warp2/refine/sources.py (Sources — the warp's own work, local files, pictures made for a topic), warp2/refine/rows.py (row_of, text_of), warp2/research/on_topic.py (how much an example is about the topic — no word list), warp2/research/ need.py (Needs — research asked for more examples), warp2/train/training_blocks.py (TrainingBlockIngestor — the training web in the KG), the store; stdlib json, pathlib.
- **User intention:** "in situations where it runs into a place where there is no data on the thing that it wants it should try to pull a dataset and if it cant find one then it should go and try to build one form as many examples as it can find. Those should all try to be updated through general work and they should be stored through the training web in the kg". He chose every source: the KG, its own work, local files, pictures, and a research need for more.

### `warp2/refine/combine.py` (237 lines)

Combining skills in one model, worked up to the same way datasets are learned. Each refined dataset is a skill with its own held-out rows. A combination is tried by training the fresh learner on the skills mixed, each at its weight, and scoring every skill on its OWN held-out rows against that skill learned alone. A combination is accepted only if no skill in it gets worse by more than its noise — a skill that drags another down "trains in the wrong way" for it. It works up one skill at a time from the best accepted combination, and a skill that lost ground in the mix weighs more the next time, the way a failing group does.

- **Used by:** warp2/work/side/refine.py (one combining step a turn, after the refining), warp2/train/runner.py (an accepted combination that holds the warp's own work adds the other skills' rows).
- **Uses:** warp2/refine/{block,proxy,rows,merge,value}.py; stdlib gzip, json, math, pathlib.
- **User intention:** "it should also try to work up to combining skills in one model in the same way it learns the datasets." Mixing weights set by how each domain fares is DoReMi's idea (arXiv 2305.10429); accepting only mixes that do not hurt any part is the refinery's own rule, one level up.

### `warp2/refine/curve.py` (36 lines)

The level a block trains a fresh learner to, and how that level moves with more data: trained on an eighth, a quarter, a half and all of the block, scored on the same held-out rows. The last doubling's gain says what one more doubling of data is expected to add.

- **Used by:** warp2/refine/refinery.py.
- **Uses:** warp2/refine/proxy.py (any learner with fit and score); stdlib math.
- **User intention:** a block that trains "a fresh network of any kind to a expected level that we can refine over time".

### `warp2/refine/groups.py` (44 lines)

Rows grouped by how they read: rows whose fingerprints share their leading bits are one group. A group, not a row, is what is weighed, kept, compressed or removed — one row's effect is too small to measure, a group's is not.

- **Used by:** warp2/refine/refinery.py.
- **Uses:** warp2/refine/simhash.py, warp2/refine/rows.py; stdlib math.
- **User intention:** "train on weighted groups of those".

### `warp2/refine/ledger.py` (81 lines)

The refinery refining itself. Every run is written down with the settings it used and what it gained over a random block of the same size; the next run's settings are chosen from that record — the best so far, with room to try the ones tried least (the upper-confidence rule, UCB1).

- **Used by:** warp2/refine/refinery.py.
- **Uses:** stdlib json, math, pathlib.
- **User intention:** "from that figure out a way to refine that process itself or build that in".

### `warp2/refine/merge.py` (91 lines)

Crossing datasets into one pool without repeats. The same input from two datasets is one row that keeps both sources; the same input with different answers is one row with all its answers (a row that teaches more than one thing). A near repeat — the same text but for a word or two — joins the row it repeats.

- **Used by:** warp2/refine/refinery.py.
- **Uses:** warp2/refine/simhash.py, warp2/refine/rows.py.
- **User intention:** "We should also be able to cross datasets for when the data has more than one thing in the training and we should be able to combine them without repeats all into the training web." Deduplication is also what the field measured to help (Lee et al., "Deduplicating Training Data Makes Language Models Better", 2107.06499).

### `warp2/refine/modality.py` (163 lines)

Every modality turned into something the refinery's learner can read. Text is read as it is. Numbers become one token per field and size. An image becomes the colours of a 4×4 grid and its shape. A modality with no reader yet (audio, video, or anything new) becomes only its kind and format — coarse, but not dropped — and is named as MISSING, so the warp can go and get or make a reader for it.

- **Used by:** warp2/refine/rows.py (what media a row carries), warp2/refine/refinery.py (every row given features the learner can read, whatever its modality; what could not be read is reported and asked for).
- **Uses:** PIL (images), stdlib hashlib, io, json, math, pathlib, urllib. warp2/tags/media/pictures.py (open_picture - a picture is opened from its small form first; BUILD_LOG 1591c);
- **User intention:** "make sure it looks up datasets for all modalities and if it doesn't have the things for it it should try to make it." His Eye brief (2026-09-19): universal adapters for input and output, "but only where needed".

### `warp2/refine/proxy.py` (108 lines)

The fresh network the refinery measures with: a word n-gram model trained on weighted rows in one pass and scored by how well it predicts held-out rows (mean log-probability a word). Trained by adding counts, so leaving one group out is subtracting that group's counts — every group is measured without training again.

- **Used by:** warp2/refine/value.py (what each group is worth), warp2/refine/ curve.py (the level a block trains to), warp2/refine/refinery.py.
- **Uses:** stdlib collections, math, re.
- **User intention:** a block that "will train a fresh network of any kind to a expected level". This is the small, fast stand-in the field uses to judge data before the real training (DoReMi, arXiv 2305.10429, weighs domains with a small proxy model); any learner with `fit`, `without` and `score` can take its place.

### `warp2/refine/recipe.py` (139 lines)

A training recipe: the whole path from a fresh model to a known ability. The FIRST run trains on the refinery's weighted groups and is measured job by job; each job is traced to the groups that teach its file. Every run after is weighted in response to what the runs before it reached — a group whose jobs are still failing weighs more, one whose jobs pass weighs less — for a set number of runs or until the target ability is reached. What each run reached and what it took (rows, runs) is kept, per model, so a NEW model follows the same path from run one and the path is refined by every model that walks it. Every group's record across every run and model is kept too: data about each thing in each training set.

- **Used by:** warp2/train/runner.py (each round trains on the recipe's weights for its run, and writes what the round reached back into it).
- **Uses:** warp2/refine/block.py (BlockFiles — the refinement's groups and web), warp2/util.py (atomic_write_bytes); stdlib json, pathlib.
- **User intention:** "all of that should be treated like the first training run and then all the same is done from that saved state and the new training run is done with the knowledge of all of that ... a system that can do a set amount of training runs with each one weighted in response to the first training run to get to a known point of ability in trained on thing and what it takes to do said thing. This is so we can take any new model and use this training to get it to a working state.

### `warp2/refine/refinery.py` (342 lines)

One refinement, end to end: rows from their sources crossed into one pool without repeats; grouped; each group weighed by a fresh learner against chance; helping groups kept and weighted, groups that make no difference compressed, groups that train the wrong way removed; the level the block trains to measured, and compared with a random block of the same size — which is how the refinement proves it did something, and what the ledger learns the refinery's own settings from. A hub dataset is read a page at a time for as long as each page still teaches the learner something new — the data's own need sets how much. Each page's rows are added to the counts so far, never the whole pool fitted again (`_Reading`; fix 6.5).

- **Used by:** warp2/work/side/refine.py (RefineStep), warp2/refine/__init__.py.
- **Uses:** warp2/refine/{sources,merge,groups,proxy,value,curve,ledger, block,rows,built}.py (built — a dataset made from examples when none can be pulled); warp2/store/store.py (the result goes into the KG); stdlib random.
- **User intention:** see warp2/refine/__init__.py.

### `warp2/refine/rows.py` (78 lines)

One training row in one shape, whatever it came as: an input, its targets (more than one when datasets disagree or a row teaches more than one thing), the sources it came from, and an id made from its input.

- **Used by:** warp2/refine/sources.py (every row found becomes one of these), warp2/refine/merge.py.
- **Uses:** warp2/chat_learning/datasets.py (conversation_of — the shapes chat datasets come in), warp2/refine/modality.py (media_of, numbers_of); stdlib hashlib, json, re.
- **User intention:** datasets from anywhere, "combine them without repeats all into the training web".

### `warp2/refine/simhash.py` (39 lines)

A 64-bit fingerprint of a text that changes little when the text changes little (Charikar's SimHash over word 3-grams). Two texts whose fingerprints differ in few bits are near repeats; texts whose leading bits agree read alike.

- **Used by:** warp2/refine/merge.py (near repeats), warp2/refine/groups.py (rows that read alike are grouped together).
- **Uses:** stdlib hashlib, re.
- **User intention:** "combine them without repeats".

### `warp2/refine/sources.py` (119 lines)

Where rows come from: the warp's own work (the verified training set it already builds), local files, and Hugging Face datasets read a page at a time. Each gives rows in one shape (warp2/refine/rows.py), tagged with where they came from.

- **Used by:** warp2/refine/refinery.py.
- **Uses:** warp2/train/outputs_rows.py (every graded answer), warp2/chat_learning/datasets.py (hub_rows, local_rows, get_json, HUB — the hub and local files, no library needed), warp2/train/dataset_curator.py (DatasetCurator — pictures made for a topic when none are found), warp2/refine/rows.py; stdlib json, pathlib, urllib.
- **User intention:** "find and create its own datasets from work use or online search".

### `warp2/refine/value.py` (87 lines)

What each group of rows is worth: how much worse the fresh learner does on held-out rows when that group is left out. Measured against NOISE — the same measure on random groups of the same sizes, which should be worth nothing — so a group is said to help, to harm, or to make no difference only when it stands out from what chance alone does.

- **Used by:** warp2/refine/refinery.py.
- **Uses:** warp2/refine/proxy.py, warp2/refine/rows.py; stdlib hashlib, math, random, statistics.
- **User intention:** refine "down to the most useful", and "get rid of the parts of them that just don't make a difference or train in the wrong way". Group influence by leaving it out is the idea behind datamodels and TracIn/TRAK (arXiv 2002.08484, 2303.14186), done exactly here because the learner is small.

### `warp2/refine/wants.py` (232 lines)

What to learn next, found — not listed. Every turn the candidates are gathered from everything the warp knows it lacks: what Andrew asked for, its open research needs, the skills it practises, the files its training path still fails on, and topics whose learning curve was still rising the last time they were read. Each carries a weight — how much it is needed, times how new it still is — and the heaviest is next. Nothing is ever finished for good: a topic comes round again, less often the more it has been read and the less it still teaches.

- **Used by:** warp2/work/side/refine.py (RefineStep — the next thing to learn).
- **Uses:** warp2/research/need.py (Needs — what the warp has said it does not know), warp2/train/bible.py (every skill it practises), warp2/refine/recipe.py (which parts of the training path still fail), warp2/refine/block.py and ledger.py (what has been refined, and whether it is still teaching), the Blender projects' random training (`wanted` — what they look for), warp2/capability/notes.py (how the Eye does at each model task); stdlib json, re.
- **User intention:** "it should be constantly looking for new things to learn".

## Tests

- `warp2/refine/tests/__init__.py` - Package marker for the dataset refinery's tests.
- `warp2/refine/tests/test_a_built_dataset_counts_as_read.py` - A topic counts as read whether its dataset came from the hub or was built from the warp's own examples, so it weighs less each time and other wants get their turn.
- `warp2/refine/tests/test_built.py` - When the hub has nothing for a topic, a dataset is built from the examples the warp has — its research in the KG and its own work — only those about the topic; research is asked for more; what is kept goes into the training web in the KG once; new examples brought by general work make it due again, and only they are added to the web.
- `warp2/refine/tests/test_pages_are_read_by_adding_counts.py` - Fix 6.5 (check E7). A hub dataset is read page by page by adding each page's counts to what was already counted, not by fitting the whole pool again twice a page — the work grew with the square of the pages (over 40 minutes in one test).
- `warp2/refine/tests/test_refine.py` - The refinery held to its promises: any row shape becomes one shape; datasets cross without repeats, keeping every source and every answer; a group that teaches the wrong thing is found and removed, one that helps is kept and weighted; the block is measured against a random block; the hub is read while it still teaches; the next run's settings come from the record; training only follows a refinement that proved itself.
- `warp2/refine/tests/test_state_files_written_whole.py` - The state files that silently started over after a torn write are now written whole and moved into place; no plain write_text is left in them.
