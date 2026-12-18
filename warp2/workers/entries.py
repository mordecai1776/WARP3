# WARP3/warp2/workers/entries.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/workers/entries.py
#  Used by   : warp2/workers/standing.py; warp2/workers/tests/.
#  Uses      : docs/BUILD_LOG.md (read, never written here); stdlib pathlib, re.
#  Description:
#    THE RECORD, CUT INTO ENTRIES. The build log is append-only and every
#    entry begins with a heading that names its number, its date and who
#    wrote it. This reads it into rows of {number, date, worker, heading,
#    body} and nothing more - the judging is elsewhere (marks.py), so that
#    reading the record and scoring it never get tangled.
#    An entry whose heading names no worker, or names more than one, has
#    worker "" - unknown is not guessed at, because a wrong name would be
#    counted against the wrong worker for ever.
#  User intention (Andrew, 2026-12-17 21:58): "see what you are all best at".
#    The record is the only thing that says what anyone has done.
# ============================================================================
"""The build log cut into one row per entry: its number, its date, and who wrote it."""
from __future__ import annotations

import re
from pathlib import Path

# Intention: the workers this tree has had. design/RULES_FOR_EVERY_WORKER.md names them.
WORKERS = ("Claude", "Codex", "Antigravity", "Grok", "Muse", "Remy", "Gemini", "Copilot")

# Intention: an entry starts at a heading of two or three hashes; nothing else in the log starts a line that way.
A_HEADING = re.compile(r"^#{2,3} ", re.M)

# Intention: the number and the date a heading carries, when it carries them. An entry's number is digits NOT
# followed by a dash or more digits - the oldest headings begin with a date (### 2026-08-27), whose year would
# otherwise be read as an entry number 2026 (found by this file's own test, 2026-12-18).
A_NUMBER = re.compile(r"^#{2,3} (\d+)(?![\d-])")
A_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


class Entry:
    """Intention: one entry of the record - what it is, who wrote it, and the words under it."""

    def __init__(self, text: str) -> None:
        """Intention: the entry's own text, cut into its heading and its body as it is read."""
        self.text = text
        self.heading, _, self.body = text.partition("\n")

    @property
    def number(self) -> int | None:
        """Intention: the entry's number; None when its heading carries none (the oldest entries are dated only)."""
        found = A_NUMBER.match(self.heading)
        return int(found.group(1)) if found else None

    @property
    def date(self) -> str:
        """Intention: the date in the heading; "" when it names none."""
        found = A_DATE.search(self.heading)
        return found.group(1) if found else ""

    @property
    def worker(self) -> str:
        """Intention: who wrote it, from its heading alone, and only when exactly one worker is named there.
        A body mentioning a worker is a relayed idea, not authorship, so it is not read here."""
        named = [who for who in WORKERS if re.search(rf"\b{who}\b", self.heading)]
        return named[0] if len(named) == 1 else ""


class BuildLog:
    """Intention: the whole record as entries, read once."""

    def __init__(self, text: str) -> None:
        """Intention: the log's text; a test gives its own, the tree gives docs/BUILD_LOG.md."""
        self.text = text

    @classmethod
    def at(cls, root) -> "BuildLog":
        """Intention: the record of a WARP tree."""
        return cls(Path(root).joinpath("docs", "BUILD_LOG.md").read_text(encoding="utf-8", errors="replace"))

    def entries(self) -> list:
        """Intention: every entry, in the order the record holds them."""
        found = list(A_HEADING.finditer(self.text))
        rows = []
        for at, start in enumerate(found):
            end = found[at + 1].start() if at + 1 < len(found) else len(self.text)
            rows.append(Entry(self.text[start.start():end].strip("\n")))
        return rows
