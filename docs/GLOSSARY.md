# The system's own words

**Path:** `WARP3/docs/GLOSSARY.md`
**Used by:** a first reader; `docs/ARCHITECTURE.md`, `README.md`.
**Uses:** nothing.
**Description:** WARP3 was built by one person in plain words of his own, and the code keeps those words. This page
puts each beside the nearest usual term, so an engineer can map it onto what they already know. "Nearest" is
meant: where the thing here differs from the usual one, the last column says how. Written by hand on 2026-12-03.
**User intention (Andrew, 2026-12-03 01:48):** "build everything that can give any clarity to what we are doing".

## Running it

| Here | Nearest usual term | Where | How it differs |
|---|---|---|---|
| the warp | the orchestrator, the whole system | `warp2/` | It also builds, tests and repairs its own code. |
| watcher | supervisor process | `warp2/control/watcher.py` | |
| runner | main worker process | `warp2/run.py` | Will not start on a tree that fails the start check. |
| model house | local model server | `warp2/house/` | Loads and lets go of models by free memory. |
| the window | desktop GUI | `warp2/app/` | |
| pass | one iteration of the main loop | `warp2/work/loop.py` | |
| unit | work item, ticket | `warp2/work/` | Derived from the graph, not typed by a person. |
| the gate | acceptance check, CI gate | `warp2/gate/` | Checks the artifact against a stated intention, not only tests. |
| intention | requirement, spec line | every file header; `user_intention` facts | Always the owner's own words, never retired. |
| side step | maintenance or practice job | `warp2/work/side/`, `docs/SIDE_STEPS.md` | Chosen by how long each has waited, in its own usual waits. |
| odd job | opportunistic background job | `warp2/room/odd_jobs.py` | A child process started only when memory is free. |
| the room | memory budget, resource manager | `warp2/room/` | No size is typed; every piece of work is sized to what is free now. |
| turn, turn clock | time slice, time budget | `projects/behemoth_eye/eye/turn_clock.py` | |
| reload / restart | hot reload / full restart | `docs/RELOAD_RULE.md` | A reload is taken only at the end of a pass. |
| command lane | file-based remote command queue | `state/control/commands/` | One JSON file in, one text file out. |
| fault scan | custom linter | `warp2/builders/faults.py` | Blocks the runner's start on a new fault. |
| builders | the AI coding sessions that change the code | `warp2/builders/` | Each is scored from the record of what its changes did. |
| build log | changelog | `docs/BUILD_LOG.md` | One numbered entry per change, with what was measured. |

## The knowledge graph

| Here | Nearest usual term | Where | How it differs |
|---|---|---|---|
| the store, the KG | knowledge graph on an event-sourced store | `warp2/store/` | |
| fact | triple: subject, relation, object - or subject, attribute, value | `warp2/store/store.py` | Carries who said it and how it is known. |
| the lane | append-only log, journal | `state/store/` | Nothing is edited; a change ends one fact and states another. |
| the view | projection, materialised view | `view.sqlite3` | Thrown away and rebuilt from the lane at will. |
| grade, grounding | provenance level, epistemic status | `warp2/tags/grounding.py` | Stated by the owner, proven, checked, judged, said by one model, not known. Used in place of a confidence number. |
| tags | labels, the graph's vocabulary | `warp2/tags/` | |
| webs | learned edges, association graph | `warp2/webs/` | Formed and weighted by use. |
| notes in layers | hierarchical summaries | `warp2/store/own_notes.py`, `combine.py` | Each note says what a source says, proves, does not prove and tells. |
| judging | multi-model review with scored judges | `warp2/sweep/`, `warp2/integrity/` | Each judge is scored later against what turned out true. |
| slop | low-quality generated content | `warp2/sweep/` | |
| retiring | garbage collection of facts | `warp2/store/retiring.py` | Only for gathered data that tells nothing new; never an intention. |

## Kept small

| Here | Nearest usual term | Where | How it differs |
|---|---|---|---|
| dehydrated | losslessly compressed, round-trip verified | `warp2/tags/dehydrated/` | The small form replaces the big one only after it has been read back and compared. |
| ways | codecs | `warp2/corpus/` | One registry for every kind of file. |
| mines | background search for a smaller exact encoding | `warp2/mines/` | Runs for good; keeps what pays. |
| pieces book | shared dictionary of mined pieces; a file is a walk over them | `warp2/pieces_book/` | |
| equation book | a file's bytes as one integer, kept as the expression that makes it | `warp2/equation_book/` | Research, not the main path. |
| number book | shortest known expression for an integer | `warp2/numbers/` | Research. |
| the vault | cold archive | `warp2/vault/` | Holds the earlier systems whole; read only. |

## Models and learning

| Here | Nearest usual term | Where | How it differs |
|---|---|---|---|
| the Eye | the system's own model | `projects/behemoth_eye/` | Treats every input as an image in some number of dimensions. |
| concept pair | two small networks answering is / is-not for one concept | `projects/behemoth_eye/eye/` | New pairs are grown from what the known ones get wrong. |
| master pair | the network that reads what all pairs found | same | |
| action side | policy networks mirroring the concept side | same | |
| the make cycle | generate, review by every model, learn from the result | `warp2/make/` | |
| skills given and held | prompt scaffolding with ablation | `warp2/given/` | A skill's text is held back more as evidence shows a model does without it. |
| worst first | priority scheduling of training | `warp2/train/worst_first.py` | |
| wise men | models training off each other's answers | `warp2/wise_men/` | |
| master sets | permanent, growing training sets | `projects/master/` | Never replaced, only added to. |

## Sharing

| Here | Nearest usual term | Where | How it differs |
|---|---|---|---|
| the seed | installer and verifier for a fresh machine | `warp2/seed/` | Checks a signed manifest and fits the system to the hardware. |
| golem | the agent on a phone or other small device | `warp2/golem/` | |
| nexus | levels of control between machines | `warp2/nexus/` | Early. |
