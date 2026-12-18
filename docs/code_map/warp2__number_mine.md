# `warp2/number_mine`

9 files of code (670 lines), 2 test files (169 lines). Made by `bench/code_map.py` from each file's own header.

> The number mine: every seed starter run to its blowout point, its rows kept as starters.

## Code

### `warp2/number_mine/__init__.py` (22 lines)

THE NUMBER MINE. Three columns of boxes are grown row by row from seed starters with no wrap round: the boxes are left to grow. One combination of settings is mined at a time, over every seed starter out to a set starter size. Each seed is run to the blowout point: until reading its full block gives as many digits as the biggest file in the warp. Every row made is then treated as a starter of its own and kept, with the rows and the numbers read from the boxes that cost half or less of their own size to make. Everything made is kept as a known starter set so no run is done twice. Started by hand: python -m warp2.number_mine.run

- **Used by:** warp2/number_mine/run.py; tests.
- **Uses:** nothing.
- **User intention:** "It should check every combination of seed starters ... to a set blowout point ... treat all the rows as a possible starter ... save the row as a starter that is smaller ... by at least half ... one combination of settings at a time out to a point of starter size and then move onto the next combination of settings."

### `warp2/number_mine/biggest.py` (40 lines)

THE BLOWOUT POINT. A run is carried on until reading its full block gives as many digits as the biggest file in the warp has. This finds that file and says its size in digits.

- **Used by:** warp2/number_mine/run.py; tests.
- **Uses:** stdlib math, os.
- **User intention:** "start with one digit and go until reading the full block is the size of the biggest file in the warp." (10:51) and, on a run stopped at 18 digits: "you made it stop when it was still small" (17:35).

### `warp2/number_mine/generation.py` (109 lines)

ONE RUN, with no wrap round. Three ways of running a seed starter (three boxes) under one combination of settings. The short run keeps the rows themselves while the boxes are still small, to find the rows that could come up as a seed later. The whole-number run writes out every box of every row, the numbers the starters make, for as many rows as the room given holds. The full run carries on until reading the whole block gives as many digits as the biggest file in the warp, and keeps the size of every box of every row and a 16-byte mark of every row's whole number. The seed is row 0. A run that stands still, comes back to a box set it has already made, or goes to all zeros has crashed, and says on which row.

- **Used by:** warp2/number_mine/mine.py; tests.
- **Uses:** numpy; stdlib math.
- **User intention:** "It should do so by looking at the starter it is on to a set blowout point of digits needed to produce the next run."

### `warp2/number_mine/kept.py` (97 lines)

WHAT THE MINE KEEPS ON DISK, in the vault: state/vault/mined/number_mine/setting_NN/seed_digits_N/. The seeds that were skipped because an earlier run had already made them, with the place that made them. For each part of a few seeds, two files. numbers_NNNNNN: the list of whole numbers the starters make - for each seed, every box of every row written out, for as many rows as the room given to a seed holds; the starter of row r is the seed, the settings and r. part_NNNNNN: for each seed its run length, crash row and how many of its rows cost half or less as starters; a 16-byte mark of every row's whole number out to the end of the run; the size of every box of every row; and the shortest paying read from every row for every pick of boxes. A summary is written when a seed size is finished; a part or a size already kept is not done again.

- **Used by:** warp2/number_mine/{mine,run}.py; tests.
- **Uses:** warp2/record/kept_file.py; numpy; stdlib pathlib.
- **User intention:** "save those results so it doesn't double its work." (2026-11-20 03:35): "It should be using the vault as storage for the mine" - HOME is in the vault's folder (BUILD_LOG 0345v).

### `warp2/number_mine/known.py` (39 lines)

THE KNOWN STARTER SETS. Every row a run makes is a starter set whose own run is already known: it is the rest of the run it came from. A seed that is found here is not run again; the place it was made is kept instead. Only rows that can come up as a seed (no box below zero or past the seed limit) are held, and only for rules that do not use the row number, since with the row number a row is not the same starter as a seed with the same boxes.

- **Used by:** warp2/number_mine/mine.py; tests.
- **Uses:** nothing.
- **User intention:** "It should then treat all that the generation that was produced as known starter sets and save those results so it doesn't double its work."

### `warp2/number_mine/mine.py` (179 lines)

THE MINE FOR ONE COMBINATION OF SETTINGS AND ONE SEED SIZE. It maps the starters found to the numbers they make. First every seed of that size is taken in order and run a short way, while its boxes are small: a seed already made as a row by an earlier run is skipped and the place it was made is kept, and the rows a run makes become known starter sets. Then, for every seed left, the whole numbers it makes are written out row by row, for as many rows as the room given to a seed holds: that is the list of numbers each starter is tagged to (the starter of row r is the seed, the settings and r). Then every seed is run in full, out to the blowout point (the full block as long as the biggest file in the warp), a few seeds to a part, on as many workers as are given.

- **Used by:** warp2/number_mine/run.py; tests.
- **Uses:** warp2/number_mine/{settings,generation,ways,known,kept}.py; numpy; stdlib time.
- **User intention:** "go back through the run ... treat all the rows as a possible starter ... save the row as a starter that is smaller for all it can find that is smaller than what was used to create it by at least half." 17:55, on carrying each run to the size of the biggest file and the seed sizes upward: "make it so". 19:05: "it should be saving starters it is finding with the number it makes ... That is the main reason for its existence.

### `warp2/number_mine/run.py` (76 lines)

THE MINE, STARTED BY HAND. It finds the biggest file in the warp and carries every run until its full block is twice that long (or to the block size given; Andrew 2026-11-20 04:35: "The limit should be 2 times the length of the longest file", BUILD_LOG 0445x). The whole numbers the starters make are written out for as much of each run as the disk has room for: a share of the free disk, divided over every seed to be run. It works through one combination of settings at a time: every seed size from one digit up to the biggest asked for, then the next combination. Parts and sizes already kept are not done again. Progress and the time left are shown as it goes. A file named stop in the mine's folder ends it after the parts in hand; started again, it picks up where it stopped.

- **Used by:** started by hand: python -m warp2.number_mine.run [biggest seed digits] [first setting] [last setting] [workers] [block bytes]
- **Uses:** warp2/number_mine/{settings,mine,known,kept,biggest}.py; stdlib multiprocessing, os, shutil, sys.
- **User intention:** "It should do this for one combination of settings at a time out to a point of starter size and then move onto the next combination of settings." 17:55: "make it so".

### `warp2/number_mine/settings.py` (37 lines)

THE COMBINATIONS OF SETTINGS. A combination is one rule for making the next row of boxes from the row before, and one way of holding the boxes: signs kept, or held as absolute values. Nothing here wraps a box round. The mine works through one combination at a time.

- **Used by:** warp2/number_mine/{mine,run}.py; tests.
- **Uses:** stdlib math.
- **User intention:** "It should do this for one combination of settings at a time out to a point of starter size and then move onto the next combination of settings."

### `warp2/number_mine/ways.py` (71 lines)

THE WAYS A NUMBER IS READ FROM THE BOXES. From any row taken as the start, whole boxes are read down the run: which columns (any pick of the three, or a slant to the right or left), on which rows (a repeating 4-row pattern, or every third row), and in which order (rows down or up, boxes left to right or right to left, row by row or column by column). Which boxes are read sets the size of the number; the order only changes which number it is. For every start row and every pick of boxes this gives the shortest read whose number is at least `gain` times the size of what it takes to make it; every longer read from the same start pays as well.

- **Used by:** warp2/number_mine/mine.py; tests.
- **Uses:** warp2/number_mine/settings.py; numpy; stdlib itertools, math.
- **User intention:** "It should use every check all ways and simple patterns that can be used to make the number from the boxes."

## Tests

- `warp2/number_mine/tests/__init__.py` - The number mine's tests.
- `warp2/number_mine/tests/test_the_number_mine_keeps_rows_and_reads_that_cost_half_or_less.py` - A small mine is run (one-digit seeds, a short block). No box is ever wrapped round, and a full run carries on until its block is as long as asked and no further. The sizes kept for a run are the sizes of its rows made again from the seed.
