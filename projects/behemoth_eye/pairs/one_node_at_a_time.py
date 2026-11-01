# WARP2/projects/behemoth_eye/pairs/one_node_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/one_node_at_a_time.py
#  Used by   : pairs/task_guard.py (TaskEffectGuard.validate), pairs/pop_net.py
#              (_rebuild).
#  Uses      : nothing.
#  Description:
#    The PopUp network's own growth, held to one of each change per step:
#    one node grown (add_node), one node promoted (push_node) and one merge
#    (merge_groups). A second of the same kind in the same step is refused.
#    It is not a growth system; it only says no to a second of a kind.
#    Other changes (shrinking, splitting) are not touched.
#  User intention (Andrew, 2026-10-25): "It should be able to promote a node
#    merge nodes and grow one node each step"; "The pop up network already
#    has a groth system don't make some weird other thing". BUILD_LOG 654.
# ============================================================================
"""One grow, one promote and one merge per step."""
from __future__ import annotations

ONE_EACH = frozenset({"add_node", "push_node", "merge_groups"})


class OneNodeAtATime:
    """Intention: remembers the step each kind of change last happened in, and refuses a second of that kind in that step."""

    def __init__(self) -> None:
        self.steps: dict = {}
        self.refused = 0

    def refuses(self, proposal, step: int) -> bool:
        """Intention: True when this kind (grow, promote, merge) already happened in this step."""
        action = getattr(proposal, "action", None)
        if action not in ONE_EACH or self._steps().get(action) != int(step):
            return False
        self.refused += 1
        return True

    def took(self, proposal, step: int) -> None:
        """Intention: a grow, promote or merge let through in this step is remembered for its kind."""
        action = getattr(proposal, "action", None)
        if action in ONE_EACH:
            self._steps()[action] = int(step)

    def _steps(self) -> dict:
        """Intention: the per-kind steps (an object saved before this file changed has none yet)."""
        if not hasattr(self, "steps"):
            self.steps = {}
        return self.steps
