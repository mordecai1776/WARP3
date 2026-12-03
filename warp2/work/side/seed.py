# WARP3/warp2/work/side/seed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/seed.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/seed/grow.py (SeedGrower; it also keeps APEX/WARP3_SEED up to date through
#              warp2/seed/publish.py), warp2/work/side/step.py,
#              warp2/work/side/shared.py (tell).
#  Description:
#    The warp's own turn at growing its seed: the code tree is fingerprinted,
#    and when it moved since the last seed (or there is none) the whole seed
#    is packed to state/seed/warp_seed.zip with the Light Eye slice beside it
#    and the KG told. An unchanged tree costs one listing and nothing else.
#  User intention (Andrew, 2026-11-02): "we need to get it building the warp
#    seed." Andrew, 2026-10-18 (muse-70): "The seed is a zip in the Drive."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class SeedStep(Step):
    """The seed grown from the tree as it is now."""

    verb = "grow_warp_seed"
    target = "state:seed"
    produced = ("state:seed", "store:facts")
    learning = False

    def body(self) -> dict:
        """Intention: one growing turn; said in the thread only when a seed was grown."""
        from warp2.seed.grow import SeedGrower
        said = SeedGrower(self.shared.root, self.shared.state,
                          store=getattr(self.shared.loop, "store", None)).turn()
        if said.get("did") == "grown":
            light = said.get("light_eye") or {}
            published = said.get("published") or {}
            self.shared.tell(f"Seed grown: {said['files']} file(s), {said['size_bytes']} bytes at {said['zip']}; "
                             f"Light Eye {'exported' if light.get('exported') else 'not exported'}"
                             + (f" ({light['why']})" if light.get("why") else "")
                             # Intention (Andrew, 2026-11-22 21:49): where WARP3's own seed folder was brought up to it.
                             + (f"; copied to {published['folder']}" if published.get("did") == "published" else ""))
        return said
