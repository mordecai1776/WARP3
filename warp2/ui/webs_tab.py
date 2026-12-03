# WARP3/warp2/ui/webs_tab.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/webs_tab.py
#  Used by   : warp2/ui/observer.py (the Webs tab).
#  Uses      : tkinter/ttk, warp2/ui/theme.py, warp2/webs/home.py (db, read
#              only), warp2/webs/settings.py (best), warp2/webs/arbiter.py
#              (up_for_oracle), warp2/tags/types.py (the tag types, read).
#  Description:
#    The cockpit's view of the connection KG: every web by kind with its
#    size, how much it helps and how much of that came from given and from
#    done; the picked web's members with their strength and proof; the
#    learned settings; and what has gone up to the oracle. Repainted only
#    when the webs' database changed.
#  User intention (Andrew): runs show visual cues — see the webs assemble.
# ============================================================================
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from warp2.ui.theme import ACCENT_BLUE, BG_CARD, BG_DARK, FG_SECONDARY


class WebsTab:
    """The Webs tab."""

    def __init__(self, parent: tk.Widget, state_dir) -> None:
        """Intention: the webs on the left, the picked web and the settings on the right."""
        self.state_dir = state_dir
        self._seen = None
        tk.Label(parent, text="WEBS — the connection KG above the base: use, meaning, task trees and practice",
                 font=("Segoe UI", 10, "bold"), fg=ACCENT_BLUE, bg=BG_CARD).pack(fill=tk.X, anchor=tk.W)
        paned = ttk.PanedWindow(parent, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, pady=4)
        left, right = tk.Frame(paned, bg=BG_CARD), tk.Frame(paned, bg=BG_CARD)
        paned.add(left, weight=3)
        paned.add(right, weight=4)
        cols = ("size", "helps", "given", "done")
        self.webs = ttk.Treeview(left, columns=cols, show="tree headings", height=16)
        self.webs.heading("#0", text="Web")
        for col in cols:
            self.webs.heading(col, text=col)
            self.webs.column(col, width=70)
        self.webs.pack(fill=tk.BOTH, expand=True)
        self.webs.bind("<<TreeviewSelect>>", lambda _e: self._show_picked())
        self.members = ttk.Treeview(right, columns=("strength", "proof"), show="tree headings", height=10)
        self.members.heading("#0", text="Member")
        self.members.heading("strength", text="strength")
        self.members.heading("proof", text="proof")
        self.members.pack(fill=tk.BOTH, expand=True)
        self.notes = tk.Text(right, height=10, bg=BG_DARK, fg=FG_SECONDARY, wrap=tk.WORD, font=("Consolas", 9))
        self.notes.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

    def _stamp(self):
        """Intention: when the webs' database last changed — only a change repaints."""
        from warp2.webs.home import folder
        path = folder(self.state_dir) / "webs.sqlite3"
        return path.stat().st_mtime if path.exists() else None

    def refresh(self) -> None:
        """Intention: the webs repainted when they changed; the picked one kept."""
        stamp = self._stamp()
        if stamp is None or stamp == self._seen:
            return
        self._seen = stamp
        from warp2.webs.home import db
        picked = self.webs.selection()
        self.webs.delete(*self.webs.get_children())
        con = db(self.state_dir)
        try:
            for kind in ("old", "use", "meaning", "task", "practice"):
                rows = con.execute("SELECT id, name, size, score, given, done FROM web WHERE kind = ? "
                                   "ORDER BY score DESC, size DESC", (kind,)).fetchall()
                top = self.webs.insert("", tk.END, iid=f"kind:{kind}", text=f"{kind} ({len(rows)})", open=True)
                for wid, name, size, score, given, done in rows:
                    self.webs.insert(top, tk.END, iid=wid, text=str(name)[:80],
                                     values=(size, f"{score or 0:.2f}", f"{given or 0:.1f}", f"{done or 0:.1f}"))
        finally:
            con.close()
        if picked and self.webs.exists(picked[0]):
            self.webs.selection_set(picked[0])
        self._show_notes()

    def _show_picked(self) -> None:
        """Intention: the picked web's members, strongest first, with how each is known."""
        picked = self.webs.selection()
        self.members.delete(*self.members.get_children())
        if not picked or picked[0].startswith("kind:"):
            return
        from warp2.webs.home import db
        con = db(self.state_dir)
        try:
            for subject, strength, level, origin in con.execute(
                    "SELECT m.subject, m.strength, p.level, p.origin FROM member m "
                    "LEFT JOIN proof p ON p.subject = m.subject WHERE m.web = ? ORDER BY m.strength DESC",
                    (picked[0],)):
                proof = f"{level} {origin}" if level is not None else "not yet"
                self.members.insert("", tk.END, text=str(subject)[:90], values=(f"{strength:.2f}", proof))
        finally:
            con.close()

    def _show_notes(self) -> None:
        """Intention: the learned settings and what went up to the oracle."""
        from warp2.webs import arbiter, settings
        lines = ["Settings (best so far, and how often it worked):"]
        for name, row in settings.best(self.state_dir).items():
            lines.append(f"  {name}: {row['value']}  ({row['mean']:.0%})")
        from pathlib import Path

        from warp2.tags.types import TypeBook
        book = TypeBook(Path(self.state_dir) / "store", seed=False)
        lines.append("")
        lines.append(f"Tag types: {len(book.types)} ({len(book.made())} made by the models or Andrew)")
        for name, kind in sorted(book.types.items(), key=lambda kv: (kv[1]["family"], kv[0])):
            lines.append(f"  {kind['family']}: {name} — {kind['made_by']}")
        up = arbiter.up_for_oracle(self.state_dir)
        lines.append("")
        lines.append(f"Sent up to the oracle: {len(up)}")
        lines.extend(f"  {thing}" for thing in up[:20])
        self.notes.delete("1.0", tk.END)
        self.notes.insert(tk.END, "\n".join(lines))
