# `warp2/store`

84 files of code (18,920 lines), 65 test files (8,797 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/store/__init__.py` (16 lines)

The store — what WARP3 knows, held as facts and projected into something queryable. Empty of imports so one module of it can be used without loading the rest.

- **Used by:** the test suite; later, every piece that asks what WARP3 knows.
- **Uses:** nothing at import time, by design.
- **User intention:** The deepest defect in the 2026-08-27 audit was here: ~1.7 KB per fact and 105 GB of state that the system could not act on. This is rebuilt from the research, not ported.

### `warp2/store/action/__init__.py` (27 lines)

Action memory: many small procedural micro-graphs, one per action, pulled together through the tag network the store already has. Split into the smallest parts that stand alone — an edge, a graph, a position, a tag bridge, separation, induction, motifs, a validation gate, persistence, seeds, and the coordinator that holds them.

- **Used by:** warp2/store/procedural.py (the one public door), and through it warp2/store/context.py, warp2/work/loop.py, warp2/run.py.
- **Uses:** nothing at import time, by design — one part of the action memory can be used without loading the rest.
- **User intention:** "There should be a lot of small ones for actions not just one big one and we will pull the small ones together with the kg." And: "look for papers on things that are like the current system and try to get the best of what the new graph type can give us and keep what the old one does for us while we keep the goal of consolidation of knowlage in the best usiable form." And: "take a note of the splitting of graphs to what we have and try to have common web tags and have the others as degrees of sepration and have that branch off like the action paths do.

### `warp2/store/action/answers.py` (75 lines)

A model giving an answer is an action. Each kind of answer — a judge's judgement at a level, a check job, the work a maker put up for judging — has its own small action graph: give the answer, then it is accepted or it is not. Every graded answer is one outcome on that graph, with the faults as the words the failures are made of, so the action web learns which ways each action fails and how often it succeeds. Kinds the loop already records (build, test, repair and the rest with a graph of their own) are left to the loop, so nothing is counted twice.

- **Used by:** warp2/train/outputs_web.py (every graded answer is also an action taken, and its outcome goes into the action web).
- **Uses:** warp2/store/action/graph.py (ProceduralGraph), the procedural memory the loop holds (warp2/store/procedural.py — register, get, record_outcome).
- **User intention:** "most of these are actions they should fill out the action web should they not?" And 2026-09-10: "There should be a lot of small ones for actions not just one big one and we will pull the small ones together with the kg."

### `warp2/store/action/edge.py` (171 lines)

One procedural transition: (source, relation, target) with the situational metadata a worker needs — when it applies, how to proceed, what has gone wrong here before — and the counters that let the rest of the layer decide anything about it without a knob.

- **Used by:** warp2/store/action/graph.py, induction.py, motifs.py, validation.py, memory.py.
- **Uses:** warp2/store/action/terms.py.
- **User intention:** Adaptive over hard limits: "instead of hard limits there should be a design to make the need to have said limit not exist." So this edge has no learning rate and no weight ceiling. Its confidence IS its record — the posterior mean of what happened — which is bounded by arithmetic rather than by a clamp, moves in a smooth gradient rather than in steps, and needs nobody to choose alpha.

### `warp2/store/action/graph.py` (359 lines)

One small procedural micro-graph: the steps of a single action and the transitions between them. It holds no position of its own — where any particular piece of work has got to lives in position.py — so one graph can be read by many workers at once without them treading on each other.

- **Used by:** warp2/store/action/{memory,seeds,induction,motifs,validation, separation,persist}.py.
- **Uses:** warp2/store/action/edge.py, warp2/util.py.
- **User intention:** "ONE WRITER PER LANE." The version that shipped on 2026-09-10 kept a single mutable `active_node` on the shared graph and advanced it from whichever work item settled last, so two interleaved `test` items each moved the other's cursor. That is the same defect class as the 118 subject/attribute pairs with two live answers. A graph is a map; a map does not remember where you are standing.

### `warp2/store/action/guidance.py` (111 lines)

Turns the step a piece of work is standing on into the lines a worker reads: what may come next, when each applies, how to go about it, what has gone wrong here before, and how far the rest of the neighbourhood is.

- **Used by:** warp2/store/action/memory.py.
- **Uses:** warp2/store/action/{graph,motifs,separation}.py.
- **User intention:** Consolidation "in the best usiable form" — so the compressed form is never what a worker is handed. What is near arrives in full, what is further off arrives as the words it is about, and what is further still arrives as a count. A lifted motif is expanded here, on the way out, which is why lifting it cost nothing to understand.

### `warp2/store/action/induction.py` (117 lines)

Proposes splitting a transition that keeps failing, putting a checking step in the middle. What the check is FOR is derived from what the failures on that transition have in common and the successes do not. User intention (Andrew, 2026-09-08, about CENTERING_IMAGE, and it is a rule about this system too): "There is no list of junk words and there must not be one." The procedural layer that shipped on 2026-09-10 decided where to split by testing whether a failure contained "syntax", "parse", "import" or "contract". That list can only ever name the failures somebody already thought of, and the failures worth splitting on are the ones nobody has. So there is no list here: the words come from the failures themselves, through the same tokenizer the tag network uses, and the split is named after whichever word most separates failing runs from passing ones.

- **Used by:** warp2/store/action/memory.py.
- **Uses:** warp2/store/action/{graph,edge,terms}.py.

### `warp2/store/action/memory.py` (462 lines)

Holds the small action graphs, hands their guidance to whoever is working, takes outcomes back, and runs the periodic tidy that consolidates them.

- **Used by:** warp2/store/procedural.py (the one public door), and through it warp2/store/context.py, warp2/work/loop.py, warp2/run.py.
- **Uses:** warp2/store/action/{graph,position,tags,separation,induction, motifs,validation,persist,seeds,synthesis,guidance}.py, warp2/store/store.py, warp2/record/evidence.py, warp2/settings.py.
- **User intention:** "There should be a lot of small ones for actions not just one big one and we will pull the small ones together with the kg." "keep the goal of consolidation of knowlage in the best usiable form." The coordinator is thin on purpose: every decision it makes belongs to one of the parts beside it, and it does the joining. That is what makes each of those parts testable on its own.

### `warp2/store/action/motifs.py` (439 lines)

Finds the runs of steps that repeat across separate actions, stores each such run once as a shared motif, and leaves every occurrence holding only what makes it different. The procedure itself is untouched — what shrinks is what has to be stored and read to know it.

- **Used by:** warp2/store/action/memory.py.
- **Uses:** warp2/store/action/{graph,edge,tags,terms}.py, warp2/util.py.
- **User intention:** "take a note of the splitting of graphs to what we have... We will do this to reduce what is actualy there as a form of compression of data." Where it comes from: SkillZip (arXiv 2608.05604, 2026) mines recurring procedural motifs across a skill library and replaces them with dictionary entries, 3.46x smaller, admitted only when interface, execution closure and verifier reachability survive — 99.2% dependency preservation, 98.7% verifier reachability.

### `warp2/store/action/persist.py` (281 lines)

Writes a micro-graph to the store only when it has actually changed, under a fixed set of attributes, and cleans up the attributes the first version of this layer left behind.

- **Used by:** warp2/store/action/memory.py.
- **Uses:** warp2/store/action/{graph,tags}.py, warp2/store/store.py, warp2/record/evidence.py.
- **User intention:** The store appends a row for every assertion, identical value or not. The version that shipped on 2026-09-10 called `save_to_kg` from `record_outcome` — that is roughly seven rows plus a fresh whole-graph evidence blob on EVERY settled pass, to move one counter. At the measured 51 ms per append on this OneDrive tree that is real time out of every pass, and a new blob each time. It is the same shape of cost as the projection that replayed 328,250 entries on every store open.

### `warp2/store/action/position.py` (67 lines)

Where each piece of work has got to in the action it is performing. Held per work item, never on the graph, and never written to the store.

- **Used by:** warp2/store/action/memory.py, and through it warp2/work/loop.py.
- **Uses:** nothing.
- **User intention:** "STANDING RULE: one writer per lane." A shared cursor on a shared graph is two writers on one lane wearing a different hat. This file is the lane split: the map is shared and read-only, the cursor is private to the job. It is deliberately NOT persisted — where a job had got to expires when the job does, and a store that keeps things which expire on their own is the store that grew to 105 GB.

### `warp2/store/action/seeds.py` (230 lines)

The micro-graphs WARP starts with, one per action it already performs, and the links between them. Everything after this is learned.

- **Used by:** warp2/store/action/memory.py.
- **Uses:** warp2/store/action/graph.py.
- **User intention:** "There should be a lot of small ones for actions not just one big one." Two things changed from the seeds written on 2026-09-10: 1. TAGS ARE PLAIN WORDS. They were `tag:test`, `tag:ast` — strings shaped like the tag network's addresses but never declared in it, which every `is_term` check in the system read as a term. A word here becomes an address in exactly one place (tags.py), through the overgraph's own `carry`, so it is declared, searchable and shared with the facts. 2.

### `warp2/store/action/separation.py` (199 lines)

How far apart two steps of two different actions are, measured over the shared tag addresses rather than over edges of their own. Common addresses are the near ones; rarer addresses branch off behind them, and what is offered into a context slice thins out with distance.

- **Used by:** warp2/store/action/{memory,motifs}.py, and through memory the context slice a worker is handed.
- **Uses:** warp2/store/action/{tags,terms,graph}.py.
- **User intention:** "have common web tags and have the others as degrees of sepration and have that branch off like the action paths do. We will do this to reduce what is actualy there as a form of compression of data." Where it comes from: TagRAG (arXiv 2601.05254, 2026) builds tag chains as a DAG and retrieves along the chain instead of traversing the whole graph — 14.6x cheaper to build and 1.9x faster to read than community detection. WARP already had the chain: the overgraph's `derives` walk IS it.

### `warp2/store/action/synthesis.py` (134 lines)

Turns a newly discovered skill into a starter micro-graph, using the skill's own practice steps as the steps and its prerequisites as the links to the actions it depends on.

- **Used by:** warp2/store/action/memory.py, and through it warp2/work/loop.py where skills are discovered.
- **Uses:** warp2/store/action/{graph,terms}.py.
- **User intention:** "it should be training on and looking for new skills the same way it should be always be doing that for code that part should always be trying to expand its abalities." A skill WARP found for itself but has no procedure for is a skill it can name and not perform. This is the part that closes that. Note on what it does NOT do: It writes no guidance it was not given.

### `warp2/store/action/tags.py` (151 lines)

The one door between action memory and the tag network. Every word a micro-graph or one of its steps is about becomes an overgraph address through the overgraph's own `carry`, so it is declared, searchable, and reachable from the facts that share it.

- **Used by:** warp2/store/action/{memory,separation,motifs,persist}.py.
- **Uses:** warp2/store/action/terms.py, warp2/store/overgraph.py, warp2/store/store.py.
- **User intention:** "try to have common web tags and have the others as degrees of sepration and have that branch off like the action paths do. We will do this to reduce what is actualy there as a form of compression of data." The reduction happens HERE, before anything is stored: a word shared by nine steps is one address carried nine times, not nine strings. And (2026-08-27) "the overgraph SHOULD BE THE TAG NETWORK" — so this file never mints an address, it only asks the overgraph to.

### `warp2/store/action/terms.py` (99 lines)

The one place action memory turns text into addresses. It has no words of its own: it borrows the overgraph's tokenizer, its stop list, and its address shapes, so a term produced here is the SAME address a fact produces, and a search that finds one finds the other.

- **Used by:** warp2/store/action/edge.py, tags.py, induction.py, motifs.py.
- **Uses:** warp2/store/overgraph.py (its tokenizer and its address forms — never a second one).
- **User intention:** "The overgraph SHOULD BE THE TAG NETWORK." There is no separate summary structure, so there is no separate vocabulary either. The procedural layer that shipped on 2026-09-10 invented one — bare `tag:test` strings that passed `is_term` without ever being declared — and this file is what stops that being possible: nothing here can mint an address the overgraph would not recognise.

### `warp2/store/action/validation.py` (154 lines)

Holds a structural change to a micro-graph on trial. The change is live while it is judged, its undo is kept, and it is only made permanent once the action's own settle rate says it did not make things worse. A change that failed the trial is undone and remembered so it is not proposed again.

- **Used by:** warp2/store/action/memory.py.
- **Uses:** warp2/store/action/graph.py.
- **User intention:** "we need to be carful it meshes with the current system... keep what the old one does for us." Where it comes from: The Procedural Graphs paper commits an edit only when held-out validation is preserved or improved, and logs rejected candidates so the refiner does not re-propose them. WARP has no held-out set and should not grow one: it has something better and already paid for, which is the gate's verdict on real work.

### `warp2/store/bottom.py` (105 lines)

WHAT THE BOTTOM LAYER ACTUALLY IS IN THIS STORE, counted and not assumed. Andrew, 2026-12-01: "the bottom layer that should try to stay compressed is the research papers users intentions and data results." warp2/store/layers.py answers a different question - which things stand on nothing in the GRAPH - and on the live store that is millions of things, because every file and every phrase stands on nothing. The bottom layer Andrew means is narrower: it is the things that came from OUTSIDE THE MACHINE'S OWN REASONING, and in this store those are kinds with names.

- **Used by:** warp2/work/side/kg_notes.py (what a note is written about); warp2/store/tests/test_the_bottom_layer_is_the_sources.py.
- **Uses:** warp2/store/store.py (current - which things are of a kind).
- **User intention:** the sources at the bottom, kept compressed, with a note written on each; and "the skill system should be in there as well that trains out skills". BUILD_LOG 2500.

### `warp2/store/calibration.py` (138 lines)

CONFIDENCE TESTED AGAINST REALITY, AND THE JUDGE PAYS FOR IT. A judge said 900 about a thing. The thing was later proven, or it was taken out of the KG as wrong. Until now nothing ever went back and compared the two: agree.py measured how far judges sat FROM EACH OTHER, which catches a judge that is out of step but says nothing about a whole bench that is confidently wrong together. WHAT REALITY IS, AND IT IS READ AND NEVER GUESSED: a thing whose grade has reached ground truth - Andrew said it, or a test passed on the exact bytes - came true (1). A thing nothing is true of any more - every fact about it invalidated, which is exactly what taking it out of the KG leaves - came false (0). Anything else is NOT TESTED YET and is scored by nobody; a thing nobody has settled must never be read as a thing that came false.

- **Used by:** warp2/sweep/kg_sweep.py (by_models - the judges' own turn reckons what reality has settled since last time); warp2/store/sureness.py reads `of_judge` when it comes to weigh who is judging; tests.
- **Uses:** warp2/integrity/agree.py (Agreement.on - every judge's reading of one thing, with the bytes it read); warp2/tags/grounding.py (the ladder - what counts as reality); warp2/store/sureness.py (MOST - the range a score is said in); warp2/chat_learning/ledger.py (JUDGING - a model's own score book, which is where a judge's calibration belongs rather than in a second record).
- **User intention:** "confidence should be tested to reality and affect a models personal score." BUILD_LOG 2511.

### `warp2/store/carry.py` (366 lines)

Brings across the two things worth carrying from WARP: what it actually built or failed at, and the user-intention paragraphs Andrew wrote in the file headers. Streams the 680 MB graph in bites with a time budget and a resumable offset, so it never has to be one action that gets cancelled.

- **Used by:** the one-time carry from WARP into WARP3; run again safely at any time, because asserting the same fact twice is one fact.
- **Uses:** warp2/store/store.py (the door); stdlib json, re, time.
- **User intention:** "Your intentions and what's proven, nothing else." The 50,000-item backlog stays in WARP, where it remains readable. ONE FINDING CHANGED HOW THIS IS DONE: WARP's 3,737 `intention` nodes were NOT written by Andrew — they are "Auto-captured by Wave 1 intention scanner", source_agent Local-Qwen14B, and its own build log says the graph "contains zero nodes Andrew wrote". Carrying them would import a model's wishes as the user's.

### `warp2/store/checks.py` (195 lines)

THE THREE PASSES OVER THE INFERENCE WEB: LOGIC, MATHS, AND THE COMMON ERRORS THAT ARE NEITHER. Andrew, 2026-12-01: "This inference web should also passed over by the logic system that looks for errors in logic and is kept in the same kg, the math system that is the same, and the common error system that dose that for nonlogic errors." WHAT A FINDING IS: ANOTHER NOTE. A pass that finds something writes a note about the note, `by` the pass - so it is kept in the same KG, graded as it is written, tagged in the upkeep like everything else, read as a CONTENDER against what the note says, and judged by the judging system that already chooses between contenders. Nothing here reports anywhere else, and nothing here changes a note it disagrees with: it says what it found and stands beside it.

- **Used by:** warp2/work/side/kg_checks.py (the turn that walks the notes through all three); warp2/store/tests/test_the_three_passes_read_the_notes.py.
- **Uses:** warp2/store/notes.py (a finding is written as a note, so it contends like any other); warp2/store/layers.py (stands_on - for the ring a logic pass has to find); (stdlib) re.
- **User intention:** the three systems reading the inference web, kept in the same KG, their findings contenders for what should be there. BUILD_LOG 2500.

### `warp2/store/combine.py` (225 lines)

EVERY LAYER ABOVE THE FIRST, MADE BY COMBINING THE PARTS OF THE LAYERS BELOW IT - by the warp's own tools, with no model asked. WHICH NOTES ARE COMBINED is read off the KG's own links: the second layer has one note for every thing that several first notes' sources point at (the need they answer, the project they support); every layer beyond combines the notes below that stand on a source in common, so the web climbs until what is left shares nothing - which is "until nothing more can be inferred", said by the links and not by a count.

- **Used by:** warp2/work/side/kg_own_layers.py (the turn that builds the layers above the first); tests.
- **Uses:** warp2/store/notes.py (read, write, ABOUT, HOME), warp2/store/own_notes.py (BY), warp2/store/overgraph.py (tokenize - the warp's own way of breaking words, so "share a word" means what it means everywhere else), warp2/tags/grounding.py; the store (pairs, current).
- **User intention:** "have the next level be made form combined parts form before and have every level beyond do so form the previous levels"; 15:14: "the warp should use the tools it already has to combine parts of previous layers to make the new layers". BUILD_LOG 2534.

### `warp2/store/context.py` (470 lines)

The context slice: given one focus, the bounded set of facts a worker actually needs, ranked, with the reason each one is in it. Derived on demand and thrown away — never stored.

- **Used by:** the loop (piece 3) before it hands work to anything; later, every warp2/app/parts/kg_filter.py (is_machinery — the KG view hides it), model that needs its working set rather than the whole store.
- **Uses:** warp2/store/store.py (facts and the structural walk), warp2/store/overgraph.py (the tag network's reach), warp2/store/tagnet.py (the knobs, weighted by use), warp2/store/helped.py (a tag that helped counts for more), warp2/store/notes_in_context.py (the notes of the inference web on what the slice holds), warp2/store/cookbook.py (proven code, offered unasked), warp2/store/procedural.py (action memory, offered unasked), warp2/webs/reader.py (what its webs hold, when given one), warp2/tags/dehydrate.py (the slice rendered as dehydrated tags), warp2/tags/grounding.py (every fact weighted by how it is known).
- **User intention:** From WARP's founding design — "models get only the relevant SLICE via a weighted connection tag and spreading activation", and the board "resets per separable task, no working-view bleed". The 2026-08-27 KG map found this to be the one load-bearing capability the new store did not have. WHY IT IS DERIVED AND NOT STORED: WARP kept its board on disk and it reached 71 MB, went stale, and still had to be recomputed. A slice is a question, not an asset.

### `warp2/store/context_reading.py` (87 lines)

Which way of reading the graph builds a unit's context, learned three ways at once: overall, for this kind of work, and for this model on this kind of work - and, since 2026-12-01, for this model doing this TAG. The narrow boards start from the broad ones.

- **Used by:** warp2/work/loop.py (pass_once: which reading builds the context, and how it did afterwards).
- **Uses:** warp2/store/tagnet.py (choose, record_use with `under`), warp2/models/fleet.py (Fleet.likely).
- **User intention:** "have a system to adjust what is given to the model ... to adjust the depth of each one so that the model gets what it needs to it in the optimal amounts for first interaction and can adjust form there ... It also changes with each model." Andrew, 2026-09-18: fold the lens into the tag network, which already learns the context reading by use. The lens's fixed rules keyed on model names are gone; what a model needs is learned from how it did.

### `warp2/store/contributions.py` (269 lines)

Reads and validates a portable fact contribution, or THE_LOOM's canonical nodes/edges contribution shape, then states it through the WARP3 store. Preview and validation happen before the first write.

- **Used by:** warp2/run.py `merge`, for a staged contribution a person chose.
- **Uses:** warp2/store/{schema,store}.py, warp2/util.py; stdlib json.
- **User intention:** "get all of the functions from the warp and the previous loom into warp2." THE_LOOM's canonical FUNCTIONS.md names `kg_tool.py merge` as its only safe graph change. The function comes forward; the mutable graph file does not.

### `warp2/store/cookbook.py` (445 lines)

Code the tree knows works, kept as a promotion of something already proven, offered unasked, and scored by whether it actually served.

- **Used by:** warp2/store/context.py (a slice offers recipes alongside facts), warp2/work/loop.py (promotes what it proved, counts what served), warp2/run.py (`recipes`).
- **Uses:** warp2/store/store.py, warp2/record/evidence.py, warp2/util.py, warp2/settings.py. Nothing from the gate — a recipe is READ out of the proof facts the gate already wrote, never issued here.
- **User intention:** "A series of code snippets that the models know work and can be used whenever it is coding just like a human coder would use." THE SECOND HALF OF THAT SENTENCE IS THE PART WARP MISSED. Its cookbook held 15 recipes, all PROVEN_WORKED, with 0 uses, 0 worked and 0 failed across five weeks — because finding one was a verb a model had to know to call. A human coder does not query for an idiom; they are already holding it.

### `warp2/store/dashboard.py` (106 lines)

THE MODEL DASHBOARD (the cockpit). The single working surface a model is placed on for one unit of work, filled by the KG and reset after the unit.

- **Used by:** warp2/work/loop.py (`build_context` - the board a work item's model is placed on), warp2/store/tests/.
- **Uses:** warp2/store/context.py (Context.slice - the connection selector that decides WHAT a model sees, and Context.render), warp2/store/web_membership.py (which web each fact is in - the ROLE it plays on the board).
- **User intention:** "Each model should see the model dashboard that is filled in by the kg.

### `warp2/store/formed.py` (176 lines)

The boundary a model's input is formed at: self-describing tags, a stated budget, and — the part that matters — a list of what was dropped to fit.

- **Used by:** warp2/models/worker.py (what a model is actually handed), warp2/store/context.py (a slice rendered to a budget).
- **Uses:** warp2/util.py, warp2/settings.py; stdlib json; warp2/tags/dehydrate.py (each fact as its dehydrated tag).
- **User intention:** "What the model sees is a line of pure intention without the gruff of language. The pure intention can be tested." THE MEASUREMENT THIS FILE EXISTS FOR.

### `warp2/store/helped.py` (151 lines)

Whether a tag helped when it was used. Each time a tag (a term in the tag network) brings facts into a unit's context, the unit's outcome is folded into that tag's record for that kind of work, weighted by how much of the context it brought. How much it helped is how much better work went with it than that kind of work goes on the whole.

- **Used by:** warp2/work/loop.py (after each unit is settled, every tag that brought something into its context is credited), warp2/store/context.py (a tag that has helped brings a little more; one that has hurt, a little less), warp2/run.py (`helped`).
- **Uses:** warp2/store/store.py (the record is ordinary facts on the tag itself), warp2/settings.py; stdlib math.
- **User intention:** "in the tag system ... a thing that tells how much or if something helped if used for something in the kg so we have a record of that in there to do things with."

### `warp2/store/index.py` (422 lines)

Reads a source tree and states what it finds as facts: what contains what, what defines which symbols, what imports what, and which symbol calls which. Re-reads only the files whose content digest has changed.

- **Used by:** the loop (piece 3), to know what exists before it builds; any question of the form "where is this" or "what would break".
- **Uses:** warp2/store/store.py (facts go through the one door), warp2/tags/grounding.py (its writes graded by who is speaking), warp2/util.py (sha256_hex); stdlib ast, pathlib.
- **User intention:** This is the best-measured improvement available to a code-building agent and WARP never had it. In the 2026 study, adding a structural index (lexical + AST call graph, updated by content diff) to the same harness moved file localisation from 44.3% to 84.5% at top-5, task resolution from 41.9% to 50.4%, and did it with FEWER turns and tokens and a lower cost per solved task. WARP knew 30,446 things and could not find the file to change.

### `warp2/store/inherit.py` (395 lines)

The whole of the old WARP graph, brought across with its provenance and in an order that puts the useful part first. Streams the 650 MB file once, sorts what it finds into bounded contribution files, and merges them one action at a time.

- **Used by:** warp2/run.py (`inherit`), which prepares the batches and then takes them one at a time.
- **Uses:** warp2/store/contributions.py (THE ONE TRANSLATOR of a foreign graph into WARP3 facts — this file does not have its own), warp2/store/store.py, warp2/settings.py, warp2/util.py; stdlib json, pathlib, time.
- **User intention:** "The new should have all the information from the old in the first place." This reverses his 2026-08-27 instruction — "your intentions and what's proven, nothing else" — which is why warp2/store/carry.py took 107 nodes out of 78,883 and no edges at all, and why that file is left exactly as it is: it did what it was asked, and this is a different ask. MEASURED BEFORE BUILDING, and it decided the shape: 30.6% of the old graph is signed Local-Qwen14B and 67.8% is signed by nobody.

### `warp2/store/karma.py` (110 lines)

The Karma Web, read off the mistake tally. Every write the gate refused is a pull back on the thing that tried it. It stays strained until the thing is built or proven after its last refusal, and then it is balanced.

- **Used by:** warp2/run.py (`run karma`); warp2/store/webs.py names the web.
- **Uses:** warp2/train/mistakes.py (Mistakes — the one tally of refusals), warp2/store/store.py (read only).
- **User intention:** "it is not universal debt it is univeral connection and that means if you pull something pulls on you... we need to find a system that we can base off of math and make sure we dont push slop or nonsense." Andrew, 2026-09-18, chose to fold it into the tally. The first version kept its own second record that nothing wrote to. The gate's refusal is the pull back, and the tally already counts it, so this now only reads. The old file is in archive/2026-09-18_karma_second_tally/.

### `warp2/store/layers.py` (135 lines)

WHICH LAYER A THING IS IN, WORKED OUT AND NEVER DECLARED. Andrew, 2026-12-01: "the bottom layer that should try to stay compressed is the research papers users intentions and data results. Above that should be the inference layers ... This should continue until nothing more can be inferred." SO NOBODY LABELS A LAYER. A thing is at the bottom when it stands on nothing that is itself in the graph - a paper, an intention, a result, which came from outside and rest on nothing here. Anything else is one layer above the deepest thing it stands on. That makes the layers a reading of the graph: add a note that stands on two notes and it is at layer 2 the moment it is written, with nobody setting it and nothing to keep consistent. "Until nothing more can be inferred" then has a meaning that can be measured - the deepest layer stops growing.

- **Used by:** warp2/store/notes.py (a note's layer is one above what it is about); warp2/store/tests/test_a_layer_is_what_a_thing_stands_on.py; the steps that build the inference web and the context slice that is handed out of the KG.
- **Uses:** warp2/store/store.py (Store.pairs - the narrow door for a question about a SHAPE); nothing else, on purpose: a layer is a fact about the graph's shape and must not depend on what anything means.
- **User intention:** the layered KG - sources at the bottom kept compressed, inference layers above, each from the one below, until nothing more can be inferred. BUILD_LOG 2499.

### `warp2/store/learned.py` (232 lines)

How much each model has learned each tag — one number, moved by testing, faded by time, and one definition of when that counts as mastered.

- **Used by:** warp2/models/fleet.py (what a model has learned decides what it is given), warp2/run.py (`learned`), and later the training row.
- **Uses:** warp2/store/store.py, warp2/util.py, warp2/settings.py.
- **User intention:** "Each tag should have a learned tag for each model to note how much that model has learned that tag ... and be able to test them after training as well." WARP built this and it wrote NOTHING: zero learned companions across 681 MB of graph, and its 293 recorded tests were all against a single tag that is not in the graph at all. It also carried two different answers to "has this been mastered" — 800/5 in the measure, 900/3 in the policy — and which one you got depended on which door you came in.

### `warp2/store/logic.py` (370 lines)

Directional logic tags and higher inverse logic for the knowledge graph. Maps out simple and higher-order logic between concepts using a signed temperature scale (-1.0 to +1.0) and strictly checked prerequisite data.

- **Used by:** warp2/store/webs.py (the Logic Web), warp2/work/side/logic.py (writes the tags); models, search, and gate asking how concepts connect logically and how truth/energy flows.
- **Uses:** warp2/store/store.py (ordinary facts in the store), warp2/util.py.
- **User intention:** "we need to add more to the tag system... a set of tags to determine connection of smaller concepts that better lets the logic flow. A simple 4 way system, disconnected, supports with a temp, disagrees with temp, other for minor stuff... with the pos or neg being which one it is... and we will have the first other as a tag to other thing to say it is equivalent... and look for more logic to put there.

### `warp2/store/not_dehydrated.py` (208 lines)

THE CHECK FOR THINGS IN THE KG THAT ARE NOT DEHYDRATED. The KG's home (state/store) is gone through a folder at a time, carried from turn to turn - a look always does at least one folder, so a turn with no time left still gets on, and no folder is listed twice in one sweep. Each file is one of: * in a dehydrated home - a folder whose keeper writes only the small form (the lane's small segments, the pieces book, the pictures' book); * held small - the KG's corpus holds it (its text corpus or its kinds' packs), or it is a closed segment of the lane that the record says was written small (its plain original still beside it is counted apart); * dehydrated by itself (BUILD_LOG 2381; 2389: or kept by the function book, told by its mark) - its first bytes are the mark of the warp's own dehydrated part (a payload the evidence door wrote, warp2/record/evidence_small.py).

- **Used by:** warp2/work/side/keep_kg_small.py (KeepKgSmallStep.body - the warp's upkeep of its KG: one look a turn); by hand: python -m warp2.store.not_dehydrated <state>   (one whole look, said as it ends); tests.
- **Uses:** warp2/store/store.py (store_home - where the KG is), warp2/corpus/convert/state_text.py (text_parts - the KG's text held small), warp2/corpus/kinds/keep.py (packs_of - its other files held small), warp2/tags/dehydrated/whole_lane.py (WholeLane.record - the lane's segments written small), warp2/record/evidence_small.py (is_small - a file that is a dehydrated part by its first bytes), warp2/record/kept_file.py; (stdlib) os, sys, time, pathlib.
- **User intention:** "Everything in the kg should be dehydrated nothing should be able to go into it unless it is dehydrated and there should be a check for nondehydrated things in the upkeep step of the warp". BUILD_LOG 2379.

### `warp2/store/note_contest.py` (141 lines)

THE NOTES ON ONE PIECE OF DATA COMPETE TO STAND. Every note anyone wrote on it is kept - the warp's own, each model's, the twin's - and none is taken out here. Each judge's reading of each note is written on the note itself (`judged_by:<judge>` the score out of a thousand, `judge_tags:<judge>` the tags it left), and signed in the store's own record of judgements. A judge never scores its own note. The note that stands for the piece of data is the one its judges score highest; which one that is, is written on the piece of data (`standing_note`) and worked out again every time the notes are judged, so a better note takes the place when one comes. A judge that scores the standing note at or under the pass mark is one that thinks it can do better - it is named, so the turn can have it write its own.

- **Used by:** warp2/work/side/kg_note_contest.py (the turn that judges the notes); tests.
- **Uses:** warp2/store/notes.py (notes_on, read, PARTS, BY - a contender is just another note); warp2/store/checks.py (PASSES - a pass's finding is not a contender); warp2/integrity/agree.py (Agreement.judged - each judge's reading, signed and pinned to what it read).
- **User intention:** "It should keep all of them in a dehydrated form and they should compete to stay where the all judged the notes left tags and connection tags and what ever else was needed and then when all of that has been submitted it should be judged and continue to be judged by the eye or a model as it goes and if it thinks it is not better than what it can to it make another submission of the note". BUILD_LOG 2607.

### `warp2/store/notes.py` (164 lines)

A NOTE ABOUT ONE PIECE OF DATA, AND THE FOUR THINGS IT HAS TO SAY. Andrew, 2026-12-01: "the inference layers that start with notes about each piece of data and give the shortest full accurate description of what in in there followed by what it proves what it doesn't and what it infers." So a note holds exactly four things and is refused without the first: * SAYS           - the shortest full accurate description of what is in there * PROVES         - what it proves * DOES NOT PROVE - what it does not * INFERS         - what it infers IT IS ORDINARY FACTS AND NOT A NEW SHAPE. The note is a subject; it `derives` the data it is about, which is one of the store's own ten relations; its four parts are attribute facts.

- **Used by:** warp2/store/tests/test_a_note_says_what_it_proves_and_what_it_does_not.py; the turn that writes notes over the bottom layer, the turn that infers a layer above them, and the judging system that picks between contenders (warp2/make/judges.py).
- **Uses:** warp2/store/store.py (assert_fact, current, as_source - a note is ordinary facts and nothing new); warp2/tags/grounding.py (of_thing - what the store grades a contender at); warp2/store/layers.py (a note's layer is one above what it is about, for free); (stdlib) hashlib.
- **User intention:** the inference layers over the kept-compressed bottom layer, with confidence tags redone in upkeep and every model's correction a contender. BUILD_LOG 2499.

### `warp2/store/notes_in_context.py` (69 lines)

THE INFERENCE WEB REACHES THE MODEL COCKPIT HERE. For each thing a slice already holds, the notes written on it (what it says, proves, does not prove, infers) are offered, and then the notes on those notes - the layers above - each layer one fade step further off, until a layer has none. A note is named as what brought its lines (`via`), so the outcome of the work is folded into that note's own record (warp2/store/helped.py) and a note that helped brings a little more next time.

- **Used by:** warp2/store/context.py (Context.slice: the notes on what is in the slice); tests.
- **Uses:** warp2/store/notes.py (ABOUT, HOME, PARTS - a note is ordinary facts); warp2/store/helped.py (through the record handed in: a note that helped this kind of work counts for more).
- **User intention:** the notes and the layers inferred from them "should then be the basis of what is given from the kg to the model cockpit". (2026-12-03 21:47): "is that filling out the model cockpit". BUILD_LOG 2601.

### `warp2/store/overgraph.py` (1,025 lines)

The semantic layer over the exact data. Distils each thing into short phrases and single words, so the store can be searched by the words a person would use and read as an overview without touching the facts underneath. Terms are ordinary subjects, derived by one relation.

- **Used by:** warp2/store/store.py (covers a fact's text as it is asserted); the loop and any model that searches or wants an overview.
- **Uses:** warp2/store/store.py (the one door — the overgraph is ordinary facts; has_key asks whether an edge stands), warp2/store/schema.py (fact_key), warp2/settings.py; stdlib re.
- **User intention:** "A data overview that was tagged like all other parts, that acted like a summary of the exact data in order to simplify the exact data to something that could be made of parts that could be used with a pure logical overview.

### `warp2/store/own_notes.py` (176 lines)

THE FIRST LAYER, WRITTEN BY THE WARP'S OWN TOOLS. A model was asked for these and measured 2026-12-02: one ask took 498 seconds and gave the asking's own line back, and all fifteen notes it ever wrote were that line. But everything a first note needs is ALREADY IN THE STORE, graded: SAYS            - what is in there: its kind and the facts it holds, by name; PROVES          - what is true of it that stands on ground: each fact graded checked, proven or stated, by its name; DOES NOT PROVE  - what is only said of it: each fact graded below that, by its name and how it is known; INFERS          - WHAT THE DATA TELLS US: what those facts say, and what it tells it about (the things it is linked to). The parts name facts and do not copy them, so the note is the smallest thing that says all four and no words are written twice.

- **Used by:** warp2/work/side/kg_own_layers.py (the turn that writes the first layer); tests.
- **Uses:** warp2/store/notes.py (the shape a note comes in, and where it is written), warp2/tags/grounding.py (the ladder - what is proven and what is only said), warp2/store/layers.py (STANDS_ON); the store (current, payload).
- **User intention:** "have it make the first layer with the smallest note about said thing what it proves what it does not and what it infers"; 15:14: "the warp should use the tools it already has". BUILD_LOG 2534. Since BUILD_LOG 2558 (2026-12-03, asked by Muse for the audit Codex runs): a note keeps READ_AS_OF, the newest valid_from among the facts it was read from, so store.as_of(read_as_of, source) gives back the very facts the note was made from - its input, not only "consistent with history".

### `warp2/store/parts_sent.py` (125 lines)

EVERY PART OF THE KG SENT TO THE COCKPIT HAS ITS OWN RECORD, BY MODEL. warp2/store/helped.py keeps a record for the TAG that brought facts in, by kind of work. This keeps one for each THING whose facts were in the context, on three boards: this kind of work; this model doing it; and this model doing it on this tag, when the work names one. Each board answers: was this part given before (its uses before now), and did the work go better with it in than that board's work goes on the whole (its lift).

- **Used by:** warp2/work/loop.py (after each unit is settled: every part of the KG that was in its context); warp2/store/context.py (PartWeights: a part that helped before gets more room in the next slice); tests.
- **Uses:** warp2/store/helped.py (Helped - the same running record, on boards of its own).
- **User intention:** the cockpit "should have its own system for data it needs for each model doing each tag that is tracked and recorded". (2026-12-03 21:47): "if the thing had been put in before and did it help if it was in there, in all of the kg parts that are sent to the cockpit". BUILD_LOG 2601.

### `warp2/store/problem_taxonomy.py` (1,119 lines)

The Common Problem Taxonomy: A hierarchical classification of errors and flaws.

- **Used by:** warp2/store/problem_web.py, warp2/store/tests/test_problem_taxonomy.py, warp2/ui/snapshot.py
- **Uses:** the standard library only
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/store/problem_web.py` (383 lines)

The Problem Web: Knowledge graph lens for error classification, diagnosis, and remediation.

- **Used by:** warp2/ask/model_learning.py, warp2/models/analysis.py, warp2/run.py, warp2/store/tests/test_problem_web.py, warp2/train/learned_weight.py, warp2/train/mistakes.py, warp2/ui/observer.py, warp2/ui/snapshot.py
- **Uses:** warp2/store/problem_taxonomy.py, warp2/util.py
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/store/procedural.py` (55 lines)

The one public door to action memory. It holds no logic: the layer is twelve small parts under warp2/store/action/, and this is the name the rest of the system already imports them by.

- **Used by:** warp2/store/context.py (offers action guidance into a slice), warp2/work/loop.py (seeds the actions, takes outcomes back, refines), warp2/run.py (the `procedural` command).
- **Uses:** warp2/store/action/ — the parts this door stands in front of.
- **User intention:** "Code should be split into the smallest practical classes." The version written on 2026-09-10 was one 47 KB module holding an edge, a graph, a coordinator, five seeded procedures, persistence, induction, refinement and the guidance renderer. It is now one file each, and the import path every other file uses did not change. The monolith is kept, unedited, at warp2/store/_retired/procedural_monolith_2026-09-10.py.

### `warp2/store/projects.py` (436 lines)

What the system is building, and what for. A project is a name, a home, and the areas it is made of; an area is a stated intention with a place to put the thing that realises it.

- **Used by:** the loop, which derives build work from the areas of a project; a person, through `python -m warp2.run projects`.
- **Uses:** warp2/store/store.py (a project is facts like everything else), warp2/util.py.
- **User intention:** "Place all projects like APEX in folders in the warp folder." "It goes into the kg like everything else." The card is the readable face; the facts are the truth.

### `warp2/store/questions.py` (152 lines)

The questions a person has open, and what they hold. An open question is a hold on one thing: nothing may change it until the question is answered.

- **Used by:** warp2/record/guards.py (an open question holds its target); warp2/run.py, which is how a person asks and answers.
- **Uses:** warp2/store/store.py, warp2/util.py.
- **User intention:** A refusal is a user-set hard limit — the only kind of hard limit allowed. This is the surface where he sets one, on one thing, in his own words.

### `warp2/store/raw_captures.py` (573 lines)

A cascade's raw capture generation, dehydrated into the KG: the generation is a thing, `eye:cascade:<cascade id>:capture:<generation>`, contained by its cascade `eye:cascade:<cascade id>`, with one fact for its manifest, one for its tag summary and one per field of its records (`record:<field>`, the field's JSON). The store keeps a small value in the tag itself and a big one in the evidence by digest, as it does for every fact. Read back, the facts give the generation's files byte for byte; only when they do is the original compressed in place (compact_records.json → .gz, verified again) — and every such change is written to state/archive/ raw_capture.dehydrated.jsonl with its path, sizes and SHA-256.

- **Used by:** projects/behemoth_eye/eye/in_flight_capture.py (each generation, when it is published); `python -m warp2.store.raw_captures` (the generations written before this, oldest kept as they were); warp2/work/side/raw_capture_backlog.py (the same backlog, one bounded batch a turn, as the Warp's own side step — `Turn`).
- **Uses:** warp2/store/store.py (assert_fact, current, payload, batch — the KG's own writer: facts in tags, anything big in the evidence by its digest), warp2/work/cadence.py (SHARE), warp2/work/memory_gate.py (MIN_FREE_MB, free_commit_bytes — the runner's memory floor), warp2/util.py; stdlib gzip, json, time, ctypes.
- **User intention:** "everything it makes should be dehydrated when it makes it and put into the kg right then." "Things are dehydrated into tags.

### `warp2/store/reader.py` (102 lines)

bounded reads without store recovery or writes, answered from the dehydrated tag KG (no view file any more).

- **Used by:** warp2/external.py; external assistants reading the live graph.
- **Uses:** store schema, warp2/store/store.py (`store_home` — the one definition of where the store's bytes live), warp2/store/small_kg/kg.py (the KG as the record holds it small - BUILD_LOG 1656c), warp2/tags/lane.py (open_lane — the KG's record), warp2/record/evidence.py.
- **User intention:** outside LLMs can use the graph without owning its writer. (Andrew, 2026-11-15 13:59: "The KG should be the dehydrated tag one.")

### `warp2/store/retiring.py` (150 lines)

THE ONE GATE EVERY RETIRING ASKS. Taking a thing out of the KG is not the same question for every kind of thing, and until now nothing asked which kind it was: A USER INTENTION IS NEVER RETIRED. Not when it covers nothing, not when a model judges it wrong, not when it says the same as something else, not ever. It is the one thing in the KG that is not the machine's to take back: everything the machine does is answerable to it. GATHERED DATA AND RESEARCH IS RETIRED ONLY WHEN IT NO LONGER TELLS SOMETHING OTHERS DO NOT. Not when it is old, not when it is unpopular, not when a judge dislikes it - only when every single thing it states is also stated by something else that is kept, so that taking it out loses nothing at all. One statement of its own is enough to keep it.

- **Used by:** warp2/sweep/kg_sweep.py (take_out - the slop sweep), warp2/store/overgraph.py (retire_empty, retire_unspeakable - a term that covers nothing or that the tokenizer disowns), and EVERY path written after this that takes a thing out of the KG; tests.
- **Uses:** warp2/store/bottom.py (INTENTIONS, RESULTS, PAPERS, PAPER_LINK - what the bottom layer is made of); the store (current, attributed, pairs, assert_fact).
- **User intention:** "we need to make sure it can retire user intentions at all and can only retire gathered data and research if it no longer tells something others do not" - with his standing rule behind it (2026-11-20): "it should keep all research papers and users intentions no matter what". BUILD_LOG 2509.

### `warp2/store/schema.py` (111 lines)

What a fact is and which relations exist. One file holds the vocabulary, because a relation the schema does not know is a relation the questions cannot use. (BUILD_LOG 1656c: the projected view's tables are gone; the KG is the record held small.)

- **Used by:** warp2/store/store.py (validates every fact before it is asserted), warp2/store/small_kg/ (fact_key, RELATIONS).
- **Uses:** warp2/util.py (canonical, sha256_hex).
- **User intention:** WARP carried an open item for thirteen months — "exact action-vs-logic web membership (confirm)" — a hand-drawn split of forty-odd relation names into named webs that was never settled, and 34,189 `contains` edges piled up meanwhile. The 2026 provenance research settles it: seven relations with defined meanings, so a "web" becomes a query over relation type rather than a structure somebody has to keep consistent.

### `warp2/store/small_kg/__init__.py` (23 lines)

THE KG IS THE DEHYDRATED TAG ONE. The record's own small form - the book (every signature once, every web form once, every web tag once) and each closed segment's entries held small in the KG's corpus - is the KG. This package answers the store's questions from it: each tag knows the facts it is part of, in the book's own numbers; every file is kept by the function book (warp2/equation_book) and a part is unfolded only when a question needs it. The lane's open segment, not yet held small, is read as it is written (edge.py). No hydrated copy of the KG is kept anywhere.

- **Used by:** warp2/store/store.py (the KG the store answers from).
- **Uses:** nothing.
- **User intention:** "The KG should be the dehydrated tag one. All of its files should be stored through ... compression by function." (13:19): "The warp should be running on the compressed KG, the one we've already made." (13:24): "It should unfold parts of that as needed as it's going, so everything's in its smallest form until it's about to be used."

### `warp2/store/small_kg/book_tables.py` (83 lines)

THE BOOK'S WEB FORMS AND WEB TAGS AS NUMBERS ONLY. A walk of the record needs, for each web tag, its web form and which places it fills with which signature - never a signature's text. They are read from the book's pages (book-NNNN.json for the forms, .web_tags for the web tags) into four arrays the walking processes share from one file, and every signature's text is read once, in order, for the build's own name pages.

- **Used by:** warp2/store/small_kg/build.py.
- **Uses:** warp2/store/small_kg/names.py (read_json, book_bytes, BookPages), warp2/tags/dehydrated/varint.py.
- **User intention:** "It should also run everything through dehydrated tags."

### `warp2/store/small_kg/build.py` (301 lines)

THE SMALL KG MADE FROM THE RECORD'S SMALL FORM ALONE. Every closed segment the record holds small is walked as numbers (several processes at once, how many by what the machine has free); the entries are replayed into facts by identity; and the pages a question unfolds are written, each part kept by function: the facts by number, the ways to find them (by subject, relation, object, attr, key), which ended and when, how often each was said again, and the pages that find a signature. Nothing is read from any copy of the KG - only the book and the corpus of entries. The build works in a folder of its own and is moved into place only when whole; layout.json, written last, says how far the record is folded in. Progress is said as it goes.

- **Used by:** warp2/store/small_kg/fold.py (the side step that folds new segments in), and run by hand: python -m warp2.store.small_kg.build <state folder>.
- **Uses:** warp2/store/small_kg/{book_tables,name_pages,roles,walk,slow, replay,fact_pages,layout,names,codes,reuse}.py, warp2/store/schema.py (fact_key), warp2/record/evidence.py, warp2/record/stop.py (runtime_dir, for the build's working files); numpy.
- **User intention:** "The warp should be running on the compressed KG, the one we've already made." (13:59): "The KG should be the dehydrated tag one. All of its files should be stored through ... compression by function."

### `warp2/store/small_kg/cache.py` (82 lines)

WHAT WAS JUST UNFOLDED, KEPT A WHILE. A part of the small KG is unfolded when a question needs it; the parts used most lately stay unfolded so the next question about the same things does not unfold them again. How much stays is not a set number: it is a share of the memory the machine has free, looked at again as parts come and go, so the KG takes less when the machine has less (Andrew: adaptive, not hard limits). The least lately used part goes first.

- **Used by:** warp2/store/small_kg/{pack,names}.py.
- **Uses:** psutil when it is there (the machine's free memory).
- **User intention:** "It should unfold parts of that as needed as it's going, so everything's in its smallest form until it's about to be used."

### `warp2/store/small_kg/codes.py` (74 lines)

One number for each part of a fact, as the record holds it. A part is a signature in the book (its number there), a time value (its microseconds, as the record keeps every time), a name the book does not hold (one of the small KG's own extra names), or nothing: 0            nothing n*4 + 2      signature n of the book us*2 + 1     a time value of us microseconds (m+1)*4      extra name m The low bits say which, so a column of parts is one column of numbers.

- **Used by:** warp2/store/small_kg/{walk,names,build,rows,kg,edge}.py.
- **Uses:** warp2/tags/dehydrated/time_value.py.
- **User intention:** "It should also run everything through dehydrated tags."

### `warp2/store/small_kg/edge.py` (316 lines)

THE PART OF THE RECORD NOT FOLDED IN YET. The small KG holds the record up to the last segment its build folded in. Everything the lane holds after that - the open segment the warp is writing now, and a segment closed since - is read from the lane as it is written: each entry as the fact it says, applied by the same rules the replay used (a statement makes a fact only when none with its key stands; an end ends the standing one, folded or not; a repeat is counted). Facts made here are numbered on from the folded ones. Before every question the lane is looked at again and only what was written since is read, so a fact another process wrote is seen as it was in the store's old shared view.

- **Used by:** warp2/store/small_kg/kg.py.
- **Uses:** warp2/tags/lane.py (as_fact), the store's lane (warp2/record/ journal.py: files, _entries_of, _last_of), warp2/store/small_kg/ names.py (words_of), warp2/record/stop.py (runtime_dir), warp2/record/kept_file.py (read_kept), warp2/util.py (atomic_write_bytes).
- **User intention:** "It should unfold parts of that as needed as it's going".

### `warp2/store/small_kg/fact_pages.py` (134 lines)

THE PAGES A QUESTION UNFOLDS. Written by the build, each column of each page kept by function on its own: * rows.pack - the facts in the order they were made (fact n is row n), ROW_PAGE facts a page, one kept column per part (rows.py reads it); the subject way carries every part as well, so a thing's facts are read together from a few pages; * one pack per way a fact is found - by its subject, relation, object, attr (with value), value, or key - holding the facts in the order of that part, with the parts a question of that kind asks next carried beside it, so "what derives what" is read from the relation pages alone (postings.py reads them); * endings.pack - which facts ended, when and why (endings.py); * repeats.pack - how often each fact was said again (repeats).

- **Used by:** warp2/store/small_kg/build.py.
- **Uses:** warp2/store/small_kg/pack.py; numpy.
- **User intention:** "The KG should be the dehydrated tag one. All of its files should be stored through ... compression by function." Design point 5 of 2026-11-13 ("search without expanding"): each tag knows the facts it is part of.

### `warp2/store/small_kg/fold.py` (46 lines)

THE RECORD FOLDED IN AS IT GROWS. When the record holds small a segment the small KG's build has not folded in yet, a new build is started in a process of its own (python -m warp2.store.small_kg.build), outside the turn - it takes minutes, the turn takes seconds - with what it says written to state/diagnostics/small_kg_build.log as it goes. Only one runs at a time; while it runs, the warp reads the newer segments from the lane as before (edge.py), and turns to the new build when it is in use.

- **Used by:** warp2/work/side/keep_kg_small.py (each turn, after the record's closed segments are held small).
- **Uses:** warp2/store/small_kg/{layout,names}.py, warp2/record/detached.py (started outside the turn, one at a time).
- **User intention:** "It should unfold parts of that as needed as it's going, so everything's in its smallest form until it's about to be used." (13:26): "it's a growing system."

### `warp2/store/small_kg/in_order.py` (127 lines)

THE KG'S THINGS IN THE ORDER OF THEIR NAMES, WITHOUT READING THE NAMES. The book already keeps every signature's number in the order of the texts. Joined once, that order answers "which things begin so" with two searches of it, and "which things say this" by keeping the places of the numbers that do - so a folder of the Library is a stretch of numbers, and a name is unfolded only when its row is looked at. Things first stated after the fold are not in the book's order; they are given beside it by name (they are few).

- **Used by:** warp2/store/store.py (Store.things_in_order, Store.said_values); through it warp2/app/parts/library_reads.py (the Library tab).
- **Uses:** warp2/store/small_kg/{kg,names,sorted_pages}.py (a book number's code is (number << 2) | 2, as codes.py Codes.book makes it - here on a whole column at once); numpy.
- **User intention:** "it should have no limit and just load what it is looking at and it should have things nested like any other normal system". BUILD_LOG 2030o.

### `warp2/store/small_kg/kg.py` (823 lines)

THE STORE'S QUESTIONS, ANSWERED FROM THE DEHYDRATED TAG KG. What is true now (by subject, relation, object, attr, value), what derives what, how connected each thing is, which things carry an attribute, what was true at a moment, everything ever said of a thing, a walk outward along the relations, a search of the words, whether a key stands and what it said, how often a fact was said again. Each question finds the facts it needs by the ways the build wrote (each tag knows the facts it is part of), unfolds only the pages those facts are on, and turns codes into text only for what it hands back - in the shape the store's old view handed back, so every caller reads it as before. The part of the record not folded in yet is the edge (edge.py), asked the same way.

- **Used by:** warp2/store/store.py (every question the store answers - through shared_kg / let_go), warp2/store/small_kg/select.py.
- **Uses:** warp2/store/small_kg/{layout,names,rows,sorted_pages,edge, replay,codes}.py, warp2/store/schema.py (fact_key); numpy.
- **User intention:** "The warp should be running on the compressed KG, the one we've already made." (13:59): "The KG should be the dehydrated tag one."

### `warp2/store/small_kg/layout.py` (66 lines)

WHERE THE SMALL KG IS, AND WHAT ITS BUILD SAID. The KG's record is held small in the store's tags folder (tags/dehydrated/web_tagged: the book and the corpus of entries). The small KG's own parts - what tells each tag the facts it is part of - sit beside the book in small_kg/, every file kept by function. layout.json says how far the record has been folded in (the last segment and the last order number), how many facts there are, and where each page of each part starts; it is written last, so a build that did not finish is never read.

- **Used by:** warp2/store/small_kg/{build,kg,fold}.py.
- **Uses:** warp2/equation_book/kept_files.py, warp2/store/small_kg/names.py (read_json).
- **User intention:** "The KG should be the dehydrated tag one. All of its files should be stored through ... compression by function."

### `warp2/store/small_kg/name_pages.py` (90 lines)

THE PAGES THAT FIND A SIGNATURE. Written once by the build from the book's own signatures: where each stretch of each book page starts (marks.pack), every (hash of the text, number) in hash order (hash.pack), every number in the order of its text (sorted.pack), and every (hash of a word, number of a signature holding it) in hash order (words.pack - how the words of the facts are searched) - each page kept by function - with names.json saying how many signatures they cover and the first of each page. names.py reads them.

- **Used by:** warp2/store/small_kg/build.py.
- **Uses:** warp2/store/small_kg/{names,pack,layout,fact_pages}.py; numpy.
- **User intention:** "everything's in its smallest form until it's about to be used."

### `warp2/store/small_kg/names.py` (360 lines)

THE BOOK'S SIGNATURES, BY NUMBER AND BY TEXT, READ FROM THE BOOK ITSELF. The record's book (dehydrated/web_tagged/book-NNNN.*) holds every signature once, as nests of pieces; its pages are the only place a name's text is kept. A number is turned into its text by reading only the stretch of its page that holds it (the build marks where each stretch of MARK signatures starts). A text is turned into its number through pages of (hash of the text, number) in hash order, and a beginning of a text into the numbers of every signature that begins so through pages of numbers in the order of their texts - each page kept by function in a pack and unfolded when asked. Each whole word of a signature knows the signatures it is in, through pages of (hash of the word, number) in hash order - how the words of the facts are searched.

- **Used by:** warp2/store/small_kg/{build,kg,select}.py.
- **Uses:** warp2/equation_book/kept_files.py, warp2/corpus/convert/kg_book.py (a freed page read from the pages' corpus), warp2/tags/dehydrated/nests.py (a signature as its pieces), warp2/store/small_kg/{pack,codes, sorted_pages}.py.
- **User intention:** "The KG should be the dehydrated tag one." (13:24): "unfold parts of that as needed".

### `warp2/store/small_kg/pack.py` (134 lines)

MANY KEPT PARTS IN ONE FILE. Each part of the small KG (a column of a page of facts, a page of an index) is kept by the function book on its own - keep_values for a column of numbers, keep_bytes for a run of bytes - and the kept parts are written one after another in one pack file. At the end of the file is where each part starts (itself kept by the function book) and, in the last eight bytes, where that list starts. Reading part i reads only its bytes and unfolds only it; what was unfolded stays a while (cache.py) for the next question.

- **Used by:** warp2/store/small_kg/{build,rows,postings,endings,names}.py.
- **Uses:** warp2/equation_book/keep.py, warp2/store/small_kg/cache.py.
- **User intention:** "everything's in its smallest form until it's about to be used." (13:23): stored "in the functions by compression by function system that we already made."

### `warp2/store/small_kg/phase_clock.py` (38 lines)

THE TIME EACH PART OF A BUILD TOOK. A build said only its whole time (built_in_seconds), so ~1,677 s after indexing could not be named (Grok 721, Muse 2208). The clock is told when each phase ends; the seconds since the last mark go to that phase. What it holds is written as "phases".

- **Used by:** warp2/store/small_kg/build.py (each phase of a small-KG build timed and written into its layout.json beside built_in_seconds).
- **Uses:** time.
- **User intention:** measure first - step seconds and part times - and fix by cost per return.

### `warp2/store/small_kg/replay.py` (86 lines)

THE RECORD'S ENTRIES, IN ORDER, BECOME ITS FACTS - IN NUMBERS. A fact is known by its key; the key is worked out from the fact's subject, relation, object, attr and value, or signed on when it could not be (or it is all an end or a repeat was told). So a fact's identity here is its key, as the two 64-bit halves of its 32 hex digits - exactly what the store's old view matched on, an end told only by its key included. Replaying the entries in the order they were written gives what the store's old view gave, rule for rule: a statement makes a new fact only when no fact with its key is standing; an end ends the standing fact with its key; a repeat is counted. Every fact gets the number it had in the view: its place among the facts made, in the order they were made.

- **Used by:** warp2/store/small_kg/build.py, warp2/store/small_kg/kg.py (key_halves: a fact found by its key the way the build keeps it).
- **Uses:** numpy.
- **User intention:** "The KG should be the dehydrated tag one."

### `warp2/store/small_kg/reuse.py` (188 lines)

A NEW BUILD KEEPS ONLY WHAT IS NEW. Each build of the small KG keeps by function every column of every page again (BUILD_LOG 2194: 5,752 s, the rows pack alone 2,700 s), yet measured between the last two builds 171,896 of 172,634 row parts came out byte for byte the same - the old facts keep their numbers and parts when a segment is folded in. So each column is named by a checksum of its numbers; the build in use is indexed by that checksum (which part of which pack kept it, and a checksum of the kept bytes); a column whose checksum is in the index is taken from the old pack instead of being kept again, once the kept bytes' own checksum shows they are the bytes the index saw (the bytes were read back and compared when they were first kept).

- **Used by:** warp2/store/small_kg/build.py (Keeper: each column kept by function, or taken whole from the build in use when that build already kept the very same column).
- **Uses:** warp2/store/small_kg/pack.py (Pack), warp2/store/small_kg/layout.py, warp2/equation_book/keep.py (values_back, for the first index), warp2/record/stop.py (runtime_dir); numpy, hashlib.
- **User intention:** "it's a growing system." Relayed view (Muse 2198, Grok 718): build only the new part, the sealed part proven unchanged by its checksum.

### `warp2/store/small_kg/roles.py` (94 lines)

WHERE EACH PART OF A FACT SITS IN A WEB FORM. Every entry of the record is a web form with its places filled (a signature's number or a time value). The record has few web forms (115 on the live record) and millions of entries, so each form is read once: its places are filled with markers, the form is read as the fact it says (facts.said), and where each marker comes out is where that part of every entry of the form sits. A part the form itself holds (the relation "has" of a plain property) is kept as its text. Forms whose tags were kept by their digest, or lines kept whole, are marked so their few entries are read the slow, whole way.

- **Used by:** warp2/store/small_kg/{walk,build}.py.
- **Uses:** warp2/tags/facts.py (said), warp2/tags/dehydrated/entry_form.py.
- **User intention:** "It should also run everything through dehydrated tags."

### `warp2/store/small_kg/rows.py` (53 lines)

THE FACTS BY NUMBER. Fact n is row n of rows.pack: ROW_PAGE facts a page, each part a column kept by function. Asked for some facts' parts, only their pages' asked columns are unfolded.

- **Used by:** warp2/store/small_kg/kg.py.
- **Uses:** warp2/store/small_kg/pack.py; numpy.
- **User intention:** "everything's in its smallest form until it's about to be used."

### `warp2/store/small_kg/select.py` (269 lines)

ANY QUESTION OF THE FACTS, IN THE KG'S OWN NUMBERS. A question is a few plain conditions - a part equal to a text, beginning with one, one of a few, not beginning with any of some, a value no longer than so much or holding one of some words, written since a time, after a fact number - with an order (oldest or newest first) and how many are wanted. The facts it could be are found by the most telling condition through the build's ways (each tag knows the facts it is part of); the rest are checked on the codes of only those facts' pages; a beginning is the set of signatures that begin so (the book's text-order pages). A question with no telling condition walks the facts in order, page by page, and stops as soon as it has enough. Only the facts handed back are turned into text. The edge is asked the same conditions on its rows.

- **Used by:** warp2/store/store.py (Store.facts, Store.count), and through it every part that asked the old view a question of its own (warp2/ui/snapshot.py, warp2/store/web_*.py, warp2/ask/knowing.py, warp2/train/discovery.py, warp2/train/tag_skill.py, ...).
- **Uses:** warp2/store/small_kg/{kg,codes}.py; numpy.
- **User intention:** "Have it as I said. I don't care if you have to shut everything down and rewrite everything." (13:59): "The KG should be the dehydrated tag one."

### `warp2/store/small_kg/slow.py` (76 lines)

THE FEW ENTRIES READ THE WHOLE WAY. An entry whose tags were too big for the lane was kept by its digest in the evidence, and a line not shaped like the lane's entries was kept whole; their web forms do not say where a fact's parts sit. Their places (handed on by the walk) are turned back into their text, the tags fetched from the evidence, read as the fact they say, and each part put in the segment's columns as its code - a book signature when the book holds the text, else one of the small KG's extra names. A line that is no fact stays a kept entry.

- **Used by:** warp2/store/small_kg/build.py.
- **Uses:** warp2/tags/lane.py (records_of), warp2/tags/facts.py (said), warp2/tags/dehydrated/entry_form.py, warp2/store/small_kg/ {codes,walk}.py.
- **User intention:** "The KG should be the dehydrated tag one."

### `warp2/store/small_kg/sorted_pages.py` (111 lines)

A SORTED PACK READ ONE PAGE AT A TIME. The ways of finding facts (by subject, relation, object, attr, key), the endings and the repeats are each entries in order, cut into pages, each column of each page kept by function. The build wrote the first and last value of every page, so a question asks only the pages that can hold what it wants, and unfolds only the columns it reads.

- **Used by:** warp2/store/small_kg/{ways,kg}.py.
- **Uses:** warp2/store/small_kg/pack.py; numpy.
- **User intention:** "It should unfold parts of that as needed as it's going".

### `warp2/store/small_kg/walk.py` (123 lines)

ONE SEGMENT OF THE RECORD READ AS NUMBERS, NEVER AS TEXT. Each entry of a segment held small is its web tag's number, its order number as a step, and the places its web tag does not fill (a signature's number, or a time as a step from the time before). Walking the bytes gives, for each entry, every place as a code (codes.py) without a single text being made; the web form's roles (roles.py) say which place is the subject, the relation, the object, the attr, the value, the time and each detail. What comes out is one column of codes per part, one row per entry - what the build replays into facts. Entries whose tags were kept by their digest, or kept whole, are marked (kind SLOW), their places handed on for the build to read the whole way (slow.py).

- **Used by:** warp2/store/small_kg/build.py (one segment of the record at a time, in several processes).
- **Uses:** warp2/tags/dehydrated/varint.py, warp2/tags/dehydrated/ small_bytes.py (a segment's small bytes, from its file or the KG's corpus); numpy. The codes are codes.py's.
- **User intention:** "It should also run everything through dehydrated tags."

### `warp2/store/small_kg/webs.py` (269 lines)

WHICH WEB EACH FACT IS IN, WORKED OUT ON THE KG'S OWN NUMBERS. The old webs were never lists: a fact's web is given by rules on its subject, relation and attr (PLAIN below, first rule that takes it wins - the rules the old view counted by, moved here from web_membership.RULES). Here the rules are turned once into sets of codes - the names that begin so, the names that are so - and every standing fact's web is found a page at a time on its codes alone; only the things counted are turned into text.

- **Used by:** warp2/store/web_membership.py (how many facts each old web holds, each thing's count per web).
- **Uses:** warp2/store/small_kg/{kg,select,codes}.py; numpy.
- **User intention:** the connection web "will be there and working when we get the new kg into the warp". (2026-11-15 13:19): "The connection web should be connected to that."

### `warp2/store/store.py` (724 lines)

The door. A fact is asserted into an append-only lane; nothing is overwritten. BUILD_LOG 1656c (Andrew, 2026-11-15 13:59: "The KG should be the dehydrated tag one"): the questions are answered from the KG as the record holds it small - the book and the corpus of entries, with the small KG's pages beside them (warp2/store/small_kg/), every file kept by function and unfolded only as a question needs it - and from the lane's open part as it is written. There is no projected view any more: no copy of the KG is kept in any other form.

- **Used by:** every piece that asks what WARP3 knows or tells it something. The ONE door to the store.
- **Uses:** warp2/store/schema.py, warp2/store/small_kg/kg.py (the KG as the record holds it small - every question is answered from it), warp2/record/journal.py (the fact lane), warp2/tags/lane.py (the same lane in tags), warp2/tags/grounding.py (every fact graded), warp2/record/evidence.py (payloads), warp2/record/bounds.py, warp2/util.py.
- **User intention:** "All graph I/O belongs ONLY in kg/" was WARP's law, violated twenty times (incident ERR-KG-001), because the graph was a file anyone could open. Here the durable form is a lane and the queryable form is a rebuildable database, so a second writer is not a temptation — it is a rebuild away from being irrelevant.

### `warp2/store/sureness.py` (317 lines)

HOW SURE A THING IS, MEASURED - AND NOT SURE AT ALL UNTIL MANY HAVE SAID. What confidence was: a magnitude someone typed. Every source behind every finding was written at 700 (WARP3_RESEARCH_MOST_CONFIDENCE), and research concepts at 700, and that number never moved again - whether two judges had agreed at 900 or sat 800 apart on the same bytes. It said nothing about the thing. It was a size. What confidence is now, in one sentence: THE MIDDLE OF WHAT ENOUGH JUDGES SAID ABOUT THE SAME BYTES WHEN THEY AGREE, THE LOWEST OF WHAT THEY SAID WHEN THEY DO NOT, AND, UNTIL THEN, ONLY WHAT THE THING'S OWN GROUNDING SUPPORTS.

- **Used by:** warp2/research/look.py and warp2/research/carried.py (a finding's sources are written at the confidence their evidence supports, not at a magnitude chosen in a setting); warp2/work/side/research_reliability.py (_join - the confidence re-measured the moment every model has said); and EVERY decision that would rest on how sure a thing is; tests.
- **Uses:** warp2/integrity/agree.py (Agreement.spread - how far apart the judges are ON THE BYTES THEY SHARED, and ENOUGH_JUDGES/FAR_APART, which are its rules and not a second copy of them); warp2/tags/grounding.py (the ladder: stated, proven, checked, judged, one model, not known); warp2/store/schema.py (RANGE - a confidence is a magnitude 1..1000, which is the schema's own range and not a number chosen here).
- **User intention:** "confidence should be measured not just size it should be judged by many before and decisions". And (2026-09-25) "no single opinion settles anything". BUILD_LOG 2510.

### `warp2/store/tagnet.py` (343 lines)

The knobs the tag network can be read with, each carrying a weight that moves with use, so the network finds the reading that actually works instead of the one somebody guessed at.

- **Used by:** warp2/store/overgraph.py (a search runs under a configuration); the loop, which records whether what came back was any use.
- **Uses:** warp2/store/store.py (configurations are facts like everything else), warp2/settings.py; stdlib hashlib.
- **User intention:** "Then we should add weights to tagnet configurations, that way it can find the best by use." This is his 2026-07-02 directive arriving in a place that can hold it — "formation webs scored by config performance" — which in WARP never got a scoreboard. Here a configuration is an ordinary subject in the store, its weight is an ordinary fact, and because facts are temporal the weight's whole trajectory stays readable: not just which reading is best, but when it became best and what it beat.

### `warp2/store/unstated.py` (196 lines)

What to do when nobody has said what a thing is for. Three answers at once: a note to ask, research raised to go and find the best known practice, and — so the work is not blocked meanwhile — the best thing this tree already knows, carried with its source so it can never be mistaken for something a person said.

- **Used by:** warp2/work/loop.py, which asks it what a unit of work is FOR before it hands that unit to anybody.
- **Uses:** warp2/store/questions.py (the note to ask), warp2/research/ need.py (the going and looking), warp2/gate/contracts.py (what this tree already holds to be the practice for a kind of work).
- **User intention:** "When user intention is not known it needs to make a note to ask and use the best known practice for the situation." And: "it should also do research online for the best known practice at that point." THE HOLE HE WAS POINTING AT, measured: with no `user_intention` for a target, the loop set no `proves_intention`, so the gate's `realizes_the_intention` clause said NOTHING to the work and then PASSED it — `_intention_coverage` returns (0, 0) meaning no opinion.

### `warp2/store/web_fill.py` (223 lines)

The part of each web that comes from OUTSIDE the machine. Every web is fed by the machine's own work (warp2/store/web_membership.py names the system for each); this asks the internet as well, one web a pass, in turn, so every web is researched over a run. * thinnest(web) — the subject in that web the machine knows least about: fewest facts, and nothing learned from outside yet. * question(web, subject) — what to ask about it, in this web's terms. * fill(web) — raise the need, go and look, and write what came back ON THAT SUBJECT, so the answer lands in the web that asked. What was read is kept by the looker as a finding with its sources, so the claim can be checked again. Nothing is invented here: a look that finds nothing writes nothing and says so.

- **Used by:** warp2/work/side/webs.py (the keep_webs step), warp2/store/tests/test_web_fill.py.
- **Uses:** warp2/store/web_membership.py (the webs), warp2/store/small_kg/webs.py (which web a fact is in, on the KG's codes - BUILD_LOG 1656c), warp2/research/need.py (Needs.raise_need), warp2/research/look.py (Look.about — the internet), warp2/research/governor.py (what may be looked up).
- **User intention:** "We need to make sure there are systems to fill out each web that run each run" — "They should all do internet research as well."

### `warp2/store/web_joins.py` (124 lines)

What tries to connect the webs. Two things, both measured: * crossings — a subject whose facts fall in more than one web is a thing two ways of looking already share. The webs it is in are written on it (`in_webs`), so a crossing can be found again without this scan. * near names — a subject in one web whose name is exactly the name of a subject in another is written down as such (`same_name_in:<web>`). That is a fact about names, not a claim that they are the same thing; it is what a later step (or a person) confirms or refuses. Only what arrived since the last look is scanned, so the cost follows the new work rather than the size of the store.

- **Used by:** warp2/work/side/webs.py (the keep_webs step), warp2/store/tests/test_web_joins.py.
- **Uses:** warp2/store/small_kg/webs.py (which web a fact is in, on the KG's own codes - BUILD_LOG 1656c).
- **User intention:** "along with something that tries to connect them."

### `warp2/store/web_keeper.py` (175 lines)

One reading of the webs, taken every pass: * how much each web holds, and how much arrived since the last pass; * the two webs whose content is a reading of the machine itself are written down — the run's net strain and balance (karma), and which context reading is favoured for each kind of work (lens). They are written as ordinary attribute facts, so an unchanged reading is a no-op and a changed one leaves the old value in the record as its own history; * which webs are starved: a web that has had nothing new for longer than its own usual gap between arrivals, by more than the spread of those gaps. No fixed number decides it — each web is judged against itself. What the keeper reads about the webs is kept beside the machine's own knowledge (state/knowledge/webs.json), NOT in the fact store, so counting the webs never changes what the webs hold.

- **Used by:** warp2/work/side/webs.py (the keep_webs step), warp2/store/tests/test_web_keeper.py.
- **Uses:** warp2/store/web_membership.py (which web a fact is in), warp2/store/karma.py (the run's balance), warp2/store/ tagnet.py + context_reading.py (what the lens has learned), warp2/util.py (atomic_write_bytes); (stdlib) datetime, json, pathlib.
- **User intention:** "We need to make sure there are systems to fill out each web that run each run."

### `warp2/store/web_membership.py` (171 lines)

Which web a fact belongs to. ONE fact is in ONE web, decided by what the fact is about — the kind of subject, then the attribute it carries, then its relation. The store's vocabulary stays the ten relations it has always had (warp2/store/schema.py); a web is a question asked of what is already written, not a second vocabulary to keep in step. * WEBS — the webs, in the order the rules are tried. * RULES — a rule per web: (web, SQL test). First match wins. * CASE — the whole thing as one SQL expression, so a count is one query over the view rather than a pass in Python. * FED_BY — which system fills each web, by name, so a web that is starved can say whose job it was. * live_by_web / same_name_meetings — the two questions the connection web asks of the old webs, asked here with the rules, so nothing in warp2/webs reads the store's view itself (BUILD_LOG 1638c).

- **Used by:** warp2/ui/web_counts.py (what the cockpit counts), warp2/store/web_keeper.py, warp2/store/web_joins.py, warp2/webs/eat_old.py (each thing's count of live facts in each old web, and the same-name meetings - BUILD_LOG 1638c), warp2/store/tests/test_web_membership.py.
- **Uses:** warp2/store/small_kg/webs.py (the rules on the KG's codes), the store's questions (read only).
- **User intention:** "We need to make sure there are systems to fill out each web that run each run." The webs read empty because they were being counted by relation names the store does not have (`trains`, `practices`, `strain` ...). The material was there all along, written in the vocabulary the store does have.

### `warp2/store/webs.py` (203 lines)

The Web Formation System. Defines named webs as lenses over relations and tags in the store, and enables the dynamic creation of new webs.

- **Used by:** the loop, search, and models wanting a specific lens over the KG.
- **Uses:** warp2/store/store.py, warp2/store/logic.py.
- **User intention:** "and we need to have a way to have these work on webs of things that share logic but that might take a new web system... There is the overgraph that is more of a semantic web now we have a logic web. We should add more and have the ability to form more."

## Tests

- `warp2/store/small_kg/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/store/small_kg/tests/test_a_build_says_its_phase_times.py` - BUILD_LOG 2197 (Grok 721). A small-KG build writes, beside built_in_seconds, the seconds each of its phases took, and says them in its progress lines; the phases add up to (about) the whole.
- `warp2/store/small_kg/tests/test_a_failed_pack_read_says_where.py` - A pack part read that fails (web receipt 129499: OSError 22 in kept()) must still fail with the same errno, but its message must name the pack file, the part, where it starts, its length and the file's size now, so the cause can be found the next time it happens (Grok 1047, Muse 3327).
- `warp2/store/small_kg/tests/test_a_new_build_keeps_only_what_is_new.py` - BUILD_LOG 2194.
- `warp2/store/small_kg/tests/test_a_question_naming_both_ends_reads_the_smaller.py` - A question that names a fact's subject and its object (and no attribute) is read from whichever end has fewer pages of facts.
- `warp2/store/small_kg/tests/test_an_attribute_read_says_where_its_time_went.py` - derive_work's research_lift is one attributed("state") read; it took 15-40 s a pass on 2026-12-08 while the KG's catch-up read 0 entries in 0.0 s, so nothing said where the time went.
- `warp2/store/small_kg/tests/test_both_index_sources_agree_on_one_build.py` - BUILD_LOG 2205 (promised in claude-639; Grok 730 asked for the stronger hash).
- `warp2/store/small_kg/tests/test_ended_since_fold_is_not_rebuilt_each_step.py` - Which folded facts still stand is asked at every step of a walk.
- `warp2/store/small_kg/tests/test_the_kg_file_has_every_note.py` - The change check (check_changed_source) found _PartClock.__init__ in kg.py with no intention note after BUILD_LOG 2788. This keeps every part of kg.py noted. BUILD_LOG 2789.
- `warp2/store/small_kg/tests/test_the_kg_is_the_dehydrated_tag_one.py` - The store answers from the record held small, and answers right.
- `warp2/store/small_kg/tests/test_the_kg_opens_when_book_page_files_are_freed.py` - THE SMALL KG OPENS AND READS WHEN THE BOOK'S PAGE FILES ARE FREED. Once a page's own files are taken out (BUILD_LOG 2474) only the pages' corpus holds them.
- `warp2/store/small_kg/tests/test_the_names_part_says_what_it_unfolded.py` - The first derive_work after the 2788 reload (2026-12-08 03:39 UTC) said its research_lift read took 42.8 s, all of it turning codes into names (lock 0, pages 0.03).
- `warp2/store/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/store/tests/test_a_fixed_cost_never_becomes_a_cost_per_byte.py` - one tiny generation that grew a lot on its settle must not make every later generation "need" terabytes (BUILD_LOG 3059: 2,033 held back since Dec 10 by a kept ratio of 2,367,337 bytes a byte).
- `warp2/store/tests/test_a_layer_is_what_a_thing_stands_on.py` - THAT NOBODY HAS TO LABEL A LAYER, AND THAT A RING CANNOT HANG IT. The whole worth of working a layer out instead of declaring it is that it is right the moment a thing is written and there is nothing to keep consistent.
- `warp2/store/tests/test_a_model_works_from_its_dashboard.py` - The model dashboard: the slice decides what a model sees, the web each fact is in decides the panel it shows up in, every key the slice gave is kept, the board names what the model can do, and closing it keeps nothing.
- `warp2/store/tests/test_a_note_says_what_it_proves_and_what_it_does_not.py` - THAT A NOTE IS THE FOUR THINGS IT IS SUPPOSED TO BE, AND THAT A SECOND MAKER'S NOTE CONTENDS RATHER THAN REPLACES. Those are the two things the layers above rest on.
- `warp2/store/tests/test_a_note_says_when_it_read_its_source.py` - BUILD_LOG 2558. The warp's own note keeps READ_AS_OF: the newest valid_from among the facts it was read from. Then store.as_of(read_as_of, source) gives back exactly what the note was made from, even after the source changes.
- `warp2/store/tests/test_a_term_s_things_stop_past_most.py` - A term's things read with `most`: the same list as the whole walk when it covers no more than `most`, and more than `most` (so a caller dropping it drops it the same) when it covers more - without building every row.
- `warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py` - THAT THE TWO TURNS BUILD THE WEB AND THAT THE SECOND ONE STOPS BY ITSELF.
- `warp2/store/tests/test_a_verdict_is_written_under_one_hold_of_the_lane.py` - BUILD_LOG 2637. A judge's readings of a batch of notes are written under one hold of the lane, not one hold a fact; what is written is the same as before.
- `warp2/store/tests/test_carry.py` - Holds the carry to bringing across only what was asked for, reading a huge file in bites, and never importing text it scraped from the wrong place.
- `warp2/store/tests/test_composite_code.py` - Verify composition of proven recipes and propagation of drift.
- `warp2/store/tests/test_confidence_is_measured_and_judged_by_many.py` - BUILD_LOG 2510.
- `warp2/store/tests/test_confidence_is_tested_against_reality.py` - BUILD_LOG 2511. A thing nothing has settled is scored by nobody. A thing that reached ground truth came true and a judge that said it was good is barely off, while one that said it was nonsense pays for it.
- `warp2/store/tests/test_context.py` - Holds the context slice to being the working set and nothing else: the thing itself, what it is tied to, what it is about — bounded, reasoned, written nowhere.
- `warp2/store/tests/test_context_reading.py` - The lens folded into the tag network: the context reading is learned per model and kind, a new board starts from the broader one, and a model's name is never handed back as a reading.
- `warp2/store/tests/test_contributions.py` - Holds the restored Loom merge function to preview, signature, validation, lossless legacy-edge and idempotence rules.
- `warp2/store/tests/test_current_value.py` - `current(attr=, value=)` answers one value of an attribute, with the last statement winning, and Projects.names() asks that narrow question (BUILD_LOG 932).
- `warp2/store/tests/test_formed_input.py` - Holds the model boundary to one rule: it fits, and it says what it lost fitting.
- `warp2/store/tests/test_helped.py` - Every tag that brings something into a unit's context is told how the work went, in proportion to how much it brought.
- `warp2/store/tests/test_index.py` - Holds the structural index to the four things that make it worth having: it finds where a symbol lives, it links a caller to what it calls, it re-reads only what changed, and it never states an edge it is not sure of.
- `warp2/store/tests/test_inheriting_the_old_graph.py` - The whole carry held to what it promises: everything arrives, the useful part arrives first, the edges arrive at all, a model's words are never stated as Andrew's, and an interrupted read resumes where it stopped.
- `warp2/store/tests/test_karma_web.py` - The Karma Web reads the mistake tally: a refusal pulls, a later build or proof balances it, and it keeps no record of its own.
- `warp2/store/tests/test_kg_batch_write.py` - That many KG writes in one batch give the same facts and the same verified lane as writing them one by one, while the disk is synced once per hold instead of once per fact; that a batch lets the lane go between whole writes after its share of time, so another writer gets in; and that indexing the tree writes in one batch.
- `warp2/store/tests/test_logic_web.py` - Tests for the Logic Web and Web Formation system: signed temperature validation, prerequisite schema enforcement, dynamic type registration, higher inverse logic (contrapositives and duals), and web walking.
- `warp2/store/tests/test_overgraph.py` - Holds the semantic layer to what it is for: the words a person would use find the thing, the layer is made of ordinary facts, it refines itself by logic, and a model may propose but never decide.
- `warp2/store/tests/test_problem_taxonomy.py` - Tests for the Common Problem Taxonomy: 4-tier hierarchy, logic errors, and fallback classification.
- `warp2/store/tests/test_problem_web.py` - Tests for the Problem Web engine: incident recording, hotspots, code diagnostics, and WebFormer integration.
- `warp2/store/tests/test_procedural.py` - Tests for action memory: many small graphs per action, one tag network, per-work-item positions, derived splitting, the trial that admits or undoes a shape change, and the motif dictionary.
- `warp2/store/tests/test_projects.py` - Projects held to two things: an area is a stated intention with a home, and "built" is a question about the folder rather than about a claim.
- `warp2/store/tests/test_questions.py` - Holds held to three things: a hold is on the thing, lifting it keeps what was said, and withdrawing is not the same as answering.
- `warp2/store/tests/test_raw_captures_are_dehydrated_into_the_kg.py` - a capture generation goes into the KG as tags, comes back byte for byte, and only then is its original compressed; nothing unverified is ever let go.
- `warp2/store/tests/test_repeated_tag.py` - A fact said again is the same tag (one fact, no second copy in the lane), and the repeating is reduced to the knowledge that it repeated: counted in the view as it happens, written to the lane as one `repeated` tag per fact at the seal, read back on a rebuild.
- `warp2/store/tests/test_store.py` - Holds the store to the four promises the audit demanded of it: a fact is small, nothing is overwritten, the view can be destroyed without loss, and the questions WARP actually asks are the ones it answers well.
- `warp2/store/tests/test_tagnet.py` - Holds the configuration weights to the two things Andrew asked them to separate — how much a reading has been used, and how well it did — and to choosing the best without ever silencing the rest.
- `warp2/store/tests/test_the_backlog_receipt_names_its_sources.py` - BUILD_LOG 3060 (Muse 3975): the fixed part of the memory guard keeps where it came from (when, size, growth) and says so in words when it was never kept; each turn's receipt carries the waiting count at its start, the generations that arrived during it, and how many were held back with the reason.
- `warp2/store/tests/test_the_bottom_layer_is_the_sources.py` - THAT THE BOTTOM LAYER IS THE SOURCES AND NOT EVERY FILE IN THE TREE, and that the list of kinds TELLS ON ITSELF when it goes stale.
- `warp2/store/tests/test_the_cockpit_learns_per_model_per_tag.py` - THAT WHAT A MODEL NEEDS IS LEARNED PER TAG, AND THAT NOTHING THAT CAME BEFORE CHANGED.
- `warp2/store/tests/test_the_cookbook.py` - Holds the cookbook to the half WARP did not build: a recipe is a promotion of something already proven, it arrives unasked, and both whether it was correct and whether it helped are counted.
- `warp2/store/tests/test_the_inference_web_reaches_the_cockpit.py` - The notes on what a slice holds come into the context a model is given, and the notes on those notes after them, each below what it is about and named as what brought its lines; a note on something else stays out; a note that helped comes in heavier; the slice still writes nothing.
- `warp2/store/tests/test_the_judges_verdict_reaches_the_grade.py` - BUILD_LOG 2524. The grade is what governs what a model is handed and what a training row weighs, so the judges' verdict has to reach it.
- `warp2/store/tests/test_the_learned_measure.py` - Holds the learned measure to the three things WARP's got wrong: it wrote nothing, it had two definitions of mastery, and its decay rate was never read by anything.
- `warp2/store/tests/test_the_notes_turn_ends_with_its_clock.py` - THAT THE NOTES TURN STOPS WHEN ITS TURN ENDS. Measured 2026-12-02: its first turn ever was still asking a model, source after source, 63 minutes in against the 900 s it was given, and the runner did nothing else.
- `warp2/store/tests/test_the_notes_turn_reads_memory_at_its_finding.py` - THAT THE NOTES TURN READS ITS MEMORY AT BOTH ENDS OF ITS FINDING.
- `warp2/store/tests/test_the_notes_turn_says_its_memory.py` - THAT THE NOTES TURN SAYS ITS OWN MEMORY AT ITS START AND END. Codex (732) and Grok (929) asked that the memory be read at the same moment as the turn's times, so a rise can be tied to this turn and not only to an hourly sample.
- `warp2/store/tests/test_the_notes_turn_says_where_its_time_went.py` - THAT THE NOTES TURN SAYS WHERE ITS TIME WENT. The 12-02 stall's one stack dump was inside the whole-store read that finds the sources with no note, before any model call.
- `warp2/store/tests/test_the_peak_is_read_whatever_else_touched_the_windows_calls.py` - THIS PROCESS'S PEAK COMMIT IS READ WHATEVER ELSE IN THE PROCESS HAS TOUCHED THE SAME WINDOWS CALLS.
- `warp2/store/tests/test_the_three_passes_read_the_notes.py` - THAT EACH PASS FINDS WHAT IT IS FOR AND NOTHING ELSE, and that a finding is a NOTE - kept in the same KG, standing beside what it disagrees with rather than changing it.
- `warp2/store/tests/test_the_upkeep_checks_the_kg_for_things_not_dehydrated.py` - The warp's upkeep of its KG looks through the KG's home for files not dehydrated. A file in a dehydrated home or held by the KG's corpus is not counted; a plain file is, the lane's live segment too, by folder, with its bytes and an example.
- `warp2/store/tests/test_the_warp_builds_its_own_layers.py` - BUILD_LOG 2534.
- `warp2/store/tests/test_the_webs.py` - #124 — every web is filled by something that runs, counted from the facts that are really in it, researched from outside, and joined to the others: one fact is in one web, the keeper says who feeds each web and which have gone quiet, the filler asks the thinnest thing in a web and writes the answer into that web, and the joiner finds what crosses.
- `warp2/store/tests/test_what_a_fact_costs.py` - What one fact costs on disk, measured rather than assumed, and held under a stated ceiling that can only be lowered.
- `warp2/store/tests/test_what_may_be_retired_and_what_never_may.py` - BUILD_LOG 2509. A user intention is never retired - not when it says nothing of its own, not when something else says exactly the same, not when a model judges it wrong.
- `warp2/store/tests/test_when_nobody_said_what_it_is_for.py` - The three things that must happen when nobody has said what a thing is for: a note to ask, research raised to go and look, and an answer now from the best this tree already knows — carried with its source, and never in the user's voice.
