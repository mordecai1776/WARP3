# WARP2/warp2/work/side/capability.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/capability.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/capability/tasks.py (ModelTasks — every task models are
#              trained for), warp2/capability/trial.py (EyeTrial — one try),
#              warp2/capability/notes.py (TaskNotes — how it did),
#              warp2/capability/project_maker.py (a project when a task needs
#              one), warp2/chat_learning/datasets.py (HUB, get_json — the
#              hub's datasets for a task), warp2/work/side/step.py,
#              warp2/work/side/shared.py; stdlib time, urllib.
#  Description:
#    One turn of the Eye taking on a task models are trained to do. The task
#    is the one never tried, or else the one tried longest ago; the dataset
#    is one the hub recommends for it or one tagged with it, a new one after
#    a try that taught nothing, the same one with twice the examples after a
#    try that did. The try and its result go in the notes, the result goes in
#    the KG, and a task the Eye cannot do gets a project of its own.
#    BUILD_LOG (2026-11-05): the try's check against the standard learners
#    (warp2/capability/rate_check.py) goes to the KG too — the smallest
#    standard that does the task, whether the Eye reaches it, how far behind,
#    and what the Eye cost against it.
#  User intention (Andrew):
#    2026-09-24: "it should look for anything a model has been trained to do
#    and try to get the eye to do it and take notes on how it does" — and
#    "if it needs to make a new project it should do so."
# ============================================================================
from __future__ import annotations

import time
import urllib.parse

from warp2.work.side.step import Step

# Intention: the examples a first try asks for — enough to split four to one
# and still have something unseen to ask; a try that teaches doubles it.
FIRST_TRY = 100


class CapabilityStep(Step):
    """One try of the Eye at one task models are trained for."""

    verb = "try_eye_on_tasks"
    target = "component:eye"
    produced = ("state:models", "state:capability", "store:facts")
    learning = True

    def _task(self, tasks: list, notes) -> dict:
        """Intention: never tried first, in the hub's order; then the one whose last try is oldest."""
        tried = {}
        for row in notes.rows():
            tried[row.get("task")] = row.get("when", "")
        fresh = [t for t in tasks if t["id"] not in tried]
        if fresh:
            return fresh[0]
        return min(tasks, key=lambda t: tried.get(t["id"], ""))

    def _datasets(self, task: dict) -> list:
        """Intention: the hub's recommended datasets for the task, then the most used ones tagged with it."""
        from warp2.chat_learning import datasets
        query = urllib.parse.urlencode({"filter": f"task_categories:{task['id']}", "sort": "downloads",
                                        "direction": "-1", "limit": "10"})
        found = datasets.get_json(f"{datasets.HUB}?{query}") or []
        tagged = [d["id"] for d in found if isinstance(d, dict) and d.get("id") and not d.get("gated")]
        return list(dict.fromkeys(list(task.get("datasets") or []) + tagged))

    def _what_next(self, task: dict, notes) -> tuple:
        """(dataset, examples) for this try, from how the last tries at the task went.

        Intention: A TRY THAT TAUGHT EARNS MORE OF THE SAME; one that did not
        earns a different dataset. Nothing here is a limit: the examples
        double for as long as they keep teaching.
        """
        tries = notes.of(task["id"])
        names = self._datasets(task)
        if tries:
            last = tries[-1]
            if "right" in last and float(last["right"]) > float(last.get("guessing", 0.0)):
                return last["dataset"], int(last.get("wanted") or FIRST_TRY) * 2
            used = {t.get("dataset") for t in tries}
            names = [n for n in names if n not in used] or names
        return (names[0] if names else ""), FIRST_TRY

    def body(self) -> dict:
        """Intention: pick, try, note, tell the KG, open a project if it needs one, say what happened."""
        from warp2.capability.notes import TaskNotes
        from warp2.capability.project_maker import needs_project, open_for
        from warp2.capability.tasks import ModelTasks
        from warp2.capability.trial import EyeTrial
        state = self.shared.state
        notes = TaskNotes(state)
        tasks = ModelTasks(state).all()
        if not tasks:
            return {"said": "the hub's list of tasks could not be had, and none was kept"}
        # Intention (2026-11-06; measured: 93 of 99 tries since 09-24 found no data): the first task with a dataset the
        # Eye can be shown (warp2/capability/readable.py); what was passed over is said once, not tried.
        from warp2.capability.readable import Pick
        pick = Pick(self, notes).choose(tasks)
        skipped = pick.get("skipped", [])
        if "task" not in pick:
            note = notes.add({"task": skipped[0][0] if skipped else "", "dataset": "", "shape": pick.get("shape", "no data"),
                              "said": pick.get("why", "") + "; passed over: " + "; ".join(
                                  f"{t} {d} ({w})" for t, d, w in skipped)[:600]})
            task, dataset = {"id": note["task"], "label": note["task"]}, ""
        else:
            task, dataset, wanted = pick["task"], pick["dataset"], pick["wanted"]
            note = EyeTrial(state, notes).run(task, dataset, wanted, seed=time.time_ns() % (2 ** 31))
            # Intention (2026-11-07): a set left because it settled is said as that, with its last score.
            from warp2.capability.staying import Staying
            left = [Staying(notes).why_left(t["id"]) for t in tasks if t["id"] != task["id"]]
            left = [w for w in left if w]
            if left:
                note["settled"] = left
            if skipped:
                note["passed_over"] = [f"{t} {d} ({w})" for t, d, w in skipped][:12]
        summary = notes.summary(task["id"])
        loop = getattr(self.shared, "loop", None)
        store = getattr(loop, "store", None)
        if store is not None:
            subject = f"task:{task['id']}"
            store.assert_fact(subject, "has", attr="kind", value="model_task")
            store.assert_fact(subject, "has", attr="eye_tries", value=str(summary["tries"]))
            store.assert_fact(subject, "has", attr="eye_last_said", value=str(note.get("said", ""))[:300])
            if summary.get("best_over_guessing") is not None:
                store.assert_fact(subject, "has", attr="eye_best_over_guessing",
                                  value=str(summary["best_over_guessing"]))
            # Intention (Andrew, 2026-11-05: "test the minimum and second to test efficiency").
            rate = note.get("rate") or {}
            for attr in ("minimum", "behind_minimum", "eye_reaches_minimum", "best_standard", "behind_best"):
                if attr in rate:
                    store.assert_fact(subject, "has", attr=f"eye_{attr}" if not attr.startswith("eye") else attr,
                                      value=str(rate[attr]))
            if rate.get("cost_against_minimum"):
                store.assert_fact(subject, "has", attr="eye_cost_against_minimum",
                                  value=str(rate["cost_against_minimum"]))
        made = {}
        why = needs_project(summary, notes.of(task["id"]))
        projects = getattr(loop, "projects", None)
        if why and projects is not None:
            made = open_for(projects, task, why)
        accepted_projects: list[str] = []
        root_dir = getattr(self.shared, "root", None)
        if root_dir is not None and store is not None and (root_dir / "projects").is_dir():
            from warp2.golem import surface
            sg = surface.SurfaceGolem(state, regime=surface.NEXUS_REGIME, store=store)
            existing_caps = (sg._load_json(sg.capabilities_path, {"capabilities": {}}).get("capabilities") or {})
            for child in sorted((root_dir / "projects").iterdir()):
                if not child.is_dir() or child.name.startswith("_"):
                    continue
                if f"project:{child.name}" in existing_caps:
                    continue
                res = sg.accept_project_capability(child.name, root_dir)
                if res.get("accepted"):
                    accepted_projects.append(child.name)
            from pathlib import Path as _Path
            relay_dir = _Path(r"G:\My Drive\Eye Relay")
            sg.sync_communications(relay_dir if relay_dir.is_dir() else (state / "relay_channel"))
        self.shared.tell(f"Eye on '{task.get('label') or task['id']}' ({dataset or 'no dataset'}): "
                         f"{note.get('said', '')}"
                         + (f"; opened the project {made['project']}" if made.get("opened") else "")
                         + (f"; accepted {len(accepted_projects)} project capability(s)" if accepted_projects else ""),
                         task=task["id"])
        return {"task": task["id"], "dataset": dataset, "note": note, "summary": summary, "project": made,
                "accepted_projects": accepted_projects}
