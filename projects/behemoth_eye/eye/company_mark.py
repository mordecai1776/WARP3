# WARP3/projects/behemoth_eye/eye/company_mark.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/company_mark.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all, the
#              save line's "company_overlap");
#              projects/behemoth_eye/eye/tests/test_a_child_marks_its_company_reads.py.
#  Uses      : stdlib hashlib, os, time, pathlib; warp2/record/kept_file.py (the step file, BUILD_LOG 2991).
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
#    BUILD_LOG 2988 (Muse 3826): the line names each child's step - this
#    child's and the earlier one's - so the share is never read without
#    knowing whether the two children were doing the same kind of work. The
#    step is kept in a small <mark>.json beside each mark.
#    BUILD_LOG 2989 (Muse 3829): the line also says on its face whether the
#    two steps are the same ("same_step": true / false / "not known ..."),
#    so the same-step count can be read off the line without joining it to
#    anything else.
#    BUILD_LOG 2995 (Muse 3835): the line also says on its face what KIND
#    each side is - "kind" / "with_kind": "runner", "child" or "not known" -
#    so a runner's mark is told from a child's without the reader having to
#    know the runner's step name.
#  User intention (Andrew, 2026-10-25): concept pairs are saved and retrained,
#    not thrown away - this measures whether the same company comes back.
# ============================================================================
from __future__ import annotations

import hashlib
import json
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
# Intention (BUILD_LOG 2988): the child's step as the supervisor hands it (warp2/record/supervisor.py STEP_ENV and
# save_phases.py STEP_ENV are the same text); unset in the runner itself.
STEP_ENV = "WARP3_CHILD_STEP"
RUNNER_STEP = "runner (not a child)"
# Intention: what an earlier mark made before its step was kept says, rather than a guess.
NOT_KEPT = "not kept (mark made before BUILD_LOG 2988)"
# Intention (BUILD_LOG 2989): what "same_step" says when the earlier child's step is not known.
NOT_KNOWN = "not known (the earlier child's step was not kept or could not be read)"


def same_step(step: str, with_step: str):
    """Intention (Muse 3829): True or False when both steps are known; said plainly, not guessed, when not."""
    if with_step == NOT_KEPT or str(with_step).startswith("unreadable:"):
        return NOT_KNOWN
    return str(step) == str(with_step)


# Intention (BUILD_LOG 2995; Muse 3835): the kinds a mark's maker can be, said on the line's face.
RUNNER = "runner"
CHILD = "child"
KIND_NOT_KNOWN = "not known"


def kind_of(step: str) -> str:
    """Intention (Muse 3835): "runner" for the runner's own mark, "child" for a child's known step, and "not known"
    when the step was not kept or could not be read - never a guess."""
    if same_step(step, step) == NOT_KNOWN:
        return KIND_NOT_KNOWN
    return RUNNER if str(step) == RUNNER_STEP else CHILD


def my_step() -> str:
    """Intention (Muse 3826): the step this process works for - the child's own, or the runner's."""
    return os.environ.get(STEP_ENV) or RUNNER_STEP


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

    def __init__(self, home, own: str = OWN, step: str | None = None) -> None:
        """Intention: the marks live in the Eye's folder; `own` names this child's mark, `step` its work."""
        self.folder = Path(home) / FOLDER
        self.own = str(own)
        self.step = str(step) if step else my_step()

    def step_of(self, mark: Path) -> str:
        """Intention (Muse 3826): the step a kept mark's child worked for, read from beside it; said plainly when
        it was not kept or cannot be read."""
        # Intention (BUILD_LOG 2991): read through warp2/record/kept_file.py - only a missing file is "not kept".
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            kept = read_kept(mark.with_suffix(".json"), None)
        except UnreadableKept as why:
            return f"unreadable: {type(why).__name__}: {why}"
        if kept is None:
            return NOT_KEPT
        if not isinstance(kept, dict):
            return f"unreadable: the step file holds a {type(kept).__name__}, not a mapping"
        return str(kept.get("step") or NOT_KEPT)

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
        line = {"is": IS, "child": self.own, "step": self.step, "kind": kind_of(self.step), "of_company_reads": len(names), "mark_bits": BITS,
                "hashes": HASHES, "mine_filled": mine.filled()}
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            # Intention: the earlier mark is chosen before this child's is written, so it is never compared to itself.
            other = self.earlier()
            path = self.folder / f"{self.own}.bits"
            temp = path.with_suffix(".tmp")
            temp.write_bytes(bytes(mine.bits))
            os.replace(temp, path)
            # Intention (BUILD_LOG 2988): the child's step kept beside its mark, for the next child's line.
            # BUILD_LOG 2991: written whole through kept_file.write_kept, never torn.
            from warp2.record.kept_file import write_kept
            write_kept(path.with_suffix(".json"), {"step": self.step})
        except OSError as why:
            line["error"] = f"{type(why).__name__}: {why}"
            return line
        if other is None:
            line.update(with_child=None, probably_read_before=None, note="no earlier child's mark yet")
            return line
        theirs = BitMark(other.read_bytes())
        with_step = self.step_of(other)
        line.update(with_child=other.stem, with_step=with_step, with_kind=kind_of(with_step),
                    same_step=same_step(self.step, with_step),
                    their_filled=theirs.filled(), probably_read_before=sum(1 for name in names if theirs.has(name)))
        return line
