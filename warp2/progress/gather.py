# WARP2/warp2/progress/gather.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/gather.py
#  Used by   : warp2/ui/snapshot.py (ObserverSnapshot._gather — the one
#              reading the whole window draws from).
#  Uses      : warp2/progress/{training,graded,steps,decisions,health,session,
#              changes,disagreement,verdict}.py, warp2/record/swallowed.py (noted).
#  Description:
#    Every progress and health reading, gathered into one dict. A reading
#    that fails says so under "failed" and the rest still come — one broken
#    file never blanks the page.
#  User intention (Andrew, 2026-10-16): "lets do that now so I can give
#    feedback ... put as much care to it as has been put to the rest of the
#    warp."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.record.swallowed import noted


def _readers(root: Path, state: Path) -> dict:
    """Intention: each reading by name, made fresh for one gather."""
    from warp2.progress.changes import Changes
    from warp2.progress.decisions import DecisionPoints
    from warp2.progress.disagreement import JudgeDisagreement
    from warp2.progress.graded import GradedByDay
    from warp2.progress.health import Health
    from warp2.progress.session import ThisSession
    from warp2.progress.steps import StepProgress
    from warp2.progress.training import TrainingRounds
    return {"training": TrainingRounds(state), "graded": GradedByDay(state), "steps": StepProgress(state),
            "decisions": DecisionPoints(state), "health": Health(state), "session": ThisSession(state),
            "changes": Changes(root), "disagreement": JudgeDisagreement(state)}


class Progress:
    """All the progress and health readings, in one."""

    def __init__(self, root, state) -> None:
        """Intention: the tree and the state folder to read from."""
        self.root, self.state = Path(root), Path(state)

    def gather(self) -> dict:
        """Intention: every reading, the plain verdict on them, and the names of any that failed."""
        from warp2.progress.verdict import verdict
        out, failed = {}, {}
        for name, reader in _readers(self.root, self.state).items():
            try:
                out[name] = reader.read()
            except Exception as exc:
                noted(f"warp2/progress/gather.py:{name}", exc)
                failed[name] = f"{type(exc).__name__}: {exc}"[:200]
                out[name] = {}
        out["verdict"] = verdict(out)
        out["failed"] = failed
        return out
