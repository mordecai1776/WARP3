# WARP2/warp2/record/reset.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/reset.py
#  Used by   : warp2/run.py (the `reset` verb).
#  Uses      : warp2/util.py (now_iso); stdlib pathlib, shutil.
#  Description:
#    Put the machine back to a clean start, in named parts, keeping everything
#    it takes away.
#  User intention (Andrew, 2026-09-12):
#    "you need to be able to reset all of the systems."
#
#    WHY THIS IS NEEDED AND WHY IT IS NEEDED NOW. Every reading the machine
#    makes about itself is shaped by what it has already done — how competent
#    it thinks it is, which mistake it thinks is worst, which references it has
#    been trained on, which units it is holding down and why. After a run of
#    behaviour that turned out to be wrong, those readings are wrong too, and
#    no amount of fixing the code changes what is already written down. On
#    2026-09-12 the record held a picture of a cat refused six times that was
#    aiming every training round, forty references fetched by a search that had
#    gone off after the wrong words, and three adapters trained on the same
#    corpus. Starting again is the only way to see whether the fixed machine
#    works.
#
#    NOTHING IS DELETED. Everything a reset takes is moved into one dated
#    folder under the state directory, so a reset is a thing that can be undone
#    by hand and a thing a person can look at afterwards. That is this tree's
#    own rule — dehydrate, never delete — and a reset is exactly the moment
#    somebody most wants it to have been followed.
#
#    AND IT NEVER TOUCHES THE SOURCE. Only paths inside the state directory are
#    ever moved. The machine's own code, the projects it works on, and the
#    roster are not state and are not a reset's business.
# ============================================================================
from __future__ import annotations

import shutil
from pathlib import Path

from warp2.util import now_iso

# Where a reset puts what it takes. Dated, so two resets never collide and the
# order they happened in is readable from the names alone.
KEPT = "_reset"

# What each part covers, named for the system a person would say they want
# back. Paths are relative to the state directory and may be files or folders;
# one that is not there is simply not part of that reset.
PARTS: dict = {
    "record": ("journals", "receipts", "writes"),
    "facts": ("facts", "facts.db", "store", "store.sqlite3", "carry.json"),
    "training": ("datasets", "checkpoints", "training", "evaluations"),
    # Intention: THE EYE'S WEIGHTS BELONG WITH THE PICTURES. `state/models`
    # holds `eye_image_model.json`, which IS the image model — put with the
    # code training by mistake, resetting the pictures would have cleared the
    # ledger and left the weights. MEASURED 2026-09-12: those weights had been
    # trained on a stone wall, a spider's face and three whisky bottles, all
    # admitted as references for "cat", and the model's reader scores fell from
    # 0.3 to 0.0. Clearing the ledger without the weights would have left the
    # damage and thrown away the evidence of it.
    "images": ("visual_learning", "images", "centering_image", "practice", "models"),
    "timing": ("deadlines.json",),
    "asked": ("asked", "personality", "window.html"),
    "activity": ("activity", "diagnostics"),
    "evidence": ("evidence",),
}

# Intention: `everything` is spelled out rather than "all the keys", because a
# part added later should have to be thought about before a reset takes it.
EVERYTHING = ("record", "facts", "training", "images", "timing", "asked",
              "activity", "evidence")


def named(parts=()) -> tuple:
    """The parts a caller asked for, or all of them, refusing what is unknown.

    Intention: a typo must not quietly reset less than the person asked for —
    "reset facs" resetting nothing while reporting success is how somebody
    concludes the reset does not work.
    """
    wanted = tuple(str(one).strip().lower() for one in (parts or ()) if str(one).strip())
    if not wanted or wanted == ("all",):
        return EVERYTHING, ()
    good = tuple(one for one in wanted if one in PARTS)
    return good, tuple(one for one in wanted if one not in PARTS)


class Reset:
    """Put named systems back to a clean start, keeping what it takes."""

    def __init__(self, state) -> None:
        """Intention: keep the state folder that is reset."""
        self.state = Path(state)

    def would(self, parts=()) -> dict:
        """What a reset would take, and what it weighs. Changes nothing.

        Intention: PREVIEW BY DEFAULT. A tool that is only safe in an emergency
        is only ever run in one — the same rule `keep` follows two files over.
        """
        wanted, unknown = named(parts)
        found, bytes_total = [], 0
        for part in wanted:
            for name in PARTS[part]:
                here = self.state / name
                if not here.exists():
                    continue
                size = self._weigh(here)
                bytes_total += size
                found.append({"part": part, "name": name, "bytes": size,
                              "kind": "folder" if here.is_dir() else "file"})
        return {"parts": list(wanted), "unknown": list(unknown),
                "items": found, "bytes": bytes_total,
                "kept_under": str(self.state / KEPT)}

    def take(self, parts=(), why: str = "") -> dict:
        """Move the named systems aside. Nothing is deleted.

        Intention: moved, one at a time, and what could not be moved is
        reported rather than raised. A file the sync client is holding — this
        tree lives on OneDrive and that has already ended one sitting — must
        leave the rest of the reset done and say which one it was.
        """
        plan = self.would(parts)
        if not plan["items"]:
            return {**plan, "moved": [], "refused": [], "into": "", "at": now_iso()}
        into = self.state / KEPT / self._stamp()
        into.mkdir(parents=True, exist_ok=True)
        moved, refused = [], []
        for item in plan["items"]:
            here = self.state / item["name"]
            try:
                shutil.move(str(here), str(into / item["name"]))
                moved.append(item)
            except OSError as refusal:
                refused.append({**item, "why": f"{type(refusal).__name__}: {refusal}"})
        (into / "why.txt").write_text(
            f"{now_iso()}\nparts: {', '.join(plan['parts'])}\n{why or 'no reason given'}\n",
            encoding="utf-8")
        return {**plan, "moved": moved, "refused": refused,
                "into": str(into), "at": now_iso()}

    @staticmethod
    def _stamp() -> str:
        """Intention: the current time as a short name-safe stamp, used to name the folder old state is kept in."""
        return now_iso().replace(":", "").replace("-", "").split(".")[0]

    def _weigh(self, here: Path) -> int:
        """How much this is, in bytes, and never raising on the way.

        Intention: a weight is for a person to read before deciding. A folder
        that cannot be walked is worth reporting as zero, not worth stopping a
        preview over.
        """
        if here.is_file():
            try:
                return here.stat().st_size
            except OSError:
                return 0
        total = 0
        try:
            for one in here.rglob("*"):
                if one.is_file():
                    try:
                        total += one.stat().st_size
                    except OSError:
                        pass
        except OSError:
            pass
        return total
