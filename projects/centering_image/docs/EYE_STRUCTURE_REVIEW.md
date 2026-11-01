# Eye structure review

User clarification: a model for every concept; a continually rotating layer that attaches outputs to the data and feeds the enriched data back through the same layer until it stops firing; only then send the result to the master, followed by a similarly structured action network.

Required path: data -> concept-model population -> attach outputs to data -> repeat through the same population until firing stops -> master -> analogous action population and feedback loop -> output.

## Source audit

- `generator.py` currently projects a formed subject tag directly into one action-role NetworkPair per RGB pixel channel. It does not use a concept population, recurrent concept processing, the master, or a recurrent action population. Reusing NetworkPair and NestedTagInput does not implement the complete Eye structure.
- Eye `apex/core/pair_registry.py` supports persistent models per tag identity.
- Eye `apex/core/activation_cycle.py` runs a front repeater before each master gate. It merges input, context, and numeric feedback into a feature reading, then evaluates the population and resolves prime space. The outer cascade repeatedly reaches the master and action boundary while energy decays; this is not the requested single handoff after concept firing ceases.
- The action boundary defaults to no action families. It does not provide the requested analogous recurrent action system.

## Clarification needed before changing activation semantics

Define what counts as firing and what causes a concept to stop firing when its output has been attached. In particular, distinguish absence of new contributions from absence of activation: a stable nonzero output is not automatically silence. Do not substitute a fixed pass count, numeric convergence, or energy exhaustion for the user's intended rule without establishing that rule.

## Work after the structure is settled

Implement and test the ordering and retained feedback explicitly, preserve the legacy pixel checkpoints as legacy adapters, and expose the actual concept/master/action trace. Then add separate reader feedback signals, capacity experiments, loss-based stall responses, queue diagnostics, and verification across several samples. Those improvements must operate through the agreed architecture.
