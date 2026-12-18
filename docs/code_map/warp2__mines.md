# `warp2/mines`

9 files of code (1,073 lines), 5 test files (465 lines). Made by `bench/code_map.py` from each file's own header.

> The warp's mines: places it digs for better ways, and what the Eye is taught from them.

## Code

### `warp2/mines/__init__.py` (14 lines)

Marks warp2/mines as a package: the mines the warp digs for better ways (compression/), and the part of the Eye taught what they find (lessons.py). It holds no code of its own.

- **Used by:** Python, to find the package; nothing imports a name from here.
- **Uses:** nothing.
- **User intention:** "a continued space to mine for better configurations the future continuous improvement." 2026-11-29 15:19: "we need to get a part of the eye learning on both of them".

### `warp2/mines/compression/__init__.py` (14 lines)

Marks warp2/mines/compression as a package: the mine that reads one change at a time to the way the warp writes what it writes (dig.py), its knobs, its best so far, its samples and the space it walks. It holds no code of its own.

- **Used by:** Python, to find the package; nothing imports a name from here.
- **Uses:** nothing.
- **User intention:** "There should also be a mine for the internal compression."

### `warp2/mines/compression/best.py` (82 lines)

WHAT THE COMPRESSION MINE HAS PROVEN, WHICH THE LIVE CODE READS. One value a knob, with the reading that won it: how many bytes the samples came to at that value against what they came to at the value before it, and when. The code that writes things asks `value(state, name)` and gets that - or, until the mine has proven anything, the value the code itself is written with. So a finding is USED, not filed: that is the whole point of mining it. A value is only moved when every sample read back the very same bytes at it and the whole came out smaller. Nothing is ever thrown away: every reading stays in readings.jsonl.

- **Used by:** warp2/mines/compression/dig.py; warp2/equation_book/ kept_files.py (the piece it keeps at once); the tests.
- **Uses:** warp2/mines/compression/{home,knobs}.py; warp2/record/kept_file.py (read_kept, write_kept).
- **User intention:** "There should also be a mine for the internal compression." 2026-10-24: put it in and judge it in place. BUILD_LOG 2427.

### `warp2/mines/compression/dig.py` (233 lines)

ONE READING AT A TIME, AND WHAT IT PROVED. A reading is of ONE FORM AT ONE POINT (BUILD_LOG 2436): every knob of that form at a value, which is one knob moved from the best, or several moved together once each of them has won on its own (space.py walks it). The mine takes the next point it has not yet read on today's samples, reads EVERY sample at the best point and at that point, and writes the row. When every sample came back the very same bytes at the new value and the whole is smaller, the best is moved (best.py) and the live code starts writing that way. When it is not smaller, the reading still stays: that the value was tried and lost is worth as much as that it won, and it is what keeps the mine from reading it again.

- **Used by:** warp2/room/compression_mine_job.py (the odd job that digs it); run by hand: python -m warp2.mines.compression.dig <state> [seconds]; the tests.
- **Uses:** warp2/mines/compression/{home,knobs,best,samples,space}.py; warp2/corpus/convert/memory.py (room_for_a_lift - how much the mine may hold at once); warp2/record/kept_file.py; (stdlib) json, time, pathlib.
- **User intention:** "There should also be a mine for the internal compression." 2026-11-27 23:02: "a continued space to mine for better configurations the future continuous improvement." BUILD_LOG 2427.

### `warp2/mines/compression/home.py` (34 lines)

WHERE THE COMPRESSION MINE KEEPS WHAT IT HAS DUG: state/mines/compression/ readings.jsonl - every reading ever taken, in order, never thrown away; best.json      - what stands as best now, which the live code reads; samples.json   - the real files the readings are taken on.

- **Used by:** warp2/mines/compression/{knobs,dig,best,samples}.py; warp2/room/compression_mine_job.py; the tests.
- **Uses:** (stdlib) pathlib.
- **User intention:** "There should also be a mine for the internal compression." BUILD_LOG 2427.

### `warp2/mines/compression/knobs.py` (220 lines)

WHAT THE COMPRESSION MINE MAY TURN, HOW THE THINGS IT TURNS GROUP, AND HOW ONE READING IS TAKEN. A knob is one thing about the way the warp writes what it writes that CAN be turned without making anything already written unreadable - every form here says in itself what it used, so a new value never reaches back. KNOBS GROUP INTO FORMS (BUILD_LOG 2436). A form is one way of writing; its knobs are the things about THAT way, and they are read TOGETHER, because that is what a permutation is. Turning the function book's piece and the ratio form's bands in one reading would say nothing: they write different things. Turning bands and step together says plenty. * function_book - a file kept as the rules that make it. - chunk_bytes: how big a piece it keeps at once (kept_files.CHUNK). The kept form says how long each chunk is, so any value reads back.

- **Used by:** warp2/mines/compression/{dig,best,space}.py; the tests.
- **Uses:** warp2/equation_book/{keep,kept_files}.py (how a file is kept by function, and read back); warp2/tags/dehydrated/ratio_set.py (a set of numbers kept as its offset from Zipf's law); warp2/tags/dehydrated/varint.py (the lane's own way of writing whole numbers - what the ratio form is read against); (stdlib) time.
- **User intention:** "There should also be a mine for the internal compression." 2026-11-29 18:06, asking whether it looks at every permutation said before: 2026-11-18 02:41 "we need to try to cover as much of the permutation space that we can at the start because we don't know what will pay off." Project rules: "no hard limits - the design of the program itself is the limitation needed." BUILD_LOG 2427, 2436.

### `warp2/mines/compression/samples.py` (102 lines)

THE REAL FILES THE MINE READS ON. A setting is only better if it is better on what the warp actually writes, so the mine's readings are taken on real files of the state - one of each size it can find, from the smallest to the biggest it can lift in the room it has. The ones chosen are kept (samples.json) with the time each was written, so every reading of every knob is taken on THE SAME bytes and the readings can be set beside each other; a sample that is gone or has been written since is chosen again. Nothing is copied: a sample is a path and a stamp.

- **Used by:** warp2/mines/compression/dig.py; the tests.
- **Uses:** warp2/mines/compression/home.py; warp2/record/kept_file.py (read_kept, write_kept); (stdlib) random, pathlib.
- **User intention:** "There should also be a mine for the internal compression." His standing rule: measure on the real thing. BUILD_LOG 2427.

### `warp2/mines/compression/space.py` (118 lines)

THE PERMUTATION SPACE OF ONE FORM, AND HOW THE MINE WALKS IT. A point is every knob of a form at a value; the best point is each of them at its best. What the mine reads next is a point near the best: 1. ONE KNOB MOVED - every value on every knob's ladder. This is the cheapest information there is: it says what that knob alone does. 2. SEVERAL MOVED TOGETHER - but only knobs whose own move has already WON a reading. Two things that each help may help more together, or less, and there is no way to know but to read it; two things that each lost together are two losses. So the space opens where it has earned it, in twos first, then threes, and so on as the wins come. 3. A knob that means nothing at a point is left out of it (the bands of a set kept as varints are neither written nor read), so the same bytes are never read twice under two names. WHY NOT EVERY COMBINATION AT ONCE.

- **Used by:** warp2/mines/compression/dig.py; the tests.
- **Uses:** warp2/mines/compression/knobs.py (KNOBS, FORMS, ladder, means_anything).
- **User intention:** "we need to try to cover as much of the permutation space that we can at the start because we don't know what will pay off ... It should however get faster over time as more exceptions are found and we cover more data." 2026-11-29 18:06: "is the compression mine looking with all permutations that have been said before about it." BUILD_LOG 2436.

### `warp2/mines/lessons.py` (256 lines)

A PART OF THE EYE LEARNS FROM BOTH MINES. Each mine reads one change at a time against the current best and keeps every reading for ever: * the lab's mine - a setting of the Eye's own concept pairs; * the compression mine - a knob of the way the warp writes what it writes. Both say the same thing in the end: THIS CHANGE, ON THIS THING, CAME OUT BETTER OR IT DID NOT. One part of the Eye ("mines: a change that comes out better") is taught exactly that, from both mines together: the piece is the change (which mine, what was turned, which way, by how much), and whether it is the concept is whether it won. So what the mines find is INSIDE the Eye, not only in their records - and the Eye can be asked about a change before a mine spends a reading on it. Where it got to is kept (state/mines/taught.json), so each reading is taught once and a turn of any length carries on where the last ended.

- **Used by:** warp2/work/side/mine_lessons.py (the warp's own step); warp2/mines/tests/.
- **Uses:** warp2/mines/compression/{home,dig}.py (the compression mine's readings); projects/pop_growth_lab/results/mine.jsonl (the lab's readings, read as a file - the lab is not imported here); projects/behemoth_eye/eye/heads (WEB) and the Eye's own train_set, through the WarpEye handed in; warp2/record/kept_file.py (read_kept, write_kept).
- **User intention:** "we need to get a part of the eye learning on both of them to internalize their results to the eye in case we need them in the future." BUILD_LOG 2428.

## Tests

- `warp2/mines/compression/tests/__init__.py` - 
- `warp2/mines/compression/tests/test_the_compression_mine_reads_a_knob_and_moves_the_best.py` - THE COMPRESSION MINE.
- `warp2/mines/tests/__init__.py` - 
- `warp2/mines/tests/test_a_mines_lesson_is_looked_at_while_the_turn_has_time.py` - A mines lesson is the Eye's own looks: each reading looked at with whether it won on it, so "won" and "lost" are concepts of the Eye under the whole.
- `warp2/mines/tests/test_a_part_of_the_eye_learns_from_both_mines.py` - ONE PART OF THE EYE IS TAUGHT WHAT BOTH MINES FOUND.
