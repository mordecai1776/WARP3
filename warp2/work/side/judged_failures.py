# WARP3/warp2/work/side/judged_failures.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/judged_failures.py
#  Used by   : warp2/work/side/turn_judge.py (a step judged a failure is noted here);
#              warp2/work/side/turns.py (SideTurns - after a step's next turn, a noted failure is acted on); tests.
#  Uses      : warp2/record/kept_file.py.
#  Description:
#    THE FAILURES THE JUDGE FOUND, WAITING TO BE ACTED ON. The judge of everything new says a turn failed when it
#    ran and gave nothing. That verdict goes on the model's record - and, here, is kept by the step's name until
#    the step's next turn, where the side lane treats it as it treats a step that broke: it is spaced out the more
#    it fails, and a fix for the step's own file is offered as improve work (warp2/work/side/self_repair.py).
#    A failure is taken once; a step judged to have improved has its note cleared.
#  User intention (Andrew, 2026-12-04 00:46): "set these kind of results as failures"; (01:17) "Then cover the
#    things you mentioned were not in there" - a failure was recorded and nothing acted on it. BUILD_LOG 2614.
# ============================================================================
"""The steps the judge called failures, kept until each is acted on."""
from __future__ import annotations

from pathlib import Path

KEPT = ("work", "judged_failures.json")


class JudgedFailures:
    """Intention: by the step's name - how many times in a row it was judged a failure, and the last reason."""

    def __init__(self, state) -> None:
        """Intention: read from the kept file; none yet reads as none."""
        from warp2.record.kept_file import read_kept
        self.path = Path(state).joinpath(*KEPT)
        self.said = dict(read_kept(self.path, dict))

    def _keep(self) -> None:
        """Intention: written whole."""
        from warp2.record.kept_file import write_kept
        write_kept(self.path, self.said)

    def failed(self, verb: str, why: str, by: str) -> None:
        """Intention: one more failure for this step, with why and who said so."""
        row = dict(self.said.get(str(verb)) or {})
        self.said[str(verb)] = {"count": int(row.get("count") or 0) + 1, "why": str(why), "by": str(by),
                                "waiting": True}
        self._keep()

    def passed(self, verb: str) -> None:
        """Intention: the step was judged to have improved, or to be the best possible - its run of failures ends."""
        if str(verb) in self.said:
            del self.said[str(verb)]
            self._keep()

    def take(self, verb: str):
        """Intention: the failure waiting for this step, handed over once; None when none waits."""
        row = self.said.get(str(verb))
        if not isinstance(row, dict) or not row.get("waiting"):
            return None
        self.said[str(verb)] = {**row, "waiting": False}
        self._keep()
        return dict(row)
