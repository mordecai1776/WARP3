# WARP3/projects/behemoth_eye/eye/save_pace.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/save_pace.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye.save).
#  Uses      : stdlib hashlib, io, os, time; eye/own_temporary.py (each writer's own
#              ".pieces" file, BUILD_LOG 1638).
#  Description:
#    How often the Eye writes itself, and which of its files need writing.
#    SavePace lets a save happen only when the time since the last one is
#    large next to what saving itself costs, so saving stays a small share of
#    the work. The pace is measured, not set: a fast save is always due, a
#    slow one waits longer. ChangedFiles writes a file only when its bytes are
#    not the ones it already wrote there.
#    A file can be given in pieces (eye/piece_json.py): its fingerprint is
#    taken piece by piece and it is written piece by piece, so the whole text
#    is never held; the file already on disk is fingerprinted block by block,
#    not read whole (BUILD_LOG 1574; Andrew, 2026-11-11 21:31: "It works in
#    chunks of time and not in the moment").
#  User intention (Andrew, 2026-07-09): the work lives in OneDrive — "Do not
#    move the fucking loom" — so work with it by writing less. 2026-10-16:
#    "lets do that now and get everything to a working state." Measured that
#    day: every Eye save wrote about 1.2 GB (eye.pt 426 MB, pending.pt 326 MB,
#    maps.json 114 MB, concept_web.json 77 MB ...), about 40 s, every 3 min.
# ============================================================================
from __future__ import annotations

import hashlib
import io
import os
import time
from pathlib import Path


# Intention: the share of the Eye's time that saving may take, read from the
# environment like every WARP3 setting; the gap between saves follows from
# it and from what a save is measured to cost.
def save_share() -> float:
    """Intention: WARP3_EYE_SAVE_SHARE, else one tenth; kept between a hundredth and the whole."""
    try:
        share = float(os.environ.get("WARP3_EYE_SAVE_SHARE", "") or 0.1)
    except ValueError:
        share = 0.1
    return min(1.0, max(0.01, share))


class SavePace:
    """When the next save is worth its cost.

    Intention: no fixed interval. The gap after a save is the save's own
    measured cost times (1 - share) / share, smoothed over saves, so saving
    takes about `share` of the time whatever the machine and the Eye's size.
    """

    def __init__(self, clock=time.monotonic) -> None:
        """Intention: nothing saved yet, so the first save is always due."""
        self.clock = clock
        self.last_end = None
        self.cost = 0.0

    def gap(self) -> float:
        """Intention: how long to wait after a save, from what saving costs."""
        share = save_share()
        return self.cost * (1.0 - share) / share

    def due(self) -> bool:
        """Intention: true for the first save, and once the gap since the last one has passed."""
        if self.last_end is None:
            return True
        return self.clock() - self.last_end >= self.gap()

    def began(self) -> float:
        """Intention: the moment a save starts, so its cost can be measured."""
        return self.clock()

    def ended(self, started: float) -> None:
        """Intention: learn what this save cost (smoothed, newest weighed most) and when it ended."""
        now = self.clock()
        spent = max(0.0, now - started)
        self.cost = spent if self.last_end is None else 0.5 * self.cost + 0.5 * spent
        self.last_end = now


class TemporaryStages:
    """The seconds of one temporary write, by stage.

    Intention (BUILD_LOG 2542; Codex 744 via Muse 2953): the same ~757 MB temporary write took 3 s one save and
    160 s another. Before that swing is put down to the disk, its one real pass tells apart: "making" (waiting
    for the next piece - the map being turned into text), "writing" (handing pieces to the file and closing it),
    "fingerprinting" (the digest), "comparing" (whether the bytes are the ones already there - may read the old
    file) and "placing" (moving the file into place, or letting it go). Measuring only: the pieces, bytes and
    order are exactly as before.
    """

    def __init__(self, clock=time.monotonic) -> None:
        """Intention: nothing timed yet."""
        self.clock = clock
        self.seconds = {"making": 0.0, "writing": 0.0, "fingerprinting": 0.0, "comparing": 0.0, "placing": 0.0}
        self.pieces = 0
        self.size = 0

    def run(self, pieces, made, taking) -> None:
        """Intention: write every piece to `made` and into `taking`, timing each stage of the one pass."""
        clock, seconds = self.clock, self.seconds
        given = iter(pieces)
        out = open(made, "wb")
        try:
            while True:
                at = clock()
                try:
                    piece = next(given)
                except StopIteration:
                    seconds["making"] += clock() - at
                    break
                wrote = clock()
                seconds["making"] += wrote - at
                out.write(piece)
                digested = clock()
                seconds["writing"] += digested - wrote
                taking.update(piece)
                seconds["fingerprinting"] += clock() - digested
                self.pieces += 1
                self.size += len(piece)
        finally:
            closing = clock()
            out.close()
            seconds["writing"] += clock() - closing

    def timed(self, stage: str, work):
        """Intention: run one later stage (comparing, placing) and add its seconds; give back what it gave."""
        at = self.clock()
        try:
            return work()
        finally:
            self.seconds[stage] += self.clock() - at

    def given(self) -> dict:
        """Intention: the stages as they go on the save line, rounded, with how many pieces there were."""
        noted = {name: round(value, 3) for name, value in self.seconds.items()}
        noted["pieces"] = self.pieces
        return noted


class ChangedFiles:
    """Writes a file only when its bytes differ from what was last written there.

    Intention: a 114 MB map rewritten whole when nothing in it moved is pure
    cost on a synced folder. The digest of each file's last bytes is kept;
    the first time, the file on disk is compared, by size first so an
    unequal file is never read.
    """

    def __init__(self) -> None:
        """Intention: no digests yet."""
        self.digests: dict = {}
        # Intention (BUILD_LOG 2530; Codex 737 via Muse 2927): each file this writer was asked for since the last
        # take - written whole or left alone as the same bytes, its size and the seconds it took - so a save's line
        # tells an unchanged skip from an unavoidable full rewrite before any format change is proposed.
        self.outcomes: dict = {}

    def _note(self, path: Path, written: bool, size: int, began: float, way: str = "", disk_checked: bool = False,
              inside=None) -> None:
        """Intention: what happened to one file: written or skipped, its bytes, its seconds (fingerprint included).

        BUILD_LOG 2532 (Codex 739 via Muse 2934): also which way it went - "temporary" (made beside its place and
        fingerprinted in one pass, so a skip still wrote its bytes once and removed them), "pieces" (fingerprinted
        from its pieces first, written only when changed) or "bytes" (given whole) - and whether the file already
        on disk was read to fingerprint it (no digest known yet), so a slow skip is told apart by what it did."""
        noted = {"written": bool(written), "bytes": int(size),
                 "seconds": round(time.monotonic() - began, 3),
                 "way": way, "disk_checked": bool(disk_checked)}
        # Intention (BUILD_LOG 2542; Codex 744 via Muse 2953): a temporary write's own stages, when it gave them.
        if inside:
            noted["inside"] = inside
        self.outcomes[Path(path).name] = noted

    def take_outcomes(self) -> dict:
        """Intention: the files noted since the last take, handed over and forgotten, so each save gets its own."""
        taken, self.outcomes = self.outcomes, {}
        return taken

    @staticmethod
    def _digest(data: bytes) -> str:
        """Intention: one short fingerprint of the bytes."""
        return hashlib.sha256(data).hexdigest()

    def _same_on_disk(self, path: Path, digest: str, size: int) -> bool:
        """Intention: whether the file already there holds these bytes."""
        try:
            if not path.is_file() or path.stat().st_size != size:
                return False
            return self._digest_of_file(path) == digest
        except OSError:
            return False

    @staticmethod
    def _digest_of_file(path: Path) -> str:
        """Intention: the fingerprint of a file's bytes, taken block by block so the file is never held whole."""
        taking = hashlib.sha256()
        with open(path, "rb") as kept:
            for block in iter(lambda: kept.read(io.DEFAULT_BUFFER_SIZE), b""):
                taking.update(block)
        return taking.hexdigest()

    def _known_same(self, path: Path, digest: str, size: int) -> bool:
        """Intention: whether these bytes are the ones last written there (or, the first time, the ones on disk)."""
        known = self.digests.get(str(path))
        return known == digest or (known is None and self._same_on_disk(path, digest, size))

    def write_pieces(self, path: Path, pieced, atomic) -> bool:
        """Write a file given in pieces (`pieced.pieces()`) unless it is already there; true when written.

        Intention (BUILD_LOG 1574): the whole text is never held. A value that can be gone over again is
        fingerprinted first and written only when it changed. One made as it goes (`pieced.once`) is written under
        a name of its own while it is fingerprinted, and that file is moved into place only when it changed.
        """
        path = Path(path)
        key = str(path)
        began = time.monotonic()
        if getattr(pieced, "once", False):
            return self._write_once(path, pieced, atomic, began)
        taking, size = hashlib.sha256(), 0
        for piece in pieced.pieces():
            taking.update(piece)
            size += len(piece)
        digest = taking.hexdigest()
        checked = self.digests.get(key) is None
        if self._known_same(path, digest, size):
            self.digests[key] = digest
            self._note(path, False, size, began, "pieces", checked)
            return False

        def write(target) -> None:
            """Intention: the pieces written one after another."""
            with open(target, "wb") as out:
                for piece in pieced.pieces():
                    out.write(piece)

        atomic(path, write)
        self.digests[key] = digest
        self._note(path, True, size, began, "pieces", checked)
        return True

    def _write_once(self, path: Path, pieced, atomic, began=None) -> bool:
        """Intention: a file made as it goes - written beside its place and fingerprinted in the one pass."""
        began = time.monotonic() if began is None else began
        from .own_temporary import own_temporary
        path.parent.mkdir(parents=True, exist_ok=True)
        # Intention (BUILD_LOG 1638): this writer's own ".pieces" file - two saves at once once shared
        # "hierarchy.json.pieces" and left hierarchy.json with a stray "}" that could not be read.
        made = own_temporary(path, ".pieces")
        taking, size = hashlib.sha256(), 0
        stages = TemporaryStages()
        try:
            stages.run(pieced.pieces(), made, taking)
            size = stages.size
        except BaseException:
            # Intention: a write that failed leaves no half-written file of its own behind.
            try:
                made.unlink()
            except OSError:
                pass
            raise
        digest = taking.hexdigest()
        checked = self.digests.get(str(path)) is None
        same = stages.timed("comparing", lambda: self._known_same(path, digest, size))
        if same:
            self.digests[str(path)] = digest
            stages.timed("placing", made.unlink)
            self._note(path, False, size, began, "temporary", checked, stages.given())
            return False
        stages.timed("placing", lambda: atomic(path, lambda target: os.replace(made, target)))
        self.digests[str(path)] = digest
        self._note(path, True, size, began, "temporary", checked, stages.given())
        return True

    def write(self, path: Path, data: bytes, atomic) -> bool:
        """Write `data` to `path` through `atomic(path, write)` unless it is already there; true when written."""
        path = Path(path)
        began = time.monotonic()
        digest = self._digest(data)
        key = str(path)
        known = self.digests.get(key)
        if known == digest or (known is None and self._same_on_disk(path, digest, len(data))):
            self.digests[key] = digest
            self._note(path, False, len(data), began, "bytes", known is None)
            return False
        atomic(path, lambda p: p.write_bytes(data))
        self.digests[key] = digest
        self._note(path, True, len(data), began, "bytes", known is None)
        return True
