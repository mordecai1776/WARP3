# WARP3/warp2/room/eye_book_readback_job.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/eye_book_readback_job.py
#  Used by   : warp2/room/odd_jobs.py (JOBS, after the side steps), warp2/work/side/eye_book_small.py
#              (KeepEyeBookSmallStep.after_child calls owe), warp2/room/tests/
#              test_the_first_upgraded_tensor_is_read_back_by_a_fresh_process.py.
#  Uses      : warp2/room/odd_job.py (OddJob, room_folder), warp2/record/kept_file.py (read_kept, write_kept),
#              warp2/work/side/eye_book_small.py (eye_book - the Eye's book through its one door),
#              projects/behemoth_eye/eye/held_small/book.py (tag_of); (stdlib) json, os, time, pathlib.
#  Description:
#    THE FIRST TENSOR A TURN UPGRADED, READ BACK BY A FRESH PROCESS. keep_eye_book_small checks each tensor it
#    makes smaller while it is making it - that proves it was written right at the time. It does not prove the
#    book gives the same tensor back once the process that wrote it has ended. So:
#      1. When a turn of keep_eye_book_small has upgraded or made smaller any tensor, the first one is OWED a
#         read-back: its book, its tag, and the turn's gain line beside it (state/room/eye_book_readback_owed.json).
#      2. This odd job has work while a read-back is owed and keep_eye_book_small is not running anywhere. Odd jobs
#         run one at a time, each in its own child, so its process is a fresh one started after the writer ended.
#      3. It opens the book, reads that tensor back by its tag, and takes the tag again from what it read. The tag
#         is the blake2b of the tensor's kind, shape and values (book.tag_of), so the expected hash IS the original
#         uncompressed content's hash and the read hash is taken over the same uncompressed bytes - like against
#         like. Said with the tensor's identity (tag, dtype, shape, form, bytes, page) and the book's upgrade count
#         at that moment (its version), and kept, with the gain line, in state/room/eye_book_readback.jsonl.
#    One matching tensor proves that tensor reads back after its writer ended; not every tensor, and not crash
#    durability. Nothing is trained or compressed here, and nothing forces a turn.
#  User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger
#    than they were before"; 2026-11-10 20:03: "It should not change what it sees just make it all in dehydrated
#    tag forms."). The bar (a contact's, accepted by protocol): Codex 768 via Muse 3041 - a fresh separate process
#    after the naturally successful child ends; identity, dtype/shape, version evidence, expected and read hash,
#    beside the turn's gain line. BUILD_LOG 2591.
# ============================================================================
"""The first tensor a book-keeping turn upgraded, read back from the closed book by a fresh process."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.room.odd_job import OddJob, room_folder

OWED = "eye_book_readback_owed.json"
DONE = "eye_book_readback.jsonl"
WRITER = "keep_eye_book_small"
# Intention: the turn's gain line - what the turn said it did - carried beside the read-back it is tied to.
GAIN_KEYS = ("upgraded", "gain_bytes", "made_smaller", "made_smaller_gain_bytes", "kept_back_upgraded",
             "kept_back_gain_bytes", "pages_before", "pages_after")


def first_unit(value) -> tuple | None:
    """Intention: (book, tag hex, how it was found) of the first tensor a turn's answer names as upgraded - the Eye's
    book's epochs first, then its whole weights made smaller, then the kept-back book's epochs; None when it names
    none."""
    if not isinstance(value, dict):
        return None
    named = list(value.get("upgraded_tensors") or [])
    if named and named[0].get("tag"):
        return "eye", str(named[0]["tag"]), "epoch"
    made = value.get("made_smaller_first")
    if isinstance(made, dict) and made.get("tag"):
        return "eye", str(made["tag"]), "made smaller"
    kept = list(value.get("kept_back_upgraded_tensors") or [])
    if kept and kept[0].get("tag"):
        return "kept_back", str(kept[0]["tag"]), "kept-back epoch"
    return None


def owe(state, value, clock=time.time) -> bool:
    """Intention: a turn that upgraded a tensor owes its first one a read-back - kept with the turn's gain line and
    the writer's process number. A turn that upgraded none owes nothing (and an older owed one stays owed)."""
    unit = first_unit(value)
    if unit is None:
        return False
    book, tag, found = unit
    write_kept(room_folder(state) / OWED, {
        "book": book, "tag": tag, "found_by": found, "owed_at": clock(), "writer_pid": os.getpid(),
        "gain": {key: value.get(key) for key in GAIN_KEYS if key in value}})
    return True


def open_book(state, book: str):
    """Intention: the book named - the Eye's book through its one door, or the book it keeps back beside it."""
    from warp2.work.side.eye_book_small import eye_book
    opened = eye_book(state)
    return opened.kept_back().book if book == "kept_back" else opened


def read_back(book, tag_hex: str) -> dict:
    """Intention: one tensor read back from an open book by its tag, its tag taken again from the values read - with
    its identity and the book's upgrade count (its version) as they are at this moment."""
    from projects.behemoth_eye.eye.held_small.book import tag_of
    tag = bytes.fromhex(tag_hex)
    found = book.where(tag)
    if found is None:
        return {"tag": tag_hex, "held": False, "same": False}
    _tag, page, start, size, dtype, shape, form, _needs = found
    values = book.get(tag)
    read = tag_of(values).hex()
    return {"tag": tag_hex, "held": True, "dtype": str(dtype), "shape": str(shape), "form": int(form),
            "bytes": int(size), "page": str(page), "place": int(start), "book_upgrades": int(book._turn()),
            "expected_hash": tag_hex, "read_hash": read, "hash": "blake2b-16 of dtype|shape|uncompressed values",
            "same": read == tag_hex}


def writer_running(state) -> bool:
    """Intention: whether keep_eye_book_small is being done now - in the runner, or as an odd job. A file that
    cannot be read now is taken as "running", so the read-back waits rather than reading beside its writer."""
    try:
        doing = read_kept(Path(state) / "lanes" / "continuous.now.json", dict) or {}
        odd = read_kept(room_folder(state) / "side_step.now.json", dict) or {}
    except Exception:  # fault: ok - not known is not "ended"; the read-back waits for a later look
        return True
    return doing.get("doing") == WRITER or odd.get("verb") == WRITER


class EyeBookReadBack(OddJob):
    """Intention: the owed read-back done in a fresh process, kept with its gain line, and owed no more."""

    name = "eye_book_readback"
    adapts = True

    def __init__(self, opener=open_book, clock=time.time) -> None:
        """Intention: how a book is opened and the clock - both can be given by a test."""
        self.opener, self.clock = opener, clock

    def waits(self, state) -> bool:
        """Intention: work while a read-back is owed and its writer is not running anywhere."""
        return bool(read_kept(room_folder(state) / OWED, dict)) and not writer_running(state)

    def work(self, state, stop, say) -> None:
        """Intention: the owed tensor read back here, said, kept beside its gain line, and owed no more. A book that
        cannot be opened or read is kept as that (with the error), so the line is never silent."""
        home = room_folder(state)
        owed = read_kept(home / OWED, dict) or {}
        if not owed:
            return
        try:
            back = read_back(self.opener(state, owed["book"]), owed["tag"])
        except Exception as error:  # fault: ok - a read that fails is the finding; it is kept and said, not hidden
            back = {"tag": owed.get("tag"), "same": False, "error": f"{type(error).__name__}: {error}"}
        line = {"at": self.clock(), "reader_pid": os.getpid(), "book": owed.get("book"),
                "found_by": owed.get("found_by"), "writer_pid": owed.get("writer_pid"),
                "owed_at": owed.get("owed_at"), "gain": owed.get("gain"), "readback": back}
        with open(home / DONE, "a", encoding="utf-8") as kept:
            kept.write(json.dumps(line, default=str) + "\n")
        write_kept(home / OWED, {})
        say(f"eye book read-back: tensor {back.get('tag')} in the {owed.get('book')} book read back by a fresh process "
            f"(pid {os.getpid()}, writer {owed.get('writer_pid')}): "
            + ("the same" if back.get("same") else f"NOT the same {back.get('error') or back.get('read_hash')}"))
