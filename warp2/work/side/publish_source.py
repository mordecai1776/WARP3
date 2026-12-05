# WARP3/warp2/work/side/publish_source.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/publish_source.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/publish/source_publisher.py (SourcePublisher, build_is_ahead), warp2/work/side/step.py,
#              warp2/work/side/shared.py (tell).
#  Description:
#    The warp's own turn at sending its source: what changed in the tree since the last send, checked, recorded
#    and sent to the tree's own repository - so what a reader outside sees is never more than a turn behind the
#    tree. With nothing new, or the folder not connected, it costs a listing and says nothing. A turn that held
#    something back says what kind of thing and where.
#  User intention (Andrew, 2026-12-03 03:14): "And does this update the same as the seed" - 03:15: "Do so".
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class PublishSourceStep(Step):
    """The tree's own source, checked and sent to its repository."""

    verb = "publish_the_source"
    target = "state:publish_source"
    produced = ("state:publish_source",)
    learning = False

    def behind(self) -> bool:
        """Intention (Andrew, 2026-12-04 22:17: "Make sure there is a pipeline to get any new changes to all github
        things"; BUILD_LOG 2660): a build finished and not yet sent means this step is behind, so it is given the
        next turn that is not training instead of waiting half a day for its own (warp2/work/side/turns.py
        `_behind_first`)."""
        from warp2.publish.source_publisher import build_is_ahead
        return build_is_ahead(self.shared.root)

    def body(self) -> dict:
        """Intention: one turn of sending the source; said in the thread when something was sent or held back."""
        from warp2.publish.source_publisher import SourcePublisher
        said = SourcePublisher(self.shared.root, self.shared.state).turn()
        if said.get("did") == "sent":
            self.shared.tell(f"Source sent: {said.get('files', 0)} file(s) new on the repository, after "
                             f"{said.get('looked', 0)} were checked.")
        elif said.get("did") == "held back":
            first = (said.get("found") or [{}])[0]
            self.shared.tell(f"Source NOT sent: {first.get('what', 'something')} was found in "
                             f"{first.get('in', '?')} ({len(said.get('found') or [])} finding(s)). Nothing was "
                             f"recorded or sent.")
        elif said.get("did") == "not sent":
            self.shared.tell(f"Source not sent: {said.get('why', '')}")
        return said
