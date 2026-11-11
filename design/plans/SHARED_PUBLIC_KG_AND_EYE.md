# The shared public KG and Eye, and the Eye one part at a time — plan (2026-11-03)

Andrew, 2026-11-03 22:17: "The kg should have been separated out into public and private parts and the seed should
get all the public and all of the ones connected should have the same updating public kg and the same goes for the
eye. Those parts should always be trying to improve those shared parts together. So there needs to a lot of
communication." And: "Also the eye should be using all of its parts one at a time to keep down on memory."
Asked, answered the same night: the existing facts are sorted by kind (world knowledge, proofs, skills, research,
concepts, webs public; anything from his life — his chats, his pictures, his files, people, the household, his design
words — private). Eye parts learned from his pictures are shared; the pictures stay on this PC.
Earlier (2026-10-28 19:45): "We also need to have a public and private side of the kg for when we start to add
others." Built then as warp2/graph_play/sides.py (BUILD_LOG 894): every thing private to Andrew unless it says public.

## What is there now (measured 2026-11-03)
- 6.9M facts. By subject kind: webtag 4.34M, phrase 1.41M, point 644k, tag 446k, eye 205k, block 123k, paths 97k,
  work 54k, web pages 52k, need 33k, finding 24k, skill 16k, concept 16k, ... 3,623 kinds in all.
- Sides: only the graph round reads them; nothing is marked public, so the public side is empty.
- Between machines: warp2/golem/surface.py sync_communications shares capabilities and rejection flags through a
  folder, only at bloom or by hand. No facts and no Eye parts are shared. No peer has ever been heard.
- The Eye: 1,548 pairs in their own files; a pair is read when used and let go only when the card or the machine is
  full, so the Eye fills memory before anything leaves (about 1.1 GB on the last turns). freeze_small reads every
  pair just to hold them still.

## What the research says
- An append-only fact log is a grow-only set: two machines that take the union of their facts end the same, in any
  order, with no coordination; ending a fact is itself a fact (silk-graph's proof; ConflictSync). Sync sends only
  what the other side lacks — each machine's facts in its own numbered feed, and each side says how far it has read
  each feed (Secure Scuttlebutt's feeds; vector clocks).
- Networks that grow differently on each machine cannot be averaged as one model (heterogeneous federated learning
  surveys). What works: share whole parts, average only parts of the same shape, and take a part another machine
  sends only when it does better on the receiver's own held-back data (FLTrust's rule — trust is earned on your own
  data, not claimed).

## The plan, in the order it is built
1. The Eye one part at a time. Before a part is read, every other part in memory that nothing is using is put away
   (written first when it learned). A part that running code still holds stays — so training a set of parts, or
   merging two, keeps working — and is put away when that code lets go. Holding the small parts still marks only the
   parts in memory and every part read while the hold lasts. Measured before and after on the live Eye: parts held,
   memory, and the time a turn takes.
2. Sides by kind. A thing with no side said gets one from its kind, by the rule Andrew chose; what is said for a
   thing still wins. A fact is public only when both its ends are. Every reader that leaves this machine (the seed,
   the share) reads through the sides.
3. The public feed. Each machine writes its public facts, in order, as numbered chunk files in its own feed in the
   share folder; each fact carries its hash and its origin. Each machine reads every other machine's feed from where
   it got to and takes in what it lacks, through the store's one door, marked public and with its origin.
4. The seed carries all of the public side: the public facts and the Eye's parts (without the pictures and the
   held-back examples), so a new machine starts from everything shared.
5. The Eye shared. Each machine puts its changed parts in its feed. A part another machine sends is taken when this
   machine has no such part, or when it does better on this machine's own held-back examples; the better one is kept
   on both, so every machine works on the same parts and improves them together.
6. A lot of communication: a share step in the runner, cheap and run often (by its measured cost, like every step),
   and the golem channel's capabilities and flags sent with it.

Where the share folder is: a setting, WARP2_SHARE_DIR, beside the WARP2 folder by default (APEX/WARP2_SHARE).

## Zero trust (Andrew, 2026-11-03 23:33: "We also need to have it work in a zero trust way.")
Research: reports/Safe efficient warp sharing.md (2026-11-03). Nothing is trusted for being on the home network, in
the share folder, or for saying who it is; each thing proves it, every time, and may do the least it needs.
- Built (BUILD_LOG 1156):
  - Each machine has its own signing key (Ed25519), made once, never copied (not into the share, not into the seed).
    A replaced machine gets a new key.
  - Every chunk has a signed note: whose, which number, the chunk before's hash, its own hash, how many lines.
  - A machine is read only after Andrew trusts it by its key's fingerprint, read off that machine. A new feed waits.
  - A chunk is taken only when its note is signed by the pinned key, it follows the last chunk read, its bytes are the
    signed ones, and every line is a well-formed fact. A bad signature or bad line: chunk kept in quarantine, machine
    stopped. A fork or a changed key: machine stopped. A chunk not yet whole (half synced): waits.
  - Least a peer may do: add public facts; never make a thing kept private here public; end only facts that came from
    a peer, never one this machine said itself.
  - Every fact taken in keeps its origin (machine, chunk); undo_from ends everything that came only from one machine
    after a chunk, in one go, and nothing is deleted.
- Still to build:
  - Steps 4–5: Eye parts travel only as safetensors, built from an allow-list of weight names. No held-back examples,
    no optimizer state, no extra keys. A received part is never opened with torch.load. Its names, shapes and types
    are checked and its values must be finite. Each machine runs its own gate: a sealed local test set, a real margin
    (exact McNemar), both nets of a pair, shadow first, the last few versions kept for rollback.
  - The export filter: allowed fields per kind; anything learned from his pictures is private; every outgoing text is
    scanned for household names, paths, emails and addresses.
  - Transport: model parts over the home network (Syncthing, discovery and relays off), the cloud folder kept as an
    untrusted backup relay. Each machine publishes the last chunk it saw from every other, so a cloud account showing
    different histories is caught.
  - When a third machine comes: an owner key kept offline that signs device keys and revokes them.

## Not changed
How facts are written (the store's one door), the Eye's growth and lessons, Andrew's action cycle.
