# WARP2/warp2/work/side/keep_kg_small.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/keep_kg_small.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane, format 2 - each
#              entry against its web tag); projects/behemoth_eye/eye/
#              turn_clock.py (the turn it runs inside); warp2/work/side/step.py.
#  Description:
#    THE WARP KEEPS ITS OWN KNOWLEDGE GRAPH DEHYDRATED. Each turn, every closed
#    segment of the tag lane not yet held small is written small - its
#    repeated parts replaced by web tags, made when needed - and read back
#    line by line before it counts, inside the seconds of the turn. A turn
#    that ends part way keeps every segment it finished; the next turn carries
#    on. As the lane grows, each new closed segment is taken in this way, so
#    nobody has to run it by hand.
#    The original segments are not touched here.
#  User intention (Andrew, 2026-11-10 21:17): "Build it all in and have it
#    active as needed in it building itself ... that way it is all in there
#    and the limiter is not on this side." (18:30): "when it finds things like
#    that in the knowledge graph, it should dehydrate them. There should be an
#    entire segment that does nothing but build out web tags in order to
#    further compress the knowledge graph." BUILD_LOG 1504.
# ============================================================================
"""The warp's own turn of keeping its knowledge graph dehydrated."""
from __future__ import annotations

from warp2.work.side.step import Step


class KeepKgSmallStep(Step):
    """Intention: each turn, the closed segments of the tag lane not yet held small, written small and checked."""

    verb = "keep_the_kg_small"
    target = "state:store/tags"
    produced = ("state:store/tags/dehydrated",)
    learning = False

    def body(self) -> dict:
        """Intention: as many segments as the turn has room for; what was done and what is left, said in the thread."""
        from projects.behemoth_eye.eye.turn_clock import current
        from warp2.tags.dehydrated.whole_lane import WholeLane
        from warp2.store.store import store_home
        clock = current()
        left = clock.left() if clock is not None else None
        lane = WholeLane(store_home(self.shared.state) / "tags", say=lambda text: None, form=2)
        said = lane.run(seconds=float(left or 0.0))
        if said["stopped"]:
            self.shared.tell(f"Knowledge graph: {said['stopped']} did not read back the same when written small; "
                             f"nothing was kept for it.")
        elif said["done"]:
            self.shared.tell(f"Knowledge graph held small with web tags: {said['done']} segment(s), "
                             f"{said['was'] / 2**30:.2f} GB as {said['now'] / 2**30:.3f} GB; {said['left']} left.")
        return {"did": "kept small" if not said["stopped"] else "stopped", **said}
