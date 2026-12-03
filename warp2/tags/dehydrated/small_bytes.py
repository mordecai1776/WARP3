# WARP3/warp2/tags/dehydrated/small_bytes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/small_bytes.py
#  Used by   : warp2/tags/dehydrated/{lane_source,whole_lane}.py (every reader
#              of a segment's small bytes); warp2/corpus/tests/.
#  Uses      : warp2/corpus/convert/kg.py (kg_parts - the KG's corpus beside
#              the book); warp2/corpus/varint.py (pack); (stdlib) threading,
#              pathlib.
#  Description:
#    A SEGMENT OF THE KG'S RECORD, READ FROM WHERE IT IS KEPT. While the
#    segment's own small file (entries-NNNN.bin) is there, it is read; when it
#    is not, the segment is read from the KG's corpus of tags beside the book
#    (warp2/corpus) - its anchor's notation expanded back to the very same
#    bytes. Either way the reader gets the same bytes, so the record reads
#    the same when the corpus form is the only form.
#  User intention (Andrew, 2026-11-13 20:19): "the warp should be working
#    from the dehydrated kg now. Make sure it is." 20:35: "everything needs
#    to be in and run from a fully dehydrated form." BUILD_LOG 1621c.
# ============================================================================
"""A KG segment's small bytes: its own file while there, else its anchor in the KG's corpus."""
from __future__ import annotations

import threading
from pathlib import Path


_OPEN: dict = {}   # Intention: each record's corpus opened once in this process (its parts stay mapped)
_LOCK = threading.Lock()


def segment_bytes(home, small: str, corpus=None) -> bytes:
    """Intention: the small bytes of one segment of the record in `home` - from its file, else from the corpus
    (the corpus's Parts may be passed; otherwise the one kept open for this record is used)."""
    from warp2.equation_book import kept_files
    try:
        return kept_files.read(Path(home) / small)   # Intention (BUILD_LOG 1656c): unfolded when kept by function
    except FileNotFoundError:  # fault: ok the segment's own file is gone (sent on); it is read from the corpus below
        pass
    from warp2.corpus.convert.kg import kg_parts
    from warp2.corpus.varint import pack
    with _LOCK:
        parts = corpus if corpus is not None else _OPEN.setdefault(str(Path(home)), kg_parts(home))
        return pack(parts.read(small))
