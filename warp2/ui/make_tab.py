# WARP3/warp2/ui/make_tab.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/make_tab.py
#  Used by   : warp2/ui/observer.py (the cockpit's "Make Cycle" tab).
#  Uses      : warp2/make/{book,lessons}.py (read only), warp2/ui/theme.py;
#              stdlib tkinter.
#  Description:
#    The make cycle, live: every job with where it stands, and for the one
#    picked, every node — its level, what it is, its step, its try and rung,
#    each maker's score, the checks it carries, why it waits — and what is
#    known for it (the narrowed view it was given). Read only, like the rest
#    of the cockpit; it reads the job files only when they have changed.
#  User intention (Andrew, 2026-09-24): "Previous data will be available to
#    the model through the cockpit interface to the kg that is narrowed for
#    the set task." Tests and everything else "should show visual cues".
# ============================================================================
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from warp2.ui.theme import ACCENT_BLUE, BG_CARD, BG_DARK, FG_PRIMARY, FG_SECONDARY


class MakeTab:
    """The Make Cycle tab."""

    def __init__(self, parent: tk.Widget, state_dir) -> None:
        """Intention: a list of jobs on the left, the picked job's nodes and knowledge on the right."""
        self.state_dir = state_dir
        self._seen = None
        self._jobs: dict = {}
        tk.Label(parent, text="MAKE CYCLE — every job, every level, every step",
                 font=("Segoe UI", 10, "bold"), fg=ACCENT_BLUE, bg=BG_CARD).pack(fill=tk.X, anchor=tk.W)
        paned = ttk.PanedWindow(parent, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, pady=4)
        left, right = tk.Frame(paned, bg=BG_CARD), tk.Frame(paned, bg=BG_CARD)
        paned.add(left, weight=2)
        paned.add(right, weight=5)
        self.jobs = ttk.Treeview(left, columns=("state", "done"), show="tree headings", height=14)
        self.jobs.heading("#0", text="Job")
        self.jobs.heading("state", text="State")
        self.jobs.heading("done", text="Nodes done")
        self.jobs.pack(fill=tk.BOTH, expand=True)
        self.jobs.bind("<<TreeviewSelect>>", lambda _e: self._show_picked())
        cols = ("status", "step", "try", "models", "eye_parts", "eye_master", "why")
        self.nodes = ttk.Treeview(right, columns=cols, show="tree headings", height=10)
        self.nodes.heading("#0", text="Level — what")
        for col in cols:
            self.nodes.heading(col, text=col.replace("_", " "))
            self.nodes.column(col, width=90 if col != "why" else 260)
        self.nodes.pack(fill=tk.BOTH, expand=True)
        self.known = tk.Text(right, height=10, bg=BG_DARK, fg=FG_SECONDARY, wrap=tk.WORD,
                             font=("Consolas", 9))
        self.known.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

    def _stamp(self):
        """Intention: what the job files look like now — only a change repaints."""
        from warp2.make.home import jobs
        folder = jobs(self.state_dir)
        return tuple(sorted((p.name, p.stat().st_mtime) for p in folder.glob("*.json")))

    def refresh(self) -> None:
        """Intention: the jobs repainted when a job file changed; the picked one kept."""
        try:
            stamp = self._stamp()
        except OSError:
            return
        if stamp == self._seen:
            return
        self._seen = stamp
        from warp2.make.book import JobBook
        picked = self.jobs.selection()
        self.jobs.delete(*self.jobs.get_children())
        self._jobs = {}
        for job in JobBook(self.state_dir).all():
            nodes = list(job.nodes.values())
            done = sum(1 for n in nodes if n["status"] == "done")
            key = job.row["item"]
            self._jobs[key] = job
            self.jobs.insert("", tk.END, iid=key, text=job.row.get("target") or key,
                             values=(job.row["state"], f"{done} of {len(nodes)}"))
        if picked and picked[0] in self._jobs:
            self.jobs.selection_set(picked[0])
        self._show_picked()

    def _show_picked(self) -> None:
        """Intention: the picked job's nodes, in order, and what it knows."""
        from warp2.make.stage import STEPS
        self.nodes.delete(*self.nodes.get_children())
        picked = self.jobs.selection()
        job = self._jobs.get(picked[0]) if picked else None
        self.known.delete("1.0", tk.END)
        if job is None:
            return
        for key in job.row["order"]:
            n = job.nodes[key]
            scores = {m: v.get("score") for m, v in n.get("verdicts", {}).items()}
            shown = [f"{scores[m]:.2f}" if m in scores else "—" for m in ("models", "eye:parts", "eye:master")]
            self.nodes.insert("", tk.END, text=f"{n['level']} — {n['what']}",
                              values=(n["status"], STEPS[n["step"]], f"{n['attempt'] + 1} / rung {n['rung']}",
                                      *shown, n.get("why") or "; ".join(n.get("whys", [])[-1:])))
        lines = ["WHAT IT UNDERSTOOD:", job.row.get("understood") or "(not yet)", "",
                 "CHECKS IT CARRIES:"]
        for n in job.nodes.values():
            lines += [f"- {c}" for c in n.get("checks", [])]
        lines += ["", "THE AGENTS' WORK, AS THE OTHER MODELS JUDGED AND TAGGED IT:"]
        for n in job.nodes.values():
            for role, v in n.get("data", {}).get("agent_verdicts", {}).items():
                tags = sorted({t["name"] for ts in v.get("tags", {}).values() for t in ts})[:6]
                lines.append(f"- {n['level']} {role} by {v.get('model')}: {v.get('score')} "
                             f"({'used' if v.get('passed') or not v.get('by') else 'turned down'}) "
                             f"tags: {', '.join(tags) or 'none'}")
        lines += ["", "WHAT NEEDS TRAINING MOST (newest reading):"]
        try:
            import json
            from warp2.make.home import home
            for row in json.loads((home(self.state_dir) / "training_needs.json").read_text(encoding="utf-8"))[:8]:
                lines.append(f"- {row['need']:.2f}  {row['area']} — {row['why']}")
        except (OSError, ValueError, KeyError):
            lines.append("- (not measured yet)")
        final = job.row.get("final") or {}
        if final:
            lines += ["", f"FINAL EVALUATION: {final.get('score')} — passed {final.get('passed')}"]
            lines += [f"  gate: {g}" for g in final.get("gate", [])]
        self.known.insert("1.0", "\n".join(lines))
        self.known.configure(fg=FG_PRIMARY)
