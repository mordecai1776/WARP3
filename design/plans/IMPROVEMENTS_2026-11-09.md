# Possible improvements - read from the warp's own records, 2026-11-09 23:15

Asked by Andrew, 23:10: "go through everything and look for possible improvements."

How this was made: from the records the warp keeps, not from reading every file.
- state/deadlines.json: every step's measured time (1,199 hours in all).
- state/work/side_progress.json: each step's measured gain.
- state/room/peaks.json: each step's measured memory.
- state/diagnostics/stuck_stacks.txt and tonight's installs.
Nothing here is changed yet. Each item says what was measured and what could be done.

## 1. Where the time goes

| Step | Hours in all | Mean a turn | Turns |
|---|---|---|---|
| refine_datasets | 196.5 | 24.6 min | 479 |
| refine_terms | 174.6 | 3.6 min | 2,903 |
| do_work | 151.9 | 1.3 min | 7,038 |
| learn_true_image | 88.7 | 20.5 min | 260 |
| settle_ready | 79.6 | 13 s | 21,926 |
| build_context | 69.0 | 35 s | 7,127 |
| practice_centering | 68.8 | 1.9 min | 2,183 |
| assemble_webs | 51.6 | 45.5 min | 68 |
| index_tree | 39.0 | 2.9 min | 796 |
| train_pairs | 31.0 | 23.9 min | 78 |

- refine_datasets and refine_terms are 31% of all measured time. refine_datasets has a measured gain (0.097 a turn). refine_terms has no gain on record at all, so nothing says whether its 175 hours bought anything. First thing to measure.
- settle_ready is 80 hours of 13-second turns (21,926 of them). A step that small run that often is worth making cheaper: 1 second off is 6 hours back.
- build_context: 69 hours, mean 35 s, worst 669 s. It is run before work 7,127 times. Worth finding what the slow ones were building.
- assemble_webs takes 45 minutes a turn, up to 2 hours. That is one big chunk; "smooth" says nothing is done in chunks. It should hand back between webs.

## 2. Steps that cost time and show no gain

| Step | Hours in all | Gain on record |
|---|---|---|
| practice_centering | 68.8 | 0 over 3 looks |
| try_eye_on_tasks | 24.1 | 0 over 1 look |
| train_chat | 16.6 | 0 over 3 looks |
| search_components_for_grown_concepts | 5.5 | 0 over 2 looks; 37 min a turn |
| make_asked_image | 6.0 | 0.03 a turn; the lowest rate of all |

- Either these do not help, or their gain is not being read. Both are worth knowing. Andrew, 2026-11-08: "training should always fall to what is best."
- Only 14 of 46 side steps have any gain on record. The turn-taking cannot weigh the other 32. Each step should say what it moved.
- The paired judge from build 1488 fits here: read a step's gain job by job against the same jobs before it ran, so a small real gain is told from noise.

## 3. Memory

| Step | Measured need |
|---|---|
| practice_centering | 6.9 GB |
| train_pairs | 3.6 GB |
| feed_concept_datasets (inside the runner) | 2.6 GB |
| train_eye_blender | 2.2 GB |
| learn_true_image | 1.7 GB |

- practice_centering needs nearly half the machine for a step with no gain on record. Find what it holds.
- feed_concept_datasets and do_work grow the runner itself (2.6 GB and 0.9 GB). Tonight the runner sat at 3.7 GB after a capability trial loaded Eye pairs inside it. The rule that moves a step to a child after it is seen growing is in (1482); check it is doing so for these.
- The model house kept 5.9 GB after a failed picture-model load, with no model on its books. Build 1487 gives room back for models it knows of; this leftover needs one more rule: a house holding nothing on its books, on a machine short of room, ends itself so a clean one starts.
- A second "web" process held 4.4 GB. Not yet looked into.

## 4. Speed

- Restoring a pop network builds a whole fresh network (random starting weights for every layer) and then writes the saved weights over them. The stuck-stack record caught the runner inside that random fill while loading pairs. With about 1,500 pairs, skipping the fill on restore would make every load faster. This does not change the network; it only skips work that is thrown away. It touches the pop net's code, so it waits for Andrew's word.
- The start check takes 5 minutes and one of its tests needs 3.6 GB and six processors. Its own note calls it "fast, CPU-safe". That one Eye chat test could move to the full check, or run on a smaller Eye.

## 5. Tests that are red and stay red

Seen failing on the PC before and after tonight's changes:
- warp2/train/tests/test_weigher.py (two tests; it also takes minutes).
- warp2/train/tests/test_train.py::test_model_graduation_promotes_to_roster_and_fleet.
- warp2/house/tests/...::test_a_house_that_cannot_start_says_why (fails whenever a real house is running).
- test_model_customizer.py and test_app.py end early; test_relations' cascades test.
A test that is always red hides the next real failure beside it. Each should be fixed or removed with its reason.

## 6. What tonight showed about how installs are done

- Two installs in a row were put back by the machine's state, not by the code. Builds 1489 and 1490 change the limits to stillness and a set amount of compute.
- Installs run one after another by hand. A small queue in the command lane (run this after that one says DONE) would remove the waiting.
- I told Andrew the runner was stuck on pull_pictures. That was wrong: pull_pictures is a 0.01 s look that stamps every pass. The runner was working inside a capability trial. The window should name the step that is running, not the last one stamped.

## Order I would take them in

1. Measure refine_terms' gain, and make every step report one (items 1 and 2).
2. The house ends itself when it holds leftover memory (item 3).
3. Find what practice_centering holds (items 2 and 3).
4. assemble_webs hands back between webs (item 1).
5. Red tests fixed or removed (item 5).
6. Pop net restore without the random fill - after Andrew's word (item 4).

## Added 23:55 - more from tonight

7. The start check holds the graphics card alone for its whole five minutes, though most of its 124 tests never use the card. Five installs in a row kept every warp step waiting from about 22:02. It should hold the card only for the tests that use it.
8. The warp does not say what it is waiting for. For half an hour the runner made slow passes of cheap looks only; nothing on screen said "waiting for the card".
9. The house's picture model may never have drawn on the PC: its one real load failed with a graphics-memory error, and house_draw has run twice at 0.01 s each. Not confirmed either way. One real picture should be asked for and checked.
10. The window froze with its memory pushed out to disk (15 MB held of 857 MB), not because it was busy.
11. Tests build fresh Eyes constantly; building new pop networks took 36% of one Eye lesson. The birth change (with its side-by-side learning check) should shorten the start check too.
12. The seed lags the tree: built 21:54, three builds since. It should rebuild when an install finishes.
