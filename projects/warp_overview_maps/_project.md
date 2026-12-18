# Project: warp_overview_maps

**Path:** projects/warp_overview_maps/_project.md

- **What it is for:** maintain two self-updating multi-resolution maps of WARP2: a visual observer map for people and a compact operational overview for models
- **State:** open
- **Areas:** 9 (2 files present, 22%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| canonical_architecture_graph | derive one canonical graph of modules, symbols, projects, actions, dependencies, gates, receipts, and runtime wiring from source and KG | `projects/warp_overview_maps/canonical_architecture_graph.py` | yes |
| change_and_history_view | show additions, removals, replacements, drift, newly proven parts, and broken connections over time | `projects/warp_overview_maps/change_and_history_view.py` | no |
| human_observer_map | render a navigable visual map in the observer with whole-system, subsystem, project, file, and symbol resolution | `projects/warp_overview_maps/human_observer_map.py` | yes |
| map_validation | test that every displayed node and edge has an owner, source, status, and provenance and that maps do not claim unproven wiring | `projects/warp_overview_maps/map_validation.py` | no |
| model_system_overview | produce a bounded model-readable overview showing what each part does, uses, feeds, proves, and currently reports | `projects/warp_overview_maps/model_system_overview.py` | no |
| multi_resolution_navigation | support scalable drill-down and roll-up without handing models the entire graph or losing provenance | `projects/warp_overview_maps/multi_resolution_navigation.py` | no |
| runtime_wiring_and_proof | show whether each component is described, present, callable, registered, exercised, proven, stale, or disconnected | `projects/warp_overview_maps/runtime_wiring_and_proof.py` | no |
| self_update_pipeline | refresh maps automatically after source, KG, project, queue, receipt, or runtime wiring changes | `projects/warp_overview_maps/self_update_pipeline.py` | no |
| shared_schema_and_exports | define one versioned map schema with observer, model-context, JSON, and human-readable exports | `projects/warp_overview_maps/shared_schema_and_exports.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
