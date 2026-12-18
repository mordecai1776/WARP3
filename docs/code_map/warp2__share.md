# `warp2/share`

6 files of code (919 lines), 7 test files (545 lines). Made by `bench/code_map.py` from each file's own header.

> The public side, shared between machines.

## Code

### `warp2/share/__init__.py` (30 lines)

The public side shared between machines (BUILD_LOG 1155). Each machine writes its public facts, in the order they were written, into its own feed in the share folder; each machine reads every other machine's feed from where it got to and takes in what it lacks. The fact lane only grows, and a fact's key is the hash of what it says, so machines that take each other's facts end with the same public graph. Zero trust (BUILD_LOG 1156): every chunk is signed by its machine's own key, and only machines trusted by their key's fingerprint are read.

- **Used by:** warp2/work/side/share.py (ShareStep), warp2/share/tests/.
- **Uses:** warp2/share/{home,sides_view,feed,trust}.py.
- **User intention:** "the seed should get all the public and all of the ones connected should have the same updating public kg ... Those parts should always be trying to improve those shared parts together. So there needs to a lot of communication."

### `warp2/share/feed.py` (420 lines)

The public feed (BUILD_LOG 1155). FeedWriter: this machine's lane, read from where the last turn stopped, every public fact written (its full value, not the evidence preview, so the same fact has the same key everywhere) and every ending of a public fact, into one new numbered chunk (gzip JSON lines) in this machine's feed, with head.json saying how many chunks and how far. Facts and endings that came in from another machine are not written back out (CameIn keeps their keys; an ending taken in says so in its reason). FeedReader: every other machine's feed, its chunks after the last one read, taken in through the store's one door: a fact this machine has never had is stated (marked as come in from that machine); a fact it has — live or ended — is left (ended anywhere is ended everywhere); an ending of a fact live here ends it here.

- **Used by:** warp2/work/side/share.py (ShareStep), warp2/share/tests/.
- **Uses:** warp2/share/home.py (ShareHome), warp2/share/sides_view.py (ShareSides), warp2/share/trust.py (MachineKey, Peers, Origins, signed_by — zero trust), warp2/store/store.py (the lane after a point: _facts_after; the one door: assert_fact, invalidate; payload; _stood; its view's has_key - BUILD_LOG 1655c), warp2/store/schema.py (fact_key), warp2/share/held.py (HeldBack: facts held back for a lost evidence blob); stdlib gzip, json, sqlite3, time.
- **User intention:** "We also need to have it work in a zero trust way." "all of the ones connected should have the same updating public kg ... Those parts should always be trying to improve those shared parts together. So there needs to a lot of communication."

### `warp2/share/held.py` (67 lines)

The public facts the feed held back because their evidence blob was gone (BUILD_LOG 1197, 1200). Each is named on file — its lane seq, its key, the missing evidence digest, and the row itself — in state/share/held_back.jsonl, which is only ever added to: a "held" line when a fact is held back, a "sent" line when it is later sent. A held fact is tried again every turn; when its blob is back it is sent whole, so "held back" means "not this turn", not "gone".

- **Used by:** warp2/share/feed.py (FeedWriter), warp2/share/tests/.
- **Uses:** warp2/share/home.py (ShareHome: the state folder); stdlib json.
- **User intention:** "all of the ones connected should have the same updating public kg". Keep-everything ruling: nothing held back is dropped from the record.

### `warp2/share/home.py` (108 lines)

Where the shared public side lives and who this machine is in it. The share folder is WARP3_SHARE_DIR; else the folder chosen when this warp started from a seed by building on its maker (state/share/where.json, ShareWhere - BUILD_LOG 1467); else beside the WARP3 folder (APEX/WARP3_SHARE). In it each machine has its own feed, feeds/<machine>/, with numbered chunk files and head.json. How far this machine has written its own feed, and read each other machine's, is kept in state/share/marks.json — this machine's own business. The machine's name is the one its bloom recorded (state/seed/bloom.json), else a short hash of the host's name.

- **Used by:** warp2/share/feed.py, warp2/work/side/share.py, warp2/share/tests/, warp2/seed/{card,ways}.py.
- **Uses:** warp2/util.py (atomic_write_bytes), warp2/record/kept_file.py; stdlib hashlib, json, os, pathlib, platform.
- **User intention:** "all of the ones connected should have the same updating public kg ... So there needs to a lot of communication." (BUILD_LOG 1155.)

### `warp2/share/sides_view.py` (47 lines)

Which facts are public, asked millions of times without asking the store millions of times. The things whose side was said (the "side" attribute) are read once; every other thing's side is its kind's (sides.py side_by_kind, the rule Andrew chose 2026-11-03). A fact is public only when both its ends are — the same rule Sides.sees_fact keeps.

- **Used by:** warp2/share/feed.py (FeedWriter — only the public leaves).
- **Uses:** warp2/graph_play/sides.py (side_by_kind, PUBLIC, SIDE).
- **User intention:** "The kg should have been separated out into public and private parts and the seed should get all the public". (BUILD_LOG 1155.)

### `warp2/share/trust.py` (247 lines)

Zero trust for the share (BUILD_LOG 1156). Nothing is trusted for being on the home network or in the share folder; every chunk proves who wrote it and that it is whole before one line of it is taken in. MachineKey: this machine's own signing key (Ed25519), made once, kept in its own state and never copied — not into the share folder, not into the seed. Its public half goes in its feed (key.pub) so others can check it. Peers: the machines this one trusts, each pinned to the key Andrew approved by its fingerprint. A new feed waits until he does; a key that changes, a chain that forks, or a revoke stops a feed. Manifest: one small signed note per chunk — whose, which number, the chunk before's hash, this chunk's hash, how many lines — so a chunk that is swapped, cut short, re-ordered or rolled back is caught.

- **Used by:** warp2/share/feed.py (FeedWriter signs, FeedReader checks), warp2/work/side/share.py (tells who is waiting), warp2/share/tests/.
- **Uses:** warp2/share/home.py (ShareHome), warp2/util.py (atomic_write_bytes); the store's view (has_key - a key asked by index, BUILD_LOG 1655c); cryptography (Ed25519); stdlib hashlib, json, sqlite3.
- **User intention:** "We also need to have it work in a zero trust way." And 23:23: "get the most safe and efficient sharing we can have."

## Tests

- `warp2/share/tests/__init__.py` - The tests of the shared public side (BUILD_LOG 1155).
- `warp2/share/tests/test_a_held_back_fact_is_named_and_sent_when_its_evidence_returns.py` - BUILD_LOG 1197 let the feed go past a public fact whose evidence blob was gone, but only counted it: the mark moved on, so the fact was never tried again and nothing named which fact it was.
- `warp2/share/tests/test_a_lost_evidence_does_not_stop_the_feed.py` - On 2026-11-04 21:46 UTC share_public_kg stopped with KeyError: one public fact's evidence blob was no longer stored.
- `warp2/share/tests/test_reaching_the_mark_does_not_eat_the_turn.py` - The feed's seconds are for reading: a lane that takes longer to reach the first entry after the mark than the whole turn has (as the live lane's held-small segment did - 33.5 s against 30 s) still has its facts read and written for the turn's seconds from that first entry, and how long the reaching took is said.
- `warp2/share/tests/test_the_share_step_writes_and_reads.py` - The runner's share turn (BUILD_LOG 1155): with no other machine it writes this machine's public facts to its feed in the share folder the setting names, says so in the thread, and a second turn writes nothing again; being the first machine there, it is its family's personal nexus (BUILD_LOG 1159).
- `warp2/share/tests/test_the_share_trusts_nothing_unproven.py` - Zero trust in the share (BUILD_LOG 1156): a machine nobody trusted is not read; a wrong fingerprint does not trust it; a chunk changed after it was signed is put aside and its machine stopped; a chunk that does not follow the last one (a fork) stops it; a key that changes stops it; a peer can neither make a thing kept private here public nor end a fact this machine said itself; and one machine's facts are undone in one go.
- `warp2/share/tests/test_two_machines_share_one_public_graph.py` - Two machines, one share folder (BUILD_LOG 1155): only public facts leave (a link from a public thing to a private file stays home); a fact taken in is the same fact, with a number for a value too; an ending travels; what came in is never sent back out; reading again takes nothing twice; and each machine's own public facts reach the other, so both end with the same public graph.
