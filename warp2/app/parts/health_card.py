# WARP2/warp2/app/parts/health_card.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/app/parts/health_card.py
#  Used by   : warp2/app/parts/now_view.py (down the right, on every tab).
#  Uses      : PySide6, qfluentwidgets, warp2/app/parts/{cards,tone}.py,
#              warp2/work/memory_gate.py (MIN_FREE_MB — where the runner waits).
#  Description:
#    How the machine is, always in view: whether the runner and the watcher
#    are beating, how much memory is free (the runner's last word and the
#    watcher's last measure, each with its age), how often it had to wait for
#    memory, when and why it last restarted, and this run so far — steps,
#    errors, and how long since its last entry. A long silence while the
#    runner beats is a long step; while it does not, a stall.
#  User intention (Andrew, 2026-10-16): the 381 MB and the restart that left
#    no window were invisible — "is the gui fit for the program".
# ============================================================================
from __future__ import annotations

from qfluentwidgets import CaptionLabel, CardWidget, StrongBodyLabel
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from warp2.app import theme
from warp2.app.parts import tone
from warp2.app.parts.cards import KeyValue, Pill
from warp2.work.memory_gate import MIN_FREE_MB as LOW_MB

# Intention: free memory below the runner's own floor (it waits there,
# warp2/work/memory_gate.py) is drawn as trouble; below twice it, as a warning.
TIGHT_MB = 2 * LOW_MB


def memory_tone(free_mb) -> str:
    """Intention: the tone of a free-memory figure; unknown is quiet."""
    if type(free_mb) not in (int, float):
        return "quiet"
    return "bad" if free_mb < LOW_MB else "warn" if free_mb < TIGHT_MB else "good"


def health_lines(health: dict, session: dict) -> list:
    """Intention: the card's lines as (name, words) — every figure with its age, nothing filled in."""
    said = (health.get("memory_said") or {}).get("last") or {}
    measured = health.get("memory_measured") or {}
    restart = health.get("restart") or {}
    waits = (health.get("memory_said") or {}).get("waits")
    current = health.get("memory_current") or {}
    image = health.get("image_memory") or {}
    lines = [
        ("Free RAM now", f"{current['free_mb']:,} MB"
         if type(current.get("free_mb")) in (int, float) else "—"),
        ("Commit headroom now", f"{current['commit_free_mb']:,} MB"
         if type(current.get("commit_free_mb")) in (int, float) else "—"),
        ("Image private (sample)", f"{image['private_mb']:,} MB · {tone.age(image.get('age_seconds'))} ago"
         if type(image.get("private_mb")) in (int, float) else "—"),
        ("Free memory (runner)", f"{said['free_mb']:,} MB" + (" — waiting" if said.get("waiting") else "")
         if said else "—"),
        ("Free memory (measured)", f"{measured['free_mb']:,} MB at {str(measured.get('when'))[11:16]}"
         if type(measured.get("free_mb")) in (int, float) else "—"),
        ("Waited for memory", f"{waits} times" if waits is not None else "—"),
        ("Last restart", f"{restart.get('when') or '—'} ({restart.get('outcome') or '—'})"),
        ("Why", restart.get("why") or "—"),
        ("This run", f"{session.get('steps', 0)} steps, {session.get('ok', 0)} ok, "
                     f"{session.get('error_count', 0)} errors" if session else "—"),
        ("Last entry", f"{tone.age(session.get('silent_seconds'))} ago"
                       + (f" ({session.get('last_step')})" if session.get("last_step") else "") if session else "—"),
    ]
    return lines


class HealthCard(CardWidget):
    """The machine's health, down the right side of the window."""

    def __init__(self, parent=None) -> None:
        """Intention: a title with two state pills, and the lines under them."""
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(StrongBodyLabel("Health"))
        head.addStretch(1)
        self.runner = Pill("runner —", theme.QUIET)
        self.watcher = Pill("watcher —", theme.QUIET)
        head.addWidget(self.runner)
        head.addWidget(self.watcher)
        box.addLayout(head)
        self.lines = KeyValue()
        box.addWidget(self.lines)
        self.note = CaptionLabel("")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        self.session = {}

    def take_standing(self, stand: dict) -> None:
        """Intention: current health refreshes independently of the expensive full store reading."""
        if stand.get("health"):
            self.take({"progress": {"health": stand["health"], "session": self.session}})

    def take(self, snapshot: dict) -> None:
        """Intention: drawn from the newest reading's progress part; nothing shown that was not read."""
        progress = (snapshot or {}).get("progress") or {}
        health, session = progress.get("health") or {}, progress.get("session") or {}
        self.session = session
        if not health:
            self.note.setText("No health reading yet.")
            return
        beating = bool(health.get("runner_alive"))
        self.runner.set("runner beating" if beating else "runner silent", theme.GOOD if beating else theme.BAD)
        watcher = health.get("watcher") or {}
        self.watcher.set(f"watcher {watcher.get('state') or '—'}",
                         theme.GOOD if watcher.get("alive") else theme.BAD)
        self.lines.set(health_lines(health, session))
        said = ((health.get("memory_said") or {}).get("last") or {}).get("free_mb")
        silent = session.get("silent_seconds")
        notes = []
        if memory_tone(said) == "bad":
            notes.append("Memory is low — the runner waits for more before starting work.")
        current = health.get("memory_current") or {}
        if memory_tone(current.get("commit_free_mb")) == "bad":
            notes.append("Commit headroom is low — RAM alone does not show allocation room.")
        if type(silent) in (int, float) and silent > 1800:
            notes.append("A long step is running." if beating else "No entry for a long time and the runner is silent — stalled?")
        self.note.setText(" ".join(notes))
        self.note.setStyleSheet(f"color: {theme.WARN if notes else theme.QUIET};")
