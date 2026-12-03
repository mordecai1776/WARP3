# WARP3/warp2/seed/carried.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/carried.py
#  Used by   : warp2/seed/grow.py (SeedGrower.turn - every turn, grown or not),
#              warp2/seed/start.py (Start.run - planted into a new warp),
#              warp2/seed/publish.py (SeedNotes - what the seed carries),
#              warp2/seed/tests/test_the_seed_carries_the_whole_eye_and_public_kg.py.
#  Uses      : warp2/share/home.py (ShareHome - this machine's feed and name),
#              warp2/share/trust.py (MachineKey, Peers, TRUSTED, fingerprint),
#              warp2/record/kept_file.py (read_kept, write_kept),
#              warp2/record/swallowed.py (noted); cryptography (Ed25519);
#              (stdlib) hashlib, json, os, sqlite3, time, pathlib.
#  Description:
#    THE SEED CARRIES THE WHOLE EYE AND THE WHOLE PUBLIC KG (BUILD_LOG 2243).
#    Beside warp_seed.zip, in the seed folder (APEX/WARP3_SEED):
#      eye/        every file of state/models/eye, nothing left out - the
#                  pairs and their small forms, the tensor books, the
#                  concept web, the hierarchy, all of it.
#      public_kg/  this machine's whole public feed (share/feeds/<machine>/):
#                  every signed chunk, its note, its key.
#      carried.json  each file's size and sha256, signed by the maker's key
#                  (the same key the seed's card names).
#    A file is copied again only when its size or change time moved since
#    the last carry, and its sha256 is taken from the very bytes copied. A
#    file that moved while it was copied is copied again. A tensor book (a
#    folder holding index.sqlite3) is copied last, while its write lock is
#    held the way its own writers take it, so its pages, its index (copied
#    under that lock) and the pairs' small forms that point into
#    it are of one moment.
#    (BUILD_LOG 2244, Andrew 2026-11-25 08:24: "what is holding on to useless
#    data"): the CURRENT Eye, so not what lies beside it unused - the pages
#    retired beside its tensor books (pages_retired/, kept in the warp) and the
#    temporary files a save was cut off in (own_temporary.py) are not carried.
#    A copy whose file is no longer in the Eye is let go: the seed is a copy,
#    and the warp itself keeps what it let go (kept-back books). Before, such
#    copies were moved into _not_current/ - the Eye on disk again (17.9 GB).
#    A start plants them (Carried.plant): each file checked against the
#    signed list before it is put in the new warp; the public KG put in the
#    new warp's share folder with the maker pinned. A "build on" start reads
#    the maker's feed on, as before; any other start takes the public KG up
#    to the seed's last chunk and no further - no tie back.
#  User intention (Andrew, 2026-11-25): "It should have the current eye and
#    the public kg"; "I have never said to limit the eye nor not the kg on the
#    public side." Earlier (2026-11-03 22:17): "the seed should get all the
#    public".
# ============================================================================
"""The whole Eye and the whole public KG, carried in the seed folder beside the zip, and planted from it."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

# Intention: the label the carried list's signature begins with, so it can never be passed off as a card or a chunk.
LABEL = b"warp-seed-carried-v1\n"
RECORD = "carried.json"
EYE, PUBLIC_KG, NOT_CURRENT = "eye", "public_kg", "_not_current"
# Intention: read and written in pieces this size, so a 600 MB file never sits whole in memory.
PIECE = 4 * 1024 * 1024
# Intention: a file that keeps moving while it is copied is tried this many times, then said as moving.
MOVING_TRIES = 3
# Intention: how long the carry waits for a book's write lock - the books' own wait (held_small/book.py, 2239).
LOCK_WAIT = 60.0
# Intention: our own half-written name; never carried, never planted.
PART = ".part"
# Intention: sqlite's own side files beside an index - never carried: the index is copied whole under its lock.
SIDE_FILES = ("-journal", "-wal", "-shm")
# Intention (BUILD_LOG 2244): beside the Eye, not of it - pages a compaction retired, kept in the warp.
BESIDE = ("pages_retired",)
# Intention (BUILD_LOG 2244): the endings a save writes its temporary file under (eye/own_temporary.py).
TEMPORARY = (".tmp", ".pieces")


def is_left_over(path: Path) -> bool:
    """Intention (BUILD_LOG 2244): a temporary file a save was cut off in - it ends as a save's temporary file does
    and the file it was to become is beside it (concept_web.json.29288-26820.pieces beside concept_web.json)."""
    name = path.name
    for ending in TEMPORARY:
        if name.endswith(ending):
            stem = name[:-len(ending)]
            head = stem.rsplit(".", 1)
            if len(head) == 2 and head[1].replace("-", "").isdigit() and (path.parent / head[0]).is_file():
                return True
            return (path.parent / stem).is_file()
    return False


def stamp_of(path: Path) -> list:
    """Intention: what tells a file moved without reading it - its size and its change time."""
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns]


def sha256_of(path: Path) -> str:
    """Intention: a file's sha256, read in pieces."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for piece in iter(lambda: handle.read(PIECE), b""):
            digest.update(piece)
    return digest.hexdigest()


def is_book(folder: Path) -> bool:
    """Intention: a tensor book is a folder with its index in it."""
    return (folder / "index.sqlite3").is_file()


def signed_bytes(record: dict) -> bytes:
    """Intention: the exact bytes the signature covers - the label, then the list without its signature."""
    body = {k: v for k, v in record.items() if k != "sig"}
    return LABEL + json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


class FileCopy:
    """One file copied whole, its sha256 from the same bytes."""

    @staticmethod
    def copy(source: Path, target: Path) -> dict | None:
        """Intention: the file under a temporary name, then put in place; None when it kept moving while copied
        (or went away) - it is never listed half."""
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + PART)
        for _ in range(MOVING_TRIES):
            try:
                before = stamp_of(source)
                digest, size = hashlib.sha256(), 0
                with source.open("rb") as src, temp.open("wb") as out:
                    for piece in iter(lambda: src.read(PIECE), b""):
                        digest.update(piece)
                        out.write(piece)
                        size += len(piece)
                if stamp_of(source) == before and size == before[0]:
                    os.replace(temp, target)
                    return {"stamp": before, "size": size, "sha256": digest.hexdigest()}
            except FileNotFoundError:   # fault: ok the file went away while copied; the caller lists it as moving, never as copied
                return None
        return None


class TreeCarry:
    """A folder carried file by file; what has not moved since the last carry is not copied again."""

    def __init__(self, source: Path, target: Path, had: dict) -> None:
        """Intention: where from, where to, and what the last carry listed (path -> stamp, size, sha256)."""
        self.source, self.target = Path(source), Path(target)
        self.had = dict(had or {})
        self.listed: dict = {}
        self.moving: list = []
        self.copied = 0
        self.copied_bytes = 0

    def files(self) -> list:
        """Intention: every file under the source, as a path from it - none of our own half-written ones."""
        if not self.source.is_dir():
            return []
        found = []
        for path in sorted(self.source.rglob("*")):
            rel = path.relative_to(self.source)
            if (path.is_file() and not path.name.endswith(PART) and not any(part in BESIDE for part in rel.parts)
                    and not is_left_over(path)):
                found.append(rel.as_posix())
        return found

    def carry(self, rels, ends: float) -> bool:
        """Intention: each file carried, or kept when it has not moved; False when the time ran out first."""
        for rel in rels:
            if time.monotonic() > ends:
                return False
            self.one(rel)
        return True

    def one(self, rel: str) -> None:
        """Intention: one file listed - copied again only when it moved or its copy is not there."""
        source, target = self.source / rel, self.target / rel
        try:
            now = stamp_of(source)
        except FileNotFoundError:
            self.listed.pop(rel, None)
            return
        had = self.listed.get(rel) or self.had.get(rel)   # what this carry already copied comes first
        if had and had.get("stamp") == now and target.is_file() and target.stat().st_size == now[0]:
            self.listed[rel] = had
            return
        got = FileCopy.copy(source, target)
        if got is None:
            self.moving.append(rel)
            self.listed.pop(rel, None)
            return
        self.listed[rel] = got
        self.copied += 1
        self.copied_bytes += got["size"]

    def let_go(self) -> list:
        """Intention (BUILD_LOG 2244): a copy whose file is no longer in the source let go - the seed is a copy, and
        what the Eye let go the warp itself keeps (its kept-back books). Before, it was moved into _not_current/,
        so every page a compaction replaced stayed on disk in the seed folder too."""
        gone = []
        if not self.target.is_dir():
            return gone
        for path in sorted(self.target.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.target).as_posix()
            if rel in self.listed or path.name.endswith(PART):
                continue
            path.unlink()
            gone.append(rel)
        return gone


class BookHold:
    """A tensor book's write lock, held while the seed copies it, and its index copied under it."""

    def __init__(self, folder: Path) -> None:
        """Intention: the book's folder; the lock is taken on entering."""
        self.folder = Path(folder)
        self.index = None

    def __enter__(self) -> "BookHold":
        """Intention: the lock taken the way the book's own writers take it, waiting as long as they do."""
        self.index = sqlite3.connect(self.folder / "index.sqlite3", isolation_level=None, timeout=LOCK_WAIT)
        self.index.execute("BEGIN IMMEDIATE")
        return self

    def copy_index(self, target: Path) -> dict:
        """Intention: the index copied as it is under the lock. While the lock is held no writer can change the file
        (a writer needs this lock first, and the index is changed only when a writer commits), and taking the lock
        read the index, which rolls back any journal a writer left when it crashed - so a plain copy is whole.
        (sqlite's own backup, tried first, waited forever on the lock this very hold has.)"""
        got = FileCopy.copy(self.folder / "index.sqlite3", target)
        if got is None:
            raise OSError(f"the index of {self.folder} moved while its lock was held")
        return got

    def __exit__(self, *exc) -> None:
        """Intention: the lock let go however the copy went; nothing was written, so ROLLBACK changes nothing."""
        try:
            self.index.execute("ROLLBACK")
        finally:
            self.index.close()


class EyeCarry:
    """The whole Eye carried: every file, the books last and of one moment."""

    def __init__(self, eye: Path, target: Path, had: dict) -> None:
        """Intention: the live Eye's folder, its place in the seed, what the last carry listed."""
        self.eye = Path(eye)
        self.tree = TreeCarry(self.eye, Path(target), had)

    def books(self, rels: list) -> list:
        """Intention: the Eye's tensor books (folders holding an index), in the order the warp's own writers take
        their locks - the pairs' book before its kept-back book."""
        folders = sorted({str(Path(rel).parent.as_posix()) for rel in rels if Path(rel).name == "index.sqlite3"})
        return [folder for folder in folders if is_book(self.eye / folder)]

    @staticmethod
    def _in(rel: str, folder: str) -> bool:
        """Intention: whether a path lies in a folder (by whole parts)."""
        return rel.startswith(folder + "/")

    def turn(self, ends: float) -> dict:
        """Intention: every file but the books' twice without the lock (most of the copying), then each book and the
        small forms beside it once more with the locks held, so what is listed is of one moment."""
        rels = self.tree.files()
        books = self.books(rels)
        inside = [rel for rel in rels if any(self._in(rel, b) for b in books)]
        index_like = [rel for rel in inside if Path(rel).name == "index.sqlite3"
                      or any(Path(rel).name == "index.sqlite3" + side for side in SIDE_FILES)]
        for _ in range(2):
            if not self.tree.carry([rel for rel in rels if rel not in index_like], ends):
                return self._said(books, whole=False, why="the turn's time ran out; the next turn goes on from here")
        beside = sorted({str(Path(b).parent.as_posix()) for b in books})
        held_from = time.monotonic()
        holds = [BookHold(self.eye / b) for b in books]
        entered = []
        try:
            for hold in holds:
                entered.append(hold.__enter__())
            for rel in self.tree.files():
                small_form = any(Path(rel).parent.as_posix() == folder and rel.endswith(".tags") for folder in beside)
                if (any(self._in(rel, b) for b in books) or small_form) and rel not in index_like:
                    self.tree.one(rel)
            for hold, book in zip(holds, books):
                rel = f"{book}/index.sqlite3"
                self.tree.listed[rel] = hold.copy_index(self.tree.target / rel)
        finally:
            for hold in reversed(entered):
                hold.__exit__(None, None, None)
        held = round(time.monotonic() - held_from, 3)
        return self._said(books, whole=not self.tree.moving, held_seconds=held,
                          why="" if not self.tree.moving else "some files kept moving while they were copied")

    def _said(self, books: list, whole: bool, why: str = "", held_seconds: float = 0.0) -> dict:
        """Intention: what this carry did, in numbers."""
        return {"whole": whole, "why": why, "files": len(self.tree.listed), "copied": self.tree.copied,
                "copied_bytes": self.tree.copied_bytes, "books": books, "books_held_seconds": held_seconds,
                "moving": list(self.tree.moving),
                "bytes": sum(int(v.get("size", 0)) for v in self.tree.listed.values())}


class Carrier:
    """One turn of carrying the whole Eye and the whole public KG into the seed folder, signed."""

    def __init__(self, root, state, folder, seconds: float = 3600.0) -> None:
        """Intention: the warp, its state, the seed folder, and how long one turn may take."""
        self.root, self.state, self.folder = Path(root), Path(state), Path(folder)
        self.seconds = float(seconds)

    def turn(self) -> dict:
        """Intention: the Eye, then the public KG, then the signed list - the list last, so a cut carry still reads
        as the one before and is done again."""
        from warp2.record.kept_file import read_kept, write_kept
        from warp2.share.home import ShareHome
        from warp2.util import now_iso
        ends = time.monotonic() + self.seconds
        before = read_kept(self.folder / RECORD, {})
        before = before if isinstance(before, dict) else {}
        eye = EyeCarry(self.state / "models" / "eye", self.folder / EYE, (before.get("eye") or {}).get("files"))
        eye_said = eye.turn(ends)
        eye_said["let_go"] = len(eye.tree.let_go()) if eye_said["whole"] else 0
        home = ShareHome(self.root, self.state)
        kg = TreeCarry(home.feed_of(home.machine), self.folder / PUBLIC_KG / "feeds" / home.machine,
                       (before.get("public_kg") or {}).get("files"))
        kg_whole = kg.carry(kg.files(), ends) and not kg.moving
        chunks = sorted(int(Path(rel).name.split(".")[0]) for rel in kg.listed if rel.endswith(".jsonl.gz"))
        record = {"maker": home.machine, "carried_at": now_iso(),
                  "eye": {"whole": eye_said["whole"], "files": eye.tree.listed},
                  "public_kg": {"whole": kg_whole, "machine": home.machine, "files": kg.listed,
                                "chunks": (chunks[-1] + 1) if chunks else 0}}
        signed = self._signed(home, record)
        write_kept(self.folder / RECORD, signed)
        return {"eye": {k: v for k, v in eye_said.items()},
                "public_kg": {"whole": kg_whole, "files": len(kg.listed), "copied": kg.copied,
                              "chunks": record["public_kg"]["chunks"],
                              "bytes": sum(int(v.get("size", 0)) for v in kg.listed.values())},
                "signed": bool(signed.get("sig")), "folder": str(self.folder)}

    @staticmethod
    def _signed(home, record: dict) -> dict:
        """Intention: the list signed by this machine's key - the key the seed's card names; unsigned (and said)
        when the key cannot be had, so a start refuses it."""
        try:
            from warp2.share.trust import MachineKey
            key = MachineKey(home)
        except (ImportError, OSError, ValueError) as exc:
            from warp2.record.swallowed import noted
            noted("warp2/seed/carried.py:Carrier._signed", exc)
            return dict(record, unsigned=f"{type(exc).__name__}: {exc}")
        keyed = dict(record, key=key.public_hex)   # the key is part of what is signed
        return dict(keyed, sig=key.private.sign(signed_bytes(keyed)).hex())


class Carried:
    """What a seed folder carries, checked against its maker's signature, and planted into a new warp."""

    def __init__(self, folder) -> None:
        """Intention: the seed folder (where warp_seed.zip is); its list read, nothing trusted yet."""
        from warp2.record.kept_file import read_kept
        self.folder = Path(folder)
        said = read_kept(self.folder / RECORD, {})
        self.record = said if isinstance(said, dict) else {}

    def check(self, maker: dict) -> str:
        """Intention: "" when the list is signed by the seed's maker (the key on its checked card) and whole;
        otherwise why not."""
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        if not self.record:
            return "the seed carries no Eye or public KG"
        if not maker.get("key") or self.record.get("key") != maker.get("key"):
            return "the Eye and public KG were not signed by the seed's maker"
        if self.record.get("maker") != maker.get("machine"):
            return "the Eye and public KG say another machine made them"
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(maker["key"])).verify(
                bytes.fromhex(str(self.record.get("sig", ""))), signed_bytes(self.record))
        except (InvalidSignature, ValueError, TypeError):
            return "the Eye and public KG are not what their maker signed"
        for part in (EYE, PUBLIC_KG):
            if not (self.record.get(part) or {}).get("whole"):
                return f"the seed's {part.replace('_', ' ')} was not carried whole"
        return ""

    def plant(self, root, state, maker: dict, way: str, say=print) -> dict:
        """Intention: every carried file checked by its sha256 and put in the new warp - the Eye in
        state/models/eye, the public KG in the share folder's feeds - and the maker pinned for the public KG (up to
        the seed's last chunk, unless the way builds on the maker). A file already there is left as it is."""
        why = self.check(maker)
        if why:
            raise ValueError(why)
        from warp2.share.home import ShareHome
        state = Path(state)
        eye = self._plant_part(self.folder / EYE, state / "models" / "eye",
                               self.record["eye"]["files"], "the Eye", say)
        home = ShareHome(root, state)
        machine = self.record["public_kg"]["machine"]
        kg = self._plant_part(self.folder / PUBLIC_KG / "feeds" / machine, home.feed_of(machine),
                              self.record["public_kg"]["files"], "the public KG", say)
        pinned = self._pin(home, maker, way, int(self.record["public_kg"].get("chunks", 0)))
        return {"eye": eye, "public_kg": kg, "pinned": pinned}

    @staticmethod
    def _plant_part(source: Path, target: Path, files: dict, name: str, say) -> dict:
        """Intention: one carried part put in place, file by file, each checked against its signed sha256 from the
        bytes written; progress said as it goes."""
        total = sum(int(v.get("size", 0)) for v in files.values()) or 1
        done, put, left = 0, 0, 0
        shown = -1
        for rel, want in sorted(files.items()):
            dest = target / rel
            if dest.exists():
                left += 1
            else:
                got = FileCopy.copy(source / rel, dest)
                if got is None or got["sha256"] != want.get("sha256"):
                    if dest.exists():
                        os.replace(dest, dest.with_name(dest.name + ".not_signed"))
                    raise ValueError(f"{name}: {rel} is not the file its maker signed")
                put += 1
            done += int(want.get("size", 0))
            step = int(100 * done / total) // 5
            if step != shown:
                shown = step
                say(f"  {name}: {5 * step}% ({done / 1e9:.2f} of {total / 1e9:.2f} GB)")
        return {"files": len(files), "put": put, "already_there": left, "bytes": total}

    @staticmethod
    def _pin(home, maker: dict, way: str, chunks: int) -> dict:
        """Intention: the maker trusted for its public KG by the key on the checked card. Building on it reads on;
        any other way reads only up to the seed's last chunk - no tie back."""
        from warp2.share.trust import TRUSTED, Peers, fingerprint
        peers = Peers(home)
        had = peers.known.get(maker["machine"]) or {}
        if way == "build_on" and had.get("state") == TRUSTED:
            return {"machine": maker["machine"], "until_chunk": None}
        peers.known[maker["machine"]] = {"state": TRUSTED, "key": maker["key"],
                                         "fingerprint": fingerprint(maker["key"]), "stopped": "",
                                         "until_chunk": chunks,
                                         "why": "the public KG carried in the seed this warp started from, "
                                                "up to the seed's last chunk"}
        peers.keep()
        return {"machine": maker["machine"], "until_chunk": chunks}
