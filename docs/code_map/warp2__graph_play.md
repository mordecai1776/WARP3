# `warp2/graph_play`

5 files of code (682 lines), 7 test files (437 lines). Made by `bench/code_map.py` from each file's own header.

> The knowledge graph's self-play (Evolve on Graph), its public and private sides, and the paper as facts.

## Code

### `warp2/graph_play/__init__.py` (30 lines)

The knowledge graph playing against itself, as "Evolve on Graph" (arXiv 2610.35598) does: questions made from the graph's own shapes, each with its complete answer set from running it on the graph; one model writes the question, the models answer it from the graph, each answer scored against the set; the question weighed by how mixed the scores are (the edge of what they can do); all of it training blocks. And the graph's public and private sides, for when others add to it.

- **Used by:** warp2/work/side/graph_play.py (EvolveOnGraphStep).
- **Uses:** graph_play/sides.py, shapes.py, play.py, paper.py.
- **User intention:** "there's a new paper ... where they use something similar to what we were trying to do with the knowledge graph and creating the question answer system"; "Evolve on graph ... Add to the knowledge graph ... try to add that in too" (asked: all of it; both — the method in, and the paper as facts); "We also need to have a public and private side of the kg for when we start to add others"; (20:41) "just get it all in there". BUILD_LOG 894.

### `warp2/graph_play/paper.py` (99 lines)

The "Evolve on Graph" paper put into the knowledge graph as facts: the paper and what it is (title, authors, date, link), the methods it defines (the shapes with full answer sets, the proposer and solver playing, the reward at the edge of ability, the curriculum), what its results support, and where it falls short — on the public side (it is published), graded "judged" (read and summarised, not proven here). Writing it twice changes nothing (the store keeps one row per fact).

- **Used by:** warp2/work/side/graph_play.py (put in once, before the first round), graph_play/tests/test_graph_play.py.
- **Uses:** warp2/store/store.py (assert_fact, as_source), warp2/tags/grounding.py (JUDGED), graph_play/sides.py.
- **User intention:** "Evolve on graph. There's a little bit in that paper that I want you to read. Add to the knowledge graph." (asked: all of it; both.) BUILD_LOG 894.

### `warp2/graph_play/play.py` (263 lines)

One round of the graph playing against itself (Evolve on Graph, arXiv 2610.35598): 1. a shape is sampled — its kind picked by how well each kind has been at the edge of the answerers' ability (the curriculum: kinds whose questions got mixed scores come up more; harder ones join as the easy ones stop being mixed); 2. a model (the proposer, in turn) writes one question from it — the anchors' names and the links, the middles and answers hidden; a question that names a hidden thing, or is not a question, is thrown out; 3. the models (the solver) answer it TRIES times from the facts round its anchors (what the graph shows them); each answer is scored by F1 against the shape's complete answer set; 4. the question's reward is a bell curve of how spread its scores are — highest when some answers were right and some wrong; 5.

- **Used by:** warp2/work/side/graph_play.py (EvolveOnGraphStep), graph_play/tests/test_graph_play.py.
- **Uses:** graph_play/shapes.py, warp2/chat_learning/asking.py (ask_why_id, json_in), warp2/train/training_blocks.py (TrainingBlock), warp2/chat_learning/files.py; stdlib json, math, random, time. Each ask a round makes is kept on its line ("asks": role, model, house request id, seconds, characters) - BUILD_LOG 2328. BUILD_LOG 2445: an answer is matched by its plain name (plain_name) - quotes, leading colons and a space after a dot are not part of it.
- **User intention:** "Evolve on graph ... try to add that in too" (asked: all of it); "just get it all in there". BUILD_LOG 894.

### `warp2/graph_play/shapes.py` (164 lines)

Questions from the graph's own shapes (the paper's "symbolically verifiable topology synthesis"). A shape is sampled on facts that are true now and that the reader may see: a chain of one, two or three links from an anchor; a join (what two anchors both lead to); or a chain that ends in a join. The shape is then run on the graph as a query from its anchors, and its COMPLETE answer set kept — so every answer can be checked, with no person and no vote. A shape whose set is empty, too big, or has no names is dropped.

- **Used by:** graph_play/play.py, graph_play/tests/test_graph_play.py.
- **Uses:** warp2/store/store.py (current: what is true now), graph_play/sides.py; stdlib random.
- **User intention:** "Evolve on graph ... try to add that in too" (asked: all of it). BUILD_LOG 894.

### `warp2/graph_play/sides.py` (126 lines)

The graph's public and private sides. Each thing in the graph (a subject) is on one side, said by an attribute fact "side": "public", or "private:<owner>". A thing that says nothing is on the side its kind puts it (BUILD_LOG 1155, Andrew 2026-11-03 "Sort by kind"): world knowledge, proofs, skills, research, concepts, webs and the warp's own code public; everything else — his projects, files, chats, pictures, design words, and any kind not named — the warp owner's own (private). Someone added later puts their facts through `add`: their things on their own private side unless they say public. A reader sees the public side and their own private side, never another's; a fact is seen only when both its ends are.

- **Used by:** graph_play/shapes.py (reads only what the reader may see), graph_play/paper.py, graph_play/tests/test_graph_play.py, warp2/share/ (what leaves this machine is read through it).
- **Uses:** warp2/store/store.py (the one door: assert_fact, current).
- **User intention:** "We also need to have a public and private side of the kg for when we start to add others." BUILD_LOG 894.

## Tests

- `warp2/graph_play/tests/__init__.py` - The graph play tests as a package, as warp2/store/tests is (BUILD_LOG 894).
- `warp2/graph_play/tests/test_a_right_answer_is_scored_right_however_its_name_is_marked.py` - A graph-play answer that names the right thing is scored right even when the name carries marks that are not part of it: a leading colon or space (names made from ids like "x::_journal"), wrapping quotes, a space after a dot.
- `warp2/graph_play/tests/test_a_round_asks_keep_to_its_turn.py` - BUILD_LOG 2446: every ask a graph-play round makes keeps to the turn the round runs in. On 2026-11-30 one round held the runner from 08:16 UTC past 10:55, each granite ask allowed 6432 s; nothing tied the asks to the round's turn.
- `warp2/graph_play/tests/test_a_wide_walk_is_stopped_not_finished.py` - BUILD_LOG 2804: evolve_on_graph ran 6,000+ s (3.5x its usual) walking a hub's links, each thing checked on the dehydrated KG.
- `warp2/graph_play/tests/test_each_play_ask_keeps_its_request_id.py` - BUILD_LOG 2328: a graph-play round keeps one line per ask it made - role, model, the house request id, seconds and characters heard - so a long house answer joins its parent round by the id alone (Codex 649).
- `warp2/graph_play/tests/test_graph_play.py` - The graph playing against itself (BUILD_LOG 894): shapes sampled on the graph give their complete answer sets; a question naming a hidden thing is thrown out; answers are scored by F1 on the set and the question's reward is highest when the scores are mixed; a round writes its question and answers as weighted blocks and is kept; the paper is in the graph, on the public side; the private sides: another's private things are not seen, the public ones are, and what is already in the graph stays the owner's.
- `warp2/graph_play/tests/test_sides_by_kind.py` - The graph's sides by kind (BUILD_LOG 1155): world knowledge, research, concepts, webs, the Eye's knowledge, web pages and the warp's own code are public with nothing said; his projects, the archive, the state, the design words, things he asked, work on his projects, and any kind not named are his; what is said for a thing wins; a fact is public only when both its ends are.
