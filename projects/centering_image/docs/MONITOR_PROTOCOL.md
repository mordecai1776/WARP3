# Experiment status interface

**Path:** `WARP2/projects/centering_image/docs/MONITOR_PROTOCOL.md`

- **Used by:** The experiment runner and GUI contributors.
- **Uses:** `../monitor.py`, `../gui.py`.
- **Description:** A small atomic snapshot shared by the runner and observer.
- **User intention:** Show the user what the project is doing and retain the evidence behind its reports.

## Ownership

The runner owns experiment state and calls `monitor.publish(run_dir, snapshot)`. The GUI only reads those snapshots; explicit controls route start/pause/resume/stop requests through `controller.py`. Each run has `WARP2/state/centering_image/<run_id>/monitor.json`; images and full evidence stay alongside it. The publisher validates before writing and atomically replaces the snapshot. A rejected update leaves the previous snapshot intact.

Publish on stage changes and at least every 10 seconds during longer operations. The observer labels a running snapshot overdue after 30 seconds without an update. That indicates missing telemetry, not proof that the process is dead. Completed, paused, failed, and stopped runs retain their declared state without being mislabeled as stale.

## Snapshot fields

`publish` supplies `schema_version: 1` and a timezone-aware `updated_at` timestamp. Callers supply:

| Field | Meaning |
|---|---|
| `run_id` | Exact name of the containing run directory |
| `task` | What the model was asked to produce |
| `status` | `running`, `paused`, `completed`, `failed`, or `stopped` |
| `stage` | `generating`, `reading`, `deriving`, `training`, `evaluating`, or `searching` |
| `message` | Plain-language account of the current activity or stopping reason |
| `attempt` | Nonnegative integer count of the current attempt |
| `image` | Optional image path relative to this run; outside paths are rejected |
| `checkpoint` | Optional identity of the saved model checkpoint |
| `metrics` | Optional `reader_acceptance` and `independent_accuracy`, each a fraction from 0 to 1 |
| `readers` | Optional list of reader records: `name`, `observation`, `difference`, and any additional raw evidence |
| `history` | Optional ordered list of recorded attempts with the two metric fields; missing values remain unmeasured |
| `events` | Optional chronological records with `time`, `stage`, and `message` |
| `training` | Current block progress, loss before/after, and accumulated training mass |
| `block_examples` | Per-example tag, kind, last loss, replay weight share, training mass, and loss reduction per mass |
| `outcomes` | Per-tag passed/gave-up result and the reason |
| `reference_image` | Current online reference path, displayed separately from generated output |

Null or absent measurements appear as **Not measured**. Reader observations do not require numeric differences. The reader detail panel exposes the complete record, preserving derived evidence, uncertainty, disagreements, and provenance supplied by the runner.

Keep snapshots below 2 MB and retain full long-term evidence separately. Histories use recorded-attempt order on the horizontal axis, with a fixed 0–100% vertical scale. The GUI does not infer successful training from agreement among readers.

## Verification

From the project directory, run `python -B -m unittest discover -s tests -v`. The suite checks state publication, stale and corrupt records, invalid-update preservation, image path containment, and a real Tk window rendering an image and reader feedback. Test fixtures live in temporary directories and do not appear in real experiment history.

## Workspace correction

This project was initially created under the old WARP by mistake. On Andrew's correction it was moved to `WARP2/projects/centering_image` and registered through WARP2's `Projects` and `Store` APIs. The old WARP registration was archived with a relocation note. WARP2 is the active home for all subsequent work.
