# WARP3/warp2/builders/entries.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/entries.py
#  Used by   : warp2/builders/marks.py, warp2/builders/scores.py,
#              warp2/builders/triage.py, warp2/builders/tests/.
#  Uses      : docs/BUILD_LOG.md (read); (stdlib) re, datetime, pathlib.
#  Description:
#    The build log read as what it is: one entry per build, each with its
#    number, its author (the name in brackets at the end of its heading;
#    "Claude" when the heading names none, as the early entries were all
#    Claude's), its date, the files it names, and the time its body says it
#    was written. The record of who changed what, as the builders themselves
#    wrote it.
#    THE HEADING IS READ IN EVERY SHAPE THE BUILDERS ACTUALLY WRITE IT
#    (2026-12-18). Measured: of 2,763 numbered headings the reader saw 2,705
#    and missed 49 - among them EVERY entry from 3017 to 3064, because those
#    are written "## 3044 - a title (2026-12-18, Claude session)": a number
#    with no dot after it, a dash instead, and the author inside the brackets
#    beside the date. A heading it cannot read is a build nobody is scored
#    for, so the number and the dot are now both optional and the author is
#    taken from the brackets however they are filled.
#    AND THE AUTHOR IS READ AS A WORKER. The same worker signs itself five
#    ways - "Claude", "Claude, hourly run", "Claude, chat session",
#    "Claude, 2026-12-08", "Claude, asked by Andrew" - and each was scored as
#    a different builder. `worker_of` gives the worker those all belong to and
#    `how_of` keeps the rest of what the author said, so one worker has one
#    score and how it was working is not lost.
#  User intention (Andrew, 2026-10-31): "giving scores for the hourly models
#    that make changes". BUILD_LOG 1005.
# ============================================================================
"""The build log's entries: number, author, date, files named, time written."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOG = "docs/BUILD_LOG.md"
# Intention: "## 997. Title - 2026-10-30 (Antigravity)" — the number, the title, the date, the author.
# Intention (BUILD_LOG 1641c): a builder's own series is written with a letter after the number ("## 1638c."); the
# number is read without it. Unread, every file such an entry named was "unknown" to the gate (2026-11-14 12:05).
HEADING = re.compile(r"^## (\d+)[a-z]?\.?\s+(.*?)\s*(?:[-–—]\s*)?(\d{4}-\d{2}-\d{2})?\s*(?:\(([^()]+)\))?\s*$")

# Intention: the workers this tree has had (design/RULES_FOR_EVERY_WORKER.md), and the warp's own repair.
WORKERS = ("Claude", "Codex", "Antigravity", "Grok", "Muse", "Remy", "Gemini", "Copilot", "the gate", "unknown")


def worker_of(author: str) -> str:
    """Intention: the worker an author line belongs to. "Claude, hourly run", "Claude, chat session" and
    "Claude, 2026-12-08" are one worker with one score, not three builders. An author naming no known worker is
    given back as it was written, never guessed at."""
    said = str(author or "").strip()
    for who in WORKERS:
        if re.search(rf"(^|[^A-Za-z]){re.escape(who)}([^A-Za-z]|$)", said, re.I):
            return who
    return said


def how_of(author: str) -> str:
    """Intention: what the author line said BESIDES the worker - "hourly run", "chat session", "asked by Andrew".
    "" when it said only the worker, so nothing of how it was working is lost by naming the worker."""
    said = str(author or "").strip()
    who = worker_of(said)
    rest = re.sub(rf"(^|[^A-Za-z]){re.escape(who)}([^A-Za-z]|$)", r"\1\2", said, count=1, flags=re.I)
    # Intention: taking a word out of the middle leaves two spaces where there was one; one space is meant.
    return re.sub(r"\s{2,}", " ", rest).strip(" ,;-").strip()
# Intention: a path the entry names — a file of the tree, in backticks or bare.
PATH = re.compile(r"`?((?:warp2|projects|design|docs|eye)/[A-Za-z0-9_./-]+\.(?:py|md|bat|json))`?")
# Intention: the Eye's files are often named from their own package ("eye/errors/makers.py").
EYE_HOME = "projects/behemoth_eye/"
# Intention: a time the body gives for itself, with its zone — "2026-10-30 22:15:00 CDT", "03:15:00 UTC".
WHEN = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}(?::\d{2})?)\s*(CDT|CST|UTC)")
ZONES = {"CDT": -5, "CST": -6, "UTC": 0}
DEFAULT_AUTHOR = "Claude"


@dataclass
class Entry:
    """Intention: one build as the log tells it."""

    number: int
    title: str
    author: str
    date: str
    body: str = ""
    line: int = 0

    @property
    def worker(self) -> str:
        """Intention: the one worker this entry's author line belongs to - what a score is kept against."""
        return worker_of(self.author)

    @property
    def how(self) -> str:
        """Intention: how that worker was working when it wrote this, when the author line says."""
        return how_of(self.author)

    def files(self, root: Path | None = None) -> list:
        """Intention: the tree files this entry names (only those that exist, when a root is given)."""
        names = []
        for match in PATH.finditer(self.title + "\n" + self.body):
            rel = match.group(1).rstrip(".")
            if rel.startswith("eye/"):
                rel = EYE_HOME + rel
            if rel not in names and (root is None or (Path(root) / rel).exists()):
                names.append(rel)
        return names

    def written_at(self) -> datetime | None:
        """Intention: when the body says it was written (UTC), or None when it does not say."""
        match = WHEN.search(self.body)
        if not match:
            return None
        day, clock, zone = match.groups()
        clock = clock if clock.count(":") == 2 else clock + ":00"
        when = datetime.strptime(f"{day} {clock}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        return when - timedelta(hours=ZONES[zone])

    def claims_health(self) -> bool:
        """Intention: whether the entry says the machine was healthy or advancing — the claim the record is checked against."""
        text = (self.title + " " + self.body).lower()
        return any(word in text for word in ("healthy", "health ", "continuous", "advanc", "throughput", "clean matrix"))


class LogEntries:
    """Intention: the whole log, entry by entry, oldest first."""

    def __init__(self, root) -> None:
        """Intention: `root` is WARP3/."""
        self.path = Path(root) / LOG

    def all(self) -> list:
        """Intention: every entry with its body; an unnumbered or unreadable heading is no entry."""
        try:
            lines = self.path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return []
        out, current = [], None
        for i, line in enumerate(lines, 1):
            if line.startswith("## "):
                match = HEADING.match(line)
                current = None
                if match:
                    number, title, date, author = match.groups()
                    current = Entry(int(number), title.strip(), (author or DEFAULT_AUTHOR).strip(),
                                    date or "", "", i)
                    out.append(current)
                continue
            if current is not None:
                current.body += line + "\n"
        return out

    def since(self, number: int) -> list:
        """Intention: the entries after a given number."""
        return [e for e in self.all() if e.number > int(number)]

    def after_line(self, line: int) -> list:
        """Intention (BUILD_LOG 1641c): the entries written below a given line of the log - the builders number their
        entries in series of their own that interleave (1650 is written after 1638c), so where an entry stands in the
        log, not its number, says whether it came after the last good start."""
        return [e for e in self.all() if e.line > int(line)]

    def lines(self) -> int:
        """Intention (BUILD_LOG 1641c): how many lines the log has now - where the next entry will start."""
        try:
            return len(self.path.read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError:  # fault: ok no log to count - nothing is in it, so the next entry starts at line 0
            return 0
