# The overgraph — the semantic layer over the exact data

**Path:** `WARP2/docs/design/OVERGRAPH.md`

**Header**
- *Used by:* the build of `warp2/store/overgraph.py`; the loop, which searches through it; any model that needs an overview instead of the whole graph.
- *Uses:* `warp2/store/store.py` (the overgraph is ordinary facts, through the one door), `WARP2/docs/KG_MAP_2026_08_27.md` (what WARP's attempt actually wrote), `WARP2/docs/research/02_THE_STORE.md` (the summary-layer literature).
- *Description:* A second layer of facts, derived from the exact facts, that summarises them into terms simple enough to reason over and specific enough to search with. How terms are made, how they are read, and how the layer refines itself.
- *User intention (Andrew, 2026-08-27):* *"the kg should be designed to selfrefine with use of the tag system"* — and: *"the overgraph… went by several names, I think one was the semantic graph. What it was was a data overview that was tagged like all other parts, that acted like a summary of the exact data in order to simplify the exact data to something that could be made of parts that could be used with a pure logical overview. It was also used for a search system for the KG where the terms of the overgraph could be used to search for specific data."* Refinement: *"it is done with the logical overview of the overgraph and a soft pass is derived from the tagging of the data by the models."* And, settling the shape: **"The overgraph should be the tag network."**

---

## 0. This is not a new idea, and half of it is already proven

Andrew, 2026-07-17, in `warp/kg/distill.py`'s own header:

> *"A search tag with the data in simple one thing words or phrases or repeatable tag like data… attach it to said tag in a larger searchable web so the searchable form is a basic one word description… distill the knowledge graph itself with layers of simpler expression down to single points we can search through."*

WARP built it in three pieces that never became one thing: `distill.py` (thing → phrases → points), `layers.py` (things → groups → expressions of groups), `commons.py` (the ranked common uses). The map says how each fared:

| Piece | In the data | Reading |
|---|---|---|
| `distill` → `search` tags | **78,878** | **worked** — nearly every node made findable. The KG's best part. |
| `layers` → groups/expressions | 463 | never landed |
| `commons` → `descends_from` ranks | 377,115 | ran, but produced one identical link per tag rather than knowledge |

So the lower half of the overgraph — words and phrases you can search with — is proven. The upper half — groups and expressions you can read as an overview — is the part that was never finished. And `commons` is the warning: a layer built by sweeping everything produces volume, not summary.

The literature agrees on shape and on cost. Community-summary layers over a graph win 72–83% of comprehensiveness comparisons on global questions and answer them with **up to 97% fewer tokens** than reading the source; and the same work found that deferring summarisation until a question asks for it costs roughly **0.1%** of building it all up front. That is the overgraph, and it says: derive the cheap layer always, the expensive layer on demand.

---

## 1. What the overgraph is

**It is the tag network** — Andrew, settling it in four words. Not a summary structure built beside the data: the tags themselves, sharing addresses, ARE the overview.

**A tag is one address that every thing carrying it hangs off.** Three kinds, one address space:

| Kind | Address | Comes from |
|---|---|---|
| point | `point:shrink` | a single word, distilled |
| phrase | `phrase:shrink-guard` | a short repeatable description, distilled |
| category | `tag:status=built` | a named value that is already its own simplest form |

A category is not distilled — a status is already the simplest expression of itself — but its words become points, so a person searching "built" finds it without knowing which field it lives in. That single decision is what makes *"everything BUILT"* and *"everything about shrink guards"* the same question asked of the same structure.

**And the network is read, not stored.** Two tags are neighbours when they share things; the overlap is counted at the moment somebody asks. WARP materialised its tag-to-tag links and got 377,115 of them, all one relation, and no question anyone asked was easier for it.

**Everything here is ordinary facts, through the same door, under the same vocabulary.** Nothing is special-cased — Andrew's words: *"tagged like all other parts."* That is what lets validity, provenance, contradiction, search and weight apply to the overview exactly as they apply to the data.

Four levels of simpler expression:

```
    L3  expressions   — groups of groups, few enough to read at a glance
    L2  groups        — sets of things that share a dimension, named by one word
    L1  phrases       — short repeatable descriptions ("dashboard composer")
    L0  points        — single words, one address per word in the whole store
        categories    — tag:status=built, tag:kind=point — beside L0, not below it
    ————————————————————————————————————————————————————————————————
        the exact data — facts, files, symbols, intentions, outcomes
```

**Derivation is the only structure.** A point is produced from a phrase; a phrase is produced from a thing. In the store's vocabulary that is one relation:

```
    point  --derives-->  phrase  --derives-->  thing
```

Membership needs no second edge: everything a term covers is what you reach by walking `derives` backward from it. One relation, both directions, nothing to keep in agreement.

**A term is a subject like any other**, so it carries attributes: `kind` (point / phrase / group / expression), `text`, `covers` (how many things), `weight`. Which means a term can itself be searched, superseded, invalidated, and given provenance — the overgraph is inside the system it describes.

## 2. Its two jobs

**Search.** A query is tokenised into points; the points reach their phrases; the phrases reach their things. Ranking is by rarity — a point carried by four things discriminates, a point carried by four thousand does not — times the term's weight. This is exactly WARP's proven path (`distill` + `search`), rebuilt on the new store.

**Overview.** Read L2 and L3 and you have a picture of what the store holds without touching a single exact fact: the parts, what they are about, how big each is. Andrew's phrase for it — *"parts that could be used with a pure logical overview"* — is the requirement: every part must be discrete, named, countable, and reachable by exact query, so that reasoning over the overview is logic and not interpretation.

## 3. How terms come into being

**L0 and L1 are derived on write, never by a sweep.** When a fact is asserted, its text is tokenised into phrases and points there and then. One address per word across the whole store, so the same word always meets itself. This costs microseconds per fact and it is why there is never a backlog pass to run — the thing that produced 377,115 identical links was a pass over everything.

**L2 and L3 are derived on demand, and must be earned.** A group is formed when something asks for an overview of a region, or when a dimension is queried often enough to be worth naming. A group that covers fewer than two things is not a group; a group nothing ever reads goes cold. This is the deferred-summarisation result applied as a rule: the expensive layer is built where a question is actually being asked.

## 4. How it refines itself

Andrew's rule, taken literally: **the logical overview does the deciding, and the models' tagging supplies a soft pass.**

**The hard track — pure logic over the overgraph's own structure. Deterministic, no model, always allowed to act.**

| Condition, stated exactly | Refinement |
|---|---|
| a term covers nothing | retire it (invalidate, with reason) |
| two terms cover exactly the same things | merge — keep the one that is searched, the other `derives` from it |
| a group's members split cleanly along a dimension | divide it into the two named parts |
| a thing carries no term | coverage gap — distil it now |
| a search returns nothing, and its words are not points | the query is a gap — its words become candidate terms |
| a term is never searched and never returned, over K retrievals | it goes cold: body to evidence, row stays |

Every one of those is a query the store can already answer, and every action it takes is written as a fact with a reason — so the refinement is auditable, reversible, and judged by the same measure as everything else.

**The soft track — derived from how the models tag the data. Weighted, never decisive.**

When a model tags something, its words are evidence, not authority. They move weight on existing terms and they propose candidate terms. **A candidate becomes a term only when the hard track confirms it**: it covers at least two things, or a search asked for it. This is the exact line WARP crossed with `commons` and with the "user intention" tags — 198,047 of them, written by a model from each node's own declaration and then treated as the user's words.

**And use is the third signal, already recorded.** Every action in the record says what it consumed and what it produced. A term whose things were consumed by work that succeeded gains weight; one whose things preceded failure loses it. Nothing extra is written to make this true — piece 1 already writes it down.

## 4a. Weights on the readings — finding the best by use

Andrew, 2026-08-27: *"we should add weights to tagnet configurations, that way it can find the best by use"* — and then, sharpening it: *"well use and how well it did."* Two numbers, not one.

**A configuration is a named way of reading the network** — which kinds of tag may seed a search, how hard a common word is discounted, how far to walk, whether the query is widened through neighbours, how many of the query's words a thing must carry. Each is a subject in the store like everything else, so *which readings have we tried* is a question the store answers.

**How well it did** is derived from the outcome, in one place, so every reading is judged by the same rule: nothing returned scores 0; an answer the caller passed over scores 250; an answer the caller took at rank *r* scores 1000/*r*, because being nearly right at position nine is not nearly being right; and if the work that followed failed, the score is quartered — an answer that led somewhere wrong is worth less than a correct answer that came third.

**Use** is the trial count, and it enters the weight on its own:

```
    weight = (neutral x prior + performance x trials) / (prior + trials)
```

Two perfect searches are not proof and two hundred are. Certainty is visible as distance from neutral, and a new reading cannot leap to the top on a lucky run.

**Choosing is proportional, never a switch.** A reading that is behind still gets a share of the trials — the only way a better one is ever discovered — and the draw is a digest of purpose, stream and trial number, so a run can be replayed. (WARP's counter used `abs(hash(stream))`, which is salted per process; its determinism broke across every restart.)

**Measured on the real headers, 2026-08-27.** 220 of Andrew's user-intention paragraphs, 45 deliberately hard lookups — two words taken from the *end* of each intention:

| reading | top-1 | top-5 | MRR | returned nothing | learned weight |
|---|---|---|---|---|---|
| phrases too | **64%** | 84% | **0.72** | 1 | 698 |
| rare | 62% | 84% | 0.71 | 1 | 687 |
| rare, strong | 62% | 84% | 0.71 | 1 | 687 |
| expanded through neighbours | 56% | 84% | 0.68 | 1 | 667 |
| no rarity weighting | 58% | 82% | 0.68 | 1 | 664 |
| both words required | 58% | 71% | 0.64 | **10** | 600 |

**The weights ranked the readings in the same order as the ground truth, without anyone deciding.** And two knobs that sounded sensible are measurably worse: requiring both query words returns nothing ten times in forty-five, and widening the query through the network's neighbours *lowers* top-1. That is the whole argument for weighting by use — a knob does not get to be right because it sounds right.

## 5. What must be measurable

The overgraph is only worth having if these numbers move, and each is one query:

- **coverage** — share of exact things carrying at least one term (WARP: high, via `search`)
- **discrimination** — median things per point; if it climbs, the terms are turning into noise
- **overview size** — how many L3 expressions the whole store reduces to; an overview you cannot read in one screen is not an overview
- **search yield** — share of searches that return something the caller then consumed
- **refinement traffic** — retirements, merges, splits and gaps closed per unit of work, with the reason on each

## 6. What is deliberately not built

- No sweep, no background refiner, no pass over everything.
- No taxonomy fixed in advance: terms come from the data, which is what makes them adaptive.
- No model in the deciding seat; a model proposes, the logic confirms.
- No second structure for "webs": a level is a `kind` attribute and a walk over `derives`.
- No stored tag-to-tag edges: neighbours are counted when asked, over an extent that is already one query.
