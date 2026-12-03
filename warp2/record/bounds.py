# WARP3/warp2/record/bounds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/bounds.py
#  Used by   : warp2/record/journal.py (condenses every value it writes),
#              warp2/record/receipts.py.
#  Uses      : warp2/util.py (canonical, sha256_hex); stdlib os.
#  Description:
#    What it costs to record something, bounded. Turns any value into a small,
#    attributable stand-in — {sha256, bytes, preview} — and is honest when it
#    only saw a prefix of it.
#  User intention (Andrew):
#    Two measured failures from WARP live here as laws. (1) An unbounded value
#    makes an unbounded record: journals reached 249 MB. (2) An unbounded value
#    also makes an unbounded COST — hashing the live graph on every entry
#    measured 3.761s per append against 0.0017s without it, 2242x, and turned a
#    seven-action round into 34.4s of wall clock for 0.772s of work. So the
#    cost of recording a value depends on the CAP, never on the value.
#    Adaptive: every cap has a user setting behind it, so none of them is a
#    magic number.
# ============================================================================
from __future__ import annotations

from warp2.settings import number as _setting
from warp2.util import canonical, sha256_hex


# Intention: a cap on a number of BYTES. It floors at 256 because a cap smaller
# than that records nothing recognisable — that floor belongs to this kind of
# number, which is why the kind is an argument to warp2.settings rather than
# baked into a shared reader. (It was baked in once, and turned a 30-second
# deadline floor into 256 seconds.)
def _cap(name: str, default: int) -> int:
    return _setting(name, default, minimum=256)


# The largest a single value may be and still be ABOUT what happened rather than
# BEING the thing that happened. Past this, a value is a payload, and a payload
# belongs in the evidence lane addressed by its hash.
MAX_VALUE_BYTES = _cap("WARP3_RECORD_MAX_VALUE_BYTES", 4096)

# The ceiling on a finished entry, so that no NUMBER of individually legal
# values adds up to a fat one. Sixteen full-size values; an entry needing more
# is not recording an action.
MAX_ENTRY_BYTES = _cap("WARP3_RECORD_MAX_ENTRY_BYTES", 65536)

# The largest a value may be before we stop trying to hash the WHOLE of it.
# Above this the digest is of a prefix and the record SAYS so, because a partial
# hash presented as a whole one is worse than no hash at all.
MAX_HASH_BYTES = _cap("WARP3_RECORD_MAX_HASH_BYTES", 8 * 1024 * 1024)

# How much of a value a person sees when reading the record with their eyes.
PREVIEW_CHARS = _cap("WARP3_RECORD_PREVIEW_CHARS", 256)


# Intention: serialize AT MOST `cap` bytes of a value and say whether that was
# all of it. Every other reader here wants either a value's size or its bytes,
# and answering both by serializing the whole thing is how the 2242x cost got in.
# Encoding incrementally and stopping at the cap makes the work depend on the cap.
# The second return is the honest half: False means this is a PREFIX.
def encode_capped(value: object, cap: int) -> tuple[bytes, bool]:
    if isinstance(value, bytes):
        return value[:cap], len(value) <= cap
    if isinstance(value, str):
        raw = value.encode("utf-8", "replace")
        return raw[:cap], len(raw) <= cap
    if isinstance(value, (int, float, bool)) or value is None:
        raw = canonical(value).encode("utf-8", "replace")
        return raw[:cap], len(raw) <= cap
    # Containers are the dangerous case — a live structure passed by reference.
    # Build the canonical text piece by piece and stop as soon as the cap is
    # reached, so a 400 MB graph costs the same as a small dict.
    chunks: list[bytes] = []
    size = 0
    for part in _canonical_parts(value):
        raw = part.encode("utf-8", "replace")
        chunks.append(raw)
        size += len(raw)
        if size > cap:
            return b"".join(chunks)[:cap], False
    return b"".join(chunks)[:cap], size <= cap


# Intention: yield the canonical text of a container in pieces, so encode_capped
# can stop early. Order matches warp2.util.canonical (sorted keys, tight
# separators) so a value small enough to be encoded whole gets the SAME text --
# and therefore the same digest -- either way.
def _canonical_parts(value: object):
    if isinstance(value, dict):
        yield "{"
        first = True
        for key in sorted(value, key=lambda k: canonical(k)):
            if not first:
                yield ","
            first = False
            yield canonical(key)
            yield ":"
            for part in _canonical_parts(value[key]):
                yield part
        yield "}"
    elif isinstance(value, (list, tuple)):
        yield "["
        for index, item in enumerate(value):
            if index:
                yield ","
            for part in _canonical_parts(item):
                yield part
        yield "]"
    else:
        yield canonical(value)


# Intention: the stand-in a record keeps for a value. Small, attributable, and
# honest about how much of the value it actually saw. `exact` False means the
# digest covers a prefix only, and `bytes` is then a floor, not a size — the
# record never claims to know what it did not read.
def condense(value: object) -> dict:
    raw, whole = encode_capped(value, MAX_HASH_BYTES)
    digest = sha256_hex(raw)
    text = raw.decode("utf-8", "replace")
    return {
        "sha256": digest,
        "bytes": len(raw),
        "exact": whole,
        "preview": text[:PREVIEW_CHARS],
    }


# Intention: decide, per value, whether it belongs INLINE in the entry or in the
# evidence lane. This is the rule that keeps the actions lane readable: an entry
# says what happened, and anything big enough to be the thing itself is stored
# once, by hash, elsewhere.
def is_payload(value: object) -> bool:
    _, whole = encode_capped(value, MAX_VALUE_BYTES)
    return not whole
