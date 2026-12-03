# WARP3/warp2/record/chain.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/chain.py
#  Used by   : warp2/record/journal.py (every entry is linked here),
#              warp2/record/receipts.py, and any audit that verifies a lane.
#  Uses      : warp2/util.py (canonical, sha256_hex).
#  Description:
#    The tamper-evidence, and nothing else. Links one entry to the one before
#    it by hash, and reads a sequence back to say whether it is intact and, if
#    not, exactly where it first is not.
#  User intention (Andrew):
#    Every action, including refusals, is recorded and attributable, and the
#    chain is what makes the record tamper-evident rather than merely long.
#    Kept as its own file because linking is one job: the journal decides WHAT
#    to write, this decides only that what was written cannot be quietly
#    changed. Stdlib only — the thing that records a failure must not be able
#    to fail on an import.
# ============================================================================
from __future__ import annotations

from warp2.util import canonical, sha256_hex

# Intention: the anchor for entry zero. A fixed, recognisable value so the first
# entry is linked to something rather than to nothing — an empty prev is
# indistinguishable from a deleted first entry.
GENESIS = "0" * 64

# The two field names the chain owns. Everything else in an entry belongs to
# whoever wrote it; these two belong here, and a writer that sets them itself is
# a bug, not a shortcut.
PREV_FIELD = "prev"
HASH_FIELD = "hash"


# Intention: the digest of one entry, computed over its content WITHOUT its own
# hash field. Stated once, here, because a verifier that computes the digest
# even slightly differently from the writer reports tampering that never
# happened — which is worse than no verification, since it teaches a person to
# ignore the alarm.
def digest_of(entry: dict) -> str:
    body = {key: value for key, value in entry.items() if key != HASH_FIELD}
    return sha256_hex(canonical(body).encode("utf-8", "replace"))


# Intention: take a payload and the previous entry's hash, and return the entry
# as it will be stored — payload, prev link, own digest. Pure: no clock, no
# disk, no order. That is what lets the journal be tested for what it writes and
# this be tested for what it links.
def link(payload: dict, prev_hash: str) -> dict:
    entry = dict(payload)
    entry[PREV_FIELD] = prev_hash or GENESIS
    entry[HASH_FIELD] = digest_of(entry)
    return entry


# Intention: the hash the NEXT entry must carry, read from the last one. One
# accessor so nobody re-derives it from the wrong field.
def head(entry: dict | None) -> str:
    if not entry:
        return GENESIS
    return str(entry.get(HASH_FIELD) or GENESIS)


# Intention: read a sequence back and answer one question honestly — is this
# intact, and if not, WHERE does it first stop being intact. An index, not a
# boolean, because "the chain is broken" is not actionable and "entry 412 does
# not match its content" is. The two ways to break it are distinguished:
# `altered` means an entry's content no longer matches its own digest, `broken`
# means an entry's prev does not point at the one before it — which is what a
# deleted or reordered line looks like.
def verify(entries, previous: str | None = GENESIS) -> dict:
    """Walk a run of entries and say where it first stops holding.

    Intention: `previous` is what the FIRST entry must link to. Genesis for a
    whole lane; None for a slice out of the middle of one, where the answer is
    "these link to each other" and nothing more. THE TAIL CHECK NEEDS THAT
    DISTINCTION — its first entry's `prev` is an entry it did not read, and
    calling that a broken chain would report every healthy lane as broken.
    """
    count = 0
    for index, entry in enumerate(entries):
        count = index + 1
        if not isinstance(entry, dict):
            return {"ok": False, "at": index, "reason": "not_an_entry", "checked": count}
        if entry.get(HASH_FIELD) != digest_of(entry):
            return {"ok": False, "at": index, "reason": "altered", "checked": count}
        if previous is not None and entry.get(PREV_FIELD) != previous:
            return {"ok": False, "at": index, "reason": "broken", "checked": count}
        previous = head(entry)
    return {"ok": True, "at": None, "reason": "", "checked": count}
