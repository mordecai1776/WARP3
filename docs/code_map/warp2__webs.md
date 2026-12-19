# `warp2/webs`

37 files of code (6,192 lines), 48 test files (4,003 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/webs/__init__.py` (18 lines)

The connection KG: several interconnected webs over the base (the store's dehydrated tags), assembled continually from use. Kept apart from the base in state/webs/ and rebuildable from the base and the use record, so anyone can rebuild it and get the same webs. See docs/KG_WEBS_PLAN.md.

- **Used by:** warp2/work/side/assemble_webs.py, warp2/store/context.py, warp2/run.py, warp2/work/loop.py (use is recorded after each unit).
- **Uses:** nothing itself — each file here is one small part.
- **User intention:** "the kg should be the base information stored in the form of dehydrated tags and then there is a connection kg above it that is in the form of several interconnected webs that continually self assemble from use."

### `warp2/webs/arbiter.py` (144 lines)

The rules that stop the models and the automations fighting. Every change the webs make — a member set apart, a fact offered to the base — is a decision passed through here first: 1. one writer each: only the web builder calls this; models only give verdicts, which come here as evidence with a level; 2. the stronger proof wins: Andrew 5 > a test 4 > a checked source or the measured outcome 3 > every model 2 > one model 1 > observed 0; 3. no change without new evidence: the same evidence never flips it; 4. a disagreement at the same level is not acted on by both: the old value stands, and the disagreement is kept and sent up (oracle); 5. flip-flops are counted; a thing that flips more than decisions usually do is frozen and sent to the oracle.

- **Used by:** warp2/webs/{use_webs,meaning_webs,task_trees,oracle,builder}.py.
- **Uses:** warp2/webs/home.py, warp2/webs/proof.py (the levels), warp2/store/store.py (the one door, for base facts).
- **User intention:** "we need to make sure that the models and the automations do not fight each other".

### `warp2/webs/builder.py` (167 lines)

One turn of assembling the connection KG, code first — once the old webs have been eaten (warp2/webs/eat_old.py), and after taking in what the old rules placed since the last turn: 1. the settings for this turn drawn from their record; 2. the research seeded, once; 3. the use links read and the use webs found again; 4. some tags read and the meaning webs found again; 4b. the connected web's pass moved on (warp2/webs/connect/); 5. the task-tree webs read, and what repeated in passed trees offered to the base through the arbiter; 5b. the practice webs: each code file's practices (BUILD_LOG 1075); 6. each member's proof labelled (the new ones, and as many old again); 7. the webs put in order; 8. one web tested by the oracle — the record first, the models only on what the record cannot tell. 9.

- **Used by:** warp2/work/side/assemble_webs.py (general training), run.py (`webs`), warp2/webs/tests/test_webs.py.
- **Uses:** warp2/record/locks.py (Lock — the one writer), warp2/webs/{settings,use_links,use_webs,meaning_webs,task_trees, proof,order,oracle,research_seed,eat_old,web_tags,part_times,practice,setting_costs}.py, warp2/webs/connect/passes.py, projects/behemoth_eye/eye/turn_clock.py.
- **User intention:** "how much of the upkeep can we automate ... make sure that the models and the automations do not fight".

### `warp2/webs/connect/__init__.py` (34 lines)

THE CONNECTED WEB.

- **Used by:** warp2/webs/builder.py (passes.turn), warp2/webs/reader.py (read.offer).
- **Uses:** nothing.
- **User intention:** "number one, is connect the webs ... The same correlates that happen between notions ... There are universal forms of these things, and that is what we're mapping out. The connections that happen between everyone, not just simple forms of small pathways." 01:56: recall every time it failed before (written up: claude/connect_the_webs_lessons_2026_11_15.md). 10:25: "get both of those done". BUILD_LOG 1654c.

### `warp2/webs/connect/counting.py` (88 lines)

The second half of a pass, one slice at a time: each thing's source is named (sources.py); a source already counted this pass is not counted again; for every new source, each notion it holds (its forms and loose tags held by two or more things; a count as its count) is counted once, and so is every pair of them. What the pass has counted is kept in the webs database, so the next turn goes on where this one stopped.

- **Used by:** warp2/webs/connect/passes.py.
- **Uses:** numpy, warp2/webs/connect/{slices,sources}.py.
- **User intention:** "The connections that happen between everyone, not just simple forms of small pathways" - a link is counted by the separate sources that show it. BUILD_LOG 1654c.

### `warp2/webs/connect/folding.py` (34 lines)

What a tag's text says about it: whether it is a word of the thing's own text (point: and phrase: tags - what a copy is told by), and whether it is one value of a running count ("tag:passed=1000"), which folds into the one notion it is a value of ("tag:passed=#").

- **Used by:** warp2/webs/connect/names.py.
- **Uses:** (stdlib) re.
- **User intention:** a count is a sequence - one notion and the rule that makes its values, not a new tag for every value. Measured 2026-11-15 03:50: one count was 3,702 tags on 2 things. BUILD_LOG 1654c.

### `warp2/webs/connect/forms.py` (122 lines)

UNIVERSAL FORMS, LIFTED LEVEL AFTER LEVEL. Tags held by nearly the same things always come together - the words of one sentence, one note copied into many things. Each level joins tags (and the forms the level before made) whose holders overlap closely enough, judged from their sixteen min-hashes: the first level only those that agree on all of them (held by the same things), each next level on one fewer, the last on three quarters - below which two notions are as much apart as together. A form's min-hashes are the least of its parts' (the min-hash of their holders put together), so the next level joins forms into forms. It stops at the first level that joins nothing - the level gave nothing back. Candidates are found in bands of two min-hashes (a pair agreeing in a band is compared on all of them), never every pair of tags.

- **Used by:** warp2/webs/connect/passes.py.
- **Uses:** numpy, warp2/webs/connect/tables.py (HASHES).
- **User intention:** "find the average bases to a point of resolution ... and do it all over again until there is no more gain"; 2026-11-15 02:14: "a nested form"; 01:43: "universal forms". BUILD_LOG 1654c.

### `warp2/webs/connect/hashing.py` (51 lines)

Sixteen marks for every number (a thing's or a tag's), worked out from the number alone (splitmix64 with sixteen different starts), so the same thing gets the same marks in every turn and every process. The least mark over a tag's holders is its min-hash: two tags held by nearly the same things share most of their sixteen (the chance one is shared is how much their holders overlap). Kept below 2^63 so SQLite holds them.

- **Used by:** warp2/webs/connect/{sketches,sources}.py.
- **Uses:** numpy, warp2/webs/connect/tables.py (HASHES).
- **User intention:** "When things are the same, they don't have to be repeated." BUILD_LOG 1654c.

### `warp2/webs/connect/links.py` (71 lines)

The end of a pass: every pair of notions that two or more separate sources hold becomes a link when they meet more often than chance would give - its PMI, log(n S / (n_a n_b)) over the S sources, is above nought. A tag on nearly everything (a filing label) meets everything as often as chance, so it links to nothing by the sum alone - no list is kept of what to leave out. Its strength, from nought to one, grows with both how far above chance it is and how many sources show it: pmi/(1+pmi) * n/(1+n). A notion that is with the other in three quarters or more of the sources holding the rarer one is PART of it - said inside the same statement (a sentence copied into many files), kept and marked, not counted as meeting. The links replace the last pass's links at once, and the pass's counts are cleared for the next.

- **Used by:** warp2/webs/connect/passes.py.
- **Uses:** numpy.
- **User intention:** "sometimes you think of dog and cleanliness in the same sense because your particular dog always hits the cleanliness box" - one dog is one source; what holds across many is the universal form. BUILD_LOG 1654c.

### `warp2/webs/connect/names.py` (64 lines)

What every name number in the webs' word table is, as arrays a slice can look up at once: whether it is a word of a thing's text, and the notion it folds into when it is one value of a count (that notion's own name is added to the word table the first time). Read once a turn.

- **Used by:** warp2/webs/connect/passes.py.
- **Uses:** numpy, warp2/webs/connect/folding.py.
- **User intention:** "The graph itself should be all dehydrated" - names are numbers; their text is read only to say what they are. BUILD_LOG 1654c.

### `warp2/webs/connect/passes.py` (152 lines)

THE CONNECTED WEB'S PASS, CARRIED FROM TURN TO TURN. A pass walks every thing's tags twice: first for the forms (each tag's min-hashes), then for the links (each source counted once). Each turn goes on from where the last stopped, a slice at a time, each slice sized by how fast rows were read so far and the time the turn has left - so a turn costs what it has time for, never the whole KG at once (the webs' turns once grew from 96 s to 4,048 s doing everything every turn - BUILD_LOG 914, 1328). When the forms are found they replace the last pass's forms; when the links are worked out they replace the last pass's links, and the next pass starts in the next turn. With no time given, a whole pass is done.

- **Used by:** warp2/webs/builder.py (one part of the webs' turn).
- **Uses:** warp2/webs/home.py (db), warp2/webs/connect/{tables,names, slices,sketches,forms,counting,links}.py; (stdlib) sqlite3, time.
- **User intention:** "connect the webs"; 01:56: remember what failed before. BUILD_LOG 1654c.

### `warp2/webs/connect/read.py` (76 lines)

WHAT A FOCUS IS CONNECTED TO. The focus's own notions (its tags, as the forms they are in) are followed along their links to the notions most strongly tied to them (meetings, not parts said inside the same statement), best first; each of those brings things that hold it, offered with the link's strength and named by it ("conn:<notion>"), so how much each connection helps the work is counted like a web's (warp2/webs/order.py). A count's values bring nothing - a count is not a meaning. Only names are read; nothing is expanded beyond what is asked for (`most`), and nothing is written.

- **Used by:** warp2/webs/reader.py (WebReader.offer).
- **Uses:** warp2/webs/connect/{tables,folding}.py; the webs' `term_n`, `name`, `connect_unit`, `connect_link` tables.
- **User intention:** "Why don't you have the system read directly from the KG and the compressed forms? ... And the connected web that leads over it. It's basically like a picture with an entire explanation book behind it." BUILD_LOG 1654c.

### `warp2/webs/connect/sketches.py` (52 lines)

The first half of a pass: every tag's sixteen min-hashes of the things that hold it, and how many hold it, taken in from one slice at a time (the least mark of the slice merged with the least so far - a min-hash of a union is the least of the parts' min-hashes, so a slice at a time gives exactly what all at once would). Values of a count are taken as their count (folded), so a count is one notion here too.

- **Used by:** warp2/webs/connect/passes.py.
- **Uses:** numpy, warp2/webs/connect/{hashing,tables}.py.
- **User intention:** "universal forms" - found from what the things hold, never listed. BUILD_LOG 1654c.

### `warp2/webs/connect/slices.py` (53 lines)

The next slice of things and their tags, after the last thing done, in the order of their numbers - as many rows as were asked for, but only whole things (a thing is never split between two slices; a thing with more tags than were asked for is read whole on its own).

- **Used by:** warp2/webs/connect/passes.py.
- **Uses:** numpy; the webs' `term_n` table (each thing's tags as numbers, warp2/webs/held_small.py).
- **User intention:** memory used in the moment, "not in chunks of time"; a slice is sized to the time the turn has left (passes.py). BUILD_LOG 1654c.

### `warp2/webs/connect/sources.py` (42 lines)

WHICH SOURCE A THING IS. A thing whose words are mostly (at least half) one form is a copy of that form: every copy is the same source, named by the form (an odd number). Any other thing is its own source, named by its words (an even number from the marks of its words added up), so two things with exactly the same words are one source too. A thing with no words is named by all its tags.

- **Used by:** warp2/webs/connect/counting.py.
- **Uses:** numpy, warp2/webs/connect/hashing.py.
- **User intention:** recall what failed before - the "your dog" failure: one source said many times taken for many agreeing (measured 03:20: one note copied into 1,357 things). Copies count once. BUILD_LOG 1654c.

### `warp2/webs/connect/tables.py` (72 lines)

The connected web's tables in the webs database, and the pass's place (which phase, how far, how fast rows were read) carried from turn to turn. Every name is a number from the webs' one word table (`name`), so nothing here repeats a text. connect_sketch - this pass: each tag's sixteen min-hashes of its holders and how many hold it (the forms are found from it); connect_unit   - the last finished forms: each tag held by two or more things, the form it is in, how many hold it; connect_seen   - this pass: the sources already counted; connect_df     - this pass: how many sources hold each notion; connect_pair   - this pass: how many sources hold both of two notions; connect_link   - the last finished links (both ends, strength, PMI, how many separate sources show it, and whether one end is nearly always said inside the other - part).

- **Used by:** warp2/webs/connect/{passes,read}.py.
- **Uses:** (stdlib) json.
- **User intention:** "The graph itself should be all dehydrated. All of it." BUILD_LOG 1654c.

### `warp2/webs/eat_old.py` (434 lines)

The new webs eat the old ones, keeping everything they held: 1. a copy of the old webs as they stand, in state/webs/old/: their rules and what feeds each, their last readings (webs.json), every thing's count of facts in each web, what crosses between webs, and the same-name meetings. Nothing is dropped; this is the record. 2. through the existing tag system first: every thing is hung off the category tag `tag:web=<name>` of each old web it has facts in (overgraph.carry), so the old grouping is ordinary tags the whole KG can search and the meaning webs read. 3. into the new webs: each old web becomes a web of kind "old", each thing a member with a strength that is its share of its facts in that web (so a thing mostly in one web belongs to it most); the crossings become connections between those webs; the same-name meetings become given links that never fade.

- **Used by:** warp2/webs/builder.py (waits for it, then keeps it caught up), warp2/run.py (`eat_old_webs`, run by EAT_OLD_WEBS.bat), warp2/webs/tests/test_eat_old.py.
- **Uses:** warp2/store/web_membership.py (the old webs' rules, and the two questions asked of the KG with them - read only; BUILD_LOG 1638c), warp2/store/overgraph.py (carry — the existing tag system), warp2/store/store.py (writing_many: the catch-up's tags under one hold), warp2/webs/home.py.
- **User intention:** "all the old webs need to get converted first with the existing tag system. The new should eat the old and gain all that it had in it in its connections ... we need to try to keep all the data that was stored in its structure."

### `warp2/webs/held_small.py` (148 lines)

THE CONNECTION LAYER HELD DEHYDRATED. Its three largest tables - which things are in which tag web (member), each thing's tags as last read (term), and each tag web's members as last written into the KG (web_noted) - wrote every name out in full on every row: measured 2026-11-10 on the live database (7.61 GB), 21.8 million member rows, 6.4 million term rows and 5.8 million web_noted rows of repeated text. Here every name is kept once, as a signature, in one table (`name`), and those tables hold only the names' numbers (`member_n`, `term_n`, `web_noted_n`). Under their old names they are read and written exactly as before - each is a view that gives back the names, with the writes turned into numbers on the way in - so nothing that reads or writes the connection layer has to change.

- **Used by:** warp2/webs/home.py (db - every connection to the connection KG).
- **Uses:** stdlib sqlite3.
- **User intention:** "The graph itself should be all dehydrated. All of it. Every piece, every part" (18:44): "two layers of it the raw and the connection which sits on top of it". (21:17): "Build it all in". BUILD_LOG 1506.

### `warp2/webs/home.py` (121 lines)

Where the connection KG lives: state/webs/ — one small database for the links, webs, members, readings and decisions, and the use record it is rebuilt from. None of it is the base: the store's facts are never here.

- **Used by:** warp2/webs/{proof,use_links,use_webs,meaning_webs,task_trees, order,oracle,arbiter,builder,reader}.py.
- **Uses:** warp2/webs/held_small.py (the largest tables held with every name kept once, BUILD_LOG 1506); warp2/corpus/convert/webs.py (the webs given back from their corpus form when their file is not there, BUILD_LOG 1638c); stdlib sqlite3, pathlib.
- **User intention:** clean — the layers kept apart.

### `warp2/webs/later_fit.py` (60 lines)

When several concepts are matched to ONE meaning web, their members join under that web one concept after another, and for a thing reached by two of them the later concept's fit stands (the order is fixed: bigger concepts first, smaller ones later). That can LOWER a thing's belonging: fit 1.0 through a big concept, then 0.4 through a smaller one. This counts it, and changes nothing: how many things were met again by a later concept, how many had their fit lowered, raised or left the same, the total drop and the worst single drop. Count only - no membership reads it. Whether the later fit or the larger fit should stand is a meaning choice; the counts are what it will be judged from.

- **Used by:** warp2/webs/meaning_webs.py (write - before each concept's members join a web).
- **Uses:** nothing beyond Python.
- **User intention:** "Do not change it yet. First count it, on a natural turn: how many members get lowered this way, by how much in total, and the worst single drop." BUILD_LOG 3070.

### `warp2/webs/meaning_webs.py` (807 lines)

The meaning webs, by Formal Concept Analysis: a web is the largest set of things that share exactly a set of tags. For the same tags there is one answer, so they are provable, not guessed. Only webs that hold at least the iceberg share of things are kept (a learned setting). Then, like Adaptive Resonance, a thing that shares only part of a web's tags joins it if the part is at least the vigilance (learned), with that part as its strength — so membership is a gradient, not in or out. Which web is more general than which is kept too, so the webs link. Tags are read a few at a time: as many new things as are known already plus one, and as many of the oldest again, so the work grows with the KG, never all at once.

- **Used by:** warp2/webs/builder.py.
- **Uses:** warp2/webs/home.py, warp2/webs/settings.py (iceberg, vigilance, name_bar), warp2/webs/order.py (carry), warp2/webs/arbiter.py (apart), warp2/store/overgraph.py (terms_of, read only), warp2/webs/web_tags.py (existing web tags keep their names); numpy (each tag's things as one number of bits, BUILD_LOG 2933); warp2/webs/new_web_split.py (what each new web is beside last turn's, BUILD_LOG 2953); psutil (the process's own memory after each step, BUILD_LOG 3008).
- **User intention:** "categorical separation" that is provable, with "settings that can be set".

### `warp2/webs/new_web_split.py` (285 lines)

Each meaning web found this turn whose name was not a meaning web's name last turn says what it is beside the old webs, by its tags: narrower      - it holds all of one old web's tags and more: a finer cut of that web (fewer things, more said of them); wider         - its tags sit inside one old web's tags: a more general web than one there already; joins         - every tag of it was in some old web, but no one old web held them all: it joins what was apart; some_new_tags - some of its tags were in no old web; all_new_tags  - none of its tags was in any old web. Beside it: its nearest old web (most tags shared), how many things the new webs hold that no old web held, and how many of LAST turn's new webs were found again this turn (a web found once and gone next turn is weather, not growth). One line per new web is kept in state/webs/meaning_new_webs.json; the record carries the counts.

- **Used by:** warp2/webs/meaning_webs.py (write).
- **Uses:** warp2/record/kept_file.py (the kept file is read and written only through it).
- **User intention:** "The concepts should fire in layers and they should feed into each other ... they should form trees that funnel into bigger concepts." Whether the webs grow by new meaning or by finer cuts of the old is asked of the record, not guessed (Muse 3778).

### `warp2/webs/oracle.py` (251 lines)

A web is a claim that its members belong together. The web whose record is least sure (the widest spread of how the work went) is the one to test, and its weakest member is the one that would most change the claim. The code asks first: the use record, when the member's own record and the web's are far enough apart to tell. Only when the record cannot tell is every model asked, each weighted by how often it was right before. The answer goes through the arbiter, so it can only stand if nothing stronger says otherwise (propose, find the case, repair). A model's answer is read by belongs()/said_in(): true/false or yes/no as booleans or words; any other shape is no answer.

- **Used by:** warp2/webs/builder.py.
- **Uses:** warp2/webs/home.py, warp2/webs/order.py (tallies), warp2/webs/arbiter.py (decide), warp2/webs/proof.py (levels), warp2/chat_learning/asking.py (ask), warp2/make/scoring.py (_objects), warp2/make/trust.py and warp2/make/ledger.py. asking.ask_why since BUILD_LOG 2242 (the reason a model gave nothing); (stdlib) time. asking.ask_why_id and warp2/house/residency.py (house_said) since BUILD_LOG 2250.
- **User intention:** "oracle driven actions".

### `warp2/webs/order.py` (195 lines)

The webs put in order for each kind of work by how much they helped it, counted two ways: when what they brought was GIVEN (found outside) and when it was DONE (made here). Each is a pass rate with its own count. How much each counts is its record: given knowledge leads at the start (by the learned given_lead), and done work takes over as its own record grows — a gradient, never a switch.

- **Used by:** warp2/webs/{use_links,oracle,builder,reader}.py, warp2/ui/webs_tab.py.
- **Uses:** warp2/webs/home.py, warp2/webs/proof.py (read), warp2/webs/settings.py (given_lead), warp2/webs/shared_counts.py (carry: how many of an old web's members each new web holds, BUILD_LOG 2934).
- **User intention:** "knowledge of what is given vs what if done in the warp" and webs that order themselves.

### `warp2/webs/part_times.py` (79 lines)

The clock of one webs turn. Each part of the turn (catch-up, use, tasks, patterns, terms, meaning, web tags, labelled, oracle ...) is timed, and its seconds go on the turn's receipt, so the next fix goes to the slow part, not a guess. While a part runs, a small note names it (state/webs/part_now.json). If a restart or a failure cuts the turn, the note is left naming that part, and the next turn's receipt says which part was cut and when it began — the lost work is named.

- **Used by:** warp2/webs/builder.py (turn), warp2/webs/tests/test_webs_turn_times_each_part.py.
- **Uses:** the standard library only.
- **User intention:** improve the warp, most valuable fix by cost per return; asked of Claude by Muse-784 (timing) and its question back (name the part a restart cut).

### `warp2/webs/practice.py` (493 lines)

The practice web: one web per code file, named practice:<file>, holding the file and the practices on it — Andrew's design words that guard it, builds on it that were undone (do not repeat) or proven by a test that failed on the old code, and the tree's own header rule. Each practice's member strength is its temperature on that file. A model handed the file (or a part of it, "file.py::name") is handed these through the context slice the webs already feed (warp2/webs/reader.py), and how its work goes is already counted per web (warp2/webs/order.py), so a practice web that does not help is read less.

- **Used by:** warp2/webs/builder.py (turn — the "practice" part), warp2/work/loop.py (Loop.tags_helped — PracticeUse.credit), warp2/webs/tests/test_the_practice_web.py.
- **Uses:** warp2/webs/practice_sources.py (AndrewsWords, BuildRecord, TreeRules, Neighbours), warp2/webs/home.py (db, folder, tick), warp2/webs/arbiter.py (offer_fact — the one door into the base; apart_set — what the oracle set apart), warp2/webs/proof.py (GIVEN); (stdlib) json, time, pathlib.
- **User intention:** "we need to figure out a way for the best practice for a code part in the warp to be obvious to models. Maybe we should make it a system or web in the kg." (design/research/PRACTICE_WEB.md)

### `warp2/webs/practice_sources.py` (444 lines)

Where each code part's practices come from — only the record, never made up (design/research/PRACTICE_WEB.md): * AndrewsWords — each test in design/tests/test_andrews_design.py: his words (the docstring) are the practice, the first check is the example, and the files it reads or imports are the parts it is on. Given; never voted out. * BuildRecord — the build log, read by the builders' own reader: a build a later one undid is a "do not repeat" practice on the files it named; a build that held and says its test failed on the old code and passed on the new is a proven practice, its tests the example. Each one's temperature on a file is that file's own record (how many of the builds on it held) times how recent the build is among the practices on that file — no set number.

- **Used by:** warp2/webs/practice.py (PracticeWeb — what the practice web is made of), warp2/webs/tests/test_the_practice_web.py.
- **Uses:** warp2/builders/entries.py (LogEntries — the build log, entry by entry), warp2/builders/marks.py (Undone — which builds a later one undid), warp2/integrity/discipline.py (REQUIRED — the header every file keeps), warp2/webs/proof.py (levels, origins); (stdlib) ast, hashlib, re, pathlib.
- **User intention:** "the best practice for a code part in the warp to be obvious to models. Maybe we should make it a system or web in the kg."

### `warp2/webs/proof.py` (75 lines)

How each thing in the base is known, and whether it was GIVEN (found outside: research, datasets, what Andrew said) or DONE (made here: the tree itself, built, proven, judged). Worked out from what is already recorded, never guessed, and each with how it can be checked again: 5 stated     — Andrew said it (a stated intention)      — the ask record 4 proven     — a test passed on these exact bytes, or code read it exactly 3 checked    — from a source whose bytes were kept       — re-fetch, compare 2 judged     — judged right by the models                — recount 1 one model  — one model's word                          — nothing 0 not known  — nothing says where it came from

- **Used by:** warp2/webs/{builder,order,arbiter,oracle}.py.
- **Uses:** warp2/store/store.py (read only), warp2/webs/home.py, warp2/tags/grounding.py (the one ladder every fact is graded on).
- **User intention:** "give the best result of having it have a provable base" ... "knowledge of what is given vs what if done in the warp".

### `warp2/webs/reader.py` (71 lines)

What the webs offer one focus: the other members of every web the focus is in, best web for this kind of work first, each weighted by how much that web helps and how firmly the member belongs - and things holding the notions most strongly tied to the focus's own across separate sources (the connected web, BUILD_LOG 1654c). Read only; writes nothing, so a slice is still a question and never an asset.

- **Used by:** warp2/store/context.py (the slice's "what its webs hold"), warp2/work/loop.py (made once and handed to the Context).
- **Uses:** warp2/webs/home.py, warp2/webs/order.py (lift); the practice webs (warp2/webs/practice.py) are read like any other; warp2/webs/connect/read.py (what the focus is connected to).
- **User intention:** the webs "self assemble from use" — and what they hold is what the next piece of work is handed first.

### `warp2/webs/research_seed.py` (163 lines)

The research behind the webs, put into the KG: each idea as a concept with its definition, the links to its sources, and what part of WARP it stands behind. It is GIVEN knowledge, and only one reader's word so far (proof level "one model"): its sources are named, not yet read, so a need is raised for each idea and the web lane looks it up. When a source's bytes are kept, the idea's proof rises to "checked" by itself. Written once: an idea already seeded is left as it is.

- **Used by:** warp2/webs/builder.py (its first turn), run.py (`seed_webs`).
- **Uses:** warp2/store/store.py (assert_fact — the one door), warp2/research/need.py (Needs), warp2/webs/proof.py (GIVEN).
- **User intention:** "ok lets get it in there and all of this reaserch to the kg".

### `warp2/webs/setting_costs.py` (305 lines)

What each webs setting value has cost in seconds of turn time. The settings learned only from how useful the links were, never from how long a turn ran, so a value whose turns ran for hours was drawn as often as a fast one. Now each turn's seconds are counted for every value that was in force, and the draw is priced by them, with a temperature (the median of the recent turns), not a bar: a value whose turns run at the usual length pays nothing, one whose turns run many times it is rarely drawn again. A turn a restart cut is counted too, as a lower bound and named as cut, so a cut never teaches that a slow value is cheap (Muse 3716). begin  - the values in force and when the turn began, kept in an open note; settle - at the next turn's start, the open turn counted: finished (the part note says ended) or cut (its last sign of life); price  - {setting: {value: factor 0..1}} for the draw.

- **Used by:** warp2/webs/builder.py (turn: settle, begin), warp2/webs/settings.py (choose: price), warp2/webs/tests/test_a_setting_pays_for_its_hours.py.
- **Uses:** stdlib json, math, os, statistics, time, datetime; warp2/webs/home.py (folder), warp2/record/kept_file.py (read_kept, write_kept).
- **User intention:** "settings that can be set and learn from actions"; (2026-10-24) temperatures, not bars.

### `warp2/webs/settings.py` (173 lines)

The webs' settings, each learned from the work that used it (Thompson sampling). Every setting has values to try. Each turn one value of each is drawn in proportion to how likely it is to be the best, from how the work went while it was in force. A value Andrew sets by hand in state/webs/settings_set.json is where it starts: it counts as if it had already worked a few times, and the work can still move it.

- **Used by:** warp2/webs/{use_links,use_webs,meaning_webs,order,builder}.py.
- **Uses:** stdlib json, random; warp2/webs/home.py (folder), warp2/webs/setting_costs.py (price).
- **User intention:** "settings that can be set and learn from actions".

### `warp2/webs/shared_counts.py` (120 lines)

How many members two sets share, for every set of one list against every set of another - only where they share any. Two ways give the same counts. BY MEMBER: each member is looked up once in the sets that hold it (quick when each member is in few sets). BY BITS: each set is one whole number whose bit k is member k, and two sets are met and counted in one step each (quick when the sets are large and each member is in many of them - the meaning webs: 933 webs, each thing in about 130 of them). Which way is taken is counted, not set: the one that takes fewer steps.

- **Used by:** warp2/webs/web_tags.py (_shared - how many members each group found this turn shares with each web already there); warp2/webs/order.py (carry - how many of an old web's members each new web holds); warp2/webs/tests/test_shared_members_are_counted_the_quicker_way.py.
- **Uses:** numpy (a set of members as one number of bits). BUILD_LOG 3064: a dict's keys view counts as a set (no member twice), so the meaning webs' `before`, now views, still go the quicker way.
- **User intention:** "It works in chunks of time and not in the moment and that can cost so much over time." (2026-12-13 21:54, to the Eye not being taught while the webs step holds the runner): "Then continue".

### `warp2/webs/task_trees.py` (121 lines)

Each make-cycle job's tree — task, plan, breakdown, parts, and what each stage looked up — kept as its own web, apart from every other. A new task never rewrites an old one (the task trees are separate, like options: a tree whose job passed is one reusable unit). What shows up together in two or more trees whose jobs passed is offered to the base as a pattern, "done, proven across N tasks" — the slow store learning from the fast one, and only from what repeated and worked.

- **Used by:** warp2/webs/builder.py.
- **Uses:** warp2/make/book.py (JobBook) and warp2/make/home.py (jobs), warp2/webs/home.py, warp2/webs/order.py (carry), warp2/webs/arbiter.py (offer_fact), warp2/webs/proof.py.
- **User intention:** "separation of task trees" and stock knowledge kept apart from what previous tasks did.

### `warp2/webs/use_links.py` (171 lines)

The use links: every time work settles, each pair of tags that brought its context moves toward how the work went — up when it passed, down when it did not — by how big a part both played. Every link fades a little with each settled unit, so what is not used goes quiet. A link is only made by work that passed; a failure can only weaken a link that is already there (the mistake sets the weight and is never the lesson). Every unit is also kept in state/webs/use.jsonl, so the links can be rebuilt from the start and come out the same.

- **Used by:** warp2/work/loop.py (Loop.tags_helped, after each settled unit), warp2/webs/{use_webs,builder}.py.
- **Uses:** warp2/webs/home.py, warp2/webs/settings.py, warp2/webs/order.py, warp2/tags/tree.py (each unit kept as tags).
- **User intention:** "a connection kg above it that is in the form of several interconnected webs that continually self assemble from use."

### `warp2/webs/use_webs.py` (173 lines)

The use webs: groups found in the use links' strengths. Leiden is used when it is there, because it proves every group it finds is connected. The fallback moves each thing to the group it is most tied to until nothing moves, then splits every group into its connected pieces, so the same promise holds either way. A web is a group, so one thing alone is not a web. Found again from the links every turn: the same links always give the same webs.

- **Used by:** warp2/webs/builder.py.
- **Uses:** warp2/webs/home.py, warp2/webs/settings.py (resolution), warp2/webs/arbiter.py (members set apart by the oracle), warp2/webs/eat_old.py (the old webs' links, given), warp2/webs/web_tags.py (existing web tags keep their names); igraph + leidenalg when they are installed (pip), else the small local-moving version below.
- **User intention:** webs "that continually self assemble from use."

### `warp2/webs/web_tags.py` (263 lines)

(2026-10-26, BUILD_LOG 696: match looks only at old webs a group shares a member with.) (2026-10-26, BUILD_LOG 701: note writes in turns of a few minutes, keeping what it wrote.) (2026-11-06, BUILD_LOG 1271: match may keep names at their own, lower bar - the name bar.) (2026-12-18, BUILD_LOG 3068: note reads one web's members at a time; the waiting count is made in SQLite.) Web tags, formed by use, in families: match — each group found this turn is matched to the web tags already there by how much they share; a group that shares enough (the learned vigilance) IS that web tag, kept under its own name with its change noted; a new web tag is made only when no existing one fits, and it is the child of the web it shares most with, if any — so the webs grow in families.

- **Used by:** warp2/webs/{use_webs,meaning_webs}.py (match), warp2/webs/builder.py (note).
- **Uses:** warp2/webs/home.py, the store's one door (web tags in the KG), warp2/webs/shared_counts.py (how many members a group shares with each web there, BUILD_LOG 2934).
- **User intention:** "web tags that should be formed in a sort of family structure where it forms new web forms only when needed and the rest are existing web tags with alterations noted. This should be done by use."

## Tests

- `warp2/webs/connect/tests/__init__.py` - Marks the connected web's tests as a package.
- `warp2/webs/connect/tests/test_a_held_webs_file_ends_the_connect_turn_not_the_webs.py` - 2026-12-11 01:48 UTC: another opener held webs.sqlite3 while the connect part wrote a slice; "database is locked" failed the whole assemble_webs turn (4 h 20 min) and every webs part after connect.
- `warp2/webs/connect/tests/test_the_web_connects_by_separate_sources.py` - The connected web on a small made KG: - a note copied into forty things is one form, and its copies are one source - so it links to nothing just by being copied; - dog and cat held together by six separate things (and each by other things alone) are linked, with six sources behind the link; - a filing label on every thing links to nothing (no list says so); - a running count's values fold into one notion; - a pass carried over many tiny turns ends with the same links as one whole pass; - the webs' reader offers what a focus is connected to, and a webs file with no connected web yet still answers.
- `warp2/webs/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/webs/tests/test_a_batched_catch_up_takes_the_same_rows.py` - The catch-up now takes things in 500 at a time (`_take_batch`, an edit made 2026-11-20 22:48 UTC with no test and no BUILD_LOG entry). Its own note says it makes the SAME rows as taking each thing alone (`take`).
- `warp2/webs/tests/test_a_carried_record_is_never_multiplied.py` - order.carry() hands an old web's use record to the new webs that hold its members. New webs overlap, so the shares could add up past 1 and the record grew every round until it overflowed (1e154; assemble_webs stopped, BUILD_LOG 1702).
- `warp2/webs/tests/test_a_catch_up_asks_which_edges_stand_at_once.py` - The old webs' catch-up asks the KG once per batch which tag edges already stand, instead of once per edge; the answer is the same as asking one at a time, and the facts written are the same.
- `warp2/webs/tests/test_a_catch_up_counts_standing_and_stated_edges.py` - The old webs' catch-up says, beside its seconds and pairs, how many tag edges it asked about ("asked") and how many already stood ("standing"), so its tags-per-pair rate is read beside the work it did.
- `warp2/webs/tests/test_a_catch_up_names_its_slow_part.py` - A catch-up of the old webs puts the seconds of each of its parts on its answer (so the receipt names the slow one), and says how far its taking-in has got while it runs.
- `warp2/webs/tests/test_a_drifted_web_keeps_its_name_under_a_strict_vigilance.py` - The name-keeping bar is its own learned setting, apart from the vigilance (the join bar), and never stricter than it. A web that only drifted keeps its name when this turn's vigilance draw is strict.
- `warp2/webs/tests/test_a_grade_off_the_ladder_is_not_a_grade.py` - A fact kept at a grade the ladder does not have (40, written before BUILD_LOG 2527) is graded by its own shape, never above Andrew's word, and labelling its thing does not stop assemble_webs with KeyError 40 (live, 2026-12-03 08:23 UTC).
- `warp2/webs/tests/test_a_huge_record_does_not_stop_the_oracle.py` - On 2026-11-17 assemble_webs stopped after 5050 s with OverflowError in oracle.spread(): a web's use record had grown past 1e154, and squaring the total overflowed.
- `warp2/webs/tests/test_a_setting_pays_for_its_hours.py` - A webs setting value whose turns ran for hours is drawn far less than one whose turns were quick, and a turn a restart cut is still counted - as a lower bound, named as cut - so a cut never teaches that a slow value is cheap.
- `warp2/webs/tests/test_an_oracle_line_carries_the_house_attempt_id.py` - The second half of request ids (BUILD_LOG 2250; the first half is 2249).
- `warp2/webs/tests/test_an_unchanged_web_under_a_new_id_is_counted.py` - The meaning turn's record counts, apart from every other new id, the webs whose exact member set stood before under another id ("cause 1"), so a web that only changed its name is told from one that changed its members.
- `warp2/webs/tests/test_each_new_meaning_web_says_what_it_is.py` - A meaning-webs turn says, for each web new this turn, whether it is a finer cut of an old web, a wider one, a join of old webs, or holds new tags; how many things no old web held; and how many of last turn's new webs were found again (BUILD_LOG 2953, Muse 3778).
- `warp2/webs/tests/test_eat_old.py` - The old webs eaten whole: copied as they stood; every thing tagged with its old webs through the tag system; each old web a new web whose members hold it by their share of facts; crossings and same-name links kept; stopping and running again carries on; what arrives later is caught up; and the builder waits until it is done.
- `warp2/webs/tests/test_meaning_before_is_a_view_of_standing.py` - The meaning webs' `before` holds each web's members as a VIEW of its standing row's keys, not as a second set of the same names (BUILD_LOG 3064): the runner held both copies through the whole meaning part (30.9 GB at write_rows on 2026-12-18; sets were 6.2 GB of its Python objects).
- `warp2/webs/tests/test_meaning_concepts_are_found_as_numbers_of_bits.py` - The webs step held the runner for 5 and 10 hours a turn (2026-12-12 and 2026-12-13), and no Eye lesson runs while it does.
- `warp2/webs/tests/test_meaning_counts_fits_a_later_concept_lowered.py` - When two concepts join the same meaning web, the later one's fit stands. The turn's record now counts how often that lowered a thing's fit, the total drop and the worst drop - and the join itself is unchanged.
- `warp2/webs/tests/test_meaning_counts_flip_back.py` - The meaning turn keeps its near-cut joined and left rows, and the next turn counts how many of them flipped back (left rows back, joined rows gone again), so a two-turn hold can be judged on the record.
- `warp2/webs/tests/test_meaning_counts_left_by_new_fit.py` - The rows that left a meaning web are counted by their NEW fit below the cut beside their OLD strength, as one overlap line, with the rows that left with no fit counted apart by kind and old band. Count only.
- `warp2/webs/tests/test_meaning_files_the_old_only_share.py` - The old-only rows are counted by the band their new fit fell to, apart from all leavers; the share old_only / (both + old_only) is filed each turn with its 95% range, and pooled over turns with the turn count.
- `warp2/webs/tests/test_meaning_flip_back_says_return_band.py` - The flip-back count says the band each returning row comes back in, so a row back near the cut (a flip) is not mixed with a row back far above it (a real change); joined near rows still held say the band they stand in.
- `warp2/webs/tests/test_meaning_says_its_row_totals.py` - The meaning turn's record says how many member rows stood before the turn, how many stand after, and how many stayed exactly as they were, so "rows joined" can be read as growth or as rows earned again.
- `warp2/webs/tests/test_meaning_says_why_a_web_was_rewritten.py` - The meaning turn's record says why each web that was not kept whole was rewritten: a new id, members that joined or left, or strengths that moved.
- `warp2/webs/tests/test_meaning_splits_churn_by_cut.py` - The meaning turn's record splits the changed rows (joined, left, moved) of webs that stood before by how far their strength sits from the vigilance, so churn near the cut can be told from churn far above it.
- `warp2/webs/tests/test_meaning_steps_say_their_memory.py` - Each step of a meaning-webs write says how much memory the process held after it (GB), beside its seconds - in the turn's record and on the live note - so the step that grows the runner (26 GB seen 2026-12-16) is seen.
- `warp2/webs/tests/test_meaning_strengths_are_shared.py` - The meaning webs' standing rows keep ONE float object per distinct strength (BUILD_LOG 3061): on 2026-12-18 read_standing grew the runner 7.9 -> 18.9 GB and gather_members to 26.6 GB, each row holding its own float.
- `warp2/webs/tests/test_meaning_write_times_each_step.py` - A meaning-webs write says how many seconds each of its steps took, so the step that makes the webs turn long (3,091 s in 15787) can be seen.
- `warp2/webs/tests/test_oracle_answers.py` - The oracle reads every shape a model's answer can come back in: a plain string, a list, "belongs" given as the word "false", or no usable answer at all.
- `warp2/webs/tests/test_shared_members_are_counted_the_quicker_way.py` - The webs step counted, member by member, how many members two webs share - 1,279 s (match_names) and 1,796 s (carry_order) of the 2026-12-13 turn, with 933 meaning webs and each thing in about 130 of them.
- `warp2/webs/tests/test_the_carry_tally_reaches_the_receipt.py` - Muse's check (1922/1924): each assemble_webs receipt shows what carry() handed on that turn - the largest share sum, how many old webs were scaled, and the record in and out - so it can be seen that no record is multiplied (BUILD_LOG 1702/1703/1704).
- `warp2/webs/tests/test_the_connection_layer_held_small.py` - A connection-layer database written the old way (every name in full on every row) is turned, when opened, into the form with every name kept once: every row reads back the same under the old table names, writes and deletes still work, a name written again keeps its number, and the file is smaller once its space is given back.
- `warp2/webs/tests/test_the_held_count_says_if_it_crossed_a_restart.py` - The "found again" count of last turn's new webs says whether the kept list came from this sitting or an earlier one, so in-sitting and across-restart holds are two lines, never pooled; a zero with no base is "not measurable this pass" (BUILD_LOG 2964, Muse 3791/3793).
- `warp2/webs/tests/test_the_held_line_is_on_the_note_with_its_restart_points.py` - The held line is printed on the turn's note a person reads, and each across-restart reading is kept as its own point with its base; base 0 is a named gap ("not measurable"), never a zero; no slope is drawn (BUILD_LOG 2965, Muse 3796).
- `warp2/webs/tests/test_the_meaning_standing_rows_are_read_once.py` - The meaning webs' standing rows are read once a write, not twice (BUILD_LOG 2949): read_standing took 2,745 s of the 2026-12-14 webs turn. The one read gives the same webs, members and order as the two did.
- `warp2/webs/tests/test_the_name_bar_keeps_its_best_recorded_value.py` - The name bar is not drawn fresh each turn: it takes the value with the best record so far and stays put on a tie, because a wrong name-bar value splits names and that does not undo next turn. Other settings still draw.
- `warp2/webs/tests/test_the_oracle_keeps_who_was_asked.py` - The oracle keeps, for each model it asked, the model's name, how long the ask took, and what came of it (yes, no, said nothing, no readable answer, or the error) - never the question or the reply text.
- `warp2/webs/tests/test_the_practice_web.py` - The practice web (BUILD_LOG 1075): Andrew's design tests become given practices on the files they guard; an undone build becomes a "do not repeat" practice and a build proven by a test that failed on the old code becomes a proven one, warmer when newer; the base takes as many new practices as it holds plus one each turn, through the arbiter; a practice no longer found is closed, not deleted; and a model's focus on a file, or on a part of it, is offered that file's practices.
- `warp2/webs/tests/test_the_webs_ask_the_kg_only_through_the_store.py` - The connection web reads the KG only through the store's own package: no file of warp2/webs asks the store's working view (its SQL table of facts) itself, so when the store answers its questions from the KG's corpus form the webs keep working with it.
- `warp2/webs/tests/test_web_note_in_turns.py` - That writing the webs into the KG (web_tags.note) stops when its turn's share of time is spent, keeps what it wrote, carries on next turn from there, and when it finishes ends exactly as the one-go note did: the same facts in the KG and web_noted equal to what the webs hold.
- `warp2/webs/tests/test_web_note_reads_one_web_at_a_time.py` - That the web note reads a web's members only when it comes to that web (a short turn reads only the webs it reaches), that its waiting count is still the members to join or leave over every web, and that a web no longer formed is ended and cleared from web_noted when the note finishes.
- `warp2/webs/tests/test_web_note_says_progress.py` - Muse-628 (2026-10-26): each 300-second turn of the web-tag note should say how far it got — webs done, webs left, members written, members still waiting — so a reader mid-run can tell a slow note from a stuck one.
- `warp2/webs/tests/test_web_tags_match_fast.py` - BUILD_LOG 696. assemble_webs grew from 4 min to 20 min to stuck (2026-10-26), inside web_tags.match, which compared every group with every old web. 1) match must not compare a group with old webs it shares nothing with.
- `warp2/webs/tests/test_webs.py` - The connection KG proven part by part: links grow only from work that passed and fade; the use webs are connected and come out the same with or without Leiden; the meaning webs are the formal concepts; the arbiter's rules hold; settings learn; given leads until done has a record; the research seeds once; a builder turn runs end to end; the context slice is handed what the webs hold.
- `warp2/webs/tests/test_webs_keep_each_name_once.py` - The webs turn holds one string per tag and per subject, however many rows name it (sqlite hands back a new str for every row; the turn took the runner to 12.5 GB private on 2026-11-01), and a meaning-webs write still runs end to end.
- `warp2/webs/tests/test_webs_turn_times_each_part.py` - A webs turn files each part's seconds on its receipt and names the slowest; a turn cut mid-part is named on the next turn's receipt.
