# WARP3/bench/repo_behind.py
#
# ============================================================================
#  Pathway   : WARP3/bench/repo_behind.py
#  Used by   : a person or a builder, by hand: `python bench/repo_behind.py` from the tree's root (on the PC -
#              git is run there). design/tests/test_the_clarity_pages_are_made_from_the_code.py.
#  Uses      : stdlib re, subprocess, pathlib; docs/BUILD_LOG.md; git (the last commit's subject line).
#  Description:
#    HOW FAR THE REPOSITORY IS BEHIND THE TREE, in build log entries. The tree is changed every hour; a reader
#    outside sees only what was committed. The last commit names the build it reaches ("Build 2553 ..."); the
#    build log's last heading is where the tree is. The difference is said in one line, so nobody has to guess
#    whether what they are reading is current. Found 2026-12-02: the repository was 970 entries behind and
#    nobody had been told.
#  User intention (Andrew, 2026-12-03 01:40): "Why was this not caught before this".
# ============================================================================
"""Say how many build log entries the last commit is behind the tree."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

HEADING = re.compile(r"^## (\d+)\.", re.MULTILINE)
REACHES = re.compile(r"Build (?:\d+-)?(\d+)")


def tree_is_at(log_text: str) -> int:
    """Intention: the highest numbered entry in the build log - where the tree is."""
    return max(int(number) for number in HEADING.findall(log_text))


def commit_reaches(subject: str):
    """Intention: the build a commit says it reaches, or None where its subject names none."""
    found = REACHES.search(subject)
    return int(found.group(1)) if found else None


def said(log_text: str, subject: str) -> str:
    """Intention: the one line a reader needs."""
    at, reaches = tree_is_at(log_text), commit_reaches(subject)
    if reaches is None:
        return f"the tree is at build {at}; the last commit names no build: {subject!r}"
    if reaches >= at:
        return f"the repository is current: build {at}"
    return f"the repository is {at - reaches} entries behind the tree (commit reaches {reaches}, tree is at {at})"


def look(root: Path) -> str:
    """Intention: the line for this tree, from its own log and its own last commit."""
    subject = subprocess.run(["git", "log", "-1", "--format=%s"], cwd=root, capture_output=True, text=True,
                             check=True).stdout.strip()
    return said((root / "docs" / "BUILD_LOG.md").read_text(encoding="utf-8", errors="replace"), subject)


if __name__ == "__main__":
    print(look(Path(__file__).resolve().parents[1]))
