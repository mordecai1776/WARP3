# `warp2/publish`

5 files of code (383 lines), 1 test files (268 lines). Made by `bench/code_map.py` from each file's own header.

> The warp's public side, published by the warp.

## Code

### `warp2/publish/__init__.py` (18 lines)

What the warp gives to the outside, kept up to date by the warp itself: the public seed and the public side of the knowledge graph, checked for anything that could help someone into a machine, and sent to the public place. Nothing is sent that does not pass the check.

- **Used by:** warp2/work/side/publish.py, warp2/publish/tests/.
- **Uses:** warp2/publish/{compromising,public_seed,public_place,publisher}.py.
- **User intention:** "The entire point of this was to have the updating seed on that GitHub page." 02:13: "we need an automatic ... as long as it didn't have any compromising information that could actually mean something to owning my computer." (BUILD_LOG 1492.)

### `warp2/publish/compromising.py` (63 lines)

THE ONE CHECK BEFORE ANYTHING IS PUBLISHED: does this hold something that could help someone into a machine. Each kind is named, so a refusal says what was found and where. What it looks for: a private key, an access token of the services' known shapes, a password or key written out, a sign-in inside a web address, a home-network address, a bearer header, a wifi or remote-desktop detail. Who the maker is (a name, a path) is not one of them - he said so.

- **Used by:** warp2/publish/publisher.py, warp2/publish/tests/.
- **Uses:** (stdlib) re.
- **User intention:** "as long as it didn't have any compromising information that could actually mean something to owning my computer, I give two fucks what you send it." (BUILD_LOG 1492.)

### `warp2/publish/public_place.py` (83 lines)

THE FOLDER THAT IS THE PUBLIC PAGE. A git folder connected by the person to their own repository. It is the folder named by WARP3_PUBLIC_DIR, else warp_public beside the WARP3 folder. With no such folder, or one that is not connected, there is no public place and nothing is published. A send never asks for a password: if the machine is not signed in, the send fails and says so.

- **Used by:** warp2/publish/publisher.py, warp2/publish/tests/.
- **Uses:** git (through subprocess; the sign-in is the one the person made on this machine - none is asked for here); (stdlib) os, pathlib.
- **User intention:** "I just need to figure out how to connect the thing I'm working with to my said GitHub account." (BUILD_LOG 1492.)

### `warp2/publish/public_seed.py` (95 lines)

THE SEED AS IT IS GIVEN TO THE OUTSIDE. It is the warp's own seed - the same files, the same packer, the same signed card - with two things left behind: the maker's working conversations (docs/relay) and the maker's build log, which hold his chat words. A new build log, with one entry, takes the log's place, so the warp a stranger starts has its own. It is made from a scratch copy of the tree; the tree he works in is not touched.

- **Used by:** warp2/publish/publisher.py, warp2/publish/tests/.
- **Uses:** warp2/seed/grow.py (TreeFingerprint - which files a seed carries), warp2/seed/bloom.py (pack_thin_seed), warp2/seed/card.py (SeedCard - signed by this machine's own key, which never leaves it), warp2/util.py (now_iso); (stdlib) shutil, tempfile.
- **User intention:** "everything embarrassing left out ... personal thoughts about myself"; 01:49: "place it up there." (BUILD_LOG 1492.)

### `warp2/publish/publisher.py` (124 lines)

ONE TURN OF PUBLISHING. When the warp's seed has moved since the last publish, the public seed is made again; every chunk of the public feed not yet in the public place is copied in, with its signed note. Every file about to be sent for the first time is checked for anything that could help someone into a machine (compromising.py). Clean: it is sent. Anything found: what was added is taken back out, nothing is sent, and what was found, and where, is said. What was published is kept in state/publish/last.json. With no public place connected, nothing is done.

- **Used by:** warp2/work/side/publish.py (PublishStep), warp2/publish/tests/.
- **Uses:** warp2/publish/{public_seed,public_place,compromising}.py, warp2/seed/grow.py (SeedRecord - which seed the warp last grew), warp2/share/home.py (ShareHome - the public feed's folder), warp2/record/kept_file.py; (stdlib) shutil, zipfile.
- **User intention:** "This updates as we update the warp, correct?" 02:13: "we need an automatic." (BUILD_LOG 1492.)

## Tests

- `warp2/publish/tests/test_what_is_public_is_checked_and_sent_by_the_warp.py` - The warp publishes its own public side. The check names each thing that could help someone into a machine and passes plain text, names and paths.
