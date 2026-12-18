# `warp2/research`

16 files of code (3,262 lines), 18 test files (2,025 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/research/__init__.py` (15 lines)

Going and looking something up: when it is worth doing, what counts as having found it, and what a found thing is allowed to become.

- **Used by:** the loop, when a stated intention names something it does not know; the test suite.
- **Uses:** nothing at import time, by design.
- **User intention:** Research is need-gated and capped below certainty. Outside evidence informs; it never proves.

### `warp2/research/carried.py` (92 lines)

Research brought in from outside the warp — by Claude or a person — put into the KG in the same shape the warp's own research leaves: a finding (kind, question, summary, found_at), each source with its fields and "supports" the finding, each method as a concept the finding derives. One JSON file per batch in state/research_inbox/; a file beside it says it was carried in, so nothing is stated twice. Findings stay "not known" until the models' review passes them, like every finding.

- **Used by:** warp2/ask/taking.py (at the known point where what was asked for is taken, each pass).
- **Uses:** warp2/store/sureness.py (unjudged — a source is written at what its own grounding supports, the same as the warp's own research; BUILD_LOG 2510, which took the 700 out of look.py); earlier: warp2/research/look.py (MOST_CONFIDENCE — the same confidence a found source gets), warp2/util.py (atomic_write_bytes, now_iso, sha256_hex); stdlib json, pathlib.
- **User intention:** "store the research in the kg for later". (2026-09-23) "research should look up papers and put findings into the KG; look for what methods caused improvement". The fact lane keeps one writer: the loop.

### `warp2/research/fetch_ahead.py` (118 lines)

THE WAITING TAKEN OUT OF THE TURN. arXiv asks for three seconds between requests. A turn of the loop is often a few seconds long, so a turn that did the fetching itself read ONE paper, and three thousand four hundred papers named in the KG stayed unread (measured 2026-12-01). The waiting is not work and does not need a turn: this process does it, outside the loop entirely, and puts each paper on the shelf the moment it arrives. The runner stays the one writer of the KG - nothing here touches the store; it reads the list the step asked for and writes files. It stops when the list is done, when the shelf is told to stop, or when the drive has no room for the shelf to grow - never on a clock of its own. Each paper's answer is put down as it comes, so being stopped half way loses nothing; the step asks again next turn and it starts again.

- **Used by:** warp2/work/side/whole_papers.py (started by warp2/record/detached.py start_once, one at a time); run on its own as `python -m warp2.research.fetch_ahead <state>`; tests.
- **Uses:** warp2/research/papers_waiting.py (Waiting - the shelf, the measured pace, the room); warp2/research/whole_paper.py (WholePapers.each, ARXIV_SPACING); (stdlib) sys, time, pathlib.
- **User intention:** "it should keep all research papers and users intentions no matter what" - and (2026-11-09) long work "need visuals as they run", so every paper is said in the log as it lands. BUILD_LOG 2505.

### `warp2/research/governor.py` (390 lines)

Wheel-spinning detection, proven status granting, recency & frequency cooldowns, and extended related concept branching.

- **Used by:** warp2/research/look.py, warp2/research/wonder.py, warp2/work/sources.py, warp2/work/loop.py.
- **Uses:** warp2/store/store.py, warp2/settings.py, warp2/util.py.
- **User intention:** "We need a system to detect when it is 'spinning its wheels' then. The problem seems to be research and I can see why. We need a system that grants some research as generally proven. In that case we need to look into extended related concepts to try to help. If not needed it will fill out the kg if not then everyone learns.

### `warp2/research/grade.py` (105 lines)

What a finding is graded, and when that changes. A finding is written "not known" (warp2/research/look.py): nothing but a search stands behind it. When every model's review passes it, its facts — the finding, the sources behind it, the concepts drawn from it — are stated again as "checked". A grade is kept from a fact's first statement, so changing one ends the fact and states it again; the history keeps both.

- **Used by:** warp2/make/research_review.py (a finding that passes review is graded "checked"; the catch-up the first time it runs).
- **Uses:** warp2/tags/grounding.py (the ladder), the store.
- **User intention:** chose "grade after review": every finding, nonsense included, still goes to review and training, but until it passes it cannot outrank real knowledge in a model's context. "of course most are nonsense they go to training."

### `warp2/research/look.py` (646 lines)

Going and looking. Every source is checked before it counts, the bytes are kept by digest, and what comes back is a fact capped below certainty.

- **Used by:** the loop, through a `research` unit of work.
- **Uses:** warp2/research/need.py, warp2/record/evidence.py (the bytes that warp2/research/on_topic.py (how much a source is about its question, kept), warp2/tags/grounding.py (its writes graded by who is speaking), were actually read), warp2/store/store.py, warp2/settings.py, warp2/tags/apply.py (the research family, through store.applier).
- **User intention:** Outside evidence informs; it never proves. A finding is capped below the confidence a verification receipt reaches, and it is a fact like any other so it can be superseded, invalidated and explained.

### `warp2/research/need.py` (238 lines)

What a need is, where one may come from, and the shape a question must have before it is allowed to be asked.

- **Used by:** warp2/research/look.py, which only looks when one of these says to; the loop, which raises them.
- **Uses:** warp2/store/store.py; stdlib re.
- **User intention:** Need-gated. And the audit's line: the 220 intentions Andrew wrote come across; the 198,047 the machine invented do not. AMENDED 2026-09-07: "the need for research should come from literally everything." A need may now be raised about anything — the old rule let a need come only from a stated intention, which stopped the machine looking things up at the exact moment it knew least.

### `warp2/research/on_topic.py` (77 lines)

Whether a source is about the question it was found for. A word's weight is how rare it is among every question the warp has asked (inverse document frequency): words every question has — "what", "usual", "best", "practices" — weigh almost nothing, and the question's own subject weighs most. The share is how much of the weight of the question's distinctive words a source carries, 0 to 1. There is no list of words. Nothing is thrown away by it (Andrew, 2026-09-25: "of course most are nonsense they go to training"); the share is kept on the source.

- **Used by:** warp2/research/look.py (how much each source is about its question, kept on the source as a signal for review and training).
- **Uses:** stdlib math, re.
- **User intention:** "There is no list of junk words and there must not be one." 2026-09-25: "so are you saying that the amount of new thing was real" — measured that morning: 176 questions "answered", nearly all with papers on other subjects (hurricanes, foster care, the Bechdel test).

### `warp2/research/paper_forms.py` (71 lines)

A KEPT PAPER GIVEN IN THE FORM THAT IS WANTED. A paper is kept once, as its source text. From that one text any of these is made again when it is asked for, by rule, with nothing more kept: `source` (as the authors wrote it), `plain` (the words to read - the typesetting marks and notes to the typesetter taken off), `outline` (its headings in order), `parts` (each section with its heading). `sections` is the one cut the others share.

- **Used by:** warp2/work/side/whole_papers.py (a kept paper's parts); warp2/app/parts/library_reads.py (the form the user picks); tests.
- **Uses:** (stdlib) re.
- **User intention:** "we need to make sure that they are linked tagged and usable parts of the kg and are kept dehydrated and then compressed ... Then we need them to be able to be redone when the warp or the user wants them and in the form they want them in." BUILD_LOG 1830f.

### `warp2/research/papers.py` (108 lines)

Bounded academic abstract retrieval with citation provenance.

- **Used by:** warp2/research/look.py.
- **Uses:** public Crossref and arXiv APIs, Python standard library; warp2/research/whole_paper.py (link_of).
- **User intention:** Include academic research and papers in the running warp.

### `warp2/research/papers_waiting.py` (180 lines)

THE SHELF BETWEEN THE FETCHING AND THE WRITING. arXiv asks for three seconds between requests, and a turn of the loop is often shorter than that, so a turn that fetches reads ONE paper and the other three thousand wait for ever (measured 2026-12-01: 3,435 papers named, 1 kept whole). The waiting is not the machine's work and does not belong inside a turn. This is the shelf that lets them come apart: the step ASKS for the papers that are not settled, a process of its own fetches them at arXiv's own spacing and PUTS each one here as it arrives, and the step TAKES as many as its turn has time to write into the KG. Neither waits on the other. A paper's file is removed only once the KG has it, so a turn that ends part way loses nothing. The pace both sides read is measured, not set: the seconds a paper has really taken to write in, and how many the writer took last turn.

- **Used by:** warp2/research/fetch_ahead.py (the fetcher, which asks and puts); warp2/work/side/whole_papers.py (the step, which asks and takes); tests.
- **Uses:** warp2/record/kept_file.py (read_kept, write_kept - only a missing file is a fresh start, and every write goes whole under a temporary name and is moved into place); (stdlib) hashlib, shutil, time, pathlib.
- **User intention:** "it should keep all research papers and users intentions no matter what" - so the keeping cannot be bounded by how long a turn happens to be. BUILD_LOG 2505.

### `warp2/research/reliability.py` (58 lines)

HOW FAR A PIECE OF RESEARCH CAN BE RELIED ON WHEN THE WHOLE OF IT IS NOT HELD. `asking` is what a model is shown: what the source is, how much of it is held (its abstract or summary, not the paper), and what it is used to support. `answer_of` reads the model's degree (nought to a thousand, the KG's own scale for a score) and its reason out of what it said; a reply with no degree that can be read gives none - never a guess. `joined` is the degree all the models' answers come to (their mean) and every model's reason beside it.

- **Used by:** warp2/work/side/research_reliability.py (the turn that asks the models); tests.
- **Uses:** (stdlib) re.
- **User intention:** "lets add a degree of reliability to research when it is not the main source that we can get form all the models that touch it with a reason on the tag." BUILD_LOG 1845r.

### `warp2/research/sources.py` (308 lines)

Where a look can go. One small function per place, each answering the same shape — {"url", "title", "text", "source"} — and one gatherer that asks them all at once and spreads the budget across whoever answered. * PLACES — the list, academic first, so the evidence of a claim comes from the literature before it comes from an encyclopedia or a forum. * gather(question, most, seconds) — all of them together, each in its own thread with its own timeout; one that fails or is blocked is skipped without holding up the rest. Answers are kept one per place in turn, so ten places give ten points of view rather than ten results from whichever answered fastest. Nothing is invented: a place that answers nothing contributes nothing, and a record with no text is not evidence and is dropped.

- **Used by:** warp2/research/look.py (web_fetcher — every look the WARP takes), warp2/research/tests/test_sources.py.
- **Uses:** public APIs that need no key (Crossref, arXiv, OpenAlex, Semantic Scholar, Europe PMC, DOAJ, Zenodo, DataCite, HAL, PLOS, OpenLibrary, Stack Exchange, Hacker News, Wikipedia, Wikibooks); warp2/research/papers.py (Crossref + arXiv, kept as they were); (stdlib) concurrent.futures, json, urllib, xml.
- **User intention:** "They should all do internet research as well" — "The internet research should include academic sources and as many other sources as we can stuff in there."

### `warp2/research/weak_spots.py` (193 lines)

The eighth reason to look something up: what the warp is bad at. Two places say so — the gate's rules that refuse work most often, and the tasks the Eye tried and could not do. Each becomes a question, with a weakness from 0 to 1 (how often that rule refuses; how far the Eye is from getting it right). The weaker the spot, the higher its research is ranked, so the worst gaps are read about first. 2026-10-23: a third place — the decision points (state/decisions/) that have not graduated. Each is read from its own ledger: what the model said when asked, before it learned the outcome, against what the rule said, by Brier score. Weakness is the model's share of the two errors (a half when they are equal; near 1 when the rule is much closer), drawn toward 1 while the record is thin (n/(n+1)); a point with no rule to be measured against can never graduate, so it is fully weak.

- **Used by:** warp2/research/wonder.py (frontier_wonder — asked first), warp2/work/sources.py (unanswered_needs — the lift on a weak spot's research), warp2/work/research_lift.py (rerank keeps it).
- **Uses:** warp2/gate/checks.py (every Clause and the line it asks for), warp2/gate/scoreboard.py (fired / passed counts, read from the store), warp2/capability/notes.py (TaskNotes — how the Eye did at each task it tried).
- **User intention:** 2026-09-24: research "should be trying to add capability"; the system should "look for anything a model has been trained to do and try to get the eye to do it and take notes on how it does." 2026-10-16: "the self-improvement of the system itself should be the thing that improves those systems" (the decision points).

### `warp2/research/whole_paper.py` (244 lines)

THE WHOLE PAPER, OR A LINK TO IT. `link_of` says where a paper can be read whole (an arXiv paper's PDF; a DOI's own page), so a paper that is not kept whole always says where it is. `source_text` is how a whole paper is kept small: an arXiv paper is asked for as its SOURCE (the words the authors wrote - TeX, its lists of references - packed by arXiv), not as its PDF. The source is text, so it is kept the way the warp keeps text; a PDF is pictures of pages already packed tight, and this machine has nothing that reads one. A paper arXiv has only as a PDF is left as its link. WholePapers fetches a list of papers inside the turn's time, never asking arXiv more often than it allows, and hands back each one's text or why there is none.

- **Used by:** warp2/research/papers.py (link_of - the link kept with every paper found); warp2/work/side/whole_papers.py (WholePapers - the fallback fetch inside a turn); warp2/research/fetch_ahead.py (WholePapers.each - the fetching outside the turn); tests.
- **Uses:** pypdf (PdfReader - only when a paper is a PDF); (stdlib) gzip, io, json, tarfile, time, urllib.request.
- **User intention:** "Let's change the system to where if it doesn't keep the whole paper it keeps a link to it. With the ratios we have been getting on text data we should be able to handle keeping the whole paper now. We just have to be smart about how we keep it." BUILD_LOG 1800p.

### `warp2/research/wonder.py` (419 lines)

Two reasons to go and look something up: the loop is stuck, or the loop has nothing else to do.

- **Used by:** warp2/work/loop.py — when it gives up on a unit, and when a pass closes nothing.
- **Uses:** warp2/research/need.py (raising a need is how looking happens), warp2/work/queue.py through the store, warp2/settings.py, warp2/research/weak_spots.py (what the warp is bad at — asked first), warp2/store/store.py (said_now_of - who has which name, two columns).
- **User intention:** "It should be able to do research about anything it is stuck on or has the free time to do." Before this, a need was only raised when a person asked or when an intention was missing. So the machine could fail at the same thing five times and never once go and read about it, and could sit with an empty queue doing nothing at all. Principles: Adaptive — being stuck is a reason to learn, not a reason to stop.

## Tests

- `warp2/research/tests/__init__.py` - Makes the research tests a package. Empty on purpose.
- `warp2/research/tests/test_a_decision_point_that_lags_is_a_weak_spot.py` - Open item h (2026-10-23): a decision point that has not graduated is a weak spot, so self-improvement can make a project of it. A point whose model has beaten its rule is not; a point with no rule to be measured against is fully weak.
- `warp2/research/tests/test_a_paper_is_kept_whole_or_says_where_it_is.py` - Links for arXiv and DOI papers; a packed source folder, a packed single file and a PDF read as they should be; a turn (the network stood in for) gives every paper its link, keeps an arXiv paper whole in the evidence, leaves a PDF-only one and a DOI one as links with the reason, does not fetch a settled paper again, and the Library shows the whole text.
- `warp2/research/tests/test_a_settled_question_is_not_asked_again.py` - Raising a question that was already answered or set down does not open it again — it keeps its state, so it is not looked up again. A new question opens as always.
- `warp2/research/tests/test_alternatives_research.py` - Tests that WARP explores alternatives of any work performed and populates the Knowledge Graph with alternate architectures, methods, and concepts.
- `warp2/research/tests/test_carried_research.py` - Research dropped in state/research_inbox/ is stated once, in the shape of the warp's own findings, and never again.
- `warp2/research/tests/test_each_question_has_its_own_budget.py` - Each question gets its own lookups: one question about a file spending its budget does not stop another about the same file. A refusal to look (cooling down) is not a try.
- `warp2/research/tests/test_governor.py` - Regression checks for bounded, useful research.
- `warp2/research/tests/test_grade.py` - A finding is written "not known", every source is kept with how much it is about the question, and a review that passes raises the finding, its sources and its concepts to "checked"; the catch-up grades what was written before by what its review said.
- `warp2/research/tests/test_kg_research_expansion.py` - Tests that research actively populates the Knowledge Graph with structured concepts, summaries, and functional definitions, and that the system proactively explores the knowledge frontier.
- `warp2/research/tests/test_looking_things_up.py` - Research held to four things: a need may only come from a stated intention, a question must be one, every source is checked, and a finding can never stand as high as a proof.
- `warp2/research/tests/test_models_say_how_far_research_can_be_relied_on.py` - A model's reply is read (a degree and a reason, or none - never a guess); over three turns two stand-in models are each asked once about a source left as its link, shown its abstract and what it supports; each answer is a judgement with its reason; when both have said the source carries the degree they come to and both reasons; a paper kept whole is not asked about.
- `warp2/research/tests/test_open_needs_are_read_from_the_needs_alone.py` - The open needs are found from the needs said to be open alone, not from the state of every thing: the same needs as the old way (every thing's newest state, kept when it is open and the thing is a need), in the same order - with a need answered after it was open left out, a need opened again kept, and other things with an "open" state left out.
- `warp2/research/tests/test_papers.py` - Provider failure, metadata and budget regression coverage.
- `warp2/research/tests/test_papers_are_fetched_outside_the_turn.py` - THE WAITING IS OUT OF THE TURN.
- `warp2/research/tests/test_reading_when_stuck_or_free.py` - Two reasons to read, held to what they promise: being stuck raises a question about the thing it was stuck on, free time raises a few about open work nothing has looked into, and neither asks the same thing twice.
- `warp2/research/tests/test_sources.py` - #124 — a look goes to many places at once: the budget is spread one answer per place in turn rather than filled by whichever answered first, a place that fails is skipped without taking the others down, and a record with no text is not evidence.
- `warp2/research/tests/test_the_most_on_topic_sources_are_kept.py` - A look asks for more than it keeps and keeps the sources most about its question; the asking words of a common-problem question are not searched.
