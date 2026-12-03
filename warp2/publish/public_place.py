# WARP3/warp2/publish/public_place.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/public_place.py
#  Used by   : warp2/publish/publisher.py, warp2/publish/tests/.
#  Uses      : git (through subprocess; the sign-in is the one the person made
#              on this machine - none is asked for here); (stdlib) os, pathlib.
#  Description:
#    THE FOLDER THAT IS THE PUBLIC PAGE. A git folder connected by the person
#    to their own repository. It is the folder named by WARP3_PUBLIC_DIR, else
#    warp_public beside the WARP3 folder. With no such folder, or one that is
#    not connected, there is no public place and nothing is published. A send
#    never asks for a password: if the machine is not signed in, the send
#    fails and says so.
#  User intention (Andrew, 2026-11-10 01:32): "I just need to figure out how
#    to connect the thing I'm working with to my said GitHub account."
#    (BUILD_LOG 1492.)
# ============================================================================
"""The public page's folder, and sending it."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

PUBLIC_DIR_SETTING = "WARP3_PUBLIC_DIR"


def _git(folder: Path, *args, runner=subprocess.run, seconds: float = 0.0) -> tuple:
    """Intention: one git command in the folder, never waiting on a person; (code, what it said)."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    done = runner(["git", *args], cwd=str(folder), capture_output=True, text=True, env=env,
                  timeout=seconds or None)
    return int(done.returncode), (str(done.stdout or "") + str(done.stderr or "")).strip()


def last_line(said: str) -> str:
    """Intention: the last thing git said - its reason, when it refused."""
    lines = [line for line in str(said).splitlines() if line.strip()]
    return lines[-1].strip() if lines else ""


class PublicPlace:
    """The connected folder, what changed in it, and the send."""

    def __init__(self, root, folder=None, runner=subprocess.run) -> None:
        """Intention: the folder from the setting, else warp_public beside the tree; a test hands in its own."""
        chosen = folder or os.environ.get(PUBLIC_DIR_SETTING) or (Path(root).resolve().parent / "warp_public")
        self.folder = Path(chosen)
        self.runner = runner

    def connected(self) -> bool:
        """Intention: a git folder with somewhere to send to."""
        if not (self.folder / ".git").is_dir():
            return False
        code, said = _git(self.folder, "remote", "get-url", "origin", runner=self.runner)
        return code == 0 and bool(said.strip())

    def keep_bytes_as_they_are(self) -> None:
        """Intention: the signed notes and the seed are sent byte for byte - git is told never to change line endings
        in this folder (a note whose bytes moved would no longer be the note that was signed)."""
        marks = self.folder / ".gitattributes"
        wanted = "* -text\n"
        if not marks.is_file() or marks.read_text(encoding="utf-8") != wanted:
            marks.write_text(wanted, encoding="utf-8", newline="\n")

    def send(self, why: str) -> dict:
        """Intention: everything new in the folder recorded and sent; {"sent", "why"} - nothing new is not a failure."""
        self.keep_bytes_as_they_are()
        _git(self.folder, "add", "-A", runner=self.runner)
        code, said = _git(self.folder, "status", "--porcelain", runner=self.runner)
        if code == 0 and not said.strip():
            return {"sent": False, "same": True, "why": "nothing new to send"}
        code, said = _git(self.folder, "commit", "-m", str(why), runner=self.runner)
        if code != 0:
            reason = last_line(said)
            return {"sent": False, "why": f"could not record the change: {reason}"}
        code, said = _git(self.folder, "push", "origin", "HEAD", runner=self.runner)
        if code != 0:
            reason = last_line(said)
            return {"sent": False, "why": f"the send was refused or this machine is not signed in: {reason}"}
        return {"sent": True, "why": str(why)}
