# WARP3/warp2/store/small_kg/names.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/names.py
#  Used by   : warp2/store/small_kg/{build,kg,select}.py.
#  Uses      : warp2/equation_book/kept_files.py, warp2/corpus/convert/kg_book.py
#              (a freed page read from the pages' corpus), warp2/tags/dehydrated/nests.py
#              (a signature as its pieces), warp2/store/small_kg/{pack,codes,
#              sorted_pages}.py.
#  Description:
#    THE BOOK'S SIGNATURES, BY NUMBER AND BY TEXT, READ FROM THE BOOK ITSELF.
#    The record's book (dehydrated/web_tagged/book-NNNN.*) holds every
#    signature once, as nests of pieces; its pages are the only place a name's
#    text is kept. A number is turned into its text by reading only the stretch
#    of its page that holds it (the build marks where each stretch of MARK
#    signatures starts). A text is turned into its number through pages of
#    (hash of the text, number) in hash order, and a beginning of a text into
#    the numbers of every signature that begins so through pages of numbers in
#    the order of their texts - each page kept by function in a pack and
#    unfolded when asked. Each whole word of a signature knows the signatures
#    it is in, through pages of (hash of the word, number) in hash order - how
#    the words of the facts are searched. Signatures the book gained after the
#    build are read from their pages when the KG opens (few). Names the book
#    does not hold at all (a fact kept whole by its digest) are the small KG's
#    extra names.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one." (13:24): "unfold parts of that as needed".
# ============================================================================
"""Signature number <-> text over the record's own book, unfolded a stretch at a time."""
from __future__ import annotations

import bisect
import hashlib
import json
import re
from pathlib import Path

import numpy as np

from warp2.equation_book import kept_files
from warp2.store.small_kg.codes import Codes
from warp2.store.small_kg.pack import UNFOLDED, Pack
from warp2.tags.dehydrated.varint import Varint

# Intention: how many signatures one stretch of a page holds - a number is read by unfolding at most this many.
MARK = 128
# Intention: a word of a name, as the old full-text search took words - letters and digits, any case.
_WORD = re.compile(r"\w+")


def words_of(text) -> set:
    """Intention: the whole words of a text, lower case (each once)."""
    return set(_WORD.findall(str(text or "").lower()))


def text_hash(text: str) -> int:
    """Intention: a text's 64-bit hash, as a signed whole number (how a column of numbers holds it)."""
    digest = hashlib.blake2b(str(text).encode("utf-8", "surrogatepass"), digest_size=8).digest()
    return int.from_bytes(digest, "little", signed=True)


def book_bytes(path) -> bytes:
    """Intention (BUILD_LOG 2478): a file's bytes, unfolded - and a page file of the record's book (book-NNNN.*)
    read through the pages' corpus once its own file is freed (BUILD_LOG 2474), so the KG opens the same either
    way."""
    path = Path(path)
    if path.name.startswith("book-"):
        from warp2.corpus.convert.kg_book import page_bytes
        return page_bytes(path.parent, path.name)
    return kept_files.read(path)


def read_json(path, fresh=None):
    """Intention: a JSON file of the small KG or the book, kept by function or not yet (a freed book page from the
    pages' corpus); `fresh` when it is missing."""
    path = Path(path)
    if fresh is not None and not path.exists() and not path.name.startswith("book-"):
        return fresh
    return json.loads(book_bytes(path).decode("utf-8"))


class UnfoldTally:
    """Intention (BUILD_LOG 2790): how many page files and stretches were unfolded, and the seconds each took, so a
    slow turning of codes into names can say whether the time went to reading pages or to unfolding stretches."""

    def __init__(self) -> None:
        """Intention: nothing unfolded yet."""
        self.counts = {"pages": 0, "stretches": 0}
        self.seconds = {"pages": 0.0, "stretches": 0.0}

    def add(self, kind: str, seconds: float) -> None:
        """Intention: one more `kind` ("pages" or "stretches") unfolded, taking `seconds`."""
        self.counts[kind] = self.counts.get(kind, 0) + 1
        self.seconds[kind] = self.seconds.get(kind, 0.0) + float(seconds)

    def said(self) -> dict:
        """Intention: the tally so far as one plain dict (a stretch's seconds include any page it had to read)."""
        return {"pages_unfolded": self.counts["pages"], "page_seconds": round(self.seconds["pages"], 3),
                "stretches_unfolded": self.counts["stretches"],
                "stretch_seconds": round(self.seconds["stretches"], 3)}


def _timed(tally, kind: str, make):
    """Intention: `make` run with its seconds added to `tally` under `kind` (no tally, just run)."""
    if tally is None:
        return make
    import time

    def run():
        """Intention: the part made, its time counted."""
        began = time.perf_counter()
        try:
            return make()
        finally:
            tally.add(kind, time.perf_counter() - began)
    return run


class BookPages:
    """Intention: the book's pages in order - where each starts in the numbering, and the pieces they share."""

    def __init__(self, home) -> None:
        """Intention: the pages listed by the record's done.json under `home`, their pieces read in."""
        self.home = Path(home)
        done = read_json(self.home / "done.json", {})
        self.paths, self.starts, self.counts, self.pieces = [], [], [], []
        for name in sorted(done):
            page = read_json(self.home / done[name]["page"])
            count = page["signatures"]
            if not isinstance(count, int):
                raise ValueError(f"{done[name]['page']} holds its signatures whole; the small KG reads nests only")
            self.paths.append(self.home / done[name]["page"])
            self.starts.append(int(page["signatures_from"]))
            self.counts.append(int(count))
            self.pieces.extend(page.get("pieces") or [])
        self.total = (self.starts[-1] + self.counts[-1]) if self.starts else 0
        # Intention (BUILD_LOG 2790): what reading names has unfolded, counted.
        self.tally = UnfoldTally()

    def page_of(self, number: int) -> int:
        """Intention: which page holds signature `number`."""
        return bisect.bisect_right(self.starts, int(number)) - 1

    def nests(self, page: int) -> bytes:
        """Intention: a page's signatures as nests of pieces, unfolded (or as unfolded a moment ago)."""
        path = self.paths[page].with_suffix(".signatures")

        def make():
            """Intention: the page's nests unfolded, and what they weigh."""
            raw = book_bytes(path)
            return raw, len(raw) + 64
        return UNFOLDED.get(("nests", str(path)), _timed(getattr(self, "tally", None), "pages", make))

    def read_from(self, page: int, at: int, count: int) -> list:
        """Intention: `count` signatures of `page`, read from byte `at` of its nests."""
        raw, out, pieces = self.nests(page), [], self.pieces
        for _ in range(count):
            many, at = Varint.get(raw, at)
            parts = []
            for _each in range(many):
                number, at = Varint.get(raw, at)
                parts.append(pieces[number])
            out.append("".join(parts))
        return out

    def marks(self, page: int) -> list:
        """Intention: where each stretch of MARK signatures starts in a page's nests (found by stepping over them)."""
        raw, at, out = self.nests(page), 0, []
        for index in range(self.counts[page]):
            if index % MARK == 0:
                out.append(at)
            many, at = Varint.get(raw, at)
            for _each in range(many):
                _number, at = Varint.get(raw, at)
        return out


class Names:
    """Intention: signature number -> text and text -> number for the small KG, over the book and the built pages."""

    def __init__(self, home, folder) -> None:
        """Intention: the book under `home` (dehydrated/web_tagged) and the small KG's name pages in `folder`."""
        self.book = BookPages(home)
        self.folder = Path(folder)
        meta = read_json(self.folder / "names.json", {})
        self.built = int(meta.get("signatures", 0))
        self.hash_firsts = list(meta.get("hash_firsts") or [])
        self.sorted_firsts = list(meta.get("sorted_firsts") or [])
        self.page_marks = Pack(self.folder / "marks.pack") if (self.folder / "marks.pack").exists() else None
        self.by_hash = Pack(self.folder / "hash.pack") if (self.folder / "hash.pack").exists() else None
        self.by_text = Pack(self.folder / "sorted.pack") if (self.folder / "sorted.pack").exists() else None
        from warp2.store.small_kg.sorted_pages import SortedPages
        self.by_word = SortedPages(self.folder / "words.pack", meta.get("words") or {})
        self.extras = list(read_json(self.folder / "extras.json", []))
        self._extra_at = {text: at for at, text in enumerate(self.extras)}
        # Intention: signatures the book gained after the name pages were built, by text (few; read when opened).
        self._late: dict = {}
        if self.built < self.book.total:
            first = self.book.page_of(self.built)
            for page in range(max(first, 0), len(self.book.paths)):
                start = self.book.starts[page]
                for index, text in enumerate(self.book.read_from(page, 0, self.book.counts[page])):
                    if start + index >= self.built:
                        self._late.setdefault(text, start + index)

    # -- number -> text -----------------------------------------------------

    def _stretch(self, page: int, mark: int) -> list:
        """Intention: the texts of one stretch of MARK signatures of a page (unfolded once, kept a while)."""
        def make():
            """Intention: the stretch read from where its mark says it starts, and what its texts weigh."""
            if self.page_marks is not None and page < self.page_marks.parts:
                at = int(self.page_marks.values(page)[mark])
            else:
                at = self._marks_of(page)[mark]
            count = min(MARK, self.book.counts[page] - mark * MARK)
            texts = self.book.read_from(page, at, count)
            return texts, sum(len(t) for t in texts) + 64 * len(texts)
        return UNFOLDED.get(("stretch", str(self.book.paths[page]), mark),
                            _timed(getattr(self.book, "tally", None), "stretches", make))

    def _marks_of(self, page: int) -> list:
        """Intention: a page's marks found by stepping over it (a page the build did not mark), kept a while."""
        return UNFOLDED.get(("marks", str(self.book.paths[page])),
                            lambda: (self.book.marks(page), 8 * (self.book.counts[page] // MARK + 1)))

    def text(self, number: int) -> str:
        """Intention: the text of signature `number`."""
        number = int(number)
        page = self.book.page_of(number)
        index = number - self.book.starts[page]
        return self._stretch(page, index // MARK)[index % MARK]

    def of_code(self, code: int):
        """Intention: what a part's code stands for as text - None for nothing."""
        kind = Codes.kind(code)
        if kind == "nothing":
            return None
        if kind == "time":
            return Codes.time_text(code)
        if kind == "book":
            return self.text(Codes.number(code))
        return self.extras[Codes.number(code)]

    def of_codes(self, codes) -> list:
        """Intention: many codes as texts at once - each different code turned to text once (a column of one
        subject, one stamp or one run is one text), each stretch unfolded once."""
        codes = np.asarray(codes, dtype=np.int64)
        if not len(codes):
            return []
        different, where = np.unique(codes, return_inverse=True)
        # Intention (BUILD_LOG 2790): how many different codes the last call turned to text.
        self.last_different = int(len(different))
        texts = [self.of_code(code) for code in different.tolist()]
        return [texts[at] for at in where.ravel().tolist()]

    # -- text -> number -----------------------------------------------------

    def number(self, text):
        """Intention: the book's number for this text, or None when the book does not hold it."""
        if text is None:
            return None
        text = str(text)
        late = self._late.get(text)
        if late is not None:
            return late
        if self.by_hash is None or not self.hash_firsts:
            return None
        wanted = text_hash(text)
        pages = self.by_hash.parts // 2
        page = max(0, bisect.bisect_right(self.hash_firsts, wanted) - 1)
        while page > 0 and self.hash_firsts[page] == wanted:
            page -= 1
        while page < pages:
            hashes, numbers = self.by_hash.values(2 * page), self.by_hash.values(2 * page + 1)
            at = int(np.searchsorted(hashes, wanted, side="left"))
            while at < len(hashes) and int(hashes[at]) == wanted:
                if self.text(int(numbers[at])) == text:
                    return int(numbers[at])
                at += 1
            page += 1
            if at < len(hashes) or page >= pages or self.hash_firsts[page] != wanted:
                return None
        return None

    def code(self, text):
        """Intention: the code a part with this text has in the KG, or None when no fact could hold it."""
        if text is None:
            return 0
        text = str(text)
        timed = Codes.of_time_text(text)
        if timed is not None:
            return timed
        found = self.number(text)
        if found is not None:
            return Codes.book(found)
        at = self._extra_at.get(text)
        return Codes.extra(at) if at is not None else None

    def extra_code(self, text: str) -> int:
        """Intention: the code of an extra name, added (in this process) when new - for a fact the book cannot hold."""
        at = self._extra_at.get(text)
        if at is None:
            at = self._extra_at[text] = len(self.extras)
            self.extras.append(text)
        return Codes.extra(at)

    # -- a beginning of a text -> numbers ----------------------------------

    def _sorted_page(self, page: int) -> np.ndarray:
        """Intention: one page of numbers in the order of their texts."""
        return self.by_text.values(page)

    def _first_at_or_after(self, page: int, begin: str) -> int:
        """Intention: the place in a sorted page of the first text that is not before `begin`."""
        numbers = self._sorted_page(page)
        lo, hi = 0, len(numbers)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.text(int(numbers[mid])) < begin:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def beginning(self, begin: str) -> list:
        """Intention: the numbers of every signature whose text begins with `begin` (built pages and late ones)."""
        begin = str(begin)
        out = [number for text, number in self._late.items() if text.startswith(begin)]
        if self.by_text is None or not self.sorted_firsts:
            return out
        page = max(0, bisect.bisect_right(self.sorted_firsts, begin) - 1)
        at = self._first_at_or_after(page, begin)
        while page < self.by_text.parts:
            numbers = self._sorted_page(page)
            while at < len(numbers):
                if not self.text(int(numbers[at])).startswith(begin):
                    return out
                out.append(int(numbers[at]))
                at += 1
            page, at = page + 1, 0
        return out

    def extras_beginning(self, begin: str) -> list:
        """Intention: the codes of the extra names whose text begins with `begin`."""
        return [Codes.extra(at) for at, text in enumerate(self.extras) if text.startswith(str(begin))]

    def with_word(self, word: str) -> list:
        """Intention: codes of every name holding `word` as a whole word (any case) - the book's from the word pages,
        then the extra names and the names the book gained after the build (few, looked at as they are)."""
        word = str(word).lower()
        out = []
        if self.by_word.pack is not None:
            _hashes, numbers = self.by_word.find(text_hash(word), columns=(0, 1))
            out = [Codes.book(number) for number in numbers.tolist()]
        out += [Codes.extra(at) for at, text in enumerate(self.extras) if word in words_of(text)]
        out += [Codes.book(number) for text, number in self._late.items() if word in words_of(text)]
        return out

