# `warp2/decide`

10 files of code (1,044 lines), 7 test files (589 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/decide/__init__.py` (22 lines)

Decision models: action models that never use text. Every choice WARP makes from a fixed list gets its own small model, built from the Eye's own unit, that answers with a probability for each choice. It learns from how each choice turned out, its probabilities are checked against the record, and it is only used once it beats the rule it shadows.

- **Used by:** warp2/work/loop.py (Loop.decisions), warp2/run.py (`decisions`).
- **Uses:** warp2/decide/registry.py.
- **User intention:** "there should be a system to make and use action models that never use text." And 2026-09-12: the system should make its own model for a new task that goes straight into the Eye; it should only graduate when it can do the work, and if it promotes something it should use it.

### `warp2/decide/calibration.py` (59 lines)

What a model's probability has actually meant so far. Each raw answer falls in one of ten bands; the band remembers how often it came true. The calibrated answer leans on that record as it grows.

- **Used by:** warp2/decide/decider.py.
- **Uses:** nothing outside the standard library.
- **User intention:** Everything scored must be trainable, with one universal confidence. Measured 2026-09-18: WARP said it was 80-99% sure of 294 file writes and 47% were accepted. A confidence nobody checks against the record is a guess with a number on it.

### `warp2/decide/decider.py` (221 lines)

One decision point: asked with the tags that describe the case and the rule's own answer; answers with calibrated probabilities and whether it has graduated. Settled later with what actually happened, which it learns from. Rebuilt from its ledger at start — or, when the saved Eye already holds its part taught on the ledger's first rows, carried on from there with only the newer rows.

- **Used by:** warp2/decide/registry.py (one per decision point), warp2/decide/ladder.py (the rungs above and below it), warp2/given/giver.py (give or hold each skill part; drop).
- **Uses:** warp2/decide/{model,calibration,standing,ledger}.py.
- **User intention:** "a system to make and use action models that never use text." Shadow until it can do the work; used once it has shown it can. LET GO WITH THE EYE (BUILD_LOG 2890): when the runner gives memory back and puts the Eye down, the decider drops its part of it too (`let_go`) and keeps its open decisions; the part comes back from the saved Eye the next time it is used (`_back`).

### `warp2/decide/gate_features.py` (170 lines)

The tags that describe one file about to be written — what kind of work, which project and folder, the shape of the code, how sure the old score was, how often this file was refused before and for what — built the same way live and from the journal, so the history the model is seeded with means what the live tags mean.

- **Used by:** warp2/work/loop.py (put_down: the tags for "will the gate accept this file"; and `before_writing` to rank who writes, both with the case's cockpit history), warp2/decide/registry.py (seed, once).
- **Uses:** warp2/decide/ledger.py, warp2/store/problem_web.py (what kind of problem the last refusal was), stdlib ast/json. Live, the cockpit's narrowed KG view arrives from warp2/work/loop.py.
- **User intention:** First decision model: "will the gate accept this?" Measured that day: WARP scored 294 writes at 800-999 out of 1000 and 47% were accepted.

### `warp2/decide/ladder.py` (77 lines)

The three rungs of one decision, smallest first: an automation (a fixed rule), an action model (a small learned model that never reads text), and a bigger model. The smallest rung that answers AND has proven itself decides; a bigger rung is asked only when the smaller ones cannot. Whatever the bigger rung says is kept as what the smaller one is measured against, so every time the big one is asked, the small one gets closer to not needing it.

- **Used by:** warp2/ask/talk.py (the turn_kind decision), warp2/work/loop.py (which model is asked to write).
- **Uses:** warp2/decide/decider.py (through what it is handed).
- **User intention:** "The warp should continually trying to make everything automations, if not action models, if not those bigger models. It should use the smallest and simplest forms of what it has. Then the bigger things should use the smaller things."

### `warp2/decide/ledger.py` (84 lines)

One file per decision point: every time it was asked (the features and what each side said) and, later, how it turned out. Append only.

- **Used by:** warp2/decide/decider.py, warp2/decide/gate_features.py (seeding).
- **Uses:** warp2/util.py; stdlib json.
- **User intention:** "a system to make and use action models that never use text." A model that learns from what happened needs what happened written down.

### `warp2/decide/model.py` (154 lines)

The action model for one decision: a part of the WARP's one Eye whose classes are the choices — named tags in, a probability per choice out. No text anywhere.

- **Used by:** warp2/decide/decider.py.
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (EyeBook — the WARP's one Eye; each decision is a part of it), projects/behemoth_eye/ pairs/fronts.py (VECTOR). Features go to the Eye as tag-tokens; a proven action of the Eye (WarpEye.proven, act) decides.
- **User intention:** "a system to make and use action models that never use text." And 2026-09-19: "everywhere the eye trains or is use it should be replaced for now in the warp"; then: "get the eye in place of the pop network in all places where the master is the entire eye and all the rest are just parts."

### `warp2/decide/registry.py` (67 lines)

Every decision point, made the first time it is asked for. A point that has a way to learn from past runs is seeded from them once.

- **Used by:** warp2/decide/__init__.py, warp2/work/loop.py, warp2/run.py, warp2/ask/window.py (handed to Talk).
- **Uses:** warp2/decide/decider.py, warp2/decide/gate_features.py (seeding).
- **User intention:** The system should make its own model for a new task. A new kind of decision gets its own model the moment it is first asked about. LET GO WITH THE EYE (BUILD_LOG 2890): every decider this process made is known (a weak set), so putting the Eye down (warp2/models/free_card.py) can make each drop its part of it (`let_go_everywhere`).

### `warp2/decide/standing.py` (145 lines)

Whether a decision model has earned its place: its probability is scored against the rule it shadows on every decision, BEFORE it learned from that decision, and it graduates only when it is better by more than its own noise. (2026-10-24) It is also scored against the plainest guess — how often each outcome has happened so far — as the drift candle, with a running recent temperature, so a model that only beats a bad rule shows.

- **Used by:** warp2/decide/decider.py.
- **Uses:** stdlib math.
- **User intention:** "It should only graduate when it can do the work." And: "if it promotes something it should use it."

### `warp2/decide/turn_kind.py` (45 lines)

The decision "what kind of turn is this": a picture, a clip, a project, a comment on something, an intention, or just talk. The tags are the words he used — no sentence is read, only which words are there.

- **Used by:** warp2/ask/talk.py.
- **Uses:** stdlib re.
- **User intention:** "make everything automations, if not action models, if not those bigger models." The window's keyword rules are the automation; this is the action model under the local language model.

## Tests

- `warp2/decide/tests/__init__.py` - Package marker for the decision-model tests.
- `warp2/decide/tests/test_cockpit_tags.py` - The gate-acceptance decision gets the case's history from the cockpit: the few tags that brought most of the narrowed KG view, with their share in steps, and how many tags it came from.
- `warp2/decide/tests/test_decisions.py` - A decision model is made when first asked, learns from outcomes, is scored only on decisions it had not learned from, graduates only when it beats the rule by more than its noise, and is rebuilt the same from its ledger.
- `warp2/decide/tests/test_ladder.py` - The smallest proven rung answers: an automation first, the action model once its record says it is not worse than the bigger model, the bigger model otherwise. The bigger model's answers are what the small one is measured against.
- `warp2/decide/tests/test_putting_the_eye_down_frees_the_deciders_part.py` - BUILD_LOG 2890. Putting the Eye down to give memory back must free it: the decision points held their parts of the Eye, a part holds its Eye, so the old code freed nothing (do_work grew the runner 28 GB and gave back 0 MB on 2026-12-12).
- `warp2/decide/tests/test_standing_against_base.py` - A decision model is also scored against the plainest guess — how often each outcome has happened so far — not only against the rule it shadows.
- `warp2/decide/tests/test_who_writes_sees_history.py` - The "who writes" ranking asks the gate_accepts model before any file exists. It now gets the case's cockpit history as the same kg tags the gate decision gets after writing; with no history, the tags are as before.
