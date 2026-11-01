# WARP2/projects/behemoth_eye/eye/NOTES.md

# The Eye — what is built, and what is still open

Started 2026-09-19. Andrew: "Get everything in or place in detailed notes where
it does not have a part" — then: "Then lets get it all built". Then
tensegrity training and the Eye in place of the pop networks. Build log
#104–#109. Tensegrity design: `claude/tensegrity_training.md`. Rules: `claude/eye_design_rules.md` (they win). Plan:
`claude/eye_build_plan.md`.

## The Eye's place in WARP

**The Eye is the model native to WARP.** It is WARP's persistent multimodal
model: inputs enter through modality heads, the Eye's concept population reads
them, its prime space settles a conclusion, the master receives that
conclusion, and the Eye's action population can produce an output. This is the
intended internal model for perception and action, not an external vision
service or a detachable picture classifier.

That role is partly realized in the running WARP. `WarpEye.for_state()` opens
one saved `Eye` per state folder. WARP task parts register their concepts and
examples with that Eye; pictures, decisions, worth, blocks, and the master are
trained and saved together. The Eye also has its own action pairs, approved
needs, and output production path. `EyeStep` is the WARP loop's training and
growth turn for this shared model.

**Native model does not yet mean complete internal-model replacement.** The
project card (`../_project.md`) still identifies `warp_internal_model_bridge`
as work to do: one general interface that accepts multimodal input plus
context, runs the concept cycle through master gating and governed actions,
and returns a receipt-bearing result. The card also calls same-population
concept refeed and action-side refeed planned. Existing `Eye.see`,
`WarpEye` task adapters, `action_cycle`, and `producer` are real pieces, but
their presence alone does not prove that all WARP tasks use that one end-to-end
contract. Keep the distinction visible in reviews and progress notes.

There are three different things called “master” in this area: `Eye.master` is
the `SpacePair` that reads a settled conclusion; `EyeMaster` is the
`WarpEye` task-part adapter for `everything:*`; and `WarpEye` is the
state-backed façade that owns and saves the Eye. Use the exact name when
describing behavior.

### The recurrence and internal-model bridge (`ConceptCycle.run`, `WarpEye.run_internal_model`)

`ConceptCycle.run` now performs both spatial subdivision and same-population
attachment-and-refeed: when a concept fires and attaches its tag onto a look,
and unfired concepts remain in the population, the enriched look itself is
refed into the next cycle (`run.refeeds`) alongside its first-time spatial
children until the activation layer or the population settles (`run.stop_reason`
in `{"activation settled", "population settled"}`; action side
`action_stop_reason` in `{"activation settled", "actions settled"}`).

`WarpEye.run_internal_model` (and `DecisionModel.compare_internal_model`)
provides the explicit `warp_internal_model_bridge` entry point: it accepts a
`Taken` or raw multimodal input plus optional `context`, runs concept
attachment and refeed to settlement, hands the settled conclusion to
`Eye.master` once, evaluates governed proven actions, compares the result
with the task's `EyePart` adapter when present, and returns a structured
receipt-bearing report.

---

## Built (and tested)

| Part | File | What it does |
|---|---|---|
| Heads | `heads/` | Seven shapes. Data comes in exactly as it is. Every head has a metadata side, with origins, read like data. Readers: picture, text, previous actions, sound samples, sound spectrum, any array. New heads via `Heads.add`. |
| Ladder | `ladder/` | Exact value rungs in -1..1. Smooth levels. Looks anywhere at any closeness, including hidden places. Soft-window glimpses. |
| Adapters | `adapters.py`, `space_pair.py` | One pair per head side, into the shared space. `align` lands pieces on their concepts (`training.align_heads`). |
| Tag layer | `tags.py` | Tags on places, hidden ones too; people can tag. |
| Concept / hidden / synthetic pairs | `concepts.py` | Concept = defined by a person. Hidden = found in the data. Synthetic = a word given with no concept. |
| Activation layer | `activation.py` | Adaptive layer, used twice. Retired pairs are never activated. |
| Competitive prime space | `prime_space.py` | Fixed slots, proportional shares, settles by evidence. Tracks overlap. Positions are learned (writers that fire together move together, weighted by evidence) and form clusters. |
| Concept loop | `concept_cycle.py` | Activate, fire, tag, write, then look at smaller parts. Stops when nothing is activated. Records count patterns and which pairs fired together. |
| Master, action loop | `eye.py`, `actions.py`, `action_cycle.py` | The master reads the settled conclusion; the action side mirrors the concept side. |
| Dependency units | `dependencies.py` | Stronger-than-average links (`linked_groups`, shared with prime clusters). |
| Hidden concepts | `hidden_finder.py`, `count_finder.py` | From places nothing explained that come back, and from count patterns that come back — "three of something" whatever the parts, so numbers, arrangements, and hidden concepts of hidden concepts. |
| Implied parts | concept loop + tags | Pairs read the tags around a place, so they can fire at a hidden place (between points, past the ends) because of what surrounds it; those tags are marked `hidden`. |
| Needs for actions | `needs.py` | What people or the WARP had to do after a conclusion is recorded. Needs that keep coming back are proposed. An action is made only with a person's yes (`approve_need`), then taught the answers it missed. |
| Producing output | `producer.py` | An action pair makes output step by step, with previous actions fed back, until it rests (or the caller's own limit). Steps become data for a head's reader. |
| Previous actions | `eye.py` | The Eye's own steps come back as the "previous actions" modality. |
| Growth | `growth/`, `growing.py` | The creation cycle: fork, change, measure on held-back pieces, keep or undo, receipt. Found pairs that never fire are retired. Pairs that always fire together merge, and the old name leads on. Meta pairs move `fire_point` and `activation_point` and learn from the result. Every piece made from data gets a receipt. |
| Training | `training/` | Stages: on its own (`teach`, `teach_at`, `teach_nothing`), heads landing on shared concepts (`align_heads`), with the master (`teach_master`, `train_with_master`), as dependency units (`teach_unit`), and self-training from the negative side (`self_train`, run each round of growth). |
| Held-back measure | `growth/measure.py` | Every fifth piece the machine teaches is held back (never a person's word). The Eye's score on those is what every change is judged by. |
| Saving / loading | `keeping.py` | The whole Eye, growth state included. |
| Tensegrity training | `tensegrity/` | Checkpoint; train each example 1, 2, 3, 5, 10, 20 ... times (a weight = that many trains) and measure every example's loss; stop when the pattern of what pulls what is clear and more trains stop helping. Plan level training from the measured field (part-counts only between measured counts). Do the same with groups of 2, 3, 5 ... examples, formed by their pull. Try every plan from the checkpoint, with plain training as the comparison, and keep the best; the goal is every class brought down together. Rounds repeat until the set is right, nothing helps, or the caller's limit. |
| Tag-tokens, one web | `heads/web.py`, `heads/tag_tokens.py`, `Eye.token_layer` | (#112: tags, their links and words, text and code are one web seen as a link grid.) Tags are the tokens. One pixel per tag, and its name goes on its own place. Nesting is shown as places over places. Everything else a tag carries is on the metadata side, and comes back exactly. Takes WARP2 formed tags, one tag, or named numbers. The WARP's parts now give their features this way instead of hashed vectors (#110). |
| Synthetic holders | `concepts.py` (`add_holder`), `Eye._held_from` | Tag-tokens that no concept or hidden pair owns are held by numbered synthetic pairs. Tokens given together are held together. A holder is taught its tokens' places against the piece's other tokens (#110). |
| Converging | `synthetic/converging.py`, `growing.py` | Each held token's tags are compared with each concept's fired tags. When a token agrees with a concept more than usual, in more than one piece, it is merged into that concept through the creation cycle (#110). |
| Graduation | `graduation.py`, `Eye.propose_name` | Sources name a hidden or synthetic pair. More than half of the sources, and at least two, must agree. Then a hidden pair is named, or a synthetic pair becomes a concept and its tokens lead to it. A name that is already taken becomes a merge, tried through the creation cycle (#110). |
| Overlapping firing | `concept_cycle.py` (signatures), `Eye._overlapping_from` | Where nothing fired but two or more known concepts answered, the firing signature is recorded. Signatures that come back become a hidden pair, which keeps its signature (bear = X of cat, Y of dog) (#110). |
| Stages | `continual.py`, `Eye.stream` | Continual input goes in stages, grouped by the thing they are about. Each stage has its own conclusion (#110). |
| Synthetic data | `synthetic/` | Variations (shift, flip, recolour; never for text, actions, records or tags), void (random across the example's range), near misses (its own values rearranged). Seeded from the example's bytes. |
| Raw concept training | `Eye.learn_raw` | One raw example + synthetic data, by tensegrity. A name with no concept becomes a synthetic pair first. Measured: one 8×8 square on 16×16 → it answered the raw right, rejected void, and knew 3 of 5 new squares. |
| Painter | `painter.py` | The Eye draws coarse to fine by looks: an action-side pair answers each look's pixels from the subject, the place and what the canvas shows; finer looks add detail under a soft window. Pop networks learn values for it (`learn_values`). |
| The WARP's one Eye | `warp_eye.py`, `warp_pictures.py` | One Eye per state folder; the master is the entire Eye. Decisions, worth, training blocks and pictures are parts of it (their classes are its concepts). Parts teach their kept set in one step each time they learn; the WARP's Eye step (`warp2/work/side/eye.py`) trains every kept set by tensegrity with synthetic data, does raw concept training on pictures a person confirmed, teaches the master, grows the Eye, and saves it. The stand-in pairs are archived (`archive/2026-09-19_stand_in_pairs/`). |
| Growth control | `hidden_finder.py`, `growth/gaps.py`, `keeping.py`, `warp2/work/side/eye.py` | (#120) Hidden pairs only at a point of certainty; a group an existing pair fires on is taught to it; new pairs settled until they answer; pairs that never earn their place are retired; each pair saved to its own file only when changed; every Eye step writes size and time to `watch.jsonl`. Open: eye.pt ~90 MB written each turn; hidden churn bounded but present. |
| Pacing the training | `pace.py`, `warp_eye.train_pending`, `warp2/work/side/eye.py` | (#121) A turn trains for as long as the machine has run since the last turn. Parts are ordered by their measured gain a second; one measured to be learning nothing waits; a big set is taken a portion at a turn, picking up where it left off. |
| How much to make | `made.py`, `warp_eye.train_pending`, `Eye.train_held` | (#122) How much made data to make per real example is measured, not set: every amount on the ladder (0, 1, 2, 4, 8) is tried, what each bought a second is kept, and the one that is certainly best is used. Kept per part and per holder. |
| Pacing the holders | `Eye.train_held`, `Eye.grow`, `warp2/work/side/eye.py` | (#122) The synthetic holders are trained inside growth, which is now given what is left of the turn's time and shares it by what each holder is measurably learning a second. A holder part-way through its tokens carries on next round. |

---

## Still open — decisions or designs that are Andrew's

### 1. Continual input — built in stages (#110)
- **Andrew:** "it does not [settle into one answer] but most things dont
  however it will go in stages that we can seprate out into if we are
  talking about the same thing".
- **Built:** `continual.py`, `Eye.stream`. A piece continues its stage
  while it is about the same thing. It starts a new stage when it is less
  alike than usual by more than the usual spread. A new stage about an
  earlier thing is marked as that thing and carries on that thing's
  conclusion. Each stage settles its own prime space. `of_thing` gives
  every stage of one thing.
- **Open:** see "Left out in #110" below.

### 2. Tags are tokens — one web (#110, #112)
- **#112:** everything comes in as one web of tag-tokens, seen as a link
  grid (`heads/web.py`). This covers formed tags (their holds, links, and
  what they say and why), plain text, code and named numbers. See "Left
  out", item 7, for the size.
- **Andrew:** "tags are tokens". The earlier question about bytes and
  bigger tokens was the wrong frame, and it is closed.
- **Built:** the "tags" head (`heads/tag_tokens.py`). Each tag is one
  pixel, and its value is the tag's weight. A second channel gives the
  depth, but only when something is nested. The tag's name is put on its
  own place in the tag layer before anything looks. What a tag holds
  follows it in the line, and its place spans all of it. What it says, why,
  its SHA-256, confidence, history, links and any other key go on the
  metadata side. They come back exactly.
- **Text is still bytes.** Text that comes in as text (the "text" head) is
  still one pixel per byte. Text that comes in as the WARP's tags is
  tag-tokens.

### 3. Tensegrity — driven by a map of what each training does (#111)
- **Andrew:** "the point was to have a analysis done on the results and how
  they affect the model ... You need to map how things change and use that
  to see what each training does the the whole that is the entire point."
- **Built:** `tensegrity/field_map.py`. Each round builds one map, and every
  decision in the round is made from it:
  - every unit (an example, or a group) at every count: its change on
    every example of the set, and on every watched example (the concept's
    held-back pieces, never trained on);
  - every plan tried for real: what the map predicted, and what happened.
    The difference is what training together does that training alone
    does not. The map corrects later predictions by it, smoothly;
  - after the first plans are tried, the corrected map plans again, the
    new plan is tried and added to the map, and so on until the map has
    nothing better to offer — "until it stops";
  - `analysis`: for each example, what training it does to itself, to
    each kind, to the watched pieces, who it helps and hurts, and how its
    effect grows with more trains. For each trial, how far training
    together differed from training alone, and how far the map missed.
    The Eye keeps this per concept (`eye.knowledge[name]["maps"]`), and
    the WARP's Eye step reports it.
- **The goal is measured, not ranked by rules:** every example below the
  undecided point (ln of the number of classes), each kind counted
  equally; then the lowest loss (`tensegrity/objective.py`). The
  #110 rule (most right, no kind worse than the worst) is gone.
- **Groups of groups until it stops** (#110) are ways of cutting the set.
  Each is measured into the same map.
- **Measured** (one raw square plus made data): the square is answered
  right and void reads below nought again. The first map showed that
  training all 30 rows together at one train differs from the sum of
  training each alone by about 16 times the size of the real change. So
  the sum alone is no guide, and the trials are what correct it.

- **#112 — enough testing to fill the weights.** Andrew: "do enough
  testing to get enough data to get a knowlage enough to fill the weights
  ... that therough test that we can do in resolution".
  - **A weight is real trains:** each example is trained as many times as
    its weight, fresh from the checkpoint, and a part-weight is a part of
    a step (`trainable.train`).
  - **Resolution:** every amount a plan picks that was never measured is
    measured, then the plan is made again, until its weights come from
    measurements (`Tensegrity._resolve`).
  - **Level training is tested for real:** every example together, each
    kind at one level, at 1, 2, 3, 5 … trains, then halfway amounts
    around the best, finer, until neither side is better
    (`Tensegrity._level`).
  - **Stopping:** a re-planned plan that does not beat the best real
    result ends the round.
  - **Measured:**
    - A new synthetic trained from its 5 tokens: 0.5 → 0.9 right, and all
      5 tokens read as it.
    - One raw square: all right in one round (6 s), and void reads below
      nought.

### 4. Measured limits of the first version (#109)
- **One example per step teaches almost nothing.** Measured: a decision fed
  one record a step stayed at 50/50 after 100 outcomes, but two records in
  one step were told apart in 60. So parts teach their whole kept set each
  time.
- **An untrained adapter answers almost the same for every look.**
  Measured: 0.0008 apart on a scale of 0.02. So every adapter adds a fixed
  map that keeps differences (a random projection).
- **Records are read point for point.** Seen coarsely, two records one
  name apart read 0.001 apart.
- **Tensegrity measuring takes time on CPU.** One raw concept took about
  50 s. The WARP runs one round per kept set each turn.

### 5. First versions to revisit with Andrew
These are working first versions. Each is Andrew's to change:
- **The master's training target:** the unit's own pooled conclusion.
- **Self-training weight:** how sure the inverse network was × the share
  the pair earned.
- **The count-pattern key:** counts only, largest first.
- **What the meta pairs control:** fire point and activation point.
- **The retire rule:** activated at least as often as average, never fired.
- **The merge rule:** always fired together, more than once.
- **Tensegrity:**
  - the plan kept: most of the set right, then lowest mean loss, with no
    kind left worse than the worst kind at the start (#110);
  - the pattern counts as clear when the one-train tables stop becoming
    more alike;
  - synthetic data per raw example is 3 of each kind;
  - the WARP runs one round per set each turn.
- **Pictures:**
  - the painter learns and draws at the drawing size (64);
  - the concept reads pictures at their own size.

---

## Left out (as of #114, and why)

Andrew, 2026-09-20: "Then we build all that in for now do what you think is
best we will refine after when we get to a working and training state".
What is left is below. Everything else from the #113 list is built (see
"Closed").

1. **Chat, and the step-by-step producer with it.** The producer makes
   output one step after another with its own steps fed back. That is
   chat's shape, so it waits for chat. Andrew: "we will have to make a
   entire system to learn from that."
2. **The web grid is tokens × tokens.** Only the dominant links are kept,
   but the grid is dense. 2,000 tokens is about 16 MB a channel, which is
   fine for the WARP's records and blocks. 20,000 tokens would be 1.6 GB a
   channel. A long text should be given in its natural parts until the
   ladder can read a sparse grid.
3. **Two kinds of synthetic pair.** A person's word gets a pair of its own
   name; machine tokens are held by numbered holders (4.3 MB a pair).
4. **Converging is per token, by place agreement.**
5. **Anchoring is `learn_raw`.**
6. **One found pair a turn is put to the models and the web.**
7. **When the Eye acts, it is one standard error past a constant guess.**
   This is `WarpEye.proven`. It is the plainest measured bar, and the one
   to refine once it runs on real decisions.
8. **What the map learned about one example is not carried to a new one
   like it.**

**Closed:**
- **#114:**
  - **Web research votes on names:** each page found for a found pair's
    tokens is a source, and its title is its vote.
  - **Hidden pairs are described by the tokens they fire over**
    (`near`, kept per hidden pair). Every found pair can now be put to
    the models and the web.
  - **The Eye acts:** once an approved action has matched what the WARP
    did better than a constant guess (`WarpEye.proven`), the decision is
    the Eye's action (`warp2/decide/model.py`). It sees the input only
    then.
  - **Training blocks give their words as a web:** a side that is words is
    one tag that says them, so its words are tokens joined in order.
- **#113:**
  - needs, asked of a person and made on their yes;
  - naming by the models;
  - only the most dominant links;
  - both tokens of every joining;
  - the map keeps each part's set, starts the next round, and is written
    to maps.json;
  - needs kept as exact sums.
- **#112:**
  - the web (links, and what a tag says and why, text and code);
  - holders trained from their tokens;
  - a weight is real trains.
