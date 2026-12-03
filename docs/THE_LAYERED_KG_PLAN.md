# The layered KG — Andrew's design of 2026-12-01, and what is already in the tree

Andrew, 2026-12-01 15:52 and 15:54, in his words:

> we need to also refine the way things are kept a bit in the kg the bottom layer that should try to stay
> compressed is the research papers users intentions and data results. Above that should be the inference layers
> that start with notes about each piece of data and give the shortest full accurate description of what in in
> there followed by what it proves what it doesn't and what it infers. All of these will have the right tags and
> be gone over in the upkeep phase for then tags to be redone like confidence tags and for all models to prepose
> corrections with that becoming a contender for what should be there. With all of that being later used by the
> model judging system. This should be followed by another layer that uses all of those notes to try to gleam any
> new insight form the data. This should continue until nothing more can be inferred. This should also be
> conneded by connection tags and have all other needed thing like that done during the upkeep. This should then
> be the basis of what is given from the kg to the model cockpit. Which should have its own system for data it
> needs for each model doing each tag that is tracked and recorded. This inference web should also passed over by
> the logic system that looks for errors in logic and is kept in the same kg, the math system that is the same,
> and the common error system that dose that for nonlogic errors. All of the systems described should be in the
> warp or in the kg. Everything should be on a route to always being in the kg.
>
> the skill system should be in there as well that trains out skills

## The shape, in one page

    layer 0   the sources, kept compressed: research papers, user intentions, data results
    layer 1   a note on each piece of data: what is in it / proves / does not prove / infers
    layer 2   a note over the notes: what can now be seen that no single note said
    layer n   the same again, until the deepest layer stops growing
    ---------
    over all of it: the right tags, redone every upkeep (confidence tags, connection tags)
                    every model may propose a correction; a proposal is a CONTENDER, not a replacement
                    the judging system chooses between contenders
                    the logic pass, the maths pass and the common-error pass read the whole web
                    the skill system trains skills out of it
    out of it:  what the KG hands a model, per model and PER TAG, tracked and recorded

## What was already in the tree, measured 2026-12-01 before building anything

| the piece Andrew describes | what is already there |
|---|---|
| the bottom layer kept compressed | `warp2/corpus/`, `warp2/tags/dehydrated/`, the function book (`warp2/equation_book/`) — and the record is measured at 0.651 of what the corpus holds if the fields form is used (BUILD_LOG 2486) |
| papers as sources | the Library and whole-paper ingest (`warp2/research/`, areas/warp2-later.md) |
| user intentions as sources | `warp2/store/unstated.py`, `warp2/ask/` — the front door |
| the right tags | `warp2/tags/` (20 built-in types), `warp2/store/formed.py`, `warp2/store/tagnet.py` (the knobs, weighted by use) |
| confidence tags | every fact is graded AS IT IS WRITTEN — `warp2/tags/grounding.py` (`grade`, `of`, `of_thing`, `weight`) |
| connection tags | `warp2/store/webs.py`, `web_joins.py`, `web_membership.py`, `overgraph.py` |
| the upkeep phase | `warp2/work/side/` — `refine.py`, `tag_catchup.py`, `needs_tags.py`, `tag_types.py` and 57 steps in ORDER |
| the model judging system | `warp2/make/judges.py` — several models judge one answer, weighted by each judge's trust, with a quorum; `eye_judge.py`, `judge_sight.py` |
| the logic system | `warp2/store/logic.py` (directional logic tags on a signed scale, strictly checked prerequisites), `warp2/ask/logic_rules.py`, `logic_problems.py`, `logic_learning.py` |
| the maths system | `warp2/work/side/maths.py`, `warp2/ask/math_learning.py`, `warp2/equation_book/rules/maths.py` |
| the common error system | `warp2/store/problem_taxonomy.py`, `warp2/store/problem_web.py` (error classification, diagnosis, remediation) |
| what the KG gives a model | `warp2/store/context.py` (the slice, derived and never stored) and `warp2/store/context_reading.py` — ALREADY learned three ways: overall, per kind of work, and per model on that kind of work |
| the skill system | `warp2/given/skill_concepts.py`, `skill_tree.py`, `warp2/makers/skills.py`, `practise_skill.py`, `warp2/train/skills.py`, `tag_skill.py`, `warp2/work/side/skill_work.py` |

**So most of it exists.** What did not exist, by name or by shape, was: the layers themselves, the note with
its four parts, the contender, the insight layer, and per-TAG tracking of what each model needs.

## Built 2026-12-01 (BUILD_LOG 2499)

### `warp2/store/layers.py` — a layer is worked out, never declared

A thing is at the bottom when it stands on nothing that is itself in the graph — a paper, an intention, a result,
which came from outside. Anything else is one layer above the deepest thing it stands on. "Stands on" is two of
the store's own ten relations and no new vocabulary: `derives` and `depends_on`.

So the layers are a **reading of the graph**. Add a note that stands on two notes and it is at layer 2 the moment
it is written, with nobody setting it and nothing to keep consistent. And **"until nothing more can be inferred"
becomes a thing a turn can measure** — `deepest()` stops growing.

Walked with a stack, so a chain five thousand deep is no different from a short one. A ring costs its own length
and stops; a ring is a fault for the logic pass to find, not a shape to model.

### `warp2/store/notes.py` — the note, and the contender

A note is a subject that `derives` the data it is about, with four attribute facts: `says` (the shortest full
accurate description), `proves`, `does_not_prove`, `infers`. A note with nothing in `says` is refused. A part
never written reads back empty — never a word standing in for silence.

**It is ordinary facts and not a new shape**, and three things come free because of that:

1. every fact is graded as it is written, so the **confidence tags are already on it**;
2. the tag system sees it like any other subject, so **the upkeep that redoes tags redoes these**;
3. because it `derives` the data, **`layers.py` puts it one above without being told**.

**A contender is just another note.** A note's name is made from what it is about *and who wrote it*, so one
maker writing twice improves its own note while a second maker's note stands beside it. `notes_on(data)` gives
them all, best graded first, where the grade is the store's own (`grounding.of_thing`). Nothing had to be
invented for contending, and the judging system that already picks between several models' answers is the thing
that picks here.

22 tests, 15 of them against a real store on the PC, all passing.

## Built 2026-12-01 (BUILD_LOG 2500) — the rest of it

| the piece | where |
|---|---|
| what the bottom layer actually is, counted | `warp2/store/bottom.py` |
| the notes turn (the first layer) | `warp2/work/side/kg_notes.py` — 58th in ORDER |
| the insight layer, which stops itself | `warp2/work/side/kg_insight.py` — 59th in ORDER |
| the logic, maths and common-error passes | `warp2/store/checks.py` + `warp2/work/side/kg_checks.py` — 60th |
| what a model needs, per model **per tag** | `warp2/store/context_reading.py` — a fourth, narrower board |
| the skills in the web's ground | `warp2/store/bottom.py` — `SKILLS = ("skill", "practice")` |

26 new tests across four files, 51 passing on the PC with the existing `test_context_reading.py` among them.
Fault scan clean. 60 steps in ORDER, no duplicate verbs. Reload flag written.

### How each thing he asked for is answered

- **notes with the four parts** — `notes.py`'s shape, refused without `says`; an unwritten part reads back empty.
- **the right tags, redone in upkeep** — a note is an ordinary subject, so the upkeep that redoes tags redoes
  these. Nothing new was needed.
- **confidence tags** — every fact is graded as it is written; a note written under who is speaking is graded,
  and `grounding.of_thing` is what a contender is worth.
- **all models propose corrections, becoming a contender** — a note's name carries who wrote it, so a second
  maker stands beside the first. `notes_on(data)` gives them all, best graded first.
- **used by the model judging system** — the contenders are ordinary notes with grades, which is what
  `make/judges.py` already chooses between.
- **a layer that gleans new insight, until nothing more can be inferred** — `kg_insight.py`, whose `progress`
  *is* how much deeper the web got, so the step's own share falls away when it stops going deeper.
- **connection tags and the rest in upkeep** — the existing web files and upkeep steps; the notes are subjects
  like any other.
- **the basis of what the KG gives the model cockpit** — `context.py` unchanged; `context_reading.py` now learns
  per model per tag, recorded as well as picked.
- **the logic / maths / common-error passes over the web, kept in the same KG** — `checks.py`, each finding
  written as a contender note by the pass.
- **the skill system in there** — skills are in the web's ground so the web can see what the machine can do.

## Still owed, and written into the code so it cannot be forgotten

1. **Research papers are not in the KG at all** — no paper kind, no paper subject, in 13.4 M facts. The Library
   and whole-paper reading are in `warp2/research/`, but a paper has never become a thing the store holds.
   `bottom.PAPERS` is empty on purpose with the reason beside it; when papers land, their kind goes in that
   tuple and nothing else changes. **This is the first gap in "everything on a route to always being in the KG".**
2. **A reading becoming a skill to train** — skills are now ground the web can read, which is half of "the skill
   system that trains out skills". The other half — a note's `infers` turning into something the skill lanes
   take up — is owed, and the door (`warp2/train/skills.py`, `warp2/makers/practise_skill.py`) is named in
   `bottom.py` beside it.
3. **The measurement below** — worth running the moment notes start landing.

## The one thing to watch

The bottom layer is the only layer that should be kept compressed. Every layer above it is **small text and
dense tags** — the thing that makes it cheap is that it is a reading of something bigger, so a layer that grows
as large as what it reads has gone wrong. Worth measuring once layer 1 exists: the bytes of a layer against the
bytes of the layer below it. If that ratio is not well under one, the notes are not notes.
