# The side steps

The loop's upkeep and practice, one turn each, in the order `warp2/work/side/turns.py` holds them. "Training" steps teach a model something; the rest keep something. Each line is what the step's own class says it is for. Made by `bench/clarity_maps.py`.

**61 steps, 28 of them training.**

| # | step | training | file | what its class says |
|---:|---|---|---|---|
| 1 | `refine_datasets` |  | `warp2/work/side/refine.py` | Refine the work when it changed, else the next wanted hub topic. |
| 2 | `sweep_out_slop` |  | `warp2/work/side/doctor.py` | Slop out of the work and the KG, a turn at a time. |
| 3 | `teach_eye_what_was_made` | yes | `warp2/work/side/make_eye.py` | The Eye's lessons from the make cycle. |
| 4 | `tag_what_all_have_not` | yes | `warp2/work/side/tag_catchup.py` | Every model tags what it has not. |
| 5 | `practice_what_is_weakest` | yes | `warp2/work/side/practice.py` | Practice on the biggest need. |
| 6 | `try_eye_on_tasks` | yes | `warp2/work/side/capability.py` | One try of the Eye at one task models are trained for. |
| 7 | `search_components_for_grown_concepts` | yes | `warp2/work/side/components.py` | Search for the parts of the concept that grew most. |
| 8 | `learn_image_feedback` | yes | `warp2/work/side/asked.py` | Learn from pictures a person confirmed or turned down. this is the training that used to run the moment the button was clicked. It is practice, so its share follows competence. |
| 9 | `make_asked_image` |  | `warp2/work/side/asked.py` | Make the oldest picture a person asked for. URGENT. A person asked, so it goes before the machine's own work, and it raises the waiting mark so training does not start a round under it. One picture a pass. |
| 10 | `learn_depth` | yes | `warp2/work/side/depth_lessons.py` | teach the Eye's depth action pair exact frames; now and then show what it draws. |
| 11 | `learn_sounds` | yes | `warp2/work/side/sound_lessons.py` | teach the Eye real sounds, a turn at a time. |
| 12 | `learn_videos` | yes | `warp2/work/side/video_lessons.py` | teach the Eye real video, a turn at a time. |
| 13 | `learn_true_image` | yes | `warp2/work/side/true_image_lessons.py` | teach the lens-bending error concept the well's lessons, in order, from true frames; now and then show it. |
| 14 | `practice_centering` | yes | `warp2/work/side/images.py` | Take one image subject through practice. the verb is `practice_centering` on purpose. Loop.run already gave that name a competence share; the step that used it had been dropped, so the share was set and never read. |
| 15 | `triage_unknown_images` |  | `warp2/work/side/triage.py` | Stage concept guesses for images nobody could name. it never trains at the moment of the click. Andrew asked for the button to only add to a pile; this step is what reads the pile later. |
| 16 | `make_and_play_game` | yes | `warp2/work/side/games.py` | Find games, read them, have them coded as build work, learn one, measure one, and choose more. |
| 17 | `learn_code` | yes | `warp2/work/side/code.py` | One pass of code learning. "proven" only when code written for exactly this topic passed its test — a hand-written recipe, or a module the build lane wrote and a test verified. A topic with neither becomes build work, and nothing is written as training until there is code that passed. |
| 18 | `make_code` | yes | `warp2/work/side/make_code.py` | Look for tasks and examples, write and fix one task, and write one solved task another way. |
| 19 | `house_draw` |  | `warp2/work/side/house_steps.py` | The house's own drawing of a picture a person asked for, once per ask. |
| 20 | `teach_house_tags` | yes | `warp2/work/side/house_steps.py` | A little learning in the Eye's tags for one house model. |
| 21 | `learn_logic` | yes | `warp2/work/side/logic.py` | One pass of logic learning. "proven" only when a proof written for exactly this topic held — a hand-written proof, or a module the build lane wrote and a test verified. A topic with neither becomes build work. And every turn, claims in the KG that no proof stands behind are taken back. |
| 22 | `learn_math` | yes | `warp2/work/side/maths.py` | One pass of maths learning. the same rules as LogicStep — "proven" only when a proof for exactly this topic held; a topic with no proof becomes build work; claims in the KG no proof stands behind are taken back every turn. |
| 23 | `test_the_fleet` |  | `warp2/work/side/fleet.py` | One round of the fleet test. this runs every model, so it is the dearest side step. The cadence spaces it by what it measured, so it is not given a clock here. |
| 24 | `hunt_proofs` |  | `warp2/work/side/proofs.py` | Recheck proofs, then prove a couple of unproven parts. |
| 25 | `train_pairs` | yes | `warp2/work/side/pairs.py` | One turn of block teaching for the Eye's block parts. it is training, so its share follows competence like the rest. |
| 26 | `train_eye_blender` | yes | `warp2/work/side/blender.py` | One turn of random training in one of the two Blender projects. |
| 27 | `train_eye` | yes | `warp2/work/side/eye.py` | One turn of training the WARP's Eye. it is training, so its share follows competence like the rest. |
| 28 | `train_chat` | yes | `warp2/work/side/chat.py` | One turn of the chat's learning. |
| 29 | `train_wise_men` | yes | `warp2/work/side/wise_men.py` | One stage of 3 wise men training. |
| 30 | `inflate_training_web` |  | `warp2/work/side/inflate.py` | Fill thin parts of the training web. it calls `auto_inflate_sparse_domains`, the method built for exactly this and never called. The hand-made loop in run.py had its own copy of the same walk. |
| 31 | `keep_outputs` |  | `warp2/work/side/keep_outputs.py` | The record of everything, into the training web. |
| 32 | `keep_webs` | yes | `warp2/work/side/webs.py` | One turn of keeping the webs. it learns from outside, so its share follows competence like the other learning steps. |
| 33 | `assemble_webs` | yes | `warp2/work/side/assemble_webs.py` | The connection KG assembled once more. |
| 34 | `propose_tag_types` | yes | `warp2/work/side/tag_types.py` | One new tag type, proposed and decided. |
| 35 | `tend_the_fleet` |  | `warp2/work/side/models_life.py` | One turn of finding, trying and retiring models. |
| 36 | `weigh_the_gate` |  | `warp2/work/side/gate_candles.py` | One measurement of the gate per gate version; nothing between. |
| 37 | `break_down_parts` |  | `warp2/work/side/break_down.py` | One turn of keeping the tree broken down; nothing when no file changed. |
| 38 | `measure_picture_concepts` |  | `warp2/work/side/picture_concepts.py` | Which picture concepts have learned anything, measured on the reference pictures. |
| 39 | `pull_pictures` |  | `warp2/work/side/picture_pull.py` | One page of a labelled picture dataset for each picture asked for. |
| 40 | `evolve_on_graph` | yes | `warp2/work/side/graph_play.py` | one self-play round on the knowledge graph. |
| 41 | `dehydrate_raw_captures` |  | `warp2/work/side/raw_capture_backlog.py` | Settle one bounded batch of the raw capture backlog each turn. |
| 42 | `keep_the_kg_small` |  | `warp2/work/side/keep_kg_small.py` | each turn, the closed segments of the tag lane not yet held small, written small and checked. |
| 43 | `dehydrate_what_is_not` |  | `warp2/work/side/dehydrate_rest.py` | each turn, what is not in its small form yet - found, kept small, read back, and what waits said. |
| 44 | `bring_the_folder_to_the_kg` |  | `warp2/work/side/to_the_kg.py` | each turn it gets, the folder to the KG emptied into the KG, every file proved first. |
| 45 | `keep_eye_book_small` |  | `warp2/work/side/eye_book_small.py` | each turn, the Eye's tensor book's old pages kept aside, its room given back, and its tensors made smaller. |
| 46 | `mine_the_lab` |  | `warp2/work/side/lab_mine.py` | each turn, the lab's mine does its next readings for the Eye's concept pairs. |
| 47 | `learn_from_the_mines` | yes | `warp2/work/side/mine_lessons.py` | teach the Eye what the mines found, a turn at a time. |
| 48 | `keep_in_the_pieces_book` |  | `warp2/work/side/pieces_book.py` | each turn, one more of the warp's files mapped onto the pieces book's shelves, or a shelf bettered. |
| 49 | `find_what_needs_tags` |  | `warp2/work/side/needs_tags.py` | each turn, a little more of the state and the KG looked over for what still needs dehydrating or tags, so the steps that do that work always have a list of what is waiting. |
| 50 | `keep_papers_whole` |  | `warp2/work/side/whole_papers.py` | each turn, more of the papers kept whole; every paper says where the whole of it is. |
| 51 | `say_how_reliable_research_is` |  | `warp2/work/side/research_reliability.py` | each turn, one model's word on one source that is not held whole; joined when all have said. |
| 52 | `grow_warp_seed` |  | `warp2/work/side/seed.py` | The seed grown from the tree as it is now. |
| 53 | `share_public_kg` |  | `warp2/work/side/share.py` | This machine's public facts out to its feed, and every other machine's in. |
| 54 | `publish_what_is_public` |  | `warp2/work/side/publish.py` | What is new for the outside, checked and sent. |
| 55 | `publish_the_source` |  | `warp2/work/side/publish_source.py` | The tree's own source, checked and sent to its repository. |
| 56 | `feed_concept_datasets` |  | `warp2/work/side/concept_datasets_step.py` | the dataset generation system feeding the concept pairs, chosen by how little each has to learn from. |
| 57 | `find_sentence_roles` |  | `warp2/work/side/sentence_roles.py` | The parts of a sentence, found from the warp's own words and kept. |
| 58 | `learn_the_dehydrated_form` | yes | `warp2/work/side/dehydrated_lessons.py` | teach the Eye the dehydrated form, one segment of the record a turn. |
| 59 | `write_the_warps_own_notes` |  | `warp2/work/side/kg_own_layers.py` | each turn, the warp's own first note on as many unread sources as the turn has time for. |
| 60 | `combine_the_layers` |  | `warp2/work/side/kg_own_layers.py` | each turn, as much of the next layer as the turn has time for, made from the layers below. |
| 61 | `check_the_inference_web` |  | `warp2/work/side/kg_checks.py` | the logic, maths and common-error passes over as much of the web as a turn holds. |
