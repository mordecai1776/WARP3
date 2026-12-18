# Code map

Every package in the tree: how much is in it and what it says it is. Each links to a page listing every file with the description from that file's own header. Made by `bench/code_map.py`; run it again after a change and the map is current.

**In all:** 1,847 files of code, 355,842 lines, and 1,647 test files.

## `warp2/`

| package | code files | lines | test files | what it says it is |
|---|---:|---:|---:|---|
| [`warp2/work`](code_map/warp2__work.md) | 144 | 29,790 | 212 | The loop — what to do next, how much may be open at once, and when a thing is finished. Empty of imports so one module can be used without loading the rest. |
| [`warp2/store`](code_map/warp2__store.md) | 84 | 18,920 | 65 | The store — what WARP3 knows, held as facts and projected into something queryable. Empty of imports so one module of it can be used without loading the rest. |
| [`warp2/ask`](code_map/warp2__ask.md) | 45 | 17,364 | 67 | The user action centre: where a person asks the warp for something, and where what they asked for is turned into things the warp already knows. |
| [`warp2/train`](code_map/warp2__train.md) | 62 | 15,247 | 60 | Package entrypoint for training, LoRA management, and practice generation. |
| [`warp2/app`](code_map/warp2__app.md) | 66 | 11,932 | 26 | What keeps the one window lean. |
| [`warp2/tags`](code_map/warp2__tags.md) | 66 | 10,210 | 46 | The tag lane's closed segments, held small and read back exactly. |
| [`warp2/record`](code_map/warp2__record.md) | 41 | 8,567 | 52 | The record — what WARP3 writes down about what it did. Kept empty of imports so that a module of the record can be used without loading the rest of it. |
| [`warp2/ui`](code_map/warp2__ui.md) | 11 | 7,050 | 9 | Package entrypoint for UI and observer cockpit. |
| [`warp2/corpus`](code_map/warp2__corpus.md) | 48 | 6,799 | 28 | Every kind of file kept its least way, exactly - the ways, what was learned about them, and where it is kept. |
| [`warp2/models`](code_map/warp2__models.md) | 33 | 6,186 | 25 | What actually does the work. Which model is chosen, what it is told, what is done with what it says, and how its standing changes afterwards. |
| [`warp2/webs`](code_map/warp2__webs.md) | 36 | 6,087 | 46 | The connection KG: several interconnected webs over the base (the store's dehydrated tags), assembled continually from use. |
| [`warp2/house`](code_map/warp2__house.md) | 36 | 6,004 | 82 | The WARP's own model house: language and picture models held inside the WARP, fitted to its room. |
| [`warp2/control`](code_map/warp2__control.md) | 34 | 5,735 | 47 | Remote control of the warp from outside the machine: a small watcher on Windows takes a request file and does a full restart (runner, window, fresh bytecode), then writes down what happened. |
| [`warp2/pieces_book`](code_map/warp2__pieces_book.md) | 43 | 5,050 | 17 | The pieces book: files kept as walks over mined ways, read back exactly. |
| [`warp2/gate`](code_map/warp2__gate.md) | 19 | 4,781 | 12 | The gate. |
| [`warp2/make`](code_map/warp2__make.md) | 51 | 4,722 | 34 | The make cycle: how a thing gets made. |
| [`warp2`](code_map/warp2.md) | 7 | 4,224 | 0 | The import root. |
| [`warp2/room`](code_map/warp2__room.md) | 31 | 3,890 | 45 | How much memory the WARP may hold on this machine now, and each step fitted to it. |
| [`warp2/research`](code_map/warp2__research.md) | 16 | 3,262 | 18 | Going and looking something up: when it is worth doing, what counts as having found it, and what a found thing is allowed to become. |
| [`warp2/vault`](code_map/warp2__vault.md) | 22 | 3,032 | 9 | The mine's store in the vault: every paying number with the place that makes it, added to at every touch. |
| [`warp2/chat_learning`](code_map/warp2__chat_learning.md) | 18 | 2,527 | 15 | The chat's learning system. |
| [`warp2/seed`](code_map/warp2__seed.md) | 9 | 2,229 | 6 | Package entry for the Warp Seed: thin seed packaging, cryptographic manifest verification, hardware profiling, Light-Warp vs Nexus fitting, and hardware reality temperature recording. |
| [`warp2/refine`](code_map/warp2__refine.md) | 17 | 2,164 | 6 | The dataset refinery: find datasets (the warp's own work, Hugging Face, local files), cross them into one pool without repeats, measure which groups of rows help a fresh learner, and keep a weighted training block — the rest compressed, the harmful parts removed — and refine the refining itself from how each run did. |
| [`warp2/equation_book`](code_map/warp2__equation_book.md) | 27 | 2,075 | 5 | The equation book: a file's binary as one number, kept as the recipe that makes it. |
| [`warp2/capability`](code_map/warp2__capability.md) | 15 | 2,000 | 20 | The Eye taking on what models are trained to do: the list of tasks (tasks.py), a task's examples (examples.py), one try (trial.py), the notes on every try (notes.py), and a project opened when a task needs one (project_maker.py). |
| [`warp2/parts`](code_map/warp2__parts.md) | 19 | 1,768 | 7 | Doing a task in its smallest parts. |
| [`warp2/progress`](code_map/warp2__progress.md) | 16 | 1,446 | 7 | The readings that answer "is it improving?" and "is it healthy?" — each read from a file the warp already writes, never from a default. |
| [`warp2/builders`](code_map/warp2__builders.md) | 11 | 1,436 | 6 | The builders that change WARP3: their scores from the record, and the ability their scores give them. |
| [`warp2/makers`](code_map/warp2__makers.md) | 11 | 1,271 | 5 | Games, code and general practice: one loop, used three times. |
| [`warp2/integrity`](code_map/warp2__integrity.md) | 9 | 1,177 | 10 | Looking at the work after it is done. The twin scores, what they catch, and the root-cause probing that follows a measured weakness. |
| [`warp2/projects`](code_map/warp2__projects.md) | 8 | 1,105 | 5 | The half of a project that faces the machine. warp2/store/projects.py says what a project IS — a name, a home, and areas with intentions. |
| [`warp2/mines`](code_map/warp2__mines.md) | 9 | 1,073 | 5 | The warp's mines: places it digs for better ways, and what the Eye is taught from them. |
| [`warp2/causal`](code_map/warp2__causal.md) | 8 | 1,066 | 1 | Package entrypoint for decentralized causal inference and discovery. |
| [`warp2/decide`](code_map/warp2__decide.md) | 10 | 1,044 | 7 | Decision models: action models that never use text. |
| [`warp2/share`](code_map/warp2__share.md) | 6 | 919 | 7 | The public side, shared between machines. |
| [`warp2/given`](code_map/warp2__given.md) | 13 | 848 | 8 | What a model is given with its work, chosen and measured. |
| [`warp2/wise_men`](code_map/warp2__wise_men.md) | 7 | 759 | 7 | 3 wise men training: several models train off each other's chat. |
| [`warp2/publish`](code_map/warp2__publish.md) | 8 | 741 | 3 | The warp's public side, published by the warp. |
| [`warp2/sweep`](code_map/warp2__sweep.md) | 6 | 683 | 6 | The doctor's sweep: slop taken out of the work and the knowledge graph. |
| [`warp2/graph_play`](code_map/warp2__graph_play.md) | 5 | 682 | 7 | The knowledge graph's self-play (Evolve on Graph), its public and private sides, and the paper as facts. |
| [`warp2/number_mine`](code_map/warp2__number_mine.md) | 9 | 670 | 2 | The number mine: every seed starter run to its blowout point, its rows kept as starters. |
| [`warp2/golem`](code_map/warp2__golem.md) | 2 | 625 | 1 | Package entry for the Surface Golem (`Seraph Golem`): capability acquisition (`observe -> dehydrate -> repeat`), self-reformation toward user intention across the `nexus` (contained) and `golem` (wild) regimes, and user-rejection negative-stamp propagation to the Nexus spool. |
| [`warp2/numbers`](code_map/warp2__numbers.md) | 4 | 578 | 2 | The number book: the least known way to make a number, nested, in the warp's own compression. |
| [`warp2/nexus`](code_map/warp2__nexus.md) | 6 | 516 | 2 | Levels of control, families, and internal and external coins. |
| [`warp2/improve`](code_map/warp2__improve.md) | 6 | 433 | 3 | The models improving the warp itself. |
| [`warp2/tests`](code_map/warp2__tests.md) | 0 | 0 | 16 |  |

## `projects/`

| package | code files | lines | test files | what it says it is |
|---|---:|---:|---:|---|
| [`projects/behemoth_eye`](code_map/projects__behemoth_eye.md) | 334 | 57,163 | 428 | BEHEMOTH_EYE. |
| [`projects/single_point_of_truth`](code_map/projects__single_point_of_truth.md) | 59 | 23,320 | 40 | THE TWO NEW INGREDIENTS, as clean separate parts. cutouts/    an OBJECT and its true silhouette. |
| [`projects/adaptive_layers_by_attention`](code_map/projects__adaptive_layers_by_attention.md) | 39 | 15,475 | 5 | A status checker that parses analysis data to report coverage, goals, and score distributions. |
| [`projects/uhe`](code_map/projects__uhe.md) | 43 | 10,160 | 4 | Primary entry point for UHE. Opens the GUI by default. The GUI launches training as a headless subprocess through the meta-selected TORI path. |
| [`projects/pop_growth_lab`](code_map/projects__pop_growth_lab.md) | 69 | 7,973 | 23 | The lab's processes run on the processor, so the warp keeps the graphics card. |
| [`projects/game_builder`](code_map/projects__game_builder.md) | 34 | 7,935 | 7 | Sprites, tiles, visual descriptions, and entity attributes. |
| [`projects/centering_image`](code_map/projects__centering_image.md) | 26 | 6,186 | 36 | The action population: gives the action side dedicated action networks for fundamental visual operations: 1. |
| [`projects/holographic_input`](code_map/projects__holographic_input.md) | 22 | 5,904 | 1 | holographic_input — HDC input encoding research rig for the APEX project. |
| [`projects/master`](code_map/projects__master.md) | 15 | 3,339 | 18 | The named permanent training sets — one master and one per specialty — that accumulate and are never replaced, with the master built by taking turns across the specialty sets under stated quotas. |
| [`projects/image_video_to_blender`](code_map/projects__image_video_to_blender.md) | 20 | 3,284 | 6 |  |
| [`projects/warp_overview_maps`](code_map/projects__warp_overview_maps.md) | 3 | 2,677 | 2 | Canonical Architecture Graph & RAPTOR-Style Flowchart Topology for WARP3. |
| [`projects/game_player`](code_map/projects__game_player.md) | 11 | 1,463 | 4 | One turn of play: pick the coded game with the most left to learn for what it costs, and let the learner play it until the turn's time is up. |
| [`projects/photogrammetry_to_blender_adoption`](code_map/projects__photogrammetry_to_blender_adoption.md) | 6 | 1,066 | 1 | identify which photogrammetry methods are proven and define their reusable Blender interfaces |
| [`projects/recursive_self_improvement_lab`](code_map/projects__recursive_self_improvement_lab.md) | 7 | 684 | 0 | Recursive self-improvement research lab. |
| [`projects/skills`](code_map/projects__skills.md) | 5 | 526 | 0 | Implement the algorithm or pattern 'Bellman-Ford algorithm' as a small Python module. |
| [`projects/active_projects`](code_map/projects__active_projects.md) | 0 | 0 | 1 |  |
| [`projects/warp2_checks`](code_map/projects__warp2_checks.md) | 0 | 0 | 2 |  |

