# WARP2/warp2/work/side/keep_kg_small.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/keep_kg_small.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane, format 2 - each
#              entry against its web tag), warp2/tags/dehydrated/
#              deep_storage.py; projects/behemoth_eye/eye/
#              turn_clock.py (the turn it runs inside); warp2/work/side/step.py.
#  Description:
#    THE WARP KEEPS ITS OWN KNOWLEDGE GRAPH DEHYDRATED. Each turn, every closed
#    segment of the tag lane not yet held small is written small - its
#    repeated parts replaced by web tags, made when needed - and read back
#    line by line before it counts, inside the seconds of the turn. A turn
#    that ends part way keeps every segment it finished; the next turn carries
#    on. As the lane grows, each new closed segment is taken in this way, so
#    nobody has to run it by hand.
#    BUILD_LOG 1569: once a segment is held small its original text is sent
#    to deep storage (warp2/tags/dehydrated/deep_storage.py), checked there
#    before it leaves the lane - the small form is the only thing there.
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
        from warp2.tags.dehydrated.design_search import WebTagDesignSearch
        from warp2.tags.dehydrated.whole_lane import WholeLane
        from warp2.store.store import store_home
        clock = current()
        left = clock.left() if clock is not None else None
        tags_dir = store_home(self.shared.state) / "tags"
        design_report = WebTagDesignSearch(tags_dir).run(max_lines=256)
        lane = WholeLane(tags_dir, say=lambda text: None, form=2)
        said = lane.run(seconds=float(left or 0.0))
        if said["stopped"]:
            self.shared.tell(f"Knowledge graph: {said['stopped']} did not read back the same when written small; "
                             f"nothing was kept for it.")
        elif said["done"]:
            self.shared.tell(f"Knowledge graph held small with web tags: {said['done']} segment(s), "
                             f"{said['was'] / 2**30:.2f} GB as {said['now'] / 2**30:.3f} GB; {said['left']} left.")
        # Intention (Andrew 2026-11-12 09:38, BUILD_LOG 1569): "The small form of the kg should be the only thing there"
        # - the original text of every segment now held small goes to deep storage, checked there before it leaves.
        from warp2.tags.dehydrated.deep_storage import DeepStorage
        from warp2.house.held_small.keep import KeepAll
        from warp2.tags.media.door import media_door_of, media_home
        deep = DeepStorage(tags_dir)
        sent = deep.send()
        if sent["why"] and deep.folder() is not None:   # with no deep storage said the originals simply stay; the result says so
            self.shared.tell(f"Knowledge graph: {sent['left']} original segment(s) not sent to deep storage - {sent['why']}.")
        elif sent["sent"]:
            self.shared.tell(f"Knowledge graph: {sent['sent']} original segment(s) sent to deep storage; "
                             f"the small form is what is there.")
        model_epoch = KeepAll(self.shared.root, self.shared.state, say=lambda _line: None).separate_epoch(
            max_tensors=32, time_budget_s=1.0
        )
        media_epoch = media_door_of(media_home(self.shared.state)).separate_epoch(
            max_tensors=16, time_budget_s=0.5
        )
        return {"did": "kept small" if not said["stopped"] else "stopped", **said,
                "web_tag_design": design_report["chosen"]["name"],
                "design_gain_bytes": design_report["gain_bytes"],
                "model_epoch_upgraded": model_epoch["upgraded"],
                "model_epoch_gain_bytes": model_epoch["gain_bytes"],
                "media_epoch_upgraded": media_epoch["upgraded"],
                "media_epoch_gain_bytes": media_epoch["gain_bytes"],
                "sent_to_deep_storage": sent["sent"], "not_sent": sent["left"], "not_sent_why": sent["why"]}
