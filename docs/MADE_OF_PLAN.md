# What a thing is made of, for every kind of input - the plan

**Path:** `WARP3/docs/MADE_OF_PLAN.md`
**Used by:** whoever builds the next stage; `projects/behemoth_eye/eye/made_of/` (stage 1 is built).
**Uses:** `projects/behemoth_eye/eye/made_of/`, `eye/hidden_finder.py`, `eye/prerequisites.py`,
`warp2/work/side/media_lessons.py`, `warp2/capability/components.py`.
**Description:** why only pictures were ever taught their smaller things, the way that reaches every kind of
input, the stages, and the choices that are Andrew's to change.
**User intention (Andrew, 2026-12-03 16:28):** "Is it learning the smaller things that things are made of like it
should be for every modality" - (16:30) "Then we need to fix that and get that system set up for every modality".
(2026-11-05 17:37): "We have to build from the bottom up."

## What was found (2026-12-03)

| Kind of input | Taught as | Smaller things |
|---|---|---|
| Pictures | whole classes | 11 concepts have parts: 152 named, 55 taught (one picture each) and linked |
| Sound (ESC-50) | 50 whole classes, one whole clip a lesson | none. 0 of 13 held-apart clips right. 987 s a clip. |
| Video (Kinetics-mini) | 5 whole classes | none. 1 of 5 held-apart clips right. |
| Text | whole concepts | sentence roles are found for tagging; not taught to the Eye as parts |
| Depth | one action pair | none |

Of 4,958 concepts in the components book, 12 have ever had their parts searched.

Why: the parts search (`warp2/capability/components.py`) asks a small model to NAME a concept's parts and
searches the web for a PICTURE of each name. That cannot be done for a sound or a clip. On 2026-11-06 it was
closed to everything but picture classes, after 78 word concepts each cost a 200 s child to say "pictures only".

## The way that reaches every kind

The smaller things come from the input itself, not from a name.

1. **Cut.** Any array a head reads is cut in halves along every axis, level under level, until a piece is one
   glimpse of that head (its retina). Text is cut at its own joins: lines, sentences, words. Nothing sets how
   many levels or how big a piece: the input's size and the head's retina do.
2. **Find what comes back.** A smaller thing matters when it comes back - the same click in many sounds, the same
   edge in many pictures. The Eye already has the tool for this: `eye/hidden_finder.py` gathers places that look
   alike and makes a hidden concept of a group that has come back in more than one piece of data and is tighter
   than is usual, judged against what was seen, never a set number.
3. **Teach those first.** Each kind that came back is a concept of its own, taught smallest first.
4. **Link.** A whole (a class of sound, a word, a picture class) is linked to the kinds found in its inputs
   (`eye/prerequisites.py`), so it is read from its parts and its own pair stays small.

The picture way (names and search) stays as it is, beside this one: it gives parts that have names from the start.

## Stages

| # | What | State |
|---|---|---|
| 1 | The cut: `eye/made_of/cut.py` (all seven shapes), `eye/made_of/words.py` (text) | **Built 2026-12-03**, 14 tests |
| 2 | The kinds that come back: pieces of each kind of input offered to a HiddenFinder of their own; the kinds kept in a book in `state/` | not built |
| 3 | Lessons: a side step teaches the kinds as concepts of an Eye part ("made of: sound"), smallest first, in a child, paced by its turn, with held-apart pieces | not built |
| 4 | Links and order: each whole linked to the kinds found in its inputs; a class's whole-clip lessons come after its pieces have been through once | not built |
| 5 | Every kind wired: sound, video, pictures, text, depth | not built |
| 6 | Measured: held-apart share right and seconds a lesson, before and after, for sound and video first | not built |

Stages 2 to 6 run the Eye, which needs the PC (torch is not on the build machine), so each is proven there.

## What the cut gives on real sizes (measured)

| Input | Levels | Smallest pieces | Pieces in all |
|---|---:|---:|---:|
| Sound, 5 s at 44,100 a second | 12 | 2,048 of 107 samples | 4,095 |
| Picture, 224 x 224 | 5 | 256 of 14 x 14 | 341 |
| Video, 112 x 112, 16 frames | 5 | 1,024 of 7 x 7 x 4 | 1,353 |

A whole sound clip costs 987 s to teach today. A piece is a two-thousandth of a clip.

## Choices that are Andrew's to change

These are what the stages will build unless he says otherwise.

1. **A smaller thing has no name at first.** It is a kind that came back ("sound part 7"), a hidden concept by
   his own rule (2026-09-19: "derived from data ... can be tagged and defined by a person"). People and models
   name it later, by the graduation the Eye already has.
2. **Kinds are shared.** One book of sound kinds for all sounds, not a set for each class - a button is a button
   on a dress or a shirt.
3. **Every level is offered, smallest first,** as far as the turn's time goes.
4. **Parts before wholes.** A class's whole-input lessons wait until its inputs have been cut and offered once.
5. **Text is cut at lines, sentences and words,** not in halves.
