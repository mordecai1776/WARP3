# `warp2/corpus`

48 files of code (6,799 lines), 28 test files (3,139 lines). Made by `bench/code_map.py` from each file's own header.

> Every kind of file kept its least way, exactly - the ways, what was learned about them, and where it is kept.

## Code

### `warp2/corpus/__init__.py` (44 lines)

THE CORPUS OF TAGS (BUILD_LOG 1621c). Every thing the warp keeps is an anchor: what it is, what kind of information it holds, and its notation - a short list of tag numbers. One corpus of tags holds what the tags stand for: base tags (the smallest pieces of a kind of information) and higher tags, each made of tags already in the corpus. A higher tag is made only when the whole (corpus and every notation) gets smaller for it, and folded back when it stops paying; the corpus is kept the same way over a corpus of its own, level over level, until a level no longer gains. A thing is read back by expanding its notation from the corpus, exactly.

- **Used by:** warp2/corpus/* and warp2/corpus/convert/* and their tests (the package).
- **Uses:** nothing.
- **User intention:** files as anchors with their web tags as a "more and more and more compressed notation"; "a corpus of tags ... will hold the bigger information, so it's just a matter of decompressing from that corpus"; it "grows slowly over time" while "what it represents keeps getting bigger"; "that should be the structure of the knowledge graph itself", with the connections "still in that kind of structure"; "nest and still be searchable"; "the corpus should also be keept like this with its own corpus ...

### `warp2/corpus/columns.py` (80 lines)

A TABLE AS ANCHORS OVER A CORPUS: each column of a block of rows is a notation of numbers, kept the smallest of the corpus's ways (levels.py: plain, smooth, lifted over a corpus of its own, or - since 1650c - the equation book's recipe, because a column's numbers often follow a rule: times one after another, ids in a run), and the words the columns point at - every distinct text once - are a text part over the text corpus (part.py), one numbering shared by every column (a subject and an object that are the same word are the same tag). `pack` writes a block; `Columns` opens one and gives each column back, exactly.

- **Used by:** warp2/corpus/convert/webs.py (the connection web); warp2/corpus/tests/.
- **Uses:** warp2/corpus/{levels,part,varint}.py; (stdlib) json.
- **User intention:** "That should be the structure of the knowledge graph itself. And then it should have the other part of the knowledge graph on top of it to connect everything. But all those connections should still be in that kind of structure." BUILD_LOG 1624c.

### `warp2/corpus/convert/__init__.py` (21 lines)

WHAT THE WARP HOLDS, PUT INTO CORPUS FORM (BUILD_LOG 1621c). memory.py     - how many tags one part can be lifted from at once kg.py         - the KG's record: each segment an anchor over the KG's corpus, kept beside the record's own book packed.py     - a file kept packed (gzip, zlib) taken as its text, and packed back to the very same bytes state_text.py - every text file of the state an anchor over the text corpus of its collection run.py        - all of it, saying how far it has got

- **Used by:** warp2/corpus/convert/{memory,kg,state_text,run}.py (the package).
- **Uses:** nothing.
- **User intention:** "do it and make everything in this form"; 21:03: "Do not stop until everything is converted and let me know the significant numbers when your done."

### `warp2/corpus/convert/always_kept.py` (30 lines)

WHAT IS KEPT NO MATTER WHAT: research papers and the user's intentions. A file is one of these when its name or a folder it is in says so (WORDS), or it is a PDF. Such a file is put in the KG even when its part would be no smaller than the file - the rule "never put in bigger" does not hold for it - so it is never the thing left outside, passed over, or waiting.

- **Used by:** warp2/corpus/convert/state_text.py (_kept: a part that holds such a file always goes in), tests.
- **Uses:** stdlib pathlib.
- **User intention:** "it should keep all research papers and users intentions no matter what." BUILD_LOG 2308.

### `warp2/corpus/convert/in_pieces.py` (85 lines)

A FILE TOO BIG TO LIFT GOES IN BY PIECES. The file is cut, a piece at a time, into piece files in a folder of its own under the folder being brought in (<folder>/.pieces/<the file's name>/piece-000001 ...), each piece a share of the memory free when it is cut, with a note of the whole (cut.json: its sha256, size and how many pieces) written only once every piece is on disk. The pieces then go in through the same door as every file - dehydrated, coded, proved, removed. When the KG holds every piece, the whole file is named in the KG with its sha256 and its pieces, and only then is the big file removed. A cut that was stopped part way is made again; pieces already in are not put in twice. `whole_back` gives the file back a piece at a time, so reading it never needs more memory than one piece.

- **Used by:** warp2/corpus/convert/outside.py (BringIn: a file too big to lift), tests.
- **Uses:** warp2/record/kept_file.py, warp2/corpus/convert/memory.py (free_bytes), warp2/corpus/convert/state_text.py (file_back); stdlib hashlib, pathlib.
- **User intention:** "well get the last ones done" (big files going in by pieces, so a large file is not left outside for being too big to lift). BUILD_LOG 2312.

### `warp2/corpus/convert/kg.py` (93 lines)

THE KG'S RECORD IN CORPUS FORM. The record's book already holds every signature, web form and web tag once - the base of the KG's corpus. Each segment of the record (entries-NNNN.bin: for each entry its web tag, its step in order, and what fills its open places) becomes an anchor: its name, its type ("kg entries") and its notation over the KG's corpus, where the runs of numbers that repeat across the record are lifted into higher tags while the whole gets smaller. The parts are kept in <record folder>/corpus/, beside the book, and a segment counts as kept only when its numbers read back from the part and pack to the very bytes of its file. A segment written since is kept by the next run. Kept by the KG's turn, segments wait in their own small files until together they fill a part - what one lift can hold with the memory free now - so the corpus is made of full parts (BUILD_LOG 1622c).

- **Used by:** warp2/corpus/convert/run.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/{parts,varint}.py; warp2/corpus/convert/memory.py; warp2/record/kept_file.py (read_kept - the record, or nothing yet); (stdlib) time, pathlib.
- **User intention:** "That should be the structure of the knowledge graph itself." 20:19: "the warp should be working from the dehydrated kg now." BUILD_LOG 1621c.

### `warp2/corpus/convert/kg_book.py` (223 lines)

THE RECORD'S BOOK PAGES IN A CORPUS OF THEIR OWN. The KG's segments live in the corpus of tags (convert/kg.py) and their own files are freed; the BOOK PAGES that the segments are read against - book-NNNN.json, its .signatures and its .web_tags - were the one part of the record still kept file by file. Here each page file becomes a thing in a corpus part of its own: its text over the part's own tokens, with the runs that repeat lifted into higher tags. * ONE PART A PAGE FILE, not one part for many. Measured on three real pages (bench/pages_in_one_corpus_bench.py, BUILD_LOG 2418): the nine files take 1,671,892 bytes as they are now (each kept by function); all nine in one shared part come to 883,642 (0.529 of that) and each in a part of its own to 843,136 (0.504). Sharing between pages costs more than it saves, and a part a page is read on its own.

- **Used by:** warp2/tags/dehydrated/book.py (a page read from the corpus when its file is not there); warp2/work/side/keep_kg_small.py (the turn keeps what is waiting, then frees what the corpus holds); bench/pages_in_one_corpus_bench.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/parts.py (Parts, TEXT - a thing kept as a part and read back exactly); warp2/equation_book/kept_files.py (what a page holds now, unfolded if it is kept by function); warp2/record/kept_file.py (read_kept - the record's done.json, which says which pages are finished); (stdlib) time, threading, pathlib.
- **User intention:** "hide higher forms in each things corpus of tags"; 2026-11-15 13:59: "The KG should be the dehydrated tag one. All of its files should be stored through ... compression by function"; 2026-11-15 00:56: "if we have the old files ... in exact forms we can free up at least disk space removing the originals". His standing rule: measure on the real thing first. BUILD_LOG 2418, 2474.

### `warp2/corpus/convert/memory.py` (74 lines)

HOW MANY TAGS ONE PART CAN BE LIFTED FROM AT ONCE - not a set number: the memory free on the machine right now, half of it left to the warp that is running beside the build, divided by what one tag takes while a part is being made (measured: 88 bytes a number for the KG's record, 98 bytes a piece for text, at the peak of the build - BUILD_LOG 1621c).

- **Used by:** warp2/corpus/convert/{kg,state_text}.py; warp2/corpus/tests/.
- **Uses:** (stdlib) ctypes, os; psutil when it is there.
- **User intention:** no hard limits - "the design of the program itself is the limitation needed".

### `warp2/corpus/convert/outside.py` (428 lines)

THINGS FROM OUTSIDE THE WARP BROUGHT IN THROUGH THE WARP'S OWN SYSTEM. A folder outside the state is walked a folder at a time and its text handed to the same keeper that keeps the state's own text (TextTurn): it is dehydrated into the text corpus of its collection, where the pieces book's turn keeps working on it like on everything else. Nothing is kept here by any way of this file's own, and nothing is zipped. Each file is then given back from the corpus alone; when those are its very bytes (sha256) the KG is told what it is and where it came from, and only then is the file removed from where it was. Left where it is, and counted: a file that is already dehydrated or kept (0235c: by its name or its mark - never dehydrated twice), one that is not text, one the corpus holds no smaller than itself, one too big to lift in the memory free now, and one the corpus does not give back.

- **Used by:** warp2/room/odd_jobs.py (the transfer, in spare memory); started by hand: python -m warp2.corpus.convert.outside <state> <collection> <folder> [seconds]; tests.
- **Uses:** warp2/corpus/convert/state_text.py (TextTurn - the warp's own keeper of text, text_parts, file_back), warp2/corpus/convert/memory.py (free_bytes), warp2/store/store.py (the KG is told), (stdlib) hashlib, os, sys, time, pathlib. (Since BUILD_LOG 2258 it no longer sends anything to warp2/corpus/kinds - everything is dehydrated by the text keeper first.)
- **User intention:** "It should be using the same system everything else does the same exact system and the system should also constantly be trying to put things into smaller parts." (22:46): "Everything that is compressed should be dehydrated first". (22:31): "we should not be using zip anywhere". BUILD_LOG 0220b. (2026-11-26) "Always dehydrated then compressed never just compressed" (2258). (2026-11-26 23:03) "make sure it is not putting in things that are already in the kg" (2304).

### `warp2/corpus/convert/pace.py` (61 lines)

HOW FAST A RUN KEEPS WHAT IS NOT TEXT, SO EACH FILE IS GIVEN SECONDS BY ITS SIZE. Nothing is set: the first file of a run is given no end; after it, a file is given its size at the pace the run has measured so far, twice over (the pieces book's miner stops there and what it found is kept). Files are handed in smallest first, so the first measure is the cheapest. 2026-11-22: AND THE MEMORY A BYTE COSTS. The first run kept a 320 MB zip with 1.4 GB free and ended on a memory error after holding 6.4 GB (the pieces book makes each byte an 8-byte number, and more besides). The most a byte has cost so far (from how far each file raised the process's peak) times a file's size is held against the room a new piece of work may take now; a file that does not fit waits for a later run.

- **Used by:** warp2/corpus/convert/outside.py (BringIn - the seconds each file that is not text is given); warp2/corpus/tests/test_outside_folders_come_in_through_the_warps_own_keeper.py.
- **Uses:** warp2/room/mine.py (my_room - what a new piece of work may take now); psutil (the process's peak).
- **User intention:** no part of his code should be just set numbers - any number must come from a calculable source; (2026-11-09 22:41-22:59) time constraints adaptive, applied where needed.

### `warp2/corpus/convert/packed.py` (66 lines)

A FILE KEPT PACKED (gzip, zlib) IS TAKEN AS ITS TEXT - the text is what repeats across files, and packing each file alone hides that. It is kept as its text with a short head saying how to pack it again (the gzip head's own bytes, or the zlib level), and it is only taken this way when packing the text again gives the very same bytes as the file (checked here, on this machine's zlib); otherwise it is left as it is.

- **Used by:** warp2/corpus/convert/state_text.py; warp2/corpus/shelf.py (a packed file given back); warp2/corpus/tests/.
- **Uses:** (stdlib) gzip, io, struct, zlib.
- **User intention:** "Every file should just be a group of tags". BUILD_LOG 1621c.

### `warp2/corpus/convert/rest.py` (224 lines)

EVERYTHING THE WARP HOLDS THAT IS NOT IN ITS SMALL FORM YET - FOUND, AND KEPT SMALL, INSIDE ONE TURN. Each turn, in this order: 1. (BUILD_LOG 1656c) nothing for the KG's facts: they are the record held small, asked where they are (warp2/store/small_kg/); 2. the connection web - a new picture when the web has changed by at least what a picture takes to keep, and the turn still has the time the last picture took (so pictures pile up no faster than the web changes, and a picture never runs past the turn); (BUILD_LOG 2440) a picture stops between blocks at the turn's end and goes on from there next turn, before anything new is begun - so a new one waits only for the time its first stretch takes (the copy and its longest block), not the whole picture; 3.

- **Used by:** warp2/work/side/dehydrate_rest.py (each turn of the warp, in a child process); warp2/corpus/tests/.
- **Uses:** warp2/corpus/convert/{state_text,turn_walk,webs}.py (the ways each kind is kept small, each reading back what it keeps); warp2/corpus/kinds/keep.py (every file that is not text); projects/behemoth_eye/eye/turn_clock.py (the turn it runs inside); warp2/record/kept_file.py; (stdlib) time.
- **User intention:** "Let's get a system to look for nondehydrated things and dehydrates them and puts them in the smaller kg." (2026-11-13 20:35) "everything needs to be in and run from a fully dehydrated form." BUILD_LOG 1651c. 23:42: "Then we need to adapt it to adapt it to everything" (BUILD_LOG 1652c).

### `warp2/corpus/convert/run.py` (78 lines)

EVERYTHING THE WARP HOLDS PUT INTO CORPUS FORM, SAYING HOW FAR IT HAS GOT. The KG's record first, then the state's text, collection by collection, then (asked by name: view) the store's working view of the KG's facts, and (asked by name: webs) the connection web over the KG (BUILD_LOG 1638c); each line said as it happens, and what it all came to - with every corpus's measures - written to <state>/corpus/converted.json. Nothing is taken away: the files stay where they are; the corpus form is beside them, every thing in it read back the same before it counts.

- **Used by:** the command lane (python -m warp2.corpus.convert.run <state>); warp2/corpus/tests/.
- **Uses:** warp2/corpus/convert/{kg,state_text,webs}.py; warp2/corpus/shelf.py; warp2/record/kept_file.py (write_kept); (stdlib) json, sys, time.
- **User intention:** "Do not stop until everything is converted and let me know the significant numbers when your done." BUILD_LOG 1621c.

### `warp2/corpus/convert/state_text.py` (455 lines)

EVERY TEXT FILE OF THE STATE AS AN ANCHOR OVER THE TEXT CORPUS OF ITS COLLECTION (the folder it is in under state/). A file is text when it holds no zero byte and reads as UTF-8; a packed file (gzip, zlib) is taken as its text when it packs back to the very same bytes (packed.py). Its anchor: its path under state/ (identity), its type ("text", "gzip", "zlib") and its notation over the collection's corpus. A file too big to lift with the memory free now is kept in pieces cut at line ends, read back joined. Files that are already in a corpus of their own - the tensor books of the house, the Eye and the pictures, the KG's lane and its record - and files that are not text (pictures, weights, databases, arrays) are not taken here; they are counted, by kind, in what is said. A file already kept, and not written since, is not kept again.

- **Used by:** warp2/corpus/convert/run.py, warp2/corpus/convert/rest.py (each turn of the warp, inside the turn's time); warp2/corpus/kinds/ keep.py (OwnForm); warp2/corpus/tests/.
- **Uses:** warp2/corpus/{parts,varint}.py; warp2/corpus/convert/{memory, packed}.py; warp2/record/kept_file.py (own_form.json); warp2/vault/mined/touch.py (touched - every part kept and every file given back is told to the vault's mine); (stdlib) zlib (crc32 - which share a file falls to); (stdlib) os, time, pathlib.
- **User intention:** "it should all be just the files with their tags that are incredibly compressed". BUILD_LOG 1621c. (2026-11-14 22:25) "a system to look for nondehydrated things and dehydrates them and puts them in the smaller kg" (1651c). (2026-11-26) "Always dehydrated then compressed never just compressed" (2258).

### `warp2/corpus/convert/turn_walk.py` (133 lines)

THE STATE WALKED A FOLDER AT A TIME, ACROSS AS MANY TURNS AS IT TAKES. Listing the whole state takes minutes (343,358 files, 2026-11-15) and the warp's turn of keeping is far shorter (the first live one had 43 seconds - it listed everything and had no time left to keep anything). So the walk is carried from turn to turn: the folders still to be walked are kept in state/corpus/walk.json; each turn lists folders, one after another (each folder's files before the folders in it, in name order), until its time is up; a folder counts as walked only once the turn has finished with its files (`done_with`) - one left part way is the first the next turn lists. When every folder has been walked the pass is over and the next turn starts again at the top; files kept and not written since are passed over at once, so a pass after the first is quick. The corpora of their own are not walked.

- **Used by:** warp2/corpus/convert/rest.py (each turn's keeping of what is not small yet); warp2/corpus/tests/.
- **Uses:** warp2/corpus/convert/state_text.py (corpora_of_their_own); warp2/record/kept_file.py; (stdlib) os, time, pathlib.
- **User intention:** "a system to look for nondehydrated things and dehydrates them"; 23:42: "adapt it to everything" - and working in the turns the warp has. BUILD_LOG 1652c.

### `warp2/corpus/convert/webs.py` (511 lines)

THE CONNECTION WEB IN CORPUS FORM. The KG's other part - the webs over the base (state/webs/webs.sqlite3: links, webs, members, readings, proofs, decisions, the practice webs) - kept the way the KG's facts are: every table as blocks of columns of tag numbers (table.py), and every text of every table numbered once in one word table, so a name that is a member in one table and a web in another is one tag. The database is first copied whole the way SQLite copies a live database (its backup: every table as it stood at one moment, even if the warp writes the webs meanwhile), then read from the copy, a block at a time - as many rows as half the free memory holds. A block counts only when every column of it reads back as the same values of the same types; the word table the same.

- **Used by:** warp2/corpus/convert/run.py ("webs"); warp2/webs/home.py (db - the connection web given back when its file is not there); warp2/corpus/shelf.py (where it is kept); warp2/corpus/tests/.
- **Uses:** warp2/corpus/{columns,table}.py; warp2/corpus/convert/memory.py; warp2/record/kept_file.py; warp2/record/stop.py (runtime_dir); warp2/util.py (atomic_write_bytes); (stdlib) os, sqlite3, sys, time, pathlib.
- **User intention:** "lets make sure the connection web that should be over it is dehydrated like it is and that it will be there and working when we get the new kg into the warp." BUILD_LOG 1638c.

### `warp2/corpus/expand.py` (41 lines)

NOTATIONS EXPANDED BACK, EXACTLY. A tag that is made of tags is put in its place by its parts, all such tags at once, again and again until only the tags that are not made of others are left. `which` says which tags to open (all higher tags when reading a thing; only the ones being folded back when the corpus lets a tag go). Nothing is expanded but what is asked for.

- **Used by:** warp2/corpus/{fold,corpus}.py; warp2/corpus/tests/.
- **Uses:** numpy.
- **User intention:** "it's just a matter of decompressing from that corpus." BUILD_LOG 1621c.

### `warp2/corpus/fold.py` (93 lines)

A TAG THAT STOPS PAYING IS FOLDED BACK. After the repeats are lifted, some higher tags end up used once (a later tag swallowed every place they stood) or so seldom that holding them costs the corpus more than they save. Such a tag is put back by its parts wherever it stands - in the notations and in the tags made of it - so higher tags can be made of more than two parts. Worked out again after every fold, since a fold changes how often the parts are used; a tag is folded before the tags made of it are judged; it stops when every tag left pays for itself.

- **Used by:** warp2/corpus/corpus.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/{varint,expand}.py; numpy.
- **User intention:** a tag enters "only when the whole gets smaller ... a tag that stops paying is folded back into its parts." BUILD_LOG 1621c.

### `warp2/corpus/grammar.py` (152 lines)

REPEATS LIFTED INTO HIGHER TAGS WHILE THE WHOLE GETS SMALLER (Re-Pair, Larsson & Moffat 2000, judged by minimum description length). The notations of many things are laid end to end with a gap between them (no tag is made across two things). Each turn: every pair of tags side by side is counted; a pair becomes a higher tag only when what it saves in every notation that holds it is more than what it costs the corpus to hold it (its two parts) - so the corpus grows only when the whole gets smaller. Many pairs are made in one turn, in the order of what they save, as long as no two of them can claim the same place (a pair whose second tag is another pair's first waits for a later turn); a pair of one tag twice (a run) takes every other place. The turns go on until no pair pays - no count, size or turn is set.

- **Used by:** warp2/corpus/{corpus,levels}.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/varint.py; numpy.
- **User intention:** "a more and more and more compressed notation"; the corpus "grows slowly over time" while "what it represents keeps getting bigger". BUILD_LOG 1621c.

### `warp2/corpus/kinds/__init__.py` (23 lines)

EVERY KIND OF FILE KEPT ITS LEAST WAY, EXACTLY. The text of the state has its corpus (warp2/corpus/convert/state_text.py); everything else - the pictures, the weights and tensors, the datasets, the databases - is kept here. Each WAY (xz.py, lanes.py, png.py) keeps a file's bytes in a form that gives the very bytes back; which way is tried first for a kind of file is learned from what won before (choose.py), never set; what a file comes to is kept in its collection's packs (packs.py); keep.py runs a turn of it and gives a kept file back (file_back).

- **Used by:** warp2/corpus/convert/rest.py (each turn's keeping of every kind of file); projects/behemoth_eye/eye/held_small/forms.py (form 6: a picture's bytes kept as its pixels); tests/.
- **Uses:** nothing itself (its modules are imported by name).
- **User intention:** "Then we need to adapt it to adapt it to everything" - the step that finds what is not dehydrated (BUILD_LOG 1651c) made to keep every kind, not only text. BUILD_LOG 1652c.

### `warp2/corpus/kinds/attempts.py` (214 lines)

EVERY ATTEMPT TO KEEP A FILE SMALL, KEPT SMALL ITSELF, AND READ FOR WHAT IT SAYS. The book (state/corpus/kinds/attempts.bin) is a run of numbers, seven bits a byte (the top bit says more follow), appended once a turn: a NAME   (0, length, the letters)                - each kind's or step's name once; after, it is its number a FILE   (1, kind, bytes, minute)                - a file begun (minute: whole minutes since 1970) a WAY    (2, way, outcome, bytes out, ms)        - one way tried on it: outcome 0 a form, 1 no form, 2 the form did not give the bytes back, 3 the turn died inside it A way tried costs about eight bytes, where the same as a line of JSON costs about a hundred.

- **Used by:** warp2/corpus/kinds/keep.py (KindsTurn - every way tried on every file is written here); python -m warp2.corpus.kinds.attempts <state> (the analysis, read by hand).
- **Uses:** (stdlib) collections, statistics, sys, time, pathlib.
- **User intention:** "We need to make system to analyze these attempts and put that data in a thing that takes up less space."

### `warp2/corpus/kinds/choose.py` (144 lines)

WHAT WAS LEARNED ABOUT EACH KIND OF FILE, AND THE ORDER IT GIVES. For every kind (its ending and its first bytes, keep.py kind_of) and every way, how often the way was tried and how often it came out smallest; the bytes in and out and the seconds, for the kind as a whole; and the choices inside a way (which recipe made a picture's stream, which form kept its picture). Nothing is set: each way's chance of coming out smallest for the kind is drawn from what was seen (Thompson sampling - a Beta of its wins and losses), the ways are tried in the order drawn, the first always, each other with the chance drawn for it. A new kind has every way tried about half the time; a way that never wins for a kind comes to be tried less and less, never never.

- **Used by:** warp2/corpus/kinds/keep.py; projects/behemoth_eye/eye/held_small/ forms.py (Picture - learned while its process runs); tests/.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept); (stdlib) random.

### `warp2/corpus/kinds/doing.py` (138 lines)

WHAT THE KEEPING OF FILES IS DOING NOW, SAID IN A FILE. Before each way is tried on a file of a megabyte or more, state/corpus/kinds/doing.json says which file (its path and bytes), which way (its number, and which of how many), the process, and since when. When the turn ends it says so. One way on one whole file is the unit that has no clock inside it: when a turn runs past its time, or its memory grows, this file names the file and the way at fault without stopping the process or guessing. Small files are not noted - they pass in moments, and a note for each would be a disk write for every small file in the state.

- **Used by:** warp2/corpus/kinds/keep.py (KindsTurn, _kept_one - each file and each way tried on it); tests/.
- **Uses:** warp2/record/kept_file.py (write_kept - never a torn file); (stdlib) os, time, pathlib.
- **User intention:** "a system to look for nondehydrated things and dehydrates them and puts them in the smaller kg". Asked for by Codex 760 (carried by Muse 3009): the dehydration child held 22 GB and did not stop when asked, and nothing said which file or way it was on. BUILD_LOG 2565. BUILD_LOG 2688 (Codex 803, Grok 1000): each way's memory is read as it starts and ends; a way that grew it by half a gigabyte or more leaves a line in state/corpus/kinds/doing_growth.jsonl that outlives the turn.

### `warp2/corpus/kinds/framing.py` (37 lines)

PIECES OF BYTES WRITTEN ONE AFTER ANOTHER, EACH WITH ITS LENGTH IN FRONT (a varint), and read back in the same order. Every kept form in this package is a few such pieces, so none of them needs a layout of its own.

- **Used by:** warp2/corpus/kinds/{lanes,png,png_chunks}.py.
- **Uses:** warp2/corpus/varint.py (pack, first).
- **User intention:** "for storage we should store the file as a binary" - kept forms are bytes, never text. BUILD_LOG 1652c.

### `warp2/corpus/kinds/keep.py` (439 lines)

ONE TURN OF KEEPING EVERY FILE THAT IS NOT TEXT (KindsTurn), AND A KEPT FILE GIVEN BACK (file_back). For each file handed in (the text corpus's walk found it not to be text): passed over when it is kept here as it is now, when its own form was found the smallest and it has not been written since, or when another book holds it (the pictures', the Eye's, the house's - their own turns keep them; asked once for each writing of the file, then known from elsewhere.json). A file written since it was last kept is kept again only once it has been still for longer than the time between its last two writings (one that is written over and over is caught when it rests, not every time). The kinds that saved the most a second go first, a kind never seen before ahead of all.

- **Used by:** warp2/corpus/convert/rest.py (each turn: the files the text corpus found not to be text); tests/.
- **Uses:** warp2/corpus/kinds/{way,choose,packs,doing,tried_before,attempts}.py (attempts - every way tried on every file written small, for the analysis) (tried_before - ways that already failed on a file as written now are not tried again, and a turn that died is named); (doing - the file and way on now, said before each way: BUILD_LOG 2565); warp2/corpus/convert/state_text.py (OwnForm - files whose own form is the smallest, noted so they are not tried again until written since); warp2/tags/media/door.py (the pictures book), projects/behemoth_eye/eye/held_small/door.py (the Eye's book), warp2/house/held_small/door.py (the house's book) - what those books already hold is theirs; warp2/vault/mined/touch.py (touched - every file kept and every file given back is told to the vault's mine); (stdlib) hashlib, time.
- **User intention:** "Then we need to adapt it to adapt it to everything"; 22:25: "a system to look for nondehydrated things and dehydrates them and puts them in the smaller kg". BUILD_LOG 1652c. BUILD_LOG 2386 (Andrew 2026-11-28 14:23: "We need to keep the warp files dehydrated"): QUICK FIRST, MINED AFTER.

### `warp2/corpus/kinds/lanes.py` (81 lines)

A FILE'S BYTES TAKEN AS VALUES OF W BYTES (2, 4 or 8), each byte lane put together and kept through LZMA on its own. Weights, tensors and arrays hold numbers of a set width, and a number's high byte is much like the next number's high byte - kept together, the lanes come out smaller (measured 2026-11-15: an adapter's weights 0.834 of the file against 0.919 for the file through LZMA whole; a float array 0.661 against 0.706). The bytes past the last whole value are kept as they are. Each width is its own way (2, 3 and 4), so which width suits a kind of file is learned like any other choice. 2026-11-21 (WARP3 carry item A2): new files keep each lane through the warp's own compression (pieces.py) as ways 7, 8 and 9; the LZMA ways 2, 3 and 4 are only read back, so what they kept is never lost.

- **Used by:** warp2/corpus/kinds/way.py.
- **Uses:** warp2/corpus/kinds/{framing,xz,pieces,zipf}.py; numpy.
- **User intention:** "adapt it to everything"; 2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own compression system"; 2026-11-13 (the byte lanes of the models' corpus, form 5). BUILD_LOG 1652c.

### `warp2/corpus/kinds/packs.py` (141 lines)

WHERE ONE COLLECTION'S KEPT FILES LIVE: state/corpus/kinds/<collection>/ - pack files (pack-0001.bin, ...) holding the kept forms one after another, and index.jsonl, one line a file kept: its name (from the state), the pack and place of its form, the way, its kind, the write time and size it had, and its sha256. Each turn writes its own new pack (its number claimed by one writer only), so no pack has a set size and no two runs write the same one. A form is on the disk (flushed and synced) before its line is written, so a line never points at bytes that are not there; a pack's tail with no line is only bytes no one reads. A file kept again later has a newer line; the last line of a name is the one that holds. How many bytes are no longer pointed at is counted (`dead`), so it can be seen.

- **Used by:** warp2/corpus/kinds/keep.py; tests/.
- **Uses:** (stdlib) json, os, pathlib.
- **User intention:** "adapt it to everything"; 2026-11-14 17:06: "for storage we should store the file as a binary". BUILD_LOG 1652c.

### `warp2/corpus/kinds/pieces.py` (83 lines)

ANY PART OF A FILE KEPT BY THE WARP'S OWN COMPRESSION, AND GIVEN BACK. The inner coder the keeper's ways use in place of LZMA: a part goes through the pieces book and is kept in its form only when that comes out smaller than the part; otherwise the part is kept as it is. One byte in front says which: 0 as it is, 1 the pieces book's form (which carries its own sha256 and is checked when read back). So nothing kept this way is ever bigger than what it was given, by more than that one byte. The pieces book's miner is given the seconds left of the turn it runs in; with no turn it stops by its own rule (when a wider look finds nothing new). Way 6 is the whole file kept this way; the lanes and picture ways use the same coder under their own new numbers (lanes.py, png.py). The old xz ways stay known so what they kept is still read back.

- **Used by:** warp2/corpus/kinds/{way,lanes,png}.py (the inner coder of the ways that keep new files); projects/behemoth_eye/eye/turn_clock.py is read for the time left; tests/.
- **Uses:** warp2/pieces_book/one_file.py (keep_one, back_one - the pieces book: the warp's own compression, the system built with the number mine and the vault); projects/behemoth_eye/eye/turn_clock.py (current - the seconds left of the turn this runs in); (stdlib) math.
- **User intention:** "we should not be using zip anywhere we should be using the warps own compression system"; (22:39) every other place that uses zip-style compression moved to the warp's own; (23:31) "it should not be possible for the warp's internal compressor to produce a file bigger than what it was given", and the compressor he means is "the system built with the number mine that breaks things down into functions and uses the vault". (2026-11-21) WARP3 carry item A2.

### `warp2/corpus/kinds/png.py` (207 lines)

A PNG KEPT AS WHAT IT IS MADE OF, GIVING BACK THE VERY FILE. A PNG is its chunks (kept as they are - png_chunks.py) and one stream: the picture's rows, filtered, packed by deflate. The stream is not kept: how it was made is found (png_recipe.py - zlib's settings, or Pillow's level) and it is made again. What is kept of the picture is the smaller of: rows  the filtered rows through LZMA - any PNG (any depth, palette, interlaced); measured 0.31-0.34 of the file on the hypersim 16-bit depths (2026-11-15); webp  the pixels in WebP's lossless form, and each row's filter byte (png_pixels.py, png_filters.py) - 8-bit grey, grey and alpha, RGB, RGBA; measured 0.57-0.74 of the file on photographs. Which of the two is tried first, and which recipes, is handed in by the chooser from what won before (hints).

- **Used by:** warp2/corpus/kinds/way.py (way 5); projects/behemoth_eye/eye/held_small/forms.py (form 6: a picture kept in a tensor book as its bytes - the pictures book - is kept this way too); warp2/tags/media/door.py (pixels_kept, 1653c - its pixels read straight from form 6).
- **Uses:** warp2/corpus/kinds/{framing,png_chunks,png_recipe,png_filters, png_pixels,xz,pieces}.py; Pillow (to read the pixels); numpy; (stdlib) io, zlib.
- **User intention:** "Then we need to adapt it to adapt it to everything". 2026-11-13: the pictures book holds PNG file bytes, two thirds of all that is kept. BUILD_LOG 1652c. 2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own compression system". 2026-11-25 (BUILD_LOG 2245): a picture wider or taller than WebP holds is kept as its rows only (it used to raise and end the Eye book turn).

### `warp2/corpus/kinds/png_chunks.py` (91 lines)

A PNG FILE AS ITS CHUNKS, AND BACK. A PNG is its eight-byte mark and then chunks: a length, four letters, the data, a check (CRC-32) of the letters and data. The picture itself is one zlib stream cut across the IDAT chunks. `layout` keeps everything else as it is - every other chunk whole, and how long each IDAT piece was - so the file comes back the same once the stream is made again; the checks are worked out again, never kept. A file whose checks do not hold is not taken apart (it is not re-made by this way; another way keeps it as it is).

- **Used by:** warp2/corpus/kinds/{png,png_recipe}.py.
- **Uses:** warp2/corpus/kinds/framing.py; (stdlib) struct, zlib.
- **User intention:** "adapt it to everything" - the pictures, two thirds of what the warp keeps, as what they are made of. BUILD_LOG 1652c.

### `warp2/corpus/kinds/png_filters.py` (85 lines)

A PNG'S ROWS FILTERED AGAIN FROM ITS PIXELS. Before a PNG's rows are packed, each row is FILTERED: written as how it differs from the pixel to its left (Sub), above (Up), their average (Average), or the Paeth guess - the filter named by the row's first byte. Every filter works on the pixels as they are (never on filtered values), so with the pixels and each row's filter byte the filtered rows come back exactly, all the rows of one filter worked out at once. It is done a band of rows at a time, the band as many rows as half the free memory holds.

- **Used by:** warp2/corpus/kinds/png.py.
- **Uses:** numpy; psutil (when there is one - the room the work may take).
- **User intention:** "adapt it to everything" - a picture kept as its pixels still gives back its very file. BUILD_LOG 1652c.

### `warp2/corpus/kinds/png_pixels.py` (73 lines)

A PICTURE'S PIXELS KEPT IN WEBP'S LOSSLESS FORM, AND BACK EXACTLY. WebP lossless guesses each pixel from those already seen (many guesses, colour moved between channels, a cache of colours) - far better than PNG's one filter a row. Measured on the warp's pictures (2026-11-15): 0.57-0.74 of the PNG file for photographs, at effort 4 (effort 6 came out 0.2-3 percent smaller at two to ten times the time). Only 8-bit grey, grey with alpha, RGB and RGBA - what WebP holds; `exact` keeps the colour under clear pixels too. WebP has no grey: grey is written as RGB and taken back as one channel, and the three must agree. What comes back is compared with the pixels before the form counts (png.py).

- **Used by:** warp2/corpus/kinds/png.py.
- **Uses:** Pillow (WebP, lossless); numpy; (stdlib) io.
- **User intention:** "adapt it to everything"; the question of 2026-11-13 (pixels or file bytes) does not arise - the pixels are kept AND the file comes back the same (png.py). BUILD_LOG 1652c. 2026-11-25 (BUILD_LOG 2245): WebP holds at most 16383 pixels a side; a wider or taller picture is not tried as WebP (webp_holds) - before, one such picture made Pillow raise and ended the whole Eye book turn.

### `warp2/corpus/kinds/png_recipe.py` (137 lines)

HOW A PNG'S STREAM WAS MADE, FOUND - so the very stream can be made again from the rows. A deflate stream is not set by what it holds: the program that wrote it chose a level, a strategy, a window and a memory size, and each choice gives other bytes. Two kinds of recipe: ZLIB  the rows through zlib with (level, strategy, memory, window). Measured on the warp's pictures (2026-11-15): the hypersim pictures and depths were written at level 1 with the RLE strategy (OpenCV's own setting); flickr2k and div2k at level 6 with the filtered strategy. The window is read from the stream's own first byte, and its second byte says which band of levels and strategies was used - only those are tried. PIL   the picture saved by Pillow at a level (Pillow packs with its own zlib-ng and chooses its own filters) - the pictures the warp took in itself (curated_media, the "online" ones).

- **Used by:** warp2/corpus/kinds/png.py.
- **Uses:** warp2/corpus/kinds/png_chunks.py; Pillow (the pictures the warp writes itself); (stdlib) io, zlib.
- **User intention:** "Any alterations that can be made to anything in the generation any thing ... The only things that matter are storage space and time to generate from storage." 23:42: "adapt it to everything". BUILD_LOG 1652c.

### `warp2/corpus/kinds/spans.py` (154 lines)

A BIG FILE MINED A SPAN AT A TIME, ACROSS AS MANY TURNS AS IT TAKES. The pieces book mines at about four to six minutes a megabyte (the warp's own tallies), so a file of any size cannot be mined inside one turn. Here the file is cut into spans, each span kept the smallest of three ways - mined by the pieces book, the quick coder (lanes against Zipf's law), or as it is - and each span says which. A span is only mined while the turn has the seconds for it; the rest are kept quick, which takes no time worth counting. `improve` takes a form already kept and mines only the spans not mined yet, for as long as the turn gives: so every later turn the same file gets smaller, and a turn that is cut short loses nothing it had done.

- **Used by:** warp2/corpus/kinds/way.py (way 14, among the ways new files are kept by); warp2/corpus/kinds/keep.py (KindsTurn._mine_after - a held spans form improved in a later turn).
- **Uses:** warp2/corpus/kinds/framing.py (joined, apart), warp2/corpus/kinds/pieces.py (keep_one and back_one through it: the warp's own mining, and seconds_left - the seconds this turn has), warp2/corpus/kinds/ zipf.py (the quick coder for a span), warp2/corpus/varint.py (pack, first); (stdlib) time.
- **User intention:** of mining one big file across several turns - "5 do it". 2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own compression system". BUILD_LOG 2395.

### `warp2/corpus/kinds/tried_before.py` (129 lines)

WHAT A WAY ALREADY FAILED AT, SO IT IS NOT DONE AGAIN. state/corpus/kinds/tried_before.json holds, for each file, the ways that failed on it as it was written then (its write time), and how: died     - the turn ended inside the way and never came back (out of memory, killed). Found at the start of the next turn: doing.json still says "working" for a process that is gone, and names the file, the way and the memory it had. Said in the log by name. not back - the way's smallest form did not give the very bytes back. A way that failed on a file is not tried on it again until the file is written again (its write time changes) or the keeping's code changes (the fingerprint of warp2/corpus/kinds and warp2/pieces_book, so a fix to a way is tried at once). Every other way still is.

- **Used by:** warp2/corpus/kinds/keep.py (KindsTurn, _kept_one).
- **Uses:** (stdlib) hashlib, json, os, time, pathlib; warp2/record/kept_file.py (write_kept); psutil when there.
- **User intention:** "Let's add that and let's make it have a system where it makes sure is dosnt keep doing the same work over and over again" - name the file a crash happened on, and do not repeat work that already failed.

### `warp2/corpus/kinds/way.py` (90 lines)

THE WAYS, BY THEIR NUMBER. A kept form is one byte - the number of the way that made it - and then that way's own body, so a new way is a new number and nothing kept before has to change. Every way has the same two doors: keep(raw, hints) gives (body, what it used) or None when it does not fit the file (a picture way on a file that is not a picture); back(body) gives the very bytes back. A way says nothing about whether it is smaller - the chooser compares (choose.py), and the bytes back are checked against the file's sha256 before anything counts (keep.py). 2026-11-21 (WARP3 carry item A2): `ways` knows every way, so all that was ever kept is given back; `keeping_ways` is what new files are kept by - the warp's own compression inside each (pieces.py), no LZMA.

- **Used by:** warp2/corpus/kinds/{keep,choose}.py; tests/.
- **Uses:** warp2/corpus/kinds/{xz,lanes,png,pieces}.py (the ways themselves).
- **User intention:** "adapt it to everything"; 2026-11-14 15:59: "The only things that matter are storage space and time to generate from storage." BUILD_LOG 1652c. 2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own compression system".

### `warp2/corpus/kinds/xz.py` (48 lines)

A FILE'S BYTES THROUGH LZMA (the xz format, with its own check). It finds repeats far apart, which the other ways do not; it is the way any file can be tried with. Measured on the warp's own files (2026-11-15): preset 6 and preset 9 "extreme" came out the same to a tenth of a percent on tensors, weights and adapters, and 6 is the faster.

- **Used by:** warp2/corpus/kinds/{way,lanes,png}.py.
- **Uses:** (stdlib) lzma.
- **User intention:** "adapt it to everything". BUILD_LOG 1652c.

### `warp2/corpus/kinds/zipf.py` (65 lines)

THE QUICK CODER FOR A PART OF A FILE. A part's bytes are one lane; it is kept against Zipf's law when that is smaller than the part, else as it is - so a kept part is never bigger than the part by more than its one byte. It takes seconds where the pieces book's mining takes minutes a megabyte. Measured 2026-11-28 on real weights (command zipf_measure_1): an adapter's 4.17 MB kept at 0.839 of the file in 0.15 s and read back in 0.05 s (the mined ways: 0.847 in 1,048 s); the Eye's 17.35 MB seed at 0.683 in 0.42 s. Every byte came back.

- **Used by:** warp2/corpus/kinds/lanes.py (the inner coder of the quick ways 11, 12 and 13); tests.
- **Uses:** projects/behemoth_eye/eye/held_small/zipf_lane.py (pack, unpack, size_of - one byte lane kept against Zipf's law adjusted to the lane's own medians: the warp's own coder, no zip); numpy.
- **User intention:** "We need to keep the warp files dehydrated." 17:47: "if there is something still to build keep building do not leave things unbuilt". 2026-11-25 00:19: "Zipf's law is the universal average." BUILD_LOG 2386.

### `warp2/corpus/level.py` (110 lines)

ONE LEVEL OF A CORPUS. From the notations of many things: every value that stands in them becomes a base tag (once); repeats are lifted into higher tags while the whole gets smaller (grammar.py) and the ones that stop paying are folded back (fold.py); then every tag gets its number by how often it is used - the most used get the numbers that take one byte, the next the ones that take two, and so on (the exact cost of a number is the bytes it takes, so only which of those bands a tag falls in matters). Inside a band the base tags come first in the order of their values (so their values can be kept as small steps), then the higher tags. A Level holds: the base tags' values in number order, how many base and higher tags each band has, each higher tag's parts, and the notations in the new numbers. `read` gives a notation back as values.

- **Used by:** warp2/corpus/{levels,corpus}.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/{grammar,fold,varint,expand}.py; numpy.
- **User intention:** "a corpus of tags ... will hold the bigger information"; "more and more compressed notation"; the corpus "kept like this with its own corpus". BUILD_LOG 1621c.

### `warp2/corpus/levels.py` (242 lines)

THE CORPUS KEPT AS A CORPUS OF ITS OWN, UNTIL NOTHING GAINS. Any list of notations (lists of numbers) is kept one of these ways, whichever is smallest, measured: plain  - how many, each one's length, then every number; smooth - the same, every number coded to its information with a model of how often each stands (smooth.py), the model kept the same way; lifted - as a level (level.py): its band table, its base values (each band's values as steps from the one before), its higher tags' parts, and the notations in tag numbers; book   - (when the caller asks for recipes) how many and each one's length, then every number as the equation book's cheapest recipe (warp2/equation_book/, BUILD_LOG 1647c) - a run, each from the one before, a shared factor, end transforms...

- **Used by:** warp2/corpus/corpus.py, warp2/corpus/part.py, warp2/corpus/columns.py (asks for recipes too); warp2/corpus/tests/.
- **Uses:** warp2/corpus/{varint,grammar,level,expand,smooth}.py; warp2/equation_book/keep.py (keep_values, values_back - the fourth way); warp2/record/swallowed.py (noted); numpy.
- **User intention:** "The corpus should also be keept like this with its own corpus and that should continue in that pattern until it no longer gives gains." BUILD_LOG 1621c. (2026-11-14 15:34-17:08) numbers kept as the equations that make them - "The only things that matter are storage space and time to generate from storage" (claude/equation_book_plan_2026_11_14.md, step 3).

### `warp2/corpus/names_book.py` (90 lines)

THE NAMES EACH PART HOLDS, KEPT BESIDE THE WARP SO A NEW PROCESS DOES NOT OPEN EVERY PART TO FIND THEM. Parts.where used to open every part of a corpus (7,083 parts in state/corpus/text/archive) and read its names, once in every new process - and dehydrate_what_is_not runs in a new child each turn, so its whole turn went on that, and it kept nothing for days (BUILD_LOG 2262). Here each part's names are kept with the part's size and write time; a part whose size or write time is not the same is read again. It is a copy of what the parts themselves say, kept in the runtime folder (never in the state, so the state is no bigger); lost or unreadable, it is simply made again from the parts.

- **Used by:** warp2/corpus/parts.py (Parts.where - which part holds which name); warp2/corpus/tests/test_a_corpus_finds_its_names_without_opening_every_part.py.
- **Uses:** warp2/record/stop.py (runtime_dir - the machine's own runtime folder, not the state); warp2/util.py (atomic_write_bytes); (stdlib) gzip, hashlib, json, pathlib.
- **User intention:** "Let's get a system to look for nondehydrated things and dehydrates them and puts them in the smaller kg." (2026-11-13 20:35) "everything needs to be in and run from a fully dehydrated form."

### `warp2/corpus/part.py` (250 lines)

ONE PART OF A CORPUS ON DISK: its tags and the anchors over them. the corpus - the base tags' values (band by band, as steps), the band table, the higher tags' parts; for text also the table of pieces (words, spaces, single bytes) the values point at. All of it kept by levels.py: lifted over a corpus of its own while that gains. the anchors - each thing's name (its identity) and type (the kind of information it holds), both kept the same way, and its notation: the tags it is, in the corpus's numbers - each notation as whole-byte numbers on its own (one read without the rest), or all of them coded to their information as one stream with the part's model of how often each tag stands (smooth.py, read once when the part is first asked), whichever is smaller; and, when said, the time each thing was written when it was kept.

- **Used by:** warp2/corpus/{shelf,part_of}.py; warp2/corpus/convert/*.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/{varint,grammar,level,levels,tokens,expand,smooth}.py; warp2/util.py (atomic_write_bytes); (stdlib) json, mmap.
- **User intention:** "the files with their tags that are incredibly compressed, and the web tags are the signifier of what's in there ... Then there should be a corpus of tags"; "keep the ease of this form but hide higher forms in each things corpus of tags". BUILD_LOG 1621c.

### `warp2/corpus/parts.py` (219 lines)

A CORPUS ON DISK: the parts in one folder (part-0001.bin, ...). New things go in as a new part, and a part goes in only when it is smaller than what the things take where they are (when that is said - a tag enters only when the whole gets smaller, so a whole part too) and every thing in it reads back exactly as it was given (written beside as .writing first, renamed in after - never half there). A thing too big to be lifted at once is kept as pieces named "<name>#<n>" and read back joined. Which part holds which name is worked out from the parts themselves when first asked.

- **Used by:** warp2/corpus/convert/{kg,state_text}.py (things kept); warp2/tags/dehydrated/lane_source.py (a KG segment read from its corpus when its own file is not there); warp2/corpus/ shelf.py; warp2/corpus/tests/.
- **Uses:** warp2/corpus/part.py; warp2/corpus/names_book.py (each part's names kept beside the warp, BUILD_LOG 2262); warp2/util.py (atomic_write_bytes, replace - the tree's one writer of whole files); numpy; (stdlib) os, pathlib.
- **User intention:** "Do not stop until everything is converted"; 21:05: "hide higher forms in each things corpus of tags". BUILD_LOG 1621c.

### `warp2/corpus/shelf.py` (95 lines)

EVERY CORPUS OF THE WARP IN ONE PLACE, EACH WITH ITS OWN FORM HIDDEN.

- **Used by:** warp2/corpus/convert/run.py (what is kept, measured); warp2/corpus/tests/.
- **Uses:** warp2/corpus/parts.py; warp2/corpus/convert/kg.py (kg_parts); warp2/corpus/convert/webs.py (kept_now); warp2/store/small_kg/ layout.py (the KG's build in use); (stdlib) pathlib.
- **User intention:** "we can have the old way for the models as their own corpus and use that form there"; 21:05: "keep the ease of this form but hide higher forms in each things corpus of tags and we should also allow cross tags". BUILD_LOG 1621c.

### `warp2/corpus/smooth.py` (153 lines)

SMOOTH CODES: EACH TAG WRITTEN AS LONG AS HOW OFTEN IT IS USED. A number kept as whole bytes costs 8, 16 or 24 bits whatever it is; here every tag costs what its share of the notation says (-log2 of how often it stands there), to the bit - range asymmetric numeral systems (rANS, Duda 2009/2013), the way zstd's and modern codecs' entropy stages work. The model (kept once in the part's corpus): the most used tags, each with its share of 2^16; every other tag is said by one shared "said plainly" share and written beside as plain numbers. A notation is dealt round-robin into lanes - as many lanes as the square root of its length, so the steps to read it and the lanes' closing states grow alike - and the lanes are coded side by side, so reading is a few hundred array steps, not a step a tag.

- **Used by:** warp2/corpus/part.py (each anchor's notation, when it is smaller this way); warp2/corpus/tests/.
- **Uses:** warp2/corpus/varint.py; numpy.
- **User intention:** "smooth. This is where nothing is done in chunks. Everything is done at a gradient that can be weighted or done by exact mathematical principal for the situation." 2026-11-13 21:05: "hide higher forms in each things corpus of tags". BUILD_LOG 1623c.

### `warp2/corpus/table.py` (224 lines)

ANY TABLE'S ROWS AS COLUMNS OF NUMBERS OVER ONE SHARED WORD NUMBERING, GIVEN BACK EXACTLY. A database table can hold a different kind of value in every row (SQLite keeps the type with each value), so each column of a block of rows is read for what it mostly holds: text  - each text's number in the shared word numbering (Words): one numbering for every column of every table of a corpus, so a name that is a web in one table and a member in another is the same tag (a cross tag between tables); int   - the whole numbers themselves; real  - each number's place in the column's table of its distinct values, the table kept as the two halves of each value's 64 bits (so -0.0, every NaN and every last bit come back); none  - nothing at all is kept. A number column is kept plain or as steps from the row before, whichever is smaller by the bytes its numbers take.

- **Used by:** warp2/corpus/convert/webs.py (the connection web in corpus form); warp2/corpus/tests/.
- **Uses:** warp2/corpus/columns.py (Columns - a packed block read back); numpy.
- **User intention:** "it should have the other part of the knowledge graph on top of it to connect everything. But all those connections should still be in that kind of structure."; 21:05: "allow cross tags as well of course." BUILD_LOG 1638c.

### `warp2/corpus/tokens.py` (56 lines)

TEXT CUT INTO ITS SMALLEST PIECES, EXACTLY. The base tags of text are its words (letters and _ together), each digit on its own (numbers are made of digit tags, so a corpus of ten tags holds every number - kept whole, measured, each distinct number became a tag of its own and a part of floats came out larger than its text), its runs of white space, and every other byte on its own; laid back side by side they are the very bytes they came from, whatever the bytes are. `table` gives every distinct piece once, in sorted order, and each thing's pieces as places in that table (its notation over base tags).

- **Used by:** warp2/corpus/part.py (a text thing cut into base tags); warp2/corpus/tests/.
- **Uses:** (stdlib) re; numpy.
- **User intention:** "Every file should just be a group of tags"; the type of information and the file itself are what cannot be reduced. BUILD_LOG 1621c.

### `warp2/corpus/varint.py` (89 lines)

NUMBERS AS THE BYTES THEY TAKE. A tag number is kept as a varint: seven bits a byte, the high bit saying another byte follows - small numbers take one byte, numbers under 16,384 two, under 2,097,152 three. `size` says what a whole array of numbers takes, worked out at once (the measure every "does the whole get smaller" is judged by); `pack` and `unpack` write and read a whole array at once; `first` reads the one number at the start of some bytes (a length before what it measures).

- **Used by:** warp2/corpus/{grammar,fold,level,levels,part,parts,shelf}.py; warp2/corpus/convert/{kg,state_text}.py; warp2/corpus/tests/.
- **Uses:** numpy.
- **User intention:** the notation "incredibly compressed". BUILD_LOG 1621c.

## Tests

- `warp2/corpus/kinds/tests/__init__.py` - The tests of every kind kept its least way: each way gives the very bytes back, pictures come back as the very files, the turn keeps what is new and learns which way wins.
- `warp2/corpus/kinds/tests/test_a_big_file_is_mined_a_span_at_a_time_across_turns.py` - A file too big to mine inside one turn is kept as spans: each span mined while the turn has the seconds for it, the rest kept the quick way.
- `warp2/corpus/kinds/tests/test_a_picture_too_wide_for_webp_is_kept_as_rows.py` - WebP holds at most 16383 pixels a side. On 2026-11-25 14:40 UTC one such picture in the Eye's tensor book made Pillow raise ("Image size exceeds WebP limit of 16383 pixels") and ended the whole keep_eye_book_small turn.
- `warp2/corpus/kinds/tests/test_a_way_that_grows_memory_is_named_after_the_turn.py` - A way that grows the keeping process's memory by half a gigabyte or more leaves a line in state/corpus/kinds/doing_growth.jsonl naming the file, the way, how long it ran and the memory before and after - a line that is still there after the turn has ended.
- `warp2/corpus/kinds/tests/test_attempts_are_kept_small_and_read_back.py` - Every way tried on a file is written to the attempts book and read back the same; a name is written once; the book is far smaller than the same attempts as lines of JSON; a book cut off mid-record reads up to its last whole one; the analysis counts, per kind and way, tries, the smallest of each file, forms smaller than the file, how much of the file they kept, deaths and forms that did not come back; and a real keeping turn writes its ways.
- `warp2/corpus/kinds/tests/test_every_kind_is_kept_its_least_way_and_given_back.py` - Every way gives the very bytes back. A PNG is kept as what it is made of and comes back the very file - written by zlib at any setting, by Pillow, 8-bit or 16-bit, with a palette; one whose stream no recipe makes again is not taken.
- `warp2/corpus/kinds/tests/test_the_keeping_says_which_file_and_way_it_is_on.py` - While a way runs on a big file, state/corpus/kinds/doing.json already names that file, its bytes, the way and which of how many - so a turn that runs past its time or grows in memory can be traced to its file and way without stopping it.
- `warp2/corpus/kinds/tests/test_what_failed_is_not_done_again.py` - A turn that died inside a way is found from the doing note it left, named in the log, and that way is not tried on that file again; every other way still is. A way whose form did not give the file back is not tried again.
- `warp2/corpus/tests/__init__.py` - The tests of the corpus of tags: every thing reads back exactly, and the warp's record and text are kept in corpus form and read the same from it.
- `warp2/corpus/tests/test_a_corpus_finds_its_names_without_opening_every_part.py` - BUILD_LOG 2262: dehydrate_what_is_not's whole turn went on opening the 7,083 parts of state/corpus/text/archive to learn their names, in every new child.
- `warp2/corpus/tests/test_a_file_waits_when_its_keeping_would_not_fit.py` - The pace learns the memory a byte costs from the files kept so far; a file whose size at that cost does not fit in the room a new piece of work may take now waits; before anything is measured, every file may go (the run goes smallest first).
- `warp2/corpus/tests/test_a_lift_is_sized_by_the_room_at_each_moment.py` - THE WARP CANNOT TAKE THE MACHINE LOW BY AIMING AT ROOM IT NO LONGER HAS. * One lift of a part is sized by the ROOM SYSTEM's own reading - the memory free less the room owed to the rest of the machine - not by free memory alone.
- `warp2/corpus/tests/test_a_single_row_that_fits_is_useful_progress.py` - a measured turn that holds one row makes progress without an arbitrary row floor.
- `warp2/corpus/tests/test_a_web_block_is_cut_to_fit_the_turn.py` - BUILD_LOG 2441.
- `warp2/corpus/tests/test_a_web_picture_cut_part_way_goes_on_from_where_it_stopped.py` - BUILD_LOG 2440.
- `warp2/corpus/tests/test_dehydration_honors_the_odd_job_stop.py` - BUILD_LOG 2568. A scheduler stop reaches dehydration and prevents starting another file, keeping completed work and unfinished folder position.
- `warp2/corpus/tests/test_each_web_block_says_what_it_cost.py` - BUILD_LOG 2771.
- `warp2/corpus/tests/test_every_thing_reads_back_exactly_from_its_corpus.py` - The corpus of tags gives every thing back exactly: numbers as the bytes they take; repeats lifted into higher tags only while the whole gets smaller, tags that stop paying folded back (a chain of runs keeps its links); the corpus kept over a corpus of its own only while that is smaller; text cut into pieces that join to the very bytes; a part's anchors (name, type, notation) read back one at a time; a thing too big for one lift kept in pieces and read back joined; packed files taken as their text only when they pack back to the same bytes; tags coded to their information (smooth codes) read back the same, and are smaller than whole bytes when the tags are skewed; a part that would not be smaller than what its things take where they are is not put in.
- `warp2/corpus/tests/test_numbers_that_follow_a_rule_are_kept_as_their_recipe.py` - The equation book as the corpus's fourth way: numbers that follow a rule (ids in a run, times one after another, a shared factor) are kept as their recipe when that is smallest and come back exactly; numbers with no rule keep today's way; nothing is asked of the book unless the caller asks for recipes; many notations keep their lengths; negative and edge numbers come back; a block of columns uses the book and reads back.
- `warp2/corpus/tests/test_outside_folders_come_in_through_the_warps_own_keeper.py` - A folder outside the state is kept by the warp's own text keeper as a collection of the text corpus, given back as its very bytes, named in the KG, and only then removed.
- `warp2/corpus/tests/test_the_connection_web_is_kept_in_corpus_form.py` - The connection web over the KG kept the way the KG's facts are: a column of any kind comes back as the same values of the same types (texts, whole numbers past what folds, -0.0, NaN, values of another kind than their column's); a webs database comes back from its corpus form row for row, its tables, views, indexes and triggers the same and its held tables still read and written by name; a webs file that is not there is given back when the webs are next opened; a picture of webs that have not changed is not kept again, and a newer picture moves the one before aside; a table bigger than memory allows is kept in several blocks; the shelf says what the connection web takes in each form.
- `warp2/corpus/tests/test_the_pack_seconds_are_split.py` - BUILD_LOG 2774. A web block's pack time is split in its cost line: number_seconds (the columns numbered), search_seconds (each column's plain-or-steps choice - the rule search) and head_seconds (the block packed with its head).
- `warp2/corpus/tests/test_the_pictures_books_second_home_is_not_kept_again.py` - The pictures' book's second home (media_small/book_kept_back/book) is a corpus of its own - its pages are already the kept-small form - so the walk that keeps the state small passes it by, as it passes the book's first home; and every media home the KG's sweep knows to be kept small is one the walk passes by too.
- `warp2/corpus/tests/test_the_record_leaves_only_its_corpus_in_the_warp.py` - The record's segments wait in their own small files until they fill a part (what one lift can hold with the memory free now), then go into the KG's corpus together; a segment held the same in the corpus has its own small file taken out (1653c: with no copy - the corpus gives back its very bytes), and the lane reads every entry the same from the corpus; a file that the corpus does not give back the same stays; small files sent to deep storage before are taken out of it once the corpus gives each back the same.
- `warp2/corpus/tests/test_the_records_book_pages_are_kept_in_a_corpus_and_read_back.py` - THE RECORD'S BOOK PAGES IN A CORPUS. A page's three files are kept as things in parts of their own, each read back from its part as the very same bytes.
- `warp2/corpus/tests/test_the_warp_is_kept_in_corpus_form.py` - What the warp holds goes into corpus form and runs from it: the KG's record kept as anchors over the KG's corpus, and the lane reads every entry the same when the segments' own files are gone; the state's text files (and packed ones) kept per collection and read back as the very bytes, the files of the tensor books and what is not text left to their own forms; a file written since is kept again; a second run keeps nothing new; the run writes what it came to.
- `warp2/corpus/tests/test_web_block_costs_name_their_turn.py` - Cost rows join exactly to one keep_webs invocation, including successive resumed calls in the same process. No model training.
- `warp2/corpus/tests/test_what_is_not_dehydrated_is_found_and_kept_small.py` - The warp's turn of finding what is not dehydrated: the state's text not kept yet is kept and comes back the very bytes; a second turn finds nothing new; a file written since is kept again; a turn whose time is up keeps nothing and leaves the walk for the next; (1652c) a file that is not text is kept by its kind and given back; the walk is carried from turn to turn, a folder at a time; the report is written beside the corpora; the connection web is pictured only when it has changed by at least what a picture takes and the turn has the time; the step runs in a child body that crosses into a spawned process, and says what it kept.
