# WARP3/warp2/record/evidence_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/evidence_small.py
#  Used by   : warp2/record/evidence.py (Evidence.put and get - the payload lane's door),
#              warp2/store/not_dehydrated.py (is_small - a file already in the small form); tests.
#  Uses      : warp2/corpus/part.py (make, Part, TEXT, MAGIC - the warp's own dehydrated form). Read in only when a
#              payload is kept or read, so a process that never touches a payload does not carry it.
#  Description:
#    ONE PAYLOAD IN THE WARP'S OWN DEHYDRATED FORM. `kept` makes a corpus part that holds the one payload, reads
#    it back, and gives the part's bytes only when the payload came back the same; otherwise it refuses - a
#    payload does not go in unless it is dehydrated and proved. `back` gives the payload from such a part.
#    `is_small` says whether a file's first bytes are this form.
#    Measured 2026-11-28 on 768 real payloads (106.6 MB plain; command evidence_measure_1): every one came back
#    the same, bytes that are not text too. Against zlib: 2.92 MB to 2.20 MB kept (a part of one thing carries
#    its own book; 72 payloads in one shared part were 39% smaller than zlib), 83 ms to 0.1 ms to keep and 2.3 ms
#    to 0.03 ms to read (medians). Joining the one-payload parts into shared parts is the upkeep's next build.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able
#    to go into it unless it is dehydrated". 2026-11-19 22:31: "we should not be using zip anywhere we should be
#    using the warps own compression system". BUILD_LOG 2381.
# ============================================================================
"""One payload as a corpus part of its own: kept only when it reads back the same, and given back."""
from __future__ import annotations


class NotDehydrated(RuntimeError):
    """Intention: a payload whose dehydrated form did not give the payload back - it is refused at the door, by
    name, and never written."""


def kept(name: str, raw: bytes) -> bytes:
    """Intention: the payload as a part of one thing, proved before it is handed over - made, read back, and given
    only when what came back is the payload byte for byte."""
    from warp2.corpus.part import TEXT, make
    small = make([(str(name), "text", bytes(raw))], TEXT, None, None)
    if back(small) != bytes(raw):
        raise NotDehydrated(f"{name}: its dehydrated form did not read back the same; it was not kept")
    return small


def back(small: bytes) -> bytes:
    """Intention: the payload a part of one thing holds, exactly as it went in."""
    from warp2.corpus.part import Part
    return bytes(Part(None, raw=bytes(small)).read(0))


def is_small(first_bytes: bytes) -> bool:
    """Intention: whether these first bytes of a file are the mark of the warp's own dehydrated part."""
    from warp2.corpus.part import MAGIC
    return bytes(first_bytes[:len(MAGIC)]) == MAGIC
