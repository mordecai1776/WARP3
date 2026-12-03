# WARP3/warp2/store/small_kg/reuse.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/reuse.py
#  Used by   : warp2/store/small_kg/build.py (Keeper: each column kept by
#              function, or taken whole from the build in use when that build
#              already kept the very same column).
#  Uses      : warp2/store/small_kg/pack.py (Pack), warp2/store/small_kg/layout.py,
#              warp2/equation_book/keep.py (values_back, for the first index),
#              warp2/record/stop.py (runtime_dir); numpy, hashlib.
#  Description:
#    A NEW BUILD KEEPS ONLY WHAT IS NEW. Each build of the small KG keeps by
#    function every column of every page again (BUILD_LOG 2194: 5,752 s, the
#    rows pack alone 2,700 s), yet measured between the last two builds
#    171,896 of 172,634 row parts came out byte for byte the same - the old
#    facts keep their numbers and parts when a segment is folded in. So each
#    column is named by a checksum of its numbers; the build in use is indexed
#    by that checksum (which part of which pack kept it, and a checksum of the
#    kept bytes); a column whose checksum is in the index is taken from the old
#    pack instead of being kept again, once the kept bytes' own checksum shows
#    they are the bytes the index saw (the bytes were read back and compared
#    when they were first kept). The index is a cache, written plainly in the
#    runtime folder under the build's name (as the edge's keys note is); when
#    it is missing it is made once from the old packs, unfolding each part.
#  User intention (Andrew, 2026-11-15 13:26): "it's a growing system." Relayed
#    view (Muse 2198, Grok 718): build only the new part, the sealed part
#    proven unchanged by its checksum.
# ============================================================================
"""Columns the build in use already kept, found by checksum and taken whole."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from warp2.store.small_kg.pack import Pack

# Intention: the index's file name, under runtime_dir()/small_kg/<build>.
INDEX = "kept_index.npz"


def raw_hash(column) -> bytes:
    """Intention: a column's checksum - its numbers as 64-bit whole numbers, in order (the length is in the bytes)."""
    values = np.ascontiguousarray(np.asarray(column, dtype=np.int64).ravel())
    return hashlib.blake2b(values.tobytes(), digest_size=16).digest()


def kept_hash(kept: bytes) -> bytes:
    """Intention: the checksum of a column's kept bytes, as written in a pack."""
    return hashlib.blake2b(kept, digest_size=16).digest()


def index_path(build_name: str) -> Path:
    """Intention: where a build's index of kept columns is cached."""
    from warp2.record.stop import runtime_dir
    return runtime_dir() / "small_kg" / build_name / INDEX


def _parts_of(path: Path):
    """Intention: each part's kept bytes of a pack, in order, one part at a time (a pack can be hundreds of MB and
    the machine is often short of memory)."""
    pack = Pack(path)
    try:
        for number in range(pack.parts):
            yield number, pack.kept(number)
    finally:
        pack.close()


class KeptIndex:
    """Intention: column checksum -> (pack, part, kept bytes' checksum), saved and loaded as one plain file."""

    def __init__(self, entries: dict | None = None) -> None:
        """Intention: the index's entries (raw checksum -> (pack name, part number, kept checksum))."""
        self.entries = entries if entries is not None else {}

    def save(self, path: Path) -> None:
        """Intention: the index written plainly (a cache), moved into place only when whole."""
        path.parent.mkdir(parents=True, exist_ok=True)
        names = sorted({where[0] for where in self.entries.values()})
        at = {name: number for number, name in enumerate(names)}
        raws = list(self.entries)
        temp = path.with_name(path.stem + ".writing.npz")
        np.savez(temp, raw=np.frombuffer(b"".join(raws), dtype=np.uint8).reshape(-1, 16),
                 kept=np.frombuffer(b"".join(self.entries[r][2] for r in raws), dtype=np.uint8).reshape(-1, 16),
                 pack=np.asarray([at[self.entries[r][0]] for r in raws], dtype=np.int32),
                 part=np.asarray([self.entries[r][1] for r in raws], dtype=np.int64),
                 names=np.asarray(names if names else [""]))
        temp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "KeptIndex":
        """Intention: the index read back from its file."""
        with np.load(path) as saved:
            names = [str(n) for n in saved["names"]]
            raw, kept, pack, part = saved["raw"], saved["kept"], saved["pack"].tolist(), saved["part"].tolist()
            return cls({raw[i].tobytes(): (names[pack[i]], part[i], kept[i].tobytes()) for i in range(len(pack))})

    @classmethod
    def of_packs(cls, folder: Path, say=print) -> "KeptIndex":
        """Intention: the index made from a build's packs by unfolding every part that is a column of numbers
        (parts that are runs of bytes are left out)."""
        from warp2.equation_book.keep import values_back
        entries = {}
        for path in sorted(Path(folder).glob("*.pack")):
            for number, kept in _parts_of(path):
                try:
                    column = values_back(kept)
                except ValueError:
                    continue
                entries.setdefault(raw_hash(column), (path.name, number, kept_hash(kept)))
            say(f"reuse: {path.name} indexed, {len(entries):,} columns so far")
        return cls(entries)

    @classmethod
    def of_new_build(cls, folder: Path, made: dict) -> "KeptIndex":
        """Intention: the index of a build just written - each part's kept checksum matched to the column checksum
        the build kept it from (`made`: kept checksum -> raw checksum)."""
        entries = {}
        for path in sorted(Path(folder).glob("*.pack")):
            for number, kept in _parts_of(path):
                raw = made.get(kept_hash(kept))
                if raw is not None:
                    entries.setdefault(raw, (path.name, number, kept_hash(kept)))
        return cls(entries)


class KeptBefore:
    """Intention: the build in use, asked for a column's kept bytes by the column's checksum."""

    def __init__(self, folder: Path, index: KeptIndex) -> None:
        """Intention: the old build's folder and its index; packs opened only when first asked."""
        self.folder = Path(folder)
        self.index = index
        self._packs: dict = {}
        self.taken = 0
        self.refused = 0

    @classmethod
    def of(cls, store_dir, say=print):
        """Intention: the build in use with its index (cached, else made once from its packs); None when there is
        no build in use or its folder is gone."""
        from warp2.store.small_kg.layout import build_folder, current_build
        name = current_build(store_dir)
        folder = build_folder(store_dir, name) if name else None
        if folder is None or not folder.is_dir():
            return None
        path = index_path(name)
        if path.is_file():
            try:
                index = KeptIndex.load(path)
                say(f"reuse: {len(index.entries):,} columns of {name} indexed (cached)")
                return cls(folder, index)
            except (OSError, ValueError, KeyError):
                say(f"reuse: the cached index of {name} could not be read; making it again")
        index = KeptIndex.of_packs(folder, say)
        try:
            index.save(path)
        except OSError:
            pass
        return cls(folder, index)

    def kept(self, raw: bytes):
        """Intention: the kept bytes of the column with checksum `raw` from the old build, when it kept it and the
        bytes are still the ones indexed; None otherwise."""
        found = self.index.entries.get(raw)
        if found is None:
            return None
        name, number, wanted = found
        try:
            pack = self._packs.get(name) or self._packs.setdefault(name, Pack(self.folder / name))
            kept = pack.kept(int(number))
        except (OSError, ValueError, IndexError):
            self.refused += 1
            return None
        if kept_hash(kept) != wanted:
            self.refused += 1
            return None
        self.taken += 1
        return kept

    def close(self) -> None:
        """Intention: the old packs let go (Windows will not remove an open file)."""
        for pack in self._packs.values():
            pack.close()
        self._packs = {}
