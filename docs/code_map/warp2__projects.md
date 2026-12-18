# `warp2/projects`

8 files of code (1,105 lines), 5 test files (509 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/projects/__init__.py` (32 lines)

The half of a project that faces the machine. warp2/store/projects.py says what a project IS — a name, a home, and areas with intentions. This package says what happens to one: which folders the store has never heard of, what its runs did, and where the things those runs made are kept.

- **Used by:** warp2/work/loop.py, warp2/run.py.
- **Uses:** nothing. A package marker holds no logic on purpose.
- **User intention:** "All projects should be wired into the warp to where all actions made with them or on them are placed into the kg it should also have there versions and history and all of that needs to be connected to the rest of the kg with the tag system and should be able to worked on by the warp." And: "all projects should be wired in like this" — the mechanism is general, never a bridge written for one project.

### `warp2/projects/acting.py` (69 lines)

The project-side door to the one pathway. Projects act through this handle so their stages are recorded, guarded, and audited without the project importing the work loop.

- **Used by:** projects/centering_image/experiment.py (warp_hand), other projects, warp2/projects/tests/test_acting.py.
- **Uses:** warp2/record/pathway.py (Pathway), warp2/projects/runs.py (Runs).
- **User intention:** "All actions made with them or on them are placed into the kg it should also have there versions and history." "nothing runs outside the one guarded pathway... a project's actions through the pathway, and backfill of what is already on disk."

### `warp2/projects/adopt.py` (203 lines)

A folder under `projects/` that the store has never heard of is registered from what is already written in it. Nothing is invented: the name, the purpose and the areas are read off the card, and a folder with no card becomes a project with no areas rather than a project with guessed ones.

- **Used by:** warp2/work/loop.py, on the pass that re-reads the tree.
- **Uses:** warp2/store/projects.py (the one owner of what a project is), warp2/projects/card.py (reads the face before the store rewrites it); stdlib pathlib.
- **User intention:** "All projects should be wired into the warp" — and "all projects should be wired in like this", so the mechanism is general. THE MEASURED REASON: CENTERING_IMAGE was placed in the tree on 2026-09-06 and by 2026-09-07 had five built areas, four runs and 426 MB of state, and the store held ZERO facts about it. Registering by hand is a step somebody has to remember, and this is the second time it was not remembered.

### `warp2/projects/capabilities.py` (169 lines)

Dynamic registry of what this machine can and cannot do, derived from its registered projects and verified areas.

- **Used by:** warp2/ask/talk.py, warp2/ask/window.py.
- **Uses:** warp2/store/projects.py, warp2/store/store.py; stdlib re.
- **User intention:** "We need to have a evolveing system of what it can and cant do. Through that project system... and if it cant do something that needs to become a project." Principles: Clean — grounded in verifiable facts about projects and areas. Adaptive — as new projects are adopted and areas pass verification, the capability map expands automatically.

### `warp2/projects/card.py` (92 lines)

The reader of `_project.md`. It reads exactly the shape that warp2/store/projects.py::write_card writes — the title, the bolded fields, and the area table — so a card a person wrote by hand can be turned into the facts the card claims to be written from.

- **Used by:** warp2/projects/adopt.py, which reads a folder's card before the store overwrites it.
- **Uses:** stdlib re.
- **User intention:** The card is the readable face and the store is the truth. That rule only holds in one direction today: the store can write a card, and nothing can read one back. So a hand-written card is a claim the machine cannot check — which is exactly what CENTERING_IMAGE's card was on 2026-09-07, ending with "this card is written from the store every time it changes" under a store that had never heard of it.

### `warp2/projects/ingest.py` (261 lines)

Reads what a project publishes about its own runs and states it. A project writes a small JSON snapshot per run — that is the only thing it has to do to be visible — and this turns each snapshot into facts, skipping any snapshot whose bytes it has already read.

- **Used by:** warp2/work/loop.py, on the pass that re-reads the tree.
- **Uses:** warp2/projects/runs.py (states what a run did), warp2/store/projects.py (a project's home and its subject), warp2/util.py (sha256_hex); stdlib json, pathlib.
- **User intention:** "All actions made with them or on them are placed into the kg." Asked how, he chose BOTH: new actions go through the pathway, AND what is already on disk is backfilled — because the four runs sitting in `state/centering_image/` on the day he asked included one that had read `running` for thirteen hours and one that had died on WinError 5, and neither would ever have entered the record any other way.

### `warp2/projects/retired.py` (98 lines)

Reads every archive/*/RETIRED.json and retires the areas whose artifacts it names, so the loop does not build again what a person took out. Open work about those artifacts is set down with the same reason.

- **Used by:** warp2/work/loop.py (the index pass, after adoption), warp2/projects/tests/test_retired_areas.py.
- **Uses:** warp2/store/projects.py (Projects.areas, retire_area), warp2/work/queue.py (open_items, finish), warp2/settings.py; (stdlib) json, pathlib.
- **User intention:** "rip all the eye parts out except for the project". Parts moved to the archive must stay out; the loop's build lane must not bring them back. And 2026-09-18: "when fixing loose ends, build the prevention into the system so they cannot recur."

### `warp2/projects/runs.py` (181 lines)

What a project's run WAS, as facts. A run is a subject the project contains; its standing is attributes, so the store's ordinary time handling gives the run its history without a second mechanism; and the large things it made are named by path and content digest rather than copied into the record.

- **Used by:** warp2/projects/ingest.py (states what a run did), warp2/run.py (`projects`, which shows it back).
- **Uses:** warp2/store/store.py (the one door — a run is facts like everything else). Deliberately NOT warp2/store/index.py: see MADE_DIGEST below for why a run's artifacts are not addressed by the indexer's attribute.
- **User intention:** "All actions made with them or on them are placed into the kg it should also have there versions and history." And, asked where a run's evidence should live, he chose SPLIT BY KIND: the small things — measurements, status, parameters, the identity of a checkpoint — into the record; images and weights stay where they are and are referred to by hash. So this file states claims, never payloads.

## Tests

- `warp2/projects/tests/__init__.py` - Package marker for the tests of the half of a project that faces the machine.
- `warp2/projects/tests/test_acting.py` - Tests for ProjectHand: proves that a project acts through the single pathway with automatic project/run attribution, and records standing durable facts into the store.
- `warp2/projects/tests/test_adopting_a_project.py` - Adoption held to what it promises: a folder holding work becomes a project without anybody registering it, what its card already said survives the registration, residue is left alone, and running it twice changes nothing.
- `warp2/projects/tests/test_retired_areas.py` - An area whose artifact was moved to archive/ with a RETIRED.json is retired, open work about it is set down, and the build detector no longer raises it — so the loop does not build again what a person took out.
- `warp2/projects/tests/test_what_a_run_did.py` - A project's runs held to four things: only what moved is stated, the run keeps its history when it moves, what a run made is named by where it is and what it hashes to rather than copied, and a snapshot that will not parse is reported instead of swallowed.
