# WARP3/projects/behemoth_eye/eye/pair_baseline.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/pair_baseline.py
#  Used by   : eye/keeping.py (_lazy.load - a pair read back from its file or the book);
#              eye/tests/test_a_pair_read_back_is_not_written_again.py.
#  Uses      : nothing outside the standard language (no torch), so it can be checked anywhere.
#  Description:
#    A PAIR READ BACK IS KNOWN TO BE WHAT IS KEPT. When a concept pair is read back from its file or the tensor
#    book, what was kept is exactly what it is - so the Eye's record of what was written (eye.written) takes the
#    kept pair's own fingerprint then, the same fingerprint keeping._fingerprint makes of a live pair. A save then
#    writes the pair again only when it changed after it was read (it learned, a node was revived, a held row was
#    let go) - not merely because it was read.
#    Measured 2026-11-29 (BUILD_LOG 2421): every read-back pair began with no record (None), so the runner's put-down
#    before a picture child wrote again every pair any look of that sitting had read - about 3,900 pair files between
#    12:38 and 13:08 UTC, 1,749.5 s of save (eye_pt 1,279 s) where the save before took 121 s; the same at 07:51
#    (4,357 s) and 2026-11-28 16:58 (2,772 s). Every rewrite also lets the old tensors go into the kept-back book.
#  User intention (Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment ... even if we need
#    to breake things into smaller parts"; 2026-11-23 22:03: "all should be saved so none are lost" - a pair that
#    did not change is still kept: its file or small form stays as it is).
# ============================================================================
"""The fingerprint of a kept pair, taken as the Eye's record of what was written when the pair is read back."""
from __future__ import annotations


def kept_fingerprint(saved) -> tuple | None:
    """Intention: the fingerprint keeping._fingerprint would make of this pair, made from what was kept - or None
    when the kept thing is not a two-network pair (then nothing is known, and the save writes it as before)."""
    if not isinstance(saved, dict) or not isinstance(saved.get("normal"), dict) \
            or not isinstance(saved.get("inverse"), dict) or "classes" not in saved:
        return None
    normal, inverse = saved["normal"], saved["inverse"]
    return (int(normal.get("batches", 0)), int(inverse.get("batches", 0)), int(saved.get("seen", 0)),
            tuple(saved["classes"]), len(saved.get("set_aside", []) or []),
            int(normal.get("checkpoint_revision", 0)), int(inverse.get("checkpoint_revision", 0)))


def note_read_back(eye, name: str, saved) -> None:
    """Intention: a pair just read back is recorded as written with what was kept, so an unchanged pair is not
    written again; a pair whose kept form says nothing known keeps the record it had."""
    seen = kept_fingerprint(saved)
    if seen is None:
        return
    written = getattr(eye, "written", None)
    if written is None:
        written = {}
        eye.written = written
    written[name] = seen
