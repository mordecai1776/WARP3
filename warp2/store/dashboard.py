# WARP2/warp2/store/dashboard.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/dashboard.py
#  Used by   : warp2/work/loop.py (`build_context` - the board a work item's
#              model is placed on), warp2/store/tests/.
#  Uses      : warp2/store/context.py (Context.slice - the connection
#              selector that decides WHAT a model sees, and Context.render),
#              warp2/store/web_membership.py (which web each fact is in - the
#              ROLE it plays on the board).
#  Description:
#    THE MODEL DASHBOARD (the cockpit). The single working surface a model is
#    placed on for one unit of work, filled by the KG and reset after the
#    unit. Carried from WARP1 (WARP/warp/harness/dashboard.py
#    DashboardComposer, WARP/docs/DASHBOARD_DESIGN.md) onto WARP2's own KG:
#      * the slice around the unit's focus decides whether a model sees a
#        thing at all (WARP2's selector, kept as it is);
#      * the web a fact is in decides the role it plays: action web -> what
#        the model can do here; logic web -> why / what follows; structural
#        web -> where it sits; every other web -> the context field, each
#        item labelled with its web;
#      * the intention line - the user's intentions the slice reached;
#      * the abilities - the proven code and action memory offered with it;
#      * per model: the board carries the model it is for;
#      * reset: the board is built from the KG each unit and nothing carries
#        to the next (close() keeps nothing).
#    Not yet carried: per-model connection weights (WARP1 weighted the
#    selector per model; WARP2's slice is weighted per kind of work).
#  User intention (Andrew, 2026-07-12): "Each model should see the model
#    dashboard that is filled in by the kg. They should be reset after every
#    task." 2026-09-24: "Previous data will be available to the model through
#    the cockpit interface to the kg that is narrowed for the set task."
#    2026-11-10 21:02: "It should also only get the part of the kg it needs as
#    well there should be a system for that already built." 2026-11-11 11:13:
#    "there is already a system to narrow down what part of the kg goes to the
#    model dashboard it is the same system"; 11:16: "it might be called a
#    cockpit". BUILD_LOG 1516.
# ============================================================================
"""The model dashboard: one model's board for one unit of work, filled by the KG and reset after it."""
from __future__ import annotations

from warp2.store.web_membership import of_fact

# Intention: the web a fact is in -> the panel it shows up in (WARP/docs/DASHBOARD_DESIGN.md section 2). Every web not
# named here goes to the context field with its web as its label.
PANEL_OF_WEB: dict = {"action": "available_actions", "logic": "task_path", "structural": "structure"}


def _is_intention(item: dict) -> bool:
    """Intention: a fact that carries a user's intention - its attribute names it."""
    return "intention" in str(item.get("attr") or "").lower()


class Dashboard:
    """Intention: one model's board for one unit - composed from the KG, never stored, so the reset is automatic."""

    def __init__(self, context, model: str = "") -> None:
        """Intention: the KG's selector (warp2/store/context.py Context) and the model the board is for."""
        self.context = context
        self.model = str(model or "")

    def compose(self, focus: str, *, kind: str = "", work_id: str = "", reading=None, budget: int = 0) -> dict:
        """The board for one unit around `focus`.

        Intention: the slice decides WHAT the model sees; the web each fact is in decides WHAT ROLE it plays. Every key
        the slice already gave (items, recipes, procedural, used, available, seconds) is kept as it was, so everything
        that read the slice reads the board the same way; the panels are added.
        """
        board = dict(self.context.slice(focus, budget=budget, config=reading, action_kind=kind, work_id=work_id))
        panels = {"intention_line": [], "task_path": [], "available_actions": [], "structure": [], "context": []}
        for item in board.get("items") or []:
            web = of_fact(item.get("subject"), item.get("relation"), item.get("attr"))
            placed = dict(item, web=web)
            if _is_intention(item):
                panels["intention_line"].append(placed)
            panels[PANEL_OF_WEB.get(web, "context")].append(placed)
        board.update(panels)
        board["model"] = self.model
        board["abilities"] = {
            "proven_code": [r.get("recipe") for r in board.get("recipes") or []],
            "action_memory": [p.get("graph") for p in board.get("procedural") or []],
        }
        board["text"] = self.render(board)
        return board

    def render(self, board: dict) -> str:
        """Intention: the board as the model reads it - the slice in dehydrated tags (Context.render, unchanged), then
        each panel's subjects under its name, so the model is told what it can do, why, and where things sit."""
        lines = [self.context.render(board)]
        named = (("intention_line", "your intentions here"), ("available_actions", "what you can do here"),
                 ("task_path", "why / what follows"), ("structure", "where this sits"))
        for key, heading in named:
            subjects = []
            for item in board.get(key) or []:
                subject = str(item.get("subject") or "")
                if subject and subject not in subjects:
                    subjects.append(subject)
            if subjects:
                lines.append(f"\n# {heading}: " + ", ".join(subjects))
        return "\n".join(lines)

    def close(self, board: dict) -> dict:
        """Intention: the unit is over - the board is not kept anywhere, so nothing carries to the next unit. What the
        model did is already in the KG (every act is written as it happens)."""
        return {"reset": True, "focus": board.get("focus"), "model": self.model}
