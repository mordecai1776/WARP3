# WARP3/warp2/corpus/kinds/zipf.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/zipf.py
#  Used by   : warp2/corpus/kinds/lanes.py (the inner coder of the quick ways 11, 12 and 13); tests.
#  Uses      : projects/behemoth_eye/eye/held_small/zipf_lane.py (pack, unpack, size_of - one byte lane kept against
#              Zipf's law adjusted to the lane's own medians: the warp's own coder, no zip); numpy.
#  Description:
#    THE QUICK CODER FOR A PART OF A FILE. A part's bytes are one lane; it is kept against Zipf's law when that is
#    smaller than the part, else as it is - so a kept part is never bigger than the part by more than its one
#    byte. It takes seconds where the pieces book's mining takes minutes a megabyte. Measured 2026-11-28 on real
#    weights (command zipf_measure_1): an adapter's 4.17 MB kept at 0.839 of the file in 0.15 s and read back in
#    0.05 s (the mined ways: 0.847 in 1,048 s); the Eye's 17.35 MB seed at 0.683 in 0.42 s. Every byte came back.
#  User intention (Andrew, 2026-11-28 14:23): "We need to keep the warp files dehydrated." 17:47: "if there is
#    something still to build keep building do not leave things unbuilt". 2026-11-25 00:19: "Zipf's law is the
#    universal average." BUILD_LOG 2386.
# ============================================================================
"""A part of a file kept against Zipf's law when that is smaller, in seconds, and given back."""
from __future__ import annotations

import numpy as np

AS_IT_IS, ZIPF = 0, 1


def squeezed(raw) -> bytes:
    """Intention: the part against Zipf's law when that form is smaller than the part, else the part as it is. An
    empty part is kept as it is."""
    from projects.behemoth_eye.eye.held_small import zipf_lane
    raw = bytes(raw)
    if raw:
        lane = np.frombuffer(raw, dtype=np.uint8)
        counts = np.bincount(lane, minlength=256)
        if zipf_lane.size_of(counts) < len(raw):
            kept = zipf_lane.pack(lane, counts)
            if len(kept) < len(raw):
                return bytes([ZIPF]) + kept
    return bytes([AS_IT_IS]) + raw


def head_bytes() -> int:
    """Intention (BUILD_LOG 2395): what this coder costs a span before any of its content - measured from the
    coder itself, on a span that uses every byte value once (its largest head: the values in rank order, the
    medians, the head). A span smaller than this can never be kept smaller than it is, so it is not worth cutting
    one. Nothing is set here: the number is whatever the coder is."""
    from projects.behemoth_eye.eye.held_small import zipf_lane
    counts = np.ones(2 ** 8, dtype=np.int64)
    medians = zipf_lane.medians_of(zipf_lane.ranked(counts)[1])
    # the head the coder writes: how many values, how many are distinct, how many medians; then the values in rank
    # order, then the medians - and the one byte this module writes in front to say how the span was kept.
    return int(zipf_lane.HEAD.size + counts.size + 2 * len(medians) + 1)


def opened(body) -> bytes:
    """Intention: what `squeezed` kept, given back; a first byte that is neither is said, never guessed at."""
    from projects.behemoth_eye.eye.held_small import zipf_lane
    body = bytes(body)
    if not body:
        raise ValueError("a kept part has no first byte to say how it was kept")
    if body[0] == AS_IT_IS:
        return body[1:]
    if body[0] == ZIPF:
        return zipf_lane.unpack(body[1:]).tobytes()
    raise ValueError(f"a kept part starts with {body[0]}: this was kept by newer code")
