# WARP3/projects/behemoth_eye/eye/held_small/epochs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/epochs.py
#  Used by   : warp2/house/held_small/keep.py (KeepAll),
#              warp2/work/side/keep_kg_small.py,
#              eye/held_small/tests/.
#  Uses      : eye/held_small/own_tries.py (FormMine, OwnTry, BaseChoice - the warp's own compression as form 7, and
#              the forms tried in the order mined, BUILD_LOG 2234);
#              eye/held_small/{book,forms}.py; warp2/room/budget.py (the
#              machine's room for new work, when the warp is beside this
#              code; psutil for the project on its own); numpy, hashlib,
#              time.
#  Description:
#    EPOCH-BASED TENSOR SEPARATION JUDGED BY TIME AND GAIN. Per Andrew's
#    design (2026-11-11 16:03-22:25):
#      - Separations happen in epochs bounded by memory (`max_tensors`,
#        `max_bytes`) and time (`time_budget_s`).
#      - Each epoch inspects kept tensors in the TensorBook and measures
#        candidate forms:
#          * Form 3 (SetGroup): dominant set-group byte per lane + outliers
#          * Form 2 (Chunked): deduplicated shared sub-tensor chunks + fixups
#          * Form 1 (BaseDiff): shared base tensor (existing peer or system-made
#            group-mode resolution base) + exact sparse/XOR difference
#          * Fractal multi-level separation: base or chunk tensors in `needs`
#            are themselves separated into SetGroup when that gains bytes.
#          * Form 4 (Rows, BUILD_LOG 1600c): a tensor some of whose rows
#            repeat, as its distinct rows - taken when that is no bigger than
#            the set-group form would be. The one form the small arithmetic
#            works on as it is kept (small_math/).
#      - EACH EPOCH GETS SOMEWHERE AND NOTHING IS TRIED TWICE (BUILD_LOG
#        1602c, after 1600c): one pass, largest first, a cohort tried when
#        its first tensor comes up; the time is looked at before each tensor
#        after the first. A tensor tried with no gain is noted (table
#        `tried`, with how many forms there were) and passed over until a
#        new form comes, so the epochs come to an end. Before 1600c every
#        epoch took the same largest tensors.
#      - ONLY WHAT THE MACHINE HAS ROOM TO TRY (BUILD_LOG 1604c): trying a
#        tensor takes several times its size in memory (forms.py
#        trying_room). An epoch takes a tensor only when the room the machine
#        has for new work now holds that (`room_now`: the warp's own measure
#        when it is beside this code), and as many of a cohort as fit. A
#        tensor too large for the room waits; it is not noted as tried.
#      - A TRY IS MEASURED BEFORE IT IS MADE (BUILD_LOG 1607c): what the
#        set-group form would take is worked out exactly from each lane's
#        byte counts (forms.py set_group_size); rows and chunks that do not
#        repeat are told so by marks and hashes. A form is packed only when
#        the measure says it gains, so a tensor with nothing to gain - nearly
#        every tensor of a trained model - costs one reading of it. And the
#        keeping takes HALF the machine's room for new work (`room_now`), so
#        as much is left for the rest of the warp as it takes.
#      - A COHORT IS WORKED A PIECE AT A TIME (BUILD_LOG 1608c): its shared
#        base is made a piece of byte places at a time (it took fourteen
#        bytes of working for every byte of one member), each member's
#        difference from the base is measured exactly without being made
#        (forms.py base_diff_size), and a form is made once - by the book's
#        own upgrade, which reads it back and compares - only on a gain. A
#        cohort takes its members and one base of memory.
#      - AND AS MANY AS THE TIME ALLOWS (BUILD_LOG 1609c): making a cohort's
#        base compares every member with every other, so the work grows with
#        the square of the members. How fast this machine compares and
#        measures is timed on one small piece; a cohort is as many members
#        as the epoch's time left allows. The members left out are not tried
#        on their own in that epoch - they come up again and are tried
#        together.
#      - THE PAGES DO NOT GROW FOR IT (BUILD_LOG 1602c, book.py): an upgrade
#        moves into room an earlier one left; a base no member leans on is
#        let go.
#      - THE LANE FORM (BUILD_LOG 1612c): before form 3, each tensor is
#        measured as form 5 - its byte lanes each kept the least way (as it
#        is, by its set group, or Huffman-coded). The research it rests on:
#        ZipNN (Hershcovitch et al. 2024) and DFloat11 (Zhang et al., NeurIPS
#        2025); measured on the house's bf16 weights 32.8 percent smaller
#        against 7 for form 3, and read back about twice as fast. A tensor
#        noted as tried before is tried again, once, because there is a new
#        form (the `tried` table counts the forms).
#      - THE PICTURE FORM (BUILD_LOG 1652c): a byte tensor that is a PNG file
#        is tried first as form 6 - kept as what the PNG is made of (its
#        chunks, how its stream was made, its picture as rows or lossless
#        WebP pixels), giving back the very bytes; measured 0.31-0.74 of the
#        file on the warp's pictures.
#      - Time and byte gain is the judge: a candidate is kept only when its net
#        bytes (including any new base/chunk tensors added to the book) are
#        strictly smaller than before AND it reads back bit-for-bit identical.
#  User intention (Andrew, 2026-11-11 22:02-22:25): "They happen in epochs ...
#    And time and gain is the judge ... Wait this is fractal". BUILD_LOG 1581.
# ============================================================================
"""Epoch-based tensor separation search judged by time and byte gain, bit-for-bit exact."""
from __future__ import annotations

import hashlib
import time
import numpy as np

from .book import COLUMNS, TensorBook, tag_of
from . import forms
from .forms import (PNG_MARK, BaseDiff, Chunked, Lanes, Picture, Rows, SetGroup, base_diff_size, distinct_rows, uses_zip,
                    lanes_size, row_marks, set_group_size, trying_room)


def _exact_match(a: np.ndarray, b: np.ndarray) -> bool:
    """Intention: whether two arrays have the exact same dtype, shape, and raw bit pattern."""
    if a.dtype != b.dtype or a.shape != b.shape:
        return False
    return np.ascontiguousarray(a).view(np.uint8).tobytes() == np.ascontiguousarray(b).view(np.uint8).tobytes()


def upgraded_names(before: dict, after: dict) -> list:
    """Intention (BUILD_LOG 2230): the tensors upgraded between two copies of a book's `upgraded` record, each as its
    tag in hex, its form now and its bytes now. The tag is the blake2b of the tensor's kind, shape and values
    (`tag_of`), so a later reader checks one by reading that tensor back and taking its tag again - the check is made
    from the book, not from this list."""
    return [{"tag": bytes(tag).hex(), "form": int(row[6]), "bytes": int(row[3])}
            for tag, row in after.items() if before.get(tag) != row]


def make_group_base(tensors: list[np.ndarray]) -> np.ndarray:
    """Intention (Andrew, 2026-11-11 16:17-16:28): create a shared base tensor down to a point of resolution from a
    group of same-shape tensors by taking the per-position byte mode (the set group across the cohort)."""
    first = np.ascontiguousarray(tensors[0])
    if len(tensors) == 1:
        return first.copy()
    # Intention (BUILD_LOG 1608c): A PIECE OF BYTE PLACES AT A TIME. Each place's value is chosen from that place
    # alone, so the base is the same whichever way it is walked (tested against the way it was made). All at once,
    # the members were stacked, compared and counted whole: fourteen bytes of working for every byte of one member
    # (measured 2026-11-13, state/control/commands/out/ep_1436.txt: three members of 59 MB took 1.3 GB). Now the
    # working is a piece, and the base is the only thing made at the members' size.
    raws = [np.ascontiguousarray(t).view(np.uint8).ravel() for t in tensors]
    best = np.empty(int(raws[0].size), dtype=np.uint8)
    for at in range(0, int(raws[0].size), forms.COUNTED_AT_ONCE):
        stacked = np.stack([raw[at:at + forms.COUNTED_AT_ONCE] for raw in raws], axis=0)
        # Compare pairwise matches across rows to pick the value with highest frequency at each byte position.
        best_vals = stacked[0].copy()
        best_counts = np.ones(int(stacked.shape[1]), dtype=np.int32)
        for cand in stacked:
            counts = np.sum(stacked == cand, axis=0)
            better = counts > best_counts
            best_vals[better] = cand[better]
            best_counts[better] = counts[better]
        best[at:at + forms.COUNTED_AT_ONCE] = best_vals
    return best.view(first.dtype).reshape(first.shape)


def room_now() -> int:
    """Intention (BUILD_LOG 1604c): the bytes this machine has for the keeping NOW. As the warp itself measures its
    room for new work when the warp is beside this code (warp2/room/budget.py: what is free, less what is owed to
    the rest of the machine) - AND HALF OF THAT (BUILD_LOG 1607c): the keeping takes no more than it leaves, because
    a model being loaded or a lesson beginning at the same moment counts on the same room. Measured 2026-11-13: an
    epoch that took all of it brought the machine from 4.6 GB free to 1.5 GB. Half the machine's free memory for
    the project on its own (the same rule); nought when neither can be read - and then nothing is taken on, because
    a measure that is missing is a no."""
    try:
        from warp2.room.budget import Budget
        return int(Budget().reading(held=False)["new"]) // 2
    except ImportError:  # fault: ok - the project alone has no warp (or not all of it) beside it; the machine is asked
        try:
            import psutil
        except ImportError:  # fault: ok - no way to measure the room: nothing is taken on, and the result says room 0
            return 0
        # with nobody to say what the rest of the machine is owed, as much is left free as is taken
        return int(psutil.virtual_memory().available) // 2


class ModelSeparationEpochs:
    """Intention: run bounded separation epochs on a TensorBook, judging every candidate by time and byte gain."""

    def __init__(self, book: TensorBook, max_tensors: int = 64, time_budget_s: float = 2.0, room=None) -> None:
        """Intention: configure the book and per-epoch memory/time bounds. `room` says the bytes the machine has for
        new work now (BUILD_LOG 1604c); left out, it is measured each time it is asked (`room_now`)."""
        self.book = book
        self.room = room or room_now
        self.max_tensors = max(1, int(max_tensors))
        self.time_budget_s = max(0.05, float(time_budget_s))
        # Intention (BUILD_LOG 1602c): WHAT WAS TRIED AND GAINED NOTHING IS NOT TRIED AGAIN - until there is a new form
        # to try it with. Each tensor is noted with how many forms there were when it was tried.
        self.forms_now = len(self.book.forms.known)
        # Intention (BUILD_LOG 1608c): the tensors that WOULD gain as a difference from their cohort's base, when the
        # machine had no room to make that form. They are not noted as tried, so they come up again.
        self.waits: set = set()
        # Intention (BUILD_LOG 1609c): how fast this machine compares and measures (`_rates`), once it has been timed.
        self._measured = None
        with self.book.writing():
            self.book.index.execute("CREATE TABLE IF NOT EXISTS tried (tag BLOB PRIMARY KEY, forms INTEGER NOT NULL) "
                                    "WITHOUT ROWID")

    def _try_mined(self, tag: bytes, values: np.ndarray, current_bytes: int, form_now: int, rows: list,
                   started: float) -> dict | None:
        """Intention (Andrew, 2026-11-24 12:52: "it should be mining better forms for things"; BUILD_LOG 2234): the
        forms tried on this tensor in the order mined for its kind (own_tries.FormMine) - rows, chunks, the warp's own
        compression (form 7, with the base that leaves least to keep) and the set group - the first that makes it
        smaller kept, every try counted for the mine. A tensor already in form 5 is tried in form 7 only. Form 7 waits,
        unmarked, when the epoch has not the time it would take."""
        from .forms import Own
        from .own_tries import BaseChoice, FormMine, OwnTry
        mine = FormMine(self.book)
        kind = mine.kind(values)
        ways = {Rows.number: lambda: self._try_rows(tag, values, current_bytes),
                Chunked.number: lambda: self._try_chunked(tag, values, current_bytes),
                Own.number: lambda: OwnTry(self.book)(tag, values, current_bytes,
                                                      self.time_budget_s - (time.perf_counter() - started),
                                                      BaseChoice(self.book).of(tag, values, rows),
                                                      than=int(values.nbytes) if form_now == Lanes.number else None),
                SetGroup.number: lambda: self._try_set_group(tag, values, current_bytes),
                # Intention (BUILD_LOG 2252): the lanes, each against Zipf adjusted to its own median place
                Lanes.number: lambda: self._try_lanes(tag, values, current_bytes)}
        # Intention: the rows form first, always - a tensor whose rows repeat is kept as them because other work runs
        # straight from them (the small arithmetic; the house runs a model from its rows); then the other forms in
        # the order mined for this kind - a form never tried on the kind first, in the order given here (shared
        # chunks; the warp's own compression, Andrew 2026-11-19: "we should be using the warps own compression
        # system", whose pieces book mines as it keeps; the set group) - and once tried, most bytes a second first.
        order = [Own.number] if form_now == Lanes.number else (
            [Rows.number] + mine.order(kind, [n for n in ways if n != Rows.number]))
        for number in order:
            if number == Own.number and not self._own_can(values, started):
                # Intention: not this epoch's time or room - owed a try of the warp's own form (`_owed_own` takes it
                # when an epoch has them), not counted a try; the other forms are still tried now.
                self._owe_own(tag)
                continue
            began = time.perf_counter()
            got = ways[number]()
            mine.counted(kind, number, int(got["gain_bytes"]) if got else 0, time.perf_counter() - began)
            if got is not None:
                return {**got, "form": number}
        return None

    def _own_can(self, values: np.ndarray, started: float) -> bool:
        """Intention (BUILD_LOG 2234): whether the warp's own form can be tried on this tensor now - the epoch has the
        time it takes at the speed measured, and the machine the room (trying_room)."""
        from .own_tries import OwnSpeed
        size = int(np.ascontiguousarray(values).nbytes)
        if trying_room(size, int(values.dtype.itemsize) or 1) > int(self.room()):
            return False
        return OwnSpeed(self.book.home).fits(size, self.time_budget_s - (time.perf_counter() - started), values)

    def _owe_own(self, tag: bytes) -> None:
        """Intention (BUILD_LOG 2234): a tensor owed a try of the warp's own form, kept in the book's index."""
        with self.book.writing():
            self.book.index.execute("CREATE TABLE IF NOT EXISTS own_owed (tag BLOB PRIMARY KEY) WITHOUT ROWID")
            self.book.index.execute("INSERT OR IGNORE INTO own_owed VALUES (?)", (bytes(tag),))

    def _owed_own(self, started: float, rows: list) -> dict:
        """Intention (BUILD_LOG 2234): with what is left of the epoch, the tensors owed a try of the warp's own form,
        smallest first, each only when it can be tried now; each tried is owed no more. {"upgraded", "gain_bytes"}."""
        from .own_tries import BaseChoice, OwnTry
        done = {"upgraded": 0, "gain_bytes": 0}
        with self.book.one_at_a_time:
            have = self.book.index.execute("SELECT name FROM sqlite_master WHERE name = 'own_owed'").fetchone()
            owed = [] if have is None else self.book.index.execute(
                f"SELECT {', '.join('t.' + c.strip() for c in COLUMNS.split(','))} FROM own_owed o JOIN tensor t "
                "ON t.tag = o.tag ORDER BY t.bytes").fetchall()
        for row in owed:
            if time.perf_counter() - started >= self.time_budget_s:
                break
            tag = bytes(row[0])
            values = self.book.at(tuple(row))
            if not self._own_can(values, started):
                continue
            got = OwnTry(self.book)(tag, values, int(row[3]), self.time_budget_s - (time.perf_counter() - started),
                                    BaseChoice(self.book).of(tag, values, rows) if int(row[6]) == 0 else None)
            with self.book.writing():
                self.book.index.execute("DELETE FROM own_owed WHERE tag = ?", (tag,))
            if got is not None:
                done["upgraded"] += 1
                done["gain_bytes"] += int(got["gain_bytes"])
        return done

    def _try_lanes(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention (BUILD_LOG 1612c; Andrew 2026-11-13 16:59: "get in place the provable best"): form 5 - each byte
        lane kept the least way it can be (as it is, by its set group, or Huffman-coded). Tried before form 3: it is
        never more than form 3 by more than a few bytes, and on trained weights it takes far less (measured on the
        house's bf16 weights: 32.8 percent smaller against 7) and reads back about twice as fast. Measured first,
        exactly (forms.py lanes_size, a lane at a time); made once, by the book's own upgrade."""
        began = time.perf_counter()
        if lanes_size(values) >= current_bytes:
            return None
        row = self.book.upgrade(tag, Lanes.number, ())
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        return {"form": Lanes.number, "gain_bytes": current_bytes - int(row[3]), "seconds": round(elapsed, 6)}

    def _try_picture(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention (BUILD_LOG 1652c; Andrew 2026-11-14 23:42: "adapt it to everything"): form 6 - a byte tensor that
        is a PNG file (the pictures book keeps each picture so) kept as what the PNG is made of, when that is smaller
        and gives back the very bytes. Tried first on such a tensor: no other form finds anything in bytes PNG has
        already packed. Made once - `fits` holds what it made for the book's own upgrade, which reads it back."""
        if values.dtype != np.uint8 or values.ndim != 1 or bytes(values[:len(PNG_MARK)]) != PNG_MARK:
            return None
        began = time.perf_counter()
        if not self.book.forms.of(Picture.number).fits(values, current_bytes):
            return None
        row = self.book.upgrade(tag, Picture.number, ())
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        return {"form": Picture.number, "gain_bytes": current_bytes - int(row[3]), "seconds": round(elapsed, 6)}

    def _try_set_group(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention: test Form 3 (SetGroup) on one tensor and upgrade if it gains bytes and verifies bit-for-bit."""
        began = time.perf_counter()
        # Intention (BUILD_LOG 1607c): measured first, exactly; the form is made only when the measure says it gains.
        # BUILD_LOG 1608c: and made ONCE - by the book's own upgrade, which packs it, reads it back and compares
        # before anything is kept. It used to be packed, read back and compared here first, and then again there.
        if set_group_size(values) >= current_bytes:
            return None
        row = self.book.upgrade(tag, SetGroup.number, ())
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        gain = current_bytes - int(row[3])
        return {"form": SetGroup.number, "gain_bytes": gain, "seconds": round(elapsed, 6)}

    def _rows_size(self, values: np.ndarray) -> int | None:
        """Intention (BUILD_LOG 1600c): the bytes Form 4 (Rows) would take for this tensor - measured, nothing written.
        None when it has no rows (fewer than two dimensions) or no row of it repeats."""
        if values.ndim < 2 or int(values.shape[0]) < 2 or values.size == 0:
            return None
        raw = np.ascontiguousarray(values).view(np.uint8).reshape(int(values.shape[0]), -1)
        # Intention (BUILD_LOG 1607c): rows with different marks are different rows - when no two marks are the same
        # no row repeats, and the rows are not named one by one to learn it.
        if int(np.unique(row_marks(raw)).size) == int(raw.shape[0]):
            return None
        met, _where = distinct_rows(raw)
        if len(met) == int(raw.shape[0]):
            return None
        wide = 1 if len(met) <= 1 << 8 else 2 if len(met) <= 1 << 16 else 4
        return Rows.HEAD.size + int(raw.shape[0]) * wide + len(met) * int(raw.shape[1])

    def _try_rows(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention (BUILD_LOG 1600c): Form 4 (Rows) for a tensor some of whose rows repeat - its distinct rows kept
        once - when that is smaller than it is kept now AND NO BIGGER THAN THE SET-GROUP FORM WOULD BE (gain is the
        judge between the forms, not the order they are tried in). The book checks that it reads back bit for bit. A
        tensor kept so is also one the small arithmetic works on as it is kept (small_math/)."""
        size = self._rows_size(values)
        if size is None or size >= current_bytes or size > set_group_size(values):
            return None
        began = time.perf_counter()
        row = self.book.upgrade(tag, Rows.number, ())
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        return {"form": Rows.number, "gain_bytes": current_bytes - int(row[3]), "seconds": round(elapsed, 6)}

    def _next_rows(self) -> list:
        """Intention (BUILD_LOG 2234): and the tensors kept by form 5's zip-style coder, to be kept by the warp's own
        compression instead.
        Intention (BUILD_LOG 1602c): the largest tensors still kept whole that have not been tried with the forms
        there are now. Before 1600c every epoch took the same largest tensors again; 1600c went on down the book and
        began again at the top; now a tensor that was tried and could not be made smaller is passed over, so the
        epochs come to an end - an epoch with nothing left to try costs one look at the index - and a new tensor,
        or a new form, is taken up when it comes."""
        # Intention (BUILD_LOG 1604c): AND ONLY WHAT THE MACHINE HAS ROOM TO TRY, NOW. Trying a tensor takes several
        # times its size in memory (forms.py trying_room); the epoch used to take the largest tensors first whatever
        # the machine had - measured: 3.06 GB and still growing for one 622 MB tensor, on a machine of 15.7 GB, in
        # what would have been the runner's own process. A tensor too large for the room now is passed over, not
        # noted as tried, and is taken when there is room.
        room = int(self.room())
        found = []
        looked = self.book.index.execute(
            f"SELECT {COLUMNS} FROM tensor WHERE form IN (0, 5) AND bytes * 5 <= ? "
            "AND tag NOT IN (SELECT tag FROM tried WHERE forms >= ?) ORDER BY bytes DESC, tag ASC", (room, self.forms_now))
        try:
            for row in looked:
                if trying_room(int(row[3]), np.dtype(str(row[4])).itemsize) <= room:
                    found.append(row)
                    if len(found) >= self.max_tensors:
                        break
        finally:
            looked.close()
        return found

    def _cohort_that_fits(self, group: list, seconds=None) -> list:
        """Intention (BUILD_LOG 1604c, 1608c): as many of a cohort as the machine has room to hold together. The
        members are held once each and their base once; the base is made, and each member measured against it, a
        piece at a time - a piece of every member and thirteen more of working (the counts and the marks of one
        piece). Before 1608c the whole cohort was stacked and counted at once: three times each member and fourteen
        bytes for every byte of one. Fewer than two that fit is no cohort."""
        each = int(group[0][3])
        if not each:
            return group
        piece = min(each, forms.COUNTED_AT_ONCE)
        fits = max(0, (int(self.room()) - each - 13 * piece) // (each + piece))
        if seconds is not None:
            # Intention (BUILD_LOG 1609c): AND AS MANY AS THE TIME ALLOWS. Making the base compares every member with
            # every member (the square of the members, times the bytes of one); then each member is measured against
            # the base. With `compared` and `measured` bytes a second on this machine, the seconds for k members are
            # k*k*each/compared + k*each/measured - and the cohort is the largest k that fits the seconds left.
            # Measured 2026-11-13 on the live model book: an epoch took 64 same-shaped tensors of 42 MB as one cohort
            # - 172 GB of comparing for a turn of a few seconds.
            compared, measured = self._rates()
            square, straight = each / compared, each / measured
            left = max(0.0, float(seconds))
            fits = min(fits, int((-straight + (straight * straight + 4.0 * square * left) ** 0.5) / (2.0 * square)))
        return group[:fits]

    def _rates(self) -> tuple:
        """Intention (BUILD_LOG 1609c): (bytes compared and counted a second, bytes measured against a base a second) on
        this machine now - timed on one small piece of each kind of work a cohort try is made of, once for each epochs
        object. A measure, not a set number: a faster machine takes larger cohorts in the same time."""
        if self._measured is None:
            one = (np.arange(forms.COUNTED_AT_ONCE) % 251).astype(np.uint8)
            other = np.ascontiguousarray(one[::-1])
            began = time.perf_counter()
            make_group_base([one, other])   # two members: each compared with both - four pieces compared
            compared = 4 * int(one.size) / max(1e-9, time.perf_counter() - began)
            began = time.perf_counter()
            base_diff_size(one, other)
            self._measured = (compared, int(one.size) / max(1e-9, time.perf_counter() - began))
        return self._measured

    def _try_chunked(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention: test Form 2 (Chunked) when a tensor has repeated blocks or chunks shared in the book."""
        raw = np.ascontiguousarray(values).view(np.uint8).ravel()
        total = int(raw.size)
        if total < 64:
            return None
        began = time.perf_counter()
        # Pick a chunk size dividing `total` into 4..32 pieces.
        chunk_len = 0
        for parts in (16, 8, 4):
            if total % parts == 0 and (total // parts) >= 16:
                chunk_len = total // parts
                break
        if chunk_len <= 0:
            return None
        num_chunks = total // chunk_len
        pieces = [raw[i * chunk_len:(i + 1) * chunk_len] for i in range(num_chunks)]
        # Intention (BUILD_LOG 1607c): chunks with different hashes are different chunks - when no two hashes are the
        # same no chunk repeats, and no copy of the chunks is made to learn it (it used to take the tensor twice over).
        if len({hashlib.blake2b(piece, digest_size=16).digest() for piece in pieces}) >= num_chunks:
            return None
        unique_map: dict[bytes, np.ndarray] = {}
        for p in pieces:
            key = p.tobytes()
            if key not in unique_map:
                unique_map[key] = p.copy()
        if len(unique_map) >= num_chunks:
            return None
        unique_chunks = list(unique_map.values())
        form = Chunked()
        packed = form.pack(values, unique_chunks)
        new_chunk_bytes = sum(
            int(c.size) for c in unique_chunks if not self.book.has(tag_of(c))
        )
        if len(packed) + new_chunk_bytes >= current_bytes:
            return None
        unpacked = form.unpack(packed, values.dtype.str, values.shape, unique_chunks)
        if not _exact_match(values, unpacked):
            return None
        need_tags = tuple(self.book.put(c) for c in unique_chunks)
        # Fractal step: try SetGroup on each newly stored chunk as well.
        chunk_saved = 0
        for c_tag, c_arr in zip(need_tags, unique_chunks):
            c_row = self.book.where(c_tag)
            if c_row is not None and int(c_row[6]) == 0:
                sub = self._try_set_group(c_tag, c_arr, int(c_row[3]))
                if sub is not None:
                    chunk_saved += int(sub["gain_bytes"])
        row = self.book.upgrade(tag, Chunked.number, need_tags)
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        gain = current_bytes - (int(row[3]) + max(0, new_chunk_bytes - chunk_saved))
        return {"form": Chunked.number, "gain_bytes": max(1, gain), "seconds": round(elapsed, 6)}

    def _try_group_base_diff(self, group_rows: list[tuple]) -> dict:
        """Intention: test Form 1 (BaseDiff) across a cohort of same-shape, same-dtype tensors using either an
        existing member or a synthesized group-mode base, plus fractal SetGroup on the base itself."""
        upgraded = 0
        gain_bytes = 0
        began = time.perf_counter()
        if len(group_rows) < 2:
            return {"upgraded": 0, "gain_bytes": 0, "seconds": 0.0}
        tensors = []
        tags = []
        sizes = []
        for row in group_rows:
            t_tag = bytes(row[0])
            arr = self.book.at(tuple(row))
            tensors.append(arr)
            tags.append(t_tag)
            sizes.append(int(row[3]))
        base_arr = make_group_base(tensors)
        base_tag = tag_of(base_arr)
        base_already = self.book.has(base_tag)
        planned = []
        total_before = 0
        total_after = 0 if base_already else int(base_arr.nbytes)
        for t_tag, arr, cur_size in zip(tags, tensors, sizes):
            if t_tag == base_tag:
                continue
            # Intention (BUILD_LOG 1608c): each member's difference from the base is MEASURED, exactly, not made
            # (forms.py base_diff_size). It is made once, by the book's upgrade below - which reads it back and
            # compares before it is kept - and only for a member that gains, when the machine has room to make it.
            as_diff = base_diff_size(arr, base_arr)
            if as_diff < cur_size:
                # Intention (BUILD_LOG 1600c): gain is the judge between the forms. A tensor whose rows repeat, and
                # which would be smaller still as its distinct rows, is left for Form 4 (run_epoch tries it next).
                as_rows = self._rows_size(arr)
                if as_rows is not None and as_rows <= as_diff:
                    continue
                if trying_room(cur_size, arr.dtype.itemsize) > int(self.room()):
                    self.waits.add(t_tag)   # it would gain: it is not noted as tried, and comes up again
                    continue
                planned.append((t_tag, cur_size, as_diff))
                total_before += cur_size
                total_after += as_diff
        if not planned or total_after >= total_before:
            return {"upgraded": 0, "gain_bytes": 0, "seconds": round(time.perf_counter() - began, 6)}
        stored_base_tag = self.book.put(base_arr)
        # Fractal step: compress the shared base itself with Lanes (or SetGroup) if that gains even more bytes.
        base_row = self.book.where(stored_base_tag)
        base_saved = 0
        if base_row is not None and int(base_row[6]) == 0:
            sub = self._try_lanes(stored_base_tag, base_arr, int(base_row[3]))
            if sub is None:
                sub = self._try_set_group(stored_base_tag, base_arr, int(base_row[3]))
            if sub is not None:
                base_saved = int(sub["gain_bytes"])
        for t_tag, cur_size, _packed_len in planned:
            if t_tag == stored_base_tag:
                continue
            row = self.book.upgrade(t_tag, BaseDiff.number, (stored_base_tag,))
            if row is not None:
                upgraded += 1
                gain_bytes += cur_size - int(row[3])
        if not upgraded and not base_already:
            # Intention (BUILD_LOG 1602c): a base made for this cohort that no member came to lean on is let go at
            # once (held and let go, so its place is room again) - it used to stay in the book, pointed at by nothing.
            self.book.hold([stored_base_tag])
            self.book.let_go([stored_base_tag])
            return {"upgraded": 0, "gain_bytes": 0, "seconds": round(time.perf_counter() - began, 6)}
        net_gain = gain_bytes - (0 if base_already else max(0, int(base_arr.nbytes) - base_saved))
        return {
            "upgraded": upgraded,
            "gain_bytes": max(0, net_gain),
            "seconds": round(time.perf_counter() - began, 6),
        }

    def run_epoch(self) -> dict:
        """Intention: run one bounded separation epoch over the book, returning measured time and byte gains."""
        started = time.perf_counter()
        # Intention (BUILD_LOG 2230; relay Codex 595 / Muse 2326, 2333): which tensors THIS epoch made smaller, by name.
        # The book keeps every upgrade it made as tag -> row (`TensorBook.upgrade`, only after the new form read back
        # bit for bit); what is new or changed against this copy after the epoch is this epoch's own upgrades.
        upgrades_before = dict(self.book.upgraded)
        rows = self._next_rows()
        inspected = 0
        upgraded = 0
        gain_bytes = 0
        by_form = {BaseDiff.number: 0, Chunked.number: 0, SetGroup.number: 0, Rows.number: 0, Lanes.number: 0,
                   Picture.number: 0}
        # Same-(dtype, shape) tensors among these, for the cohort try (BaseDiff) when the first of them comes up.
        cohorts: dict[tuple[str, str], list[tuple]] = {}
        for row in rows:
            if int(row[3]) >= 32:
                cohorts.setdefault((str(row[4]), str(row[5])), []).append(tuple(row))
        cohort_tried: set = set()
        # Intention (BUILD_LOG 1609c): the members of a cohort that was cut to fit the room or the time. They are not
        # tried on their own in this epoch (and not noted as tried): they come up again and are tried together.
        later: set = set()
        no_gain: list = []
        looked = 0
        # Intention (BUILD_LOG 1602c): ONE PASS, AND EVERY TENSOR LOOKED AT IS PROGRESS. Every cohort used to be tried
        # first and only then the tensors one by one, with the time looked at between cohorts: on a book whose first
        # cohort outlasts the epoch's time no tensor was ever reached, and the next epoch began at the same cohort.
        # Now each tensor is taken in turn - its cohort tried when the first of the cohort comes up, then the tensor
        # itself - and the time is looked at before each tensor after the first, so an epoch always gets somewhere.
        for row in rows:
            if looked and time.perf_counter() - started >= self.time_budget_s:
                break
            looked += 1
            tag = bytes(row[0])
            key = (str(row[4]), str(row[5]))
            if key not in cohort_tried and len(cohorts.get(key, ())) >= 2:
                cohort_tried.add(key)
                together = self._cohort_that_fits(
                    cohorts[key], seconds=self.time_budget_s - (time.perf_counter() - started))
                res = self._try_group_base_diff(together)
                if len(together) >= 2:
                    later.update(bytes(member[0]) for member in cohorts[key][len(together):])
                if res["upgraded"] > 0:
                    upgraded += int(res["upgraded"])
                    gain_bytes += int(res["gain_bytes"])
                    by_form[BaseDiff.number] += int(res["upgraded"])
            if tag in later:
                continue
            fresh = self.book.where(tag)
            # Intention (BUILD_LOG 2234): a tensor kept by form 5's zip-style coder is taken up again, to be kept by
            # the warp's own compression instead (form 7); every other form already chosen stays.
            if fresh is None or int(fresh[6]) not in (0, Lanes.number):
                continue
            # Intention (BUILD_LOG 2252): a form-5 tensor whose lanes are kept as they are, by their set group or
            # against Zipf (the warp's own coder) is already the warp's own - only a zip-coded one is taken up again.
            if int(fresh[6]) == Lanes.number and not uses_zip(
                    self.book._kept_bytes(fresh[1], int(fresh[2]), int(fresh[3]))):
                continue
            cur_bytes = int(fresh[3])
            if cur_bytes < 16:
                no_gain.append(tag)
                continue
            inspected += 1
            values = self.book.at(tuple(fresh))
            pc = self._try_picture(tag, values, cur_bytes)
            if pc is not None:
                upgraded += 1
                gain_bytes += int(pc["gain_bytes"])
                by_form[Picture.number] += 1
                continue
            got = self._try_mined(tag, values, cur_bytes, int(fresh[6]), rows, started)
            if got is not None:
                upgraded += 1
                gain_bytes += int(got["gain_bytes"])
                by_form[got["form"]] = by_form.get(got["form"], 0) + 1
                continue
            if tag not in self.waits:
                no_gain.append(tag)
        if no_gain:
            with self.book.writing():
                self.book.index.executemany("INSERT OR REPLACE INTO tried VALUES (?, ?)",
                                            [(tag, self.forms_now) for tag in no_gain])
        owed = self._owed_own(started, rows)
        upgraded += owed["upgraded"]
        gain_bytes += owed["gain_bytes"]
        # Intention (BUILD_LOG 1602c): the time is rounded only where it is said. Rounded first, an epoch with nothing
        # to do took "0.0 s" and the gain a second was a division by nought - it stopped the whole keeping step.
        elapsed = max(1e-6, time.perf_counter() - started)
        named = upgraded_names(upgrades_before, self.book.upgraded)
        return {
            "upgraded_tensors": named,
            "upgraded_tensors_not_named": 0,
            "inspected": inspected,
            "upgraded": upgraded,
            "gain_bytes": gain_bytes,
            "by_form": by_form,
            "seconds": round(elapsed, 4),
            "gain_per_second": round(gain_bytes / elapsed, 2),
            "left_to_try": self._left(),
            "room": int(self.room()),
            "too_large_for_the_room": self._waiting() + len(self.waits),
        }

    def _waiting(self) -> int:
        """Intention (BUILD_LOG 1604c): how many tensors not tried yet are too large to try in the room the machine
        has now."""
        room, wide, waiting = int(self.room()), {}, 0
        looked = self.book.index.execute(
            "SELECT bytes, dtype FROM tensor WHERE form = 0 AND bytes * 11 > ? "
            "AND tag NOT IN (SELECT tag FROM tried WHERE forms >= ?)", (room, self.forms_now))
        try:
            for size, kind in looked:
                if kind not in wide:
                    wide[kind] = np.dtype(str(kind)).itemsize
                waiting += trying_room(int(size), wide[kind]) > room
        finally:
            looked.close()
        return int(waiting)

    def _left(self) -> int:
        """Intention (BUILD_LOG 1602c): how many tensors kept whole have not been tried yet - nought when the epochs
        have been through the book."""
        return int(self.book.index.execute(
            "SELECT COUNT(*) FROM tensor WHERE form = 0 AND tag NOT IN (SELECT tag FROM tried WHERE forms >= ?)",
            (self.forms_now,)).fetchone()[0])
