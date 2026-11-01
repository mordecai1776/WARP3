# Action memory

*WARP2/docs/design/ACTION_MEMORY.md — 2026-09-10*

**What it is for.** A procedural graph is memory for *doing*, the way the
overgraph is memory for *knowing*. Andrew: "let the warp have and use a
procedual graph to act as a kind of memory for actions. There should be a lot
of small ones for actions not just one big one and we will pull the small ones
together with the kg."

Everything below follows from those two sentences and one more: "keep the goal
of consolidation of knowlage in the best usiable form."

---

## The shape

One small graph per action. Steps are nodes; what may follow what are edges
carrying a condition, a piece of guidance, and the pitfalls that step has
actually run into. There is no graph of graphs — the small ones are joined
through the store's own relations (`triggers`, `depends_on`, `derives`) and,
more importantly, through the tag network they all hang off.

Twelve parts, none of which need each other to be understood:

| part | what it decides |
|---|---|
| `edge.py` | what one transition knows, and how much it has earned |
| `graph.py` | the steps of one action, and whether it can still be finished |
| `position.py` | where each *job* stands — never where the graph stands |
| `terms.py` | the only place text becomes an address |
| `tags.py` | the only door onto the tag network |
| `separation.py` | how far apart two steps of two actions are |
| `induction.py` | which transition is worth splitting, and what to call the split |
| `validation.py` | whether a shape change may stay |
| `motifs.py` | what repeats across actions, and what that saves |
| `synthesis.py` | a skeleton procedure for a newly discovered skill |
| `persist.py` | when to write, and ending what the first version wrote |
| `guidance.py` | what a worker actually reads |
| `seeds.py` | the five actions WARP starts with |

`warp2/store/procedural.py` is the door. Nothing else imports the parts by name.

---

## Where the ideas come from, and what was left behind

**Procedural Graphs** (arXiv 2609.09153, 2026) — `(procedure, relation,
procedure)` triplets with condition / guidance / pitfalls, localised guidance
from the neighbourhood of the active node, an offline refiner that contrasts
failed runs with successful ones, edits admitted only when held-out validation
holds up, and a memory of rejected candidates.

Taken: the triplet, the localised guidance, the contrast, the trial, the
rejection memory.

Left behind: the held-out validation set. WARP has something better and already
paid for — the gate's verdict on real work. A change is judged against the
action's own settle rate, over as many further outcomes as the change was meant
to prevent failures. Situational, not a number somebody chose.

**SkillZip** (arXiv 2608.05604, 2026) — mines recurring procedural motifs across
a skill library and replaces them with dictionary entries, 3.46× smaller,
admitted only when interface, execution closure and verifier reachability
survive.

Taken: the admission test, and the idea that many small graphs are what makes
repetition *visible* at all.

Left behind: the substitution. A motif here lifts the duplicated **text** out of
its occurrences and leaves the steps exactly where they are. A procedure whose
shape was rewritten to save bytes is a procedure whose later outcomes are
recorded against something a person never wrote. `closed()` still reports
whether an occurrence *would* be substitutable, kept on the motif for the day a
structural compression wants it.

**TagRAG** (arXiv 2601.05254, 2026) — tag chains as a DAG, retrieval along the
chain rather than over the whole graph; 14.6× cheaper to build, 1.9× faster to
read than community detection.

Taken: nothing was built. WARP already had the chain — the overgraph's `derives`
walk *is* it. Separation is read off the network that exists, which is why
`separation.py` stores nothing at all.

---

## Common tags, and degrees of separation

Andrew: "have common web tags and have the others as degrees of sepration and
have that branch off like the action paths do. We will do this to reduce what is
actualy there as a form of compression of data."

A step's words become overgraph addresses through the overgraph's own `carry`:
`tag:about=invariants`. That is the *same* address a fact whose value is
"invariants" already hangs off. A step about invariants and a fact about
invariants are not two things that resemble each other — they are two things at
one address. That identity is the consolidation.

Common and particular are told apart by **counting**, never by a list: an
address carried by a share of the actions is the web everything hangs on; one
carried by a single step is what makes that step particular. The answer stays
right whether there are five actions or fifty.

What a worker is handed thins out with distance — measured on the five seeded
actions, from `execute_sandbox_proof`:

```
  Near this step (1 away): 3 steps, in full
  Beyond that (2 away), about: 4 words
  Further out (3 away): 3 steps
```

That is the compression as it is actually met. The near neighbourhood arrives
whole; the size of the far one arrives without being paid for.

---

## Five defects in the version of 2026-09-10, and what replaced each

**1. A second tag network.** `tag:test`, `tag:ast` — bare strings shaped like
the tag network's addresses, which every `is_term` check in the system read as
term addresses, and which were never declared in it. Against Andrew's own rule
written into `overgraph.py` on 2026-08-27: *"The overgraph SHOULD BE THE TAG
NETWORK."* Now: plain words on a step, one address form, minted in one file,
through the overgraph's own `carry`. `Cleanup` ends what the old shape already
wrote; the overgraph's existing `retire_empty` collects the addresses.

**2. A new attribute per step.** `attr="node_tag:<step name>"` — an unbounded
attribute vocabulary in a store that ends attributes rather than editing them.
Now: one attribute, `about`, for the whole layer, and a fixed list of eight
attributes a graph may write, enforced in `Persist`.

**3. The whole graph written on every settled pass.** `record_outcome` called
`save_to_kg` — roughly seven rows plus a fresh whole-graph evidence blob to move
one counter, at this tree's measured 51 ms per append. Now: mark dirty, write
once at `refine_procedural`, and only if the content address moved. Twenty-five
outcomes write nothing.

**4. One cursor shared by every job of a kind.** A single `active_node` on the
shared graph, advanced by whichever work item settled last. The same defect
class as the 118 subject/attribute pairs with two live answers, and against the
standing rule of 2026-09-04: *one writer per lane*. Now: the graph is a map and
holds no position; `Position` keys by work item, is never persisted, and is
dropped when the job closes.

**5. A keyword list.** Splitting fired on whether a failure contained "syntax",
"parse", "import" or "contract" — the same shape as the junk-word list banned
outright in CENTERING_IMAGE, and wrong for the same reason: it can only name the
failures somebody already thought of. Now: the split word is whichever term is
common in the failures on that transition and rarer in its successes, through
the same tokenizer the tag network uses. A failure about a "wobbulator" is split
on correctly, and no list could have contained it.

**A sixth, found while rewriting.** `action:repair` declared a step called
`locate_failing_frame` and then joined its transitions through
`isolate_culprit`, so the described step sat unreachable while an undescribed one
was created by the edge that named it. A worker read an empty step where a
described one was meant to be. Fixed in `seeds.py`.

**And one knob removed.** `EVOLUTION_ALPHA` and the 0.1 / 5.0 weight clamp are
gone. An edge's confidence is the posterior mean of its own record —
`(passes + 1) / (passes + failures + 2)`. Untried reads 0.5, a run of successes
approaches 1 without reaching it, one failure after ninety-nine barely moves it.
Bounded by arithmetic rather than by a clamp, smooth rather than stepped, and
nothing to tune. This is what "adaptive, not a hard limit" looks like in one
number.

---

## What is measured, and what is not

- 22 property checks pass against the real overgraph.
- Five seeded actions, all reachable end to end.
- Twenty-five recorded outcomes: **zero** store rows.
- An unchanged graph flushed twice: **zero** store rows.
- Seeding binds the tag network at a one-time cost of ~290 rows, then nothing —
  the overgraph states an edge once and checks the record once per new pair.
- Motif compression on the five seeds alone: **1.0×**. There is nothing to
  compress yet, and that is the honest number. With seventeen actions (five
  seeded, twelve synthesised from skills) sharing one recurring gate refusal:
  6 motifs, 1,485 characters saved, **1.033×**.

The compression is real and it is small, because the payoff scales with how many
actions there are and how much they repeat. It is worth having for the same
reason the many-small-graphs shape is: a single big graph has no repeats to find.

**Not measured:** whether the guidance changes what a worker does. That takes a
run. The counters are in place for it — every transition now records what its
failures and its successes had in common — and `python -m warp2.run procedural`
reports it.
