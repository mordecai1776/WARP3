# `warp2/wise_men`

7 files of code (759 lines), 7 test files (689 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/wise_men/__init__.py` (22 lines)

3 wise men training: several models train off each other's chat. Each model asks a question; all vote on the questions in as many categories as they can tell apart; all vote on which known question to try; all answer it; all vote on the answers the same way; every question and answer, with its votes, goes into the weighted training blocks; repeat. A few legacy models that are never trained vote too, as a known point. This is for chat only — the older chat learning (warp2/chat_learning) stays for the warp's own work.

- **Used by:** warp2/work/side/wise_men.py (WiseMenStep), the package's tests.
- **Uses:** nothing — marks the package.
- **User intention:** "It is a way to get several models to train off of each others chat." "There should be a legacy model that is never trained or changed and that will act like a known point." "Lets have the old system in there as well it is for self work and the 3 wise men is just for chat."

### `warp2/wise_men/ballot.py` (162 lines)

One voter's ballot: the items (questions, or answers) numbered from 1, scored in as many categories as the voter can tell apart, each score from -1 to 1. "correct" — how right it is against logic, maths and known results — is always asked for, so being right is always one of the things voted on. A voter that fails or says nothing gives an empty ballot; one model's trouble never stops the others. Item f (2026-10-23): "correct" is read by fixed-option scoring when the fleet gives token chances — one yes/no question per item, scored from the chance of "yes" — so that category cannot be unread. The other categories are open (the voter names them), so they stay on the text path. Each ballot says which path its "correct" came from. BUILD_LOG 2277: a ballot also keeps the id of the house attempt its text ask was ("sent"), so a vote the house cut joins the house's line by id.

- **Used by:** warp2/wise_men/rounds.py (WiseRound).
- **Uses:** warp2/chat_learning/asking.py (ask, json_in), the fleet's `chance` when it has one (warp2/models/fleet.py).
- **User intention:** "all models vote to see what question is best in as many categories as it can determine." "the training in logic math and known results will dig it out ... and since that will be one of the categories then it will have that too."

### `warp2/wise_men/blocks.py` (72 lines)

Every question and every answer goes into the standard weighted training blocks, with its votes tagged on as features. Domain "chat". The words to learn are kept as `gold_behavior`, which warp2/train/dataset.py reads as training text, and the block's intent is what was asked for (for an answer, the question). The weight follows the overall vote: -1 gives 0.05, 0 gives 0.5, 1 gives 1.0. Low-scored items are still kept as blocks (nothing is thrown away); the dataset only copies blocks at 0.5 and up, so only what the voters scored at or above even is copied.

- **Used by:** warp2/wise_men/rounds.py (WiseRound).
- **Uses:** warp2/train/training_blocks.py (TrainingBlock, the ingestor's record_block), warp2/util.py (sha256_hex, now_iso).
- **User intention:** "All of that is tagged to the question and they are all added to training" ... "then they all train on everything with the standard weighted block system of training we have".

### `warp2/wise_men/book.py` (86 lines)

Every question ever asked, kept in state/wise_men/questions.json: its words, who asked it, its score in each voted category, its overall score, and how many times it has been tried. The same question asked twice is one question. `choices` gives the questions to vote on for the next try: least tried first, then best scored — as many as fit in the smallest prompt room any voter has (no room said: all of them).

- **Used by:** warp2/wise_men/rounds.py (WiseRound).
- **Uses:** warp2/chat_learning/files.py (read_json, write_json), warp2/util.py (sha256_hex, now_iso).
- **User intention:** "Then it chose from all known questions to try by all of them voting."

### `warp2/wise_men/judges.py` (56 lines)

Who votes, and how much each vote counts. Every model in the fleet votes. A legacy model — one the roster marks `"legacy": true`, or one training does not train (warp2/train/learners.py is_learner), so it never changes — counts 1 every time: it is the known point. A learner counts by its trust in the ledger (how closely its votes have matched what was agreed), so a learner that drifts loses weight and the fixed ones hold the line.

- **Used by:** warp2/wise_men/rounds.py (WiseRound).
- **Uses:** the fleet it is given (names), the roster entries it is given (warp2/models/roster.py read), the ledger it is given (warp2/chat_learning/ledger.py trust), warp2/train/learners.py (is_learner — the one rule for who is a learner).
- **User intention:** "There should be a legacy model that is never trained or changed and that will act like a known point. With just a few in there doing the judging and voting it should stay on track."

### `warp2/wise_men/rounds.py` (265 lines)

One 3 wise men round, done one stage a turn so no turn is long: 1. ask      — every model asks one question; 2. judge    — every model votes on the new questions, in as many categories as it can tell apart; the votes are kept with each question and every question becomes a block; 3. choose   — every model votes on which known question to try; 4. answer   — every model answers it; 5. weigh    — every model votes on the answers the same way; the best answer becomes a block under its question; every answer and its votes is written to rounds.jsonl; then back to 1. Learners' trust follows how closely their votes matched what was agreed; legacy models always count 1. Where a stage gets nothing back (no model answered), it stays at that stage for next turn.

- **Used by:** warp2/work/side/wise_men.py (WiseMenStep).
- **Uses:** warp2/wise_men/{judges,ballot,tally,book,blocks}.py, warp2/chat_learning/asking.py (ask, ask_why, one_line), warp2/chat_learning/ledger.py (Ledger — each learner's trust), warp2/chat_learning/files.py (read_json, write_json).
- **User intention:** "Each model gives a question and all models vote to see what question is best in as many categories as it can determine. All of that is tagged to the question and they are all added to training. Then it chose from all known questions to try by all of them voting.

### `warp2/wise_men/tally.py` (96 lines)

All ballots counted into one result. A category is kept when the voters who scored it hold more than half of all the vote weight — one model's pet category does not count on its own — and "correct" is always kept. An item's score in a category is the weighted mean of the voters who scored it there. Its overall score is the mean of its category scores. Each voter's agreement (how close its scores were to what was agreed, 0 to 1) is given back, so a learner's trust can follow it. A count stands only when the voters who voted hold more than half of the panel's vote weight (`heard_enough`; fix 6.2, PoLL 2024).

- **Used by:** warp2/wise_men/rounds.py (WiseRound).
- **Uses:** warp2/wise_men/ballot.py (CORRECT).
- **User intention:** "the best in categories thing" — every item scored in each agreed category, the best chosen from that.

## Tests

- `warp2/wise_men/tests/__init__.py` - The tests of 3 wise men training (warp2/wise_men).
- `warp2/wise_men/tests/test_a_silent_answer_says_why.py` - When no model answers the chosen question, the round says why each one gave nothing (the error it raised, or "said nothing"), stays at the answer stage, and a later turn that is answered moves on as before.
- `warp2/wise_men/tests/test_a_vote_keeps_its_house_request_id.py` - BUILD_LOG 2277: a wise men ballot keeps the id of the house attempt its text ask was ("sent") - from the fleet when the voter answered, from the error when the house cut it - and the poll gathers them per voter, so a vote the house cut can be paired by id with the house's residency line.
- `warp2/wise_men/tests/test_a_vote_says_how_its_answer_was_heard.py` - BUILD_LOG 2278: a wise men ballot says how its text answer was heard - "read" (votes came out), "unread" (an answer came but no vote could be read from it) or "no answer: <why>" (the ask failed, e.g.
- `warp2/wise_men/tests/test_the_panel_counts_only_when_it_votes.py` - Fix 6.2 (checks E1, E2): the 3 wise men's votes decide.
- `warp2/wise_men/tests/test_the_wise_men_read_correct_by_chance.py` - Item f for the 3 wise men: a voter whose JSON cannot be read still gives a "correct" score when the fleet has token chances (no unread vote for that category); the chance wins over the text score; a fleet without chances keeps the text path; and the poll records which path each voter's "correct" used.
- `warp2/wise_men/tests/test_wise_men.py` - A whole 3 wise men round on a fake fleet: questions asked, judged by category ("correct" always among them), one chosen, answered, the best answer picked; every question and answer is a weighted block, and what scored at or above even reaches the training text.
