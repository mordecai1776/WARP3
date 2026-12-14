# WARP3/warp2/builders/open_work.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/open_work.py
#  Used by   : `python -m warp2.builders.open_work` (writes docs/OPEN_WORK.md; run after every BUILD_LOG entry);
#              the hourly WARP3 watch + relay run and every other builder (Muse, Grok, Codex, Claude) read
#              docs/OPEN_WORK.md to pick up work; warp2/builders/tests/test_open_work_lists_every_not_done.py.
#  Uses      : docs/BUILD_LOG.md (read only); (stdlib) re, pathlib, sys.
#  Description:
#    EVERY THING NOT DONE, IN ONE FILE ANY BUILDER CAN READ. The build log says what is not done inside each entry
#    ("Not yet:", "NOT FIXED:", "Still open", "Next:", "Not done", "**Open item**", and the numbered list of an entry headed STILL
#    OPEN). This reads the whole log and writes each of those passages under the entry it came from, newest first,
#    into docs/OPEN_WORK.md. An item is taken off only when a later entry says so in its own words: a line
#    "Closes <entry>" (the whole entry's open passage) or "Closes <entry>.<n>" (item n of a numbered list). Nothing
#    else is decided here: an item still listed may have been done without saying so - check the newer entries
#    before starting it, and when you finish one, write its "Closes" line in your entry and run this again.
#  User intention (Andrew, 2026-12-09 14:56): "are the thing not done being put in the build log"; (14:57): "make
#    sure all of them are in there so other models can work on it as well".
# ============================================================================
"""Every not-done passage of the build log, gathered into docs/OPEN_WORK.md for any builder to work on."""
from __future__ import annotations

import re
import sys
from pathlib import Path

# Intention: the words the log has used to start a passage about what is not done.
OPEN_START = re.compile(r"^(not yet|not fixed|not done|still open|still to do|next:|open:|open item)", re.IGNORECASE)
# Intention: an entry's head line - "## 2832. ..." (whole number, then a dot).
ENTRY_HEAD = re.compile(r"^## (\d+)\.\s*(.*)$")
# Intention: how a later entry takes an item off - "Closes 2832" or "Closes 2832.4".
CLOSES = re.compile(r"\bCloses (\d+)(?:\.(\d+))?\b")
# Intention: one item of a numbered list - "4. ..." at the start of a line.
NUMBERED = re.compile(r"^(\d+)\.\s")


class Entry:
    """Intention: one build log entry - its number, its title, its lines."""

    def __init__(self, number: int, title: str) -> None:
        """Intention: an entry as its head line says it, its lines gathered after."""
        self.number, self.title, self.lines = int(number), str(title).strip(), []

    def open_passages(self) -> list:
        """Intention: each passage that starts with a not-done word, up to the next blank line."""
        found, current = [], None
        for line in self.lines:
            if current is not None and not line.strip():
                found.append(current)
                current = None
            elif current is not None:
                current.append(line)
            elif OPEN_START.match(line.strip().lstrip("*")):
                current = [line]
        if current is not None:
            found.append(current)
        return found

    def numbered_items(self) -> list:
        """Intention: for an entry headed STILL OPEN, its numbered items ((n, lines)); none for any other."""
        if "STILL OPEN" not in self.title.upper():
            return []
        items = []
        for line in self.lines:
            hit = NUMBERED.match(line)
            if hit:
                items.append((int(hit.group(1)), [line]))
            elif items and line.startswith(" ") and line.strip():
                items[-1][1].append(line)
        return items


class BuildLog:
    """Intention: the build log read into its entries, and what later entries say they close."""

    def __init__(self, text: str) -> None:
        """Intention: every entry in the order written; every "Closes" said anywhere."""
        self.entries, entry = [], None
        for line in text.splitlines():
            head = ENTRY_HEAD.match(line)
            if head:
                entry = Entry(int(head.group(1)), head.group(2))
                self.entries.append(entry)
            elif entry is not None:
                entry.lines.append(line)
        self.closed = {(int(a), int(b) if b else None) for a, b in CLOSES.findall(text)}

    def is_closed(self, number: int, item=None) -> bool:
        """Intention: whether a later entry closed this entry's open passage, or this item of its list."""
        return (int(number), None) in self.closed or (item is not None and (int(number), int(item)) in self.closed)


class OpenWork:
    """Intention: the open work as the page builders read."""

    def __init__(self, log: BuildLog) -> None:
        """Intention: the log it is gathered from."""
        self.log = log

    def sections(self) -> list:
        """Intention: (entry, [passage lines]) for each entry with anything still open, newest first."""
        out = []
        for entry in reversed(self.log.entries):
            parts = [lines for n, lines in entry.numbered_items() if not self.log.is_closed(entry.number, n)]
            if not self.log.is_closed(entry.number):
                parts += [kept for kept in (self._still_open(entry.number, lines) for lines in entry.open_passages())
                          if kept]
            if parts:
                out.append((entry, parts))
        return out

    def _still_open(self, number: int, lines: list) -> list:
        """Intention (BUILD_LOG 2926): a not-done passage without the numbered items a later entry closed ("Closes
        <entry>.<n>") - each such item goes with the lines that carry it on; a passage left with nothing but its
        opening line is gone whole. Before, an item of a passage could not be closed by itself, so a finished item
        stayed on the page until the whole entry was closed."""
        kept, dropping, items, left = [], False, 0, 0
        for line in lines:
            hit = NUMBERED.match(line.strip())
            if hit:
                items += 1
                dropping = self.log.is_closed(number, int(hit.group(1)))
                left += 0 if dropping else 1
            elif dropping and not line.startswith(" "):
                dropping = False
            if not dropping:
                kept.append(line)
        return [] if items and not left else kept

    def page(self) -> str:
        """Intention: the whole page - how to use it, then every open passage under its entry."""
        sections = self.sections()
        head = ["# Open work - every thing the build log says is not done",
                "",
                "Written by `python -m warp2.builders.open_work` from docs/BUILD_LOG.md. Do not edit by hand.",
                "For any builder - Claude, Muse, Grok, Codex, the warp's own models. Take an item, check the newer",
                "build log entries first (it may be done without saying so), work it by Andrew's rules",
                "(design/ANDREW_DESIGN.md), and in your own BUILD_LOG entry write `Closes <entry>` or",
                "`Closes <entry>.<item>`. Then run this again so the page drops it.",
                "",
                f"{len(sections)} entries with something open.",
                ""]
        body = []
        for entry, parts in sections:
            body += [f"## {entry.number}. {entry.title}", ""]
            for lines in parts:
                body += [line.rstrip() for line in lines] + [""]
        return "\n".join(head + body)


def write(root) -> Path:
    """Intention: docs/OPEN_WORK.md written fresh from the build log; its path said."""
    root = Path(root)
    log = BuildLog((root / "docs" / "BUILD_LOG.md").read_text(encoding="utf-8", errors="replace"))
    out = root / "docs" / "OPEN_WORK.md"
    out.write_text(OpenWork(log).page(), encoding="utf-8")
    return out


if __name__ == "__main__":
    print(write(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()))
