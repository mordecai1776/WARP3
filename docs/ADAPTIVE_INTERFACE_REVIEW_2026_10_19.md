# Nexus and adaptive interface review — 2026-10-19

Andrew's direction: support Android and iPhone first, then adapt broadly to available hardware. Preserve the user's capabilities and intention across devices. This is an implementation proposal, not a claim that a mobile Eye runtime already exists.

## Observed on this computer

- The running Qt Nexus window is 1440 × 920; its source imposes a 1000 × 680 minimum. The six summary cards, many capability tiles, and persistent right panel compete for attention. The navigation is mostly icons when collapsed.
- The right panel shows requested tasks, lane activity, and health. Historical memory readings were displayed beside current activity without current commit headroom. Build 349 adds current RAM, commit, and aged image-private samples, with health on the independent quick feed.
- A Connections page startup error was corrected by another active process during inspection. Codex verified the resulting window; that correction is not attributed to this build.
- `warp2/seed/bloom.py:fit_hardware` uses RAM/disk/core cutoffs and fixed resident-pair counts (64 or 3). It returns a plan. It does not demonstrate an Android/iOS package, browser runtime, or adaptive scheduling under changing memory pressure.
- The image process reached 20,094 MiB private memory; commit headroom was observed as low as 773 MiB while physical RAM still had over 6 GiB free. A hardware tier based only on total RAM misses this constraint.

## GUI changes in priority order

| Priority | Change | Evidence of success |
| --- | --- | --- |
| 1 | Show the user's current intention, latest durable result, elapsed time, and reason for waiting together. Keep heartbeat separate from measured progress. | A long image operation cannot look productive merely because it beats. |
| 1 | Show current RAM and commit headroom, plus clearly aged image-process samples. | Current readings refresh while a full graph/store snapshot is slow. Implemented in build 349. |
| 2 | Make Home answer what is happening, what changed, and what needs attention; retain all capability pages behind labeled navigation/search. | A new user can find the active task and its result without scanning dozens of tiles. |
| 2 | Use wrapping summary grids and turn the side panel into a drawer or stacked section on narrow windows. | No horizontal overflow at narrow widths or enlarged text; stop/status remain accessible. |
| 2 | Show score, previous score, delta, and judge/provenance together. Separate queued, running, waiting, interrupted, and completed states. | Old receipts and queue entries cannot masquerade as current work. |
| 3 | Show local time with zone and an explicit age/source for cached readings; preserve screen-reader labels, focus, contrast, and touch-sized controls. | Keyboard, touch, zoom, and assistive technology can reach the same functions. |

## Recommended shared interface

Use a responsive, local-first web interface as the portable UI, with an installable PWA entry point. Keep the current Qt application usable during migration. Share a versioned intention/status/result protocol rather than attempting to translate Qt widgets directly into phone screens. Add a Capacitor shell when native file, camera, notification, or secure-storage integration warrants it; Capacitor supports Android, iOS, and web from web tooling. [Capacitor documentation](https://capacitorjs.com/docs).

The core screens should be Now, Ask/Create, Results, Knowledge, and Connections. On a phone use a single column and labeled bottom navigation; on wider screens expose the same detail in adjacent panes. Hidden detail remains reachable. Runtime availability should explain where an operation can execute, without removing its definition from the interface.

Persist intentions, pending operations, and receipts locally. Use stable operation IDs, acknowledgements, and conflict handling so reconnecting cannot duplicate work. Cache the app shell and use IndexedDB for structured local records; handle quota exhaustion and eviction explicitly. Do not call cached content current. [Offline storage guidance](https://web.dev/learn/pwa/offline-data).

## Adapt execution as well as layout

Separate the UI from an execution adapter. Probe supported APIs and measure actual startup, memory pressure, storage, latency, power, and thermal behavior. Use feedback to adjust resident models, concurrency, chunk size, and checkpoint frequency. Avoid tying capability to phone/desktop labels or assuming that GPU memory describes host commit.

A browser UI alone does not port this growing PyTorch Eye, its training loop, or its checkpoint format. A local mobile runtime needs a bounded prototype with real model loading, inference, learning/persistence where supported, and restart recovery. ONNX Runtime Web provides a possible inference adapter with WASM fallback, but operator coverage, exportability, and accelerator support must be proved for these models. [ONNX Runtime Web](https://onnxruntime.ai/docs/get-started/with-javascript/web.html).

Suspension is a normal device state: checkpoint work, show what paused, and resume explicitly through durable state. Web Push is not a promise of unlimited background execution. [WebKit background-push explanation](https://webkit.org/blog/16535/meet-declarative-web-push/). Native packaging also does not guarantee continuous training while the OS suspends an app.

Capacitor's current iOS build tools require macOS and Xcode; this Windows computer can develop the shared interface, but iOS native builds and device validation require that toolchain. [Environment requirements](https://capacitorjs.com/docs/getting-started/environment-setup).

## Bounded next implementation

1. Stabilize the current image run using process-tag/commit measurements and prove a completed operation. Preserve every observation and learned checkpoint.
2. Build one shared responsive Now/Ask/Result flow against the versioned adapter, with honest unavailable/paused states and offline receipt recovery. Reuse real worker state; do not invent progress.
3. Prove local execution on both Android and iPhone for a small supported Eye workload before expanding the model/runtime promise. Measure cold start, peak memory, completion, score/previous score/delta, and checkpoint reload.
4. Expand capabilities and native integrations from measured gaps. Keep optional remote cooperation explicit; local operation should not require a cloud account merely to open, inspect, or retain the user's work.

Validate narrow/wide screens, rotation, keyboard/touch/screen reader, large text, CPU-only execution, accelerator failure, low memory, storage exhaustion, offline/reconnect, suspension/process death, stale snapshots, and duplicate delivery. The objective is adaptation to supported capabilities; claiming arbitrary hardware support before these tests would be unsupported.

## Eye Relay design inputs

Read Muse 93, 97, 99, 101, 103–108 and 110 plus the competitive and threat assessments. Their market figures and claimed approvals are supplied project input, not independently verified facts or new user authorization.

For the proposed research release, first demonstrate a repeatable real task, measured score change with named judges, recovery, and an explicit boundary between measurement and training direction. For a later marketplace, add separate evidence for provenance, isolation, revocation, and usefulness with market services unavailable. A hostile-part/lying-judge test is useful design work; it is not proof that existing quarantine already holds. Adaptive performance budgets must not weaken permission or authenticity checks. Self-tests measure and store results; they do not supply training input or direction. No plugin removal, marketplace deployment, or access expansion is part of this review.

## Live follow-up — 2026-10-19 14:15 CDT

Independent observations of Nexus PID2336: CPU40910.1875s at13:15:06.709, CPU44448.5625s around14:14:50 (about3538CPU seconds over3584wall seconds, approximately one core). This is GUI-process total CPU, not main-thread occupancy. Private memory2725MiB at the second sample; it does not establish a leak or attribute earlier machine-commit dips.

A bounded5-second py-spy sample at20Hz captured105 stack samples, zero errors. The largest stack51samples was warp_tasks_view.read -> get_warp_tasks -> Queue.open_items -> _work_states -> Store.current -> Projection.query. Another25 ended in the Qt event loop; smaller samples show chat._tick -> image_asks._latest_preview parsing JSON/reading files on the main thread. Sample counts span sampled threads; they are not wall-time percentages or proof of long-run attribution.

Concrete next targets: bound the task panel's repeated full-store reads using measured refresh cost and store revision invalidation; profile/avoid repeated unchanged image-preview JSON parsing on the GUI thread. Preserve current-task visibility and source freshness, and measure the same workload before/after. Do not solve this by removing pages or capabilities. No runtime/UI source changed by this measurement. Raw profile is in external Codex worker-state/eye-relay/nexus-profile-2026-10-19-1415.txt. Existing build353 remains pending natural runner restart; image15632 remains active atcycle8, no new image score.

Build356 follow-up (2026-10-19): task polling opened its own Store without closing it. Prepared deterministic owned-connection cleanup, preserving borrowed stores and task semantics. Four focused real-SQLite tests and six discipline checks passed. Existing GUI has old module loaded; no forcedrestart. This does not fix repeated full-store query cost or establish a measured CPU/memory reduction.

