# WARP2/design/plans/TAG_SYSTEM_CARRY_2026-11-10.md

The tag system Andrew described, carried from WARP1 into WARP2. Written by Claude, 2026-11-10, after the whole WARP2
knowledge graph was dehydrated (BUILD_LOG 1502: 160 segments, 13,830,012 entries, 7.81 GB -> 0.294 GB, every line
read back the same; originals kept). His newest words lead where they differ from WARP1's; they are in
design/ANDREW_DESIGN.md (2026-11-10 18:13-20:21).

## What WARP1 already built (WARP\warp\kg\, WARP\docs\KG_DESIGN.md)

| WARP1 file | What it is | His words in it |
|---|---|---|
| dehydrate.py | every record a dehydrated tag first; exact read-back (`encode_exact`, the exactness law) | 2026-07-12 "All of it should be done in dehydrated tags and then formed into tag web tags." 2026-07-20 "recreate EXACT data from a dehydrated state" |
| tags.py | tags and the tag web over them; connection one-way, link two-way; the mandatory user intention tag | 2026-07-12 "A connection tag is one-way, a link tag is two-way." |
| commons.py | the common uses kept whole; every other use stored as its distance from a common (or a mix of commons) plus the exact rest - compression and prototype the same thing | 2026-08-14 "for everything it will be its use even in compression" |
| tokens.py | net tags as single tokens models learn the meaning of; the training corpus | 2026-07-17 "they will act as single tokens to train on" |
| nested.py; BEHEMOTH_EYE apex/core/tag_input.py | anything handed to a model is formed nested tags; the Eye reads them with no tokenizer (WARP1 KG: behemoth_nested_tag_input PROVEN_WORKED) | "The nested tag system replaces the token system." |
| distill.py, layers.py | layers of simpler expression down to one word; groups of groups with a pointer to the data | 2026-07-17 |
| webs/ (action, logic, structure, connection, representation, separation, spread, formation) | the webs, each a relation family with its direction and its slice rule; the connection web above the rest | 2026-07-12 "the context and connection for everything" |
| strength.py | connection strength set at random, made stronger by use and outcome, pruned by dehydration | 2026-08-19 |
| modality.py | each modality's separation metric and law, measured | 2026-08-14 |

Lost because WARP2 began as a clean slate and the Eye's tag_input.py could not import warp.kg (BUILD_LOG 2026-08-31f).

## His words of 2026-11-10 that set the shape

- Two layers: the raw layer (dehydrated underlying tags) and the connection layer over it (connections, a higher construction).
- Web tags: a mechanism in the tags that replaces parts that are repeated (WARP1's commons is this mechanism).
- Tag webs: groups that sit on the connection layer, keeping similar things together (logic, code).
- No text in the graph; tags nest, so tags themselves are dehydrated.
- Specialty tags: a tag type for almost any mechanism that can be proposed (time, exclusion, relations by whether a tag is in place, mandatory, connection, alteration); new ones accepted by the standard methods with a "temporary until proven" safeguard that is itself a tag.
- The alteration tag on every touch of a file.
- A step that looks for better web tag designs.
- The Eye and the models learn tags and web tags exactly like tokens; what they see does not change, only its form.
- Nothing already built is thrown out: every connection, tag type and mechanism stays.
- The warp runs nothing until this is in and the KG and the Eye work as he intended (ALL_STOP raised 2026-11-10 20:22 CST).

## Order

1. The warp reads the dehydrated lane (the store, replay, verify, count, tail) - so the originals can be retired when he says. (BUILD_LOG 1503)
2. (BUILD_LOG 1504, first part) Web tags in the raw lane, made when needed, and the warp's own step that keeps
   the graph dehydrated with them each turn (keep_the_kg_small). BUILD_LOG 1505: signatures as nests of pieces kept once (times were
   already time values). Still to do here: WARP1's commons near/blend forms against the settled web tags.
   Web tags as WARP1's commons: repeated parts in the raw tags replaced by a common plus its alterations, across the whole lane; text and times taken into tags; exact read-back.
3. The connection layer with its tag webs (WARP1's webs: action, logic, structure, connection, link; directions kept).
4. Specialty tag types that hold a mechanism, with "temporary until proven"; the first two: alteration (every touch of a file) and time.
5. The step that looks for better web tag designs (WARP1's separation/commons measured against each other).
6. Every feeder takes only the part of the KG it needs (his words of 21:02), through the slice WARP2 already has
   (warp2/store/context.py `Context.slice`: a focus, a bounded ranked set and why each is in it - carried from WARP1's
   webs/spread.py and connection.context_slice). Today only the models' make cycle uses it; the Eye's block teaching
   reads every block in the KG each turn (block_pairs.choose: pull_from_kg(limit=10**9)).
   Every feeder hands the Eye and the models the same content as dehydrated tags; WARP1's tag_input carried into the Eye; each tag and web tag a token, a synthetic pair for each that is not a concept pair or hidden concept pair.
7. The LoRA taught the dehydrated form (WARP1's tokens.py corpus).
8. Measure each feeder's time before and after; measure what the Eye kept; retrain what did not carry.
9. He lifts ALL_STOP.
