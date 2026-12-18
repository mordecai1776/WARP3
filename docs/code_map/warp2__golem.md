# `warp2/golem`

2 files of code (625 lines), 1 test files (156 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/golem/__init__.py` (30 lines)

Package entry for the Surface Golem (`Seraph Golem`): capability acquisition (`observe -> dehydrate -> repeat`), self-reformation toward user intention across the `nexus` (contained) and `golem` (wild) regimes, and user-rejection negative-stamp propagation to the Nexus spool.

- **Used by:** warp2/run.py, warp2/golem/surface.py, warp2/golem/tests/test_surface_golem.py.
- **Uses:** warp2/golem/surface.py.
- **User intention:** "1. Capability acquisition: the system must be able to SEE a capability and REPEAT it... 2. Self-reformation toward user intention... 3. Two regimes: at the NEXUS level, keep reformation CONTAINED (stable hub). At the SURFACE/GOLEM level (Seraph Golem instances), let it RUN WILD... 4. User rejection is a system flag."

### `warp2/golem/surface.py` (595 lines)

Implements the Surface Golem (`Seraph Golem` instance, `muse-84` & `muse-85`): 1. Capability Acquisition (`observe_capability` & `repeat_capability`): watches a capability trace `(input, action, output)`, dehydrates it into Prime-Space tags, supports both `model_search` and `self_improvement` engines, and tracks continuous temperature deltas and slopes on replay (no pass/fail bars, `muse-83`). 2. Two Plasticity Regimes (`NEXUS_REGIME` vs `GOLEM_REGIME`): at the Nexus level, surface self-reformation is contained (only bounded parameter tweaks allowed); at the Surface Golem level, it runs wild to reshape visuals, interface, and behavior to the user's intention. 3.

- **Used by:** warp2/golem/__init__.py, warp2/run.py (the `golem` command), warp2/golem/tests/test_surface_golem.py.
- **Uses:** warp2/store/store.py (Store, store_home), warp2/train/mistakes.py (Mistakes), warp2/util.py (atomic_write_bytes, ensure_dir, now_iso, sha256_hex).
- **User intention:** "1. Capability acquisition: the system must be able to SEE a capability and REPEAT it. Observe -> reproduce... 2. Self-reformation toward user intention: the instance reshapes itself — visuals, interface, behavior, everything — to fit the user's intention. 3. Two regimes: at the NEXUS level, keep reformation CONTAINED (stable hub). At the SURFACE/GOLEM level (Seraph Golem instances), let it RUN WILD — the edge is the testing ground. 4. User rejection is a system flag."

## Tests

- `warp2/golem/tests/test_surface_golem.py` - Verifies the Surface Golem (`Seraph Golem`, `muse-84` & `muse-85`): 1. Capability acquisition (`observe_capability` -> `dehydrate_trace_tags` -> `repeat_capability` with continuous temperature deltas & slopes). 2.
