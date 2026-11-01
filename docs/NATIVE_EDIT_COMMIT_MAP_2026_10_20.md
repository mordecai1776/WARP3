# Native edits and learned-connection identity: commit map

2026-10-20, Codex worker 34. Source investigation and proposed integration boundary;
no live observer, new revision producer, learned edge or persistence policy enabled.

Andrew's direction is preserved: tags remain input; multiple tags support cross
training; positive/inverse streams and activation levels remain; smaller concepts
feed larger concepts, actions and master through connections that learn.

## Observed mutation paths

Paths below are relative to `projects/behemoth_eye/`.

| Path | What actually changes | Proposed publication boundary |
| --- | --- | --- |
| `pairs/pop_net.py:_batch_turn`, `_epoch_turn` | Controller returns applied effects; optimizer resets and useful starts follow | After the complete applied-effect batch, optimizer resets and useful starts succeed; before consumers read node identities |
| `pairs/pop_net.py:_grow_where_it_helps` | Guarded real `model.apply_edit`, optimizer reset, useful start | After that real sequence; retain the complete result rather than only the diagnostic node field |
| `pairs/pop_net.py:_offer_removals` | Multiple guarded real edits and optimizer resets | Collect every complete effect; `removed[:20]` is a display summary and cannot be the authoritative stream |
| `pairs/pop_net.py:_revive`, `_refresh_dormant`, `_keep_one` and `pairs/revive.py` | Direct weight/bias/connectivity/output/optimizer reset; keep_one also activates a slot | Explicit helper completion boundary, outside apply_edit; return full affected-address/reset records, not truncated summaries |
| `pairs/pop_net.py:_rebuild`, `_swap_in` | New model, copied growth state, edit, transferred optimizer, replacement binding | After swap/optimizer migration/useful start, with explicit old-to-new address and lifetime mapping; current owner correctly refuses replacement |
| `pairs/pop_net.py:widen` | Classifier replaced and optimizer rebuilt even with unchanged active-node mask | Publish schema/parameter/optimizer generation change in the encompassing checkpoint contract; do not pretend every such change is a node birth |
| `pairs/pop_net.py:restore` | Loads model/optimizer, then calls `_revive` before returning | Reconcile checkpoint identities with any restore-time resets before allowing learned-edge reads; ordinary bootstrap alone cannot attest continuity |

`pairs/task_guard.py:_tried` invokes the same `model.apply_edit` and restores
growth state in `finally`. `pairs/compensate.py:Compensating` participates in both
trials and real edits. Therefore neither a bare apply_edit hook nor a compensation
wrapper proves commitment. Publishing births from those hooks would record trial
nodes that are rolled back. Controller-batch publication alone misses helpers.

## New bounded observation: unchanged mask is insufficient

The standalone worker artifact `audit-reset-identity-2026-10-20.py` constructs a
fresh CPU native PopPair, explicitly zeros one active entry node's incoming and
outgoing weights, then calls the real `revive` helper. Five checks pass:

1. Revival reports that actual node.
2. Its activation mask is unchanged.
3. Incoming weights have been reinitialized.
4. NodeIdentityOwner.check still accepts the same supplied revision.
5. The node's birth identity is unchanged.

This is an explicit fixture observation, not a learned decision or production
checkpoint test. No fixture or result enters training or supplies its direction.
It demonstrates an additional delivery obligation: in-place reset events must be
visible to the learned-connection owner even when no slot dies or becomes active.
It does not establish a production corruption event; learned links are not live.

Proposed policy: distinguish ordinary learning updates from semantic resets. A
reset must explicitly invalidate or rebind affected incident learned connections
and their optimizer state before reuse. Whether it creates a new birth or a reset
generation is a contract decision; neither rule is implemented by this document.
Unaffected node identities/learned columns must survive. Rebuild mappings must
preserve levels and streams, rather than flattening their activation chain.

## Smallest honest paired receipt

No existing producer was established by the bounded audit. A proposed producer
belongs at the PopPair/PopNet committed-mutation owner, not the generic operational
ledger head or a display deque. One successful publication should bind:

- stable pair identity and normal/inverse stream;
- consecutive pair revision and preceding pair revision;
- complete ordered committed effects, including helper resets and affected
  lifetime/generation identities;
- old/new model and schema generations, with explicit remapping for replacement;
- exact checkpoint manifest identifying model, identity registry, learned-edge
  parameters and their optimizers as one restorable generation;
- only after durable publication: the actual containing lane sequence/hash, if
  that lane is selected. Lane position is a second cursor, never substituted for
  pair revision.

This is a proposed field contract, not a fabricated sample operational receipt.
The smallest convincing proof is one real native commit linked to its complete
effects and checkpoint, durable readback, restore of that generation, and refusal
of replay/gap/mismatched checkpoint. A failure after model mutation but before
publication needs explicit recovery/rollback; writing a receipt last does not
make several independent files atomic. No destination ledger has been selected.

## Next bounded implementation and validation

First build an opt-in mutation collector that separates trial scopes from real
commit scopes and covers controller, grow/remove, helper reset and rebuild paths.
Keep it disconnected from live training until delivery and checkpoint binding
are proven. Then extend the identity/edge owner for reset and remapping semantics.
Validate trial rollback, multi-edit completeness beyond 20 nodes, same-slot reset,
normal/inverse independence, preserved unaffected columns, rebuild migration,
publication failure recovery and checkpoint roundtrip. Test measurements remain
outside production training/direction.

Only after this boundary works should the previously measured differentiable
node-message prototype connect actual concept levels to larger concepts and
action/master consumers. Learned transforms/gates and upstream gradients must
survive each transition. Sparse/spatial routing is required before scaling the
dense prototype; current live look counts make dense all-to-all routing costly.
Existing offline gradient/lifecycle checks prove mechanisms, not image quality.

## Watcher observation, separate from the neural contract

The service lives log records termination of watcher 2600 at 19:23:10 CDT and
22684 at 21:06:03, each preceded by `worker beat stale; ending it`, then new workers.
Current watcher 25440 is alive. These code-1 exits are service-induced termination,
not established spontaneous crashes. `_watch_worker` uses the same message for
stale age, wrong PID, malformed heartbeat or read error; historical reason/age
was not retained. Underlying cause remains unknown. The 300-second watcher stack
timer exceeds the service's 60-second stale threshold, so its absence cannot rule
out a stall. No stale guard, process, task or active image run was changed.
