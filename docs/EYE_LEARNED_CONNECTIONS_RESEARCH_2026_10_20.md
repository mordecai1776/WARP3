# Eye: learned connections that preserve the activation hierarchy

2026-10-20. Status: research and proposed implementation contract; **not deployed**.

Andrew directly required: pause external small-model/specialization training; focus Eye/images; keep tags as input and multi-tag cross-training; keep the activation/node-level chain so smaller concepts can feed larger concepts; learn the connections themselves. He then asked for comparison with other models. These direct corrections supersede the withdrawn one-pass draft.

## What the current source actually does

- `eye/concept_cycle.py` retains activation passes, spatial child looks, refeeding, dependencies, and concept/hidden/synthetic pairs. That chain stays.
- `eye/node_tags.py` reads internal node activations, then converts them to Python values and named node tags. `TagLayer.seen_by` excludes node tags from small concept inputs; `test_connection_layer.py::test_node_tags_are_for_the_master_only` explicitly checks that behavior. Concept labels can feed subsequent concepts, but that is different from direct trainable node-to-node links.
- `pairs/pop_net.py::logits` uses inference mode. `pairs/node_reading.py::node_outputs(..., keep_grad=True)` can retain gradients, but the existing tag serialization route cannot carry a downstream gradient through the source node.
- `eye/warp_pictures.py` teaches pixel values to the paired painter. Those lessons do not also teach the separate `draw` selector. The selector and pixel renderer need separate, explicit credit assignments.

The one-pass draft was never enabled in `training_focus.json`. It has been archived at `archive/2026-10-20_codex_eye_images/withdrawn_one_pass/`; the original four Eye source files were restored and verified byte-for-byte against their saved originals. No checkpoint was migrated by that draft. Pausing external training is a separate retained change.

## Relevant published mechanisms

| Approach | Mechanism worth testing | Limit for this Eye |
| --- | --- | --- |
| [Graph Attention Networks](https://arxiv.org/abs/1710.10903) | Learned feature transforms and neighbor attention provide a direct neural message path across successive graph layers. | Learned attention on candidate edges does not, by itself, learn arbitrary graph topology or discrete execution order. |
| [Dynamic Routing Between Capsules](https://arxiv.org/abs/1710.09829) | Lower-level part representations make transformed predictions for higher-level wholes; agreement changes routing. | Iterative routing has extra compute/storage costs; its reported recognition results do not establish image-generation quality or this system's scalability. |
| [Feature Pyramid Networks](https://arxiv.org/abs/1612.03144) | Lateral and top-down feature connections preserve useful representations at multiple image scales. | A feature pyramid does not supply named, dynamically growing concept modules or a learned firing order. |
| [Recurrent Independent Mechanisms](https://arxiv.org/abs/1909.10893) | Separate recurrent modules activate selectively and communicate through attention. | Its attention interface is a learned translation layer; it must be accounted for rather than described as free communication. |
| [Neural Production Systems](https://arxiv.org/abs/2103.01937) | Learned matching selects sparse rule/entity interactions over stages. | A useful comparison for controller selection; not proof of arbitrary ordering among growing, unlike paired modules. |
| [Universal Transformers](https://arxiv.org/abs/1807.03819) and [PonderNet](https://arxiv.org/abs/2107.05407) | Repeated computation and learned halting can be trained with task objectives. | Repeating an operation is not automatically independent per-pass learning; a learned halt still needs an external hard resource bound. |
| [U-Net](https://arxiv.org/abs/1505.04597) and [latent diffusion](https://arxiv.org/abs/2112.10752) | Multiscale decoder paths and conditioning offer useful patterns for an image action that uses spatial detail and a higher-level request. | U-Net alone is not a text-to-image generator. Latent diffusion adds an encoder/decoder, denoising objective and substantial training requirements; it is not a drop-in fix for this paired painter. |

These are mechanism comparisons, not a claim that this combination is unique or mathematically best. Relay assertions that no other model learns order, placement or related mechanisms have not been established by an exhaustive literature review.

## Recommended first experiment — a learned message graph over the existing pairs

This is an engineering inference from the source and papers, not an established result for WARP.

Keep the concept models separate and inspectable. Preserve their internal pop-up node levels, spatial locations, activation passes, hidden/synthetic kinds, and positive/negative pairs. Give an active source node a direct tensor connection to a receiving node/interface. Preserve the source level and spatial alignment; do not replace all node levels with a single whole-image average or two final class scores.

For a candidate connection from source `i` to receiver `j` at pass `t`, test:

```
message(i -> j, t) = gate(i, j, t) * W(i, j) * source_nodes(i, t)
receiver(j, t+1) = paired_module_j(raw_input, input_tags,
                                 aligned_messages_to_j, previous_state_j)
```

`W` is trainable; the gate is also trainable and can depend on current content and previous pass state. The topology chooses candidate connections; learned edge strength, learned activation choice, learned order, and learned halting are distinct things and must be measured separately. Use sparse candidate edges and a compact shared projection plus optional small edge adapters before considering a dense matrix for every pair of modules. Stable module/node IDs must survive renaming, growth and reparenting.

Smaller-to-larger composition comes from successive passes. Lateral and feedback links can remain available. Hierarchy labels should guide candidates without imposing a permanently fixed order: the same module may participate at different passes for different inputs. Keep both networks of each pair distinct through the interface, rather than treating the inverse stream as a disposable sign bit.

The master receives the composed representations and the task request; the image action receives master intent plus appropriate spatial/part features. A separate concept visibility layer can remain inspectable without assuming every future action must run through every concept.

## How the connections learn

1. Initially freeze existing source concept weights while training the receiving interfaces and edge parameters on actual labeled training data. Frozen weights do not require detaching the new trainable edge operations.
2. Use local larger-concept supervision and image-action supervision to update the relevant edge transforms/gates. Preserve all validated labels on a multi-tag item, with explicit confidence and separate losses. Do not manufacture negative labels for unmentioned concepts.
3. For a joint-training experiment, use a differentiable training forward through the active source and receiver nodes. Calling the existing inference-only `read` methods and converting outputs to tags cannot provide that gradient. Log which parameter groups actually received gradients.
4. Learn discrete selection/order with an explicitly chosen estimator or relaxation. A hard top-k/argmax index has no ordinary gradient through its choice. Compare soft routing first against a hard-routing baseline; document bias if using a straight-through estimator. Do not claim that learning continuous weights alone proves learned order.
5. For recurrent passes, specify the credit horizon. Unrolling retains activations; checkpointing trades compute for memory; truncating gradients limits which earlier passes can learn from later errors. No constant-memory claim follows from weight sharing alone.

The image action has two jobs: choose the requested operation and generate its pixels. A rejected drawing is evidence about rendering, not automatically evidence that the action should have chosen `rest`. Keep operation labels separate from rendering/part/layout losses. Compare the existing coarse-to-fine painter with an explicitly conditioned multiscale residual/denoising variant before selecting a more expensive generator. Preserve tags, masks/layout when available, and independent noise for variation. Removing a reference-file hash without a replacement variation model can produce averaging; no quality gain is assumed.

## Acceptance evidence before production migration

- A controlled small-part -> larger-part -> whole -> master -> image-action fixture shows the actual intermediate tensors and pass order. Disabling an edge changes the intended downstream behavior.
- The designated downstream training loss produces nonzero gradients and parameter updates in the edge transform and gate. A local-training phase can hold the source pair fixed; a separate joint phase verifies upstream credit when enabled.
- Two inputs that need different ordering produce different recorded routes for task-relevant reasons. A fixed hand-specified chain is only a connectivity check.
- Multi-tag cross-training and frozen/held-out exclusion remain passing. Self-test fixtures/results are measurement artifacts only and must never be ingested as production training examples or direction.
- Save/reload retains connection weights, optimizer moments, node identities, paired streams and topology. Growth/reparenting and rollback are exercised; incompatible replay input schemas are archived rather than silently reinterpreted.
- Compare held-out image/task score, previous score, delta, peak private memory/commit, completed work and runtime against the preserved baseline. Heartbeat freshness and a falling training loss are insufficient evidence of a better Eye.

No live architecture migration, image-training outcome, new quality score, or gradient-validation result is claimed in this research note.
