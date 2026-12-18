# `warp2/vault`

22 files of code (3,032 lines), 9 test files (1,381 lines). Made by `bench/code_map.py` from each file's own header.

> The mine's store in the vault: every paying number with the place that makes it, added to at every touch.

## Code

### `warp2/vault/__init__.py` (16 lines)

The vault reader. Opens the compressed store WARP captured whole source trees into, and never writes to it.

- **Used by:** the test suite; anything that needs to read what WARP archived.
- **Uses:** nothing at import time, by design.
- **User intention:** Everything outside WARP was to be stored compressed and reversible inside it, and then the originals removed. That happened: THE_LOOM's 640,860 files and 126 GB live only here now. So this package reads and verifies, and has no way to write at all.

### `warp2/vault/capture.py` (317 lines)

The vault's write side: capture a tree into content-addressed packs the read-only reader can already read, and say later what has drifted since.

- **Used by:** warp2/run.py (`vault capture` / `vault drift`).
- **Uses:** warp2/vault/reader.py (the SAME format constants — see below), warp2/util.py; stdlib hashlib, json, os, sqlite3, struct, zlib.
- **User intention:** Whole trees archived, verified and restorable. WARP's write side WORKED — on 2026-07-17 it captured 691,585 entries across two roots, 90.0 GB of object bytes stored as 24.7 GB (3.6:1), 645,951 distinct objects after content addressing saved 45,634, with ZERO errors, in one afternoon. AND IT RAN ONCE. WARP continued for five more weeks and nothing was ever re-captured, and nothing ever asked whether the source had drifted from what the vault holds.

### `warp2/vault/check.py` (170 lines)

The runnable deep verify. Keeps its place between runs, so the check can be finished in one long sitting or in a hundred short ones, and writes a receipt saying exactly what was established.

- **Used by:** a person, from a shell: python -m warp2.vault.check <vault-dir> [--seconds N] [--restart]
- **Uses:** warp2/vault/reader.py, warp2/vault/verify.py, warp2/record/stop.py (for where the cursor lives), warp2/util.py.
- **User intention:** The vault holds the only copy of THE_LOOM. WARP listed a deep verify receipt as never having been produced. A verification nobody can run is the same as one nobody has run, so this is a command with one argument. Where the cursor lives: with the other volatile runtime state, NEVER in the vault. A check that writes into the thing it is checking is not a check.

### `warp2/vault/legacy_ledger.py` (170 lines)

Fast O(1) seek-based hash -> byte-offset indexer over the legacy append-only dehydrated ledger (state/archive/dehydrated_ledger.jsonl). Enables instant rehydration without scanning gigabytes. (Its per-category record cache was archived 2026-09-18 — archive/2026-09-18_wiring_sweep/.)

- **Used by:** warp2/run.py (legacy commands), warp2/vault/reader.py, tests.
- **Uses:** (stdlib only) sqlite3, json, pathlib.
- **User intention:** "Dehydrate, never delete — which means the permanent archive only ever grows, so every read against it must be O(1) in the size of the history."

### `warp2/vault/manifest.py` (238 lines)

Reads the manifest WARP wrote when it captured a tree, and compares it against the index the vault is served from. Two records of the same capture, written at the same moment by different code paths.

- **Used by:** warp2/vault/check.py (the third stage of the deep check).
- **Uses:** warp2/vault/reader.py (the index it is compared against); stdlib hashlib, json, zlib.
- **User intention:** The object walk proves that what is stored is intact, and the reference walk proves that every file points at something that exists. Neither notices if the INDEX ITSELF has drifted — an entry silently changed or lost since capture would make both walks agree on the wrong answer. The manifest is the independent witness, written once at capture and never touched since, and its digest is recorded in the roots table.

### `warp2/vault/mined/__init__.py` (23 lines)

THE MINE'S STORE, IN THE VAULT (state/vault/mined). Every number the mine makes that takes more room than the place that makes it is kept here with that place, and stays. It only grows: each time the warp saves a thing or brings one back, the mine is carried a little further and what it finds is added (touch.py, dig.py). The pieces book reads it when it keeps a file: a field that is one of these numbers is kept as its place (warp2/pieces_book/vault_way.py). A reader needs none of it - a place makes its number again by the mine's own rule (rule.py).

- **Used by:** warp2/pieces_book/{vault_way,warp_turn}.py; warp2/corpus/convert/state_text.py; warp2/corpus/kinds/keep.py; tests/.
- **Uses:** nothing at import time.
- **User intention:** "It should be using the vault as storage for the mine and each time something is saved or brought back it should be adding a bit more to the vault. That was the entire reason for the vault." (03:11): "constantly be trying to improve the vault by mining every time it touches anything". BUILD_LOG 0345v.

### `warp2/vault/mined/depth.py` (76 lines)

HOW DEEP THE MINE GOES: TWICE THE LENGTH OF THE LONGEST FILE. The longest file in the warp is found and its length, written as one number, counted in digits; the limit is twice that. A starter (its three boxes together) is never longer than the limit, and a run is carried on only while all the digits it has made are no more than the limit (`rows_from_to` says which rows a pass keeps: the first pass as many rows as a field has bits, each pass after it twice as many; a pass whose first row could not be inside the limit is not allowed). The limit is kept in the vault (depth.json) with the file it came from; it is measured when there is none kept, and again each time the mining meets a group it does not allow (the longest file may have changed by then).

- **Used by:** warp2/vault/mined/dig.py; tests/.
- **Uses:** warp2/number_mine/biggest.py (biggest_file, digits_of); warp2/pieces_book/cut.py (TOP); warp2/record/kept_file.py; (stdlib) math, pathlib.
- **User intention:** "We should have a limit on how deep things mine and focus on new permutations. The limit should be 2 times the length of the longest file." BUILD_LOG 0445x.

### `warp2/vault/mined/dig.py` (177 lines)

THE MINE CARRIED A LITTLE FURTHER. From where the mining has got (frontier.py), starters are run by the mine's own rule for the seconds given; every number a row makes that takes more room than its place is a point, and the points are put in the vault (points.py) with how far the mining now is. One digger at a time: a second one finds the lock held and says so. The points on disk are never let take more room than the disk has free beside them: when they would, the dig stops and says there is no room. A dig always moves on one starter at least, so the mining moves on however little time it is given. It says how long it took in all, how much of that was running starters, and what it took whatever its length (taking the lock, reading where the mining is, writing that down).

- **Used by:** warp2/vault/mined/touch.py; tests/.
- **Uses:** warp2/vault/mined/{depth,frontier,points,rule}.py; warp2/record/locks.py (Lock, Held); numpy; (stdlib) itertools, shutil, time.
- **User intention:** "have it mine a little each run and a little each time it saves something". (2026-11-17 20:09): the mine maps every starter to the numbers it can make. BUILD_LOG 0345v.

### `warp2/vault/mined/frontier.py` (106 lines)

HOW FAR THE MINING HAS GOT. One small file in the vault (frontier.json) says the next starter to run: the seed size, the combination of settings and the starter. Every starter of a seed size is run under one combination, then the next combination; when every combination is done the mining goes deeper. 0445x - the combinations are every permutation of the rule (permutations.py), so the mining spends its time on new permutations before it goes deeper. Deeper is two things, taken a level at a time: a seed size one digit bigger, and a pass that carries each run twice as many rows as the pass before (a pass keeps only the rows past the one before it). Level n is every seed size d with pass n - (d - 1): the smallest seeds get the deepest pass first. How deep the mining may go at all is depth.py's to say (dig.py asks it and passes over a group that is past the limit with `next_group`).

- **Used by:** warp2/vault/mined/dig.py; tests/.
- **Uses:** warp2/vault/mined/{rule,permutations}.py (starters, COUNT); warp2/record/kept_file.py.
- **User intention:** "one combination of settings at a time out to a point of starter size and then move onto the next combination of settings." (2026-11-20 04:35): "a limit on how deep things mine and focus on new permutations". BUILD_LOG 0345v, 0445x.

### `warp2/vault/mined/home.py` (25 lines)

WHERE THE MINE'S STORE IS: the folder `mined` inside the state's vault folder (state/vault, the same folder `python -m warp2.run vault` keeps its packs in). One definition, so every part looks in the same place.

- **Used by:** warp2/vault/mined/touch.py; warp2/pieces_book/warp_turn.py; tests/.
- **Uses:** (stdlib) pathlib.
- **User intention:** "It should be using the vault as storage for the mine". BUILD_LOG 0345v.

### `warp2/vault/mined/permutations.py` (59 lines)

EVERY PERMUTATION OF THE BOX RULE, BY NUMBER. The mine's first combinations keep their numbers (a place already kept reads as it did). After them comes every rule of the same kind: each of the three new boxes is made from the three boxes of the row before and the row number, each of the four added, taken away or left out; and the boxes are held with their signs or as absolute values. A permutation's number says all of that (two ways of holding, then three choices for each of the twelve parts), so nothing is listed anywhere - `named` makes the rule from the number. Rules that come to the same thing make the same numbers, and the vault keeps only the cheapest place of a number.

- **Used by:** warp2/vault/mined/{rule,frontier}.py; tests/.
- **Uses:** warp2/number_mine/settings.py (COUNT, named - the first combinations, kept as they are).
- **User intention:** "We should have a limit on how deep things mine and focus on new permutations." (2026-11-17 22:42): the permutations that can be inside the rules of all kinds. BUILD_LOG 0445x.

### `warp2/vault/mined/points.py` (365 lines)

THE POINTS THE MINE HAS FOUND, ON DISK IN THE VAULT. A point is a number and the place that makes it. They are kept in parts: for each part one file of the numbers in rising order (numbers-NNNNNN.npy) and one of their places in the same order (places-NNNNNN.npy), both plain arrays - nothing is packed, so a number is found by halving the open file and only the few pages looked at are read. `add` writes a new part (a number made at more than one place keeps its cheapest) and then settles the parts: while the newest holds at least half as many points as the one before it, and both fit the memory free now, the two are made one - so the parts stay few however long the store grows. `find` gives the places of the numbers asked for, the cheapest when several parts have one. Nothing is ever taken out.

- **Used by:** warp2/vault/mined/{dig,touch}.py; warp2/pieces_book/vault_way.py; tests/.
- **Uses:** warp2/vault/mined/small.py (a part kept small); warp2/corpus/convert/memory.py (free_bytes); numpy; (stdlib) functools, os, pathlib.
- **User intention:** the mine keeps every point it finds; when a needed piece meets a mined point it becomes a special case in the book. (2026-11-20 03:35): "It should be using the vault as storage for the mine". BUILD_LOG 0345v.

### `warp2/vault/mined/reads.py` (98 lines)

EVERY WAY A NUMBER IS READ FROM THE BOXES. A read has a number of its own; the first three are the three boxes as they are (a place kept before reads as it did). After them, from one row: one box less another (both ways round), two boxes added, all three added, the digits of two boxes joined (both ways round), the digits of all three joined (every order). Then the same between a row and the row after it: a box of this row and a box of the next added, one less the other (both ways round), their digits joined. `of` gives the read's number for a row (and the row after, when there is one), or None when that read gives nothing there (a join of a box below nought, a read that needs the next row at a run's last row). The list is built from the kinds, so adding a kind is one more line in KINDS.

- **Used by:** warp2/vault/mined/rule.py; tests/.
- **Uses:** (stdlib) itertools.
- **User intention:** "The permutations should include all ways you can combine different options together in different ways and checked against all possible patterns they can be implemented." (2026-11-17 20:09): the numbers given by the other ways of reading the boxes are parts of the map. BUILD_LOG 0600z.

### `warp2/vault/mined/rule.py` (110 lines)

A PLACE IN THE MINE AND THE NUMBER IT MAKES. A place is five whole numbers: the combination of settings, how many digits each starter box has, the starter (its three boxes read as one number), the row and which of the row's three boxes. `rows` runs a starter by the mine's own rule while every box still fits a field and until a row comes back or all is nought (the mine's crash points); `made` gives the number at a place. Nothing is looked up, so reading a kept file needs no store. A starter whose boxes all fit a smaller seed size was run at that size and is not a starter of this one (`done_smaller`). 0445x - the combination of settings is any permutation of the rule (permutations.py); the mine's first combinations keep their numbers.

- **Used by:** warp2/vault/mined/{dig,frontier,points}.py; warp2/pieces_book/{vault_way,named}.py; tests/.
- **Uses:** warp2/vault/mined/{permutations,reads}.py; warp2/pieces_book/cut.py (TOP).
- **User intention:** "it should be saving starters it is finding with the number it makes ... That is the main reason for its existence." (06:03): "use anything from 0 to the max on the initial numbers and go through all combinations of starter numbers". BUILD_LOG 0345v.

### `warp2/vault/mined/run.py` (54 lines)

THE LONG DIG, BY HAND. The warp itself only ever runs a few rows of a run at each save and each bringing back (touch.py). This is for when a person wants the mine carried a long way at once: it digs for the seconds given, a stretch at a time, and says after each stretch how far the mining is and what the vault holds.

- **Used by:** started by hand: python -m warp2.vault.mined.run <state folder> <seconds>
- **Uses:** warp2/vault/mined/{dig,home,points}.py; (stdlib) sys, time, pathlib.
- **User intention:** "It should just run a few lines of a box each time" - so the long dig is not the warp's; it is kept as a hand tool, with progress shown as it runs (2026-11-09: "things like this need visuals as they run"). BUILD_LOG 0650c.

### `warp2/vault/mined/shifts.py` (128 lines)

THE SHIFTS DONE TO A MADE NUMBER, EACH ABLE TO BE UNDONE. A shift is a kind and how far: left as it is; its digits turned round by so many places; its digits backwards; moved up by so many bits; times a small number; taken from the next power of ten. `shifted` does one to a number (the reader's side: a whole number in, a whole number out). `undone` is the writer's side: for a whole array of wanted numbers it gives the numbers that this shift would turn into them, and which of them have one (a shift that could not have given the wanted number - a turn that would need a leading nought, an odd number moved up a bit - has none). `every` lists each kind with each distance it can have. A new kind is one more entry in KINDS.

- **Used by:** warp2/pieces_book/vault_way.py; tests/.
- **Uses:** numpy.
- **User intention:** "we need to look for all ways a number can be created to include the adjustments and shifts that can be done." (2026-11-17 05:09): all of the shifts must be reversible. BUILD_LOG 0600z.

### `warp2/vault/mined/small.py` (269 lines)

ONE PART OF THE VAULT'S POINTS, KEPT SMALL. Three files for part N. runs-N.bin IS THE RECORD: every run (permutation, seed digits, starter) that has a point in the part, once, with the rows it holds - enough to make every number of the part again by the rule. look-N.bin and blocks-N.bin are the look-up, made from the points and able to be made again from the record alone (`remake`; a part whose look-up is missing is remade when it is next wanted): the points in rising order of number in blocks (a block is about the root of the part's count), each block the steps from one number to the next, then which run, row and box of each, every number written only as long as it is; look-N.bin says how many points, the block length, each block's first number and its bytes. A number is found by halving the first numbers and reading one block.

- **Used by:** warp2/vault/mined/points.py; tests/.
- **Uses:** warp2/vault/mined/rule.py (paying - a run made again); warp2/corpus/varint.py (pack, unpack); warp2/corpus/kinds/framing.py (joined, apart); numpy; (stdlib) math, os, pathlib, time.
- **User intention:** "Look for ways to keep the vault small and still hold where numbers are in the generation". (05:45): "Let's do 5 and 2" - only the runs that pay written down as the record, and the look-up with each run written once. BUILD_LOG 0600z.

### `warp2/vault/mined/touch.py` (55 lines)

EVERY SAVE AND EVERY BRINGING BACK ADDS A LITTLE TO THE VAULT: A FEW ROWS OF A RUN. A keeper calls `touched`; the mine runs the next few rows of the starter it is at (dig.few) and puts their paying numbers in the vault. Nothing is timed and nothing waits: a save and a reading do the same small thing, so neither is slowed by more than those rows. When the mining goes on to a new permutation, a line is written in the vault's ledger (ledger.jsonl): when, where the mining now is, and the points and bytes the vault then held - how the vault has grown can be read from it.

- **Used by:** warp2/pieces_book/warp_turn.py; warp2/corpus/convert/state_text.py; warp2/corpus/kinds/keep.py; warp2/work/loop.py (quiet - a pass that closed nothing, 2026-11-21); tests/.
- **Uses:** warp2/vault/mined/{dig,home,points}.py; warp2/pieces_book/ledger.py (Ledger).
- **User intention:** "each time something is saved or brought back it should be adding a bit more to the vault". (06:19): "It should just run a few lines of a box each time". BUILD_LOG 0345v, 0650c.

### `warp2/vault/mined/yields.py` (87 lines)

WHICH PERMUTATIONS OF THE MINE PAY BEST. One small summary file in the vault (yields.json) keeps four counts per setting (permutation): how many compression hits it gave, how many bits it saved, how many paying points it mined, and how many starters were run under it. Only these compact counters are kept - never raw history. `top` ranks the settings so the mining frontier (frontier.py next_group/after) explores settings that actually improve compression first, then those with denser paying points, while still visiting every setting (when nothing is recorded yet, the order is 0, 1, 2, ... as before).

- **Used by:** warp2/vault/mined/{frontier,dig}.py; warp2/pieces_book/vault_way.py; tests/.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); (stdlib) pathlib.
- **User intention:** "The intention is to have a compression system that continualy improves by the mapping of a mathmatical space."

### `warp2/vault/reader.py` (199 lines)

Reads WARP's external vault: the roots it holds, the entries inside them, and the exact bytes of any captured file. Opens the index read-only and has no write path.

- **Used by:** warp2/vault/verify.py; anything restoring a file WARP archived.
- **Uses:** stdlib only (hashlib, json, sqlite3, struct, zlib, pathlib).
- **User intention:** "Everything outside WARP must be stored, compressed and reversible inside WARP; then the old external folders go away." They did go away. Measured 2026-08-27: THE_LOOM = 642,307 entries / 640,860 files / 126,163,132,278 bytes, and `other` = 49,278 entries / 24,071,961,371 bytes, held in 24 GB of packs with zero recorded errors. THIS IS THE ONLY COPY. That is the whole reason this file exists and the whole reason it cannot write.

### `warp2/vault/recover.py` (142 lines)

Takes the SOURCE of a captured project back out of the vault and writes it into projects/, leaving the weights, images and caches where they are.

- **Used by:** warp2/run.py (`vault recover`), which brings a packed project back into the tree so the loop can see it.
- **Uses:** warp2/vault/reader.py (the only way into the packs, read only), warp2/store/projects.py (where a project lives).
- **User intention:** "We need to get all of that in the new warp and we need the new warp to be able to work with and in those programs." WHY THEY WERE EMPTY: four projects — UHE, MiniAPEX, Holographic Input and Adaptive layers by attention — are names in the store with no code. Their folders were captured into the vault on 2026-07-17 and then deleted, and nobody took them back out. Every one of them ran: UHE has a tori sweep with epoch records, Holographic Input has seven runs with reports.

### `warp2/vault/verify.py` (148 lines)

The deep verify. Decompresses and re-hashes every stored object, and checks that every captured file's chunks are all present. Bounded by time and resumable by cursor, so a 24 GB vault can actually be finished.

- **Used by:** run by hand against the real vault; later, an automated action.
- **Uses:** warp2/vault/reader.py; stdlib time.
- **User intention:** WARP's own notes list "deep vault verify receipt" as never having been run locally. That mattered less when the vault was a backup. It captured THE_LOOM's 640,860 files and 126 GB and then the originals were deleted, so it is now the only copy — and an unverified only copy is a belief, not a backup. This is the file that turns it into a fact. Two rules it follows: It never stops at the first failure. You want the full extent of any damage, not the first symptom. It never writes to the vault.

## Tests

- `warp2/vault/mined/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/vault/mined/tests/test_a_broken_vault_lookup_is_made_again_from_its_record.py` - BUILD_LOG 3001.
- `warp2/vault/mined/tests/test_every_save_and_bringing_back_adds_to_the_vault.py` - The mine's store in the vault: a dig adds points and moves on from where the last one stopped, and every point's place makes its number again; the parts are joined and a number keeps its cheapest place; a second digger is turned away; a save and a bringing back each add to the vault and write a line in its ledger; a file with numbers the vault holds is kept by their places and read back with no vault at hand; the warp's turn of the pieces book adds to the vault.
- `warp2/vault/mined/tests/test_out_of_core_shifted_parts_joins_and_guided_frontier.py` - PROVES THE THREE CONTINUAL-IMPROVEMENT UPGRADES: 1. Out-of-core operation: VAULT_NEAR, VAULT_PART and VAULT_SHIFT_PART still compress and round-trip identically when free RAM is 0 and points.everything() returns None (no RAM wall). 2.
- `warp2/vault/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/vault/tests/test_capture.py` - Holds the write side to the only thing that matters about it: what the read-only reader gets back is byte-identical to what went in — and the vault can say what has drifted since.
- `warp2/vault/tests/test_legacy_ledger.py` - Tests seek-based offset indexing of append-only ledgers and typed archive records.
- `warp2/vault/tests/test_recovering_a_packed_project.py` - What comes back out of the vault and what stays in it, and that running a recovery twice does not undo somebody's work.
- `warp2/vault/tests/test_vault.py` - Holds the vault reader to giving back exactly what was stored, refusing loudly when it cannot, and never writing. Builds a small vault in the same format as the real one so none of this is tested against a double.
