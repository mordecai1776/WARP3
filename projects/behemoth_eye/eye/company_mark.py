# WARP3/projects/behemoth_eye/eye/company_mark.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/company_mark.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all, the
#              save line's "company_overlap");
#              projects/behemoth_eye/eye/tests/test_a_child_marks_its_company_reads.py.
#  Uses      : stdlib hashlib, os, time, pathlib.
#  Description:
#    BUILD_LOG 2986 (2026-12-15; Muse 3822/3824, Claude 1146): a second
#    train_pairs child re-reading the same company pairs is a different
#    question from repeats inside one child (read_again), so it is filed
#    apart. Nothing in a child outlived it, so the overlap could not be
#    counted. Each child now keeps one small mark of its company reads - a
#    FIXED-size bit field (Muse 3824 leaned fixed; fixed compares the same
#    way across children), each pair name set as a few hashed bits - in
#    company_marks/ beside the Eye, kept, never deleted. On each save the
#    child counts how many of its company reads are probably in the newest
#    earlier child's mark. It may over-count (two names sharing bits) and
#    never under-counts; the line says so on its face and files the mark's
#    size and how full each mark is, so a reader can tell how big the
#    over-count could be.
#  User intention (Andrew, 2026-10-25): concept pairs are saved and retrained,
#    not thrown away - this measures whether the same company comes back.
# ============================================================================
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

# Intention: the folder beside the Eye the marks are kept in.
FOLDER = "company_marks"
# Intention (Muse 3824): one size for every child, 2**20 bits (128 KB); with ~15,000 pairs and 3 bits each,
# a name not read before is counted as read before about 1 time in 13,000.
BITS = 1 << 20
HASHES = 3
# Intention: what the count is, on its face (Muse 3824: "not a bare number that later gets read as exact").
IS = "probably read before by the earlier child - may over-count, never under-count"
# Intention: this process's own mark name - its pid and when it started, so a reused pid is a new mark.
OWN = f"{os.getpid()}_{int(time.time())}"


class BitMark:
    """One child's company reads as a fixed-size bit field."""

    def __init__(self, data: bytes | None = None) -> None:
        """Intention: an empty mark, or one read back from its file (a wrong-size file is treated as empty)."""
        raw = bytes(data or b"")
        self.bits = bytearray(raw) if len(raw) == BITS // 8 else bytearray(BITS // 8)

    @staticmethod
    def places(name: str) -> list:
        """Intention: the HASHES bit places a pair name sets - the same for every child."""
        digest = hashlib.blake2b(str(name).encode("utf-8"), digest_size=4 * HASHES).digest()
        return [int.from_bytes(digest[4 * i:4 * i + 4], "little") % BITS for i in range(HASHES)]

    def add(self, name: str) -> None:
        """Intention: the name's bits are set."""
        for at in self.places(name):
            self.bits[at >> 3] |= 1 << (at & 7)

    def has(self, name: str) -> bool:
        """Intention: True when every one of the name's bits is set - probably added, never a miss."""
        return all(self.bits[at >> 3] & (1 << (at & 7)) for at in self.places(name))

    def filled(self) -> int:
        """Intention (Muse 3824): how many bits are set, filed beside the count so its over-count can be judged."""
        return sum(bin(byte).count("1") for byte in self.bits if byte)


class CompanyMark:
    """The kept marks beside the Eye: this child's is written, the newest earlier child's is compared."""

    def __init__(self, home, own: str = OWN) -> None:
        """Intention: the marks live in the Eye's folder; `own` names this child's mark."""
        self.folder = Path(home) / FOLDER
        self.own = str(own)

    def earlier(self):
        """Intention: the newest mark that is not this child's, or None when there is none yet. A folder that cannot
        be read raises; file_and_compare puts why on the save's line."""
        others = [p for p in self.folder.glob("*.bits") if p.stem != self.own]
        return max(others, key=lambda p: p.stat().st_mtime) if others else None

    def file_and_compare(self, names) -> dict:
        """Intention: this child's company reads are kept as its mark, then counted against the newest earlier
        child's mark. Gives the line's "company_overlap"; never raises - the save does not fail for it."""
        names = set(names or ())
        mine = BitMark()
        for name in names:
            mine.add(name)
        line = {"is": IS, "child": self.own, "of_company_reads": len(names), "mark_bits": BITS,
                "hashes": HASHES, "mine_filled": mine.filled()}
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            # Intention: the earlier mark is chosen before this child's is written, so it is never compared to itself.
            other = self.earlier()
            path = self.folder / f"{self.own}.bits"
            temp = path.with_suffix(".tmp")
            temp.write_bytes(bytes(mine.bits))
            os.replace(temp, path)
        except OSError as why:
            line["error"] = f"{type(why).__name__}: {why}"
            return line
        if other is None:
            line.update(with_child=None, probably_read_before=None, note="no earlier child's mark yet")
            return line
        theirs = BitMark(other.read_bytes())
        line.update(with_child=other.stem, their_filled=theirs.filled(),
                    probably_read_before=sum(1 for name in names if theirs.has(name)))
        return line
