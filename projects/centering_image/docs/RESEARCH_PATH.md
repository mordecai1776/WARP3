# The research path

**Path:** `WARP2/projects/centering_image/docs/RESEARCH_PATH.md`

- **Used by:** `research_source.py`, `concept_terms.py`, `concept_index.py`,
  `research_curriculum.py`, `concept_seeding.py`, `experiment.py`, `gui.py`.
- **Uses:** `docs/CENTERING.md`, `docs/EYE_STRUCTURE_REVIEW.md`, `docs/TRAINING_LOOP.md`.
- **Description:** How a subject the model has never seen gets researched, how research
  turns into concepts, and how the next kind of image is chosen.
- **User intention:** Andrew, 2026-09-08 — "getting the image generation system working
  and training on being able to produce new kinds of images from research and perfecting
  that process", and "shared concepts that compose", and "it should be the generation
  system in the user interface window."

## What changed

Research used to be a last resort. `recover()` searched Commons only after attempts on a
subject had already stalled, and the subjects themselves came from a written list of
twenty in `experiment.py`, then from a language model asked to name something to draw.

Research is now where new kinds of images come from:

1. A new subject is **researched before its first attempt**, not after it fails.
2. Research **proposes** candidate terms. It admits nothing.
3. A candidate becomes a **concept** only when a reader, describing a real image, uses it.
4. The **next subject** is a combination of concepts the model holds that has never been
   a subject.
5. Every grounded concept gets its **persistent pair** in the concept population.

## Why there is no list of words to ignore

Commons categories are full of wording that has nothing to do with what an image shows:
`Taken with Nikon D80`, `ISO speed rating 100`, `Self-published work`, `Files with
coordinates missing SDC location of creation`. The obvious fix is a list of words to
throw away. That list would be a hard limit — someone's guess, written once, wrong later,
and standing in for a judgement.

The judgement is available for free. A vision model describing a picture never says "self
published work". So research proposes **everything**, and a term is admitted only when a
reader names it while looking at a real image. In one measured pass, research proposed 676
candidate terms across eight subjects and four reader sentences admitted nine of them.
`iso speed rating` stays in the candidate ledger forever, visible, never a concept.

Nothing is deleted: the candidate ledger keeps every term with its count and its sources.

## The parts

| Part | File | What it owns |
|---|---|---|
| Term extraction | `concept_terms.py` | Text in, candidate terms out. Strips transport (HTML, an unfinished tag, a `File:` prefix). Knows no topic. |
| The shared concept store | `concept_index.py` | Which terms exist, which are grounded, which subjects each belongs to, coverage, distinguishing. |
| One research pass | `research_source.py` | Fetch a subject's references, read their text, propose. Grounds nothing. |
| Choosing what to learn next | `research_curriculum.py` | Ranked proposals for the next subject, each with the measured reason it was proposed. |
| The join to the population | `concept_seeding.py` | A persistent pair per grounded concept; one subject read as the concepts it is made of. |

## How a subject is chosen

A proposal is a **describing** concept put onto a **named thing**, where the two were
grounded under different subjects and the pair has never been a subject.

Which word describes and which word is named is measured, not declared. `headness(term)`
counts how often readers put the word last in a grounded phrase, less how often first,
weighted by how many times each phrase was actually grounded. In `red apple` and `blue
sky` the thing is last. A word with negative headness describes; a word with positive
headness is named; a word still tied is left out of both roles rather than guessed at.
Weighing by grounding count matters because two words fall next to each other by accident
— `teapot lit`, out of "a white teapot lit from one side" — and an accident does not
recur while a real compound does.

Proposals are ranked by three measures in this order:

1. **Coverage** — how much of it the model already holds. Attempt what it can most nearly
   already draw.
2. **Specificity** — `1 - (subjects the thing appears under / subjects researched)`. A word
   readers attach to every subject (their own stock phrasing, or `background`) names
   nothing in particular and makes a poor request.
3. **Support** — the weakest evidence in the pair, so a strong part cannot carry a barely
   seen one.

When research has grounded nothing, the curriculum returns nothing and the written
`SUBJECTS` list seeds the first subject. That list is now a seed and not a limit.

A term no reader has named can also be proposed on its own — but only if research read it
from text **describing** a picture (a description, an object name, a title, a reader's
caption) and not solely from a filing category. That is measured provenance, not a list of
words that may not be tried.

## What the window shows

`gui.py` has a **Research & concepts** tab, published by the run and never recomputed in
the window, so the display cannot disagree with the run:

- why this subject was chosen, in the curriculum's own words;
- the research pass: references read, candidate terms proposed, which of them were already
  held, and any research error;
- the ranked next subjects with their reasons;
- the population: concepts grounded, candidates proposed, pairs held.

## The display rule

Andrew, 2026-09-08: "it should not show an image unless the reader says it is 100% and
just retrain if it is not."

`Run.show_only_if_recognised` is the one place that decides. An image reaches the window
only when **every** reader returned a usable score and the lowest of them is 100%.
Anything less is still generated, still read, still kept in the subject's own image
history where it can be given feedback, and still trained on — it is only not put on the
window as though it were the thing that was asked for. When an image is withheld the run
publishes the reason, and the window shows that reason where the image would have been.
Every decision is recorded as a `display_decision` event.

## What this does not yet do

- **Generation still does not read the population.** `generator.py` is one pair per RGB
  pixel channel, exactly as before. The population is built from the researched concepts
  and reported, and nothing generates from it yet. Moving generation onto the population
  is the next piece, and it is the piece that makes a never-seen combination actually
  drawable rather than only choosable.
- **The concept pairs are not persisted.** They are rebuilt from the index, which is
  persisted with every checkpoint. Persisting them will matter as soon as they are trained.
- Research downloads its references and proposes from their text; only `recover()` trains
  on those references, and only once attempts have stalled. Recovery now verifies the
  references research already fetched instead of fetching them again.
