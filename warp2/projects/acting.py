# WARP2/warp2/projects/acting.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/acting.py
#  Used by   : projects/centering_image/experiment.py (warp_hand), other projects,
#              warp2/projects/tests/test_acting.py.
#  Uses      : warp2/record/pathway.py (Pathway),
#              warp2/projects/runs.py (Runs).
#  Description:
#    The project-side door to the one pathway. Projects act through this handle
#    so their stages are recorded, guarded, and audited without the project
#    importing the work loop.
#  User intention (Andrew, 2026-09-07):
#    "All actions made with them or on them are placed into the kg it should
#    also have there versions and history."
#    "nothing runs outside the one guarded pathway... a project's actions through
#    the pathway, and backfill of what is already on disk."
# ============================================================================
from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence


class ProjectHand:
    """One project's handle on the one guarded pathway.

    Intention: attach project and run identity to every action automatically,
    so that entries in the journal, receipts, and fact store are unified without
    the project having to remember its metadata or import the work loop.
    """

    def __init__(self, project: str, run: str, pathway, runs) -> None:
        """Intention: bind the hand to a specific project and run ID."""
        self.project = str(project)
        self.run = str(run)
        self.pathway = pathway
        self.runs = runs

    def act(self, verb: str, fn: Callable[..., Any], target: str = "",
            args: tuple = (), kwargs: dict | None = None,
            score: int | None = None, consumed: Sequence[str] = (),
            produced: Sequence[str] = (), mutating: bool = False,
            isolate: bool | None = None, effect_of=None, occurrence: str = "",
            **context) -> dict:
        """Intention: execute an action through the one guarded pathway,
        automatically injecting project and run context."""
        ctx = dict(context)
        ctx["project"] = self.project
        ctx["run_id"] = self.run
        return self.pathway.act(
            verb=verb,
            fn=fn,
            target=target or f"{self.project}:{verb}",
            args=args,
            kwargs=kwargs,
            score=score,
            consumed=consumed,
            produced=produced,
            mutating=mutating,
            isolate=isolate,
            effect_of=effect_of,
            occurrence=occurrence,
            **ctx,
        )

    def note(self, standing: Mapping[str, Any]) -> dict:
        """Intention: record durable run standing into the store through Runs."""
        return self.runs.note(self.project, self.run, dict(standing))
