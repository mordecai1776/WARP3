# WARP2/warp2/record/evidence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/evidence.py
#  Used by   : warp2/record/journal.py (anything too big to sit in an entry is
#              put here and referred to by digest), warp2/record/receipts.py.
#  Uses      : warp2/util.py (canonical, sha256_hex, atomic_write_bytes,
#              ensure_dir); stdlib zlib.
#  Description:
#    The payload lane. Stores the thing itself — exactly, compressed, addressed
#    by the digest of its content — so the actions lane can stay a record of
#    what happened rather than a copy of what was handled.
#  User intention (Andrew):
#    Dehydrated Complete Preservation, under Clean: nothing is deleted, content
#    comes back byte-identical, and the same content stored twice costs once.
#    This is also the answer to a measured WARP defect — 399,128 tags at ~1.7 KB
#    each, because every tag carried its own copy of boilerplate instead of a
#    reference to one stored copy.
# ============================================================================
from __future__ import annotations

import zlib
from pathlib import Path

from warp2.util import (atomic_write_bytes, canonical, encode_exact, ensure_dir,
                        sha256_hex)


class EvidenceCorruption(RuntimeError):
    """Stored bytes no longer match the digest they are filed under.

    Intention: a silent mismatch would let a corrupted payload be read back as
    if it were the original. The read refuses instead, and names the digest.
    """


class Evidence:
    """Content-addressed storage for anything too big to inline in an entry.

    Intention: one store, one addressing scheme, one place that knows how bytes
    are laid out on disk. The digest IS the name, so identical content is
    naturally stored once and a reference can be verified without trusting the
    filename.
    """

    def __init__(self, root: Path, level: int = 6) -> None:
        """Intention: open the evidence folder (made if missing) and set the compression level."""
        # Intention: `level` is the compression effort. It is a setting rather
        # than a constant because the right trade depends on what is being
        # stored — code compresses hard, an already-compressed model file does
        # not — and a fixed 6 would be a magic number.
        self.root = ensure_dir(Path(root))
        self.level = level

    # Intention: two-character fan-out. Directories with hundreds of thousands
    # of entries are slow to list on every filesystem WARP has run on, and
    # WARP's own lock directory reached 37,983 files in one flat folder.
    def _path(self, digest: str) -> Path:
        return self.root / digest[:2] / f"{digest}.z"

    # Intention: turn a value into the exact bytes that will be preserved. A
    # str or bytes is stored as itself; anything else is stored as its one
    # canonical form, so a structure round-trips to the same text it hashed as.
    @staticmethod
    def _raw(value: object) -> bytes:
        if isinstance(value, bytes):
            return value
        if isinstance(value, str):
            return value.encode("utf-8")
        # THE EXACTNESS GATE, ON THE WAY IN. Intention: this store's whole
        # promise is that what comes out is what went in. A tuple that comes
        # back a list, or a non-string key that comes back a string, breaks
        # that promise silently — so the divergence is named and refused here
        # rather than discovered by whoever restores it.
        return encode_exact(value)

    def put(self, value: object) -> str:
        """Store a value and return the digest that addresses it.

        Intention: idempotent by construction — storing the same content twice
        writes once and returns the same address. That is what makes referring
        to evidence cheap enough to do always.
        """
        raw = self._raw(value)
        digest = sha256_hex(raw)
        path = self._path(digest)
        if not path.exists():
            atomic_write_bytes(path, zlib.compress(raw, self.level))
        return digest

    def has(self, digest: str) -> bool:
        """Intention: is a blob with this digest already stored."""
        return self._path(digest).exists()

    def get(self, digest: str) -> bytes:
        """Return the exact bytes stored under a digest, or refuse.

        Intention: the digest is re-checked on the way out. Preservation that is
        not verified on read is a promise, not a guarantee.
        """
        path = self._path(digest)
        if not path.exists():
            raise KeyError(digest)
        raw = zlib.decompress(path.read_bytes())
        if sha256_hex(raw) != digest:
            raise EvidenceCorruption(f"stored bytes do not match digest {digest}")
        return raw

    def text(self, digest: str) -> str:
        """Intention: a stored blob read back as text; bad bytes are replaced, not raised."""
        return self.get(digest).decode("utf-8", "replace")

    # Intention: a reference is what an entry carries INSTEAD of the payload.
    # It says where the thing is, how big it was, and enough of it to recognise
    # without fetching — so reading the record with the eyes still works.
    def reference(self, value: object, preview_chars: int = 256) -> dict:
        raw = self._raw(value)
        digest = self.put(raw)
        return {
            "evidence": digest,
            "bytes": len(raw),
            # Intention: WHAT WAS STORED, so what comes back out is the same
            # kind of thing that went in. Without this a replayed step handed
            # its caller the JSON text of a dict, which reads as a value right
            # up until somebody calls .get on it. Found on the first real run.
            "shape": "bytes" if isinstance(value, bytes) else
                     ("text" if isinstance(value, str) else "json"),
            "preview": raw[:preview_chars].decode("utf-8", "replace"),
        }

    # Intention: the store's own weight, so the cost of preservation is a number
    # somebody can look at rather than a surprise found later at 105 GB.
    def weight(self) -> dict:
        count = 0
        stored = 0
        for path in self.root.rglob("*.z"):
            count += 1
            stored += path.stat().st_size
        return {"items": count, "stored_bytes": stored}
