# WARP2/docs/KG_WEBS_PLAN.md
#
# Pathway   : WARP2/docs/KG_WEBS_PLAN.md
# Used by   : Andrew, and whoever builds the self-assembling webs.
# Uses      : nothing (a plan).
# Description: How the KG collects itself into webs — a proven base of
#   dehydrated tags, and a connection layer of webs that assemble from use —
#   what the research says is best, and how it fits the tag system.
# User intention (Andrew, 2026-09-24): "we need to look at how the kg self
#   collects into webs ... give the best result of having it have a provable
#   base ... categorical separation and oracle driven actions and separation
#   of task trees ... training stock knowledge and previous task separation
#   ... adapt to the tag system ... self order in the way that is shown to be
#   the most useful from knowledge of what is given vs what if done in the
#   warp. Something that can be set but have that setting learn from actions.
#   So the kg should be the base information stored in the form of dehydrated
#   tags and then there is a connection kg above it that is in the form of
#   several interconnected webs that continually self assemble from use."

# Self-assembling webs over a proven base — plan

## What is there now

- The base: the store — every fact temporal, hash-chained, with evidence
  (warp2/store/store.py); the tag network (overgraph.py: points, phrases,
  tags, "point derives phrase derives thing"); weights on readings learned by
  use (tagnet.py); whether a tag helped (helped.py).
- The webs: nine FIXED webs, each a hand-written SQL rule (web_membership.py:
  "first match wins"), counted (web_keeper.py), joined by crossings and same
  names (web_joins.py), filled from the web (web_fill.py).
- The gap: the webs do not assemble themselves. They are lenses someone
  wrote, not structure that use built; nothing says how sure a fact is, or
  whether it was given (found outside) or done (made and proven here).

## What the research says, and what each gives us

| Need | Best-supported idea | What it gives the warp |
|---|---|---|
| a provable base | **provenance model** (W3C PROV: every entity says what activity made it and from what) | each base fact carries how it is known and can be checked again |
| categorical separation, provably | **Formal Concept Analysis** — a lattice of "concepts": the largest set of things that share exactly a set of tags; unique for given data, built incrementally | webs of *meaning* that are not guessed: the same tags always give the same concepts |
| categories with a setting | **Adaptive Resonance Theory** — a *vigilance* setting decides whether a new thing joins a category or starts a new one; solves stability vs plasticity | one number that sets how fine the webs are — and it can be learned |
| webs that assemble from use | **Hebbian strengthening + evaporation** (spreading activation; ant-colony pheromone) | two things used together in work that passed grow a stronger link; links not used fade |
| webs as groups, reliably | **Leiden community detection** — guarantees every community is connected (Louvain did not) | webs of *use* found from the link strengths, never split into pieces |
| stock knowledge vs previous tasks | **Complementary Learning Systems** — a slow stable store and a fast episodic one; the fast one replays into the slow one | "given" knowledge in the base; each task's own web kept apart; only what repeats and is proven moves into the base |
| separation of task trees | **Hierarchical task networks**, **options** (a finished sub-task reused as one unit), and task-separated learning (PackNet, task vectors) | every job's task→plan→parts tree is its own web; a tree that passed is reusable whole; tasks do not overwrite each other |
| oracle-driven actions | **oracle-guided synthesis / CEGIS** — propose, ask the oracle about the case that would tell hypotheses apart, repair | a web is a hypothesis; the oracle (tests, the gate, every model, Andrew) is asked about the one member that would prove it wrong |
| settings that learn | **Thompson sampling** (bandits) | each setting is tried in proportion to how likely it is best, from outcomes |

## The design

### Layer 1 — the base: dehydrated tags, each with its proof

Every base fact already is a dehydrated tag (subject, relation/attr, value,
evidence, time). Added: **how it is known** — a proof, from what is already
recorded, re-checkable:

| Proof (strongest first) | How it is checked again |
|---|---|
| stated by Andrew | the ask/answer record |
| proven here — a test passed on these exact bytes | re-run the test, re-hash the bytes |
| given, from a checked source — research with its source digest | re-fetch, compare the digest |
| judged right by every model | recount the verdicts |
| one model said so | nothing — the weakest |

and **whether it is GIVEN (found outside: research, datasets, Andrew) or
DONE (made in the warp: built, proven, judged)**. The base is only ever
added to through the store's one door; nothing in layer 2 writes facts.

### Layer 2 — the connection KG: webs that assemble from use

Kept apart from the base (its own file, rebuilt from the base and the use
record at any time — so it is provable: anyone can rebuild it and get the
same webs).

1. **Meaning webs (FCA).** Things × their tags → formal concepts. Only
   concepts with enough members are kept (an "iceberg" lattice); how many is
   a setting. A concept is a web node; its place in the lattice (more
   general / more specific) links the webs.
2. **Use webs (Hebbian + Leiden).** Every time a context is built and the
   work settles, each pair of things used together gets stronger by how much
   the work passed (helped.py already measures the part each tag played);
   every link fades a little each pass. Leiden finds the webs in the link
   strengths — every web connected.
3. **Task-tree webs (HTN / options).** Every make-cycle job's tree (task →
   plan → breakdown → parts, with what each stage used) is its own web. A
   tree whose job passed is a reusable unit. Trees stay separate — a new
   task never rewrites an old one.
4. **Consolidation (CLS).** Structure that shows up in two or more proven
   task trees, or a use web that keeps helping, is offered to the base as a
   fact — through the one door, with its proof ("done, proven across N
   tasks").
5. **Joining the webs.** Things in more than one web are the bridges
   (web_joins.py already writes `in_webs`); the webs are interconnected
   through them.

### Categorical separation, with a setting

A new thing joins the nearest web only if it matches it closely enough —
**vigilance** (ART). Too low and webs blur together; too high and they
shatter. Vigilance is a setting, and like every setting below it is learned.

### Oracle-driven

A web is a claim that its members belong together. When a web's use is
uncertain (its helped record is spread wide), the member that would most
change the claim is sent to an oracle — its tests, the gate, every model's
judgement, or Andrew — and the web is kept, split or merged by the answer
(CEGIS: propose, find the counterexample, repair).

### Self-ordering: given vs done

Webs are ordered for each kind of work by how much they helped it, counted
two ways: what came from GIVEN knowledge and what came from DONE work. How
much each counts is learned — early on, given knowledge leads; as the warp's
own proven work grows and helps, done work leads. The context slice (the
narrowed KG view each task gets) takes its facts from the top webs first.

### Settings that learn from actions

vigilance, the iceberg size, how fast links strengthen, how fast they fade,
and the given/done balance are each a **setting** — set by hand to start,
then each value tried in proportion to how likely it is to be best (Thompson
sampling) from whether the work that used it passed. Same idea as tagnet's
weighted readings, one setting at a time.


## Upkeep: what code does, what needs models, and how they never fight

Andrew, 2026-09-24: "how much of the upkeep can we automate and what do we
have to use models for still we need to make sure that the models and the
automations do not fight each other."

### Code alone (no model), about four fifths of the upkeep

- each fact's proof and given/done, and checking it again (re-hash, re-run
  the test, re-check the source digest, recount the verdicts);
- strengthening links from settled work and fading unused ones;
- finding the use webs (Leiden) and the meaning webs (FCA);
- building each job's task-tree web, and spotting what repeats across
  proven trees;
- ordering webs by how much they helped; learning every setting;
- the sweep's echoes and orphans, crossings, same names;
- the automatic oracles: tests and the gate.

### Models still needed — only where no test or rule can decide

- whether a grouping means something, when nothing tests it;
- whether two things with the same name are the same thing (merge or not);
- a readable name and definition for a web;
- the oracle's answer when no test covers the case (every model judges);
- what to look up, and the facts and links a stage learned (the KG and
  wiring agents).

### The rules that stop them fighting

1. **One writer each.** Base facts go in only through the store's one door;
   the webs are written only by the web builder (code). A model never writes
   either — it gives a verdict, and code applies it.
2. **Models propose, code decides.** A model's answer is evidence with a
   proof level ("one model", "every model"), applied by a fixed rule.
3. **The stronger proof wins.** Andrew > a passing test on those bytes > a
   checked source > every model > one model. A model cannot undo what a
   test proved; code cannot override what Andrew said.
4. **No change without new evidence.** The same inputs give the same result;
   something taken out is not put back unless what it rests on changed
   (the sweep's fingerprints, the queue's held-down rule — both already work
   this way).
5. **Code first, models on what is left.** Each turn the code decides all it
   can; only the undecided cases go to the models, one item at a time, held
   by a lease so nothing else touches it meanwhile.
6. **A disagreement is not acted on by both.** When a model and an
   automation disagree, the disagreement is recorded and sent up the proof
   ladder (a test if one can be made, else every model, else Andrew).
7. **Flip-flops are measured.** Anything that changes back and forth is
   counted; past its own usual rate it is frozen and sent to the oracle.

## Build order (each small files under warp2/webs/, each proven first)

1. `proof.py` — each base fact's proof and given/done, from what is recorded.
2. `use_links.py` — Hebbian strengthening from each settled unit's context,
   and the fade; kept in state/webs/ (rebuildable).
3. `use_webs.py` — Leiden over the links (leidenalg if it installs; a small
   own version if not).
4. `meaning_webs.py` — incremental FCA iceberg over things × tags.
5. `task_trees.py` — each make job's tree as a web; reuse and consolidation.
6. `settings.py` — the learned settings (Thompson sampling).
7. `oracle.py` — the uncertain member sent to the oracle; keep/split/merge.
8. `order.py` — webs ordered per kind of work, given vs done; the context
   slice reads it.
9. `arbiter.py` — the no-fight rules: one writer, proof order, no change
   without new evidence, disagreements sent up, flip-flops frozen.
10. A general-training step that assembles the webs; the cockpit shows them.

Tests for each; a probe on the live KG with the warp stopped; then live.

## Build status (2026-09-24, BUILD_LOG 178)

All ten steps are built in warp2/webs/, with the side step, the context
source, the cockpit tab and the research seed. The old webs are eaten first
(BUILD_LOG 179): EAT_OLD_WEBS.bat, with the warp stopped. Order to run:
INSTALL_LEIDEN.bat, EAT_OLD_WEBS.bat, then RUN_WEBS_PROBE.bat, then live.

## Sources

- W3C PROV-DM: https://www.w3.org/TR/prov-dm/
- Formal Concept Analysis in knowledge networks (survey): https://link.springer.com/chapter/10.1007/978-981-95-8262-4_5 ;
  FCA extended to knowledge graphs: https://www.researchgate.net/publication/281693326 ;
  fast incremental concept lattices: https://www.sciencedirect.com/science/article/abs/pii/S0957417415000597
- Ologs, category theory for knowledge: https://arxiv.org/pdf/1102.1889v2
- Adaptive Resonance Theory: http://www.scholarpedia.org/article/Adaptive_resonance_theory
- Leiden: https://arxiv.org/abs/1810.08473
- Complementary Learning Systems: https://stanford.edu/~jlmcc/papers/McCMcNaughtonOReilly95.pdf ;
  updated: https://pubmed.ncbi.nlm.nih.gov/27315762/
- Options framework: http://incompleteideas.net/papers/SPS-aij.pdf
- HTN planning: https://www.cs.umd.edu/~nau/papers/erol1994umcp.pdf
- PackNet: https://ar5iv.labs.arxiv.org/html/1711.05769 ; task arithmetic: https://arxiv.org/abs/2212.04089
- Oracle-guided synthesis: https://people.eecs.berkeley.edu/~sseshia/pubdir/synth-icse10.pdf ;
  CEGIS theory: https://arxiv.org/abs/1505.03953
- Growing neural gas (structure grown by use): https://proceedings.neurips.cc/paper/1994/file/d56b9fc4b0f1be8871f5e1c40c0067e7-Paper.pdf
- Spreading activation: https://en.wikipedia.org/wiki/Spreading_activation ; ant colony: https://web2.qatar.cmu.edu/~gdicaro/15382/additional/aco-book.pdf
- Thompson sampling: https://en.wikipedia.org/wiki/Thompson_sampling
