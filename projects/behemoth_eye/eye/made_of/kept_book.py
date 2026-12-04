# WARP3/projects/behemoth_eye/eye/made_of/kept_book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/kept_book.py
#  Used by   : warp2/work/side/web_tag_form.py; eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py.
#  Uses      : eye/made_of/web_tags.py (WebBook); warp2/record/kept_file.py (read_kept, write_kept).
#  Description:
#    THE ARRAYS' WEB-TAG BOOK KEPT BESIDE THE EYE (`array_web_tags.json` in the Eye's home), so the same piece is
#    the same web tag from one turn to the next and for every step that teaches from it. Opened fresh only when
#    there is none; written whole and moved into place.
#  User intention (Andrew, 2026-12-03 18:04): "Then get that in there". (18:22): "Then continue till all is done".
# ============================================================================
"""The arrays' web-tag book, opened from and kept in the Eye's home."""
from __future__ import annotations

from pathlib import Path

from .web_tags import WebBook

NAME = "array_web_tags.json"


def open_book(home) -> WebBook:
    """Intention: the book as it was last kept in this home; an empty one when none has been kept."""
    from warp2.record.kept_file import read_kept
    return WebBook.restore(read_kept(Path(home) / NAME, lambda: {"forms": []}))


def keep_book(home, book: WebBook) -> dict:
    """Intention: the book written to this home; how big it is, said."""
    from warp2.record.kept_file import write_kept
    write_kept(Path(home) / NAME, book.kept())
    return {"forms": len(book.forms), "web_tags": sum(len(form.parts) for form in book.forms.values())}
