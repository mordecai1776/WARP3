# WARP3/warp2/store/small_kg/book_tables.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/book_tables.py
#  Used by   : warp2/store/small_kg/build.py.
#  Uses      : warp2/store/small_kg/names.py (read_json, book_bytes, BookPages),
#              warp2/tags/dehydrated/varint.py.
#  Description:
#    THE BOOK'S WEB FORMS AND WEB TAGS AS NUMBERS ONLY. A walk of the record
#    needs, for each web tag, its web form and which places it fills with
#    which signature - never a signature's text. They are read from the book's
#    pages (book-NNNN.json for the forms, .web_tags for the web tags) into four
#    arrays the walking processes share from one file, and every signature's
#    text is read once, in order, for the build's own name pages.
#  User intention (Andrew, 2026-11-15 13:22): "It should also run everything
#    through dehydrated tags."
# ============================================================================
"""The book's web forms, web tags and signatures, read from its pages for the build."""
from __future__ import annotations

import numpy as np

from warp2.store.small_kg.names import BookPages, book_bytes, read_json
from warp2.tags.dehydrated.varint import Varint


def forms_of(pages: BookPages) -> list:
    """Intention: every web form of the book, in its numbering."""
    forms = []
    for path in pages.paths:
        page = read_json(path)
        if int(page["forms_from"]) != len(forms):
            raise ValueError(f"{path.name} does not follow the pages before it")
        forms.extend(page["forms"])
    return forms


def web_tags_of(pages: BookPages) -> dict:
    """Intention: every web tag of the book as arrays - its form, and where its filled places start in the flat
    lists of places and signature numbers."""
    web_forms, starts, places, numbers = [], [0], [], []
    for path in pages.paths:
        page = read_json(path)
        count = int(page.get("web_tags") or 0)
        if int(page.get("web_tags_from", len(web_forms))) != len(web_forms):
            raise ValueError(f"{path.name} does not follow the pages before it")
        if not count:
            continue
        raw, at = book_bytes(path.with_suffix(".web_tags")), 0   # Intention (2478): a freed page from the corpus
        for _ in range(count):
            form, at = Varint.get(raw, at)
            many, at = Varint.get(raw, at)
            for _each in range(many):
                place, at = Varint.get(raw, at)
                number, at = Varint.get(raw, at)
                places.append(place)
                numbers.append(number)
            web_forms.append(form)
            starts.append(len(places))
    return {"web_forms": np.asarray(web_forms, dtype=np.int32), "fixed_starts": np.asarray(starts, dtype=np.int64),
            "fixed_places": np.asarray(places, dtype=np.int32), "fixed_numbers": np.asarray(numbers, dtype=np.int64)}


def texts_of(pages: BookPages, say=print) -> tuple:
    """Intention: every signature's text in order, and where each stretch of names.MARK of each page starts."""
    from warp2.store.small_kg.names import MARK
    texts, marks = [], []
    for page in range(len(pages.paths)):
        raw, at, mine, pieces = pages.nests(page), 0, [], pages.pieces
        for index in range(pages.counts[page]):
            if index % MARK == 0:
                mine.append(at)
            many, at = Varint.get(raw, at)
            parts = []
            for _each in range(many):
                number, at = Varint.get(raw, at)
                parts.append(pieces[number])
            texts.append("".join(parts))
        marks.append(mine)
        if page % 40 == 0:
            say(f"book: page {page + 1} of {len(pages.paths)}, {len(texts):,} signatures read")
    return texts, marks
