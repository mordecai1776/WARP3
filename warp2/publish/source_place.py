# WARP3/warp2/publish/source_place.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/source_place.py
#  Used by   : warp2/publish/source_publisher.py, warp2/publish/tests/.
#  Uses      : warp2/publish/public_place.py (_git, last_line - one git command, never waiting on a person);
#              (stdlib) subprocess, pathlib.
#  Description:
#    THE TREE ITSELF AS A PLACE TO SEND FROM. The WARP3 folder is a git folder connected by the person to their
#    own repository (github.com/<them>/WARP3). This says whether it is connected, which branch it is on, what
#    has changed and not been recorded, what has been recorded and not sent, whose address is on what would be
#    sent, and does the two writes: record everything, send the one branch. Only the branch named BRANCH is
#    ever sent, by name - never every branch, never a mirror: other refs in this folder hold things that must
#    not leave the machine.
#  User intention (Andrew, 2026-12-03 03:14): "And does this update the same as the seed" - 03:15: "Do so".
# ============================================================================
"""The tree's own git folder: what is waiting to go out, and sending the one branch."""
from __future__ import annotations

import subprocess
from pathlib import Path

from warp2.publish.public_place import _git, last_line

# Intention: the one branch that is sent. `main` is the fallback Andrew keeps by hand; the backup refs never leave.
BRANCH = "work"
# Intention: the addresses that say nothing about a person - the services' own no-reply forms and a machine-local one.
SAYS_NOTHING = ("@users.noreply.github.com", "noreply@anthropic.com", "@localhost")


def says_nothing(address: str) -> bool:
    """Intention: whether an address on a commit is one of the forms that names no private mailbox."""
    return str(address).strip().lower().endswith(SAYS_NOTHING)


def _path_of(line: str) -> str:
    """Intention: the file a line of git's short status names - the new name of a moved file, without git's quotes.
    The state letters come first and the name after them; the line is read by its words, not by column, because
    the first line of what git said arrives with its leading space already gone."""
    name = line.strip().split(None, 1)[-1].split(" -> ")[-1].strip()
    return name[1:-1] if name.startswith('"') and name.endswith('"') else name


class SourcePlace:
    """The tree's git folder, what is waiting in it, and the send."""

    def __init__(self, root, runner=subprocess.run) -> None:
        """Intention: the tree's own folder; a test hands in its own folder and may hand in its own runner."""
        self.folder = Path(root)
        self.runner = runner

    def _lines(self, *args):
        """Intention: what one git command listed, line by line; None when git refused."""
        code, said = _git(self.folder, *args, runner=self.runner)
        return [line for line in said.splitlines() if line.strip()] if code == 0 else None

    def connected(self) -> bool:
        """Intention: a git folder with somewhere to send to."""
        return (self.folder / ".git").is_dir() and bool(self._lines("remote", "get-url", "origin"))

    def branch(self) -> str:
        """Intention: the branch the tree is on now; "" when git cannot say."""
        lines = self._lines("rev-parse", "--abbrev-ref", "HEAD")
        return lines[0].strip() if lines else ""

    def changed(self) -> list:
        """Intention: every file changed, added or removed since the last record."""
        return sorted(_path_of(line) for line in self._lines("status", "--porcelain", "--untracked-files=all") or [])

    def unsent(self):
        """Intention: every file that differs between what was last sent and the last record; None when this folder
        does not know what was last sent (the branch has never been sent from here)."""
        return self._lines("diff", "--name-only", f"origin/{BRANCH}", "HEAD")

    def sent_title(self) -> str:
        """Intention (BUILD_LOG 2660): the title of the last record sent of the one branch; "" when this folder does
        not know one."""
        lines = self._lines("log", "-1", "--format=%s", f"origin/{BRANCH}")
        return lines[0].strip() if lines else ""

    def unsent_addresses(self) -> list:
        """Intention: every address on the records not yet sent - who wrote each and who recorded it."""
        return sorted(set(self._lines("log", f"origin/{BRANCH}..HEAD", "--format=%ae%n%ce") or []))

    def own_address(self) -> str:
        """Intention: the address this folder would put on a record made now."""
        lines = self._lines("config", "user.email")
        return lines[0].strip() if lines else ""

    def record(self, why: str) -> dict:
        """Intention: everything changed recorded as one commit; {"recorded", "why"}."""
        _git(self.folder, "add", "-A", runner=self.runner)
        code, said = _git(self.folder, "commit", "-m", str(why), runner=self.runner)
        return {"recorded": code == 0, "why": str(why) if code == 0 else last_line(said)}

    def send(self) -> dict:
        """Intention: the one branch sent, by name; {"sent", "why"} - a refusal carries git's own reason."""
        code, said = _git(self.folder, "push", "origin", BRANCH, runner=self.runner)
        return {"sent": code == 0, "why": "" if code == 0 else last_line(said)}
