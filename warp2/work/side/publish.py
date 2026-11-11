# WARP2/warp2/work/side/publish.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/publish.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/publish/publisher.py (Publisher), warp2/work/side/step.py,
#              warp2/work/side/shared.py (tell).
#  Description:
#    The warp's own turn at publishing: the public seed when the seed moved,
#    and every new chunk of the public feed, checked and sent to the public
#    place. With nothing new, or no public place connected, it costs a listing
#    and says nothing. A turn that held something back says what and where.
#  User intention (Andrew, 2026-11-10 02:13): "we need an automatic."
#    (BUILD_LOG 1492.)
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class PublishStep(Step):
    """What is new for the outside, checked and sent."""

    verb = "publish_what_is_public"
    target = "state:publish"
    produced = ("state:publish",)
    learning = False

    def body(self) -> dict:
        """Intention: one publishing turn; said in the thread when something was sent or held back."""
        from warp2.publish.publisher import Publisher
        said = Publisher(self.shared.root, self.shared.state).turn()
        if said.get("did") == "sent":
            self.shared.tell(f"Published: {'the seed and ' if said.get('seed') else ''}{said.get('chunks', 0)} new "
                             f"chunk(s) of the public graph, after {said.get('looked', 0)} file(s) were checked.")
        elif said.get("did") == "held back":
            first = (said.get("found") or [{}])[0]
            self.shared.tell(f"NOT published: {first.get('what', 'something')} was found in {first.get('in', '?')} "
                             f"({len(said.get('found') or [])} finding(s)). Nothing was sent.")
        elif said.get("did") == "not sent":
            self.shared.tell(f"Not published: {said.get('why', '')}")
        return said
