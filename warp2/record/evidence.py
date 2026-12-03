# WARP3/warp2/record/evidence.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/evidence.py
#  Used by   : warp2/record/journal.py (anything too big to sit in an entry is
#              put here and referred to by digest), warp2/record/receipts.py.
#  Uses      : warp2/util.py (canonical, sha256_hex, atomic_write_bytes,
#              ensure_dir); warp2/record/evidence_small.py (a payload in the
#              warp's own dehydrated form); stdlib zlib (only to read the
#              payloads kept before BUILD_LOG 2381).
#  Description:
#    The payload lane. Stores the thing itself — exactly, dehydrated, addressed
#    by the digest of its content — so the actions lane can stay a record of
#    what happened rather than a copy of what was handled.
#    BUILD_LOG 2381: NOTHING GOES IN UNLESS IT IS DEHYDRATED. A new payload is
#    written as <digest>.part - the warp's own dehydrated form, read back
#    before it is written (evidence_small.py); one that does not read back the
#    same is refused. Payloads kept before, as <digest>.z (zlib), are still
#    read; none is written that way any more.
#    BUILD_LOG 2387: a payload with no file of its own here is read from the
#    state's corpus of shared parts (evidence_behind.py) when that holds it.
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

    # Intention (BUILD_LOG 2381): the two forms a payload can be found in - the warp's own dehydrated part (every
    # payload written from now on), and zlib (payloads kept before, read until the upkeep has taken them over).
    SMALL = ".part"
    OLD = ".z"

    def __init__(self, root: Path, level: int = 6) -> None:
        """Intention: open the evidence folder (made if missing). `level` was the zlib effort; nothing is written
        with zlib any more (BUILD_LOG 2381), and it is kept so callers that pass it still open the store."""
        self.root = ensure_dir(Path(root))
        self.level = level
        # Intention (BUILD_LOG 2387): the state's corpus behind this folder, asked only for a payload whose own file
        # is not here (warp2/record/evidence_behind.py) - opened at the first such asking, not before.
        self._behind = None

    # Intention: two-character fan-out. Directories with hundreds of thousands
    # of entries are slow to list on every filesystem WARP has run on, and
    # WARP's own lock directory reached 37,983 files in one flat folder.
    def _path(self, digest: str) -> Path:
        """Intention: where a payload is written - its dehydrated form, under the first two characters of its digest."""
        return self.root / digest[:2] / f"{digest}{self.SMALL}"

    def _old_path(self, digest: str) -> Path:
        """Intention: where a payload kept before BUILD_LOG 2381 is - the same place, in the zlib form."""
        return self.root / digest[:2] / f"{digest}{self.OLD}"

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
        # Intention (BUILD_LOG 2381): the door. A payload is dehydrated and read back before it is written; one
        # that does not come back the same raises and nothing is written. A payload already here, in either form,
        # is not written again.
        # (BUILD_LOG 2387) Only this folder is asked here, not the corpus behind it: opening the corpus on every
        # new payload would put its cost on the store's write path.
        if not self._here(digest):
            from warp2.record.evidence_small import kept
            atomic_write_bytes(self._path(digest), kept(digest, raw))
        return digest

    def has(self, digest: str) -> bool:
        """Intention: is a blob with this digest already stored - in the dehydrated form, the form kept before, or
        (BUILD_LOG 2387) in the state's corpus behind this folder."""
        return self._here(digest) or self._from_behind(digest) is not None

    def _here(self, digest: str) -> bool:
        """Intention: whether the payload has a file of its own in this folder, in either form."""
        return self._path(digest).exists() or self._old_path(digest).exists()

    def _stored(self, digest: str) -> bytes:
        """Intention: the payload as it reads from disk, from whichever form it is in; a dehydrated file that
        cannot be read as one is corruption, named by its digest."""
        path = self._path(digest)
        if path.exists():
            from warp2.record.evidence_small import back
            try:
                return back(path.read_bytes())
            except Exception as exc:  # Intention: whatever the reader raised, the caller is told the payload is corrupt
                raise EvidenceCorruption(f"stored bytes under digest {digest} cannot be read as its dehydrated "
                                         f"form: {type(exc).__name__}: {exc}") from exc
        old = self._old_path(digest)
        if old.exists():
            return zlib.decompress(old.read_bytes())
        held = self._from_behind(digest)
        if held is None:
            raise KeyError(digest)
        return held

    def _from_behind(self, digest: str) -> bytes | None:
        """Intention (BUILD_LOG 2387): a payload with no file of its own here, read from the state's corpus of shared
        parts when that holds it; None when it does not. `get` checks its digest like any other."""
        if self._behind is None:
            from warp2.record.evidence_behind import Behind
            self._behind = Behind(self.root)
        return self._behind.payload(digest)

    def get(self, digest: str) -> bytes:
        """Return the exact bytes stored under a digest, or refuse.

        Intention: the digest is re-checked on the way out. Preservation that is
        not verified on read is a promise, not a guarantee.
        """
        raw = self._stored(digest)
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
        dehydrated = 0
        for path in self.root.rglob("*"):
            if path.suffix not in (self.SMALL, self.OLD):
                continue
            count += 1
            stored += path.stat().st_size
            dehydrated += path.suffix == self.SMALL
        # Intention (BUILD_LOG 2381): how many are in the warp's own form, so what is still zlib is a number.
        return {"items": count, "stored_bytes": stored, "dehydrated_items": dehydrated}
