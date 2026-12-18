# `warp2/chat_learning`

18 files of code (2,527 lines), 15 test files (1,345 lines). Made by `bench/code_map.py` from each file's own header.

> The chat's learning system.

## Code

### `warp2/chat_learning/__init__.py` (37 lines)

How the Eye learns to chat. The WARP's models act out scenarios — from datasets, from real chat turns, or made up by a model — and every model answers each turn. Every model tags every other's answer (tags are tokens: {name, says, why, weight}); the tags most of them agree on are what an answer is. The Eye sees each turn with the previous response beside it and is taught the agreed tags by tensegrity; how well each answer taught each tag is kept in a teaching ledger, which also says which model tags reliably and which answer conveys a thing best — and the best answer is the one the conversation goes on with. The Eye is taught to say the answers that went on, answers beside the models once it can, and in the live chat whoever best conveys what was said speaks (speaker.py).

- **Used by:** warp2/work/side/chat.py (ChatStep), warp2/ask/talk.py (ChatTurns), warp2/ask/window.py (ChatSpeaker); warp2/chat_learning/tests.
- **Uses:** warp2/chat_learning/{asking,scenario,simulate,tagging,ledger, shelf,datasets,turns,lessons,learning,speaker}.py.
- **User intention:** "Lets make the learning system for the chat. We need to make a simulation with the other models for it. It needs to follow the pattern we have and have all of them tag the responses of each other to simulated scenarios we can have them all learn off of this and form the previous response part from this. We also need to update the chat on all of this and at this point we need to start looking up datasets. This means we need to build in the current active from datasets and compress the rest.

### `warp2/chat_learning/asking.py` (92 lines)

Asking one model one thing, and reading JSON out of what it said. A model that fails or says nothing gives "" — one model's trouble never stops the others. JSON is read from the first opening bracket to its last closing one, since models wrap it in words. ask_why also gives the reason a model said nothing (2026-11-20). ask_why_id also gives the id of the house attempt, to join the house's line (BUILD_LOG 2250).

- **Used by:** warp2/chat_learning/{scenario,simulate,tagging}.py, warp2/wise_men/rounds.py (ask_why).
- **Uses:** (stdlib) json, re.
- **User intention:** the simulation is run by "the other models".

### `warp2/chat_learning/certainty.py` (55 lines)

Choosing at a known point of certainty. What is best can never be known; a choice is made when it is certain enough. The point is the one used across the Eye: one standard error — a record's mean, less and plus its standard error, is how low and how high it may truly be. A record seen fewer than twice has no known spread, so it could be anything (from minus to plus infinity) and is never ruled out. * `bounds` — how low and how high a record may truly be; * `certain_best` — the option whose low bound is at least every other option's high bound, or None when no option is certainly best; * `could_beat` — whether anything not yet tried could still beat what has been found. Tensegrity makes its choices the same way: it measures until the pattern is clear, then keeps what it measured best.

- **Used by:** warp2/chat_learning/{ledger,simulate,speaker}.py; tests.
- **Uses:** (stdlib) math.
- **User intention:** "you cant ever know what is best ever on anything. You have to make a choice at a known point of certainty. That was what the entire tensegrity system was meant to provide and in the view of the absolute add that way of thinking to the situation."

### `warp2/chat_learning/cuts.py` (96 lines)

THE HISTORY A RESPONSE IS GIVEN IS A CUT OF THE CONVERSATION, AND EVERY CUT IS JUDGED LATER. Each time the Eye looks at a response, or answers, the turns it was given as history (eye/conversation_look.py ConversationCut) are written down here a line each - which conversation, which turns of how many, how the cut was made, the response and what was agreed of it. The judge step reads the cuts it has not seen (since its place) and its word on each - IMPROVED, BEST POSSIBLE or FAILED, with its reason - is written beside the cuts (cut_verdicts.jsonl), keyed by the cut's own key, so how well each kind of cut does can be read and the cut made better from it.

- **Used by:** warp2/chat_learning/lessons.py (see, speak - each response's history cut, written down), warp2/chat_learning/learning.py (_eye_answer - the cut the Eye answered from), warp2/work/side/turn_judge.py (the judge reads the cuts and writes its word on each), warp2/chat_learning/tests/test_a_conversation_cut_is_written_and_judged_later.py.
- **Uses:** (stdlib) json, pathlib.
- **User intention:** "The history should be a cut of the conversation and that should be something that is judged later." BUILD_LOG 2718.

### `warp2/chat_learning/datasets.py` (185 lines)

Finding datasets and reading their conversations, from three places: * the Hugging Face hub — its search, most downloaded first, and the dataset viewer's rows, read a page at a time (no library needed); * the web — what research finds, with every Hugging Face dataset it names; * local files — .jsonl and .json under state/datasets/local. Every row is turned into a conversation ([{role, content}]) from the shapes datasets usually have: messages or conversations (role and content, or from and value), a dialog of alternating lines, prompt and response, instruction and output, question and answer. A row that is none of these is left alone. How pages are fetched (`get`) and how the web is searched (`look`) are given by the caller, so all of it runs without a network in tests. A row that asks about a picture is marked (about_a_picture, BUILD_LOG 1118): the chat's models never see the picture.

- **Used by:** warp2/chat_learning/learning.py; tests.
- **Uses:** (stdlib) json, pathlib, re, time, urllib. Web research's fetcher (warp2/research/look.py web_fetcher) is given by the caller.
- **User intention:** "at this point we need to start looking up datasets" — the Hugging Face hub, web research and local files.

### `warp2/chat_learning/even_share.py` (36 lines)

WHAT IS LEFT OF THE TURN, SHARED EVENLY AMONG THE PARTS STILL TO RUN. A chat lesson is three parts in order - the conversation looked at in its one instance, each agreed tag trained, the answer learned to say. Measured 2026-12-06 on a 300 s turn: the looks took 302 s, the tag training 161 s more, and saying got one step (0.3 s), so the Eye could never say an answer. Now each part is given its even share of what is left when it starts; what one part leaves unused goes to the parts after it. Outside a turn nothing is limited (None).

- **Used by:** warp2/chat_learning/learning.py (ChatLearning._act - the lessons' time shared among seeing, teaching and speaking), warp2/chat_learning/tests/test_the_lessons_time_is_shared_evenly.py.
- **Uses:** projects/behemoth_eye/eye/lesson_look.py (TurnLeft - what is left of the turn).
- **User intention:** "The chat should work and be trained the same way as the rest of it". (2026-10-02): "long waits for a possible failure are not acceptable". BUILD_LOG 2710.

### `warp2/chat_learning/eye_said.py` (81 lines)

WHAT THE EYE ITSELF SAID IN CHAT, KEPT. The ledger scores the models and the datasets, and the Eye was in none of it: measured 2026-11-30, 27 speakers were scored and the Eye was not one of them, because the taggers never agreed a tag on its answer. So nothing said how the Eye's own talking was going, and "no agreed judgments for the Eye" was the whole record. This keeps the plain facts of its answers: how many times it was asked, how many times it said nothing, how many times its answer was ONE WORD REPEATED, the longest reply it has given, and the last thing it said. Measured the same day: asked to say something, it answered "Health" repeated 1,164 times - which is why no tag was ever agreed on it. NOTHING HERE IS A SCORE. An answer no tagger agreed on earns no weight; putting a nought in the ledger for it would be a measure nobody made.

- **Used by:** warp2/chat_learning/learning.py (_act: every turn the Eye answered); warp2/chat_learning/tests/.
- **Uses:** warp2/chat_learning/files.py (read_json, write_json).
- **User intention:** "get it all done" - of the ways to improve things, judging the Eye's own chat answer, because it answers every turn and earns nothing.

### `warp2/chat_learning/files.py` (48 lines)

Read validated state and persist it atomically, quarantining corruption.

- **Used by:** chat-learning ledgers, shelves, and durable model state.
- **Uses:** stdlib JSON, os, time, pathlib; warp2.util atomic writes.
- **User intention:** saved learning state must survive interruption without silently accepting malformed or partial files.

### `warp2/chat_learning/learning.py` (431 lines)

One turn of the chat's learning: 1. every real chat turn waiting is acted out again: every model answers what Andrew said, beside the answer he was given, and all of it is tagged and learned from; 2. one scenario is acted out, chosen for what most needs teaching — the tag the Eye answers worst — from the rows in use first, then dehydrated rows that match, then datasets looked up — by the search words a model gave for the tag, asked once — (local files, the Hugging Face hub, what the web names), then made up by a model; a dataset's first usable row is used and the rest of the page is dehydrated; 3. the Eye sees it, is taught every agreed tag and to say the answers that went on (lessons.py), and the ledger takes every score; the Eye answers beside the models once it can speak; 4. a row stays in use while any tag it taught is still not answered right; otherwise it is dehydrated; 5.

- **Used by:** warp2/work/side/chat.py (ChatStep); tests.
- **Uses:** warp2/chat_learning/{scenario,simulate,lessons,ledger,shelf, datasets,turns,lesson_share,tagging}.py (tagging: TrustReset); projects/behemoth_eye/eye/warp_eye.py (through the WarpEye it is given); (stdlib) json, pathlib.
- **User intention:** the chat's learning — "a simulation with the other models", "start looking up datasets", "build in the current active from datasets and compress the rest", "gives the best to convey a said thing".

### `warp2/chat_learning/ledger.py` (141 lines)

The teaching ledger: the scores of everything that teaches, by what it is meant to teach. Five kinds of score are kept, each as an exact running mean and its count: * teaching — how much an answer (or a dataset row) lowered the rest of its set's loss when the Eye was taught one tag from it (from the tensegrity map), kept for whoever made it; * conveying — the agreed weight a speaker's answer earned for a thing it was meant to convey; * tagging — how far a model's tags matched what the taggers agreed; * held — the agreed weight an answer earned on a scenario held back (nothing was taught from it), so for the Eye it is what it does on what it has never been taught — its real measure; * judging — how far a model's stated confidence has sat from what turned out to be true (the Brier score of each reading against reality, warp2/store/calibration.py). Three kinds became five.

- **Used by:** warp2/chat_learning/{simulate,learning,tagging}.py; tests.
- **Uses:** (stdlib) json, os, pathlib.
- **User intention:** "There should be a system for all of this that takes in their scores from what they are meant to teach and gives the best to convey a said thing."

### `warp2/chat_learning/lesson_share.py` (208 lines)

A chat turn has two parts: asking the models (the conversation, its answers and their tags) and the lessons (the Eye sees it, is taught the agreed tags, and learns to say the answers). Before this, the asking ran until the turn's clock was spent, so the lessons began with no time left: the say lesson got one step, never more (BUILD_LOG 1102 did nothing live). Now the asking runs inside its own part of what is left of the turn, and the rest is kept for the lessons. The parts are split by what each part took last time (turn_split.split); with nothing measured yet, each gets half. What each part took is kept in state/chat_learning/lesson_pace.json.

- **Used by:** warp2/chat_learning/learning.py (ChatLearning._act); warp2/chat_learning/tests/test_the_say_lesson_keeps_its_share.py.
- **Uses:** projects/behemoth_eye/eye/turn_clock.py (the turn's one clock), projects/behemoth_eye/eye/turn_split.py (a turn split by measured pace), warp2/chat_learning/files.py; (stdlib) time, contextlib, pathlib.

### `warp2/chat_learning/lessons.py` (250 lines)

The Eye learning from one acted-out conversation. 1. It sees the conversation as it went, one turn at a time, as one continuing source (chat is continual input): each turn is a web — who said it, what they said (its words are tokens), and the tags the models agreed it is — with the previous response beside it, so the previous response part is formed from the conversation itself. 2. Every tag agreed on any answer is taught from every answer given at every step: the answers it was agreed on are what it is, the others what it is not. An answer is taught from its words alone, never its tags, so what is learned is what the words show. A tag the Eye has no concept for gets a synthetic pair of its name (a token given with no concept). Teaching is tensegrity's, in the time the turn was given; a tag out of time is taught as one weighted block (fix 7.5). 3.

- **Used by:** warp2/chat_learning/learning.py; tests.
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (WarpEye: the Eye, its pieces; learn_to_say; the Eye's train_set and block_set), projects/behemoth_eye/eye/heads (WEB; web.TOKEN), projects/behemoth_eye/eye/tensegrity/trainable.py (TrainingBudgetExpired), warp2/chat_learning/{ledger,tagging}.py.
- **User intention:** "we can have them all learn off of this and form the previous response part from this". (2026-12-05): "The eye works of of fucking concepts not god dam classes and the concepts should feed into bigger concepts".

### `warp2/chat_learning/scenario.py` (67 lines)

A scenario the models act out: what it is about, what the person says first, how many answers it runs for, the real conversation when it came from data (its person-side lines are used as they were, and its own answers join the others to be tagged), where it came from, and what it is meant to teach. A scenario is made from a dataset's conversation, from a real chat turn, or by a model asked to open a conversation on a topic and say how many answers back and forth it would take.

- **Used by:** warp2/chat_learning/{simulate,learning}.py; tests.
- **Uses:** warp2/chat_learning/asking.py; (stdlib) dataclasses.
- **User intention:** "a simulation with the other models ... to simulated scenarios".

### `warp2/chat_learning/shelf.py` (131 lines)

The dataset shelf: the rows in use are kept whole, and the rest are dehydrated. A row is active while it is being taught from; everything else becomes a dehydrated tag — {name: "row:<id>", says: its first words, why: where it came from, weight, sha: the SHA-256 of the row, packed: the row itself, gzip-compressed} — so nothing is lost and nothing sits in the way: a dehydrated row comes back exactly when it is wanted again (checked against its SHA). A row is known once, by its SHA, however many times it is found. Kept in state/chat_learning/active.json and dehydrated.jsonl.

- **Used by:** warp2/chat_learning/learning.py; tests.
- **Uses:** (stdlib) base64, gzip, hashlib, json, os, pathlib.
- **User intention:** "build in the current active from datasets and compress the rest" — as dehydrated tags.

### `warp2/chat_learning/simulate.py` (178 lines)

The models act out one scenario. The person's side is the real conversation's own lines when there is one, else one model plays the person (a different one each scenario) and may end it by saying [end]. At every answer, every model answers; a real conversation's own answer joins them. Every answer is tagged by every model that did not give it, and what they agree on is what it is. The conversation The Eye answers too, once it can speak, and is tagged like the others. The conversation goes on with the answer that best conveys what the scenario is meant to teach (or, when that is not known, what the answers were agreed to be): its own agreed weight for each thing, plus what its maker has taught and conveyed of it before (the ledger). It runs for the scenario's number of answers, or until the person ends it.

- **Used by:** warp2/chat_learning/learning.py; tests.
- **Uses:** warp2/chat_learning/{asking,tagging,ledger,certainty}.py; warp2/models/turn_wait.py (asks keep to the turn).
- **User intention:** "a simulation with the other models ... have all of them tag the responses of each other to simulated scenarios". "gives the best to convey a said thing".

### `warp2/chat_learning/speaker.py` (147 lines)

Who speaks in the chat: the one that best conveys what was said. What Andrew said is read by the Eye, and each tag the chat has been taught that the Eye finds in it counts by how strongly the Eye finds it. Every speaker is valued by the teaching ledger: each model by what it has taught and conveyed of those tags (ledger.conveys), the Eye by what it conveyed on scenarios held back from its teaching (ledger.held) — what it does on what it never learned; the best speaks. With nothing yet to tell them apart, each is valued by all it has conveyed, and the first model speaks when there is no record at all — as the chat always did. The Eye's own words are used only when it is chosen, and a model answers if it has nothing to say. One speaker a turn: the choice is made from the record, not by asking everyone.

- **Used by:** warp2/ask/window.py (the chat's `ask`), warp2/ask/talk.py (`speak`); tests.
- **Uses:** warp2/chat_learning/{ledger,certainty}.py, projects/behemoth_eye/eye/ warp_eye.py (WarpEye: readings, can_say, say), projects/behemoth_eye/eye/heads (WEB).
- **User intention:** "gives the best to convey a said thing"; the Eye in the chat's loop.

### `warp2/chat_learning/tagging.py` (183 lines)

Every model tags every other model's answer. A tag is WARP3's formed tag — {name, says, why, weight, holds} — with a weight from -1 to 1 (below nought: the answer fails at it). What an answer is, is what the taggers agree on: a tag is agreed when the taggers who gave it hold more than half of all the taggers' trust (the ledger's reliability of each); its weight is the trust-weighted mean over every tagger, a tagger who did not give it counting nought. How far each tagger's own tags matched the agreed ones (their overlap over their union) is what its trust is learned from. Taggers are asked most trusted first, and asking stops once the rest could not change what is agreed.

- **Used by:** warp2/chat_learning/{simulate,learning}.py; tests.
- **Uses:** warp2/chat_learning/{asking,ledger,files}.py.
- **User intention:** "have all of them tag the responses of each other". "tags are tokens".

### `warp2/chat_learning/turns.py` (161 lines)

Real chat turns, waiting to be learned from. Each turn of the WARP's chat — what Andrew said and what was answered — is added at once (cheap: one line), and the chat's learning takes them all and clears them, so a turn is learned from once and nothing piles up. Kept in state/chat_learning/turns.jsonl. A line that is not a whole turn is set aside in turns.set_aside.jsonl, kept whole; a turn whose learning fails waits behind the others (fix 6.4, check E6).

- **Used by:** warp2/ask/talk.py (every chat turn is kept), warp2/chat_learning/learning.py (and taught); tests.
- **Uses:** (stdlib) json, os, pathlib.
- **User intention:** "update the chat on all of this" — the Eye in the chat's loop.

## Tests

- `warp2/chat_learning/tests/__init__.py` - Package marker for the chat-learning tests.
- `warp2/chat_learning/tests/test_a_bad_chat_turn_is_set_aside.py` - Fix 6.4 (check E6).
- `warp2/chat_learning/tests/test_a_conversation_cut_is_written_and_judged_later.py` - A response's history is a cut of its conversation; each cut is written down with what was kept, what was left out and the response; the judge step reads the cuts it has not seen, and its word on each is kept beside the cuts and goes on the Eye's record.
- `warp2/chat_learning/tests/test_a_lesson_claims_its_setup.py` - BUILD_LOG 1117 (Muse-1093, Antigravity-306): a lesson pays a fixed setup before its first row, so its claim is setup + rows x cost per row.
- `warp2/chat_learning/tests/test_a_slow_page_has_a_whole_call_time.py` - A page that trickles in (each piece inside the per-read timeout, the whole far past it) is given up at its whole-call time, not waited out; a page bigger than its size is given up too; a normal page still reads.
- `warp2/chat_learning/tests/test_an_answer_measured_to_teach_worse_is_left_out.py` - NEVER TEACH FROM WHAT MEASURED WORSE. A teaching score is how much the rest of the set's loss fell when the Eye was taught one tag from that answer, so a negative score is an answer measured to make the Eye worse at that thing.
- `warp2/chat_learning/tests/test_chat_learning.py` - The chat's learning, checked by running it with models that always answer the same way: tags parsed and agreed by trust; the ledger's running means and its best to convey; the shelf keeping rows in use whole and the rest dehydrated, restored exactly; dataset rows read from the shapes datasets have, and the hub read through a fake page fetcher; the models acting out a scenario and the best answer going on; the Eye seeing it with the previous response beside it and being taught the agreed tags; real chat turns kept and learned from once.
- `warp2/chat_learning/tests/test_chat_teaching_has_its_turns_time.py` - Fix 7.5 (and check C6 for the chat): the chat's teaching has the time its turn was given. Each agreed tag's tensegrity map gets what is left; a tag out of time is taught as one weighted block.
- `warp2/chat_learning/tests/test_held_scenarios_get_a_turn.py` - Repeated training cannot consume the held-back evaluation turn.
- `warp2/chat_learning/tests/test_silence_earns_no_trust.py` - The chat's tagging can agree again (BUILD_LOG 1118): a tagger that gives no tags earns no trust, even when nothing was agreed; the trust earned under the old rule is forgotten once and only once; taggers are shown the names already in use; a row about a picture is no conversation for the chat; and with a silent model and two that tag alike, the reply gets an agreed tag.
- `warp2/chat_learning/tests/test_the_eye_speaks_when_its_say_pair_is_in_its_book.py` - The say pair is kept in the Eye's tensor book, not as a file; the chat speaker counts the Eye as a speaker when the book holds it and it has learned to say something, and not before.
- `warp2/chat_learning/tests/test_the_lessons_claim_what_finishing_takes.py` - BUILD_LOG 1115 (Muse-1092): the lessons' share of a chat turn is claimed by what finishing this set takes - rows expected times the latest cost of one row, at least one row - so a small set that finished early does not starve a bigger set on the next turn.
- `warp2/chat_learning/tests/test_the_lessons_time_is_shared_evenly.py` - A chat lesson's parts each get an even share of what is left of the turn when they start; what one leaves goes on to the rest; outside a turn nothing is limited.
- `warp2/chat_learning/tests/test_the_say_lesson_keeps_its_share.py` - BUILD_LOG 1113: a chat turn's asking runs in its own part of the turn and the rest is kept for the lessons, so the say lesson does not start after the turn is spent.
- `warp2/chat_learning/tests/test_what_the_eye_said_in_chat_is_written_down.py` - THE EYE'S OWN CHAT RECORD. It answers every turn and the ledger had no row for it, because no tagger ever agreed a tag on its answer - so nothing said how its talking was going.
