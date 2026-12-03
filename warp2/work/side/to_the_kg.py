# WARP3/warp2/work/side/to_the_kg.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/to_the_kg.py
#  Used by   : warp2/work/side/turns.py (ORDER, after dehydrate_what_is_not);
#              warp2/work/side/tests/test_the_folder_to_the_kg.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/corpus/convert/outside.py
#              (bring_in - the warp's own door for things from outside: every
#              file dehydrated by the text keeper, then compressed in its part,
#              each given back byte for byte before the KG is told and the file
#              removed);
#              warp2/record/kept_file.py (read_kept, write_kept);
#              projects/behemoth_eye/eye/turn_clock.py (the turn it runs
#              inside); (stdlib) hashlib, shutil, time, pathlib.
#  Description:
#    THE FOLDER TO THE KG. WARP3/to_the_kg/ is where every new file from the
#    builders' side goes - handoffs, relay replies, notes, design words. Each
#    turn, in a child process, what is in it is dehydrated, then compressed,
#    into the KG through the warp's own door (collection "to_the_kg", in
#    corpus/text/to_the_kg: every file dehydrated first - text, or any other
#    file as its very bytes - and its part then coded to its information;
#    never only compressed, BUILD_LOG 2258), proved by
#    giving it back byte for byte, named in the KG (kind kept_file, sha256,
#    bytes, kept_in, came_from), and only then taken out of the folder. A file
#    that does not come back the same stays in the folder, and is counted.
#    AND HIS DESIGN, EACH TIME IT CHANGES: design/ANDREW_DESIGN.md is copied
#    into the folder under its own time (ANDREW_DESIGN-<UTC>.md) whenever its
#    sha256 is not the last one sent (state/corpus/to_the_kg_sent.json), so
#    every version of his words is in the KG, none written over.
#    The step says it is behind while the folder holds a file or the design
#    has changed, so it gets the next turn that is not training.
#  User intention (Andrew, 2026-11-26, asked "Was that MD dehydrated and put
#    in the kg" and told it was not): "Let's build a folder for all the new
#    ones from this side to go and dehydrated and compressed to the kg from
#    there." BUILD_LOG 2257. (Then:) "Always dehydrated then compressed never
#    just compressed" - BUILD_LOG 2258.
# ============================================================================
"""The folder from the builders' side, dehydrated and compressed into the KG."""
from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path

from warp2.work.side.step import Step

# Intention: the folder's name under WARP3, and its collection in the corpus. Not "dehydrated" in the name: the door
# passes over anything whose path says it is dehydrated already (outside.already_dehydrated).
FOLDER = "to_the_kg"
COLLECTION = "to_the_kg"
# Intention: his design, sent in each time it changes.
DESIGN = Path("design") / "ANDREW_DESIGN.md"


def folder_of(root) -> Path:
    """Intention: the folder to the KG under WARP3, made when it is not there."""
    folder = Path(root) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _sent_book(state) -> Path:
    """Intention: where the sha256 of the last design sent in is kept."""
    return Path(state) / "corpus" / "to_the_kg_sent.json"


def design_changed(root, state) -> bool:
    """Intention: whether his design's bytes are not the last ones sent in."""
    from warp2.record.kept_file import read_kept
    design = Path(root) / DESIGN
    if not design.is_file():
        return False
    sent = read_kept(_sent_book(state), dict)
    return hashlib.sha256(design.read_bytes()).hexdigest() != (sent or {}).get("design_sha256")


def send_design(root, state) -> str:
    """Intention: a copy of his design put in the folder under its own time, when it changed; its name, or ""."""
    from warp2.record.kept_file import read_kept, write_kept
    if not design_changed(root, state):
        return ""
    design = Path(root) / DESIGN
    raw = design.read_bytes()
    name = f"{design.stem}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}{design.suffix}"
    shutil.copyfile(design, folder_of(root) / name)
    sent = dict(read_kept(_sent_book(state), dict) or {})
    sent.update(design_sha256=hashlib.sha256(raw).hexdigest(), design_sent_as=name)
    write_kept(_sent_book(state), sent, indent=1)
    return name


def waiting(root) -> int:
    """Intention: how many files are in the folder now."""
    return sum(1 for p in folder_of(root).rglob("*") if p.is_file())


class ToTheKg:
    """Intention: one turn of it, as plain values (WARP3 and the state folder) so it crosses into a spawned child."""

    def __init__(self, root, state) -> None:
        """Intention: the two folders, kept as text."""
        self.root, self.state = str(root), str(state)

    def __call__(self) -> dict:
        """Intention: the design sent in when it changed, then the folder brought in while the turn lasts."""
        from warp2.corpus.convert.outside import bring_in
        sent = send_design(self.root, self.state)
        seconds = _left()
        done = bring_in(Path(self.state), COLLECTION, folder_of(self.root), say=lambda _line: None, seconds=seconds)
        kept = int(done.get("files", 0))
        return {"did": "kept in the kg" if kept else "nothing new", "files_kept": kept,
                "bytes_kept": int(done.get("bytes", 0)), "corpus_bytes": int(done.get("corpus_bytes", 0)),
                "left_in_folder": int(done.get("left", 0)), "not_given_back": int(done.get("not_given_back", 0)),
                "design_sent": sent}


def _left() -> float | None:
    """Intention: the seconds left of the turn this runs inside; None with no turn (then no end is set)."""
    from projects.behemoth_eye.eye.turn_clock import current
    clock = current()
    left = clock.left() if clock is not None else None
    return None if left is None else max(0.0, float(left))


class ToTheKgStep(Step):
    """Intention: each turn it gets, the folder to the KG emptied into the KG, every file proved first."""

    verb = "bring_the_folder_to_the_kg"
    target = "folder:to_the_kg"
    produced = ("state:corpus",)

    def child(self):
        """Intention: the turn's work as a child body (plain values: WARP3 and the state folder)."""
        return ToTheKg(str(self.shared.root), str(self.shared.state))

    def body(self) -> dict:
        """Intention: run here only when the child was not wanted (a stand-in loop); the same work."""
        value = ToTheKg(str(self.shared.root), str(self.shared.state))()
        self.after_child(value)
        return value

    def behind(self) -> bool:
        """Intention: behind while the folder holds a file or his design changed - so it is given the next turn."""
        try:
            return waiting(self.shared.root) > 0 or design_changed(self.shared.root, self.shared.state)
        except Exception:  # fault: ok a folder that cannot be read now is not behind; the next look reads it
            return False

    def after_child(self, value) -> None:
        """Intention: what came into the KG, said in the thread - only when something did."""
        if not isinstance(value, dict) or not value.get("files_kept"):
            return
        self.shared.tell(f"Into the KG from {FOLDER}/: {value['files_kept']:,} files, "
                         f"{value['bytes_kept'] / 2 ** 10:.1f} KB; left in the folder: {value['left_in_folder']:,}.")
