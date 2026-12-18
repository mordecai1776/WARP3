# `warp2/publish`

8 files of code (741 lines), 3 test files (507 lines). Made by `bench/code_map.py` from each file's own header.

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

### `warp2/publish/sent_builds.py` (116 lines)

WHAT WAS SENT TO GITHUB, BUILD BY BUILD. Each record sent of the one branch is named for the build the tree was at, and may carry several builds (every build finished since the send before). The builds a record carries are read out of the record itself: the entries it added to docs/BUILD_LOG.md - each one's number, title, who built it, and what it says it changed and proved. Records are read forward from the one the reader last stood at; the first time, only the newest record is read - what is sent from now on, not the history behind it. Nothing here asks GitHub anything: it reads this folder's own copy of what was sent.

- **Used by:** warp2/work/side/turn_judge.py (the judge of everything new: each build sent is a line for it); warp2/publish/tests/.
- **Uses:** warp2/publish/source_place.py (SourcePlace - the tree's git folder, BRANCH - the one branch sent); (stdlib) re, pathlib.
- **User intention:** "The judge should do the things sent to GitHub as well."

### `warp2/publish/source_place.py` (100 lines)

THE TREE ITSELF AS A PLACE TO SEND FROM. The WARP3 folder is a git folder connected by the person to their own repository (github.com/<them>/WARP3). This says whether it is connected, which branch it is on, what has changed and not been recorded, what has been recorded and not sent, whose address is on what would be sent, and does the two writes: record everything, send the one branch. Only the branch named BRANCH is ever sent, by name - never every branch, never a mirror: other refs in this folder hold things that must not leave the machine.

- **Used by:** warp2/publish/source_publisher.py, warp2/publish/tests/.
- **Uses:** warp2/publish/public_place.py (_git, last_line - one git command, never waiting on a person); (stdlib) subprocess, pathlib.
- **User intention:** "And does this update the same as the seed" - 03:15: "Do so".

### `warp2/publish/source_publisher.py` (142 lines)

ONE TURN OF SENDING THE SOURCE, the way the seed is sent. Everything that would go out - each file changed since the last record, and each file recorded since the last send - is read where it lies and checked for anything that could help someone into a machine (compromising.py) and for any of the owner's private words (state/publish/private_words.json: a list he keeps on this machine, never in the tree). The address this machine would sign a record with, and the address on every record not yet sent, must be one that names no private mailbox. Clean: what changed is recorded as one commit named for the build the tree is at, and the one branch is sent. Anything found: nothing is recorded, nothing is sent, and what was found, and where, is said - never the private word itself.

- **Used by:** warp2/work/side/publish_source.py (PublishSourceStep: its turn, and `behind`), warp2/publish/tests/.
- **Uses:** warp2/publish/source_place.py (SourcePlace, BRANCH, says_nothing), warp2/publish/compromising.py, warp2/record/kept_file.py (the private words); docs/BUILD_LOG.md (which build the tree is at).
- **User intention:** "WHY DID YOU NOT REDACT MY EMAIL". 03:14: "And does this update the same as the seed" - 03:15: "Do so".

## Tests

- `warp2/publish/tests/test_a_finished_build_not_yet_sent_puts_the_send_first.py` - The source send says it is behind when the build log holds a build newer than the last record sent, and not otherwise; a folder that is not connected, or not on the one branch, is never behind.
- `warp2/publish/tests/test_the_source_is_checked_and_sent_by_the_warp.py` - The warp sends its own source the way it sends the seed. A change in the tree is recorded under the build the tree is at and reaches the repository; a second turn has nothing new.
- `warp2/publish/tests/test_what_is_public_is_checked_and_sent_by_the_warp.py` - The warp publishes its own public side. The check names each thing that could help someone into a machine and passes plain text, names and paths.
