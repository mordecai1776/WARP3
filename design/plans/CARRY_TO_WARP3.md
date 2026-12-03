# Pathway: WARP3/design/plans/CARRY_TO_WARP3.md
# What WARP3 is, what was moved, what was left behind, and every designed-but-unbuilt part still to do

Written by Claude, 2026-11-21. Kept current: a line moves to DONE with its BUILD_LOG number.

## 1. Andrew's choices (2026-11-21)

15:01: "we are moving on to version 3 of the warp and need to get everything from the previous version in the new one and that includes things in the kg but not implemented"
15:23: "no we need to move things into warp3 to clean out the version"

Asked, he chose:
- Base: **WARP2 itself**. Things are MOVED into WARP3, not copied; what is not moved is the mess left behind in WARP2. Good new pieces from the other builder's draft are taken after.
- What WARP3 must bring, all four:
  1. **Run fully from the dehydrated KG** - everything reads, runs and saves from the compressed tag/function form. No SQLite, no zip, no plain files beside it.
  2. **State off OneDrive** - runtime state on the local disk.
  3. **Build every unbuilt design** - every design of his in the KG or notes that was never built gets built.
  4. **Clean slate on the mess** - WARP2's dead paths, duplicate stores and old parts are left behind.

## 2. Done on 2026-11-21

- WARP2 checked idle first: nothing had written to its store, journals, mine or commands since 2026-11-21 ~03:28 UTC; status last written 11-20 20:51.
- The other builder's WARP3 (54 builds, 133 files, ~18,000 lines) moved whole to `APEX/WARP3_builder_draft_2026_11_20`. Nothing deleted.
- Which code is used was measured (static imports plus module names in strings, from every entry point the bats and run.py start): of 1,005 non-test modules, 951 are reached. The rest are package `tests/__init__` files and hand tools. So the code is nearly all in use; the mess is in state, archive and data.
- MOVED from WARP2 to WARP3: `warp2/` (all code and tests), `design/` (incl. his design-words start-gate tests), `docs/` (BUILD_LOG etc.), `projects/` (all but data), `.git` (local history, no remote), `.gitignore`, conftest.py, run_tests.py, pyproject.toml, requirements-gui.txt, models.json, setup.ps1, README.md, RUN_TESTS.bat, CHECK_FIXES.bat, GET_PICTURE_MODEL.bat, GET_PICTURE_READER.bat.
- Launcher bats moved to `WARP3/_not_ready_bats/` (WARP2.bat, ALL_STOP, RESTART_GUI, OPEN_WINDOW, INSTALL_RESTART_WATCHER, FREE_STUCK_WATCHER). They come back once the state home is set and every shared path is split: they still use `%LOCALAPPDATA%\WARP2`, and run today they would start a warp with an empty state folder on OneDrive.
- LEFT BEHIND in WARP2 (the mess to clear next): `state/`, `archive/`, `projects/data/` (CIFAR-10, ~340 MB - a dataset belongs in the KG), `_to_delete/`, `__pycache__`, `.pytest_cache`, and `left_behind/` holding `fold_in.py` and its test (the rejected xz keeper; kept only because the xz-kept files in `state/corpus/kinds/folded_in` need it to be given back).
- The "WARP2 Restart Watcher" logon task still points at the WARP2 folder. With no code there it will start nothing. It is replaced when the WARP3 launcher comes back.


### Update 2026-11-21 15:30-16:30 (Andrew 15:30: "warp 3 is already in the apex folder" - the state home is WARP3/state, no separate folder)

- Package renamed `warp2` -> `warp3` in 2,289 code files (.py .pyw .bat .ps1 .toml and the project cards). Kept as written: lines quoting Andrew, `C:\WARP2_deep_storage` (a real folder), docs, notes, run results and the build log (history). Folders renamed: `warp3/`, `projects/warp3_checks/`, `WARP3.bat`. Old bytecode caches removed.
- Shared paths are split by the rename: stop switch, locks and bytecode cache now in `%LOCALAPPDATA%\WARP3` (B1 done).
- Import check: of 962 modules, 911 load here; the other 51 need only PySide6, qfluentwidgets, pyqtgraph, tkinter or torch, which are on Andrew's PC and not in Claude's shell. No failures from the rename.
- State: 64 of WARP2's state folders MOVED to `WARP3/state` (B2 done). Left behind in `WARP2/state`: the three empty store files (store.db, store.sqlite3, facts.db - the dead paths, B3 done), scratch, archive, diagnostics dumps, reports, window.html, test_timing.png, locks. The xz-kept `corpus/kinds/folded_in` went to `WARP2/left_behind/state_corpus_kinds/` with fold_in.py.
- 3,371 settings and sidecar files in state (curated_media, games, datasets, images, evaluations, control, corpus, models, chat_learning, capability) had `APEX\WARP2\` in a file path; changed to `APEX\WARP3\`. History records were not changed (asked, inbox, journals, lanes, receipts, store, facts, evidence, activity, talking.jsonl, chat_learning/dehydrated.jsonl): they keep the path as it was when written.
- Launcher bats are back in WARP3. The old "WARP2 Restart Watcher" logon task still points at the WARP2 folder and will start nothing; INSTALL_RESTART_WATCHER.bat in WARP3 sets the WARP3 one.
- Still in WARP3/state and still to be changed to the dehydrated form (A1): view.sqlite3, events.sqlite3, the webs and house SQLite files, and every zip-kept file (A2).


### Correction 2026-11-21 16:00-16:30 - the package keeps its name `warp2`

- Renaming the package `warp2` -> `warp3` broke the link to the KG. The KG's corpus parts start with the format mark `WARP2 CORPUS PART 1` (and `WARP2 CORPUS COLUMNS 1`), the KG names its own subjects `warp2:root`, `warp2:karma`, `warp2:lens`, `warp2:door`, and millions of facts record code paths as `warp2/...`. Found when the code could no longer open the corpus.
- So the lowercase rename was undone in 1,785 files: the package is `warp2` again, inside the WARP3 folder. Kept as WARP3: the folder, `%LOCALAPPDATA%\WARP3` (stop switch, locks, cache), window titles, log lines, settings names, the headers' `WARP3/` pathway.
- Put back to WARP2 because they are written into files or read back from saved output: the two corpus format marks, and the answer marks between processes (`WARP2_ANSWER=`, `WARP2_TESTED=`, `WARP2_CHECK=`, `WARP2_TRAIN=`, `WARP2_SKILL_RESULT`, `WARP2_MEASURE=`, `WARP2_GAMES=`). No hash or signature takes "WARP3" as input.
- Checked after: the corpus opens again (616 files of deep_storage_warp2_archive already held).

### The KG left behind, being brought in (Andrew 16:02: "get it in there then")

- The xz packs (5.2 GB; 5,083 files, 25.35 GB given back - 23.93 GB from warp2_archive) are at `WARP2/left_behind/state/corpus/kinds/folded_in`.
- `WARP2/left_behind/bring_in_left_behind.py` gives each file back from the packs (each piece checked by sha256) into `%LOCALAPPDATA%\WARP3\bring_in` and hands it to the warp's own text keeper (`warp2.corpus.convert.outside.bring_in`), which dehydrates it into WARP3's corpus, proves it from the corpus, names it in the KG and removes the work copy. The original deep-storage path is told to the KG as came_from. Already held: skipped. Non-text (.pt .zip .png ...): left in the packs for the non-text keeper. Every file settled goes to `WARP2/left_behind/bring_in_done.jsonl`; a run that ends is taken up again where it was.
- Tested from Claude's shell: Old_packets (2 zips, left for the non-text keeper) and gdrive_cleanup (106 files in the KG and proved; 16 tiny files the keeper would not keep because its form was not smaller; 192 pictures left for the non-text keeper).
- Queued as WARP3 command `bi_1620_1121` (while_working). It runs once WARP3's watcher is up. At the measured 0.20 MB a second, about a day and a half.
- After it: the 16 tiny files (store small things with related things, 11-19 23:31); the non-text files through a keeper without zip (A2); then the packs go; then `C:\WARP2_deep_storage\warp2_archive` (the same files) is checked by sha256 against the KG and removed.


### The warp's own compression everywhere (Andrew 2026-11-21 17:09: "it should use its own compression system")

Measured: the pieces book keeps at ~6 KB/s and reads back at ~0.04 MB/s (zlib reads 674 MB/s). Profile of one read (150 KB): 8.5 s, all in the per-field walk - Python dicts keyed by tuples (Guess.seen, State.cnt, Setting.last), the bit-by-bit range coder (coder.Reader), each way's offer (reader.one_offer) - about 2.4 million lookups. Reading is as slow as keeping: the same model runs on both sides.

Plan, in order:
1. The pieces book's walk compiled (numba: Python number code compiled to machine code; added to setup.ps1 / requirements). The same model, bit for bit: every kept form already on disk (state/store/pieces_book, the corpus keeper's way 6-10 forms) must read back the same. Proved by keeping with one side and reading with the other on many files, both ways round. The plain Python stays as the reader where numba is not installed (same bits, only slower) - two honest shapes, not a fallback.
2. Several forms for the same data at different unfold speeds (Andrew 2026-11-15 13:19: "the book keeps several functions for the same data at different unfold speeds, to get the best of speed and compression"): what is read often (the Eye's tensor books, model weights) is held in the fastest-to-unfold form the warp's own system has, and the deep form is kept beside it and worked on over time.
3. Then the Eye's tensor books (held_small/forms.py Lanes and Picture forms) moved off zlib/xz onto it, with new form numbers; old forms read back.
4. Then every other zip user that keeps something (not readers of outside formats).


### Everything left outside, brought in (Andrew 2026-11-21 17:45: "Well then get the rest in there then")

One job, `WARP2/left_behind/bring_in_rest.py`, queued as WARP3 command `br_1750_1121` (it replaces `bi_1620_1121`, now in commands/drop): first the xz packs (bring_in_left_behind), then WARP2's archive, state/archive, diagnostics, scratch, reports, projects/data (CIFAR-10), and every folder of C:\WARP2_deep_storage but warp1_archive. Text through the text keeper; every file still there through the keeper of what is not text (the warp's own compression inside; a file no way keeps smaller is kept as it is under way 6), smallest first, each given seconds from the pace this run measured. Every file given back and checked byte for byte before the KG is told where it came from and the original removed. Left for last, on its own: C:\WARP2_deep_storage\warp1_archive (the vault packs - the only copy of THE_LOOM - and the 78 GB cold model). It runs once WARP3's watcher is up (INSTALL_RESTART_WATCHER.bat). Not tested end to end from Claude's shell: the live warp holds the store, and a second writer over OneDrive must not happen.

## 3. The other builder's draft, judged against his rules

Its log said "43/43 WARP2 systems ported". By size it holds about 10% of WARP2. It also breaks standing rules:
- KG and tensor book kept in SQLite (11-15: "not a SQLite copy", unnegotiable).
- zlib / lzma / zstd in 7 files (11-19: no zip anywhere, use the warp's own compression).
- A daemon (rule: no daemons outside the one guarded pathway).
- Set numbers: timeouts, MAX_CHARS, MAX_PHRASES, quantum seconds (10-26: no set numbers; 11-05: no hard cap anywhere).
- Its architecture says nanny models keep full forms and only storage and the Eye use dehydrated tags (11-12: every internal model stored and working from the dehydrated tag form).
- No design-words start-gate tests.

To look at and take only if they fit the rules and measure better than what WARP2 has: Hybrid Logical Clock fact ordering; content-addressed envelope; range-based set sync (RBSR) for machine-to-machine sharing; its rANS coder (an own coder, could sit inside the warp's own compression); nexus standing levels; and the WARP1 pieces it says WARP2 never had (cascade energy/guard/lineage, single-function AST patcher, design-truth tracker). Each is checked against WARP2's own version first.

## 4. The carry list - designed but not built, or open

Status words: **OPEN** = a WARP2 doc says it is not done. **UNCHECKED** = his directive is on record but not yet checked in the code. **PARTLY** = some is built.
Sources: design/ANDREW_DESIGN.md (72 sections), design/plans/*, PERFECTIONS.md, Claude's work notes 2026-11-20, his recorded directives. Still to add: a pass over the KG's own fact lane for unbuilt intents (seed_intent_* and the rest).

### A. Running from the dehydrated KG (change 1)
- A1 OPEN - The warp runs on the compressed KG, not a SQLite copy (11-15). WARP2 state still holds facts.db, store.db, store.sqlite3, view.sqlite3, events.sqlite3.
- A2 OPEN - Zip still used by: the non-text keeper (xz), evidence (zlib), packed/gzip users, the vault reader/capture, the Eye's small forms, the seed and publisher zips. The seed needs a plain opener file instead of a zip (11-19).
- A3 OPEN - Pieces book was worse than xz on every file measured (32-44% vs 22-32%, 11-20). The warp's own compressor must never give back a file bigger than it was given; small files are stored with related things (11-19 23:31).
- A4 OPEN - Nothing saved uses the vault yet. The keeper needs bigger pieces (several fields joined) against the vault and parts of its numbers, after alterations and shifts (11-20 14:22/14:25); the parts list kept on disk and built a little at a time.
- A5 OPEN - Generation by creation (data filled into the boxes in patterns, over all permutations, 11-20 14:56): finish the measure, then more kinds (absolute hold, row number, two-row memory, longer patterns, joined digits), then into the warp if it pays.
- A6 OPEN - Pictures: 2,296 not dehydrated; dataset facts 19 of 129. Images dehydrated into the KG (11-20 02:35).
- A7 OPEN - Deep storage `C:\WARP2_deep_storage` still there: finish warp2_archive, the 78 GB cold model, the vault packs last (the only copy of THE_LOOM and BEHEMOTH_EYE), then remove the folder (11-19 21:04).
- A8 OPEN - Files kept with xz by fold_in.py redone through the warp's own system; fold_in.py then gone.
- A9 UNCHECKED - Compression by function over every file, code included; several functions per piece at different unfold speeds; closest function plus difference (11-15).
- A10 UNCHECKED - A segment that only builds web tags to compress the KG further, and a system that looks for better web tag designs (11-10).
- A11 UNCHECKED - The alteration-log tag on every file touch; specialty tags that carry a mechanism (time, connection, user intention), new ones limited until proven (11-10).
- A12 UNCHECKED - The connection web over the KG dehydrated like the KG and working with it (11-14).
- A13 UNCHECKED - Every internal model stored and run from the dehydrated tag form; training input from tags, not files or pixels (11-12, 11-13).
- A14 PARTLY - Raw binary data (images, datasets) kept in the same tag form; storage never deletes (10-30).
- A15 UNCHECKED - Whole research papers kept, linked, tagged, dehydrated then compressed; reliability from every model that touches them, with a reason on the tag (11-19).
- A16 OPEN - Library tab leftovers: open a kept file in full; "Everything by name" 10 s; opening one thing 3 s.
- A17 UNCHECKED - The logical overview's L2 groups and L3 expressions (early BUILD_LOG: only the point layer existed).
- A18 FUTURE - Everything the warp and Andrew do working from one opened compressed file (11-19, note for later).

### B. State off OneDrive (change 2)
- B1 Split every shared path from WARP2: `%LOCALAPPDATA%\WARP2` (stop switch, pycache, locks), the restart watcher task, command lane, store home.
- B2 State home on the local disk; the KG brought over from WARP2/state in dehydrated form only.
- B3 The three dead state paths that look like the store are not carried.

### C. The Eye
- C1 OPEN - The speaker is one word at a time. His design: the whole reply in one pass, one block with the previous conversation part, like a diffusion model, its own trained action pair; test both diffusion ways (11-10). Previous part: not built (CHAT_AS_PICTURE).
- C2 UNCHECKED - A concept pair for each word and concept; any token without a pair gets a synthetic pair; a conversation needs hundreds of concepts (11-10 17:58-18:10).
- C3 OPEN - Every processor (depth, words, sound, video) breaks things into parts the way the picture set does.
- C4 OPEN - Small parts taught at the layer they read best at.
- C5 OPEN - Set numbers and thresholds in the Eye still to replace with measured sources (PERFECTIONS 3b list: concept score > 0.25, reactive_policy and organic_scale numbers, edge_bend, plumb_line, unexplained, reality sure >= 0.75, painter groups < 10, taxonomy, tree, close steps < 100, right_after >= 0.999, MOST_LOOKS, MOST_PIXELS, HOLD_EVERY, TRIES_PER_ROUND, PICTURES_PER_SUBCONCEPT, SUBCONCEPTS_PER_ROUND, FIRST_TRY, PICTURE_SIDE, ASK_SECONDS, fire_point, activation_point, 500 batches per epoch).
- C6 OPEN - 185 "isinstance(...) else" shape fallbacks and 144 bare excepts in the Eye and side steps, to be read one by one.
- C7 OPEN - Children save JSON files whole and wipe each other (parts.json, used_by_master.json, components.json, pending.pt, replay.pt).
- C8 OPEN - The universal input system as he intended it: 8 images off the flower pattern, angles of 3 then 5, one central reference frame; the open mechanics measured as choices (11-07).
- C9 UNCHECKED - Promotion of a node with a period of change (11-07).
- C10 UNCHECKED - An adapter/node type that focuses on finer detail (10-26); edge network first, trained as a concept layer (later).
- C11 OPEN - Why-behind probes so the Eye learns at the standard rate; an improvement record for the Eye; why its steps stopped on 11-20.
- C12 OPEN - Video: first lesson, UCF101, Wan 2.2 clips; the image shelf (stand-in, synthetic pictures, depth soft labels); detector models for images and video (11-10).
- C13 OPEN - Two old failing tests: the Eye says answers word by word; tensegrity test times out past 25 min.
- C14 UNCHECKED - Tensegrity training used everywhere (11-08).
- C15 PARTLY - Heads for every modality on one concept layer (sound begun, 10-29).
- C16 UNCHECKED - Base taxonomy of everything visual; depth map as its own concept (10-25).

### D. The loop and running
- D1 OPEN - No upkeep phase; the looking/dehydrating/tagging work should run from it (11-20 03:03).
- D2 OPEN - assemble_webs held the side lane 3.4 hours; every step done in small parts over time (11-20 14:22).
- D3 OPEN - Start-gate triage strips too much; never remove a file another imports.
- D4 OPEN - A discipline test fails on the live tree (rule and file not found yet).
- D5 UNCHECKED - RAM adapts to the machine, memory in the moment, always room left for a game (11-08, 11-12).
- D6 UNCHECKED - Internal models only (no Ollama); a model house like Ollama/ComfyUI inside the warp; LoRAs trained to run from tags; SD 1.5 (11-09).
- D7 UNCHECKED - Games make and play games; code looks for new kinds of code (11-08).
- D8 OPEN - Sweep for set numbers and caps across the whole tree, not only the Eye (10-26, 11-05).

### E. Seed, publishing, sharing
- E1 OPEN - The seed has never been started from an empty folder on a second machine.
- E2 OPEN - Seed hardware fit calls an S21 Ultra a nexus; the seed card carries his share folder path.
- E3 OPEN - Public page: code only inside a zip; nothing shows what it does; no guide to the graph or to recreating the work.
- E4 OPEN - Publishing as the warp's own step, with the safety check before every send; each seed as a Release.
- E5 OPEN - Signed notes in the published graph kept safe from line-ending changes.
- E6 NOT BUILT - Sharing between separate families that never tied to each other (his "biggest part").
- E7 UNCHECKED - Seed for three kinds of person (11-09); one executable plus one directive file (11-10).
- E8 UNCHECKED - Phone golem: own KG joined to the greater one, proactive, conversation portal, on his S21 Ultra (11-10).
- E9 UNCHECKED - Connected private networks per user, with safeguards; family split by trust, set by the user's intention (11-10).
- E10 UNCHECKED - Internal and external coins between nexus families (11-04).

### F. The window
- F1 PARTLY - Lean but with full information and a good look (11-14); visuals update the old instead of redrawing (11-08).

## 5. Order of work

1. Set the state home on the local disk and split every shared path (B1, B2): `%LOCALAPPDATA%\WARP2` -> WARP3, stop switch, locks, pycache, restart watcher.
2. Rename the package `warp2` -> `warp3`, checked by hand, not a blind replace (some strings point at WARP2/state or the vault on purpose).
3. Move what is live out of WARP2/state into the WARP3 state home, in dehydrated form only: the KG, the Eye and models, the vault's mine. The SQLite copies, xz-kept files, dead paths and old dumps stay behind (A1, A2, B3).
4. The bats come back; his design-words tests are the start gate.
5. Clear what was left in WARP2: anything still holding knowledge goes into the KG through the warp's own system; then the leftovers go.
6. Then the carry list, one item at a time, each finished before the next. UNCHECKED items are checked in the code first and marked.
7. Draft pieces (section 3) judged and taken where they fit.
