# WARP3/warp2/store/small_kg/name_pages.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/name_pages.py
#  Used by   : warp2/store/small_kg/build.py.
#  Uses      : warp2/store/small_kg/{names,pack,layout,fact_pages}.py; numpy.
#  Description:
#    THE PAGES THAT FIND A SIGNATURE. Written once by the build from the book's
#    own signatures: where each stretch of each book page starts (marks.pack),
#    every (hash of the text, number) in hash order (hash.pack), every number
#    in the order of its text (sorted.pack), and every (hash of a word,
#    number of a signature holding it) in hash order (words.pack - how the
#    words of the facts are searched) - each page kept by function - with
#    names.json saying how many signatures they cover and the first of each
#    page. names.py reads them.
#  User intention (Andrew, 2026-11-15 13:24): "everything's in its smallest
#    form until it's about to be used."
# ============================================================================
"""The build's pages for finding a signature by number, by text, and by the beginning of its text."""
from __future__ import annotations

from array import array
from pathlib import Path

import numpy as np

from warp2.store.small_kg.layout import write_json
from warp2.store.small_kg.names import text_hash, words_of
from warp2.store.small_kg.pack import PackWriter

# Intention: entries in one page of the hash pages, and of the text-order pages - each page is one unfold.
HASH_PAGE = 16384
TEXT_PAGE = 4096


def write_name_pages(folder, texts: list, marks: list, keep, say=print) -> dict:
    """Intention: marks, hash and text-order pages written to `folder`; `keep(columns)` keeps many columns by
    function at once (the build's pool) and gives back their kept bytes in order."""
    folder = Path(folder)
    writer = PackWriter(folder / "marks.pack")
    for kept in keep([np.asarray(page, dtype=np.int64) for page in marks]):
        writer.add_kept(kept)
    writer.close()
    hashes = np.fromiter((text_hash(text) for text in texts), dtype=np.int64, count=len(texts))
    order = np.argsort(hashes, kind="stable")
    hashes, numbers = hashes[order], order.astype(np.int64)
    columns, firsts = [], []
    for at in range(0, len(texts), HASH_PAGE):
        columns += [hashes[at:at + HASH_PAGE], numbers[at:at + HASH_PAGE]]
        firsts.append(int(hashes[at]))
    writer = PackWriter(folder / "hash.pack")
    for kept in keep(columns):
        writer.add_kept(kept)
    writer.close()
    say(f"names: {len(texts):,} by hash in {len(firsts):,} pages")
    by_text = np.asarray(sorted(range(len(texts)), key=texts.__getitem__), dtype=np.int64)
    pages = [by_text[at:at + TEXT_PAGE] for at in range(0, len(texts), TEXT_PAGE)]
    writer = PackWriter(folder / "sorted.pack")
    for kept in keep(pages):
        writer.add_kept(kept)
    writer.close()
    meta = {"signatures": len(texts), "hash_firsts": firsts,
            "sorted_firsts": [texts[int(page[0])] for page in pages]}
    say(f"names: {len(texts):,} by text in {len(pages):,} pages")
    meta["words"] = write_word_pages(folder, texts, keep, say)
    write_json(folder / "names.json", meta)
    return meta


def write_word_pages(folder, texts: list, keep, say=print) -> dict:
    """Intention: words.pack - every (hash of a word, number of a signature holding it), in hash order then number;
    each different word hashed once."""
    from warp2.store.small_kg.fact_pages import write_sorted
    ids: dict = {}
    word_at, name_at = array("q"), array("q")
    for number, text in enumerate(texts):
        for word in words_of(text):
            word_at.append(ids.setdefault(word, len(ids)))
            name_at.append(number)
        if number % 200000 == 0 and number:
            say(f"words: {number:,} of {len(texts):,} names, {len(ids):,} different words")
    hashes = np.fromiter((text_hash(word) for word in ids), dtype=np.int64, count=len(ids))
    del ids
    hashes = hashes[np.frombuffer(word_at, dtype=np.int64)] if len(word_at) else np.zeros(0, dtype=np.int64)
    numbers = np.frombuffer(name_at, dtype=np.int64)
    order = np.lexsort((numbers, hashes))
    said = write_sorted(Path(folder) / "words.pack", [hashes[order], numbers[order]], [], keep, say, "words")
    say(f"words: {len(order):,} (word, name) pairs")
    return said
