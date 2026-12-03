# WARP3/warp2/corpus/kinds/spans.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/spans.py
#  Used by   : warp2/corpus/kinds/way.py (way 14, among the ways new files are kept by);
#              warp2/corpus/kinds/keep.py (KindsTurn._mine_after - a held spans form improved in a later turn).
#  Uses      : warp2/corpus/kinds/framing.py (joined, apart), warp2/corpus/kinds/pieces.py (keep_one and back_one
#              through it: the warp's own mining, and seconds_left - the seconds this turn has), warp2/corpus/kinds/
#              zipf.py (the quick coder for a span), warp2/corpus/varint.py (pack, first); (stdlib) time.
#  Description:
#    A BIG FILE MINED A SPAN AT A TIME, ACROSS AS MANY TURNS AS IT TAKES. The pieces book mines at about four to
#    six minutes a megabyte (the warp's own tallies), so a file of any size cannot be mined inside one turn. Here
#    the file is cut into spans, each span kept the smallest of three ways - mined by the pieces book, the quick
#    coder (lanes against Zipf's law), or as it is - and each span says which. A span is only mined while the turn
#    has the seconds for it; the rest are kept quick, which takes no time worth counting. `improve` takes a form
#    already kept and mines only the spans not mined yet, for as long as the turn gives: so every later turn the
#    same file gets smaller, and a turn that is cut short loses nothing it had done.
#    The span's size is not set here: it is the file cut into as many spans as the pieces book can mine in the
#    seconds this turn has, by what it has been seen to do a byte (`seconds_a_byte`), and never fewer than two
#    spans for a file worth cutting, nor finer than the quick coder's own head. A turn with no clock mines every
#    span. A file whose own mining fits the turn is not taken by this way at all: it is left to the whole-file
#    ways, so this way never stands in the way of a smaller form that was there all along.
#  User intention (Andrew, 2026-11-28 18:58): of mining one big file across several turns - "5 do it".
#    2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own compression system".
#    BUILD_LOG 2395.
# ============================================================================
"""A file kept as spans, each the smallest way it can be, the unmined ones mined in later turns."""
from __future__ import annotations

import time

from warp2.corpus.kinds.framing import apart, joined
from warp2.corpus.varint import first, pack

AS_IT_IS, MINED, QUICK = 0, 1, 2
# Intention: the seconds a byte the pieces book is taken to need until it has been watched here - the warp's own
# measured rate for weights (about 5 minutes a megabyte). It is only used to choose how many spans to cut, and it
# is replaced by what mining a span really takes the moment one span has been mined.
SECONDS_A_BYTE = 5 * 60 / 2 ** 20   # fault: ok a first guess at the rate, replaced by the first span that is mined


def seconds_a_byte(watched: list) -> float:
    """Intention: how long mining takes a byte - from the spans watched here, else the first guess."""
    bytes_done = sum(size for size, _taken in watched)
    return (sum(taken for _size, taken in watched) / bytes_done) if bytes_done else SECONDS_A_BYTE


def how_many(size: int, seconds: float | None) -> int:
    """Intention: how many spans to cut a file into - enough that one span's mining fits the seconds the turn has,
    never fewer than two (a file kept as one span is the whole-file way again), and never so fine that a span is
    smaller than the quick coder's own head (zipf.head_bytes - a span under that can never be kept smaller than it
    is). With no end to the turn, one span: there is time to mine the file whole. A file too small to hold two
    such spans is one span too, and `keep` then leaves it to the whole-file ways."""
    from warp2.corpus.kinds.zipf import head_bytes
    floor = head_bytes()
    if seconds is None or int(size) < 2 * floor:
        return 1
    fits = max(1, int(float(seconds) / max(SECONDS_A_BYTE, 1e-12)))
    # Intention: a span under what the quick coder costs before any content can never be kept smaller than it is,
    # so however little time the turn has, the file is never cut finer than that.
    return max(2, min(int(size) // floor, -(-int(size) // max(1, fits))))


def _span_kept(raw: bytes, until: float | None, watched: list) -> bytes:
    """Intention: one span kept the smallest way it can be now - mined when the turn has the seconds for it, else
    the quick coder, else as it is; led by the byte that says which."""
    from warp2.corpus.kinds import zipf
    from warp2.pieces_book.one_file import keep_one
    quick = zipf.squeezed(raw)[1:]
    ways = [(bytes([QUICK]) + quick) if len(quick) < len(raw) else (bytes([AS_IT_IS]) + raw)]
    left = None if until is None else until - time.monotonic()
    if raw and (left is None or left >= len(raw) * seconds_a_byte(watched)):
        began = time.monotonic()
        mined = keep_one(raw, left if left is not None else float("inf"))
        watched.append((len(raw), time.monotonic() - began))
        ways.append(bytes([MINED]) + mined)
    return min(ways, key=len)


def _span_back(body: bytes) -> bytes:
    """Intention: one span's bytes again, by the byte that says how it was kept."""
    from warp2.corpus.kinds import zipf
    from warp2.pieces_book.one_file import back_one
    if not body:
        raise ValueError("a kept span has no first byte to say how it was kept")
    if body[0] == AS_IT_IS:
        return body[1:]
    if body[0] == MINED:
        return back_one(body[1:])
    if body[0] == QUICK:
        return zipf.opened(bytes([zipf.ZIPF]) + body[1:])
    raise ValueError(f"a kept span starts with {body[0]}: this was kept by newer code")


def mined_already(body: bytes) -> bool:
    """Intention: whether this span has already been mined - a later turn leaves it alone."""
    return bool(body) and body[0] == MINED


class Spans:
    """Intention: way 14 - the file as spans, each kept its smallest way, the unmined ones mined in later turns."""

    number = 14
    name = "spans"

    def keep(self, raw, hints: dict) -> tuple | None:
        """Intention: the file cut into spans that fit this turn, each kept; None for a file too small to cut (one
        span is the whole-file way, which is already tried on its own)."""
        from warp2.corpus.kinds.pieces import seconds_left
        raw = bytes(raw)
        left = seconds_left()
        # Intention (BUILD_LOG 2395): THIS WAY IS FOR A FILE TOO BIG TO MINE WHOLE IN THIS TURN, and for no other.
        # A file whose own mining fits the turn is left to the whole-file ways, so this way never stands in the way
        # of a smaller form that was there all along.
        if left == float("inf") or len(raw) * seconds_a_byte([]) <= left:
            return None
        spans = how_many(len(raw), left)
        if spans < 2:
            return None
        step = -(-len(raw) // spans)
        until = None if left == float("inf") else time.monotonic() + left
        watched: list = []
        bodies = [_span_kept(raw[at:at + step], until, watched) for at in range(0, len(raw), step)]
        return pack([step]) + joined(bodies), {"spans": len(bodies), "mined": sum(mined_already(b) for b in bodies)}

    def back(self, body) -> bytes:
        """Intention: the file's bytes again, the spans one after another."""
        raw = bytes(body)
        _step, used = first(raw)
        return b"".join(_span_back(piece) for piece in apart(raw[used:]))

    def improve(self, raw, body) -> tuple | None:
        """Intention: a form already kept, with the spans not mined yet mined now for as long as the turn gives -
        (the new form, what it did), or None when every span is already mined or no span could be mined now. The
        spans already mined are kept exactly as they were: a turn cut short loses nothing."""
        from warp2.corpus.kinds.pieces import seconds_left
        raw, body = bytes(raw), bytes(body)
        step, used = first(body)
        bodies = apart(body[used:])
        left = seconds_left()
        until = None if left == float("inf") else time.monotonic() + left
        watched, changed = [], 0
        for at, piece in enumerate(bodies):
            if mined_already(piece):
                continue
            was = len(piece)
            now = _span_kept(raw[at * step:(at + 1) * step], until, watched)
            if len(now) <= was and mined_already(now):
                bodies[at], changed = now, changed + 1
        if not changed:
            return None
        return (pack([step]) + joined(bodies),
                {"spans": len(bodies), "mined": sum(mined_already(b) for b in bodies), "mined_now": changed})
