# `warp2`

7 files of code (4,224 lines), 0 test files (0 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/__init__.py` (15 lines)

The import root. It stays empty so that importing any part of WARP3 never drags in the whole of it — the first tree grew a package __init__ that imported six subsystems, and a broken one of them made every import fail.

- **Used by:** every module in the tree; the test suite.
- **Uses:** nothing. Deliberately empty of logic.
- **User intention:** Modular. The smallest coherent parts, and nothing loaded that was not asked for.

### `warp2/external.py` (98 lines)

provider-independent local tool surface for outside work and guidance.

- **Used by:** external MCP clients and python -m warp2.external.
- **Uses:** GraphReader, model Exchange, component request queue, official MCP SDK.
- **User intention:** larger models can enter Warp as workers or advisers through their hosts.

### `warp2/observer.py` (555 lines)

One page saying where everything stands: the ledger, the projects, the gate's own standing, the models, the tag network, what is half-done, and the last actions taken.

- **Used by:** a person, from a shell: python -m warp2.run window
- **Uses:** warp2/work/loop.py and, through it, every piece that can report on itself. Reads only — it never writes to the record.
- **User intention:** "we need to see what is working and what does not." A number nobody looks at is a number nobody has. This is the looking. IT IS READ-ONLY, AND THAT IS THE WHOLE POINT. An observer that can change what it observes is a second writer nobody accounted for; WARP's window was read-only for the same reason and it is the one thing about it worth keeping.

### `warp2/overview.py` (109 lines)

Self-updating, bounded bird's-eye views of the running Warp.

- **Used by:** warp2/ui/observer.py
- **Uses:** warp2/integrity/runtime_audit.py
- **User intention:** Not written down in this file yet; noted to ask Andrew (2026-09-18).

### `warp2/run.py` (3,210 lines)

The entry surface. One command per question a person actually asks, and every one of them says what it found in words rather than in a shape only this tree understands.

- **Used by:** a person, from a shell: python -m warp2.run go     [--passes N] [--state DIR] python -m warp2.run web    (the web lane; go --continuous starts it) python -m warp2.run sweep [--dry]  (slop out of the work and the KG) python -m warp2.run assemble_webs  (the connection KG, one builder turn) python -m warp2.run eat_old_webs   (the old webs into the new, warp stopped) python -m warp2.run eat_kg_into_tags (the whole KG into the three tag types, warp stopped) python -m warp2.run tag_types      (the tag types, their families and rules) python -m warp2.run stop   [why] python -m warp2.run clear python -m warp2.run doctor python -m warp2.run window   (one page saying where it stands) python -m warp2.run needs [ask <thing> <question>] python -m warp2.run question [ask|answer|drop ...] python -m warp2.run gate | models | terms | look <subject> python -m warp2.run why <thing>   (a file, or a subject) python -m warp2.run recipes | learned [model] | procedural [name] python -m warp2.run machine   (who is holding it) python -m warp2.run who       (who may work here) python -m warp2.run did       (what the record says happened) python -m warp2.run vault capture <folder> [name] | drift <name> python -m warp2.run harvest   (is there anything to learn from) python -m warp2.run agree     (do the judges agree) python -m warp2.run merge <contribution> [--yes] python -m warp2.run legacy [find <hash> | sync] python -m warp2.run causal [discover <data.json>] python -m warp2.run wheel [status | eval <id> <score>] python -m warp2.run train [plan <skill> | run <skill>] python -m warp2.run app       (open the one window) python -m warp2.run cockpit   (launch desktop GUI window) python -m warp2.run karma     (inspect tension & equilibrium) python -m warp2.run assist    (higher model bridge & escalated tasks) python -m warp2.run projects [open <name> <what for>] python -m warp2.run projects area <project> <area> <what for>
- **Uses:** warp2/work/loop.py and, through it, every other piece; warp2/improve/promote.py (proven improvements swapped in at start); warp2/work/card_beat.py (the card lane's beat and its stuck check); warp2/control/person_ended.py (a person ending the run takes down the watcher's "runner expected" mark); warp2/control/watcher_alive.py (the runner keeps the watcher up, and holds a reload while none beats); and warp2/integrity/deepen.py for `why`; warp2/work/web_lane.py (`web`, and the web lane `go --continuous` keeps beside it); warp2/sweep/ (`sweep`); warp2/webs/builder.py (`assemble_webs`); warp2/webs/eat_old.py (`eat_old_webs`); warp2/tags/convert.py (`eat_kg_into_tags`); warp2/tags/types.py (`tag_types`).
- **User intention:** ALL_STOP has to be reachable without thinking, and "what is wrong" has to be one command. A capability nobody can run is the same as one that does not exist — which is what WARP's never-produced deep verify receipt was.

### `warp2/settings.py` (44 lines)

The one way a setting is read: a user override from the environment, a default, and a floor appropriate to what the number MEANS.

- **Used by:** warp2/record/bounds.py, warp2/record/deadline.py, and every other module that has a number a user may set.
- **Uses:** stdlib os.
- **User intention:** Adaptive — "other than those set by the user" is the whole exception, so every number in the tree either derives from measurement or comes through here. Built after a real mistake: the byte-cap reader, which floors at 256 because a 4-byte journal cap is meaningless, was reused for a count of seconds and silently turned a 30-second floor into 256. A floor belongs to the KIND of number, so the kind is now an argument.

### `warp2/util.py` (193 lines)

The four primitives everything else agrees on: what time it is, what the canonical text of a value is, what its digest is, and how bytes reach disk without a torn write. One home each.

- **Used by:** warp2/record/chain.py, warp2/record/bounds.py, and every other module that needs a timestamp, a canonical form, a digest, or a write that cannot leave a half-file behind.
- **Uses:** stdlib only (datetime, hashlib, json, os, pathlib, tempfile).
- **User intention:** Clean — one owner per thing. WARP grew five timestamp helpers and four canonical-form helpers that disagreed at the edges; a digest that depends on WHICH canonicaliser ran is not a digest. Stdlib only, because the floor the record stands on must not be able to fail on an import.

## Tests

