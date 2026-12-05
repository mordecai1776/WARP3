# WARP3/warp2/publish/sent_builds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/sent_builds.py
#  Used by   : warp2/work/side/turn_judge.py (the judge of everything new: each build sent is a line for it);
#              warp2/publish/tests/.
#  Uses      : warp2/publish/source_place.py (SourcePlace - the tree's git folder, BRANCH - the one branch sent);
#              (stdlib) re, pathlib.
#  Description:
#    WHAT WAS SENT TO GITHUB, BUILD BY BUILD. Each record sent of the one branch is named for the build the tree
#    was at, and may carry several builds (every build finished since the send before). The builds a record
#    carries are read out of the record itself: the entries it added to docs/BUILD_LOG.md - each one's number,
#    title, who built it, and what it says it changed and proved. Records are read forward from the one the
#    reader last stood at; the first time, only the newest record is read - what is sent from now on, not the
#    history behind it. Nothing here asks GitHub anything: it reads this folder's own copy of what was sent.
#  User intention (Andrew, 2026-12-04 22:56): "The judge should do the things sent to GitHub as well."
# ============================================================================
"""The builds each record sent to GitHub carried, read from the record's own build-log entries."""
from __future__ import annotations

import re
from pathlib import Path

LOG = "docs/BUILD_LOG.md"
HEADING = re.compile(r"^## (\d+)\. (.+)$")
# Intention: a title ends with the day and, in brackets, who built it - "... - 2026-12-04 (Claude, chat session)".
ENDING = re.compile(r"^(?P<title>.*?)(?:\s+-\s+\d{4}-\d{2}-\d{2})?\s*(?:\((?P<by>[^()]*)\))?\s*$")
# Intention: the parts of an entry a judge needs - what it says changed, and what it says proves it.
SAID = ("What changed", "Tests")
UNNAMED = "a builder not named"


def builds_in(added: str) -> list:
    """Intention: [{"build", "title", "by", "said"}] for every entry in the text a record added to the build log,
    in the order written. `said` is the entry's own words on what changed and what tests prove it, one line."""
    found, now = [], None
    for line in str(added or "").splitlines():
        hit = HEADING.match(line.strip())
        if hit:
            ending = ENDING.match(hit.group(2).strip())
            now = {"build": int(hit.group(1)), "title": (ending.group("title") if ending else hit.group(2)).strip(),
                   "by": ((ending.group("by") if ending else "") or UNNAMED).strip(), "said": ""}
            found.append(now)
            continue
        if now is None:
            continue
        for name in SAID:
            mark = f"**{name}"
            if line.startswith(mark):
                now["said"] = " ".join(f"{now['said']} {name.lower()}: {line[len(mark):].lstrip('.*: ')}".split())
    return found


def line_for(build: dict, room: int) -> str:
    """Intention: one sent build as the line a judge reads, no longer than the room a line has."""
    said = f"SENT TO GITHUB: build {build['build']} by {build['by']}: {build['title']}"
    if build.get("said"):
        said += f" - {build['said']}"
    return " ".join(said.split())[:max(1, int(room))]


class SentBuilds:
    """Intention: the records sent of the one branch, and the builds each carried."""

    def __init__(self, root, place=None) -> None:
        """Intention: the tree and its git folder (the warp's own unless a test hands in one)."""
        from warp2.publish.source_place import SourcePlace
        self.root = Path(root)
        self.place = place or SourcePlace(self.root)

    def tip(self) -> str:
        """Intention: the newest record sent, by its name; "" when this folder has none or is not connected."""
        from warp2.publish.source_place import BRANCH
        if not self.place.connected():
            return ""
        lines = self.place._lines("rev-parse", f"origin/{BRANCH}")
        return lines[0].strip() if lines else ""

    def records_since(self, last: str) -> list:
        """Intention: the names of the records sent after `last`, oldest first; with no `last` (a first look), or
        one this folder no longer knows, only the newest."""
        from warp2.publish.source_place import BRANCH
        tip = self.tip()
        if not tip or tip == last:
            return []
        lines = self.place._lines("log", "--reverse", "--format=%H", f"{last}..origin/{BRANCH}") if last else None
        return [line.strip() for line in lines] if lines else [tip]

    def builds_of(self, record: str) -> list:
        """Intention: the builds one record carried - the entries it added to the build log - each with the
        record's name and how many files the record changed. A record that added no entry is one line of its
        own, named by its title, so nothing sent goes unjudged."""
        added = self.place._lines("diff", "--unified=0", f"{record}^", record, "--", LOG) or []
        text = "\n".join(line[1:] for line in added if line.startswith("+") and not line.startswith("+++"))
        files = len(self.place._lines("diff", "--name-only", f"{record}^", record) or [])
        found = builds_in(text)
        if not found:
            title = (self.place._lines("log", "-1", "--format=%s", record) or [""])[0].strip()
            found = [{"build": 0, "title": title or "a record with no title", "by": UNNAMED, "said": ""}]
        for build in found:
            build.update(record=record, files=files,
                         said=" ".join(f"{build['said']} ({files} files in the record)".split()))
        return found

    def since(self, last: str, most: int) -> tuple:
        """Intention: (the builds sent after `last`, the record the reading now stands at). Whole records are
        taken, oldest first, until at least `most` builds are in hand - one record at the least, so a record with
        more builds than fit is still read whole and none of it is lost."""
        found, at = [], last
        for record in self.records_since(last):
            if found and len(found) >= max(1, int(most)):
                break
            found += self.builds_of(record)
            at = record
        return found, at
