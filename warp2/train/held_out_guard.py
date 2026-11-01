# WARP2/warp2/train/held_out_guard.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/held_out_guard.py
#  Used by   : warp2/train/runner.py (run_training, right after the dataset
#              split is written), warp2/train/tests/test_held_out_guard.py.
#  Uses      : warp2/train/held_out.py (jobs), the store it is given
#              (current, assert_fact).
#  Description:
#    No held-out jobs, no round. Before any training, the held-out bench must
#    have at least one job to judge the round by; otherwise the round could
#    never be shown better than the base and would never be kept. When there
#    are none, the reason is returned (the round is refused) and written to
#    the store as `training:<skill> blocked_by`, so the window and the KG can
#    show it. When there are jobs again, the mark is cleared.
#  User intention (Andrew, 2026-10-08): "when fixing loose ends, build the
#    prevention into the system so they cannot recur" (2026-09-18), applied to
#    the empty held-out set that stopped self-improvement for 11 days.
# ============================================================================
from __future__ import annotations

from pathlib import Path


class HeldOutGuard:
    """Says whether a round may train, by whether the bench has held-out jobs."""

    def __init__(self, state_dir, store=None) -> None:
        """Intention: the state the split lives in; the store the reason is written to."""
        self.state_dir = Path(state_dir)
        self.store = store

    def _mark(self, skill: str, reason: str) -> None:
        """Intention: write the reason, or clear one that is there; never restate the same thing."""
        if self.store is None:
            return
        subject = f"training:{skill}"
        now = self.store.current(subject=subject, attr="blocked_by")
        if ((now[0]["value"] if now else "") or "") != reason:
            self.store.assert_fact(subject, "has", attr="blocked_by", value=reason)

    def check(self, skill: str, manifest: dict) -> str:
        """The reason the round may not train, or "" when it may."""
        from warp2.train.held_out import jobs
        if jobs(self.state_dir, skill):
            self._mark(skill, "")
            return ""
        reason = ("no held-out jobs: the check could not tell a better round from a worse one, "
                  f"so nothing would ever be kept (state/datasets/{skill}/test.jsonl has "
                  f"{int(manifest.get('test_count', 0))} row(s), none with an artifact, a test "
                  "and an instruction)")
        self._mark(skill, reason)
        return reason
