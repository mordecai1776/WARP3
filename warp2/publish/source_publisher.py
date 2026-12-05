# WARP3/warp2/publish/source_publisher.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/source_publisher.py
#  Used by   : warp2/work/side/publish_source.py (PublishSourceStep: its turn, and `behind`), warp2/publish/tests/.
#  Uses      : warp2/publish/source_place.py (SourcePlace, BRANCH, says_nothing), warp2/publish/compromising.py,
#              warp2/record/kept_file.py (the private words); docs/BUILD_LOG.md (which build the tree is at).
#  Description:
#    ONE TURN OF SENDING THE SOURCE, the way the seed is sent. Everything that would go out - each file changed
#    since the last record, and each file recorded since the last send - is read where it lies and checked for
#    anything that could help someone into a machine (compromising.py) and for any of the owner's private words
#    (state/publish/private_words.json: a list he keeps on this machine, never in the tree). The address this
#    machine would sign a record with, and the address on every record not yet sent, must be one that names no
#    private mailbox. Clean: what changed is recorded as one commit named for the build the tree is at, and the
#    one branch is sent. Anything found: nothing is recorded, nothing is sent, and what was found, and where,
#    is said - never the private word itself.
#    Found 2026-12-03: the first send carried Andrew's own address on 17 commits and in two files, because the
#    send was done by hand with a warning in place of a check.
#  User intention (Andrew, 2026-12-03 02:35): "WHY DID YOU NOT REDACT MY EMAIL". 03:14: "And does this update
#    the same as the seed" - 03:15: "Do so".
# ============================================================================
"""The tree's source, checked and sent to its repository."""
from __future__ import annotations

import re
from pathlib import Path

HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
PRIVATE_WORD = "one of the owner's private words"
PRIVATE_ADDRESS = "a private address on a record"


def tree_is_at(log_text: str) -> str:
    """Intention: the name for a record made now - the build the tree is at and that entry's own title; a tree
    with no numbered entry is named as it is."""
    entries = HEADING.findall(log_text)
    if not entries:
        return "The tree as it stands"
    number, title = max(entries, key=lambda entry: int(entry[0]))
    return f"Build {number}: {title.strip()}"


BUILD_OF = re.compile(r"^Build (\d+)\b")


def newest_build(root) -> int:
    """Intention (BUILD_LOG 2660): the number of the newest entry in the build log; 0 when there is none. Only the
    end of the log is read - the newest entries are written there, and the whole log is millions of bytes."""
    log = Path(root) / "docs" / "BUILD_LOG.md"
    try:
        with open(log, "rb") as file:
            file.seek(0, 2)
            size = file.tell()
            file.seek(max(0, size - min(size, 1 << 18)))  # fault: ok the end of the log, where new entries are; a quarter of a megabyte holds dozens
            tail = file.read().decode("utf-8", errors="replace")
    except OSError:  # fault: ok no log to read is no build to send
        return 0
    return max((int(number) for number, _title in HEADING.findall(tail)), default=0)


def build_is_ahead(root, place=None) -> bool:
    """Whether the build log holds a build newer than the last one sent.

    Intention (Andrew, 2026-12-04 22:17: "Make sure there is a pipeline to get any new changes to all github
    things"; BUILD_LOG 2660): the send took its turn about twice a day (journal: 12-03 11:36, 12-04 04:08, 15:51,
    12-05 02:04 UTC), so a finished build could sit on this machine for half a day. A build is finished when its
    entry is in the log; each record sent is named for the build the tree was at. So the two numbers say, with one
    small read and one question to git, whether something finished is waiting. False when the folder is not
    connected or not on the one branch - then there is nothing this step could send.
    """
    from warp2.publish.source_place import BRANCH, SourcePlace
    place = place or SourcePlace(Path(root))
    if not place.connected() or place.branch() != BRANCH:
        return False
    sent = BUILD_OF.match(place.sent_title())
    return newest_build(root) > (int(sent.group(1)) if sent else 0)


class SourcePublisher:
    """What is new in the source, checked, recorded and sent."""

    def __init__(self, root, state, place=None) -> None:
        """Intention: the tree, its state and the tree's git folder (the warp's own unless a test hands in one)."""
        from warp2.publish.source_place import SourcePlace
        self.root, self.state = Path(root), Path(state)
        self.place = place or SourcePlace(self.root)
        self.private = self.state / "publish" / "private_words.json"

    def _private_words(self) -> list:
        """Intention: the owner's private words as bytes, lower case; none where he has listed none."""
        from warp2.record.kept_file import read_kept
        return [str(word).strip().lower().encode("utf-8") for word in read_kept(self.private, []) if str(word).strip()]

    def _found(self, waiting: list, changed: list) -> tuple:
        """Intention: (everything found that holds the send back, how many files were read)."""
        from warp2.publish.compromising import Compromising
        from warp2.publish.source_place import says_nothing
        check, private, found = Compromising(), self._private_words(), []
        for name in waiting:
            path = self.place.folder / name
            if not path.is_file():
                continue
            data = path.read_bytes()
            check.look(name, data)
            lowered = data.lower()
            if any(word in lowered for word in private):
                found.append({"in": name, "what": PRIVATE_WORD})
        if changed and not says_nothing(self.place.own_address()):
            found.append({"in": "this folder's git address", "what": PRIVATE_ADDRESS})
        if any(not says_nothing(address) for address in self.place.unsent_addresses()):
            found.append({"in": "a record not yet sent", "what": PRIVATE_ADDRESS})
        return list(check.found) + found, check.looked

    def turn(self) -> dict:
        """Intention: send what is new; say what was done, or why nothing was."""
        from warp2.publish.source_place import BRANCH
        if not self.place.connected():
            return {"did": "no source place", "folder": str(self.place.folder)}
        on = self.place.branch()
        if on != BRANCH:
            return {"did": "not sent", "why": f"the tree is on the branch {on or '(unknown)'}; only {BRANCH} is sent"}
        unsent = self.place.unsent()
        if unsent is None:
            return {"did": "not sent", "why": f"this folder does not know what was last sent of {BRANCH}"}
        changed = self.place.changed()
        waiting = sorted(set(changed) | set(unsent))
        if not waiting:
            return {"did": "nothing new"}
        found, looked = self._found(waiting, changed)
        if found:
            return {"did": "held back", "found": found, "looked": looked}
        if changed:
            log = self.root / "docs" / "BUILD_LOG.md"
            text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
            recorded = self.place.record(tree_is_at(text))
            if not recorded["recorded"]:
                return {"did": "not sent", "why": f"could not record the change: {recorded['why']}"}
        sent = self.place.send()
        if not sent["sent"]:
            return {"did": "not sent", "why": f"the send was refused or this machine is not signed in: {sent['why']}"}
        return {"did": "sent", "files": len(waiting), "looked": looked}
