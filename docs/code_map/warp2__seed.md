# `warp2/seed`

9 files of code (2,229 lines), 6 test files (762 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `warp2/seed/__init__.py` (35 lines)

Package entry for the Warp Seed: thin seed packaging, cryptographic manifest verification, hardware profiling, Light-Warp vs Nexus fitting, and hardware reality temperature recording.

- **Used by:** warp2/run.py, warp2/seed/bloom.py, warp2/seed/tests/test_seed_bloom.py.
- **Uses:** warp2/seed/bloom.py.
- **User intention:** "The warp seed: a package that spins up the warp on any computer... On boot the seed unpacks and fits itself to the machine it's on. Hardware check first — CPU, GPU, RAM, disk, OS — then the warp configures itself to that hardware... The phone is the lightest warp; the home computer is its Nexus."

### `warp2/seed/bloom.py` (672 lines)

Builds, verifies, unpacks, and blooms the Warp Seed (`warp_seed.zip`). On boot, `probe_hardware` inspects CPU cores, RAM, free disk, OS, and GPU VRAM; `fit_hardware` maps the iron to one of three execution tiers: - `nexus` (home computer / heavy hub: full KG, multi-party judges, full Eye) - `light` (phone / light warp: ~34-67 MB Light Eye core with Prime Space, adapters, actions, and 1-3 on-demand PopPairs + local micro-training) - `relay_failsafe` (ultra-constrained iron: communication relay to Nexus with offline failsafe spool) `record_bloom` writes the hardware profile, adaptation plan, and reality temperature into `state/seed/bloom.json` and the Knowledge Graph.

- **Used by:** warp2/seed/__init__.py, warp2/run.py (the `seed` command), warp2/seed/tests/test_seed_bloom.py.
- **Uses:** warp2/store/store.py (Store, store_home), warp2/work/memory_gate.py (free_physical_bytes), warp2/util.py (atomic_write_bytes, ensure_dir, now_iso, sha256_hex), behemoth_eye/eye/held_small/door.py (read_home - the Eye read from its book).
- **User intention:** "The seed is a zip in the Drive. It blooms. On boot the seed unpacks and fits itself to the machine it's on. Hardware check first — CPU, GPU, RAM, disk, OS — then the warp configures itself to that hardware... The hardware space becomes reality data... Signed seeds, verified provenance, quarantine on boot... The phone is the lightest warp; the home computer is its Nexus." 2026-11-10 00:37, on his own phone ("It's an S21 Ultra", 12-16 GB): a phone is a golem however strong it is.

### `warp2/seed/card.py` (116 lines)

THE SEED'S CARD (seed_card.json, beside seed_manifest.json in the zip): maker   - the machine that grew it: its name, its public key and the key's fingerprint (never the private half, which stays in the maker's state); share   - the share folder the maker writes its public side to, so a warp that builds on it knows where to look; line    - the family line: every warp this one came from, oldest first (read from the maker's own start record); parts   - the core and every part, with what each needs; manifest_sha256 - the hash of the file list, so the card covers every file in the seed; sig     - the maker's signature over all of the above. A card checks out only when its signature is the maker key's over the card as it is, and its manifest hash is the seed's. A seed with no card (one grown before this) still starts, as a seed from no one.

- **Used by:** warp2/seed/grow.py (every seed grown gets its card), warp2/seed/start.py (a start reads and checks the card), warp2/seed/tests/test_three_ways_to_start_from_a_seed.py.
- **Uses:** warp2/seed/parts.py (Parts), warp2/share/home.py (ShareHome), warp2/share/trust.py (MachineKey, fingerprint); cryptography (Ed25519); stdlib json, zipfile.
- **User intention:** "And does it have a single connection to where it came from?"; 01:40: "an adaptive system that can accommodate a person just wanting to start their own, a person wanting to build off of something else, or a person wanting to build something different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)

### `warp2/seed/carried.py` (448 lines)

THE SEED CARRIES THE WHOLE EYE AND THE WHOLE PUBLIC KG (BUILD_LOG 2243). Beside warp_seed.zip, in the seed folder (APEX/WARP3_SEED): eye/        every file of state/models/eye, nothing left out - the pairs and their small forms, the tensor books, the concept web, the hierarchy, all of it. public_kg/  this machine's whole public feed (share/feeds/<machine>/): every signed chunk, its note, its key. carried.json  each file's size and sha256, signed by the maker's key (the same key the seed's card names). A file is copied again only when its size or change time moved since the last carry, and its sha256 is taken from the very bytes copied. A file that moved while it was copied is copied again.

- **Used by:** warp2/seed/grow.py (SeedGrower.turn - every turn, grown or not), warp2/seed/start.py (Start.run - planted into a new warp), warp2/seed/publish.py (SeedNotes - what the seed carries), warp2/seed/tests/test_the_seed_carries_the_whole_eye_and_public_kg.py.
- **Uses:** warp2/share/home.py (ShareHome - this machine's feed and name), warp2/share/trust.py (MachineKey, Peers, TRUSTED, fingerprint), warp2/record/kept_file.py (read_kept, write_kept), warp2/record/swallowed.py (noted); cryptography (Ed25519); (stdlib) hashlib, json, os, sqlite3, time, pathlib.
- **User intention:** "It should have the current eye and the public kg"; "I have never said to limit the eye nor not the kg on the public side." Earlier (2026-11-03 22:17): "the seed should get all the public".

### `warp2/seed/grow.py` (313 lines)

The warp grows its own seed. Each turn it fingerprints the code tree (every source and config file's path, size and change time — no file is read for this), and when the fingerprint differs from the one the last seed was grown from, or there is no seed, it packs the WHOLE tree's code into state/seed/warp_seed.zip through bloom.pack_thin_seed (so the zip verifies and blooms exactly as before), exports the Light Eye slice beside it, writes state/seed/last.json, and tells the KG what seed exists (seed:warp_seed has manifest). An unchanged tree grows nothing. BUILD_LOG 1467: each seed also gets its signed card (warp2/seed/card.py: maker, share folder, family line, parts), and START_FROM_SEED.bat is put beside it, so a person can start their own, build on it, or build something different (warp2/seed/start.py). last.json says the maker's fingerprint, to read out to whoever builds on it.

- **Used by:** warp2/work/side/seed.py (SeedStep — the warp's own turn), warp2/seed/tests/test_the_warp_grows_its_own_seed.py.
- **Uses:** warp2/seed/bloom.py (pack_thin_seed — the signed zip and its manifest; export_light_eye_slice — the Light Eye), warp2/util.py (sha256_hex, atomic_write_bytes, ensure_dir, now_iso), warp2/record/swallowed.py (noted), warp2/seed/card.py (SeedCard), behemoth_eye/eye/held_small/door.py (has_home - the Eye held in its book), warp2/seed/publish.py (SeedPublisher - WARP3's own seed folder, APEX/WARP3_SEED).
- **User intention:** "It should have the current eye and the public kg"; "I have never said to limit the eye nor not the kg on the public side." "The warp seed: a package that spins up the warp on any computer ... The seed is a zip in the Drive." Andrew, 2026-11-02: "we need to get it building the warp seed" — the warp itself, as one of its own side steps.

### `warp2/seed/parts.py` (128 lines)

A SEED IS A CORE AND ITS PARTS. The core is everything that is not under projects/ (warp2/, design/, docs/, the root files). Each folder under projects/ is a part. What a part needs is read from its code, not written down by hand: every `import projects.<part>` / `from projects.<part> ...` in a file makes the file's own part need that part, and so does a bare import of a package or module only that part has (in the part or its src/ folder, which the test run puts on the path). The core's needs come along always, because the core cannot run without them. Choosing parts takes the core, the chosen parts, and everything they need, all the way down (`Parts.closed`).

- **Used by:** warp2/seed/card.py (the parts a seed carries), warp2/seed/ways.py (which parts a "build something different" start takes), warp2/seed/tests/test_three_ways_to_start_from_a_seed.py.
- **Uses:** stdlib ast, pathlib.
- **User intention:** "We need an adaptive system that can accommodate a person just wanting to start their own, a person wanting to build off of something else, or a person wanting to build something different. Think about the basic principles. Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)

### `warp2/seed/publish.py` (159 lines)

WARP3's own seed folder, kept up to date. The seed the warp grows lives in state/seed/ (warp_seed.zip, START_FROM_SEED.bat, light_eye.pt, last.json). This puts a copy of those beside the warp, in APEX/WARP3_SEED (or the folder named by WARP3_SEED_DIR), with a SEED_NOTES.txt written from the seed's own record, so a person can take the folder to another machine. The copy is made whenever the folder's seed is not the one in state/seed (its manifest differs, or a file is missing) - after every grown seed, and on the first turn after this was put in. Each file is written under a temporary name and then put in place, so the folder never holds half a zip. The old APEX/WARP_SEED (WARP2's, 2026-11-09) is left as it is: history. BUILD_LOG 2243: the notes also say what the seed carries beside the zip (the whole Eye, the whole public KG; warp2/seed/carried.py), and are kept true every turn.

- **Used by:** warp2/seed/grow.py (SeedGrower.turn - after every turn, grown or not), warp2/seed/tests/test_warp3_has_its_own_seed_folder.py.
- **Uses:** warp2/util.py (atomic_write_bytes, ensure_dir), warp2/record/kept_file.py (read_kept); (stdlib) os, pathlib, shutil.
- **User intention:** "Ok the warp 3 needs its own warp seed get that in there and updating."

### `warp2/seed/start.py` (254 lines)

A WARP STARTED FROM A SEED, ONE OF THREE WAYS (ways.py), in order: 1. check  - every file against the seed's manifest; the card's signature against its maker's key and this seed. A seed that fails is not unpacked at all. 2. choose - the parts the way takes (the core and what it needs come always). 3. unpack - only those parts' files, only inside the folder chosen. 4. fit    - the machine sized up and the plan recorded, as every bloom does (bloom.py: probe, fit, record, spawn). 5. tie    - what the way ties (only "build on" ties anything). 5b. plant - the whole Eye and the whole public KG carried beside the zip, each file checked against the maker's signature, put in the new warp (warp2/seed/carried.py, BUILD_LOG 2243). 6. record - state/seed/start.json: the way, the name given, where it came from, the family line, the parts taken. The warp's own seeds carry this line on (card.line_of).

- **Used by:** START_FROM_SEED.bat (beside the seed; this runs from inside the zip before anything is unpacked), warp2/seed/tests/ test_three_ways_to_start_from_a_seed.py.
- **Uses:** warp2/seed/{card,parts,ways,bloom}.py, warp2/util.py (sha256_hex, now_iso), warp2/record/kept_file.py; stdlib argparse, json, zipfile, pathlib.
- **User intention:** "an adaptive system that can accommodate a person just wanting to start their own, a person wanting to build off of something else, or a person wanting to build something different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)

### `warp2/seed/ways.py` (104 lines)

THREE WAYS TO START FROM ONE SEED. Each way says which parts it takes and what it ties, and nothing else: own        - "start your own": every part; a new warp with its own key and no tie to the maker. Where it came from is kept as history only. build_on   - "build off of something else": every part; the maker is trusted from the first run, pinned to the key on the seed's card - but only when the person typed the maker's fingerprint and it matched; the share folder is the maker's, so the maker's public side comes in; this warp's own key is put in the share folder, where it waits for the maker to approve it back. One tie, both ends agreed. different  - "build something different": the core, the parts chosen, and whatever they need; its own key, no live tie; the family line is kept, so where it branched from is known.

- **Used by:** warp2/seed/start.py (the way a person chose), warp2/seed/tests/test_three_ways_to_start_from_a_seed.py.
- **Uses:** warp2/seed/parts.py (Parts), warp2/share/home.py (ShareHome, ShareWhere), warp2/share/trust.py (MachineKey, Peers, TRUSTED, fingerprint).
- **User intention:** "an adaptive system that can accommodate a person just wanting to start their own, a person wanting to build off of something else, or a person wanting to build something different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)

## Tests

- `warp2/seed/tests/test_a_phone_is_a_golem_however_strong.py` - A phone is fitted as a light warp however strong it is: the same hardware that makes a home computer a nexus (16 GB, 8 cores, 100 GB free) makes a phone a light warp, with the full graph and the model panel left to its nexus.
- `warp2/seed/tests/test_seed_bloom.py` - Verifies the Warp Seed (`muse-70` & `muse-85`): hardware profiling, tier fitting across `nexus` (home computer), `light` (phone-scale light warp), and `relay_failsafe`, thin seed zip packaging with sha256 manifest, tamper quarantine on boot, and hardware temperature recording in the KG.
- `warp2/seed/tests/test_the_seed_carries_the_whole_eye_and_public_kg.py` - BUILD_LOG 2243.
- `warp2/seed/tests/test_the_warp_grows_its_own_seed.py` - The warp grows its own seed (BUILD_LOG 1073): the tree is listed without state or scratch; a seed is grown when there is none, grown again only when the tree moved, and the KG is told; the step says it in the thread when it grew one and keeps quiet otherwise.
- `warp2/seed/tests/test_three_ways_to_start_from_a_seed.py` - A grown seed carries its maker's signed card; a start checks it and takes one of three ways: your own (no tie), building on the maker (one tie, only on the maker's fingerprint), or something different (the parts chosen and what they need).
- `warp2/seed/tests/test_warp3_has_its_own_seed_folder.py` - WARP3's grown seed is copied into its own seed folder beside the warp (APEX/WARP3_SEED) with notes written from the seed's record; it is copied again only when that folder's seed is not the grown one, and a missing file is put back.
