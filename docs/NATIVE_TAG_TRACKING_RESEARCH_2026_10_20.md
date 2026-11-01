# Native tracking through existing tags: research and candidate approaches

2026-10-20, worker 35. Research accompanying candidate proposals, not approval,
deployment, a model vote, or a change to the keep-running instruction.

## Observed existing mechanisms

`warp2/tags/tree.py` represents signatures and nested typed data with deterministic
content-derived IDs. `tags/facts.py:stated/read` serializes ordinary facts and their
statement events. `tags/lane.py` keeps these in the canonical chained tag lane;
Store is its existing write door. Structured payloads use Evidence, and
Store.payload returns the complete payload rather than its query preview.

Three distinct meanings of "tag" must stay clear:

| Mechanism | Existing owner and reader | Suitability for native tracking |
| --- | --- | --- |
| Three-type structural representation | tags.Tree/facts; Store/lane readers | Can carry the complete committed-change record without inventing a new base type |
| Model-created automatic tag types | TypeBook, proposals.turn, arbiter; Applier | Can classify recorded facts under existing write/check/etc families, but cannot observe a mutation never published by its owner |
| Directional semantic logic tags | LogicRegistry.create_tag/register_type; LogicWeb | Schema/relationship vocabulary, not a consecutive native revision counter or durable commit producer |

`tags/types.py` puts declarations in a separate types lane. Existing families are
write/use/check/research/make/stated. `tags/rules.py` permits a bounded matching and
value-copy rule language, with cycle checks. `tags/apply.py` applies eligible rules
and avoids duplicate current attributes. The current rule language is not an
arbitrary native event callback, full mutation validator, or transaction engine.

Proposed minting: an explicit native committed-mutation owner creates observed
event instances; code does not ask a language model whether a weight reset happened.
An event can be expressed as an ordinary `has` attribute with structured value and
tagged by the existing Store representation. Any *new automatic classification
type* would follow the existing model/arbiter declaration path. No type is declared
here. Proposed readers: identity/generation owner, learned-edge owner, checkpoint
validator and diagnostic/KG projections, with separate revision and lane cursors.

## Research carried with the proposals

ReDo studies dormant neurons in deep reinforcement learning and recycles them
during training. It establishes recycling as an existing technique; its abstract
does not establish a WARP lifetime/edge-invalidation protocol or image benefit.
[Sokar et al., ReDo](https://arxiv.org/abs/2302.12902).

Graph Attention Networks stack neighborhood-attention layers and learn differing
contributions from neighboring nodes. This is a relevant model for learned
messages while preserving several levels. It does not demonstrate our dynamic
normal/inverse node lifecycle, checkpoint recovery, or image-action training.
[Veličković et al., GAT](https://arxiv.org/abs/1710.10903).

Event sourcing records ordered state-changing events and distinguishes the event
history from derived current state. Rebuild/replay claims require actual event
coverage, rather than an incidental log. Applying that principle to WARP is an
engineering inference; it does not prove an existing native producer or allow
replaying stochastic optimizer steps from incomplete metadata.
[Fowler, Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html).

## Candidate approaches, not a declared winner

**Normal candidate: existing tagged fact per committed native mutation batch.**
Reuse facts/Store/Evidence rather than add a separate general tag system. Preserve
explicit pair/stream, previous/current pair revision, model/reset generations,
complete effects and edge-state changes, plus a checkpoint binding. Record actual
lane seq/hash as its own cursor after publication. Existing rules may classify the
published fact. The owner must exclude speculative guard trials and include helper
resets/rebuild/restore paths; tags alone do not create that coverage. Several files
and in-memory changes still need crash recovery and atomic checkpoint design.

**Exploratory candidate: tagged content-addressed commit graph.** Keep a tagged
manifest whose parent names the previous manifest, and whose children name complete
effect/model/registry/edge/optimizer blobs. Repeated unchanged blobs can share
content identity; event occurrence/revision must still distinguish two real resets.
This could make checkpoint differences and branching explicit. It requires a
well-defined durable root publication, replay/refusal rules and a missing-blob
recovery protocol. It is not inherently more correct or cheaper than the normal
candidate and has not been implemented or benchmarked here.

Both candidates retain tags as input and preserve multi-tag cross-training and the
normal/inverse activation chain. Neural transport remains a separate learned path:
transforms/attention/gates must train with gradients reaching smaller concepts,
then larger concepts and action/master consumers. A tag relation is an address or
observation; it is not a substitute for trainable neural connection weights.

## What is established and what remains

Read-only history shows local models have previously produced some accepted tag
types; this is not evidence they can correctly design native reset tracking now.
No cold model load or new model competency test was run. A focused evaluation must
measure exact event semantics, trial exclusion, reset completeness, revision gaps,
rebuild mapping and recovery; a proposal vote is not that evidence. Existing
run-time and training safeguards remain in force.

Neither candidate is deployed or promoted from a self-test score. No multi-model
vote has been run, and no other Codex chat was contacted. Relay corrections
207 over 206 and 211 over 210 are preserved as project input; relay messages do
not change this worker's direct authorization or supply new design authority.

This research and these candidate descriptions may be filed as explicitly
unreviewed KG findings/proposals. Raw diagnostic fixture payloads and measurement
results remain separate and never enter production training or its direction.
