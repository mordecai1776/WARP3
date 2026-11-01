# WARP2/docs/TAG_SYSTEM_PLAN.md

The tag system, and the whole KG made of it. BUILT 2026-09-24 (BUILD_LOG 180).

## What Andrew said (2026-09-24)

- "there should be 3 types. First are signatures that hold one thing of data
  like a timestamp. Then tags that hold tag type and one thing of data that
  can be tags and signatures, and the tag types have families that are
  determined by action like apply automatically. Then there are web tags that
  should be formed in a sort of family structure where it forms new web forms
  only when needed and the rest are existing web tags with alterations noted.
  This should be done by use. Most of all of their application should be
  automated."
- "the tags can nest forever and the signatures can be tagged or signed
  themselves. Also these are not the kg this is just the tag system the kg
  uses the tag system in the kg. Also their application should be automatic
  there is no real way to automate the creation of them without building
  something on the same level of complexity of a model but with more work."
- "All of the kg and its parts should be in the form of the 3 tag types."

## The three types (one shape: id, type, one piece of data)

| Type | Holds | Example |
|---|---|---|
| signature | one plain piece of data | a time, a digest, a count, a name |
| tag | a type (itself a tag) + one piece of data (plain, a signature, or a tag) | "status built" on a file |
| web tag | a tag of type "web" whose data is its members | a use web, a meaning web, a task tree |

- Each id is a fingerprint of type + data, so the same thing is stored once,
  and a tag can never hold itself (its data must exist first) — nesting goes
  as deep as needed and can never loop.
- Anything can be signed or tagged, signatures too: a signature can carry
  who wrote it, when, and that it was checked.
- Nothing is edited. A change is a new signature on the thing ("ended at",
  "why"), so history stays readable.

## How every part of the KG becomes the three types

A fact today: subject, relation, object (or attribute + value), confidence,
when it became true, when it ended, which run, the stamp.

- a thing (a file, a concept, a need) → a tag of type "thing" whose data is
  the signature of its name.
- "A supports B" → a tag whose TYPE is the tag "supports B" and whose DATA is
  A. The type holds the relation and one end; the data holds the other. One
  type, one piece of data, nested.
- "A has status = built" → a tag whose type is "status built" (a tag of type
  "status" holding the signature "built") and whose data is A.
- confidence, valid from, recorded at, run, stamp → signatures signed onto
  that fact's tag.
- invalidation → an "ended" signature and a "why" signature on the fact's tag.
- evidence payloads → a digest signature; the bytes stay in the evidence lane.
- the overgraph's words, phrases and category tags → tags ("point", "phrase",
  "category" types); `derives` edges → tags as above.
- the old webs and the new webs → web tags; their changes → signatures.
- proof levels, given/done → tags of type "proof" and "origin".

## Tag types and families

- A tag type is a tag. Each belongs to one family, set by the action that
  applies it: on write, on use (after work settles), on check (a test or the
  gate), on research (a source read), on stated (Andrew).
- Each type carries its rule: when its action happens, which things it applies
  to. Applying is code, always automatic.
- Creating a new type, rule or family is NOT automated: a model proposes, every
  model judges, the arbiter decides; Andrew can create one directly and his
  word is strongest.

## Web tags

- Formed by use. Each turn's groups are matched to the web tags already there;
  a new web tag only when none fits closely enough (the learned vigilance).
- A web tag that changes keeps its id; the change is noted as signatures
  (who joined or left, when, the evidence).
- A web born from another is its child — the web families.

## Every model works through dehydrated tags

Andrew (2026-09-24): "All of the models should be trained to work through
dehydrated tags."

- Dehydrated form: a tag written as its ids and types only, short — the
  model sees `[status built] → file:x`, not the full facts behind it. It can
  ask for any tag to be rehydrated (its data opened one level) when it needs to.
- What a model is given: its context slice as dehydrated tags, from the top
  webs first. What a model gives back: tags and signatures (new facts,
  verdicts, parts) in the same form, which code checks and applies.
- Training data (warp2/train/dataset.py, the make-cycle lessons, the Eye's
  lessons) is written in the dehydrated form: context tags in, answer tags
  out, weighted by how the work went. Failed answers set the weight and are
  never the lesson.
- Every model trains on it — the fleet's LoRAs, the Eye's parts and master —
  so reading and writing tags becomes a skill each one has, checked by the
  same practice and scoring as every other skill.
- The fleet models that cannot be trained (only prompted) are given the
  dehydrated form with a short key, and their use of it is scored, so the
  ones that do it well are picked more.

## How it is built without breaking the warp

1. `warp2/tags/` — its own package and store (`state/tags/`): signatures,
   tags, types, families, rules, the one writer. Proven alone first.
2. The Store keeps the SAME methods (assert_fact, current, invalidate,
   related, search, history, as_of ...). About 400 writes and 280 reads in the
   code use them, so underneath they change and callers do not. The 39 direct
   reads of the view (11 files) are moved onto the tag store one by one.
3. A converter, like EAT_OLD_WEBS: the whole fact lane (facts.jsonl, 35 MB,
   886 MB with the view) read once and written as the three types, nothing
   lost; the old lane and view moved to `state/store/archive/`, not deleted.
   Runs with the warp stopped, shows progress, carries on if stopped.
4. The overgraph writes tags in the tag store; the webs become web tags.
5. A check that the converted KG answers every question the old one did:
   the same current facts, the same history, for every subject.
6. The dehydrated form: writer, reader, rehydrate-on-ask; context slices and
   model answers moved onto it; training data rebuilt in it.
7. The full test suite on Andrew's machine, then live.

## The research: how to control the tag system, and how it and the KG fit

Andrew (2026-09-24): "research on the best control of the tag system and the
interplay between the two. Look for things that fit the mathematical
structure of the two. Look for some small research project that fits the two."

| The structure here | What it is in mathematics | What it says to do |
|---|---|---|
| ids from content, nesting forever, nothing holds itself | a Merkle DAG / hash-consed terms: a free term algebra where equal terms are one term | keep every tag once; compare by id; a loop is impossible by construction (done: ids.py, tree.py) |
| a tag = a type + one piece of data, the type itself a tag | the category of elements of a functor: each element carries its type; ologs and attributed C-sets use this for databases | the tag types are the schema, the KG is an instance of it; keep the two apart (done: types.py is the tag system's own lane) |
| facts about facts (signed, tagged, ended) | RDF-star quoted triples: a statement is a term that can be the subject of another | a fact's details are signatures signed onto its event (done: facts.py) |
| stated / ended | Z-sets (DBSP): every change is a +1 or a −1; the view is their running sum | the view and the webs are kept from the changes alone, never rebuilt whole (the projection already works this way; the webs carry their record forward) |
| tags applied automatically by rules | semi-naive Datalog: rules re-applied only to what is new, until nothing new comes; stratified rules always end | rules are one line each; a rule may not feed itself; rules are layered (done: rules.py, apply.py) |
| two names for one thing | e-graphs / egglog: classes of equal terms merged by union-find, rules and merging in one fixpoint | the "same thing" question is the models' family; when they decide two are one, merge them in a union-find instead of copying facts (next step) |
| new tag types made from use | semiotic dynamics of tagging (Cattuto et al.): new tags are made less often as old ones are reused | propose new types from what is written most, and let their rate fall as the book covers more (done: proposals.py reads the bulk of what was written) |

**The best control** that comes out of this: code applies (layered rules, to
a fixpoint, only on what is new); models only propose and judge (new types,
same-thing merges); the arbiter decides with the proof order; everything is a
+1/−1 change, so nothing downstream is ever rebuilt whole.

**Small research projects that fit the two:**
- **egglog** (Rust, one project) — Datalog and e-graphs unified: hash-consed
  terms (our tags), rules run to a fixpoint (our applier), and merging of
  things proven equal (our "same thing" family). The closest match to both
  halves at once, and small enough to read whole.
- **ACSets.jl** (Julia, AlgebraicJulia) — databases as functors from a schema
  category: the tag types as the schema and the KG as its instance, with the
  maths of moving data between schemas (functorial data migration).

Sources: https://arxiv.org/abs/2304.04332 ; https://arxiv.org/abs/2106.04703v5 ;
https://github.com/AlgebraicJulia/ACSets.jl ; https://arxiv.org/pdf/2203.16684 ;
https://docs.ipfs.tech/concepts/merkle-dag/ ; https://www.ontotext.com/knowledgehub/fundamentals/what-is-rdf-star/ ;
https://en.wikipedia.org/wiki/Category_of_elements ; https://arxiv.org/pdf/1009.1166 ;
https://mwhittaker.github.io/papers/html/green2013datalog.html ; https://ar5iv.arxiv.org/html/cs/0605015 ;
https://dl.acm.org/doi/pdf/10.1145/3434304

## What was built (2026-09-24)

- `warp2/tags/`: ids, base, tree, facts, lane (TagLane, BulkWriter), families,
  rules, types (TypeBook, its own lane state/store/tags/types.jsonl), apply
  (Applier), proposals (models propose, all judge, arbiter decides),
  dehydrate, convert.
- The store writes and reads the KG in tags (a new workspace from the start;
  Andrew's once EAT_KG_INTO_TAGS.bat has run). Same methods for callers.
- Webs: web tags keep their names (web_tags.match), new ones only when none
  fits, with parents; changes noted into the KG (web_tags.note); the use
  record in tags.
- Models: every context rendered as dehydrated tags with a key; the KG
  agent answers in tags and is scored on it; the Eye gets the context as
  nested tags; every training row converted; a tag skill in every dataset.
- Side step `propose_tag_types`; commands `eat_kg_into_tags`, `tag_types`.

## Open question

How far the one-piece-of-data rule goes for a fact's own details (confidence,
times, run): as signatures signed onto the fact's tag (planned), or also
wrapped as tags. Planned as signatures, since each is one plain piece of data.
