# `warp2/tags`

66 files of code (10,210 lines), 46 test files (5,672 lines). Made by `bench/code_map.py` from each file's own header.

> The tag lane's closed segments, held small and read back exactly.

## Code

### `warp2/tags/__init__.py` (27 lines)

The tag system. Three types, one shape (an id, a type, one piece of data): signature — one plain piece of data (a time, a digest, a name); tag       — a type (itself a tag) and one piece of data, which may be plain, a signature or another tag — so tags nest forever, and anything, signatures too, can be signed or tagged; web tag   — a tag of type "web", formed by use (warp2/webs/web_tags.py). Every id is a fingerprint of what it holds, so the same thing is kept once and nothing can hold itself. The tag system is not the KG: the KG is written in it (warp2/tags/facts.py). Applying tags is code, always automatic (apply.py); making a new tag type is done by the models or by Andrew (proposals.py, types.py). See docs/TAG_SYSTEM_PLAN.md.

- **Used by:** warp2/store/store.py (the KG is written and read in tag form), warp2/store/context.py and warp2/store/formed.py (dehydrated tags for the models), warp2/webs/ (web tags), warp2/run.py.
- **Uses:** nothing itself — each file here is one small part.
- **User intention:** "there should be 3 types ...", "the tags can nest forever and the signatures can be tagged or signed themselves", "All of the kg and its parts should be in the form of the 3 tag types", "All of the models should be trained to work through dehydrated tags".

### `warp2/tags/apply.py` (204 lines)

Tags applied, by code, always: when an action happens, every made tag type of that action's family whose rule matches puts its tag on the thing it is about (written through the store, so it is in tags like everything else). What it writes is applied in rounds until nothing new comes of it — the rules are layered (rules.py), so the rounds end. The built-in types are applied by their own code already.

- **Used by:** warp2/store/store.py (after each fact — "write" and "stated"), warp2/work/loop.py (after each settled unit — "use", "check"), warp2/research/look.py (a finding — "research"), warp2/make/stage.py (a judged stage — "make").
- **Uses:** warp2/tags/{types,rules}.py, the store's one door.
- **User intention:** "Most of all of their application should be automated."

### `warp2/tags/base.py` (67 lines)

The base tag types every other tag is built from. Each is a tag whose type is the one root signature "type" and whose data is the signature of its name, so even the base types are in the three-type form. In a stored entry a base type is written by its name, since its id follows from it.

- **Used by:** warp2/tags/{tree,facts,types,families,dehydrate}.py.
- **Uses:** warp2/tags/ids.py.
- **User intention:** "tags that hold tag type and one thing of data".

### `warp2/tags/convert.py` (181 lines)

The whole KG turned into the three types, nothing lost: 1. every entry of the old fact lane, in order, written as its tags, keeping the time it first happened; 2. each one read straight back from the tags and compared with the entry it came from — any difference is counted and shown; 3. only if nothing differs: the old lane set aside (moved, never deleted) to state/store/archive/, the marker written, and the view built again from the tags so the warp opens straight onto them. It keeps its place: stopped and run again, it carries on. An old entry whose fact had been kept whole as evidence is read out of the evidence, so it comes across as the fact it was.

- **Used by:** warp2/run.py (`eat_kg_into_tags`, run by EAT_KG_INTO_TAGS.bat), warp2/tags/tests/test_convert.py.
- **Uses:** warp2/record/journal.py (the old lane, read), warp2/tags/lane.py (TagLane, BulkWriter, as_fact), warp2/store/store.py, warp2/webs/use_links.py (the webs' use record, into tags too).
- **User intention:** "All of the kg and its parts should be in the form of the 3 tag types."

### `warp2/tags/dehydrate.py` (294 lines)

Dehydrated tags: the KG as models see it and answer in — the tags themselves, short, nested with brackets, one per line: [[status built] a.py]      a.py has status built [[supports b.py] a.py]     a.py supports b.py [flag a.py]                a.py has the flag A type can itself be a tag, so a tag can hold tags as deep as needed; plain words are signatures. `parse` reads the same form back out of a model's answer, so what a model says is checked and applied by code. `convert_text` turns the older line form in past prompts into this one, so the training rows are all in one form. HYDRATED FOR THE LANGUAGE MODELS (BUILD_LOG 2648): `in_words` and `hydrated` say the same facts as plain words. What a language model reads of the KG is words; the tag form is how it is stored and what the Eye reads.

- **Used by:** warp2/store/context.py (render — what every model reads), warp2/store/formed.py (of_slice), warp2/make/agents/kg_plan.py (models answer in tags), warp2/make/eye_makers.py (the Eye), warp2/train/dataset.py and warp2/make/training_rows.py (every training row in the same form).
- **Uses:** warp2/store/schema.py (the relations).
- **User intention:** "All of the models should be trained to work through dehydrated tags". Changed by him, 2026-11-20: "the dehydrated tag system is for storage and the Eye"; and 2026-12-04 18:51: "the dehydrated tags should just need to be hydrated they should not need a adapter and trying to use then in the dehydrated form with anything other than the eye will just make them do worse."

### `warp2/tags/dehydrated/__init__.py` (30 lines)

The knowledge graph's record held small. Each closed segment of the tag lane (state/store/tags/archive/tags-NNNN.jsonl) is written again beside it, in state/store/tags/dehydrated/, in a form where: * every signature is kept once, in one list for the whole lane; * every repeated nest of tags is kept once as a web form; * an entry is its web form and its alterations (which signatures and times fill it); * a time is a time value, not text; * the chain's two values (hash, prev) are not kept - they follow from the content and are worked out again when an entry is read. NOTHING IS REPLACED. The original segments stay where they are. A segment counts as dehydrated only when every one of its lines has been read back from the small form and is the same, byte for byte.

- **Used by:** warp2/tags/dehydrated/whole_lane.py; the tests.
- **Uses:** nothing itself - each file here is one small part.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/book.py` (193 lines)

The one book of the whole lane: every signature once, every web form once, every web tag once (BUILD_LOG 1504: a web form with some of its places filled, made the second time the same filling is seen). BUILD_LOG 1505: a page holds its signatures as nests of pieces kept once (nests.py), so no text is kept whole; pages written before are read as they were. Each has a number - its place in the book - and entries point at those numbers. The book only grows. What each segment added is written as its own page (book-NNNN.json) when that segment is done, so a run stopped part way keeps every page written before it and carries on from there.

- **Used by:** warp2/tags/dehydrated/{entry_form,segment_writer,segment_reader,whole_lane}.py.
- **Uses:** warp2/util.py (atomic_write_bytes), warp2/equation_book/kept_files.py (a page kept by function, read back - BUILD_LOG 1656c); (stdlib) json, pathlib.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/deep_storage.py` (148 lines)

THE ORIGINAL TEXT OF A SEGMENT HELD SMALL GOES TO DEEP STORAGE. Where deep storage is, is kept in <lane>/dehydrated/deep_storage.json ({"folder": ...}); with none kept, nothing is sent. A closed segment that is held small is copied there, the copy is checked against the sha256 the small form kept of the original, and only then is the original taken out of the lane's archive folder - so the small form is the only thing there. A copy that is not the same, or a deep storage that cannot be reached (a drive not plugged in), leaves the original where it is and says so; it is tried again next turn. 1653c (Andrew 2026-11-15 00:56: "if we have the old files ...

- **Used by:** warp2/work/side/keep_kg_small.py (each turn, after the closed segments are written small), tests/.
- **Uses:** warp2/tags/dehydrated/lane_source.py (which segments are held small, and each one's sha256), warp2/record/kept_file.py; stdlib hashlib, shutil, time, pathlib.
- **User intention:** "The small form of the kg should be the only thing there and not in deep storage". Asked where the originals go as deep storage: C:\WARP2_deep_storage, a folder on this machine outside the warp and outside OneDrive. (BUILD_LOG 1569.)

### `warp2/tags/dehydrated/design_search.py` (154 lines)

Searches for better web-tag designs by measuring candidate designs on real lane entries, judged by both byte gain and time taken, and keeping only a design whose read-back is byte-for-byte exact.

- **Used by:** warp2/work/side/keep_kg_small.py, warp2/tags/dehydrated/web_tagger.py, warp2/tags/dehydrated/tests/.
- **Uses:** warp2/tags/dehydrated/{book,segment_writer,segment_reader,web_tagger}.py, warp2/record/kept_file.py; (stdlib) pathlib, time.
- **User intention:** "And is there a system to look for better designs for web tags." "Well that needs to be in there. And start it and quit just saying things and doing nothing." (2026-11-11 22:09): "the measure should be judged by time and gain".

### `warp2/tags/dehydrated/entry_form.py` (157 lines)

One entry of the lane as its web form and its alterations, and back. * The web form is the entry with every signature taken out: the nest of tags, which place is the event, and where the entry's own time sits among its signatures (most entries carry their time as a signature too, so it is said once). * The alterations are what fills the form, in order: each a signature's number in the book, or a time value. * A large write the store keeps by its digest (its tags are a small record of fields) is taken field by field, the same way. * An entry that is not shaped like the lane's entries at all is kept whole as one signature - never dropped, never guessed at. The chain's hash and prev are not kept: `back` works them out again. BUILD_LOG 1565: `linked` gives the entry itself (no line written, none read back), and `back` writes each line once instead of twice.

- **Used by:** warp2/tags/dehydrated/{segment_writer,segment_reader}.py.
- **Uses:** warp2/tags/dehydrated/{book,time_value}.py; warp2/record/chain.py; warp2/util.py (canonical, sha256_hex - the chain's own digest); (stdlib) json.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/fields_segment.py` (82 lines)

FORM 4: A CLOSED SEGMENT KEPT AS THE FIELDS ITS ENTRIES ARE MADE OF. The twin of ratio_segment.py's form 3, and it follows its shape exactly, because that shape is right: the bytes are made, OPENED BACK HERE BEFORE THEY ARE GIVEN, and handed on only when they open to the very form-2 bytes. Bytes that would not are never handed on, so a reader can never meet a segment that does not read. WHAT IT IS. Form 2 writes a segment's numbers as flat varints: a web tag, a step in the order, then one number for each place the tag did not fix. Form 4 writes the same numbers with each one keeping WHICH PLACE OF WHICH FORM it fills - its kind - and prices them with weighted ways learned as it reads, through an exact range coder (warp2/tags/structure/).

- **Used by:** warp2/tags/dehydrated/whole_lane.py (written_form - the form a closed segment is kept in); warp2/tags/dehydrated/segment_reader.py (form 4 opened back to form 2); warp2/tags/dehydrated/tests/test_a_segment_kept_as_its_fields_opens_back_the_same.py.
- **Uses:** warp2/tags/structure/entry_fields.py (entries_of, as_the_record_wrote_it, entries_back); warp2/tags/structure/{made_of,written}.py (the ways and the coder); (stdlib) struct.
- **User intention:** "Get it done and working as described" - the fields form into the record's own write path. BUILD_LOG 2505.

### `warp2/tags/dehydrated/floating.py` (181 lines)

A SET OF WHOLE NUMBERS KEPT AS A RATIO OF THE SET'S OFFSET FROM ZIPF'S LAW, AGAINST A CORPUS THAT FLOATS. * THE CORPUS is an order of numbers, most used first, carried from set to set. It is not written here: it is made again by whoever reads, from what it already holds and the numbers each set says are new. * THE SET'S OFFSET is where this set actually sits against Zipf's law: for each band of rank, the median of how far the counts at those ranks are from plain Zipf, in sixteenths of a bit. Zipf is the universal average; the offset is what this set is. Each doubling of rank is cut into `BANDS` bands. * A NUMBER is written as the shortest whole-bit code for its PLACE IN THE CORPUS on that adjusted curve. Nothing about a number's place is written again when the corpus moves - only the next set's own offset.

- **Used by:** nothing yet - the form the bench settled (bench/ratio_tags_bench.py, BUILD_LOG 2392 and 2393); to be read by the KG's own keeping of web tags and signatures, and by the door for the small plain files.
- **Uses:** projects/behemoth_eye/eye/held_small/zipf_lane.py (lengths_of, canonical, _write, _read - the shortest whole-bit codes for a curve, written and read; the same coder the tensor lanes use), numpy; (stdlib) struct.
- **User intention:** "the corpus should float and the web tags should be stored to a ratio of the sets offset form ziffs law." 18:03: "just for dehydration". 18:58: "2 get it done". 2026-11-25 00:19: "Zipf's law is the universal average. We need to figure out the median of where the actual data that we're working with sits within Zipf's law. Then we need to adjust that." BUILD_LOG 2394.

### `warp2/tags/dehydrated/kept_record.py` (103 lines)

EVERY FILE OF THE KG STORED THROUGH COMPRESSION BY FUNCTION. The KG is the record held small: the book's pages (book-NNNN.json, .signatures, .web_tags), each segment's entries (entries-NNNN.bin) and the corpus they are kept in (corpus/part-NNNN.bin), and the record of what is done (done.json, last.json). Each of these not kept yet is taken as its binary, as numbers, and kept as the function book's recipe for them, in chunks, the chunks kept at once by several processes; each file is read back from its kept form and checked before it replaces the file. A file another process has open cannot be replaced on Windows - it is left and tried again the next time. Every reader unfolds a kept file as it reads it (warp2/equation_book/kept_files.py). Progress is said as it goes.

- **Used by:** warp2/work/side/keep_kg_small.py (started each turn when a file of the record is waiting), and run by hand: python -m warp2.tags.dehydrated.kept_record <state folder>.
- **Uses:** warp2/equation_book/{kept_files,keep}.py, warp2/record/ detached.py (started outside the turn); (stdlib) concurrent.futures.
- **User intention:** "The KG should be the dehydrated tag one. All of its files should be stored through ... compression by function." (13:25): "taking the raw binaries of the files ... then turning them into numbers, then storing that number with a function."

### `warp2/tags/dehydrated/lane_source.py` (215 lines)

THE WARP READS THE LANE IN ITS SMALL FORM. A lane's closed segments that were written small (whole_lane.py, into <lane folder>/dehydrated/) are read back from there as the very lines they were, so the record, its replay, its count, its tail and its check all work the same when the original segment is no longer beside it. While the original is there, the original is read and nothing here is used. The book (every signature and web form, kept once) is read in once and kept, and read again only when more segments have been written small. A segment whose own small file is gone is read from the KG's corpus of tags beside the book (small_bytes.py, BUILD_LOG 1621c) - the same bytes.

- **Used by:** warp2/record/journal.py (a closed segment whose original is not on disk is read from here; handed_on - the count of the ways entries were handed on, BUILD_LOG 1601c), the tests.
- **Uses:** warp2/tags/dehydrated/{book,segment_reader,small_bytes}.py; (stdlib) json, threading, pathlib.
- **User intention:** "Now we need to get everything training and working on the dehydrated forms." (20:03): "It should not change what it sees just make it all in dehydrated tag forms." BUILD_LOG 1503.

### `warp2/tags/dehydrated/live_small.py` (440 lines)

THE KG'S LIVE SEGMENT WRITTEN SMALL AS EACH LINE GOES IN. The closed segments are written small by the upkeep; the live segment (tags.jsonl) was written plain and only taken in once it closed, so for as long as a segment was open its facts were in the KG in no dehydrated form at all. Here each line, as the lane writes it, is also written to the live segment's small bytes (state/store/tags/dehydrated/web_tagged/live/). * The bytes and the book's new page are put on disk every `EVERY` lines and whenever the lane is asked to sync, so a stop loses no more than the lines since the last one - and what it holds is said in at.json (how many lines, the hash the first line followed, the order number and time the next line steps from), so a restart goes on from there instead of writing the segment again from its first line.

- **Used by:** warp2/tags/lane.py (TagLane.append - each line of the KG's live segment handed on as it is written); by hand: python -m warp2.tags.dehydrated.live_small <state>   (what it holds now); tests.
- **Uses:** warp2/tags/dehydrated/whole_lane.py (WholeLane - the record and the book as the warp keeps them), segment_writer.py (SegmentWriter - a line at a time, resumable), segment_reader.py (SegmentReader - read back), design_search.py (chosen_design), web_tagger.py (WebTagger), warp2/record/kept_file.py, warp2/util.py (atomic_write_bytes); (stdlib) sys, time, pathlib.
- **User intention:** "Everything in the kg should be dehydrated nothing should be able to go into it unless it is dehydrated". 21:59: "Then build it". BUILD_LOG 2399.

### `warp2/tags/dehydrated/nests.py` (79 lines)

NO TEXT KEPT WHOLE: A SIGNATURE IS A NEST OF PIECES. A signature that is text is taken apart into its pieces - runs of letters, runs of digits, runs of spaces, and each other mark alone - and each piece is kept once for the whole lane. The signature is then the list of its pieces' numbers. Joining the pieces gives back the text exactly; a text that would not join back exactly is kept as one piece, never changed. Measured 2026-11-10 on the signatures of 55 real segments (805,704 of them, 33.3 MB as text): 309,328 pieces kept once (2.3 MB), the signatures as nests 16.4 MB; every one joined back the same.

- **Used by:** warp2/tags/dehydrated/book.py (how a page holds its signatures).
- **Uses:** warp2/tags/dehydrated/varint.py; (stdlib) re.
- **User intention:** "There should be no text at all in the knowledge graph. It should all be in that format." (18:56): "tags, which can nest, which means even the tags themselves get dehydrated." BUILD_LOG 1505.

### `warp2/tags/dehydrated/ratio_segment.py` (113 lines)

A SEGMENT'S SMALL BYTES KEPT AS RATIO SETS - FORM 3. Form 2 writes, for each line, its web tag's number, its step in the order, and one value for each place the web tag does not fill, all as varints one after another. Form 3 writes THE SAME NUMBERS, taken apart into the three streams they belong to (web tags, steps, values) and each stream kept as a ratio of its own offset from Zipf's law (ratio_set.py). * `streams_of` walks the form-2 bytes exactly as the reader walks them, so every number lands in the stream it was written for. * `squeezed` gives form 3; `opened` gives the form-2 bytes back, byte for byte, from the three streams and the same book. Nothing is thrown away and nothing is guessed: form 3 is a RE-CODING of form 2, so the lines read out of it are the lines form 2 holds.

- **Used by:** warp2/tags/dehydrated/{whole_lane,segment_reader}.py (form 3); bench/ratio_segment_bench.py.
- **Uses:** warp2/tags/dehydrated/{ratio_set,entry_form,varint}.py.
- **User intention:** "the corpus should float and the web tags should be stored to a ratio of the sets offset form ziffs law." 18:03: "just for dehydration". 18:58: "2 get it done". BUILD_LOG 2405.

### `warp2/tags/dehydrated/ratio_set.py` (144 lines)

A SET OF WHOLE NUMBERS KEPT AS A RATIO OF THE SET'S OWN OFFSET FROM ZIPF'S LAW, CARRYING ITS OWN ORDER. The set says which numbers it uses, most used first; each number is then written as the shortest whole-bit code for its place in that order on Zipf's law lifted by this set's own offset (floating.py works the offset out: for each band of rank, the median of how far the counts there sit from plain Zipf). WHY ITS OWN ORDER AND NOT A FLOATING CORPUS. Measured on five real KG segments (BUILD_LOG 2393): each set against its own order 0.806 of what is written now, the corpus floating 0.810 - the order's bytes pay for themselves. And a set that carries its own order is read on its own: the KG reads a segment anywhere in the lane, and a floating corpus must be the corpus of that moment, which means walking every segment before it. Nothing here floats, so nothing has to be replayed.

- **Used by:** warp2/tags/dehydrated/ratio_segment.py (a segment's streams of numbers); bench/ratio_segment_bench.py.
- **Uses:** warp2/tags/dehydrated/floating.py (medians_of, shares, STEP, BANDS - the same offset from Zipf, kept the same way, so one reader of both needs one rule); projects/behemoth_eye/eye/held_small/zipf_lane.py (lengths_of, canonical, _write, _read - the shortest whole-bit codes for a curve, written and read); numpy; (stdlib) struct.
- **User intention:** "the corpus should float and the web tags should be stored to a ratio of the sets offset form ziffs law." 18:03: "just for dehydration". 2026-11-25 00:19: "Zipf's law is the universal average. We need to figure out the median of where the actual data that we're working with sits within Zipf's law. Then we need to adjust that." BUILD_LOG 2405.

### `warp2/tags/dehydrated/segment_reader.py` (156 lines)

One small segment read back into the lines the lane wrote, with the book. Each line's hash is worked out again from its content and the hash before it; the first line is given the hash the segment followed. BUILD_LOG 1565: `read` hands on each entry itself, so a reader of the lane works from the small form without a line being written and read.

- **Used by:** warp2/tags/dehydrated/whole_lane.py; anything that reads the lane back.
- **Uses:** warp2/tags/dehydrated/{book,entry_form,time_value,varint}.py; (stdlib) json.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/segment_waits.py` (199 lines)

HOW LONG EACH CLOSED SEGMENT OF THE KG'S LANE WAITED FOR ITS PAGE. A segment closes (it is moved into the lane's archive and never written again, so its file's last-written time is when it closed); the upkeep (keep_the_kg_small) later writes it small and puts its page down. While it waits, the KG's live small form cannot follow (live_small.py, BUILD_LOG 2814) and the newer facts are held as plain rows. This says, in the upkeep's receipt, each segment it paged and how many seconds it had waited since it closed, and the one still waiting longest - so the cost of the wait is seen before anyone changes the order of the work (Muse 3379: "file the wait"; the protocol: measure first). Nothing here changes what the upkeep does or when it runs.

- **Used by:** warp2/work/side/keep_kg_small.py (KeepKgSmallStep.body - the upkeep's receipt); tests.
- **Uses:** (stdlib) time, pathlib, re, datetime; the runner's journal (state/journals/continuous.jsonl) to find when the warp itself was down.
- **User intention:** "The graph itself should be all dehydrated. All of it." BUILD_LOG 2815.

### `warp2/tags/dehydrated/segment_writer.py` (75 lines)

One closed segment written small. For each line: its web form's number (format 1) or its web tag's number and only the places the web tag does not fill (format 2, BUILD_LOG 1504, web_tagger.py), its order number as the step from the line before, then its alterations - a signature as twice its number in the book, a time as the step from the time before it (folded, doubled, plus one). The segment starts from nothing for order and time, so it can be read with the book alone.

- **Used by:** warp2/tags/dehydrated/whole_lane.py.
- **Uses:** warp2/tags/dehydrated/{book,entry_form,varint}.py.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/small_bytes.py` (45 lines)

A SEGMENT OF THE KG'S RECORD, READ FROM WHERE IT IS KEPT. While the segment's own small file (entries-NNNN.bin) is there, it is read; when it is not, the segment is read from the KG's corpus of tags beside the book (warp2/corpus) - its anchor's notation expanded back to the very same bytes. Either way the reader gets the same bytes, so the record reads the same when the corpus form is the only form.

- **Used by:** warp2/tags/dehydrated/{lane_source,whole_lane}.py (every reader of a segment's small bytes); warp2/corpus/tests/.
- **Uses:** warp2/corpus/convert/kg.py (kg_parts - the KG's corpus beside the book); warp2/corpus/varint.py (pack); (stdlib) threading, pathlib.
- **User intention:** "the warp should be working from the dehydrated kg now. Make sure it is." 20:35: "everything needs to be in and run from a fully dehydrated form." BUILD_LOG 1621c.

### `warp2/tags/dehydrated/small_to_deep.py` (84 lines)

THE CORPUS IS THE ONLY SMALL FORM OF THE RECORD IN THE WARP. A segment of the record whose anchor in the KG's corpus gives back the very bytes of its own small file (entries-NNNN.bin) has that file taken out of the record's folder (the warp reads it from the corpus from then on - small_bytes.py). 1653c (Andrew 2026-11-15 00:56: "if we have the old files ... in exact forms we can free up at least disk space removing the originals"): with no copy to deep storage - it is on the same disk, and the corpus gives back the very bytes; `free_small` takes out of deep storage the small files sent there before, each once the corpus gives it back the same.

- **Used by:** warp2/work/side/keep_kg_small.py (each turn, after the record's segments are kept in the KG's corpus; free_small, 1653c); warp2/corpus/tests/.
- **Uses:** warp2/corpus/convert/kg.py (kg_parts); warp2/corpus/varint.py (pack); warp2/tags/dehydrated/ warp2/record/kept_file.py (read_kept); (stdlib) pathlib.
- **User intention:** "The small form of the kg should be the only thing there"; 2026-11-13 20:35: "everything needs to be in and run from a fully dehydrated form." BUILD_LOG 1622c.

### `warp2/tags/dehydrated/text_tree.py` (72 lines)

WORDS AS A TAG TREE, AND BACK THE SAME. A text is cut into its pieces - each run of letters and digits, each run of space, each other mark. Each different piece is a signature, kept once: ["s", piece]. Tags join the pieces two by two, then the pairs two by two, up to one tag that is the whole text: ["t", left place, right place]. A pair that was joined before is the same tag again, so a phrase said twice is one tag said twice, and the repeating is seen in the tree itself. The record list is the tag system's own (warp2/tags/tree.py's kind of records), so the Eye's web head reads it as nested tag tokens with nothing new to learn about its shape. `text_of` reads the tree back: every piece in order, the same text to the last space.

- **Used by:** warp2/train/block_sides.py (a block's words given to the Eye as a tag tree), warp2/tags/dehydrated/tests/test_text_tree.py.
- **Uses:** (stdlib) re.
- **User intention:** "Everything should be dehydrated and everything should run from that"; 00:42: "all of it needs to run from dehydrated forms"; 2026-10-29: "if there is repeated data, it should be the same tag over and over again"; 2026-09-23: dehydrated tags "go all the way down". BUILD_LOG 1589.

### `warp2/tags/dehydrated/time_value.py` (58 lines)

A time as a time value. The lane writes every time the same way (2026-11-10T04:53:11.121221+00:00). Such a time is kept as its count of microseconds; anything not written exactly that way is not a time value here and stays a signature, so what is read back is always what was given.

- **Used by:** warp2/tags/dehydrated/entry_form.py.
- **Uses:** (stdlib) re, datetime.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/varint.py` (58 lines)

Whole numbers written in as few bytes as they need (seven bits a byte), and a signed number folded so small ones either side of nothing stay small.

- **Used by:** warp2/tags/dehydrated/{segment_writer,segment_reader}.py.
- **Uses:** nothing.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (18:52): "We don't need to throw any of that out." BUILD_LOG 1502.

### `warp2/tags/dehydrated/web_tagger.py` (110 lines)

WEB TAGS: THE PARTS OF THE TAGS THAT REPEAT, REPLACED. An entry of the lane is a web form with its places filled by signatures and times. A web tag is a web form with SOME of its places already filled. When an entry is written, the web tag that fills the most of it is used, and only the places it does not fill are written (its alterations, and its time). A web tag is made only when needed - the second time the same filling is seen - and the rest are existing web tags with alterations noted: * the whole of an entry but its time (the same fact written again); * the settled places of an entry - the places whose value has been seen there often (the relation or property, the run, the stamp, the proof), the way WARP1's commons kept the head of the use distribution. The form itself with nothing filled is the web tag of last resort.

- **Used by:** warp2/tags/dehydrated/segment_writer.py (format 2).
- **Uses:** warp2/tags/dehydrated/book.py; (stdlib) collections.
- **User intention:** "web tags and tag webs are two completely separate things ... The other one is a mechanism to replace parts that are repeated in the tags." (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with alterations noted." (2026-08-14, WARP1 commons.py): "for everything it will be its use even in compression." BUILD_LOG 1504.

### `warp2/tags/dehydrated/whole_lane.py` (294 lines)

Every closed segment of the tag lane written small, one after another, each checked before it counts. * In order, from the first segment not yet done. * A segment is written (segment_writer.py), then read back from the small bytes and the book (segment_reader.py) and set beside the original line by line. Only when every line is the same, byte for byte, are its bytes (entries-NNNN.bin), its page of the book (book-NNNN.json) and its line in the record (done.json) written. * A segment that does not read back the same is not written, what it added to the book is dropped, and the run stops and says where. * (BUILD_LOG 2402) A segment the lane already wrote small line by line while it was open (live_small.py) is TAKEN AS IT IS once its bytes read back as its lines, instead of being written small all over again.

- **Used by:** the command lane (python -m warp2.tags.dehydrated.whole_lane); the tests.
- **Uses:** warp2/tags/dehydrated/{book,segment_writer,segment_reader,small_bytes}.py; warp2/tags/lane.py (tags_dir); warp2/util.py (atomic_write_bytes); (stdlib) json, hashlib, time, pathlib.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part, into both tags and web tags." (18:52): "We don't need to throw any of that out." (17:02): "I told you things save so that loss doesn't happen". BUILD_LOG 1502.

### `warp2/tags/facts.py` (206 lines)

How the KG is written in the three types, and read back exactly. a thing          -> tag(thing, signature of its name) "A supports B"   -> tag( tag( tag(relation, "supports"), thing B ), thing A ) the type holds the relation and one end, the data the other "A status=built" -> tag( tag( tag(attribute, "status"), "built" ), thing A ) it became true   -> tag( tag(stated_at, time), the fact )  — the event its details      -> confidence, evidence, run, stamp, each a signature signed onto the event: tag( tag(run, "x"), event ) it ended         -> tag( tag(ended_at, time), the fact ), with its why signed onto that: tag( tag(why, reason), ended ) The store's key is worked out again from the fact; only when it cannot be (the value was too big and kept as evidence) is it signed on as well.

- **Used by:** warp2/tags/lane.py (every write to the KG), warp2/tags/convert.py, warp2/store/small_kg/roles.py (said: where each part of a fact sits).
- **Uses:** warp2/tags/tree.py, warp2/store/schema.py (fact_key).
- **User intention:** "All of the kg and its parts should be in the form of the 3 tag types."

### `warp2/tags/families.py` (32 lines)

The families of tag types, each set by the action that applies them. A tag type belongs to one family, and its tags are applied — always by code — when that action happens.

- **Used by:** warp2/tags/{rules,types,apply,proposals}.py.
- **Uses:** nothing.
- **User intention:** "the tag types have families that are determined by action like apply automatically".

### `warp2/tags/grounding.py` (145 lines)

The KG's ground truth, and how sure everything else is. Every fact has a grade, set when it is written and kept on it as a signature: 5 stated     — Andrew said it 4 proven     — a test passed on the exact bytes, or code read it exactly from the tree or the record (a digest, what a file holds and defines) 3 checked    — from a source whose bytes were kept 2 judged     — every model judged it right 1 one model  — one model's word 0 not known  — nothing says where it came from 5 and 4 are the ground truth: logic and known results. Everything else is weighted by its grade. The writer that knows who is speaking says so (store.as_source); otherwise the fact's own shape decides (rule). A thing's grade is the best grade of what is true of it now.

- **Used by:** warp2/store/store.py (every write is graded; a weaker write never replaces a stronger one), warp2/store/context.py (what a model is handed is weighted by it), warp2/train/dataset.py and warp2/train/tag_skill.py (training rows weighted by it), warp2/webs/proof.py (a thing's grade), the writers that say who is speaking (warp2/ask/taking.py, warp2/gate/proof.py, warp2/store/index.py, warp2/research/look.py, warp2/make/agents/kg_plan.py).
- **Uses:** nothing but the store's own fields.
- **User intention:** "the point of the kg model is to ground things in logic and previous known results to where the kg has a ground truth. It weights everything else off of levels of confidence of the source."

### `warp2/tags/ids.py` (31 lines)

The id of a signature or a tag: a fingerprint of what it holds. A signature's id comes from its value; a tag's from the ids of its type and its data. So the same thing always has the same id, is kept once, and a tag can never hold itself — its data must have an id before it can.

- **Used by:** warp2/tags/{base,tree}.py.
- **Uses:** warp2/util.py (canonical, sha256_hex).
- **User intention:** "the tags can nest forever".

### `warp2/tags/lane.py` (302 lines)

The KG's record, written in the three types. It is the same kind of lane as before — append only, each entry linked to the one before, rotated by size — but each entry holds the signatures and tags of one write (dehydrated, see tree.py) and which of them is the event. The store's view is still built from it, so everything that reads the KG reads it as before; `fact_entries` reads the tags back into the facts they say. A workspace is on the tag lane once it has been converted (the marker state/store/tags/converted.json), or from the start if it never had the old fact lane.

- **Used by:** warp2/store/store.py (open_lane — the KG's durable record), warp2/store/small_kg/slow.py (records_of), warp2/store/reader.py (lane_path), warp2/tags/convert.py.
- **Uses:** warp2/record/journal.py (Journal — chain, lock, rotation), warp2/record/chain.py, warp2/tags/facts.py.
- **User intention:** "All of the kg and its parts should be in the form of the 3 tag types."

### `warp2/tags/lookups.py` (165 lines)

delivered context observations, encoded as existing fact tags in the canonical action journal, outside the retrieval KG.

- **Used by:** warp2/models/fleet.py, warp2/work/loop.py; isolated tests.
- **Uses:** tags/facts.py, util.py; stdlib contextvars and uuid.
- **User intention:** implement lookup recording; preserve outcome tracking and defer automatic weight changes. Self-tests only measure.

### `warp2/tags/media/__init__.py` (29 lines)

Package entry for dehydrated media and dataset tags (`<mt:...>`, `<fl:...>`) and TensorBook-backed storage (`MediaDoor`).

- **Used by:** warp2/train/training_blocks.py, warp2/work/side/concept_datasets.py, warp2/work/side/keep_kg_small.py, projects/behemoth_eye/eye/heads/readers.py, warp2/tags/media/tests/test_media_tags.py.
- **Uses:** warp2/tags/media/door.py, warp2/tags/media/flower_signature.py.
- **User intention:** store and work with images, video, audio, 3D with time, and datasets in dehydrated tags. BUILD_LOG 1582.

### `warp2/tags/media/clips.py` (131 lines)

SOUND AND VIDEO CLIPS IN THE DEHYDRATED FORM - the same door the pictures go through (MediaDoor, in <state>/store/media_small). A clip is kept once, after it is first read from its file: video as its frames through time (a base frame, each frame told by its change from the base, a time tag a frame, and the Flower-of-Life signature), sound as its samples with their rate and length. After that the Eye's heads read the clip from the small form, not from its file, as the picture head does (BUILD_LOG 1587). Read back it is the same array, value for value, and the same record that was said beside it. small_clip: (array, record) from the small form, or None when the clip is not kept (or its file changed since). keep_clip: a clip read from its file kept in the small form, with its label as its subject. is_small: whether a clip is kept small.

- **Used by:** projects/behemoth_eye/eye/heads/readers.py (SoundSamplesReader.read - small_clip), projects/behemoth_eye/eye/heads/video.py (VideoReader.read - small_clip), warp2/work/side/media_lessons.py (MediaLessons - keep_clip, is_small), warp2/tags/media/door.py (MediaDoor.keep_file - clip_modality, keep_clip_file: the keeping walk takes clips in, BUILD_LOG 2210), warp2/tags/media/tests/test_sound_and_video_are_kept_small.py.
- **Uses:** warp2/tags/media/pictures.py (small_home_of, _door - the one door for a small-form folder), warp2/tags/media/door.py (MediaDoor.keep_media, read_media, has), projects/behemoth_eye/eye/heads/ metadata.py (Metadata.from_dict), heads/readers.py (SoundSamplesReader) and heads/video.py (VideoReader) - to read a clip's file, warp2/tags/media/state_walk.py (SOUNDS, VIDEOS), warp2/record/kept_file.py (write_kept); (stdlib) os, pathlib.

### `warp2/tags/media/door.py` (678 lines)

THE DEHYDRATED MEDIA & DATASET DOOR. Stores and works with images (2-D), video (2-D in time), audio (time / 1-D in time), 3-D volumes (3-D and 3-D in time), and datasets as dehydrated tags backed by a TensorBook: - Every 2-D, video, or 3-D spatial item carries its Flower-of-Life 3+5 angle signature (`<fl:...>`, `angle_deg`, `scale`, `centre`, `radial_rings`, `three_angles`, `five_angles`), so rotated or scaled views share their flower tag and differ only in angle/scale tags. - Video and 3-D-in-time clips separate frames along time using Form 1 (`BaseDiff`) against the clip's base frame so static regions are kept once plus exact frame differences and `time` tags. - Sparse 3-D volumes and audio segments use Form 3 (`SetGroup`) and Form 2 (`Chunked`) in the TensorBook and read back bit-for-bit even when the original media files are moved to deep storage.

- **Used by:** projects/behemoth_eye/eye/heads/readers.py (PictureReader, SoundSamplesReader), warp2/train/training_blocks.py (ingest_visual), warp2/work/side/concept_datasets.py, warp2/work/side/keep_kg_small.py, warp2/tags/media/tests/.
- **Uses:** projects/behemoth_eye/eye/held_small/{book,forms,epochs}.py, warp2/tags/media/flower_signature.py, warp2/record/kept_file.py; warp2/tags/media/state_walk.py (the walk over the state's pictures and its kept place - every kind of media, BUILD_LOG 2210), warp2/tags/media/clips.py (clip_modality, keep_clip_file - sound and video taken in by keep_file, BUILD_LOG 2210), warp2/store/store.py (writing_many); warp2/corpus/kinds/png.py (pixels_kept - a picture's pixels straight from form 6, BUILD_LOG 1653c); numpy, hashlib, os, re, time, pathlib.

### `warp2/tags/media/flower_signature.py` (140 lines)

FLOWER-OF-LIFE MEDIA SIGNATURE AND ROTATION-AWARE TAGS. Reads a 2-D picture (or 2-D projection of a 3-D / video tensor) from its centre using the Flower of Life at 3 and 5 angles (0, 20, 40 deg and 6, 18, 30, 42, 54 deg). Produces: - radial ring area averages from the centre out (rotation-invariant across any turn about the centre); - the 8-angle flower circle summary and canonical orientation angle `angle_deg` (measured from the first radial dipole relative to the centre); - a rotation-invariant `<fl:...>` flower tag (quantized radial rings from the centre) so a rotated or scaled view of the same centred pattern shares its flower base tag and differs only in its `angle_deg` and `scale` tags; - optional FlowerPicture 8-angle circle-average read and reconstruction.

- **Used by:** warp2/tags/media/door.py (MediaDoor), warp2/tags/media/tests/.
- **Uses:** projects/behemoth_eye/eye/ladder/flower_areas.py (FlowerPicture, THREE_ANGLES, FIVE_ANGLES, ANGLES); numpy, hashlib, math.
- **User intention:** "and how does that handle a rotated image" - the flower of life read from a centre at 3 and 5 angles, each value carrying its angle, scale and offset. BUILD_LOG 679; BUILD_LOG 1582.

### `warp2/tags/media/originals.py` (238 lines)

THE ORIGINAL FILE OF A PICTURE KEPT SMALL GOES TO DEEP STORAGE, so the small form is the only thing in the warp and the picture is not on the disk twice. Where deep storage is, and which collections may send, are kept in <media_small>/deep_storage.json ({"folder": ..., "ready": [...]}). One original is sent like this, and any step that fails leaves it where it is: 1. it must be kept small, and the small form must give back the very picture the file gives (every pixel); 2. it is copied to deep storage under the same path it has under the state folder, and the copy's sha256 must be the file's; 3. its name is written in the list of what was sent from its folder (pictures.py reads that list, so the folder still says what it has); 4. only then is the file taken out of the warp. Nothing is deleted anywhere: the original lives in deep storage, and bring_back puts it where it was.

- **Used by:** warp2/work/side/keep_kg_small.py (each turn, after the state's pictures are kept small), warp2/tags/media/pictures.py (file_of - an original brought back for a part that copies it), warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py.
- **Uses:** warp2/tags/media/door.py (MediaDoor - the small form), warp2/tags/media/state_walk.py (StatePictures, WalkPlace - the walk and its kept place), warp2/tags/media/pictures.py (SentNames), warp2/tags/dehydrated/deep_storage.py (sha256_of), projects/behemoth_eye/eye/heads/readers.py (PictureReader), warp2/record/kept_file.py; warp2/util.py (atomic_write_bytes); (stdlib) hashlib, shutil, time, pathlib.
- **User intention:** "The small form of the kg should be the only thing there and not in deep storage"; 2026-10-30: the KG must take raw binary data, and the storage system must never delete anything it stores; 2026-11-12 20:05, on the refinements: "Let's get to all of it". BUILD_LOG 1586.

### `warp2/tags/media/pictures.py` (525 lines)

THE ONE WAY TO LIST AND OPEN THE STATE'S PICTURES, WHETHER THE FILE IS IN THE WARP OR ITS ORIGINAL WENT TO DEEP STORAGE. open_picture(path)  - a PIL picture, from the small form first: what is trained on is what the tags hold. A NEW picture in a folder the warp keeps is KEPT SMALL AS IT IS FIRST OPENED (BUILD_LOG 1610c) by a part that already carries the Eye's reader; any other picture not kept small is opened from its file. Anything that is not a path (an open file, bytes in memory) is opened as before. read_small(path)    - the picture and what was said beside it, from the small form, for the Eye's picture head. read_counts(home)   - how many pictures were opened each way, so "is training reading the tags" is a number. is_there(path)      - whether there is such a picture, file or small.

- **Used by:** warp2/tags/media/originals.py (SentNames - what was sent from a folder), warp2/ask/all_pictures.py (pictures_in, open_picture), warp2/work/side/true_image_lessons.py and depth_lessons.py (open_picture), warp2/work/side/picture_needs.py (file_of), warp2/work/side/keep_kg_small.py (read_counts, write_counts), warp2/ask/depth_frames.py and all_pictures.py (is_there), warp2/work/side/depth_lessons.py (is_there, bytes_of), warp2/ask/visual.py, picture_round.py, concept_worth.py, subconcept_tries.py, eye_trainer.py, blender_held_apart.py, blank.py, dedup.py, image_triage.py, warp2/train/weigher.py, dataset_curator.py, warp2/work/side/asked.py and projects/behemoth_eye/eye/picture_files.py (is_there, bytes_of - BUILD_LOG 1596c), warp2/app/parts/thumbs.py, warp2/app/pages/pictures.py, warp2/ask/window.py, image_asks.py, media.py (BUILD_LOG 1597c), projects/behemoth_eye/eye/heads/readers.py (read_small - the Eye's picture head), warp2/tags/media/originals.py (read_small), warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py.
- **Uses:** warp2/tags/media/door.py (read only when a file is not on the disk, so a part that only opens files pays nothing for it), warp2/tags/media/originals.py (bring_back, for file_of), warp2/record/kept_file.py; PIL; (stdlib) hashlib, io, os, pathlib.
- **User intention:** "We need to get all training that we can get done through dehydrated tags."; 09:38: "The small form ... should be the only thing there"; 2026-10-30: data kept as files outside the KG is "where we start, not where we end". BUILD_LOG 1586.

### `warp2/tags/media/state_walk.py` (139 lines)

THE WALK OVER THE STATE'S PICTURES, AND THE PLACE IT HAS REACHED. The pictures under the state folder are given out one at a time in a steady order: collection by collection, and by name inside a collection. Only names are read to make the order - no file is opened or measured until it is its turn. WalkPlace keeps the last picture reached, so the next turn carries on after it, and a turn never begins again at the first file. There is no count here: how far one turn goes is the caller's clock. BUILD_LOG 2210: the keeping walk takes in sound and video clips too (MEDIA, and the sound_learning and video_learning collections); the walk that sends originals to deep storage stays with pictures.

- **Used by:** warp2/tags/media/door.py (MediaDoor.ingest_state_media), warp2/tags/media/tests/test_state_pictures_are_kept_within_the_turn.py.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); (stdlib) os, pathlib.
- **User intention:** "as you go keep an eye out for things that can be refined or improved"; 19:44: "start on the refinements". Project rule: no hard limits - the design is the limit, and nothing is done in chunks. BUILD_LOG 1584.

### `warp2/tags/needing.py` (132 lines)

LOOKING FOR WHAT STILL NEEDS DEHYDRATING AND WHAT STILL NEEDS TAGS. Each look goes on from where the last one stopped, for the time it is given: (1) the state's files, a collection at a time - a file held by neither its text corpus nor its kinds' packs is not dehydrated yet; (2) the KG's things, in the order of their names - a thing that no tag derives has no tag yet. Nothing is changed here: what is found is counted by collection and by kind of thing, with one name of each as an example, and kept in state/work/needs_tags.json for the steps that dehydrate and tag (and for a person to read). When both walks reach their end the sweep is finished, its totals are kept as the last whole sweep, and the next look starts again from the beginning.

- **Used by:** warp2/work/side/needs_tags.py (NeedsTagsStep - the turn's work); tests.
- **Uses:** warp2/corpus/convert/state_text.py (walk, text_parts - what the text corpus holds), warp2/corpus/kinds/keep.py (packs_of - what the other kinds' packs hold), warp2/store/store.py (the KG's things and their tags), warp2/record/kept_file.py; (stdlib) time, pathlib.
- **User intention:** "The warp should try to dehydrate everything and should apply tags to everything continuesly it should have a step that is just trying to look for things that need the right tags." BUILD_LOG 0250n. (BUILD_LOG 2378) Once the walk of the files has reached its end, the sweep says so (`files_done`) and the files are not walked again until the sweep is finished: every later look is spent on the KG's things.

### `warp2/tags/proposals.py` (207 lines)

New tag types, made by the models — never by code on its own: 1. one model (its turn, by how well it has done this before) looks at what the KG has been given since the last turn and proposes one new tag type: its name, family, rule and why; 2. code checks the rule is one it can apply and keeps the rules layered (rules.py) — a proposal that fails is not asked about; 3. every other model says whether it is right, each weighted by how often it was right before; 4. the arbiter takes it only if the weight says yes (proof level "every model"), and then the book makes it. From then on code applies it, always.

- **Used by:** warp2/work/side/tag_types.py (a turn in general training).
- **Uses:** warp2/tags/{types,rules,families,dehydrate}.py, warp2/chat_learning/asking.py (ask, json_in), warp2/make/agents/who.py, warp2/make/{trust,ledger}.py, warp2/webs/arbiter.py (the no-fight rules), warp2/webs/home.py.
- **User intention:** "there is no real way to automate the creation of them without building something on the same level of complexity of a model but with more work."

### `warp2/tags/repair.py` (60 lines)

TAG REPAIR: A THING'S TAGS PUT RIGHT BY WHAT THE TAG TYPES SAY NOW. Tags are applied by code when a fact is written (apply.py). But tag types go on being made, and a thing written before a type existed never got that type's tag - and a thing written by a process with no applier got none. Repair offers every fact that is true of the thing to the tag types again, as it was offered when it was written: each type whose rule matches and whose tag is missing puts it on. What is already there is left as it is; nothing is taken off here. A check's outcome (the judge's verdict on a turn) is offered the same way, to the types of the check family.

- **Used by:** warp2/work/side/turn_judge.py (the newest things, as the judge reads them); warp2/work/side/tag_repair.py (older things, the whole KG gone over in turn); tests.
- **Uses:** warp2/tags/apply.py (Applier - the tag types applied by code), warp2/tags/types.py (TypeBook); the store (current, applier).
- **User intention:** "Let's have tag repair happen on the judge step and keep it elsewhere in a deeper way the judge will be for the newest and the other will be for older things." BUILD_LOG 2613.

### `warp2/tags/rules.py` (143 lines)

What a tag type's rule may say, so code can always apply it. A rule is one Datalog-like line: when an event of its family matches `when`, the thing it is about gets the tag named in `gives`: {"when": {"attr": "status"} | {"relation": "supports"} | {"subject_prefix": "skill:"} | {"kind": "build", "passed": true}, "gives": {"attr": "<the tag type's name>", "value": "$value" | "$object" | "$attr" | "$kind" | "<a plain word>"}} Two checks keep the automatic application from running away: - a rule may not match what it gives (it would feed itself); - rules are layered: a new rule is refused if what it gives is read, directly or through other rules, by a rule it reads from — so every round of applying ends (stratified, as in Datalog).

- **Used by:** warp2/tags/{types,apply,proposals}.py.
- **Uses:** warp2/tags/families.py.
- **User intention:** "their application should be automatic".

### `warp2/tags/saving.py` (194 lines)

HOW A TAG IS SAVED - ONE PLACE, SEVERAL WAYS, THE SMALLEST WINS, AND A NEW WAY IS A CLASS. Andrew, 2026-12-01: "lets have how it is saved on the self improvement line." THE SELF-IMPROVEMENT LINE is warp2/improve/: a model writes a changed part of the warp into projects/_warp_self/, it is proven in a full copy of the warp with the new part in place, and it is swapped into the live tree at the next restart with the old file archived. For that line to be able to improve HOW A TAG IS SAVED, two things have to be true of this file, and they are what it is built for: 1. THE DECISION IS IN ONE PLACE. Nothing else in the tree decides a tag's saved form, so a model has one file to change and the change cannot be half-made. 2. THERE IS A TEST A NEW WAY MUST PASS. `reads_back` is it: a way that cannot give the name back exactly, for every name it claims to take, is not a way.

- **Used by:** warp2/store/overgraph.py (which form a term's name is kept in); warp2/tags/tests/test_how_a_tag_is_saved_is_on_the_improvement_line.py; warp2/improve/ - the models' own route for proposing a better form (see below).
- **Uses:** warp2/tags/worth.py (naming, saying - the same arithmetic the keeping rule uses); warp2/tags/structure/ways.py (plainly).
- **User intention:** "lets have how it is saved on the self improvement line". BUILD_LOG 2501.

### `warp2/tags/sentences/__init__.py` (28 lines)

THE PARTS OF A SENTENCE, FOUND AND NOT DECLARED. The tag system has always broken a thing's text into single words (`point`), short phrases (`phrase`) and carried values (`category`) - by position and repetition, never by what kind of word a word is. Code has had the other half since 2026-09-23: warp2/parts/atoms.py reads a file with Python's own parser, so every part carries its KIND (FunctionDef, Assign, If, Return - 20 of them in warp2) and its SHAPE, with names replaced by where they first appear. This is that half for text: a word's ROLE, found the same way a part's shape is found - from where it sits, with nothing hand-written. User intention (Andrew, 2026-12-01 01:20: "then lets get the sentence parts in", after asking whether the tag system tags parts of sentences like verb and noun, and parts of code - code yes, sentences no).

- **Used by:** warp2/tags/sentences/* (the package's own parts).
- **Uses:** nothing.

### `warp2/tags/sentences/keeping.py` (80 lines)

THE ROLES KEPT, so a sentence can be tagged without learning them again. What has to be kept is the roles themselves AND the way from a word's raw neighbour counts to a place (places.Turn), because a word met later must be put in the same space the roles were found in, not a space of its own. Kept as one file through the warp's own kept-file path, so it is compressed by function like the rest of the record and nothing new has to be taught how to read it.

- **Used by:** warp2/work/side/sentence_roles.py (the turn that learns them writes, and anything that tags reads), warp2/tags/sentences/ tests/.
- **Uses:** warp2/tags/sentences/places.py (Turn), warp2/tags/sentences/ roles.py (Roles), warp2/record/kept_file.py (read_kept, write_kept - kept by the warp's own compression like every other file of the record); numpy, pathlib.
- **User intention:** the sentence parts, in the tag system. His rule on the record: everything is kept through compression by function. BUILD_LOG 2482.

### `warp2/tags/sentences/learn.py` (100 lines)

THE ROLES LEARNED FROM THE WARP'S OWN WORDS. The text is every sentence the warp has written about itself - the build log and the intention notes in every file - which is the largest body of real sentences it holds (measured 2026-12-01: 108,986 sentences, 1,027,952 word tokens, 18,531 distinct words). Learning them is one pass: cut the sentences, count the words, profile the places, grow the classes, name each by its commonest word, keep the lot. IT IS LEARNED AGAIN ONLY WHEN THE TEXT HAS CHANGED. What is kept says how many sentences it was found from; a turn that counts the same number does nothing, which costs the lane one count instead of one whole pass.

- **Used by:** warp2/work/side/sentence_roles.py (the turn that runs it), warp2/tags/sentences/tests/.
- **Uses:** warp2/tags/sentences/{words,places,roles,keeping}.py; (stdlib) pathlib, time.
- **User intention:** "then lets get the sentence parts in". BUILD_LOG 2482.

### `warp2/tags/sentences/places.py` (208 lines)

WHERE A WORD SITS, AS A NUMBER. A word's place is which words come immediately before it and immediately after it, counted over a FRAME: the commonest words of the text itself, which are the words that frame every other word (the, a, is, of, to ...). The frame is taken from the text and never listed, so a corpus in another language or another subject brings its own frame. * Left and right are kept apart. "the record" and "record the" put `record` in different places, and that difference is most of what tells a word that names from a word that acts. * ^ and $ stand for the start and end of a sentence, which are places like any other: a word that often opens a sentence sits differently from one that never does. * The counts become SHARES of that word's own places, so a word seen a thousand times and one seen ten can be compared at all.

- **Used by:** warp2/tags/sentences/roles.py (the classes are found from these profiles), warp2/tags/sentences/tag.py (an unknown word's place in the sentence it is in), warp2/tags/sentences/tests/.
- **Uses:** warp2/tags/sentences/words.py (sentences_of); numpy.
- **User intention:** a word's role found from where it sits. "Earn meaning from use" is already how the tag network weighs a tag; this is the same idea one level down, inside a sentence. BUILD_LOG 2482.

### `warp2/tags/sentences/roles.py` (212 lines)

THE ROLES A WORD CAN HAVE, FOUND AND NOT DECLARED - and HOW MANY OF THEM THERE ARE IS FOUND TOO. * Every word starts in one class. The class that pays most to split is split in two, and so on, WHILE A SPLIT PAYS. * A SPLIT PAYS WHEN THE TWO HALVES ARE FURTHER APART THAN THE SPREAD INSIDE THEM. That is a ratio of the text's own measures - no count, no size and no number of classes is set anywhere. It is the same sentence grammar.py (Re-Pair) makes about a higher tag: it is made only when what it saves is more than what it costs. * The split is by the class's own strongest direction, so it is exact and repeatable - no seed, no random start, the same classes every time from the same text. * A ROLE IS NAMED BY ITS OWN MOST CENTRAL WORD. So the roles read `written`, `part`, `each` rather than "class 3", and nothing had to be named by hand.

- **Used by:** warp2/tags/sentences/tag.py (the role of each word of a sentence), warp2/tags/sentences/tests/.
- **Uses:** warp2/tags/sentences/places.py (each word's place as numbers); numpy.

### `warp2/tags/sentences/tag.py` (103 lines)

THE ROLE OF EACH WORD OF A SENTENCE. A word the roles were found from has its role already. A word they never saw is placed from ITS OWN NEIGHBOURS IN THE SENTENCE IT IS IN, counted over the same frame and sent the same way through (places.Turn), then given the role whose middle is nearest - so a word met for the first time still gets a role, from where it sits, which is the whole idea rather than an exception to it. A code token is not a sentence part and is said so (role ""), because its neighbours are not a sentence's; words.py tells them apart by shape. What this cannot do, and it matters: A WORD HAS ONE ROLE. `turns` sits where a plural name sits and where a verb sits, and it comes out with whichever it does more often (measured 2026-12-01: the verb class).

- **Used by:** warp2/tags/sentences/keeping.py (what is kept is what this reads with), warp2/work/side/sentence_roles.py (the turn that learns and applies them), warp2/tags/sentences/tests/.
- **Uses:** warp2/tags/sentences/words.py (sentences and words), warp2/tags/sentences/places.py (profiles, Turn - the kept way from counts to a place), warp2/tags/sentences/roles.py (Roles); numpy.
- **User intention:** the sentence parts, in the tag system. BUILD_LOG 2482.

### `warp2/tags/sentences/words.py` (87 lines)

REAL WORDS TOLD APART FROM CODE TOKENS, and sentences cut where a sentence ends. Measured 2026-12-01 on the warp's own prose (1,370,959 word tokens): learning a word's role from its neighbours worked for every word tried EXCEPT two - `kept` came out beside "exist, mined, device, linux" and `small` beside "public, work, apart, convert" - because both sit inside path and code tokens (keep_kg_small, small_bytes, kept_file) far more often than in sentences, and a code token's neighbours are not a sentence's. So a code token is not a word here: anything holding an underscore, a slash, a backslash, a dot between letters, a digit, or any bracket. It is not thrown away - `code_token` says which, so the same text can be read either way and nothing is lost. A sentence ends at . ! ?

- **Used by:** warp2/tags/sentences/places.py (the neighbour profiles are built over these words), warp2/tags/sentences/roles.py, warp2/tags/sentences/tests/.
- **Uses:** (stdlib) re.
- **User intention:** the sentence parts, found not declared. No word list anywhere in here: every rule above is about the SHAPE of a token, not about which words exist. BUILD_LOG 2482.

### `warp2/tags/structure/__init__.py` (32 lines)

STRUCTURE, FOR EVERY KIND OF THING THE WARP HOLDS. One rule, and it came from Andrew on 2026-12-01: NOTHING IS CODED AS AN ATOM WHILE IT IS MADE OF SMALLER THINGS THAT REPEAT. A sentence is made of words; a word sits in a role; a web tag is made of its form and its filled places; an entry is made of its fields; a file is made of parts, each with its kind and its shape. Each of those smaller things repeats far more than the thing it builds, so the smaller things are what gets said, each against its own kind's own history, and the higher thing costs only what its parts cost beyond what was already known. Measured the same day, on the record itself: the web tag stream as whole opaque tags 315,018 bytes, AS THE PARTS IT IS BUILT FROM 249,545 - 0.792 of it. 785,924 whole tags collapse to 120 forms and 394 (form, place) slots.

- **Used by:** warp2/tags/structure/* (the package's own parts).
- **Uses:** nothing.
- **User intention:** "on the tag system we need to add in the sentence structure to the dehydration and have that the way we center the corpus and use that structure to eliminate impossible or incredibly rare sentence spaces while using the repeats to out advantage and the same with code but keep smaller parts to cover it to exact replication"; "we need to use tags like this for all structure types that we can find as well"; "we need to take into acounts web tags that are built out of smaller ones"; and 02:04: "Table size does not matter only the part." BUILD_LOG 2483.

### `warp2/tags/structure/coder.py` (180 lines)

THE EXACT CODER. Everything in this package has been a READING so far - a price in bits that nothing could collect. This is what collects it: a binary range coder that turns a chance into bits and the bits back into the same decision, with nothing lost and nothing guessed. HOW IT STAYS EXACT. All of it is whole-number arithmetic on a 32-bit span, so there is no float anywhere in the path and no machine can round it differently from another. A chance is a whole number out of 4096 and is never allowed to reach 0 or 4096, so no value is ever made impossible - the same rule the ways follow, here in the bits. The decoder is told nothing the encoder did not already write: it rebuilds every chance from what it has already read back, in the same order, so the two sides cannot drift.

- **Used by:** warp2/tags/structure/written.py (the fields form of a segment); warp2/tags/structure/tests/test_the_coder_gives_back_exactly_what_it_took.py.
- **Uses:** nothing - no imports at all, on purpose. This is the floor everything else stands on and it must not be able to change behaviour because something else changed.
- **User intention:** "then lets get it done" - the fields form written into the record with a byte-for-byte proof, not another reading. BUILD_LOG 2486.

### `warp2/tags/structure/entry_fields.py` (227 lines)

A WHOLE ENTRY OF THE RECORD AS THE FIELDS IT IS MADE OF - the next structure type up from a web tag. A kept segment is one long run of written numbers, and the warp's reader walks it as: the entry's web tag, its step in the order, then one number for each place of its form the tag did not already fix. Read flat - one number after another, the next number predicted from the last whatever it was - "the number before" is a DIFFERENT FIELD every time, and that is exactly why context won on the web tags and lost on the signatures and the times when it was first measured. Here each number keeps WHICH FIELD OF WHICH FORM it is, which is its kind, so a signature is only ever read against signatures of the same place of the same form. THE STEP MATTERS MOST HERE.

- **Used by:** bench/entry_fields_bench.py (what it is worth on the live record); bench/fields_written_bench.py (the byte-for-byte proof); warp2/tags/structure/written.py is used BY it, not the other way round - the import is inside entries_back; warp2/tags/structure/tests/test_an_entry_is_its_fields.py.
- **Uses:** warp2/tags/structure/web_tags.py (lane_of, segment_names, WHICH_FORM); warp2/tags/dehydrated/entry_form.py (EntryForm.needs); (stdlib) json.
- **User intention:** "we need to use tags like this for all structure types that we can find as well". BUILD_LOG 2483.

### `warp2/tags/structure/float_fields.py` (90 lines)

A FLOATING NUMBER AS THE THREE FIELDS IT IS MADE OF - its sign, its exponent, and its digits. The next structure type after a web tag and a record entry, and the one with the most bytes behind it: the Eye keeps back about 59,426 MB of tensors. WHY THE FIELDS AND NOT THE BYTES. Measured 2026-12-01 on bell-shaped float32 the shape real weights are: read as four BYTE LANES the fields form came to 0.955 of raw and did worse than zlib's 0.927, because the low bytes of a float are a mix of digits and nothing else; read as the THREE FIELDS it came to 0.867, which beats zlib by six points. The exponent of small weights has about 2.5 bits of spread over 18 values and the sign has one; the digits are genuinely random, and 23 random bits a number IS THE FLOOR - about 0.722 of raw for float32. So 0.867 is most of what there is to get, and nothing lossless will do much better. NOT A LOSS ANYWHERE.

- **Used by:** bench/float_fields_bench.py (what it is worth on the Eye's own kept-back tensors); warp2/tags/structure/tests/test_a_float_is_its_three_fields.py.
- **Uses:** (stdlib) nothing of the warp - numpy only, so it can be used anywhere a tensor is.
- **User intention:** "we need to use tags like this for all structure types that we can find as well"; and his standing rule that the Eye's kept-back forms are the thing to get small. BUILD_LOG 2487.

### `warp2/tags/structure/lessons.py` (147 lines)

THE EYE TAUGHT ON THE DEHYDRATED FORM, AND THEN USED AS ONE MORE WAY IN IT. Andrew, 2026-12-01 04:37: "lets get it in there and working and have the eye training on the dehydrated form." His standing directive since 2026-11 was already this: train on the dehydrated tags of all past work. WHAT IT LEARNS: given a part's KIND and what last stood in that kind, WHICH WAY THE MIXTURE WILL TRUST for the next part. Three ways are on offer (plain, in its kind, after its kind's last) and the dehydration already measures which of them wins each time, so every part read is a lesson with a right answer that cost nothing to make. The Eye learns to call it before the fact.

- **Used by:** warp2/work/side/dehydrated_lessons.py (the turn that runs it), warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py.
- **Uses:** warp2/tags/structure/made_of.py (Made - the parts and the ways over them), warp2/tags/structure/ways.py (TINY); projects/behemoth_eye/eye/heads.py (WEB - the head a row of words is read through); warp2/record/kept_file.py (read_kept, write_kept - where it got to); projects/behemoth_eye/eye/lesson_look.py (LessonSet, TurnLeft - a lesson as a whole look, BUILD_LOG NNNN); projects/behemoth_eye/eye/turn_clock.py (turn); (stdlib) pathlib.
- **User intention:** "have the eye training on the dehydrated form"; and his rule from the same night - nothing is an atom while it is made of smaller things that repeat. BUILD_LOG 2483. (2026-12-05): "The eye works of of fucking concepts not god dam classes and the concepts should feed into bigger concepts".

### `warp2/tags/structure/made_of.py` (197 lines)

WHAT A THING IS MADE OF, AND WHAT SAYING IT THAT WAY IS WORTH. Andrew, 2026-12-01: "we need to take into acounts web tags that are built out of smaller ones". A web tag in the record is not an atom - the book gives (its FORM, its FILLED PLACES) - and the record codes it as an opaque index into 785,924 anyway. The composition is tiny beside the tags: 120 forms (form 53 alone holds 201,042 tags), 394 distinct (form, place) slots, 206,984 values ever filled in, 4 to 6 filled places a tag. AND ON THE WEB TAG STREAM ALONE THE SPLIT LOSES. Measured on the live record, segment tags-0001, 97,105 real tags, the SAME arithmetic both ways: 388,786 bits whole against 509,178 as its parts - 1.31 times worse apart, at 5.38 parts a tag.

- **Used by:** warp2/tags/structure/tests/test_a_thing_is_said_as_the_parts_it_is_made_of.py; the coders built on this package.
- **Uses:** warp2/tags/structure/ways.py (Mixed, FirstTime); warp2/tags/structure/ways_over.py (the ways themselves, one small class each).
- **User intention:** the smaller parts cover it to exact replication; nothing is an atom while it is made of smaller things that repeat. BUILD_LOG 2483.

### `warp2/tags/structure/ways.py` (199 lines)

SEVERAL EXACT WAYS OF SAYING WHERE THE NEXT THING IS, MIXED BY HOW WELL EACH HAS DONE SO FAR. Every way gives a whole chance for the thing in hand. They are mixed with each way's weight being its OWN ACCUMULATED LIKELIHOOD - the exact Bayesian weight, not a number anybody chose - so: * a way that predicts well takes the weight over, and the mixture is as good as it; * a way that predicts nothing loses its weight by itself and costs almost nothing; * THE MIXTURE CANNOT BE MUCH WORSE THAN ITS BEST WAY, and measured three times on 2026-12-01 it came out EQUAL to its best way to three figures. Every way learns as it reads, so NOTHING of any of them is written. Andrew, 2026-12-01 02:04: "Table size does not matter only the part" - the ways may hold as much as they like, because the reader builds the same ones from what it has already taken back.

- **Used by:** warp2/tags/structure/tests/test_the_ways_are_weighed_by_how_they_have_done.py; the coders built on this package.
- **Uses:** (stdlib) collections, math.
- **User intention:** the structure used to kill the spaces that cannot happen while the repeats are used, and smaller parts covering it to exact replication. BUILD_LOG 2483.

### `warp2/tags/structure/ways_over.py` (167 lines)

ONE WAY OF SAYING A PART, ONE SMALL CLASS. Each way holds its own counts and answers three things: its chance for a part, its chance for a part whose VALUE has never been met, and what it learns from the part. They are read in order and each is handed what the simpler way before it said (`under`), which it falls back on where it has nothing of its own - so no way can make a part unsayable and a way with nothing to say costs the mixture only its weight. WHY `fresh` IS ITS OWN QUESTION, AND WHY IT MATTERS: a value nobody has seen before has to be named, and for every way that says a VALUE that naming is the whole price. But a way that says the STEP from the last part may have met that step thousands of times - a clock climbing by sevens has a new value every single time and the same step every single time.

- **Used by:** warp2/tags/structure/made_of.py (the ways a Made reads with); warp2/tags/structure/tests/test_the_ways_are_weighed_and_a_thing_is_its_parts.py.
- **Uses:** warp2/tags/structure/ways.py (Counts).
- **User intention:** the pattern of what came before says what comes next; and his standing rule - the smallest practical classes, modular regardless of performance. BUILD_LOG 2483.

### `warp2/tags/structure/web_tags.py` (114 lines)

THE RECORD'S OWN DEHYDRATED FORM AS A STREAM OF THINGS MADE OF PARTS. This is the one door between the record as it is actually written and the general rule in made_of.py, which knows nothing about web tags. A WEB TAG IS NOT AN ATOM: the book gives (its form, its filled places), so a tag is its form plus one part a filled place, and two tags are comparable exactly where they fill the same place of the same form. The record codes a tag as an opaque index into 785,924 instead; measured 2026-12-01 on the real book and six real segments, 491,542 tags, learning as it read: whole opaque tags 315,018 bytes, as the parts they are built from 249,545 - 0.792 of it. ONE SEGMENT IS ONE READING.

- **Used by:** warp2/tags/structure/lessons.py (through the caller that hands it a stream); warp2/work/side/dehydrated_lessons.py (the warp's turn); warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py.
- **Uses:** warp2/tags/dehydrated/whole_lane.py (WholeLane - the record and its book); warp2/store/store.py (store_home - the one definition of where the store is); warp2/tags/dehydrated/small_bytes.py (segment_bytes - a segment whether or not it still has its own file); warp2/tags/dehydrated/entry_form.py (EntryForm.needs - how many numbers an entry holds); (stdlib) json, pathlib.
- **User intention:** "also we need to take into acounts web tags that are built out of smaller ones"; and his rule that nothing is written that a reader can rebuild. BUILD_LOG 2483.

### `warp2/tags/structure/written.py` (182 lines)

THE FIELDS FORM, WRITTEN AND READ BACK. Everything else in this package prices a stream; this spends the price and gets the stream back. The two sides are the SAME WALK driven by two different drivers, in `walk` below, so there is no second copy of the form to drift from the first. HOW A NUMBER IS WRITTEN. The ways each offer the one part they would put their money on, best first in the order the mixture trusts them (Made.guesses). Each guess is one yes-or-no at its own place: "is it this one?". A guess that is usually right costs a fraction of a bit, and because the places learn, a way that stops being right stops being expensive to refuse. When every guess has missed, the number is written out: as the STEP from this kind's last part when that is shorter, else whole, the choice itself one learned yes-or-no per kind.

- **Used by:** bench/fields_written_bench.py (the byte-for-byte proof on the live record); warp2/tags/structure/tests/test_the_written_form_comes_back_the_same.py.
- **Uses:** warp2/tags/structure/coder.py (Bits, Places, Reader, Writer); warp2/tags/structure/made_of.py (Made - the ways and their guesses).
- **User intention:** "then lets get it done" - the fields form written into the record with a byte-for-byte proof. BUILD_LOG 2486.

### `warp2/tags/tree.py` (104 lines)

A tree of signatures and tags written together, and how it is read back. Stored in its dehydrated form: a list where a signature is ["s", value] and a tag is ["t", type, data]; type and data point at an earlier place in the list, or name a base type. Ids are not stored — they follow from the content — so the stored form is small and still exact.

- **Used by:** warp2/tags/{facts,types,lane,dehydrate}.py.
- **Uses:** warp2/tags/ids.py, warp2/tags/base.py.
- **User intention:** signatures "hold one thing of data", tags "hold tag type and one thing of data that can be tags and signatures".

### `warp2/tags/types.py` (205 lines)

The tag types: what each is, its family, its rule, and who made it. Kept in the tag system's own lane (state/store/tags/types.jsonl), apart from the KG, and in the three types like everything else: the type      tag(tag_type, "its name") its family    tag( tag(in_family, tag(family, "use")), the type ) its rule, who made it, why, when — signatures signed onto the type retired       tag( tag(ended_at, time), the type ), with its why The types the warp's own code already applies (the tag network's words, phrases and categories, helped, proven, findings ...) are written in as built in, so the book says every kind of tag there is. Only models (through proposals.py and the arbiter) and Andrew make new types; code only applies them.

- **Used by:** warp2/tags/{apply,proposals}.py, warp2/run.py (`tag_type`), warp2/ui (read only).
- **Uses:** warp2/record/journal.py (the tag system's own lane), warp2/tags/{tree,rules,families}.py, warp2/util.py.
- **User intention:** "there is no real way to automate the creation of them without building something on the same level of complexity of a model".

### `warp2/tags/worth.py` (88 lines)

WHEN A TAG STARTS TO USE LESS DATA THAN NOT HAVING IT - which is the only honest answer to "how many times must a thing repeat before it is a tag". Andrew, 2026-12-01: "lets have the min repeat on tags be where it starts to use less data". THE ARITHMETIC, AND IT IS EXACT. Without the tag, every thing that would have carried it writes the words out: n x plainly(name). With the tag, the words are written ONCE in the tag's own definition and each thing writes a NAME instead: plainly(name) + n x naming(how many tags there are). So the tag pays when plainly + n x naming  <  n x plainly      ->      n  >  plainly / (plainly - naming) and it NEVER pays when naming a tag costs as much as saying the thing - which really happens, for a name of two letters in a store with a hundred thousand tags. Then the answer is not a bigger number, it is no. WHAT THIS REPLACES.

- **Used by:** warp2/store/overgraph.py (whether a phrase or a point is worth having yet); warp2/tags/saving.py (the same arithmetic, asked of a saved form); warp2/tags/tests/test_a_tag_is_kept_when_it_starts_to_use_less_data.py.
- **Uses:** warp2/tags/structure/ways.py (plainly - the bits of writing a thing with nothing known); (stdlib) math.
- **User intention:** "lets have the min repeat on tags be where it starts to use less data". BUILD_LOG 2501.

## Tests

- `warp2/tags/dehydrated/tests/__init__.py` - The tests of the tag lane held small.
- `warp2/tags/dehydrated/tests/test_a_form_four_segment_lives_in_its_own_file.py` - THE CORPUS PATH, PROVEN FOR FORM 4 (the proof BUILD_LOG 2504/2505 said had to come before form 4 is asked for).
- `warp2/tags/dehydrated/tests/test_a_live_form_follows_pages_put_down_beside_it.py` - Seen on the live warp 2026-12-08 (BUILD_LOG 2814): the runner's live form was begun while a closed segment still waited for its page, so it marked the book too early; when the page was put down - and later when a child closed the segment - the runner went on writing a page that no longer followed, and every reader that opened the form set it aside (17 times that day).
- `warp2/tags/dehydrated/tests/test_a_process_holds_the_lanes_book_once.py` - A process that writes the KG's lane holds the lane's whole book once. The reader of the closed segments borrows the writer's book when that book was read from the same pages, and keeps none of its own; what it reads is the same either way.
- `warp2/tags/dehydrated/tests/test_a_segment_is_kept_as_ratio_sets_and_opens_to_the_very_bytes.py` - FORM 3. A set of whole numbers kept as a ratio of its own offset from Zipf's law comes back exactly - empty, one number, one number over and over, a long tail - and sets written one after another are read one after another.
- `warp2/tags/dehydrated/tests/test_a_segment_kept_as_its_fields_opens_back_the_same.py` - THAT FORM 4 OPENS BACK TO THE VERY FORM-2 BYTES, AND THAT NOTHING THAT WOULD NOT IS EVER HANDED ON.
- `warp2/tags/dehydrated/tests/test_a_set_is_kept_as_its_offset_from_zipf_against_a_floating_corpus.py` - A set of whole numbers is kept as the shortest codes for its numbers' places in a corpus that floats, priced by the set's own offset from Zipf's law. Every set reads back exactly.
- `warp2/tags/dehydrated/tests/test_dehydrated_lane.py` - A real tag lane written small and read back: every line the same byte for byte, nothing of the original touched, the size smaller, a stopped run carried on, and a line that is not an entry kept whole.
- `warp2/tags/dehydrated/tests/test_every_file_of_the_kg_is_kept_by_function.py` - A record held small - its book, its entries, the corpus they are kept in - has every file kept by function in place, and everything reads the same afterwards: the lane's lines, the KG built from it, the store's answers.
- `warp2/tags/dehydrated/tests/test_sent_segments_do_not_reduce_the_remaining_count.py` - Completed originals may leave the lane for deep storage; their saved records still count as done, but cannot cancel new pending work.
- `warp2/tags/dehydrated/tests/test_text_tree.py` - Words become a tag tree and read back the same to the last space; a piece said again is the same signature and a phrase said again the same tag; the Eye's web head takes the tree as tag tokens; and a training block's words reach the Eye as that tree, not as plain words.
- `warp2/tags/dehydrated/tests/test_the_lane_counts_how_its_entries_are_handed_on.py` - A lane whose closed segments are held small counts, for the process reading it, how its entries were handed on from the small form: rebuilt as whole entries (what the store reads its facts from), written out as lines of text, or in their dehydrated web-tag and tag-tree form.
- `warp2/tags/dehydrated/tests/test_the_live_segment_is_written_small_as_each_line_goes_in.py` - Every line the KG's lane writes is also written small as it goes in, and the small bytes read back as the very lines.
- `warp2/tags/dehydrated/tests/test_the_originals_go_to_deep_storage.py` - Proves that the small form becomes the only thing in the lane: - (1653c) a held segment's original whose small form gives back its very bytes is taken out of the lane with no copy anywhere, and the lane reads the same afterwards; - one whose small form does not give it back goes to deep storage as before - checked against its sha256 there first - and with no deep storage said, or one that cannot be reached, or a copy that is not the same, it stays where it is and it is said; - a segment not yet held small is never sent; - what was sent to deep storage before is taken out of it once its small form gives back its very bytes (free); - the warp's own step does it each turn and says so.
- `warp2/tags/dehydrated/tests/test_the_warp_reads_the_small_form_first.py` - Proves that the warp works from the small form of its knowledge graph: - with the original segments still on disk, a segment held small is read from its small form (an original spoiled on purpose changes nothing a reader of the lane sees); - the entries a reader is handed are the very ones it would get by reading each line and taking it apart - same values, same order of keys - and the lines themselves are still what the lane wrote; - a segment's last line is worked out once and kept, so catching up does not read closed segments to find where they end; - a book opened for reading gives every number the same meaning as a writer's book; - with the originals gone, a new closed segment is numbered after the ones held small and the whole lane still reads and checks.
- `warp2/tags/dehydrated/tests/test_the_warp_reads_the_small_lane.py` - A real tag lane, rotated into closed segments and written small.
- `warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py` - A kept picture's original leaves the warp only when its collection is said to be ready.
- `warp2/tags/media/tests/test_a_picture_is_kept_small_as_it_is_first_opened.py` - Proves: - a new picture in a folder the warp keeps is kept small THE FIRST TIME IT IS OPENED by a part that carries the Eye's reader, and is opened from the small form that time and every time after - it is not opened from its file while it waits for the keeping walk; - a part that does not carry the Eye's reader pays nothing: it opens the file as before and the walk keeps the picture later; - a picture in a folder the warp does not keep is opened from its file and not kept; - the next keeping turn JOINS a picture kept so (said to the knowledge graph, added to its collection's dataset) and keeps it no second time; - a picture kept so whose file was then removed is LET GO by the next keeping turn - its record and its tensors - and until then nothing says it is still there; - a kept picture whose file is gone IS still there when its original was sent to deep storage (the list of sent names says so); - a picture whose file was written again since it was kept is kept anew when it is opened, and the old small form is let go.
- `warp2/tags/media/tests/test_a_picture_is_read_straight_from_its_pixels.py` - A picture the pictures book keeps in form 6 as its pixels is read STRAIGHT FROM THEM - by the Eye's picture head (read_media) and by open_picture - with no PNG made again: the same pixels as the file; its file's very bytes still come back when asked (bytes_of).
- `warp2/tags/media/tests/test_a_sent_picture_is_still_there.py` - After a picture's original has gone to deep storage it is still there to every part that asks: is_there says so, bytes_of gives the very bytes the file had, and the depth frames do not fetch it from the hub again.
- `warp2/tags/media/tests/test_is_there_and_bytes_everywhere.py` - After a picture's original has gone to deep storage, the parts that used to ask the disk still find it and still get the file's own bytes: the approval digest, the duplicate hashes, the curator's quality read, and the Eye's own question and its grouping of pictures by their bytes.
- `warp2/tags/media/tests/test_media_tags.py` - Verifies dehydrated tag representation and bit-for-bit retrieval for 2-D images (including Flower-of-Life rotation invariance and reconstruction), video (2-D in time with BaseDiff), audio (1-D in time), 3-D volumes, and datasets.
- `warp2/tags/media/tests/test_moved_pictures_are_still_found.py` - After the warp's state folder moved (WARP2 -> WARP3): a list of names sent to deep storage, written under the old whole path, is still found for the same folder in the new state; a path named under the old state folder is named under the new one; the visual ledger's references are read under the new names.
- `warp2/tags/media/tests/test_one_name_however_the_path_is_spelled.py` - A picture kept small under one spelling of its path is found under every other: the whole path, the path from where the process stands, either slash.
- `warp2/tags/media/tests/test_sound_and_video_are_kept_small.py` - Sound and video go through the dehydrated media form the pictures go through: a clip read from its file is kept small, and the heads then read it from the small form - the same values and the same record - even with its file gone; a clip changed since it was kept is read from its file; a lesson reads each clip from its file once and from the small form after that, counted.
- `warp2/tags/media/tests/test_state_pictures_are_kept_within_the_turn.py` - The state's pictures are kept small as far as the turn's seconds go, and the next turn carries on after the last picture reached: no picture is kept twice, none is passed over, and no count of pictures is set.
- `warp2/tags/media/tests/test_the_picture_head_reads_the_small_form_first.py` - The Eye's picture head reads a picture that is kept small from the tensor book - the same values and the same words beside them as the file gives - without opening the file; a picture not kept small yet, or changed since, is kept as it is read (BUILD_LOG 1610c) and comes from the tensor book too; each way is counted.
- `warp2/tags/media/tests/test_the_window_shows_a_sent_picture.py` - A picture whose original went to deep storage is still shown by the window: its thumbnail is made from its own bytes, and a person's viewer is handed the file from where it lies in deep storage - it is not brought back into the warp to be looked at.
- `warp2/tags/sentences/tests/test_the_sentence_parts_are_found_not_declared.py` - The sentence parts, end to end, on a made-up text small enough to read: the words told apart from code tokens, the sentences cut, each word's place, the roles grown while a split pays, each named by its commonest word, a sentence tagged, a word never seen placed from its own neighbours, and the whole thing kept and read back.
- `warp2/tags/structure/tests/test_a_float_is_its_three_fields.py` - THAT A FLOAT COMES BACK BIT FOR BIT, AND THAT ITS FIELDS ARE THE RIGHT DECOMPOSITION.
- `warp2/tags/structure/tests/test_an_entry_is_its_fields.py` - THAT KEEPING WHICH FIELD A NUMBER IS, IS THE WHOLE DIFFERENCE. These hold the one thing that cannot be left to a bench: that a number read with its field beats the same numbers read flat, and by how much.
- `warp2/tags/structure/tests/test_the_coder_gives_back_exactly_what_it_took.py` - THAT THE CODER IS EXACT, AND THAT ITS COST IS THE CHANCE IT WAS GIVEN. Everything the package claims rests on these two things.
- `warp2/tags/structure/tests/test_the_dehydrated_lessons_fit_their_turn.py` - That one turn of the dehydrated lessons stays inside its turn: taught in chunks sized by what a lesson was measured to cost, starting at one lesson, and no chunk begun once the time is gone - and that whatever part of the lessons a cut-short turn reaches is spread evenly across the segment.
- `warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py` - THAT THE LESSON IS HONEST. The whole worth of teaching the Eye the dehydrated form rests on one thing: the lesson must hold only what was knowable BEFORE the part, and the right answer must be the way that actually won on it.
- `warp2/tags/structure/tests/test_the_ways_are_weighed_and_a_thing_is_its_parts.py` - The two things the whole package stands on, held to what was measured. THE MIXTURE CANNOT LOSE: a way that predicts nothing loses its own weight and costs almost nothing, and the mixture comes out level with its best way.
- `warp2/tags/structure/tests/test_the_written_form_comes_back_the_same.py` - THAT THE FORM IS LOSSLESS, AND THAT IT IS SELF-DESCRIBING. These are the two things that decide whether the record could ever be kept this way.
- `warp2/tags/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/tags/tests/test_a_fact_is_hydrated_for_a_model.py` - BUILD_LOG 2648. The same fact that is stored as a dehydrated tag is said to a language model in plain words: no bracket of a tag is in it, and why it is there and how it is known follow it.
- `warp2/tags/tests/test_a_tag_is_kept_when_it_starts_to_use_less_data.py` - THAT THE REPEAT A TAG NEEDS IS WORKED OUT AND NOT CHOSEN, AND THAT IT CAN SAY NO. Andrew, 2026-12-01: "lets have the min repeat on tags be where it starts to use less data".
- `warp2/tags/tests/test_a_write_reads_its_things_tags_only_when_a_rule_asks.py` - BUILD_LOG 2264. Every fact written runs the "write" tag types; the applier read back everything the thing stands under to know its tags, even when no rule asked about tags.
- `warp2/tags/tests/test_an_unusable_proposal_keeps_its_answer.py` - When the proposing model's answer is not a proposal, the proposals log keeps what it said (cut to ANSWER_KEPT), so why can be measured.
- `warp2/tags/tests/test_grounding.py` - Ground truth proven: every fact is graded as it is written and keeps its grade through the tags and a rebuild; the writer's word decides who is speaking; a weaker word never replaces a stronger one but is kept as a claim; a model is handed ground truth before anything less sure, told how each fact is known; the grade never lifts a loose neighbour above the thing itself; a mined pattern is not proof.
- `warp2/tags/tests/test_lookups.py` - answered delivery evidence without training or weight changes.
- `warp2/tags/tests/test_proposal_asking.py` - The proposing model is told the names already taken, the five `when` words and nothing else, the allowed values, and an example to fill in rather than a name to copy; what code accepts is unchanged.
- `warp2/tags/tests/test_tags.py` - The tag system proven part by part: the three types and their ids; tags nesting as deep as asked, signatures signed and tagged; every kind of fact written as tags and read back exactly; the KG converted from the old lane with nothing lost, carrying on when stopped; tag types made only through the door, loops refused; the applier applying by rule; the dehydrated form read and written; proposals judged by every model; web tags keeping their names; the use record in tags; the tag skill rows.
- `warp2/tags/tests/test_the_warp_looks_for_what_needs_dehydrating_and_tags.py` - A look finds the state's files that no corpus holds and the KG's things that no tag derives, goes on from where it stopped, and keeps the totals of a whole sweep. It changes nothing.
