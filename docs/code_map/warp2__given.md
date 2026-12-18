# `warp2/given`

13 files of code (848 lines), 8 test files (682 lines). Made by `bench/code_map.py` from each file's own header.

> What a model is given with its work, chosen and measured.

## Code

### `warp2/given/__init__.py` (31 lines)

WHAT A MODEL IS GIVEN WITH ITS WORK, chosen and measured. Some lines of a model's prompt are skill text - the skill's own line, a hint, the general coding rules, the test rules, the part's connection web. Research (claude/skills_help_hurt_research_2026_11_14.md) found such text helps a model only while it has not learned it, sometimes hurts, and must be measured per skill and per model. Here each such part is given or held for each try, and the tries are counted with it and without it. In the WARP's Eye, the concept side is a hierarchy of the skills done (each skill its own concept pairs, parent over child), and each part at each sub-task has its own action pair (give or hold - a thing the computer does).

- **Used by:** warp2/models/worker.py (parts.py), warp2/work/loop.py and warp2/run.py (giver.py).
- **Uses:** nothing.
- **User intention:** "skills not always helping models and sometimes hurting them when the models has internalized the skill we need to adapt our setup for skills to handle this while we speclize to task and break them down into smaller task this should happen and work in the models like the concept pairs and they should all have their own concept pairs". 18:47: "Action pairs are meant to be things that the computer does, so I guess that should be the defining line.

### `warp2/given/arms.py` (58 lines)

The two arms of one skill part for one model at one sub-task: the tries where the part was given and the tries where it was held, each counted as passed or failed. Newer tries count more: the i-th try of n weighs (i + 1) / (n + 1), so the newest weighs nearly one and the oldest nearly nothing. That is what lets the count notice a model that has since learned the skill - old tries fade as new ones come in, and the arm with old tries grows unsure again and is tried again. Each arm's pass rate is read as a Beta(1 + passes, 1 + fails): a rate and how unsure it is, with no try at all reading as one half, unsure.

- **Used by:** warp2/given/giver.py (one Arms per sub-task, part and model), warp2/given/rule.py, warp2/given/tags.py (read it).
- **Uses:** nothing.
- **User intention:** measure each skill with and without, per model (research: SKILL0, arXiv 2604.02268 - a skill's help rises, peaks and falls as the model learns it; Beyond Gain, arXiv 2610.32322 - the verdict belongs to the skill and the model together).

### `warp2/given/giver.py` (203 lines)

WHETHER EACH SKILL PART GOES TO THE MODEL, try by try. * choose(): the counting rule (rule.py) says how often to hold the part for this sub-task and model. The part's ACTION PAIR - a decision point "give_<sub-task>_<part>" with choices give and hold, a part of the WARP's Eye like every decision (warp2/decide/) - is asked every time, reading the work (piece.py) and the counts (tags.py), and shadows the rule; once it is surely better than the rule (graduated: two standard errors, the decide/ standard) its share is used instead. The choice is drawn from the share, so both arms keep being measured while either is unsure.

- **Used by:** warp2/work/loop.py (Loop.giver - made once, handed to the worker at use), warp2/models/worker.py (choose before a part goes into a prompt; saw / dropped after the try), warp2/run.py (`skills` - what each model is given and why).
- **Uses:** warp2/given/arms.py, rule.py, label.py, tags.py, tries.py, states.py, parts.py, piece.py, skill_tree.py, skill_concepts.py, settle_bracket.py (each settlement measured, BUILD_LOG 2877); warp2/decide/ (a Decider per point - the action pair, through the WARP's Eye); warp2/record/swallowed.py (noted); stdlib random, pathlib.
- **User intention:** skills that a model has taken in, or that hurt it, must not keep being given; specialise to the task and break it into smaller ones; each with its own concept pairs; "Action pairs are meant to be things that the computer does". 20:56: "the concept side should be a hierarchy of of skills done". Research: claude/skills_help_hurt_research_2026_11_14.md.

### `warp2/given/label.py` (29 lines)

THE CHANCE HOLDING WAS RIGHT FOR ONE TRY. Holding is right when the model passes without the part: it saves the room and adds no noise. held, passed  -> 1   (it did without it) held, failed  -> 0   (it needed it) given, either -> the held rate before this try - a given try says nothing about this piece without the part, so the best that is known is how often the model passes without it.

- **Used by:** warp2/given/giver.py (what the give-or-hold action pair is taught after each try).
- **Uses:** nothing.
- **User intention:** the action pair (give or hold, a thing the computer does) is taught by what the try showed.

### `warp2/given/parts.py` (62 lines)

The prompt parts that are skill text, and the sub-task a unit is. skill line     - "the skill: <name> - <intention>" (practice) rule hint      - the worked examples are the rule for every input coding rules   - the general rules for writing python test rules     - how a test is written connection web - what the part being worked on connects to Never held: the obligations (what the work is judged by - the model is always told them, and checks are what research found helps), the target, why the last try was refused, a split's size, an owed rule, where it may write, how to answer, and the context. The sub-task is the kind of work; practice is split by its skill, so each skill is measured on its own.

- **Used by:** warp2/models/worker.py (names the parts it may hold, and the sub-task each unit is), warp2/given/giver.py (point names).
- **Uses:** stdlib re.
- **User intention:** "while we speclize to task and break them down into smaller task" - every part is measured per sub-task, per model. Research: The Regression Tax (arXiv 2607.22520) - a skill's name and description alone change answers, generic steps hurt most, and checks help; SkillsBench (arXiv 2602.12670) - small, focused skills help, long all-covering ones hurt.

### `warp2/given/piece.py` (30 lines)

The work as named numbers, no text: its kind and each word of its target (the path's folders and name split at anything not a letter or digit), each a tag of strength one.

- **Used by:** warp2/given/giver.py (what the skill concepts and the give-or-hold action pair read about the work).
- **Uses:** stdlib re.
- **User intention:** action models that never use text; (2026-11-14) each skill done is a concept the Eye learns to tell apart.

### `warp2/given/rule.py` (68 lines)

HOW OFTEN TO HOLD A PART BACK, from its two arms - a share, never a cut: hold = P(held does as well as given, less what the part costs) x (1 - not covered) x how much it has been tried given * P(...) is the chance the held rate u is at least the given rate a less the part's cost, from both rates and how unsure each is. Unsure arms hold near half the time, so both keep being measured; a sure answer moves it toward nought or one. * The cost is the room the part takes: its characters over the characters this model can be given (nought when it declares none). Where both arms pass, the cost tips it to holding - the model has taken the skill in, and the part is only noise and room. * Not covered (fails either way) keeps the part given: neither the model nor the part does it, and dropping the part would mark the skill as learned when it is not.

- **Used by:** warp2/given/giver.py (the counting rule's share; the Eye's action pair takes over only once it is surely better).
- **Uses:** warp2/given/arms.py (the two rates), warp2/given/states.py (not covered); stdlib math.
- **User intention:** skills given only while they help the model, held once it has learned them or when they hurt, never dropped where nothing covers the work. Research: SKILL0 (arXiv 2604.02268, skills withdrawn as they are learned), The Regression Tax (arXiv 2607.22520, skills break work the model could already do), Beyond Gain (arXiv 2610.32322, never retire what is not covered).

### `warp2/given/settle_bracket.py` (127 lines)

A PASSIVE MEASURE AROUND EACH GIVER SETTLEMENT. For every ticket the Giver settles (the action pair taught through the WARP's Eye, then the Eye saved) and every skill kept, one line goes into state/diagnostics/giver_brackets.jsonl: when, which process, which ticket (id, sub-task key, part, model), what was done (settled, no point, failed), private memory before and after, and the seconds. It forces nothing: no teaching, no save, no replay - it only reads the memory counters around the work the try already does. So the record can say how many settlements one do_work made and what each one cost, which the whole-step grew_mb (BUILD_LOG 2857) cannot split. A failure to measure or to write is said (noted) and never stops the settlement.

- **Used by:** warp2/given/giver.py (Giver._settle, Giver._keep_skill - each Eye touch of a try's tickets is bracketed here).
- **Uses:** warp2/control/inside.py (_process_memory: this process's private and working memory, Windows counters); warp2/record/swallowed.py (noted); warp2/record/intent_now.py (the intent key of the step this runs inside, BUILD_LOG 2878); stdlib json, os, time, pathlib.

### `warp2/given/skill_concepts.py` (73 lines)

THE CONCEPT SIDE: A HIERARCHY OF SKILLS DONE, as concept pairs of the WARP's Eye. Each skill on the tree is a part of the Eye, "skill: <name>", whose classes are the skills done under it and itself - so "skill: syntax: testing" is the concept pair for testing work within syntax, and "skill: testing: testing" for testing itself. Each part is also an Eye task with its own task concept and action thing. A skill done is kept at every skill on its path - at each, as the next skill down, and at its own as itself - and for the master, named with its part. The WARP's Eye step trains them at its own measured pace (the WARP trains the Eye); nothing is taught in the middle of a model's work. A new skill done joins its parent's part as a new class, keeping what the others learned. The Eye's own hierarchy, from what fires together, can regroup them.

- **Used by:** warp2/given/giver.py (each skill done kept once a try).
- **Uses:** projects/behemoth_eye/eye/warp_eye.py (WarpEye - part, keep; EVERYTHING - the master is kept each example too), projects/behemoth_eye/eye/heads (WEB), projects/behemoth_eye/ pairs/fronts.py (VECTOR); warp2/given/skill_tree.py (the path, handed in).
- **User intention:** "the concept side should be a hierarchy of of skills done"; 18:35 "they should all have their own concept pairs". Chose: the bible's tree plus every sub-task done, the Eye refines it.

### `warp2/given/skill_tree.py` (51 lines)

THE HIERARCHY OF SKILLS DONE. A sub-task is a skill: a kind of work is the bible's skill of that name, and practice is the skill it practises. Its path runs from the root of the skill bible's tree down to it, over the `after` links: syntax at the root; testing, repair, data_processing, cookbook and every kind of work under it; architecture under testing; net_tokens under data_processing. A skill that comes after more than one is placed under the deepest of them (the most specific), ties by name, so the tree is one tree. A sub-task the bible does not describe is a root of its own. This is only where the tree starts: each skill is a concept of the WARP's Eye, and the Eye's own hierarchy (what fires together) can regroup it.

- **Used by:** warp2/given/giver.py (the path of every skill done, kept at each skill on it by skill_concepts.py).
- **Uses:** warp2/train/bible.py (named - each skill's `after`).
- **User intention:** "the concept side should be a hierarchy of of skills done". Chose: start from the bible's tree plus every sub-task done; the Eye refines it.

### `warp2/given/states.py` (35 lines)

The four states of a skill part for one model, from its two pass rates (given a, held u), as smooth shares that add up to one - never a cut: works       a(1 - u)        passes with it, fails without it taken in    a * u           passes either way - the model has learned it not covered (1 - a)(1 - u)  fails either way - neither supplies it hurts       (1 - a) * u     passes only without it

- **Used by:** warp2/given/giver.py (the strongest state for `run skills`), warp2/given/rule.py (not covered).
- **Uses:** nothing.
- **User intention:** the states are counts the rule and the give-or-hold action pair read - not concepts (20:56: "the concept side should be a hierarchy of of skills done"). Research: Beyond Gain (arXiv 2610.32322) names these four from with/without runs and warns that taken in and not covered look the same by gain alone.

### `warp2/given/tags.py` (27 lines)

The tags one try is read as - named numbers, no text: the model, both pass rates, how much each arm has been tried (n / (n + 2), 0..1, as the rule counts it) and the room the part takes.

- **Used by:** warp2/given/giver.py (what the give-or-hold action pair reads of the counts, beside the work itself, piece.py).
- **Uses:** warp2/given/arms.py (read through the Arms handed in).
- **User intention:** action models that never use text; (2026-11-14) the verdict is the model's own, so the model is a tag.

### `warp2/given/tries.py` (54 lines)

Every try of a skill part, one line each, in state/practice/given.jsonl, beside the skills table: the sub-task, the part, the model, whether the part was given, whether the work passed, and how often it was being held then. Appended, never rewritten; a torn line is skipped and said.

- **Used by:** warp2/given/giver.py (every try written; read back at start).
- **Uses:** warp2/util.py (now_iso), warp2/record/swallowed.py (noted); stdlib json, pathlib.
- **User intention:** "nothing the warp does is ever just thrown away" - every try is kept, so the counts can always be rebuilt and every try can be trained on.

## Tests

- `warp2/given/tests/__init__.py` - The tests of warp2/given/: the counting rule across the four states, the giver choosing, counting and keeping every try, the action pairs and the hierarchy of skills done in the Eye, and the worker giving or holding each skill part and telling how the try went.
- `warp2/given/tests/test_a_bracket_says_its_caller_and_a_step_its_peak.py` - (1) A Giver bracket line with no step intent says who called it and why no intent was there (a thread, or outside any step), so the first inferred line can be traced; a line with an intent stays as it was.
- `warp2/given/tests/test_a_giver_bracket_names_its_step_by_intent_key.py` - A Giver bracket written inside a step's body carries that step's intent key (the same key the step's journal line carries as "receipt") and says its join is exact; one written outside any step says its join is only inferred by pid+time.
- `warp2/given/tests/test_a_skill_part_is_held_once_the_model_does_as_well_without_it.py` - The counting rule across the four states: nothing held before it has been tried; works -> given; taken in -> held (the room it takes tips it); hurts -> held; not covered -> given.
- `warp2/given/tests/test_every_giver_settlement_is_measured_by_ticket.py` - Each ticket the Giver settles writes one line in state/diagnostics/giver_brackets.jsonl, keyed by the ticket, saying what was done (settled / no_point / failed) with memory before and after - and a settlement that fails is still written and never stops the try.
- `warp2/given/tests/test_the_giver_chooses_counts_and_keeps_every_try.py` - The giver with simulated models: one that passes only with the part is given it; one that passes only without it soon has it held; one that passes either way has it held once it costs room.
- `warp2/given/tests/test_the_skills_done_form_a_hierarchy_from_the_skill_bible.py` - The path of a skill done runs from the root of the skill bible's tree: syntax over testing over architecture, syntax over data_processing over net_tokens, every kind of work under syntax; a skill after more than one sits under the deepest; practice is the skill practised; a sub-task the bible does not describe is its own root.
- `warp2/given/tests/test_the_worker_gives_or_holds_skill_parts_and_says_how_the_try_went.py` - The worker with a Giver: a held part is left out of the prompt and a given one is in; the obligations are always there; how the gate judged the try is told back and written; the second model's try is its own; a model that raises counts nothing; with no Giver, or no model named, every part is given exactly as before.
