# WARP2/warp2/tags/dehydrated/book.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/book.py
#  Used by   : warp2/tags/dehydrated/{entry_form,segment_writer,segment_reader,whole_lane}.py.
#  Uses      : warp2/util.py (atomic_write_bytes); (stdlib) json, pathlib.
#  Description:
#    The one book of the whole lane: every signature once, every web form once,
#    every web tag once (BUILD_LOG 1504: a web form with some of its places
#    filled, made the second time the same filling is seen). BUILD_LOG 1505:
#    a page holds its signatures as nests of pieces kept once (nests.py), so
#    no text is kept whole; pages written before are read as they were.
#    Each has a number - its place in the book - and entries point at those
#    numbers. The book only grows. What each segment added is written as its
#    own page (book-NNNN.json) when that segment is done, so a run stopped part
#    way keeps every page written before it and carries on from there.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""Every signature and every web form of the lane, kept once."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.util import atomic_write_bytes


class Book:
    """Intention: signatures and web forms by number; new ones noted until their page is written."""

    def __init__(self, reading: bool = False) -> None:
        """Intention: an empty book. A book opened only for reading (BUILD_LOG 1565) keeps what each number stands
        for and not the way back from a thing to its number - which only a writer asks for, and which was half of
        what the whole book held in memory (712 MB measured on the real lane)."""
        self.reading = bool(reading)
        self.signatures: list = []
        self.forms: list = []
        self.web_tags: list = []
        self._signature_at: dict = {}
        self._form_at: dict = {}
        self._web_tag_at: dict = {}
        from warp2.tags.dehydrated.nests import Nests
        self.nests = Nests()
        self._new = [0, 0, 0, 0]

    def signature(self, value: str) -> int:
        """Intention: the number of this signature, added if it is new."""
        at = self._signature_at.get(value)
        if at is None:
            at = self._signature_at[value] = len(self.signatures)
            self.signatures.append(value)
        return at

    def form(self, written: str) -> int:
        """Intention: the number of this web form, added if it is new."""
        at = self._form_at.get(written)
        if at is None:
            at = self._form_at[written] = len(self.forms)
            self.forms.append(written)
        return at

    def web_tag(self, form: int, fixed: tuple) -> int:
        """Intention (BUILD_LOG 1504): the number of this web tag - a web form with some of its places filled - added
        if it is new."""
        key = (int(form), tuple((int(place), int(value)) for place, value in fixed))
        at = self._web_tag_at.get(key)
        if at is None:
            at = self._web_tag_at[key] = len(self.web_tags)
            self.web_tags.append(key)
        return at

    def page(self) -> dict:
        """Intention: what was added since the last page, and where it starts."""
        return {"signatures_from": self._new[0], "signatures": len(self.signatures) - self._new[0],
                "pieces_from": self._new[3], "pieces": self.nests.pieces[self._new[3]:],
                "forms_from": self._new[1], "forms": self.forms[self._new[1]:],
                "web_tags_from": self._new[2], "web_tags": len(self.web_tags) - self._new[2]}

    def _web_tags_raw(self) -> bytes:
        """Intention (BUILD_LOG 1504): the web tags added since the last page as whole numbers in as few bytes as they
        need - measured on 10 real segments, 2.09 MB this way against 5.91 MB written as text."""
        from warp2.tags.dehydrated.varint import Varint
        raw = bytearray()
        for form, fixed in self.web_tags[self._new[2]:]:
            Varint.put(form, raw)
            Varint.put(len(fixed), raw)
            for place, value in fixed:
                Varint.put(place, raw)
                Varint.put(value, raw)
        return bytes(raw)

    def write_page(self, path: Path) -> int:
        """Intention: the new part written as one page; its size in bytes."""
        nests = bytearray()
        self.nests.write(self.signatures[self._new[0]:], nests)
        raw = json.dumps(self.page(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        tags = self._web_tags_raw()
        if tags:
            atomic_write_bytes(Path(path).with_suffix(".web_tags"), tags)
        atomic_write_bytes(Path(path).with_suffix(".signatures"), bytes(nests))
        atomic_write_bytes(Path(path), raw)
        self._new = [len(self.signatures), len(self.forms), len(self.web_tags), len(self.nests.pieces)]
        return len(raw) + len(tags) + len(nests)

    def forget_new(self) -> None:
        """Intention: what was added since the last page is dropped (a segment that did not read back the same)."""
        for value in self.signatures[self._new[0]:]:
            del self._signature_at[value]
        for written in self.forms[self._new[1]:]:
            del self._form_at[written]
        for key in self.web_tags[self._new[2]:]:
            del self._web_tag_at[key]
        del self.signatures[self._new[0]:]
        del self.forms[self._new[1]:]
        del self.web_tags[self._new[2]:]
        self.nests.forget_from(self._new[3])

    def read_page(self, path: Path) -> None:
        """Intention: one page read in after the pages before it; a page out of order is refused."""
        page = json.loads(Path(path).read_text(encoding="utf-8"))  # fault: ok a page that cannot be read raises and stops the run
        if page["signatures_from"] != len(self.signatures) or page["forms_from"] != len(self.forms):
            raise ValueError(f"{Path(path).name} does not follow the pages before it")
        if int(page.get("web_tags_from", len(self.web_tags))) != len(self.web_tags):
            raise ValueError(f"{Path(path).name} does not follow the pages before it")
        signatures = page["signatures"]
        if isinstance(signatures, int):
            # Intention (BUILD_LOG 1505): a page that holds its signatures as nests of pieces (nests.py).
            if int(page.get("pieces_from", 0)) != len(self.nests.pieces):
                raise ValueError(f"{Path(path).name} does not follow the pages before it")
            if self.reading:
                self.nests.pieces.extend(page.get("pieces") or [])
            else:
                for text in page.get("pieces") or []:
                    self.nests.piece(text)
            signatures = self.nests.read(Path(path).with_suffix(".signatures").read_bytes(), signatures)
        if self.reading:
            self.signatures.extend(signatures)
            self.forms.extend(page["forms"])
        else:
            for value in signatures:
                self.signature(value)
            for written in page["forms"]:
                self.form(written)
        count = int(page.get("web_tags") or 0)
        if count:
            from warp2.tags.dehydrated.varint import Varint
            raw, at = Path(path).with_suffix(".web_tags").read_bytes(), 0
            for _ in range(count):
                form, at = Varint.get(raw, at)
                many, at = Varint.get(raw, at)
                fixed = []
                for _each in range(many):
                    place, at = Varint.get(raw, at)
                    value, at = Varint.get(raw, at)
                    fixed.append((place, value))
                if self.reading:
                    self.web_tags.append((form, tuple(fixed)))
                else:
                    self.web_tag(form, tuple(fixed))
        self._new = [len(self.signatures), len(self.forms), len(self.web_tags), len(self.nests.pieces)]
