# WARP2/projects/behemoth_eye/eye/held_small/book.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/book.py
#  Used by   : eye/held_small/pair_form.py, eye/held_small/whole.py,
#              eye/held_small/tests/.
#  Uses      : eye/held_small/forms.py (Forms); numpy; (stdlib) hashlib,
#              sqlite3, pathlib.
#  Description:
#    THE TENSOR BOOK: EACH DISTINCT TENSOR KEPT ONCE. A tensor's tag is the
#    hash of its kind, shape and values, so the same tensor from any pair is
#    the same tag and is written only the first time. The values are added to
#    one of the book's pages (the page is named by the tag's first byte, so
#    no page size is set anywhere); the index says, for each tag, its page,
#    place, kind, shape, the form it is kept in and the tags that form leans
#    on. Reading a tag gives the same tensor back, bit for bit.
#  User intention (Andrew, 2026-11-11): storing the models "As dehydrated
#    tokens ... In the same way and function"; 2026-11-10 18:30: tags "nests
#    of tags", signatures kept once. BUILD_LOG 1535; BUILD_LOG 1537 (a tensor of no
#    dimensions is read back with none).
# ============================================================================
"""The tensor book: each distinct tensor kept once, read back exactly by its tag."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import numpy as np

from .forms import Forms

SCHEMA = ("CREATE TABLE IF NOT EXISTS tensor (tag BLOB PRIMARY KEY, page TEXT NOT NULL, place INTEGER NOT NULL, "
          "bytes INTEGER NOT NULL, dtype TEXT NOT NULL, shape TEXT NOT NULL, form INTEGER NOT NULL, needs BLOB NOT NULL) "
          "WITHOUT ROWID")


def tag_of(values: np.ndarray) -> bytes:
    """Intention: the tag of a tensor - its kind, shape and values, and nothing else."""
    head = f"{values.dtype.str}|{','.join(map(str, values.shape))}|".encode()
    return hashlib.blake2b(head + np.ascontiguousarray(values).tobytes(), digest_size=16).digest()


class TensorBook:
    """Intention: every distinct tensor once, on pages, found by its tag."""

    def __init__(self, home) -> None:
        """Intention: the book's folder; its index is opened (made the first time)."""
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.forms = Forms()
        self.index = sqlite3.connect(self.home / "index.sqlite3")
        self.index.execute(SCHEMA)
        self.kept_again = 0
        self.kept_new = 0
        self.open_pages = {}
        self.where = None

    def _where(self) -> dict:
        """Intention: the whole index in memory, read once - looking a tag up on disk each time was most of the load
        time (BUILD_LOG 1539: 9.2 of 11.8 seconds for 200 pairs)."""
        if self.where is None:
            self.where = {row[0]: row[1:] for row in self.index.execute(
                "SELECT tag, page, place, bytes, dtype, shape, form, needs FROM tensor")}
        return self.where

    def _page(self, name: str):
        """Intention: a page, opened once and kept open while the book is."""
        if name not in self.open_pages:
            (self.home / name).touch()
            self.open_pages[name] = (self.home / name).open("r+b")
        return self.open_pages[name]

    def has(self, tag: bytes) -> bool:
        """Intention: whether this tensor is already kept."""
        return tag in self._where()

    def put(self, values: np.ndarray, form: int = 0, needs: tuple = ()) -> bytes:
        """Intention: the tensor's tag; its values are written only if no tensor with this tag is kept yet."""
        values = np.ascontiguousarray(values).reshape(np.shape(values))  # a tensor of no dimensions keeps none
        tag = tag_of(values)
        if self.has(tag):
            self.kept_again += 1
            return tag
        kept = self.forms.of(form).pack(values, [self.get(n) for n in needs])
        name = f"page-{tag[:1].hex()}.bin"
        out = self._page(name)
        place = out.seek(0, 2)
        out.write(kept)
        row = (name, place, len(kept), values.dtype.str, ",".join(map(str, values.shape)), int(form), b"".join(needs))
        self.index.execute("INSERT INTO tensor VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (tag,) + row)
        self._where()[tag] = row
        self.kept_new += 1
        return tag

    def get(self, tag: bytes) -> np.ndarray:
        """Intention: the tensor for a tag, exactly as it was put; a tag the book does not hold is said."""
        row = self._where().get(tag)
        if row is None:
            raise KeyError(f"the tensor book holds no tensor {tag.hex()}")
        page, place, size, dtype, shape, form, needs = row
        src = self._page(page)
        src.seek(place)
        kept = src.read(size)
        shape = tuple(int(n) for n in shape.split(",")) if shape else ()
        leaned = [self.get(needs[i:i + 16]) for i in range(0, len(needs), 16)]
        return self.forms.of(form).unpack(kept, dtype, shape, leaned)

    def save(self) -> None:
        """Intention: the pages and the index on disk."""
        for page in self.open_pages.values():
            page.flush()
        self.index.commit()

    def size(self) -> int:
        """Intention: what the whole book takes on disk, in bytes."""
        self.save()
        return sum(p.stat().st_size for p in self.home.iterdir() if p.is_file())

    def count(self) -> int:
        """Intention: how many distinct tensors are kept."""
        return len(self._where())

    def close(self) -> None:
        """Intention: saved and let go."""
        self.save()
        for page in self.open_pages.values():
            page.close()
        self.open_pages = {}
        self.where = None

    def _where(self) -> dict:
        """Intention: the whole index in memory, read once - looking a tag up on disk each time was most of the load
        time (BUILD_LOG 1539: 9.2 of 11.8 seconds for 200 pairs)."""
        if self.where is None:
            self.where = {row[0]: row[1:] for row in self.index.execute(
                "SELECT tag, page, place, bytes, dtype, shape, form, needs FROM tensor")}
        return self.where
        self.index.close()
