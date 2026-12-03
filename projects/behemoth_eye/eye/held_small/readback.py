# WARP3/projects/behemoth_eye/eye/held_small/readback.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/readback.py
#  Used by   : eye/held_small/door.py (keep_only - every save's receipt),
#              eye/held_small/tests/.
#  Uses      : eye/held_small/same.py (parts); warp2/ask/thread.py (Thread -
#              a mismatch raised in the conversation); (stdlib) json, time,
#              logging, pathlib.
#  Description:
#    THE RECEIPT OF A SAVE'S READ-BACK. keep_only writes a pair small, reads
#    it back and compares the two exactly. This says the result of that
#    check in one line: the pair's name, how many fields were compared, all
#    exact yes or no, how many fields differed and the first that did. The
#    line is said in the log and kept in
#    <eye>/pairs_small/readback_receipts.jsonl, so "saved" in the record is
#    shown to be "read back the same", not only "no crash".
#  User intention (Andrew, 2026-11-10 20:03): "It should not change what it
#    sees just make it all in dehydrated tag forms." Muse-2151/2152 (a
#    contact's bar, accepted by protocol): one line per save - file, field
#    count, all exact yes/no, first differing field and how many differed.
#    BUILD_LOG 2172. Muse-2155 (a contact's bar, accepted by protocol): a
#    receipt that says "all exact no" is also raised for a person to look at,
#    in the conversation (asked/talking.jsonl), with the row - raise, don't
#    halt. BUILD_LOG 2173.
# ============================================================================
"""One save's read-back check, said in one line and kept."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from .same import parts

SAID = logging.getLogger(__name__)
RECEIPTS = "readback_receipts.jsonl"


class ReadBack:
    """Intention: the exact comparison of what was saved against what was read back, field by field."""

    def __init__(self, saved, back) -> None:
        """Intention: compare every field; a dict is compared name by name in its order, anything else as one field."""
        if isinstance(saved, dict) and isinstance(back, dict) and list(saved) == list(back):
            self.fields = len(saved)
            found = (parts(saved[name], back[name], f"/{name}") for name in saved)
        else:
            self.fields = 1
            found = iter([parts(saved, back)])
        self.differ = [said for said in found if said]

    @property
    def exact(self) -> bool:
        """Intention: every field read back the same."""
        return not self.differ

    @property
    def first(self) -> str:
        """Intention: where the first differing field parted, or "" when none did."""
        return self.differ[0] if self.differ else ""

    def line(self, name: str) -> str:
        """Intention: the receipt in one plain line."""
        return (f"read back {name}: {self.fields} fields, all exact {'yes' if self.exact else 'no'}"
                + ("" if self.exact else f", {len(self.differ)} differed, first {self.first}"))

    def keep(self, folder: Path, name: str) -> None:
        """Intention: the receipt said in the log and added to the receipts file beside the small forms. A receipt
        that cannot be written is said, and never stops the save it describes."""
        SAID.info(self.line(name))
        row = {"at": time.time(), "name": name, "fields": self.fields, "exact": self.exact,
               "differed": len(self.differ), "first": self.first}
        try:
            with (Path(folder) / RECEIPTS).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
        except OSError as err:  # fault: ok - the save is done; only its receipt is missed, and said
            SAID.warning("receipt for %s not kept (%s: %s)", name, type(err).__name__, err)
        if not self.exact:
            Raised(folder).tell(self.line(name), row)


class Raised:
    """Intention (Muse-2155, BUILD_LOG 2173): a save that did not read back the same is put before a person, in the
    warp's conversation, so the next mismatch is not taken for the first. It never stops the run: the pair is already
    kept whole as a file."""

    def __init__(self, small) -> None:
        """Intention: the state folder is found from where the small forms live - <state>/models/eye/pairs_small.
        Any other place has no conversation beside it, and that is said, not guessed."""
        small = Path(small)
        layout = small.parent.name == "eye" and small.parent.parent.name == "models"
        self.state = small.parent.parent.parent if layout else None
        self.small = small

    def tell(self, line: str, row: dict) -> None:
        """Intention: one system turn in the conversation, with the receipt row. A turn that cannot be written is
        said in the log, and never stops the save."""
        if self.state is None:
            SAID.warning("read-back mismatch not raised: %s is not <state>/models/eye/pairs_small (%s)", self.small, line)
            return
        from warp2.ask.thread import Thread, WARP
        said = f"A pair did not read back the same from its small form; it was kept whole as a file. {line}"
        try:
            Thread(self.state).add(WARP, said, system=True, grounds=f"read-back receipt {json.dumps(row)}")
        except Exception as err:  # fault: ok - the pair is kept whole; only the raise is missed, and said
            SAID.warning("read-back mismatch not raised (%s: %s): %s", type(err).__name__, err, line)
