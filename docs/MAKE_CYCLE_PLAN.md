# WARP2/docs/MAKE_CYCLE_PLAN.md
#
# Pathway   : WARP2/docs/MAKE_CYCLE_PLAN.md
# Used by   : Andrew, and whoever builds the make cycle.
# Uses      : nothing (a plan).
# Description: How a thing gets made — the cycle Andrew described, mapped onto
#   what WARP2 already has, what is missing, and the order to build it.
# User intention (Andrew, 2026-09-24): "When things are made they should not
#   just be made that would not be breaking it down into its smallest parts."
#   Research agent → Socratic agent + common problem agent → do the research →
#   KG agent plans adding it → models score and tag → planner → breaker →
#   each part, the same cycle, until all is done → train every model on
#   every score. Limits self-adjust; limit hit → other models, then a
#   training cycle. Common problems found → research for fixes → added to
#   the judges. Repeats count as fails. Past data through a narrowed KG view.
#   Then (same day): "This should be the slowest and most guarded plan for when
#   there are no confident models" — as models get more capable, tagging moves
#   to the end in one lump; train after every time no matter what; a final
#   evaluation of the whole thing; all models give tags; "designed to be slow
#   and to refine thousands of times more than it builds"; every part first
#   tries automations, then action models or ML, then bigger and bigger
#   things, wanting smaller parts for everything; all of it "tempered by how
#   well things are doing".
#   Then: all models tag so every model's tags, set against every other
#   model's scores, give a general view of capability and understanding; the
#   warp's whole action cycle changes (below); and the Eye's parts grow into
#   the master and pull in the models that fire before them (below). "It is
#   fine if it is really slow we are reaching for quality not speed."

# The make cycle — plan

## What happens today (the problem)

A build unit goes: derive → context slice → ONE model writes the whole file
(or the parts builder asks it one function at a time) → gate checks the
SHAPE → settle. No research first, nobody questions the task, nobody checks
for known mistakes before the work, one judge (the gate) that cannot tell a
real function from `bpy.data.asset_levels`, and the plan is never made or
broken down — the model is the plan. That is why slop gets through.

## The cycle — one STAGE, used at every level

Every level runs the same stage. Only what the stage makes changes:

| Level | The stage makes | Then |
|---|---|---|
| 1 task | understanding: what it is for, what is known, what is not | level 2 |
| 2 plan | the planner's plan: the steps and what each needs | level 3 |
| 3 breakdown | the breaker's parts: each step split to its smallest parts | level 4, per part |
| 4 part | the part itself (one function, one test, one file header) | next part; a part too big for its model's proven size goes back to 3 |

A stage, in order:

1. **Research agent** reads the task and the narrowed KG view, and raises
   what needs looking up (needs → the web lane answers them).
2. **Socratic agent** questions the task: what is assumed, what would make it
   wrong, what does it depend on. Its questions go to the KG as more research
   needs for this task.
3. **Common problem agent** reads what the stage is about to do and checks it
   against the problem web (every refusal, error and repeat ever recorded).
   A hit is marked, research for the fix is raised, the fix becomes a judge
   check (step 6), and the stage retries.
4. **Do it** — with the research answered, the stage makes its thing.
5. **KG agent** makes a plan to add what was learned to the KG.
6. **Judges** — several models each score the work (0–1) and give tags; the
   gate's mechanical checks and the fix-checks from step 3 run too. A repeat
   of an earlier failed answer is a fail.
7. **Pass** → added to the KG; every action of the stage becomes a training
   row. **Fail** → the stage restarts.

After the last part: every model trains on every score it was given or gave.

## Limits — none fixed

- Each retry limit is learned per stage and level, like `models/patience.py`:
  it starts at what the record shows successes usually took, and moves with
  every outcome.
- Limit hit → the stage goes to the next model (the fleet ladder / hand_over,
  the Eye first and the others as backup), with its own fresh limit.
- Every model hit its limit → a training round aimed at that stage's
  failures (the sore point), then the stage is tried again.


## Tempered by how well things are doing — one measured trust

Everything above is the SLOWEST, MOST GUARDED form, used when no model is
confident. How guarded a stage is comes from one number per role and model:
**trust**, 0 to 1, measured from its own record (how often its work passed the
judges and the final evaluation, recent work weighing more). Nothing switches
at a line; each thing moves with trust:

| At trust 0 (now) | As trust rises |
|---|---|
| every step of every stage runs | steps whose outcome never changes are asked less, in proportion |
| judged and tagged after every stage | judging and tagging move toward the end, until at high trust it is one big lump over the finished thing |
| many judges | fewer judges, weighted by how often each changed the outcome |
| retry limit small, then hand over | limit follows what successes actually took |

Trust falls the same way it rises: one failure in the final evaluation pulls
the stages back toward the guarded form.

## Every part: smallest solution first

In every stage, before a model writes anything, the maker climbs a ladder
and stops at the first rung that passes:

1. **automation** — code or a rule the tree already has (a recipe, a known
   pattern, a part code can write: parts/simple_body, from_siblings)
2. **action models** — the small learned action memory (store/procedural)
3. **ML** — a small trained model for this kind of thing (the Eye's parts)
4. **bigger and bigger models** — the fleet, smallest first

Which rung it starts on is weighted by how each rung has done on this kind of
part before; a rung that keeps passing is where it starts next time. When a
big model solves something, the cycle asks whether a smaller rung could learn
it (a new recipe, an action, training rows for the Eye) — so work moves DOWN
the ladder over time.

## Train every time, evaluate the whole

- **After every stage, pass or fail, it trains** on what it just did. A
  failure is never taught as the right answer — it sets the weight of the
  lesson, and the lesson is what passed (Andrew's standing rule).
- **All models give tags** on every piece of work, not only the judges; the
  tags are training for the tag network and for each model.
- **A final evaluation of the entire thing** when all parts are done: the
  whole runs (its tests, the running-code check, the judges over the whole),
  and its score flows back to every stage and every model that took part.
  This is what trust is measured from.

## Refine far more than build

The machine is meant to be slow and to refine thousands of times more than it
builds. So the loop's direction changes:

- A thing that exists is refined (re-judged, re-researched, broken smaller,
  moved down the ladder, re-trained on) far more often than a new thing is
  started. New building is worth doing only when refining has nothing worth
  more — measured by worth, not a fixed ratio.
- Every refine pass is the same cycle on something already made, so each one
  adds scores, tags and training.
- Speed is not a goal while trust is low; being right is.


## Why every model tags

Each model's tags on a piece of work are kept beside every other model's
tags and scores on the same work. Across many pieces this gives a general
view: which model understands which kind of thing (its tags agree with what
the work turned out to be), which judges well, which is overconfident. That
view is what trust, the ladder's start rung and who does what are read from.

## The warp's action cycle — the whole loop, in order

The loop stops being "one work item plus whichever side step is due". It is
one cycle, repeated:

1. **Chat and asked-for things** — anything Andrew asked for, done first
   (the inbox, chat, asked images).
2. **Queued work** — the next item the queue's worth picks, done as a make
   cycle (the stages above).
3. **Random research** — a research question from anywhere (frontier, weak
   spots, alternatives), handled as an action task: the same stages, so its
   answer is questioned, checked for common problems, judged and tagged.
4. **General training** — projects and datasets it can find: dataset search
   and refining, the Eye and its parts, Blender random training, trying the
   Eye on model tasks, model training rounds — anything that trains.
5. **Self-improvement** — look for ways to improve itself (weak spots, what
   keeps failing, slow steps, repeats); each one found becomes a project,
   done as an action task.
6. Repeat.

Every phase's share of time is tempered by how well things are doing: a
phase whose work keeps passing is given less time than one that keeps
failing, and none drops to nothing. The web lane keeps doing its part
(research, datasets) beside the card. Slow is fine: quality, not speed —
once trained, work with Andrew will be fast.


## Every task three times

Andrew: "every task should be done 3 times one by the normal models one by
the eyes small parts and one by the eye master." So each task (and each part
of it) is done by three makers side by side:

1. **the normal models** (the fleet, through the ladder),
2. **the Eye's small parts** (the part for that kind of thing),
3. **the Eye master** (EVERYTHING, built from the parts).

All three go through the same judges and tags. The best that passes is the
one kept; all three answers and their scores are training for all three —
the Eye learns from where the fleet did better, and the gap between the
three is the measured answer to "can the Eye take this job over yet". When
the Eye's answer keeps winning a kind of task, the Eye becomes first for it
and the fleet its backup, as Andrew set.

## The Eye: a model for every part, the master built from them, done twice

1. **A model for every part** — every kind of thing the Eye does has its own
   small part (this already exists: parts first, EVERYTHING last).
2. **Parts pull in what fires before them.** The Eye records, for each part,
   what was active just before it in the activation (another part, or an
   outside model the warp used). When the same one comes before a part often
   enough — counted against how often the part runs at all, so "enough" is a
   share, not a fixed number — that one is joined in with the part wherever
   the part is used elsewhere, and the joined pair is trained through the
   warp like anything else.
3. **The master is made of the parts.** Trained parts are placed into the
   master.
4. **Then everything again.** With the updated, combined master, every task
   is gone through again and all of it is trained again in that form — and
   the parts learn from the master's pass in turn.

## What already exists and gets used, not rebuilt

| Need | Already in WARP2 |
|---|---|
| research needs, answered off the card | research/need.py, work/web_lane.py |
| common problems on record | store/problem_web.py, train/mistakes.py, parts/blame.py |
| several judges, kept together | integrity/agree.py (Agreement) |
| narrowed KG view for one task | store/context.py (Context.slice) |
| smallest parts, sized per model | parts/ (PartsBuilder, outline_ask, body_ask), parts/reliable_size.py |
| switching models | Loop.hand_over, repair rounds |
| training on outcomes | train/ (rounds, fair check) |
| learned limits | models/patience.py |

## What is missing and gets built (each its own small file)

1. `make/stage.py` — one stage: the seven steps above, the retry, the limit.
2. `make/agents/` — one small file each: research, socratic, common_problem,
   kg_plan, planner, breaker. Each asks a model through the fleet with its own
   prompt, and returns plain data.
3. `make/judges.py` — several models score and tag; kept in Agreement; a pass
   is the weighted mean over the judges' own measured reliability, not a vote.
4. `make/repeats.py` — an answer (or a near copy) of one already failed is a fail.
5. `make/limits.py` — the learned retry limit per stage and level.
5b. `make/trust.py` — trust per role and model, from the record; every
   guard reads it.
5c. `make/ladder.py` — the smallest-solution ladder, weighted by past rungs.
5d. `make/final_eval.py` — the evaluation of the whole, fed back to all.
6. `make/cycle.py` — the levels in order, one work unit at a time, resumable:
   each stage's result is a fact, so a restart carries on where it was.
7. `make/training_rows.py` — every action and score into the training blocks
   (one per role: researcher, questioner, judge, planner, breaker, maker).
8. A gate check that **runs** the code in the shadow copy (imports it, makes
   its classes, calls its functions on simple input) — the slop seen today
   (`bpy.data.asset_levels`, "Replace this with your actual implementation",
   `self.score` hiding `score()`) all fails there.
9. Cockpit: the task's narrowed KG view and each stage's steps, live.

## How it runs in the loop

A build unit is no longer done in one `do_work`: the loop hands it to the
cycle, which takes one stage per pass (so the pass stays small and the record
shows each step). Research steps wait for the web lane without holding the
card: the unit stays open and "waiting on research" while other work goes on,
and moves on the pass after its needs are answered or set down.

## Build order, each proven before the next

1. Running-code gate check (stops today's slop now).
2. stage + limits + repeats + judges, with the four agents, at level 4 (parts)
   — replaces one-shot part asks.
3. planner + breaker (levels 2–3), then level 1.
4. trust + ladder + train after every stage + all models tag + final evaluation.
4b. the loop's direction: refine far more than build.
4c. the action cycle as the loop's order (chat → queue → random research →
    general training → self-improvement → repeat), shares by how well each goes.
4d. the Eye: what-fires-before record, joining, master from parts, second pass.
4e. every task three times: fleet, Eye parts, Eye master — best kept, all trained.
5. Cockpit view.

Each step: unit tests, a probe on the live tree with the warp stopped, then a
live watch — same as the web lane.

## Cost, said plainly

One part now takes many model calls instead of one (4 agents + 3 judges ≈ 7+),
so each thing is made slower, and far fewer bad things get through. The
research steps cost no card time (web lane). The judges are the biggest cost;
their number is learned — a judge whose scores never change the outcome is
asked less.


## Status — built 2026-09-24 (BUILD_LOG 169)

All of the above is in: the running-code gate checks, the stage at every
level with its agents, three makers, judges and learned limits, the ladder,
trust, repeats, the final evaluation fed back, lessons after every stage, the
Eye's two-pass teaching and fires-before joining, research reviewed and
self-improvement as action tasks, the action cycle as the loop's order,
refine ranked above build, and the cockpit's Make Cycle tab.
What is simpler than the plan says: the Eye's makers choose among answers
that once passed (a library) rather than writing new ones; the models are
trained on a job's stages only after its file is proven; a failed
self-improvement proposal is not retried.
Next: RUN_MAKE_CYCLE_PROBE.bat with the warp stopped, then a live watch.
