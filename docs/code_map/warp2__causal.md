# `warp2/causal`

8 files of code (1,066 lines), 1 test files (138 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/causal/__init__.py` (75 lines)

Package entrypoint for decentralized causal inference and discovery.

- **Used by:** any module performing causal discovery or do-calculus reasoning.
- **Uses:** warp2.causal.*
- **User intention:** Make the causal presheaf machinery cleanly importable as a modular package.

### `warp2/causal/bridge.py` (67 lines)

The quarantine bridge between causal structure discovery and the WARP3 store. Turns discovered graphs into quarantined hypothesis records with evidence metadata — never directly stating statistical discoveries as proven facts.

- **Used by:** warp2/run.py (causal commands), warp2/store/store.py, callers.
- **Uses:** warp2.causal.discovery (DiscoveredGraph), warp2.causal.model; stdlib.
- **User intention:** "I want to have it more tuned to use the kg as the main part and the models being just what runs it."

### `warp2/causal/discovery.py` (167 lines)

Topology-penalised (CGES) and gluing-penalised (TCES) causal structure discovery, with nerve invariants (f0, f1, f2) and the j-stability veto.

- **Used by:** warp2/causal/bridge.py, warp2/causal/evaluate.py, callers.
- **Uses:** warp2.causal.independence, warp2.causal.site; stdlib itertools, math.
- **User intention:** "continue until all of the features of the paper are in there."

### `warp2/causal/evaluate.py` (88 lines)

Evaluation metrics for causal structure discovery: Structural Hamming Distance (directed and skeleton), precision/recall, j-stability index, and empirical CI violation counts.

- **Used by:** tests, discovery evaluation, benchmark reports.
- **Uses:** warp2.causal.discovery (DiscoveredGraph); stdlib typing.
- **User intention:** "continue until all of the features of the paper are in there."

### `warp2/causal/independence.py` (255 lines)

Conditional independence testing per regime with Fisher-z, and closed-form exact Fisher / Tippett combination functions over covers of regimes.

- **Used by:** warp2/causal/discovery.py, warp2/causal/judo.py
- **Uses:** stdlib only (math, statistics, dataclasses, typing).
- **User intention:** "continue until all of the features of the paper are in there."

### `warp2/causal/judo.py` (216 lines)

j-do-calculus: Pearl's three rules certified on covers of regimes rather than against a single global DAG, with monotone interventional aggregation.

- **Used by:** warp2/causal/__init__.py, warp2/causal/bridge.py, callers.
- **Uses:** warp2.causal.model, warp2.causal.site, warp2.causal.independence.
- **User intention:** "continue until all of the features of the paper are in there."

### `warp2/causal/model.py` (79 lines)

Causal models per regime, and interventions represented as monic sub-model inclusions rather than destructive graph rewrites.

- **Used by:** warp2/causal/judo.py, warp2/causal/discovery.py, warp2/causal/bridge.py
- **Uses:** warp2.causal.site (CausalSite); stdlib dataclasses, typing.
- **User intention:** "continue until all of the features of the paper are in there."

### `warp2/causal/site.py` (119 lines)

The mathematical site of regimes, Grothendieck sieves, and sheaf gluing / obstruction calculation. Provides the foundation for decentralized causal inference where truth is evaluated over covers of regimes.

- **Used by:** warp2/causal/model.py, warp2/causal/judo.py, warp2/causal/discovery.py
- **Uses:** stdlib only (dataclasses, typing).
- **User intention:** "We need to build all of those mathical systems built into it" and "continue until all of the features of the paper are in there."

## Tests

- `warp2/causal/tests/test_causal.py` - Verification suite for decentralized causal inference, Fisher-z independence, j-do-calculus, structure discovery (CGES + TCES + veto), and evaluation metrics.
