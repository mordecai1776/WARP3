# Proposal: record delivered KG lookups through the existing tag system
2026-10-19 America/Chicago — directly approved by Andrew; implemented in build 357, pending natural runner start

Observed gap: Loop builds a task slice through build_context and renders it for model work. Raw retrieval is not an Applier event in the examined path. Settled outcomes already call tags_helped -> Helped.unit/use_links.record; shares_of requires via. Direct supports-linked findings added in build355 lack via credit. Context.slice is deliberately read-only and is also used for inspection.

Proposed bounded first step:

1. Record a lookup event only at the model-delivery boundary in Loop, after a successful context build has selected its bounded items. Keep Context.slice and Store.current read-only. A graph query, failed read, background GUI refresh, diagnostic, or self-test must not increment model-use counters.
2. Encode events with the existing tag representation and one-writer path. Include task/work ID, occurrence/delivery identity, selected fact keys, retrieval route (including direct research supports links), source journal reference when available, observation time, and explicit event kind lookup. Distinguish selected/offered material from a model claiming it helped. Do not claim an event is receipt-bound until an actual matching canonical event is available.
3. Deduplicate repeated processing of the same delivery identity. A later, separately delivered lookup counts again. Keep lookup frequency and settled-task outcome/co-use as separate observations; do not turn either into truth, approval, or a training target.
4. Leave current grounding grades, finite context budget, mastery gate, stop behavior, and outcome-weighted link rules intact. Do not automatically change retrieval temperatures or their relative weights in this first step. Any later adjustment requires measured task outcomes and a separately reviewed rule.
5. Implement tests using temporary state only: duplicate delivery, separate delivery, lookup before outcome, successful/failed outcome distinction, direct finding provenance, failed reads, UI/diagnostic/self-test exclusion, and existing budgets/grades. Tests measure/store only; their data and scores never enter live training or learning direction.

Activation and evidence:
- Preserve the active WARP run. Prepare source and focused tests first; no hotpatch or forced restart.
- When a future natural runner start loads the change, verify one actual task delivery event and its matching source event, then report lookup count alongside outcome evidence, score, previous score and delta. Report unavailable fields as unknown.
- No new family/schema should be invented if an existing compatible event/tag form can represent the observations. Inspect its validation and authorization contract before coding; document any required schema change for review.

Direct decision received from Andrew: **Implement lookup recording**. Outcome tracking stays intact and automatic weight changes remain deferred.

Implementation (build 357):
- `tags.lookups.call_with_lookups` scopes collection to the model doer inside Loop's guarded `do_work`. A successful `Fleet.ask` return captures model identity, prompt digest/length, time and selected fact keys/subjects/routes. Context/Store reads remain read-only. Hands, existing-test checks, explicit self-tests/diagnostics/evaluations, no selected facts and backend exceptions add no verified lookup frequency.
- The supervised return adds marked observation metadata while preserving dictionary worker fields at the top level; with no observations the result is unchanged. Loop removes metadata before settlement/training consumers; the canonical `do_work` entry retains the observations. A separate guarded `record_kg_lookups` action encodes them with existing `facts.stated` tags (`has kg_lookup`) into the canonical journal/receipt lane. No new base tag type, KG schema, live fact assertion, grade, weight or learning callback is added. Bookkeeping does not enter the retrieval KG.
- Every actual wrapper invocation gets a delivery identity; every answered call gets an index. Reprocessing the same batch uses the existing Pathway receipt mechanism; the reader also deduplicates event IDs. Separate calls/deliveries count separately. A receipt replay is never a new delivery. Source seq/hash/receipt refer to the matching canonical `do_work` event, not an assumed future receipt.
- `lookups.frequency(entries)` counts verified fact deliveries and separately reports unverified calls; Loop exposes the per-action summary in its report. Only literal containment of the entire rendered slice verifies all selected keys. Truncated/transformed prompts retain selected provenance with unknown coverage and receive no verified fact credit. Answering proves delivery, not that the model used or benefited from the facts. No prompt/answer bytes are added to these observations.

Coverage limits:
- Capture covers Fleet text asks on the scoped execution context. Unpropagated new threads, alternate backends bypassing Fleet, and token-chance calls are not covered. Their absence is not evidence of no KG use.
- A doer that crashes/cancels before returning loses its in-memory observation envelope, even if an earlier call answered. A stop/refusal can leave a canonical do_work observation without a successful tagged action; the failed record remains visible. Automatic backfill after that gap is not implemented; ordinary resume never invents a new delivery. This is conservative undercounting, not an exactly-once crash-recovery claim.
- The active runner already loaded the old modules. Source/tests are ready; actual live delivery and its matching record must be verified after a natural start. No hotpatch/restart, model judgment or quality improvement is claimed.
